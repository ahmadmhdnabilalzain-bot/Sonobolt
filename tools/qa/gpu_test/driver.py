#!/usr/bin/env python3
"""GPU test, the side on the GitHub runner. It alone holds RUNPOD_API_KEY and GH_TOKEN and it never prints them, a
pod's `env` or a raw API answer. The pod gets neither: this runner pushes the code and songs to it over SSH with a
throwaway key, and copies the numbers back the same way. Secure Cloud only: Community hosts are third parties.
Commands: dryrun (read-only), rehearse (the pod's script in the same image on this runner's CPU, no RunPod spend),
run (paid), cleanup (always)."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

POD_NAME = "sonobolt-gpu-test"      # the only pods this file may touch
CLOUD = "SECURE"                    # never COMMUNITY: third-party hosts must not get the owner's songs
MAX_PRICE = 0.50                    # USD per hour. Nothing available under it: stop and report
MAX_CARDS = 1                       # attempt 1 tested RTX 2000 Ada; this is the second and last card
POD_LIMIT_S = 90 * 60               # per card; the pod also deletes itself at this age
BOOT_LIMIT_S = 15 * 60              # no SSH by then: stop the card
SPEND_CAP = 8.0                     # USD across all attempts, from BASELINE_BALANCE
DISK_USD_PER_HR = 0.01              # 40 GB container disk while running; gone at termination
MIN_VRAM_GB = 24                    # training a 4-stem model of this size ran out of memory on 16 GB at batch 1
SECOND_CHOICE = ("NVIDIA GeForce RTX 4090", "NVIDIA GeForce RTX 3090 Ti", "NVIDIA GeForce RTX 3090")
IMAGE = "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204"
INPUT_TAG = "djai-private-playlist24-inputs-20261015"
SONGS = ("06", "19", "22")
REST, GQL = "https://rest.runpod.io/v1", "https://api.runpod.io/graphql"
REPO = os.environ.get("GITHUB_REPOSITORY", "ahmadmhdnabilalzain-bot/Sonobolt")
OUT = Path("gpu-test-out")
IN = "/root/in"
PORTS_QUERY = "query { myself { pods { id runtime { ports { ip isIpPublic privatePort publicPort } } } } }"
# One pod's runtime ports (RunPod's documented `pod` query; introspection is off on api.runpod.io, so it cannot be checked ahead).
# `runtime` is null while the pod boots.
POD_QUERY = 'query { pod(input: {podId: "%s"}) { id desiredStatus runtime { uptimeInSeconds ports { ip isIpPublic privatePort publicPort type } } } }'

# The pod's whole start command. It deletes itself at POD_EXPIRES_AT whatever happens to this runner; the age survives
# a container restart. It waits for the runner to push its work, and to fetch the last results before it deletes itself
# (5 minutes at most). It stays asleep after that rather than exit, because RunPod restarts a container that exits.
BOOT = r'''
self_delete() { [ -n "$RUNPOD_POD_ID" ] && { runpodctl pod delete "$RUNPOD_POD_ID" || runpodctl remove pod "$RUNPOD_POD_ID" ||   curl -s https://api.runpod.io/graphql -H "Authorization: Bearer $RUNPOD_API_KEY" -H 'Content-Type: application/json'     -d "{\"query\":\"mutation { podTerminate(input: {podId: \\\"$RUNPOD_POD_ID\\\"}) }\"}"; }; }
( sleep $(( POD_EXPIRES_AT - $(date +%s) )); self_delete ) &
mkdir -p ~/.ssh /etc/ssh/sshd_config.d /run/sshd && chmod 700 ~/.ssh && echo "$PUBLIC_KEY" > ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys
command -v sshd >/dev/null || { apt-get update -qq; apt-get install -y -qq openssh-server; }
ssh-keygen -A
echo 'PasswordAuthentication no' > /etc/ssh/sshd_config.d/00-key-only.conf
service ssh start || /usr/sbin/sshd
mkdir -p /root/in
until [ -f /root/in/go ]; do sleep 2; done
cd /root/in && tar xzf code.tgz && SONGS_DIR=/root/in/songs RESULT_PATH=/root/in/results.json python3 tools/qa/gpu_test/pod.py
for i in $(seq 150); do [ -f /root/in/fetched ] && break; sleep 2; done
self_delete
[ -n "$RUNPOD_POD_ID" ] && sleep infinity
exit 0
'''


DNS_TRIES = 3                       # a name that does not resolve is retried this often, waiting 2 s, then 4 s
SLEEP = time.sleep                  # tests replace it
SLEEP_POLL = time.sleep             # the pause between address polls; tests replace it
UNREACHABLE: set = set()            # hosts that did not resolve on every try: later calls try them once (no waiting), a success clears it


class HostUnreachable(OSError):
    """The host's name did not resolve on every try (DNS), so nothing was asked of RunPod. `.host` names it."""

    def __init__(self, host):
        super().__init__(f"cannot resolve {host}")
        self.host = host


def is_dns(e):
    return isinstance(e, urllib.error.URLError) and isinstance(e.reason, socket.gaierror)


def http(method, url, token, body=None):
    data = None if body is None else json.dumps(body).encode()
    h = {"Authorization": f"Bearer {token}", "User-Agent": "gpu-test", "Content-Type": "application/json"}
    host = urllib.parse.urlsplit(url).hostname
    tries = 1 if host in UNREACHABLE else DNS_TRIES          # a host already known not to resolve: one quick try, no 2 s + 4 s waits per call
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h, method=method), timeout=120) as r:
                got = r.read()
            UNREACHABLE.discard(host)
            return json.loads(got) if got else None
        except urllib.error.URLError as e:
            if not is_dns(e):
                raise
            if tries > 1:
                print(f"DNS: {host} did not resolve (try {attempt + 1} of {tries})")
            if attempt + 1 == tries:
                UNREACHABLE.add(host)
                raise HostUnreachable(host) from e
            SLEEP(2 << attempt)


def key():
    return os.environ["RUNPOD_API_KEY"]


def rest(method, path, body=None):
    return http(method, REST + path, key(), body)


class GqlError(RuntimeError):
    """A GraphQL answer with errors, or an HTTP error status from api.runpod.io. `.code` is the HTTP status (None when the
    answer was 200 with an `errors` list); the text holds the messages and paths only, never the key or any data."""

    def __init__(self, text, code=None):
        super().__init__(text)
        self.code = code


def gql_errors_text(errors) -> str:
    out = []
    for e in errors or []:
        if isinstance(e, dict):
            path = ".".join(str(x) for x in e.get("path") or [])
            out.append(str(e.get("message"))[:300] + (f" (path {path})" if path else ""))
        else:
            out.append(str(e)[:300])
    return "; ".join(out)


def gql(query):
    try:
        r = http("POST", GQL, key(), {"query": query})
    except urllib.error.HTTPError as e:          # api.runpod.io answers a rejected query with 4xx and an errors body: show it
        try:
            body = json.loads(e.read().decode("utf-8", "replace"))
        except Exception:          # noqa: BLE001
            body = None
        detail = gql_errors_text((body or {}).get("errors")) if isinstance(body, dict) else ""
        raise GqlError(f"GraphQL: HTTP {e.code}" + (f": {detail}" if detail else " (no readable error body)"), e.code) from None
    if r.get("errors"):         # messages only: an answer's data could hold account details
        raise GqlError("GraphQL: " + gql_errors_text(r["errors"]))
    return r["data"]


def balance():
    return float(gql("query { myself { clientBalance } }")["myself"]["clientBalance"])


def gpu_list():
    """Secure Cloud on-demand offers, cheapest first. Spot skipped: an interruption wastes the run."""
    q = """query { gpuTypes { id memoryInGb
        lowestPrice(input: {gpuCount: 1, secureCloud: true}) { stockStatus uninterruptablePrice } } }"""
    rows = []
    for g in gql(q)["gpuTypes"]:
        lp = g.get("lowestPrice")
        if lp and lp.get("uninterruptablePrice"):
            rows.append({"id": g["id"], "vram": g.get("memoryInGb") or 0, "price": lp["uninterruptablePrice"], "stock": lp.get("stockStatus")})
    return sorted(rows, key=lambda r: r["price"])


def plan(rows):
    """Cheapest first, then a faster class if one is on offer: a second card of the same class says little."""
    ok = [r for r in rows if r["price"] <= MAX_PRICE and r["vram"] >= MIN_VRAM_GB and r["stock"] in ("High", "Medium", "Low")]
    return ok[:1] + sorted(ok[1:], key=lambda r: (SECOND_CHOICE.index(r["id"]) if r["id"] in SECOND_CHOICE else 9, r["price"]))


def dryrun():
    print(f"balance USD {balance():.4f}")
    rows = gpu_list()
    for r in rows:
        if r["price"] <= 1.0:
            print(f"{r['price']:.3f} {r['vram']:>3} GB stock {r['stock']} {r['id']}")
    print("plan:", [(r["id"], r["price"]) for r in plan(rows)][:MAX_CARDS])
    gql(PORTS_QUERY)     # checks the query against RunPod's schema before a pod depends on it
    pods = list_pods()
    print("pods on the account:", len(pods), "named", POD_NAME + ":", sum(p.get("name") == POD_NAME for p in pods))
    return 0


# ------------------------------------------------------------------ what the pod gets
def prepare():
    """Code and the three songs on this runner, and a throwaway SSH key that dies with it."""
    subprocess.run(["git", "archive", "--format=tar.gz", "-o", "code.tgz", "HEAD", "constraints-lean.txt", "tools/qa/gpu_test",
                    "src/djai/__init__.py", "src/djai/lean"], check=True)
    pats = [x for n in SONGS for x in ("--pattern", f"{n}-*.mp3")]
    subprocess.run(["gh", "release", "download", INPUT_TAG, "-R", REPO, "--dir", "songs", *pats], check=True)
    d = tempfile.mkdtemp()
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", f"{d}/k"], check=True)
    return f"{d}/k", Path(f"{d}/k.pub").read_text().strip()


class Box:
    """The pod, or the rehearsal container, over SSH. Its host key cannot be checked: the host is new each time. What
    crosses is code, test songs and numbers, never a credential."""
    def __init__(self, k, host, port):
        self.target = f"root@{host}"
        self.o = ["-i", k, "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                  "-o", "ConnectTimeout=15", "-o", "LogLevel=ERROR"]
        self.port = str(port)

    def ssh(self, cmd):
        try:
            return subprocess.run(["ssh", *self.o, "-p", self.port, self.target, cmd], capture_output=True, timeout=120).returncode == 0
        except subprocess.TimeoutExpired:
            return False

    def push(self, *paths):
        return subprocess.run(["scp", *self.o, "-P", self.port, "-r", *paths, f"{self.target}:{IN}/"], capture_output=True, timeout=600).returncode == 0

    def results(self):
        """The newest numbers, or None: a lost copy is not a reason to stop a paid run."""
        with tempfile.TemporaryDirectory() as d:
            try:
                r = subprocess.run(["scp", *self.o, "-P", self.port, f"{self.target}:{IN}/results.json", f"{d}/r.json"], capture_output=True, timeout=120)
                return json.loads(Path(f"{d}/r.json").read_text()) if r.returncode == 0 else None
            except (subprocess.TimeoutExpired, ValueError):
                return None


def show(res, seen):
    for k, v in res.get("steps", {}).items():
        if k not in seen:
            seen.add(k)
            print(" ", k, {x: v[x] for x in ("step_s", "rc", "min_per_audio_min", "score", "peak_rss_mb", "gpu_mem_peak_mb", "skipped") if x in v}, flush=True)


def drive(box, limit_s, gone=lambda: False):
    """Push the work, follow the results. Returns (results, why it ended, seconds until SSH answered)."""
    start = time.time()
    while not box.ssh(f"test -d {IN}"):
        if time.time() - start > BOOT_LIMIT_S:
            return None, "no SSH within the boot limit", None
        if gone():
            return None, "pod vanished", None
        time.sleep(10)
    ready = round(time.time() - start)
    if not box.push("code.tgz", "songs") or not box.ssh(f"touch {IN}/go"):
        return None, "push failed", ready
    res, seen = None, set()
    while True:
        time.sleep(30)
        res = box.results() or res
        if res:
            show(res, seen)
            if res.get("state") in ("done", "failed"):
                box.ssh(f"touch {IN}/fetched")
                return res, res["state"], ready
        if time.time() - start > limit_s:
            return res, "time limit", ready
        if gone():
            return res, "pod vanished", ready


# ------------------------------------------------------------------ pods
def list_pods():
    """Every pod as {id, name, desiredStatus}. REST first (rest.runpod.io); if that host does not resolve, the GraphQL API
    (api.runpod.io, which answers the balance and GPU reads on the same runners). Both unreachable: HostUnreachable naming both."""
    try:
        return rest("GET", "/pods")
    except HostUnreachable as e:
        print(f"::warning::{e.host} unreachable; listing pods through GraphQL (api.runpod.io)")
        try:
            return gql("query { myself { pods { id name desiredStatus } } }")["myself"]["pods"] or []
        except HostUnreachable as e2:
            raise HostUnreachable(f"{e.host} and {e2.host}") from e2


def pod_gone(pid):
    try:
        return not any(p.get("id") == pid for p in list_pods())
    except OSError:     # an API hiccup says nothing about the pod (HTTPError and URLError are OSErrors)
        return False


def is_not_found(e) -> bool:
    """RunPod's answer for a pod that no longer exists (it deletes itself when its entry ends): 404 on REST, 'pod not found' on GraphQL."""
    return getattr(e, "code", None) == 404 or "not found" in str(e).lower()


def terminate_call(pid):
    """One termination request: REST DELETE, or GraphQL podTerminate when rest.runpod.io does not resolve. A pod that is already gone
    (self-deleted at the end of its entry, run 47260706057) is the goal reached, not an error."""
    try:
        try:
            rest("DELETE", f"/pods/{pid}")
        except HostUnreachable:
            gql('mutation { podTerminate(input: {podId: "%s"}) }' % pid.replace('"', ""))
    except (OSError, RuntimeError) as e:
        if is_not_found(e):
            print("terminate: the pod is already gone")
            return
        raise


def terminate(pid):
    """DELETE by id, then confirm it has gone. True when gone."""
    for _ in range(6):
        try:
            terminate_call(pid)
        except (OSError, RuntimeError) as e:          # an API hiccup or a GraphQL error: the check below decides
            print("terminate answered", getattr(e, "code", type(e).__name__))
        SLEEP(10)
        if pod_gone(pid):
            return True
    return False


def ssh_from_runtime(runtime):
    """(ip, public port for 22) from a pod's `runtime` object, or None. `runtime` is null while the pod boots; ports may be null or partial."""
    for x in (runtime or {}).get("ports") or []:
        if x.get("privatePort") == 22 and x.get("isIpPublic") and x.get("ip") and x.get("publicPort"):
            return x["ip"], x["publicPort"]
    return None


def gql_ssh_address(pid):
    """The same address through api.runpod.io (rest.runpod.io does not resolve on GitHub's runners): the `pod` query, and the
    `myself { pods }` list that earlier runs have used if the `pod` query is refused. None while the pod has no public port yet."""
    try:
        pod = gql(POD_QUERY % str(pid).replace('"', ""))["pod"]
        return ssh_from_runtime((pod or {}).get("runtime"))
    except RuntimeError as e:          # GqlError: the query was refused; do not give up on the address, use the list
        print("pod query refused, using the pod list:", str(e)[:200])
    for q in gql(PORTS_QUERY)["myself"]["pods"] or []:
        if q.get("id") == pid:
            return ssh_from_runtime(q.get("runtime"))
    return None


def ssh_address(pid, limit_s):
    """Public IP and port for 22, once RunPod has them. REST when rest.runpod.io resolves, else GraphQL."""
    t = time.time()
    while time.time() - t < limit_s:
        try:
            try:
                p = rest("GET", f"/pods/{pid}")
            except HostUnreachable:
                addr = gql_ssh_address(pid)
                if addr:
                    return addr
            else:
                port = (p.get("portMappings") or {}).get("22")
                if p.get("publicIp") and port:
                    return p["publicIp"], port
                for q in gql(PORTS_QUERY)["myself"]["pods"]:
                    if q["id"] == pid:
                        addr = ssh_from_runtime(q.get("runtime"))
                        if addr:
                            return addr
        except (OSError, RuntimeError) as e:
            print("address not readable yet:", type(e).__name__, str(e)[:200])
        SLEEP_POLL(15)
    return None


def run_card(i, g, k, pub):
    """One pod on one card, from create to confirmed termination. Returns the record."""
    body = {"name": POD_NAME, "imageName": IMAGE, "gpuTypeIds": [g["id"]], "gpuCount": 1, "cloudType": CLOUD, "interruptible": False,
            "containerDiskInGb": 40, "volumeInGb": 0, "ports": ["22/tcp"], "minVCPUPerGPU": 4, "minRAMPerGPU": 16,
            "dockerEntrypoint": ["/bin/bash", "-c"], "dockerStartCmd": [BOOT],
            "env": {"PUBLIC_KEY": pub, "POD_EXPIRES_AT": str(int(time.time() + POD_LIMIT_S)), "POD_DEADLINE_S": str(POD_LIMIT_S - 15 * 60), "SECOND_CARD": "1"}}
    try:
        pod = rest("POST", "/pods", body)
    except urllib.error.HTTPError as e:     # no capacity and the like: no pod exists, so no charge
        print(f"{g['id']}: create answered {e.code} {e.read()[:300]!r}; trying the next card")
        return None
    created = time.time()
    pid = pod["id"]
    rate = float(pod.get("adjustedCostPerHr") or pod.get("costPerHr") or g["price"])
    rec = {"gpu": g["id"], "cloud": CLOUD, "listed_price": g["price"], "cost_per_hr": rate, "pod_id": pid, "vram_gb_listed": g["vram"]}
    print(f"pod {pid} on {g['id']} at {rate} USD/h", flush=True)
    res, why = None, None
    try:
        if rate > MAX_PRICE or (pod.get("volumeInGb") or 0) > 0 or pod.get("networkVolume"):
            why = "refused: price or storage is not what was asked for"
        else:
            addr = ssh_address(pid, BOOT_LIMIT_S)
            rec["address_s"] = round(time.time() - created)
            if not addr:
                why = "no public SSH address within the boot limit"
            else:
                res, why, rec["ssh_ready_s"] = drive(Box(k, *addr), POD_LIMIT_S - 240, lambda: pod_gone(pid))
        if why == "done":
            t = time.time()     # does the backstop work? Its own proof, for about a cent
            while time.time() - t < 120:
                if pod_gone(pid):
                    rec["self_deleted_after_s"] = round(time.time() - t)
                    break
                time.sleep(10)
    finally:
        rec["terminated_confirmed"] = terminate(pid)
        rec["billed_s_estimate"] = round(time.time() - created)
        rec["cost_estimate_usd"] = round((rate + DISK_USD_PER_HR) * rec["billed_s_estimate"] / 3600, 4)
        rec["ended"] = why
        rec["results"] = res
        OUT.mkdir(exist_ok=True)
        (OUT / f"card-{i}.json").write_text(json.dumps(rec, indent=1))
        print(f"pod {pid} ended: {why}; {rec['billed_s_estimate']} s, about {rec['cost_estimate_usd']} USD; gone: {rec['terminated_confirmed']}", flush=True)
    return rec


def run():
    baseline = float(os.environ["BASELINE_BALANCE"])       # read from the dry run, pinned in the workflow
    opening = balance()
    print(f"balance USD {opening:.4f}, baseline {baseline:.4f}")
    if opening < 1.0:
        print("STOP: the account has no usable balance")
        return 1
    cards = plan(gpu_list())
    if not cards:
        print(f"STOP: no Secure Cloud card at or under {MAX_PRICE} USD/h with stock and {MIN_VRAM_GB} GB")
        return 1
    k, pub = prepare()
    done, ran, ledger = 0, set(), 0.0
    for g in cards:
        if done >= MAX_CARDS or g["id"] in ran:
            continue
        spent = max(baseline - balance(), ledger)
        worst = (g["price"] + DISK_USD_PER_HR) * POD_LIMIT_S / 3600
        if spent + worst > SPEND_CAP:
            print(f"STOP: spent {spent:.2f} + worst case {worst:.2f} would pass {SPEND_CAP}")
            break
        rec = run_card(done, g, k, pub)
        if not rec:
            continue
        ran.add(g["id"])
        done += 1
        ledger += rec["cost_estimate_usd"]
        if rec["ended"] != "done":
            print("STOP: read why before spending more")
            return 1
    closing = balance()
    print(f"balance USD {closing:.4f}; difference from baseline {baseline - closing:.4f} (the balance can lag)")
    OUT.mkdir(exist_ok=True)
    (OUT / "balance.json").write_text(json.dumps({"baseline": baseline, "opening": opening, "closing_may_lag": closing}))
    return 0 if done else 1


def rehearse():
    """The pod's exact start command and image, on this runner's CPU, 15 s of one song. No RunPod call."""
    k, pub = prepare()
    env = {"PUBLIC_KEY": pub, "POD_EXPIRES_AT": str(int(time.time() + 3000)), "POD_DEADLINE_S": "2400", "SHORT": "15",
           "FORCE_TORCH_INDEX": "cu132", "ENV_ONLY": "1"}
    args = ["docker", "run", "-d", "--name", "gpu-rehearsal", "-p", "127.0.0.1:2222:22"] + [x for n in env for x in ("-e", n)]
    subprocess.run(args + ["--entrypoint", "/bin/bash", IMAGE, "-c", BOOT], env={**os.environ, **env}, check=True, stdout=subprocess.DEVNULL)
    try:
        res, why, ready = drive(Box(k, "127.0.0.1", 2222), 2800)
    finally:
        subprocess.run(["docker", "rm", "-f", "gpu-rehearsal"], capture_output=True)
    OUT.mkdir(exist_ok=True)
    (OUT / "rehearsal.json").write_text(json.dumps(res, indent=1))
    print("ended", why, "ssh ready after", ready, "s")
    print(json.dumps(res, indent=1)[:6000] if res else "no results")
    return 0 if why == "done" else 1


def cleanup():
    """Always. Terminates by name only ours, lists every pod as id, status and name, and fails on any still there."""
    bad = 0
    for p in list_pods():
        if p.get("name") == POD_NAME:
            print("terminating", p["id"], "gone:", terminate(p["id"]))
    for p in list_pods():
        print("pod", p.get("id"), p.get("desiredStatus"), p.get("name"))
        if p.get("desiredStatus") != "TERMINATED":
            bad += 1
            print("FAILURE: a pod is still on the account:", p.get("id"), p.get("name"))
    print("pods left:", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit({"dryrun": dryrun, "rehearse": rehearse, "run": run, "cleanup": cleanup}[sys.argv[1]]())
