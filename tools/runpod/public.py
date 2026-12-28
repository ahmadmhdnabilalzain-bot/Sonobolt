"""What of a pod's outputs may be seen in this public repository: the run log and the workflow artifact.

Jobs handle the owner's songs, whose titles must never appear. So this is an allow-list, not a block-list: a JSON key, a
string value, a log line or a file name is shown only if it is one we know. Everything else is left out (and counted) or
renamed to its song number. The complete text goes to the private draft release only."""
from __future__ import annotations

import json
import re
from pathlib import PurePosixPath

PARTS = ("drums", "bass", "vocals", "vocal", "melody", "percussion", "rhythm", "mix", "beat_bass", "instrumental")
KEYS = frozenset((
    "step", "exit", "s", "mode", "required_failed", "degraded", "device", "recipe", "stage", "job", "version",
    "songs", "song", "order", "songs_asked", "done", "skipped_existing", "remaining", "failed", "error", "per_song", "n",
    "song_s", "audio_s", "seconds", "wall_s", "windows_seconds", "whole", "windows_25s", "parts", "pass",
    "gain_db", "residual_db", "sum_error_db", "peak_dbtp_before_gain", "difference_db", "heads_full", "heads_trimmed",
    "peak_card_gb", "card_gb_full", "card_gb_recipe", "seconds_full", "seconds_recipe", "heads_recipe", "cost_usd_whole", "cost_usd_windows", "usd_per_hr_upper_bound", "usd_per_hour",
    "est_usd_upper_bound", "est_usd_per_song_upper_bound", "spent_usd_estimate", "elapsed_s", "steps", "steps_this_run",
    "first_loss", "last_loss", "mean_first5", "mean_last5", "loss", "trainable_params", "seed", "dispatches",
    "validations", "stopped", "finished", "best_epoch", "epoch", "files", "bytes", "count",
    *PARTS))
METRIC = re.compile(r"(sdr|loss)_(drums|bass|vocals|melody|rhythm|score|leak)")
NUMBER_LIKE = re.compile(r"[0-9]{1,3}(,[0-9]{1,3})*")
SONG_TAG = re.compile(r"(intro|playlist|test)-[0-9]{1,3}")
TOKEN = re.compile(r"[A-Za-z0-9_.:+-]{0,40}")
STEP_LIST = re.compile(r"[a-z0-9_ ]{0,200}")
ERROR_TYPE = re.compile(r"[A-Za-z]{0,60}(Error|Exception|Exit)\b")
TOKEN_KEYS = frozenset(("step", "mode", "device", "recipe", "stage", "job", "version"))

# the pod script's own lines (pod_entry.sh: log, step), which hold step names and numbers only
LOG_LINE = re.compile(
    r"\[\d+ s\] (step [a-z0-9_]+( failed \(\d+\):)?"
    r"|mode [a-z]+ head [a-z]+, \d+ s to the deadline, rehearse=\d"
    r"|end, exit \d+; required steps failed: [a-z0-9_ ]+; degraded: [a-z0-9_ ]+)")

WHOLE_FILES = ("gpu.txt", "scoreboard.md", "scoreboard_heldout.md", "scoreboard_parts.md", "tune.md")   # models and public clips only
KNOWN_NAMES = frozenset((
    *WHOLE_FILES, "entry.log", "exit_code", "results.json", "status.json", "steps.jsonl", "batch.json", "equal.json",
    "splitter_bench.json", "fetch_summary.json", "gate0_summary.json", "gate0_skipped.json", "clips_skipped.json",
    "preflight.json", "resume_check.json", "train_summary.json", "pilot_summary.json", "residual.json",
    "LISTENING-SHEET.md", "summary.json", "metrics.json", "metrics.jsonl", "install.log", "weights.log", "equal.log",
    "bench.log", "batch.log", "batch", "splitter", "listen", "tune", "drums", "bass", "vocals", "melody",
    *(f"{p}.flac" for p in PARTS), *(f"{p}.wav" for p in PARTS)))
WEIGHTS = re.compile(r"((drums|bass|vocals)(_(ep\d+|best|last))?|best|last|step\d+|resume-(state|adam))\.(ckpt|pt)")
NUMBERED = re.compile(r"(?:batch__)?([0-9]{1,3})(?=[-_.]|$)")


def name(rel: str) -> str:
    """A path with every part that is not a known name replaced by its song number, or by ``x``."""
    out = []
    for part in PurePosixPath(rel).parts:
        suffix = PurePosixPath(part).suffix.lower()
        suffix = suffix if re.fullmatch(r"\.[a-z0-9]{1,6}", suffix) else ""
        if part in KNOWN_NAMES or WEIGHTS.fullmatch(part) or re.fullmatch(r"(intro|playlist|test)-\d{1,3}\.zip", part):
            out.append(part)
        elif m := NUMBERED.match(part):
            out.append(m.group(1) + suffix)
        else:
            out.append("x" + suffix)
    return "/".join(out)


def _string(key: str, value: str):
    if key in TOKEN_KEYS and TOKEN.fullmatch(value):
        return value
    if key == "song" and SONG_TAG.fullmatch(value):
        return value
    if key in ("required_failed", "degraded") and STEP_LIST.fullmatch(value):
        return value
    if key in ("songs", "songs_asked", "done", "remaining") and NUMBER_LIKE.fullmatch(value):
        return value
    if key == "error" and (m := ERROR_TYPE.match(value)):
        return m.group(0)
    return None


def data(value, key: str = ""):
    """A parsed JSON value with only the known keys and harmless strings."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if k in KEYS or METRIC.fullmatch(k):
                got = data(v, k)
                if got is not None or v is None:
                    out[k] = got
        if len(out) < len(value):
            out["left_out"] = len(value) - len(out)
        return out
    if isinstance(value, list):
        return [g for g in (data(v, key) for v in value) if g is not None]
    if isinstance(value, str):
        return _string(key, value)
    return value if isinstance(value, (bool, int, float)) else None


def log(text: str) -> str:
    lines = text.splitlines()
    kept = [ln for ln in lines if LOG_LINE.fullmatch(ln)]
    if len(kept) < len(lines):
        kept.append(f"({len(lines) - len(kept)} other lines: in the private release only)")
    return "\n".join(kept)


def text(rel: str, content: str) -> str:
    """The public form of one text output."""
    base = PurePosixPath(rel).name
    if base in WHOLE_FILES:
        return content
    suffix = PurePosixPath(base).suffix.lower()
    if suffix in (".json", ".jsonl"):
        try:
            if suffix == ".json":
                return json.dumps(data(json.loads(content)), indent=1)
            return "\n".join(json.dumps(data(json.loads(ln))) for ln in content.splitlines() if ln.strip())
        except (ValueError, AttributeError):
            return "(not readable JSON: in the private release only)"
    if suffix == ".log" or base == "exit_code":
        return content if base == "exit_code" and content.strip().isdigit() else log(content)
    return "(free text: in the private release only)"
