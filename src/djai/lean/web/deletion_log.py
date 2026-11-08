"""The deletion log: the evidence that audio was deleted (docs/legal/DELETION-PROOF.md 2.1, CODE-CHANGES D1-D3, D11).

``DATA_DIR/deletions.jsonl`` is append-only. One JSON line per file deleted, with the file's SHA-256 and size taken
just before it went, its path class (``upload``, ``song``, ``stem``, ``work``, ``mix``, ``temp``, ``error_file``,
``record``), when it was created and when it was deleted, how, and why. Never a file name, a title, an email or an
IP address. Other lines (``op``): ``token_cancelled``, ``hold_set``, ``hold_lifted``, ``record_purged``, ``audit``.

Every line carries ``prev``, the SHA-256 of the previous line's exact text, so editing or removing any line breaks
every later one. The last line is covered by nothing after it until the next line is written, which is why the
service emails the latest ``seq`` and hash every day (``self_audit.send_anchor``): a log rewritten later no longer
matches those emails.

Run it as a program to check or report (stdlib only, reads the files; nothing is changed)::

    python -m djai.lean.web.deletion_log verify [--data DIR]
    python -m djai.lean.web.deletion_log report --job JOB_ID [--data DIR]
    python -m djai.lean.web.deletion_log report --from 2026-11-01 --to 2026-11-30 [--data DIR]

``report`` is the pack a regulator gets for a job or a period: the job's attestation hashes, its deletion lines, the
check of each promise (every upload hash has an ``upload`` line, the mix went about 24 hours after the email, the
token was cancelled), the chain result, the daily anchors and audits, and what the job's folder holds now.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)

LOG_FILE = "deletions.jsonl"
GENESIS = "0" * 64
CHUNK = 4 * 1024 * 1024
RECORD_NAMES = ("job.json", "attestation.json", "set_plan.json", "mix_report.json")


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def path_class(rel: tuple[str, ...]) -> str:
    """What a file under ``jobs/<id>/`` is, from where it lies. Only the position is used, never the name."""
    if not rel:
        return "work"
    top, name = rel[0], rel[-1]
    if top == "uploads":
        return "upload"
    if top == "songs":
        return "song"
    if name == "error.txt":
        return "error_file"
    if top == "work":
        return "temp" if "tmp" in rel[1:-1] else "stem" if ("stems" in rel[1:-1] or "mvsep" in rel[1:-1]) else "work"
    if top == "out":
        return "mix" if name == "mix.mp3" else "record" if name in RECORD_NAMES else "work"
    return "record" if name in RECORD_NAMES else "work"


def inventory(root: Path, base: Path | None = None, kind: str | None = None) -> list[dict]:
    """Every regular file at or under ``root`` with its hash, size and creation time, taken before anything is
    deleted. ``base`` is the job's folder, for the path class; ``kind`` forces one (the temp and stray cases). A file
    that cannot be read is listed without a hash and is deleted all the same: deletion is never held up by evidence.
    Links are not followed. A hard link to a file already hashed here (an upload and its song) reuses the hash."""
    seen: dict[tuple[int, int], str] = {}
    out = []
    files = [root] if (root.is_file() or root.is_symlink()) else [
        Path(d) / n for d, _, names in os.walk(root, followlinks=False) for n in names]
    for p in files:
        try:
            st = p.lstat()
        except OSError:
            continue
        if p.is_symlink() or not p.is_file():
            continue
        entry = {"path": p, "bytes": st.st_size, "created": iso(min(st.st_mtime, st.st_ctime))}
        key = (st.st_dev, st.st_ino)
        try:
            entry["sha256"] = seen[key] if key[1] and key in seen else file_sha256(p)
            seen[key] = entry["sha256"]
        except OSError as exc:
            entry["sha256"], entry["hash_error"] = None, type(exc).__name__
        try:
            entry["kind"] = kind or path_class(p.relative_to(base).parts if base else ())
        except ValueError:
            entry["kind"] = kind or "work"
        out.append(entry)
    return out


class DeletionLog:
    """The append-only chained file. Thread-safe; ``append`` returns after the lines are on disk (fsync)."""

    def __init__(self, path: Path, clock=time.time):
        self.path = Path(path)
        self.clock = clock
        self._lock = threading.Lock()
        self._seq = 0
        self._last = GENESIS
        self._loaded = False

    # ponytail: the whole file is read once per process to find the tail; seek from the end if it ever passes ~100 MB
    def _load(self) -> None:
        self._seq, self._last = 0, GENESIS
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            self._loaded = True
            return
        if raw and not raw.endswith(b"\n"):          # a torn write: it never reported success, so it goes
            keep = raw.rfind(b"\n") + 1
            with open(self.path, "r+b") as f:
                f.truncate(keep)
            raw = raw[:keep]
            log.error("ALERT: the deletion log ended in a partial line (a crash during a write); it was cut off")
        lines = raw.splitlines()
        if lines:
            self._seq = json.loads(lines[-1])["seq"]
            self._last = hashlib.sha256(lines[-1]).hexdigest()
        self._loaded = True

    def append(self, *entries: dict) -> list[dict]:
        """Add one line per entry (``op`` and its fields; ``seq``, ``at`` and ``prev`` are set here)."""
        if not entries:
            return []
        with self._lock:
            try:
                if not self._loaded:
                    self._load()
                self.path.parent.mkdir(parents=True, exist_ok=True)
                seq, prev, at, lines, records = self._seq, self._last, iso(self.clock()), [], []
                for e in entries:
                    seq += 1
                    rec = {**e, "seq": seq, "at": at, "prev": prev}
                    text = json.dumps(rec, sort_keys=True, separators=(",", ":"))
                    prev = hashlib.sha256(text.encode()).hexdigest()
                    lines.append(text)
                    records.append(rec)
                with open(self.path, "ab") as f:
                    f.write(("\n".join(lines) + "\n").encode())
                    f.flush()
                    os.fsync(f.fileno())
            except Exception:
                self._loaded = False          # the file may have a torn tail: read it afresh next time
                raise
            self._seq, self._last = seq, prev
            return records

    def tail(self) -> tuple[int, str]:
        """The latest line number and its hash: what the daily anchor email carries."""
        with self._lock:
            if not self._loaded:
                self._load()
            return self._seq, self._last

    def record_deleted(self, entries: list[dict], *, job: str | None, reason: str, method: str,
                       op: str = "deleted") -> int:
        """Log the files of an ``inventory`` that no longer exist, so a failed deletion is never claimed. Never
        raises: the files are gone already, so a log that cannot be written is an ERROR for the operator, not a
        reason to fail the job (the self-audit and the daily anchor still show the gap)."""
        gone = [e for e in entries if not os.path.lexists(e["path"])]
        if not gone:
            return 0
        try:
            self.append(*({"op": op, "job": job, "kind": e["kind"], "sha256": e["sha256"], "bytes": e["bytes"],
                           "created": e["created"], "method": method, "reason": reason,
                           **({"hash_error": e["hash_error"]} if "hash_error" in e else {})} for e in gone))
        except Exception as exc:          # noqa: BLE001 - the type only
            log.error("ALERT: %d deletions of job %s could not be written to the deletion log (%s); "
                      "the evidence has a gap", len(gone), job, type(exc).__name__)
            return 0
        return len(gone)

    def event(self, op: str, job: str | None, **fields) -> None:
        """One non-file line (``token_cancelled``, ``hold_set``, ``audit`` ...); same no-raise rule."""
        try:
            self.append({"op": op, "job": job, **fields})
        except Exception as exc:          # noqa: BLE001
            log.error("ALERT: a %s line for job %s could not be written to the deletion log (%s)",
                      op, job, type(exc).__name__)

    def read(self) -> list[dict]:
        try:
            return [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines() if x.strip()]
        except FileNotFoundError:
            return []


def verify(path: Path) -> dict:
    """Check every line's JSON, ``seq`` (1, 2, 3 ...) and ``prev`` (the hash of the line before). ``ok`` is False at
    the first fault, which ``error`` names by line number. An empty or absent log is valid and has no lines."""
    path = Path(path)
    result = {"ok": True, "lines": 0, "last_seq": 0, "last_hash": GENESIS, "error": None}
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return result

    def fail(n, why):
        return {**result, "ok": False, "error": f"line {n}: {why}"}
    if raw and not raw.endswith(b"\n"):
        return fail(raw.count(b"\n") + 1, "partial last line")
    prev = GENESIS
    for n, line in enumerate(raw.split(b"\n")[:-1] if raw else [], 1):
        try:
            rec = json.loads(line)
        except ValueError:
            return fail(n, "not valid JSON")
        if not isinstance(rec, dict) or rec.get("seq") != n:
            return fail(n, f"seq is {rec.get('seq') if isinstance(rec, dict) else None}, expected {n}")
        if rec.get("prev") != prev:
            return fail(n, "prev does not match the hash of the line before (a line was changed, removed or added)")
        prev = hashlib.sha256(line).hexdigest()
        result.update(lines=n, last_seq=n, last_hash=prev)
    return result


# ---------------------------------------------------------------- the report (the admin command)

def _day(s: str, end: bool = False) -> float:
    t = datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
    return t + 86400 if end else t


def _when(s: str | None) -> float | None:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp() if s else None


def _job_section(data: Path, job_id: str, lines: list[dict]) -> dict:
    """What the log, the job's records and its folder say about one job, and whether each promise holds."""
    jd = data / "jobs" / job_id
    rec = {}
    try:
        rec = json.loads((jd / "job.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    try:
        att = json.loads((jd / "attestation.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        att = None
    mine = [x for x in lines if x.get("job") == job_id]
    deleted = [x for x in mine if x.get("op") == "deleted"]
    uploads = {x["sha256"] for x in deleted if x.get("kind") == "upload"}
    hashes = (att or {}).get("files_sha256") or []
    sent = (rec.get("delivery") or {}).get("sent_at")
    mix = [x for x in deleted if x.get("kind") == "mix"]
    held = {x["op"] for x in mine if x["op"] in ("hold_set", "hold_lifted")}
    present = sorted(p.relative_to(jd).as_posix() for p in jd.rglob("*") if p.is_file()) if jd.is_dir() else []
    classes: dict[str, int] = {}
    for p in present:
        k = path_class(tuple(p.split("/")))
        classes[k] = classes.get(k, 0) + 1
    mix_gap_h = (round((_when(mix[0]["at"]) - sent) / 3600, 2) if mix and sent else None)
    return {
        "job": job_id, "status": rec.get("status"), "attestation": None if att is None else {
            k: att.get(k) for k in ("time_utc", "terms_version", "statements_sha256", "files_sha256")},
        "lines": mine,
        "checks": {
            "every_upload_hash_has_an_upload_deletion_line": bool(hashes) and set(hashes) <= uploads,
            "upload_hashes_without_a_deletion_line": sorted(set(hashes) - uploads),
            "mix_deleted_hours_after_the_email": mix_gap_h,
            "token_cancelled": any(x["op"] == "token_cancelled" for x in mine),
            "legal_hold_events": sorted(held),
            "non_record_files_in_the_job_folder": sum(v for k, v in classes.items() if k not in ("record",)),
        },
        "folder_now": {"files_by_class": classes},
    }


def report(data: Path, *, job: str | None = None, since: str | None = None, until: str | None = None) -> dict:
    """The evidence pack for a job or a date range (UTC days, inclusive). The chain is checked over the whole log."""
    data = Path(data)
    path = data / LOG_FILE
    if job and not re.fullmatch(r"[0-9a-f]{32}", job):
        raise ValueError("a job id is 32 hexadecimal characters")
    lines = [json.loads(x) for x in path.read_bytes().decode("utf-8").splitlines() if x.strip()] \
        if path.exists() else []
    if job:
        lo, hi = float("-inf"), float("inf")
        jobs = [job]
    else:
        lo, hi = _day(since or "1970-01-01"), _day(until or "9999-12-31", end=True) if until else float("inf")
        jobs = sorted({x["job"] for x in lines if x.get("job") and lo <= _when(x["at"]) < hi})
    audits = []
    for p in sorted((data / "audits").glob("*.json")) if (data / "audits").is_dir() else []:
        try:
            day = datetime.strptime(p.stem, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
        except ValueError:
            continue
        if job or lo <= day < hi:
            audits.append(json.loads(p.read_text(encoding="utf-8")))
    return {
        "generated_at": iso(time.time()), "scope": {"job": job, "from": since, "to": until},
        "chain": verify(path), "log_lines": len(lines), "jobs": [_job_section(data, j, lines) for j in jobs],
        "audits": audits,
        "note": ("Compare 'chain.last_hash' for each anchor date with the daily anchor emails. The log proves what "
                 "the software recorded; see DELETION-PROOF.md section 5 for its limits."),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.web.deletion_log", description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", default=os.environ.get("DJAI_DATA", "./djai-data"), help="DJAI_DATA (default: env)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify", help="check the hash chain; exit 1 if it is broken")
    r = sub.add_parser("report", help="the deletion report for a job or a date range")
    r.add_argument("--job")
    r.add_argument("--from", dest="since", metavar="YYYY-MM-DD")
    r.add_argument("--to", dest="until", metavar="YYYY-MM-DD")
    args = ap.parse_args(argv)
    data = Path(args.data)
    if args.cmd == "verify":
        res = verify(data / LOG_FILE)
        print(json.dumps(res, indent=1))
        return 0 if res["ok"] else 1
    if not (args.job or args.since or args.until):
        ap.error("report needs --job, or --from and/or --to")
    try:
        out = report(data, job=args.job, since=args.since, until=args.until)
    except ValueError as exc:
        ap.error(str(exc))
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0 if out["chain"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
