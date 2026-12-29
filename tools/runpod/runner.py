#!/usr/bin/env python3
"""Generic RunPod runner, the GitHub-runner side of .github/workflows/runpod-run.yml.

It runs one job from the allow-list tools/runpod/jobs.json on one Secure Cloud pod, with the safety rules of
tools/qa/gpu_test/driver.py (imported, not copied): RUNPOD_API_KEY and GH_TOKEN stay on this runner and are never
printed; the pod gets neither, only a throwaway SSH key's public half; it deletes itself at a fixed time whatever
happens here; cleanup terminates our pods by name. Code goes to the pod as a `git archive` of the job's `ship` paths.
What comes back: small text files (numbers, logs) as the workflow artifact; files matching the job's weights_globs to
its private DRAFT release (as gpu_test reads its inputs from one); anything else (audio, stems) is listed and dropped.

Money (tools/runpod/budget.json): at most min(max_usd, per_run_cap_usd, 6.00) a run, and at most total_cap_usd in all,
held as a balance floor (the balance before the first paid run minus the total). A pod's life is cut so its worst case,
(price + disk) x hours, stays within min(max_usd, balance - floor); no pod when that leaves under 30 minutes.

Commands: check (allow-list, no secret), dryrun (read-only), rehearse (the pod script on this runner's CPU, no RunPod
spend), run (paid; main only), cleanup (always; ends our pods, only reports other pods), sweep (scheduled; ends our pods
past their deadline), mirror (a zip of runpod-out to the private draft release djai-private-runpod-out). Exit codes:
0 done, 1 failed (also when the job's entry exits non-zero: a required step failed), 2 refused. After the pod's outputs
come back, their summaries (status.json, steps.jsonl, ...) are printed into the log.

A pod's name is POD_PREFIX + job + "-" + the epoch second it deletes itself, so a sweep needs no creation time.
"""
from __future__ import annotations

import fnmatch
import importlib.util
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("gpu_test_driver", HERE.parent / "qa/gpu_test/driver.py")
D = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D)
_pspec = importlib.util.spec_from_file_location("runpod_public", HERE / "public.py")
PUB = importlib.util.module_from_spec(_pspec)
_pspec.loader.exec_module(PUB)

POD_PREFIX = "sonobolt-run-"          # cleanup touches only pods whose name starts with this
HARD_MAX_PER_RUN = 6.00               # the owner's per-run cap; budget.json cannot raise it
MIN_POD_S = 30 * 60
SAFETY_S = 5 * 60                     # off the money-derived life: billing granularity, termination lag
BOOT_LIMIT_S = 15 * 60
JOB_LIMIT_S = 340 * 60                # the paid step's timeout in the workflow
FETCH_S = 10 * 60                     # time kept at the end of a pod's life to copy its outputs back
DISK_USD_PER_GB_MONTH = 0.10          # RunPod container disk while running (120 GB ~ US$0.02/h)
TEXT_EXT = {".json", ".jsonl", ".txt", ".log", ".csv", ".tsv", ".md", ".yaml", ".yml"}
TEXT_MAX_BYTES, ARTIFACT_MAX_BYTES = 5 << 20, 50 << 20
ASSET_MAX_BYTES = 2 << 30             # GitHub's per-asset limit
OUT = Path("runpod-out")                  # PUBLIC: printed and uploaded as the workflow artifact (public.py)
PRIVATE = Path("runpod-private")          # the full text outputs, for the private draft release only
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
RELEASE = re.compile(r"djai-private-[a-z0-9-]{1,80}")
VERSION = re.compile(r"[a-z0-9][a-z0-9-]{0,19}")
SONGS = re.compile(r"[0-9]{1,3}(,[0-9]{1,3}){0,99}")          # workflow input `songs`: order numbers, only for jobs with takes_songs
REPO = D.REPO
# The job's own summaries, printed into the workflow log after a run (a reader that cannot open artifact storage still
# sees what passed), at most DIGEST_MAX_BYTES in all; and the release that holds a zip of each run's text outputs.
DIGEST_FILES = ("status.json", "steps.jsonl", "fetch_summary.json", "gate0_summary.json", "gate0_skipped.json",
                "clips_skipped.json", "preflight.json", "resume_check.json", "train_summary.json", "pilot_summary.json", "gpu.txt",
                "splitter_bench.json", "equal.json", "scoreboard_heldout.md", "scoreboard.md", "scoreboard_parts.md", "tune.md", "batch.json")
DIGEST_MAX_BYTES = 60_000
OUT_RELEASE = "djai-private-runpod-out"


# What RunPod says when a card has no free machine (HTTP 500 from POST /pods, same text as gpu_test/driver.py meets).
# Only this answer means "no pod exists, try the next card"; any other failure may have created a pod.
NO_CAPACITY = ("no instances currently available", "no longer any instances available", "there are no instances")


class Refused(Exception):
    """A precondition failed before anything was started or spent."""


class CreateFailed(Exception):
    """POST /pods failed in a way that may still have created (and be billing) a pod. Our pods were terminated."""


def no_capacity(e) -> bool:
    """True for RunPod's no-capacity answer. Reads the error body; never prints it."""
    try:
        body = e.read().decode("utf-8", "replace").lower()
    except Exception:          # noqa: BLE001
        return False
    return any(m in body for m in NO_CAPACITY)


class GraphqlNoCapacity(Exception):
    """The GraphQL create answered with RunPod's no-capacity text: no pod exists, so try the next card."""


# The GraphQL create (tools/runpod: used only when rest.runpod.io does not resolve, so the REST request was never sent).
# Field names are RunPod's GraphQL schema as we know it, NOT yet exercised against the live API: `gql_input_fields` asks the
# API itself (a read-only introspection query) and the create is refused, nothing sent, if one of them is missing.
GQL_INPUT = "PodFindAndDeployOnDemandInput"
GQL_CREATE_FIELDS = ("cloudType", "gpuCount", "volumeInGb", "containerDiskInGb", "minVcpuCount", "minMemoryInGb", "gpuTypeId",
                     "name", "imageName", "dockerArgs", "ports", "env")
GQL_POD_REQUIRED = ("id", "costPerHr")          # the price must be readable from the answer: an unknown price is refused


def gql_type_fields(type_name: str, kind: str = "inputFields", gql=None) -> set:
    """The field names RunPod's GraphQL API says a type has (read-only introspection)."""
    gql = gql or D.gql
    t = (gql('query { __type(name: "%s") { %s { name } } }' % (type_name, kind)) or {}).get("__type")
    return {f["name"] for f in (t or {}).get(kind) or []}


def gql_str(v: str) -> str:
    return json.dumps(str(v))          # a JSON string is a valid GraphQL string literal


def gql_create_mutation(body: dict, pod_fields: list[str]) -> str:
    """podFindAndDeployOnDemand with the REST body's content: same name, image, card, disk, ports, env, no volume.
    The pod's start command goes in `dockerArgs` as `/bin/bash -c <script>` (REST's dockerEntrypoint + dockerStartCmd)."""
    if body.get("volumeInGb"):
        raise RuntimeError("GraphQL create: the body asks for a volume; refused")
    script = shlex.quote(body["dockerStartCmd"][0])
    env = ", ".join("{key: %s, value: %s}" % (gql_str(k), gql_str(v)) for k, v in sorted(body["env"].items()))
    args = {"cloudType": "SECURE", "gpuCount": "1", "volumeInGb": "0", "containerDiskInGb": str(int(body["containerDiskInGb"])),
            "minVcpuCount": str(int(body.get("minVCPUPerGPU", 4))), "minMemoryInGb": str(int(body.get("minRAMPerGPU", 16))),
            "gpuTypeId": gql_str(body["gpuTypeIds"][0]), "name": gql_str(body["name"]), "imageName": gql_str(body["imageName"]),
            "dockerArgs": gql_str("/bin/bash -c " + script), "ports": gql_str(",".join(body["ports"])), "env": "[%s]" % env}
    inner = ", ".join(f"{k}: {v}" for k, v in args.items())
    return "mutation { podFindAndDeployOnDemand(input: {%s}) { %s } }" % (inner, " ".join(pod_fields))


def introspect(gql) -> tuple[set, set] | None:
    """(input field names, Pod field names), or None when RunPod's GraphQL answers the introspection query with an error
    (a 400 means the API does not serve introspection; nothing was created either way)."""
    try:
        return gql_type_fields(GQL_INPUT, "inputFields", gql), gql_type_fields("Pod", "fields", gql)
    except RuntimeError as e:
        print(f"::warning::GraphQL introspection unavailable ({str(e)[:300]}); creating without the field check", flush=True)
        return None


def create_via_graphql(body: dict, gql=None) -> dict:
    """Create the pod through api.runpod.io. Returns {id, costPerHr, volumeInGb, _via: "graphql"} (price as RunPod
    answered it; None when it did not). Raises GraphqlNoCapacity (no pod), or RuntimeError / OSError when the outcome is
    unclear or the call was refused (the caller sweeps our pods by name and stops)."""
    gql = gql or D.gql
    seen = introspect(gql)          # two reads; None when the API serves no introspection (the create itself then validates)
    have = {"volumeInGb"} if seen is None else seen[1]
    if seen is not None:
        missing = [f for f in GQL_CREATE_FIELDS if f not in seen[0]]
        if missing:
            raise RuntimeError(f"GraphQL create: {GQL_INPUT} has no field(s) {missing}; nothing was sent")
        no_pod_fields = [f for f in GQL_POD_REQUIRED if f not in have]
        if no_pod_fields:
            raise RuntimeError(f"GraphQL create: Pod has no field(s) {no_pod_fields}; nothing was sent")
    try:
        data = gql(gql_create_mutation(body, [*GQL_POD_REQUIRED, *(["volumeInGb"] if "volumeInGb" in have else [])]))
    except RuntimeError as e:
        if any(m in str(e).lower() for m in NO_CAPACITY):
            raise GraphqlNoCapacity(str(e)[:200]) from None
        raise
    pod = (data or {}).get("podFindAndDeployOnDemand")
    if not pod or not pod.get("id"):
        raise RuntimeError("GraphQL create answered without a pod id")
    print(f"pod {pod['id']} created through GraphQL (api.runpod.io)", flush=True)
    return {"id": pod["id"], "costPerHr": pod.get("costPerHr"), "volumeInGb": pod.get("volumeInGb") or 0, "_via": "graphql"}


def graphql_create_check(gql=None) -> dict:
    """Read-only: does RunPod's GraphQL API have the fields `create_via_graphql` uses? (introspection only, nothing created)"""
    gql = gql or D.gql
    seen = introspect(gql)
    if seen is None:
        return {"input_missing": [], "pod_missing": [], "ok": None, "note": "introspection not served; the create validates the request itself"}
    ins, pod = seen
    return {"input_missing": [f for f in GQL_CREATE_FIELDS if f not in ins], "pod_missing": [f for f in GQL_POD_REQUIRED if f not in pod],
            "ok": all(f in ins for f in GQL_CREATE_FIELDS) and all(f in pod for f in GQL_POD_REQUIRED)}


def create_pod(body: dict, rest=None, gql=None) -> dict:
    """POST /pods on rest.runpod.io. Only when that host did not resolve (HostUnreachable: the request never left this
    runner, so no pod can exist) the same pod is created through GraphQL. Any REST answer (no capacity, auth, 4xx, 5xx) or
    a timeout propagates unchanged, with today's handling in run_pod."""
    rest = rest or (lambda b: D.rest("POST", "/pods", b))
    try:
        return rest(body)
    except D.HostUnreachable as e:
        print(f"::warning::{e.host} unreachable; creating the pod through GraphQL (api.runpod.io)")
        return create_via_graphql(body, gql)


def is_ours(p) -> bool:
    return str(p.get("name", "")).startswith(POD_PREFIX)


def deadline_of(name: str) -> int | None:
    """The epoch second encoded at the end of one of our pod names, else None."""
    m = re.fullmatch(re.escape(POD_PREFIX) + r".*-(\d{10})", str(name))
    return int(m.group(1)) if m else None


# ------------------------------------------------------------------ allow-list
def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def safe_path(p) -> bool:
    return (isinstance(p, str) and p and not p.startswith(("/", "-")) and ".." not in Path(p).parts
            and re.fullmatch(r"[A-Za-z0-9_./-]+", p) is not None)


def validate_job(name: str, jobs: dict, exists=lambda path: True) -> dict:
    """The job's entry from the allow-list, checked. `exists(path)` says whether a git path is at the ref."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise Refused(f"job name {name!r} is not of the form [a-z0-9-]")
    job = (jobs.get("jobs") or {}).get(name)
    if job is None:
        raise Refused(f"job {name!r} is not in tools/runpod/jobs.json; allowed: {', '.join(sorted(jobs.get('jobs') or {}))}")
    ship, entry = job.get("ship") or [], job.get("entry")
    if not safe_path(entry) or not all(safe_path(p) for p in ship) or not ship:
        raise Refused(f"job {name}: entry and ship must be relative repository paths")
    if not any(entry == p or entry.startswith(p.rstrip("/") + "/") for p in ship):
        raise Refused(f"job {name}: the entry {entry} is not inside the shipped paths")
    gpus = job.get("gpus")
    if not isinstance(gpus, list) or not gpus or not all(isinstance(g, str) and g for g in gpus):
        raise Refused(f"job {name}: gpus must be a list of RunPod GPU type ids")
    checks = [(0 < float(job.get("max_price_per_hr", 0)) <= 2.0, "max_price_per_hr in (0, 2]"),
              (10 <= int(job.get("disk_gb", 0)) <= 500, "disk_gb in [10, 500]"),
              (0 < float(job.get("max_hours", 0)) <= 6, "max_hours in (0, 6]"),
              (int(job.get("min_vram_gb", 0)) >= 0, "min_vram_gb >= 0"),
              (4 <= int(job.get("min_vcpu", 4)) <= 32 and 16 <= int(job.get("min_ram_gb", 16)) <= 128,
               "min_vcpu in [4, 32] and min_ram_gb in [16, 128]"),
              (isinstance(job.get("image"), str) and re.fullmatch(r"[a-z0-9./_:-]+", job["image"] or ""), "image")]
    for ok, what in checks:
        if not ok:
            raise Refused(f"job {name}: {what}")
    rel = job.get("weights_release")
    if rel is not None and not RELEASE.fullmatch(rel):
        raise Refused(f"job {name}: weights_release must be named djai-private-...")
    inp = job.get("inputs")
    if inp is not None and (not RELEASE.fullmatch(str(inp.get("release", ""))) or not inp.get("patterns")):
        raise Refused(f"job {name}: inputs needs a djai-private-... release and patterns")
    if inp is not None and inp.get("member") is not None and not MEMBER.fullmatch(str(inp["member"])):
        raise Refused(f"job {name}: inputs.member must be one file name, like vocals.flac")
    for more in job.get("extra_inputs") or []:          # further private draft releases, same folder on the pod
        if not RELEASE.fullmatch(str(more.get("release", ""))) or not more.get("patterns"):
            raise Refused(f"job {name}: each of extra_inputs needs a djai-private-... release and patterns")
    vers = job.get("versions")
    if vers is not None and not (isinstance(vers, list) and vers and all(isinstance(v, str) and VERSION.fullmatch(v) for v in vers)):
        raise Refused(f"job {name}: versions must be a list of [a-z0-9-] names")
    vin = job.get("version_inputs")
    if vin is not None and (not rel or not isinstance(vin, dict) or set(vin) - set(vers or [])
                            or not all(isinstance(v, list) and v and all(isinstance(x, str) and x for x in v) for v in vin.values())):
        raise Refused(f"job {name}: version_inputs needs weights_release and patterns per listed version")
    pre = job.get("listen_release_prefix")
    if pre is not None and (not re.fullmatch(r"djai-private-[a-z0-9-]{1,60}", pre) or not job.get("listen_globs") or not vers):
        raise Refused(f"job {name}: listen_release_prefix needs djai-private-..., listen_globs and versions")
    missing = [p for p in [entry, *ship] if not exists(p)]
    if missing:
        raise Refused(f"job {name}: not at this ref: {', '.join(missing)}"
                      + (" (" + job["_note"] + ")" if job.get("_note") else ""))
    return {**job, "name": name}


def git_has(path: str) -> bool:
    return subprocess.run(["git", "cat-file", "-e", f"HEAD:{path}"], capture_output=True).returncode == 0


# ------------------------------------------------------------------ money
def disk_usd_per_hr(disk_gb: float) -> float:
    """Rounded up to the cent: 40 GB -> 0.01, 120 GB -> 0.02 (RunPod's figures)."""
    return math.ceil(disk_gb * DISK_USD_PER_GB_MONTH / 720 * 100) / 100


def run_cap(max_usd, budget: dict) -> float:
    """The cap for this run: min(max_usd, per_run_cap_usd, 6.00). Refuses a missing or out-of-range value."""
    try:
        v = float(max_usd)
    except (TypeError, ValueError):
        raise Refused("max_usd must be a number of US dollars, e.g. 2.50") from None
    limit = min(float(budget["per_run_cap_usd"]), HARD_MAX_PER_RUN)
    if not 0 < v <= limit or not math.isfinite(v):
        raise Refused(f"max_usd {max_usd} must be above 0 and at most {limit:.2f}")
    return v


def floor_of(budget: dict, balance: float | None = None) -> float:
    """The committed balance floor. Unset or negative: refused, with the value to commit when the balance is known."""
    f = budget.get("balance_floor_usd")
    total = float(budget["total_cap_usd"])
    if f is None:
        hint = (f" After the read-only reading, and only if no paid run has happened under this budget, commit "
                f"balance_floor_usd = max(0, {balance:.4f} - {total:.2f}) = {max(0.0, balance - total):.4f} in tools/runpod/budget.json "
                f"on main." if balance is not None else "")
        raise Refused("balance_floor_usd is not set in tools/runpod/budget.json." + hint)
    f = float(f)
    if f < 0:
        raise Refused(f"balance_floor_usd {f:.4f} is below zero; it is max(0, balance - {total:.0f}) (DJAI-246)")
    return f


def room_usd(max_usd: float, balance: float, floor: float, budget: dict) -> float:
    """What this run may spend: min(max_usd, balance - floor, total cap)."""
    return max(0.0, min(max_usd, balance - floor, float(budget["total_cap_usd"])))


def pod_life_s(rate: float, disk_rate: float, room: float, max_hours: float, job_left_s: float) -> int:
    """Seconds of pod life such that (rate + disk_rate) x hours <= room, within the job's own limits."""
    money_s = room / (rate + disk_rate) * 3600 - SAFETY_S
    return int(max(0, min(money_s, max_hours * 3600, job_left_s)))


def job_left_s(now=None) -> float:
    t0 = int(os.environ.get("JOB_T0") or time.time())
    return JOB_LIMIT_S - ((now or time.time()) - t0) - 15 * 60


def plan(rows: list[dict], job: dict) -> list[dict]:
    """The job's GPUs in its order of preference, in stock, at or under its price and VRAM floor."""
    ok = [r for r in rows if r["id"] in job["gpus"] and r["price"] <= float(job["max_price_per_hr"])
          and r["vram"] >= int(job.get("min_vram_gb", 0)) and r["stock"] in ("High", "Medium", "Low")]
    return sorted(ok, key=lambda r: job["gpus"].index(r["id"]))


def paid_preconditions(ref: str, budget: dict, max_usd, baseline, balance: float) -> tuple[float, float]:
    """(cap for this run, floor), or Refused. Order: branch, cap, floor, baseline."""
    if ref != "refs/heads/main":
        raise Refused(f"paid mode runs only from refs/heads/main (this is {ref or 'no ref'}): branch code must not "
                      "reach the RunPod key")
    cap = run_cap(max_usd, budget)
    floor = floor_of(budget, balance)
    try:
        typed = float(baseline)
    except (TypeError, ValueError):
        raise Refused("baseline must be the balance the read-only run printed") from None
    if abs(typed - balance) > 0.01:          # a stale baseline would hide spend since that reading
        raise Refused(f"typed baseline {typed:.4f} is not the balance {balance:.4f}: run read-only again")
    if balance - floor < 0.01:
        raise Refused(f"the balance {balance:.4f} is at the floor {floor:.4f}: the budget is spent")
    return cap, floor


# ------------------------------------------------------------------ the RunPod side (gpu_test's calls)
class Api:
    """RunPod calls through tools/qa/gpu_test/driver.py. Tests replace this object."""
    balance = staticmethod(lambda: D.balance())
    gpu_list = staticmethod(lambda: D.gpu_list())
    pods = staticmethod(lambda: D.list_pods())
    create = staticmethod(lambda body: create_pod(body))
    create_check = staticmethod(lambda: graphql_create_check())
    idle_costs = staticmethod(lambda: idle_costs())
    terminate = staticmethod(lambda pid: D.terminate(pid))
    gone = staticmethod(lambda pid: D.pod_gone(pid))
    address = staticmethod(lambda pid, limit_s: D.ssh_address(pid, limit_s))


# The pod's start command: gpu_test's (self-deletion at POD_EXPIRES_AT, key-only SSH) up to the point where it waits
# for its work; then the job's entry, killed FETCH_S before the pod's end, its exit code, a wait for the runner to fetch, self-deletion.
BOOT = D.BOOT + r'''mkdir -p /root/in/out /root/in/work /root/in/inputs
until [ -f /root/in/go ]; do sleep 2; done
cd /root/in/work && tar xzf /root/in/code.tgz
ENTRY_S=$(( POD_EXPIRES_AT - FETCH_S - $(date +%s) )); [ "$ENTRY_S" -gt 60 ] || ENTRY_S=60
IN_DIR=/root/in/inputs OUT_DIR=/root/in/out RESULT_PATH=/root/in/out/results.json POD_DEADLINE_S=$ENTRY_S \
  POD_DEADLINE_AT=$(( $(date +%s) + ENTRY_S )) timeout "$ENTRY_S" bash "$JOB_ENTRY" > /root/in/out/entry.log 2>&1
echo $? > /root/in/out/exit_code
touch /root/in/done
for i in $(seq 150); do [ -f /root/in/fetched ] && break; sleep 2; done
self_delete
[ -n "$RUNPOD_POD_ID" ] && sleep infinity
exit 0
'''


AUDIO_EXT = (".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".aiff", ".aif")


class ReleaseListError(RuntimeError):
    """`gh api` could not list the repository's releases (no token, no network, an error answer). Not the same as "no such release"."""


def _first_line(text: str) -> str:
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    return lines[0][:200] if lines else "no message"


def find_release(tag: str, run=None, max_pages: int = 10, strict: bool = False) -> dict | None:
    """The release named `tag` (by tag_name or name), DRAFTS INCLUDED, found by listing the repository's releases. `gh release view <tag>`
    and the releases/tags/<tag> endpoint do not return a draft that has no git tag, so a draft is only found in the listing.
    None when there is no such release; with strict=True a failed listing raises ReleaseListError (with gh's first message line) instead."""
    run = run or subprocess.run          # looked up at call time: tests replace subprocess.run
    for page in range(1, max_pages + 1):
        r = run(["gh", "api", f"repos/{REPO}/releases?per_page=100&page={page}"], capture_output=True, text=True)
        if r.returncode != 0:
            if strict:
                raise ReleaseListError(_first_line(r.stderr or r.stdout))
            return None
        try:
            rows = json.loads(r.stdout or "[]")
        except ValueError:
            if strict:
                raise ReleaseListError("the answer was not JSON") from None
            return None
        for rel in rows:
            if tag in (rel.get("tag_name"), rel.get("name")):
                return rel
        if len(rows) < 100:
            return None
    return None


def release_assets(tag: str, run=None, strict: bool = False) -> list[str] | None:
    """Asset names of a release (drafts included); None when the release does not exist (or, not strict, cannot be listed)."""
    rel = find_release(tag, run, strict=strict)
    if rel is None:
        return None
    return [str(a["name"]) for a in rel.get("assets") or [] if a.get("state", "uploaded") == "uploaded"]


NUMBERED = "intro-inputs.json"           # a store with this index names every song ``NN-<sha12>.<ext>`` (NN = its order)


def song_patterns(patterns: list[str], songs: str | None) -> list[list[str]]:
    """What a run needs of a numbered store: its other files, then one list of patterns a song. Everything else stays
    there: on 28 December the whole store (1.6 GB, 244 songs) no longer reached a pod within the time of the copy."""
    if not songs or NUMBERED not in patterns:
        return [patterns]
    kinds = [p for p in patterns if p.startswith("*.")]
    return [[p for p in patterns if p not in kinds]] + [
        [f"{n:02d}-{k}" for k in kinds] for n in sorted({int(n) for n in songs.split(",")})]


def download_release_assets(tag: str, patterns: list[str], dest: Path, run=None, songs: str | None = None) -> list[str]:
    """Download the assets of release `tag` (a draft too) whose names match one of `patterns`, by asset id. Raises Refused when the release
    cannot be listed, does not exist, or nothing matches. ``songs``: of a numbered store only these; each must be there."""
    run = run or subprocess.run
    try:
        rel = find_release(tag, run, strict=True)
    except ReleaseListError as e:
        raise Refused(f"cannot list releases (gh api failed: {e})") from None
    if rel is None:
        raise Refused(f"the release {tag} does not exist")
    dest.mkdir(parents=True, exist_ok=True)
    there = [a for a in rel.get("assets") or [] if a.get("state", "uploaded") == "uploaded"]
    parts = [[a for a in there if any(fnmatch.fnmatch(str(a["name"]), pat) for pat in part)]
             for part in song_patterns(patterns, songs)]
    if any(not part for part in parts[1:]):
        raise Refused(f"the release {tag} lacks {sum(not p for p in parts[1:])} of the {len(parts) - 1} songs asked for")
    wanted = [a for part in parts for a in part]
    if not wanted:                          # as `gh release download --pattern`: it is an error only when nothing at all matches
        raise Refused(f"the release {tag} has no asset matching {', '.join(patterns)}")
    got: list[str] = []
    for a in wanted:
        with open(dest / a["name"], "wb") as f:
            r = run(["gh", "api", "-H", "Accept: application/octet-stream", f"repos/{REPO}/releases/assets/{a['id']}"], stdout=f)
        if r.returncode != 0:
            raise Refused(f"could not download {PUB.name(a['name'])} from the release {tag}")
        got.append(a["name"])
    return got


MEMBER = re.compile(r"[a-z0-9_-]{1,40}\.(flac|wav)")            # inputs.member: one file out of each NN-*.zip
STEM_ZIP = re.compile(r"(?:batch__)?([0-9]{1,3})-.*\.zip")


def download_members(tag: str, patterns: list[str], member: str, songs: str | None, dest: Path, run=None) -> list[str]:
    """For a release of one ``NN-title.zip`` of stems per song: only ``member`` of each asked song, saved as
    ``NN.<ext>``. The names hold song titles and the run log is public, so messages say numbers only."""
    run = run or subprocess.run
    try:
        rel = find_release(tag, run, strict=True)
    except ReleaseListError as e:
        raise Refused(f"cannot list releases (gh api failed: {e})") from None
    if rel is None:
        raise Refused(f"the release {tag} does not exist")
    zips = {}
    for a in rel.get("assets") or []:
        name = str(a["name"])
        m = STEM_ZIP.fullmatch(name)
        if m and a.get("state", "uploaded") == "uploaded" and any(fnmatch.fnmatch(name, p) for p in patterns):
            zips[int(m.group(1))] = a["id"]
    wanted = sorted({int(n) for n in songs.split(",")}) if songs else sorted(zips)
    if missing := [n for n in wanted if n not in zips]:
        raise Refused(f"the release {tag} has no stems for song(s) {', '.join(map(str, missing))}")
    if not wanted:
        raise Refused(f"the release {tag} has no zip of stems")
    dest.mkdir(parents=True, exist_ok=True)
    got = []
    for n in wanted:
        with tempfile.TemporaryDirectory() as tmp:
            z = Path(tmp) / "song.zip"
            with open(z, "wb") as f:
                r = run(["gh", "api", "-H", "Accept: application/octet-stream", f"repos/{REPO}/releases/assets/{zips[n]}"],
                        stdout=f)
            if r.returncode != 0:
                raise Refused(f"could not download the stems of song {n}")
            with zipfile.ZipFile(z) as zf:
                found = [i for i in zf.namelist() if i.rsplit("/", 1)[-1] == member]
                if len(found) != 1:
                    raise Refused(f"the stems of song {n} hold no {member}")
                out = dest / f"{n:02d}{Path(member).suffix}"
                out.write_bytes(zf.read(found[0]))
        got.append(out.name)
    return got


def inputs_problem(job: dict, assets=None) -> str | None:
    """For a job with inputs_required: why its input release cannot feed a run (missing, no index, no audio), else None."""
    inp = job.get("inputs")
    if not (inp and job.get("inputs_required")):
        return None
    try:
        names = (assets or (lambda tag: release_assets(tag, strict=True)))(inp["release"])
    except ReleaseListError as e:
        return f"cannot list releases (gh api failed: {e})"
    if names is None:
        return f"the input release {inp['release']} does not exist: upload the songs first"
    index = [p for p in inp["patterns"] if p.endswith(".json")]
    missing = [p for p in index if p not in names]
    audio = [n for n in names if (STEM_ZIP.fullmatch(n) if inp.get("member") else n.lower().endswith(AUDIO_EXT))]
    if missing or not audio:
        return (f"the input release {inp['release']} is empty or incomplete: "
                + (f"no {', '.join(missing)}; " if missing else "") + ("no audio files" if not audio else f"{len(audio)} audio file(s)"))
    return None


def prepare(job: dict, workdir: Path) -> tuple[str, str]:
    """code.tgz of the job's paths at HEAD, its inputs from a private draft release, a throwaway SSH key."""
    problem = inputs_problem(job)
    if problem:
        raise Refused(problem)          # before any pod exists: US$0
    subprocess.run(["git", "archive", "--format=tar.gz", "-o", str(workdir / "code.tgz"), "HEAD", *job["ship"]], check=True)
    inputs = workdir / "inputs"
    inputs.mkdir(exist_ok=True)
    if job.get("inputs") and job["inputs"].get("member"):
        download_members(job["inputs"]["release"], job["inputs"]["patterns"], job["inputs"]["member"], job.get("songs"),
                         inputs)
    elif job.get("inputs"):
        download_release_assets(job["inputs"]["release"], job["inputs"]["patterns"], inputs, songs=job.get("songs"))
    for more in job.get("extra_inputs") or []:
        download_release_assets(more["release"], more["patterns"], inputs)
    extra = (job.get("version_inputs") or {}).get(job.get("version"))
    if extra:
        download_release_assets(job["weights_release"], extra, inputs)
    d = tempfile.mkdtemp()
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", f"{d}/k"], check=True)
    return f"{d}/k", Path(f"{d}/k.pub").read_text().strip()


def ssh_out(box, cmd: str) -> str:
    try:
        r = subprocess.run(["ssh", *box.o, "-p", box.port, box.target, cmd], capture_output=True, text=True, timeout=60)
        return r.stdout if r.returncode == 0 else ""
    except subprocess.TimeoutExpired:
        return ""


def fetch_out(box, dest: Path) -> bool:
    dest.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(["scp", *box.o, "-P", box.port, "-r", f"{box.target}:/root/in/out/.", str(dest)],
                           capture_output=True, timeout=FETCH_S)
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        return False


class Early:
    """A job with ``upload_early``: each finished song's zip goes to its private draft release while the pod is still
    working, so a stop loses no finished song. An uploaded file is deleted on the pod. Messages carry numbers only."""

    def __init__(self, job: dict, workdir: Path, run=None):
        self.job, self.run, self.tag = job, run or subprocess.run, listen_tag(job)
        self.folder, self.sent = workdir / "early", {}          # rel -> size
        self.ready = False

    def poll(self, box, listing=None, pull=None) -> None:
        if not (self.job.get("upload_early") and self.tag):
            return
        listing = listing or (lambda: ssh_out(box, "cd /root/in/out && ls batch/*.zip 2>/dev/null").split())
        pull = pull or (lambda rel, dest: subprocess.run(
            ["scp", *box.o, "-P", box.port, f"{box.target}:/root/in/out/{rel}", str(dest)],
            capture_output=True, timeout=FETCH_S).returncode == 0)
        for rel in listing():
            if rel in self.sent or not re.fullmatch(r"batch/[0-9]{2,3}-song\.zip", rel):
                continue
            try:
                self.ready = self.ready or release_is_draft(self.tag, create=True)
                if not self.ready:
                    return
                self.folder.mkdir(parents=True, exist_ok=True)
                dest = self.folder / rel.replace("/", "__")
                if not pull(rel, dest):
                    continue
                r = self.run(["gh", "release", "upload", self.tag, str(dest), "--clobber", "-R", REPO], capture_output=True)
                if r.returncode == 0:                          # else it stays on the pod for the copy at the end
                    self.sent[rel] = dest.stat().st_size
                    box.ssh(f"rm -f /root/in/out/{rel}")
                    print(f"uploaded song {PUB.name(rel.split('/')[1])} ({len(self.sent)} so far)", flush=True)
                dest.unlink(missing_ok=True)
            except (OSError, subprocess.SubprocessError) as e:
                print(f"early upload failed for one song ({type(e).__name__})", flush=True)


def drive(box, workdir: Path, limit_s: float, gone=lambda: False, early: Early | None = None) -> tuple[str, int | None, Path]:
    """Push the work, wait for the entry, bring OUT_DIR back. Returns (why it ended, entry exit code, local out)."""
    start, got = time.time(), workdir / "pod-out"
    while not box.ssh("test -d /root/in/out"):
        if time.time() - start > BOOT_LIMIT_S:
            return "no SSH within the boot limit", None, got
        if gone():
            return "pod vanished", None, got
        time.sleep(10)
    print(f"SSH ready after {round(time.time() - start)} s", flush=True)
    paths = [str(workdir / "code.tgz")] + ([str(workdir / "inputs")] if any((workdir / "inputs").iterdir()) else [])
    if not box.push(*paths) or not box.ssh("touch /root/in/go"):
        return "push failed", None, got
    why, last = None, 0.0
    while why is None:
        time.sleep(30)
        if early:
            early.poll(box)
        if box.ssh("test -f /root/in/done"):
            why = "done"
        elif time.time() - start > limit_s:
            why = "time limit"
        elif gone():
            return "pod vanished", None, got
        elif time.time() - last > 300:
            last = time.time()
            tail = ssh_out(box, "tail -n 3 /root/in/out/entry.log").strip()
            print(f"{round(time.time() - start)} s:", PUB.log(tail)[-400:] or "(no log yet)", flush=True)
    if early:
        early.poll(box)
    fetched = fetch_out(box, got)
    box.ssh("touch /root/in/fetched")
    print("===== outputs digest\n" + digest(got) + "===== end of digest", flush=True)
    code = None
    try:
        code = int((got / "exit_code").read_text().strip())
    except (OSError, ValueError):
        pass
    return why if fetched else why + "; outputs not fetched", code, got


# ------------------------------------------------------------------ what comes back
def sort_outputs(src: Path, job: dict) -> dict:
    """Split the pod's outputs: weights (to the draft release), small text (to the artifact), the rest dropped."""
    res = {"weights": [], "listen": [], "text": [], "dropped": []}
    total = 0
    for f in sorted(p for p in src.rglob("*") if p.is_file()) if src.exists() else []:
        rel, size = f.relative_to(src).as_posix(), f.stat().st_size
        if any(fnmatch.fnmatch(f.name, g) for g in job.get("listen_globs") or []) and size <= ASSET_MAX_BYTES:
            res["listen"].append((f, rel, size))          # the owner's listening set: a private draft release, never the artifact
        elif any(fnmatch.fnmatch(f.name, g) for g in job.get("weights_globs") or []):
            res["weights"].append((f, rel, size))
        elif f.suffix.lower() in TEXT_EXT and size <= TEXT_MAX_BYTES and total + size <= ARTIFACT_MAX_BYTES:
            total += size
            res["text"].append((f, rel, size))
        else:
            res["dropped"].append((f, rel, size))
    return res


def digest(src: Path) -> str:
    """The job's summary files (DIGEST_FILES, wherever they are under ``src``) and the last 40 lines of its log, as
    text for the workflow log. Bounded to DIGEST_MAX_BYTES; numbers and logs only, never audio."""
    parts, used = [], 0
    files = sorted((f for f in src.rglob("*") if f.is_file() and f.name in DIGEST_FILES),
                   key=lambda f: (DIGEST_FILES.index(f.name), str(f))) if src.exists() else []
    log = src / "entry.log"
    for f in files + ([log] if log.is_file() else []):
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if f == log:
            text = "\n".join(text.splitlines()[-40:])
        rel = PUB.name(f.relative_to(src).as_posix())
        text = PUB.text(f.name, text)
        block = f"----- {rel}\n{text.rstrip()}\n"
        if used + len(block) > DIGEST_MAX_BYTES:
            parts.append(f"----- {rel}: not printed (digest limit)\n")
            continue
        parts.append(block)
        used += len(block)
    return "".join(parts) or "(no outputs)\n"


def release_is_draft(tag: str, create: bool) -> bool:
    rel = find_release(tag)
    if rel is not None:
        return bool(rel.get("draft"))
    if not create:
        return False
    c = subprocess.run(["gh", "release", "create", tag, "-R", REPO, "--draft", "--title", tag,
                        "--notes", "Private weights from tools/runpod/runner.py. Never in Git."], capture_output=True)
    return c.returncode == 0


def deliver(sorted_out: dict, job: dict, run_id: str, dest: Path, upload: bool) -> dict:
    """Text files into the artifact folder; weights to the draft release when `upload`; a record of everything."""
    rec = {"text": [], "weights": [], "listen": [], "dropped": [[PUB.name(rel), size] for _, rel, size in sorted_out["dropped"]]}
    dest.mkdir(parents=True, exist_ok=True)
    for f, rel, size in sorted_out["text"]:
        shown = PUB.name(rel)
        (dest / shown).parent.mkdir(parents=True, exist_ok=True)
        (dest / shown).write_text(PUB.text(f.name, f.read_text(encoding="utf-8", errors="replace")), encoding="utf-8")
        (PRIVATE / dest.name / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, PRIVATE / dest.name / rel)
        rec["text"].append([shown, size])
    tag = job.get("weights_release")
    ok_release = bool(upload and tag and sorted_out["weights"]) and release_is_draft(tag, create=True)
    for f, rel, size in sorted_out["weights"]:
        asset = f"{job['name']}-{run_id}-{rel.replace('/', '_')}"
        state = "not uploaded (rehearsal)" if not upload else "not uploaded (no draft release)"
        if ok_release and size > ASSET_MAX_BYTES:
            state = "not uploaded (over 2 GiB)"
        elif ok_release:
            staged = f.with_name(asset)
            f.rename(staged)
            r = subprocess.run(["gh", "release", "upload", tag, str(staged), "--clobber", "-R", REPO], capture_output=True)
            state = f"in draft release {tag}" if r.returncode == 0 else f"upload failed (exit {r.returncode})"
        rec["weights"].append([PUB.name(rel), size, PUB.name(rel), state])
    ltag = listen_tag(job)
    ok_listen = bool(upload and ltag and sorted_out["listen"]) and release_is_draft(ltag, create=True)
    for f, rel, size in sorted_out["listen"]:
        asset = rel.replace("/", "__")
        state = "not uploaded (rehearsal)" if not upload else "not uploaded (no draft release)"
        if ok_listen:
            staged = f.with_name(asset)
            f.rename(staged)
            r = subprocess.run(["gh", "release", "upload", ltag, str(staged), "--clobber", "-R", REPO], capture_output=True)
            state = f"in draft release {ltag}" if r.returncode == 0 else f"upload failed (exit {r.returncode})"
        rec["listen"].append([PUB.name(rel), size, PUB.name(rel), state])
    return rec


def listen_tag(job: dict, today: str | None = None) -> str | None:
    """djai-private-stems-listen-<version>-<UTC date>: one private draft release per version and day."""
    if not job.get("listen_release_prefix"):
        return None
    return f"{job['listen_release_prefix']}-{job['version']}-{today or time.strftime('%Y%m%d', time.gmtime())}"


# ------------------------------------------------------------------ commands
def job_from_env(exists=None) -> dict:
    job = validate_job(os.environ.get("JOB", ""), load("jobs.json"), exists or git_has)
    return with_songs(with_version(job, os.environ.get("JOB_VERSION", "")), os.environ.get("JOB_SONGS", ""))


def with_songs(job: dict, songs: str) -> dict:
    """The workflow input `songs` (comma-separated order numbers) is taken only by jobs with takes_songs; empty means all."""
    songs = re.sub(r"\s*,\s*", ",", songs.strip())          # spaces around commas only: "6 7" stays invalid, not 67
    if not songs:
        return job
    if not job.get("takes_songs"):
        raise Refused(f"job {job['name']} takes no songs (got {songs!r})")
    if not SONGS.fullmatch(songs):
        raise Refused(f"songs must be order numbers separated by commas, like 6,7,30 (got {songs!r})")
    return {**job, "songs": songs}


def with_version(job: dict, version: str) -> dict:
    """A job with `versions` needs one of them named (workflow input `version`); any other job takes none."""
    vers = job.get("versions")
    if vers is None:
        if version:
            raise Refused(f"job {job['name']} takes no version (got {version!r})")
        return job
    if version not in vers:
        raise Refused(f"job {job['name']} needs version, one of: {', '.join(vers)} (got {version!r})")
    return {**job, "version": version}


def check() -> int:
    job = job_from_env()
    print(f"job {job['name']}: entry {job['entry']}, ships {', '.join(job['ship'])}; GPUs {', '.join(job['gpus'])}; "
          f"at most US${job['max_price_per_hr']:.2f}/h, {job['disk_gb']} GB disk, {job['max_hours']} h")
    return 0


# What an account can be billed for with no pod running. One query per question, so a field RunPod does not serve costs
# only its own line. Field names are RunPod's GraphQL schema as we know it, not yet seen answering. No names are asked for.
IDLE_QUERIES = {
    "spend_per_hr": "query { myself { currentSpendPerHr } }",
    "network_volumes": "query { myself { networkVolumes { size dataCenterId } } }",
    "pods": "query { myself { pods { desiredStatus costPerHr volumeInGb containerDiskInGb } } }",
    "serverless": "query { myself { endpoints { workersMin workersMax } } }",
}


def idle_costs(gql=None) -> dict:
    """Read-only: the answer to each of IDLE_QUERIES, or why there is none. Public log: numbers only."""
    gql = gql or D.gql
    got = {}
    for name, query in IDLE_QUERIES.items():
        try:
            me = gql(query)["myself"]
            got[name] = next(iter(me.values()))
        except (OSError, RuntimeError, KeyError, TypeError, StopIteration) as e:
            got[name] = f"not readable ({type(e).__name__}: {str(e)[:200]})"
    return got


def dryrun(api=Api) -> int:
    budget = load("budget.json")
    job = job_from_env(lambda p: True)          # read-only also reports a job whose entry is not merged yet
    missing = [p for p in [job["entry"], *job["ship"]] if not git_has(p)]
    bal = api.balance()
    print(f"balance USD {bal:.4f}")
    rows = api.gpu_list()
    for r in rows:
        if r["id"] in job["gpus"] or r["price"] <= float(job["max_price_per_hr"]):
            print(f"{r['price']:.3f} {r['vram']:>3} GB stock {r['stock']} {r['id']}{'  <- job' if r['id'] in job['gpus'] else ''}")
    cards = plan(rows, job)
    print("plan:", [(r["id"], r["price"]) for r in cards] or "no card of the job's list in stock at its price")
    rep = {"job": job["name"], "balance": bal, "plan": cards, "missing_at_ref": missing, "budget": budget}
    f = budget.get("balance_floor_usd")
    if f is None:
        print(f"floor: not set. If no paid run has happened under this budget, the floor to commit is "
              f"{bal:.4f} - {budget['total_cap_usd']:.2f} = {bal - budget['total_cap_usd']:.4f}"
              + ("  (negative: the owner tops up RunPod first)" if bal < budget["total_cap_usd"] else ""))
    else:
        room = room_usd(min(float(budget["per_run_cap_usd"]), HARD_MAX_PER_RUN), bal, float(f), budget)
        rep["room_this_run_usd"] = room
        print(f"floor {float(f):.4f}: at most US${room:.2f} for the next run")
        if cards:
            life = pod_life_s(cards[0]["price"], disk_usd_per_hr(job["disk_gb"]), room, job["max_hours"], JOB_LIMIT_S - 15 * 60)
            print(f"pod life on {cards[0]['id']} at that cap: {life / 3600:.2f} h")
    if missing:
        print("paid and rehearse would refuse: not at this ref:", ", ".join(missing))
    problem = inputs_problem(job)
    rep["inputs_problem"] = problem
    if problem:
        print("paid and rehearse would refuse:", problem)
    elif job.get("inputs_required"):
        print("inputs: present in", job["inputs"]["release"])
    ours = [p for p in api.pods() if str(p.get("name", "")).startswith(POD_PREFIX)]
    print("pods named", POD_PREFIX + "*:", len(ours))
    idle = getattr(api, "idle_costs", None)
    if idle:
        rep["idle_costs"] = idle()
        for name, value in rep["idle_costs"].items():
            print(f"idle cost check, {name}: {json.dumps(value)}")
    check = getattr(api, "create_check", None)
    if check:          # the GraphQL create is a fallback for when rest.runpod.io does not resolve: say whether it could work
        try:
            rep["graphql_create"] = check()
            ok = rep["graphql_create"]["ok"]
            print("GraphQL create fallback:", "fields present" if ok else "not checked, introspection not served (the create validates itself)"
                  if ok is None else f"NOT usable, missing {rep['graphql_create']}")
        except (OSError, RuntimeError) as e:          # noqa: BLE001 -- information only, never fails the read-only run
            rep["graphql_create"] = {"ok": None, "error": str(e)[:300]}
            print("GraphQL create fallback: not checked,", type(e).__name__, str(e)[:300])
    OUT.mkdir(exist_ok=True)
    (OUT / "readonly.json").write_text(json.dumps(rep, indent=1))
    return 0


def run(api=Api, driver=None) -> int:
    """Paid: one pod, from creation to confirmed termination."""
    budget = load("budget.json")
    job = job_from_env()
    bal = api.balance()
    cap, floor = paid_preconditions(os.environ.get("GITHUB_REF", ""), budget, os.environ.get("MAX_USD"),
                                    os.environ.get("BASELINE_BALANCE"), bal)
    room = room_usd(cap, bal, floor, budget)
    disk = disk_usd_per_hr(job["disk_gb"])
    cards = plan(api.gpu_list(), job)
    if not cards:
        raise Refused(f"no card of {job['gpus']} in Secure Cloud stock at or under US${job['max_price_per_hr']}/h")
    print(f"balance {bal:.4f}, floor {floor:.4f}, cap this run US${cap:.2f}: may spend US${room:.2f}", flush=True)
    workdir = Path(tempfile.mkdtemp(prefix="runpod-"))
    keys = None
    rec = {"job": job["name"], "balance_before": bal, "floor": floor, "cap_usd": cap, "room_usd": room}
    fits = [(g, pod_life_s(g["price"], disk, room, float(job["max_hours"]), job_left_s())) for g in cards]
    for g, life in fits:
        print(f"{g['id']} at US${g['price']}/h: pod life {life} s", flush=True)
    fits = [(g, life) for g, life in fits if life >= MIN_POD_S]
    if not fits:
        raise Refused(f"no card gets 30 minutes of pod life within US${room:.2f} and the job's time")
    for g, life in fits:
        keys = keys or prepare(job, workdir)
        try:
            out = (driver or run_pod)(api, job, g, life, disk, keys, workdir)
        except CreateFailed as e:
            print("STOP:", e)
            rec["ended"] = f"create failed: {e}"
            break
        if out is None:
            continue          # no capacity: no pod, no charge; next card
        rec.update(out)
        break
    else:
        print("STOP: no card could be created")
        rec["ended"] = "no pod created"
    try:
        rec["balance_after_may_lag"] = api.balance()
    except Exception as e:          # noqa: BLE001
        rec["balance_after_may_lag"] = f"unreadable ({type(e).__name__})"
    OUT.mkdir(exist_ok=True)
    (OUT / "run.json").write_text(json.dumps(rec, indent=1, default=str))
    print("ended:", rec.get("ended"), "| entry exit:", rec.get("exit_code"), "| estimate US$", rec.get("cost_estimate_usd"))
    return 0 if rec.get("ended") == "done" and rec.get("exit_code") == 0 else 1


def run_pod(api, job, g, life, disk, keys, workdir) -> dict | None:
    k, pub = keys
    created_at = time.time()
    body = {"name": f"{POD_PREFIX}{job['name']}-{int(created_at + life)}", "imageName": job["image"], "gpuTypeIds": [g["id"]], "gpuCount": 1,
            "cloudType": D.CLOUD, "interruptible": False, "containerDiskInGb": int(job["disk_gb"]), "volumeInGb": 0,
            "ports": ["22/tcp"], "minVCPUPerGPU": int(job.get("min_vcpu", 4)), "minRAMPerGPU": int(job.get("min_ram_gb", 16)),
            "dockerEntrypoint": ["/bin/bash", "-c"], "dockerStartCmd": [BOOT],
            "env": {"PUBLIC_KEY": pub, "POD_EXPIRES_AT": str(int(created_at + life)), "JOB_ENTRY": job["entry"],
                    "FETCH_S": str(FETCH_S), **({"JOB_VERSION": job["version"]} if job.get("version") else {}),
                    **({"JOB_SONGS": job["songs"]} if job.get("songs") else {})}}
    try:
        pod = api.create(body)
    except GraphqlNoCapacity as e:          # the GraphQL create said no capacity: no pod exists, so no charge
        print(f"{g['id']}: no capacity (GraphQL create: {e}); trying the next card")
        return None
    except (OSError, RuntimeError) as e:          # HTTPError, timeouts, resets; GraphQL errors and refusals
        if isinstance(e, D.urllib.error.HTTPError) and no_capacity(e):          # no pod exists, so no charge
            print(f"{g['id']}: no capacity (create answered {e.code}); trying the next card")
            return None
        # a 5xx or a timeout may have created the pod anyway: end every pod of ours (found by name, through GraphQL when
        # REST does not resolve) and do not try another card, so there is never a second pod
        print(f"{g['id']}: create failed ({getattr(e, 'code', type(e).__name__)}): {str(e)[:400]}; terminating our pods")
        terminate_ours(api)
        raise CreateFailed(f"POST /pods failed with {getattr(e, 'code', type(e).__name__)}, not a no-capacity answer") from None
    pid = pod["id"]
    price_unknown = pod.get("_via") == "graphql" and not (pod.get("adjustedCostPerHr") or pod.get("costPerHr"))
    rate = float(pod.get("adjustedCostPerHr") or pod.get("costPerHr") or g["price"])
    rec = {"gpu": g["id"], "listed_price": g["price"], "cost_per_hr": rate, "disk_usd_per_hr": disk, "pod_id": pid,
           "pod_life_s": life, "worst_case_usd": round((g["price"] + disk) * life / 3600, 4)}
    print(f"pod {pid} on {g['id']} at {rate} USD/h, life {life} s, worst case US${rec['worst_case_usd']}", flush=True)
    why, code = None, None
    try:
        if price_unknown:
            why = "refused: the GraphQL answer gave no price for the pod"
        elif rate > g["price"] + 0.005 or rate > float(job["max_price_per_hr"]) or (pod.get("volumeInGb") or 0) > 0 \
                or pod.get("networkVolume"):
            why = "refused: price or storage is not what was asked for"
        else:
            addr = api.address(pid, BOOT_LIMIT_S)
            if not addr:
                why = "no public SSH address within the boot limit"
            else:
                left = life - (time.time() - created_at) - 4 * 60
                early = Early(job, workdir)
                why, code, got = drive(D.Box(k, *addr), workdir, left, lambda: api.gone(pid), early)
                rec["uploaded_early"] = [PUB.name(r) for r in early.sent]
                rec["outputs"] = deliver(sort_outputs(got, job), job, os.environ.get("GITHUB_RUN_ID", "local"),
                                         OUT / job["name"], upload=True)
    except Exception as e:          # noqa: BLE001 - recorded; the pod is still terminated below
        why = f"runner error: {type(e).__name__}: {str(e)[:200]}"
    finally:
        try:
            rec["terminated_confirmed"] = api.terminate(pid)
        except Exception as e:          # noqa: BLE001 - the record and the final sweep ("Terminate our pods") still run
            rec["terminated_confirmed"] = False
            print(f"terminate failed: {type(e).__name__}: {str(e)[:200]}", flush=True)
        rec["billed_s_estimate"] = round(time.time() - created_at)
        rec["cost_estimate_usd"] = round((rate + disk) * rec["billed_s_estimate"] / 3600, 4)
        rec["ended"], rec["exit_code"] = why, code
    return rec


def rehearse() -> int:
    """The pod's start command and image on this runner's CPU (REHEARSE=1), over SSH as on a pod. No RunPod call."""
    job = job_from_env()
    workdir = Path(tempfile.mkdtemp(prefix="rehearse-"))
    k, pub = prepare(job, workdir)
    env = {"PUBLIC_KEY": pub, "POD_EXPIRES_AT": str(int(time.time() + 3600)), "JOB_ENTRY": job["entry"],
           "FETCH_S": str(FETCH_S), "REHEARSE": "1",
           **({"JOB_VERSION": job["version"]} if job.get("version") else {}), **({"JOB_SONGS": job["songs"]} if job.get("songs") else {})}
    args = ["docker", "run", "-d", "--name", "runpod-rehearsal", "-p", "127.0.0.1:2222:22"] + [x for n in env for x in ("-e", n)]
    subprocess.run(args + ["--entrypoint", "/bin/bash", job["image"], "-c", BOOT], env={**os.environ, **env}, check=True,
                   stdout=subprocess.DEVNULL)
    try:
        why, code, got = drive(D.Box(k, "127.0.0.1", 2222), workdir, 3300)
    finally:
        subprocess.run(["docker", "rm", "-f", "runpod-rehearsal"], capture_output=True)
    rec = {"job": job["name"], "ended": why, "exit_code": code,
           "outputs": deliver(sort_outputs(got, job), job, "rehearsal", OUT / job["name"], upload=False)}
    OUT.mkdir(exist_ok=True)
    (OUT / "rehearsal.json").write_text(json.dumps(rec, indent=1))
    print("ended", why, "| entry exit", code)
    return 0 if why == "done" and code == 0 else 1


def mirror(run=subprocess.run) -> int:
    """Always, after a paid run or a rehearsal: a zip of runpod-out (text only: deliver() copies nothing else) as the
    asset runpod-<job>-<run id>.zip of the private draft release OUT_RELEASE, so a session that cannot reach the
    workflow's artifact storage reads it with the release API. Never fails the workflow (exit 0); says what it did."""
    if not OUT.exists() or not any(f.is_file() for f in OUT.rglob("*")):
        print("mirror: runpod-out is empty, nothing to copy")
        return 0
    big = [f for f in OUT.rglob("*") if f.is_file() and (f.suffix.lower() not in TEXT_EXT or f.stat().st_size > TEXT_MAX_BYTES)]
    if big:
        print("mirror: refused, runpod-out holds files that are not small text:", ", ".join(str(f) for f in big[:5]))
        return 0
    name = f"runpod-{os.environ.get('JOB', 'job')}-{os.environ.get('GITHUB_RUN_ID', 'local')}"
    if not NAME.fullmatch(os.environ.get("JOB", "job")):
        name = f"runpod-job-{os.environ.get('GITHUB_RUN_ID', 'local')}"
    z = Path(tempfile.mkdtemp()) / name
    source = OUT
    if PRIVATE.exists():                                     # the records of OUT, and the full texts over the public ones
        source = Path(tempfile.mkdtemp()) / "out"
        shutil.copytree(OUT, source)
        shutil.copytree(PRIVATE, source, dirs_exist_ok=True)
    archive = shutil.make_archive(str(z), "zip", source)
    if not release_is_draft(OUT_RELEASE, create=True):
        print(f"mirror: {OUT_RELEASE} is not a draft release and could not be made one; not copied")
        return 0
    r = run(["gh", "release", "upload", OUT_RELEASE, archive, "--clobber", "-R", REPO], capture_output=True)
    print(f"mirror: {Path(archive).name} -> draft release {OUT_RELEASE}" if r.returncode == 0
          else f"mirror: upload failed (exit {r.returncode})")
    return 0


def terminate_ours(api, only=lambda p: True) -> None:
    for p in api.pods():
        if is_ours(p) and p.get("desiredStatus") != "TERMINATED" and only(p):
            print("terminating", p["id"], p.get("name"), "gone:", api.terminate(p["id"]))


def report_pods(api) -> int:
    """Lists every pod. Returns how many of ours are still alive; pods that are not ours (gpu-test's, the owner's) are
    only reported."""
    bad = 0
    for p in api.pods():
        alive = p.get("desiredStatus") != "TERMINATED"
        print("pod", p.get("id"), p.get("desiredStatus"), p.get("name"))
        if alive and is_ours(p):
            bad += 1
            print("FAILURE: a pod of ours is still on the account:", p.get("id"), p.get("name"))
        elif alive:
            print("NOTE: not created by runpod-run, left alone:", p.get("id"), p.get("name"))
    print("our pods left:", bad)
    return bad


def cleanup(api=Api) -> int:
    """Always. Terminates our pods (name prefix), lists every pod, fails only on a pod of ours still running."""
    terminate_ours(api)
    return 1 if report_pods(api) else 0


def list_ours(api, now=None) -> None:
    """Read-only: prints every `sonobolt-run-*` pod the API shows (id, name, status, deadline). The name's deadline is
    when the pod deletes itself; the API's creation time is not read, so this is the deadline, not the age."""
    now = time.time() if now is None else now
    ours = [p for p in api.pods() if is_ours(p)]
    print(f"{POD_PREFIX}* pods seen: {len(ours)}")
    for p in ours:
        dl = deadline_of(p.get("name"))
        when = "no deadline in the name" if dl is None else (f"deadline in {int(dl - now)} s" if dl > now else f"deadline passed {int(now - dl)} s ago")
        print("  pod", p.get("id"), p.get("name"), p.get("desiredStatus"), when)


def sweep(api=Api, now=None) -> int:
    """Scheduled. Terminates our pods more than an hour past the deadline in their name (a pod deletes itself at that
    deadline, so one still alive an hour later has leaked). Pods of ours with no readable deadline are reported."""
    now = time.time() if now is None else now
    list_ours(api, now)
    stale = lambda p: (deadline_of(p.get("name")) or now) + 3600 < now          # noqa: E731
    terminate_ours(api, stale)
    left = 0
    for p in api.pods():
        if is_ours(p) and p.get("desiredStatus") != "TERMINATED":
            if stale(p):
                left += 1
                print("FAILURE: a stale pod of ours is still on the account:", p.get("id"), p.get("name"))
            elif deadline_of(p.get("name")) is None:
                print("NOTE: no deadline in the name, left alone:", p.get("id"), p.get("name"))
            else:
                print("running within its deadline:", p.get("id"), p.get("name"))
    return 1 if left else 0


def main(argv) -> int:
    cmds = {"check": check, "dryrun": dryrun, "rehearse": rehearse, "run": run, "cleanup": cleanup, "sweep": sweep,
            "mirror": mirror}
    if len(argv) != 2 or argv[1] not in cmds:
        print("usage: runner.py " + "|".join(cmds))
        return 2
    try:
        return cmds[argv[1]]()
    except D.HostUnreachable as e:
        print(f"::error::RunPod API host did not resolve after {D.DNS_TRIES} tries: {e.host}. No pod was checked or changed.")
        return 1
    except Refused as e:
        print("REFUSED:", e)
        OUT.mkdir(exist_ok=True)
        (OUT / "refused.json").write_text(json.dumps({"command": argv[1], "refused": str(e)}, indent=1))
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
