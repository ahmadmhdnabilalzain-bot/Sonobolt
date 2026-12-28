#!/usr/bin/env python3
"""The RunPod calls, SSH box and pod start command that tools/runpod/runner.py is built on. The GitHub runner alone holds
RUNPOD_API_KEY and it never prints it, a pod's `env` or a raw API answer. Secure Cloud only: Community hosts are third
parties. (This folder began as a one-off GPU speed test; its own run went with the separator it measured.)"""
import json
import os
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CLOUD = "SECURE"                    # never COMMUNITY: third-party hosts must not get the owner's songs
REPO = os.environ.get("GITHUB_REPOSITORY", "ahmadmhdnabilalzain-bot/Sonobolt")
IN = "/root/in"
REST = "https://rest.runpod.io/v1"
GQL = "https://api.runpod.io/graphql"
PORTS_QUERY = "query { myself { pods { id runtime { ports { ip isIpPublic privatePort publicPort } } } } }"
# One pod's runtime ports (RunPod's documented `pod` query; introspection is off on api.runpod.io, so it cannot be checked ahead).
# `runtime` is null while the pod boots.
POD_QUERY = 'query { pod(input: {podId: "%s"}) { id desiredStatus runtime { uptimeInSeconds ports { ip isIpPublic privatePort publicPort type } } } }'

# The pod's whole start command. It deletes itself at POD_EXPIRES_AT whatever happens to this runner; the age survives
# a container restart. The runner appends what the pod does once SSH is up.
BOOT = r'''
self_delete() { [ -n "$RUNPOD_POD_ID" ] && { runpodctl pod delete "$RUNPOD_POD_ID" || runpodctl remove pod "$RUNPOD_POD_ID" ||   curl -s https://api.runpod.io/graphql -H "Authorization: Bearer $RUNPOD_API_KEY" -H 'Content-Type: application/json'     -d "{\"query\":\"mutation { podTerminate(input: {podId: \\\"$RUNPOD_POD_ID\\\"}) }\"}"; }; }
( sleep $(( POD_EXPIRES_AT - $(date +%s) )); self_delete ) &
mkdir -p ~/.ssh /etc/ssh/sshd_config.d /run/sshd && chmod 700 ~/.ssh && echo "$PUBLIC_KEY" > ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys
command -v sshd >/dev/null || { apt-get update -qq; apt-get install -y -qq openssh-server; }
ssh-keygen -A
echo 'PasswordAuthentication no' > /etc/ssh/sshd_config.d/00-key-only.conf
service ssh start || /usr/sbin/sshd
mkdir -p /root/in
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
