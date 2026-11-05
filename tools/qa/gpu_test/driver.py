#!/usr/bin/env python3
"""GPU test, the side on the GitHub runner. It alone holds RUNPOD_API_KEY and it never prints it, the pods' `env` or a
raw API answer. Commands: dryrun (read-only), rehearse (the pod's script in the same image on this runner's CPU, no
RunPod spend), run (paid), cleanup (always)."""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

POD_NAME = "sonobolt-gpu-test"      # the only pods this file may touch
MAX_PRICE = 0.50                    # USD per hour. Nothing available under it: stop and report, never raise it here
MAX_CARDS = 2
POD_LIMIT_S = 90 * 60               # per card; the pod also deletes itself at this age
BOOT_LIMIT_S = 25 * 60              # no first results by then: stop the card
SPEND_CAP = 8.0                     # USD across all attempts, from BASELINE_BALANCE
DISK_USD_PER_HR = 0.01              # 40 GB container disk while running; gone at termination
MIN_VRAM_GB = 12
SECOND_CHOICE = ("NVIDIA GeForce RTX 4090", "NVIDIA GeForce RTX 3090 Ti", "NVIDIA GeForce RTX 3090")
IMAGE = "runpod/pytorch:1.6.0-cu1281-torch2130-ubuntu2204"
INPUT_TAG = "djai-private-playlist24-inputs-20261015"
SONGS = ("06", "19", "22")
REST, GQL = "https://rest.runpod.io/v1", "https://api.runpod.io/graphql"
REPO = os.environ.get("GITHUB_REPOSITORY", "ahmadmhdnabilalzain-bot/djai-engine")
RUN_ID = os.environ.get("GITHUB_RUN_ID", "local")
TMP_TAG = "gpu-test-tmp-"
OUT = Path("gpu-test-out")

# The pod's whole start command. It deletes itself at POD_EXPIRES_AT whatever happens to this runner; the age survives
# a container restart. It stays asleep after its work rather than exit, because RunPod restarts a container that exits.
BOOT = r'''
self_delete() { [ -n "$RUNPOD_POD_ID" ] && { runpodctl pod delete "$RUNPOD_POD_ID" || runpodctl remove pod "$RUNPOD_POD_ID"; }; }
( sleep $(( POD_EXPIRES_AT - $(date +%s) )); self_delete ) &
cd /root && curl -fsSL -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/octet-stream" \
  "https://api.github.com/repos/$GH_REPO/releases/assets/$CODE_ASSET" -o code.tgz && tar xzf code.tgz && \
  python3 tools/qa/gpu_test/pod.py
self_delete
[ -n "$RUNPOD_POD_ID" ] && sleep infinity
exit 0
'''


def http(method, url, token, body=None, headers=None, raw=False):
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    h = {"Authorization": f"Bearer {token}", "User-Agent": "gpu-test", **(headers or {})}
    if data is not None and "Content-Type" not in h:
        h["Content-Type"] = "application/json"
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h, method=method), timeout=120) as r:
        got = r.read()
    return got if raw else (json.loads(got) if got else None)


def key():
    return os.environ["RUNPOD_API_KEY"]


def gh(method, path, **kw):
    return http(method, f"https://api.github.com/repos/{REPO}{path}", os.environ["GH_TOKEN"],
                headers={"Accept": "application/vnd.github+json"}, **kw)


def rest(method, path, body=None):
    return http(method, REST + path, key(), body)


def gql(query):
    r = http("POST", GQL, key(), {"query": query})
    if r.get("errors"):         # messages only: an answer's data could hold account details
        raise RuntimeError("GraphQL: " + "; ".join(str(e.get("message"))[:200] for e in r["errors"]))
    return r["data"]


def balance():
    return float(gql("query { myself { clientBalance } }")["myself"]["clientBalance"])


def gpu_list():
    """On-demand offers, one row per card and cloud, cheapest first. Spot skipped: an interruption wastes the run."""
    q = """query { gpuTypes { id displayName memoryInGb
        sec: lowestPrice(input: {gpuCount: 1, secureCloud: true}) { stockStatus uninterruptablePrice }
        com: lowestPrice(input: {gpuCount: 1, secureCloud: false}) { stockStatus uninterruptablePrice } } }"""
    rows = []
    for g in gql(q)["gpuTypes"]:
        for cloud, lp in (("SECURE", g.get("sec")), ("COMMUNITY", g.get("com"))):
            if lp and lp.get("uninterruptablePrice"):
                rows.append({"id": g["id"], "vram": g.get("memoryInGb") or 0, "cloud": cloud,
                             "price": lp["uninterruptablePrice"], "stock": lp.get("stockStatus")})
    return sorted(rows, key=lambda r: r["price"])


def suitable(rows):
    return [r for r in rows if r["price"] <= MAX_PRICE and r["vram"] >= MIN_VRAM_GB and r["stock"] in ("High", "Medium", "Low")]


def plan(rows):
    """First the cheapest Secure card: the tier a customer's song would use, so its price is the one pricing needs.
    Then a faster class if one is on offer, since a second card of the same class says little; else the next cheapest."""
    ok = suitable(rows)
    first = [r for r in ok if r["cloud"] == "SECURE"][:1]
    rest_ = [r for r in ok if not first or r["id"] != first[0]["id"]]
    return first + sorted(rest_, key=lambda r: (SECOND_CHOICE.index(r["id"]) if r["id"] in SECOND_CHOICE else 9, r["price"]))


def dryrun():
    print(f"balance USD {balance():.4f}")
    rows = gpu_list()
    for r in rows:
        if r["price"] <= 1.0:
            print(f"{r['price']:.3f} {r['cloud']:9} {r['vram']:>3} GB stock {r['stock']} {r['id']}")
    print("plan:", [(r["id"], r["cloud"], r["price"]) for r in plan(rows)][:MAX_CARDS + 2])
    pods = rest("GET", "/pods")
    print("pods on the account:", len(pods), "named", POD_NAME + ":", sum(p.get("name") == POD_NAME for p in pods))
    return 0


# ------------------------------------------------------------------ the temporary draft release
def prepare():
    """Draft release holding the code; returns the env every pod gets."""
    code = "code.tgz"
    with open(code, "wb") as f:
        subprocess.run(["git", "archive", "--format=tar.gz", "HEAD", "constraints-lean.txt", "tools/qa/gpu_test",
                        "src/djai/__init__.py", "src/djai/lean"], check=True, stdout=f)
    rel = gh("POST", "/releases", body={"tag_name": f"{TMP_TAG}{RUN_ID}", "name": f"gpu test temp {RUN_ID}", "draft": True})
    up = http("POST", f"https://uploads.github.com/repos/{REPO}/releases/{rel['id']}/assets?name={code}",
              os.environ["GH_TOKEN"], Path(code).read_bytes(), {"Content-Type": "application/gzip"})
    inputs = next(r for r in gh("GET", "/releases?per_page=100") if r["tag_name"] == INPUT_TAG and r["draft"])
    ids, page = {}, 1
    while len(ids) < len(SONGS):
        got = gh("GET", f"/releases/{inputs['id']}/assets?per_page=100&page={page}")
        if not got:
            raise RuntimeError("test songs not found in the input release")
        ids.update({a["name"][:2]: a["id"] for a in got if a["name"][:2] in SONGS and a["name"].endswith(".mp3")})
        page += 1
    return {"GH_TOKEN": os.environ["GH_TOKEN"], "GH_REPO": REPO, "RELEASE_ID": str(rel["id"]), "CODE_ASSET": str(up["id"]),
            "SONG_ASSETS": json.dumps(ids)}


def fetch_results(release_id, name):
    """The newest results asset, or None; never fatal, the pod may be between delete and upload."""
    try:
        for a in gh("GET", f"/releases/{release_id}/assets?per_page=100"):
            if a["name"] == name:
                got = http("GET", f"https://api.github.com/repos/{REPO}/releases/assets/{a['id']}", os.environ["GH_TOKEN"],
                           headers={"Accept": "application/octet-stream"}, raw=True)
                return json.loads(got)
    except Exception as e:      # noqa: BLE001
        print("results not readable yet:", type(e).__name__)
    return None


def show(res, seen):
    for k, v in res.get("steps", {}).items():
        if k not in seen:
            seen.add(k)
            print(" ", k, {x: v[x] for x in ("step_s", "rc", "min_per_audio_min", "score", "peak_rss_mb", "gpu_mem_peak_mb", "skipped") if x in v}, flush=True)


# ------------------------------------------------------------------ pods
def pod_gone(pid):
    return not any(p.get("id") == pid for p in rest("GET", "/pods"))


def terminate(pid):
    """DELETE by id, then confirm it has gone. True when gone."""
    for _ in range(6):
        try:
            rest("DELETE", f"/pods/{pid}")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                print("terminate answered", e.code)
        time.sleep(10)
        if pod_gone(pid):
            return True
    return False


def run_card(i, g, env):
    """One pod on one card, from create to confirmed termination. Returns the record."""
    name = f"results-{i}.json"
    body = {"name": POD_NAME, "imageName": IMAGE, "gpuTypeIds": [g["id"]], "gpuCount": 1, "cloudType": g["cloud"],
            "interruptible": False, "containerDiskInGb": 40, "volumeInGb": 0, "ports": [], "minVCPUPerGPU": 4, "minRAMPerGPU": 16,
            "dockerEntrypoint": ["/bin/bash", "-c"], "dockerStartCmd": [BOOT],
            "env": {**env, "RESULT_NAME": name, "POD_EXPIRES_AT": str(int(time.time() + POD_LIMIT_S)),
                    "POD_DEADLINE_S": str(POD_LIMIT_S - 8 * 60)}}
    pod = rest("POST", "/pods", body)
    created = time.time()
    pid = pod["id"]
    rate = float(pod.get("adjustedCostPerHr") or pod.get("costPerHr") or g["price"])
    rec = {"gpu": g["id"], "cloud": g["cloud"], "listed_price": g["price"], "cost_per_hr": rate, "pod_id": pid, "vram_gb_listed": g["vram"]}
    print(f"pod {pid} on {g['id']} at {rate} USD/h", flush=True)
    res, seen, why = None, set(), None
    try:
        if rate > MAX_PRICE or (pod.get("volumeInGb") or 0) > 0 or pod.get("networkVolume"):
            why = "refused: price or storage is not what was asked for"
        while not why:
            time.sleep(30)
            age = time.time() - created
            res = fetch_results(env["RELEASE_ID"], name) or res
            if res:
                show(res, seen)
                rec["first_result_s"] = rec.get("first_result_s") or round(age)
                if res.get("state") in ("done", "failed"):
                    why = res["state"]
            if not why and age > POD_LIMIT_S - 60:
                why = "pod time limit"
            if not why and not res and age > BOOT_LIMIT_S:
                why = "no results from the pod within the boot limit"
            if not why and pod_gone(pid):
                why = "pod vanished"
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
        print(f"STOP: nothing at or under {MAX_PRICE} USD/h with stock and {MIN_VRAM_GB} GB")
        return 1
    env = prepare()
    done, ran, ledger = 0, set(), 0.0
    for g in cards:
        if done >= MAX_CARDS or g["id"] in ran:
            continue
        spent = max(baseline - balance(), ledger)
        worst = (g["price"] + DISK_USD_PER_HR) * POD_LIMIT_S / 3600
        if spent + worst > SPEND_CAP:
            print(f"STOP: spent {spent:.2f} + worst case {worst:.2f} would pass {SPEND_CAP}")
            break
        try:
            rec = run_card(done, g, env)
        except urllib.error.HTTPError as e:     # no capacity and the like: no pod exists, so no charge
            print(f"{g['id']}: create answered {e.code}; trying the next card")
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
    env = {**prepare(), "RESULT_NAME": "results-r.json", "POD_EXPIRES_AT": str(int(time.time() + 3000)),
           "POD_DEADLINE_S": "2400", "SHORT": "15", "FORCE_TORCH_INDEX": "cu132"}
    args = ["docker", "run", "--rm"] + [x for k in env for x in ("-e", k)] + ["--entrypoint", "/bin/bash", IMAGE, "-c", BOOT]
    rc = subprocess.run(args, env={**os.environ, **env}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
    res = fetch_results(env["RELEASE_ID"], "results-r.json")
    OUT.mkdir(exist_ok=True)
    (OUT / "rehearsal.json").write_text(json.dumps(res, indent=1))
    print("container exit", rc, "state", res and res.get("state"))
    print(json.dumps(res, indent=1)[:6000] if res else "no results")
    return 0 if res and res.get("state") == "done" else 1


def cleanup():
    """Always. Terminates by name only ours, lists every pod as id, status and name, and fails on any still there."""
    bad = 0
    if os.environ.get("RUNPOD_API_KEY"):
        for p in rest("GET", "/pods"):
            if p.get("name") == POD_NAME:
                print("terminating", p["id"], "gone:", terminate(p["id"]))
        for p in rest("GET", "/pods"):
            print("pod", p.get("id"), p.get("desiredStatus"), p.get("name"))
            if p.get("desiredStatus") != "TERMINATED":
                bad += 1
                print("FAILURE: a pod is still on the account:", p.get("id"), p.get("name"))
        print("pods left:", bad)
    if os.environ.get("GH_TOKEN"):
        for r in gh("GET", "/releases?per_page=100"):
            if r["draft"] and r["tag_name"].startswith(TMP_TAG):
                gh("DELETE", f"/releases/{r['id']}")
                print("deleted temporary draft release", r["tag_name"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit({"dryrun": dryrun, "rehearse": rehearse, "run": run, "cleanup": cleanup}[sys.argv[1]]())
