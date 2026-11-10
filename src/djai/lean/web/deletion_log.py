"""The deletion log: the evidence that audio was deleted (docs/legal/DELETION-PROOF.md 2.1, CODE-CHANGES D1-D3, D11).

``DATA_DIR/deletions.jsonl`` is append-only. One JSON line per file deleted, with its size, path class (``upload``,
``song``, ``stem``, ``work``, ``mix``, ``temp``, ``error_file``, ``record``, ``invoice``), when it was created, last
changed and deleted, how, and why; never a file name, a title, an email or an IP address. Uploads, songs (hard links
of uploads), the mix, records and invoices carry their SHA-256, taken before the deletion. Stems, working files and
temp files carry ``sha256: null`` and are identified by size, modification time and class: hashing tens of GB of
intermediates would add minutes to every job for evidence nobody can match to anything. Other lines (``op``):
``token_cancelled``, ``hold_set``, ``hold_lifted``, ``record_purged``, ``audit``.

Every line carries ``prev``, the SHA-256 of the previous line's exact text, so editing or removing any line breaks
every later one. The last line is covered by nothing after it until the next line is written, and a log rewritten from
its start with a recomputed chain looks valid on its own. Both are why the service emails the latest ``seq`` and hash
every day (``self_audit.send_anchor``): ``verify --anchor SEQ:SHA`` checks the file against any such email, and the
daily audit checks every anchor it sent before.

Several processes may append (a second worker, a repair command): a lock file serialises read-tail-and-append, and the
tail is read again when the file's size is not the one this process last wrote.

Run it as a program to check or report (stdlib only, reads the files; nothing is changed)::

    python -m djai.lean.web.deletion_log verify [--data DIR] [--anchor SEQ:SHA ...]
    python -m djai.lean.web.deletion_log report --job JOB_ID [--data DIR]
    python -m djai.lean.web.deletion_log report --from 2026-11-01 --to 2026-11-30 [--data DIR]

``report`` is the pack a regulator gets for a job or a period: the job's attestation hashes, its deletion lines, the
check of each promise (every upload hash has an ``upload`` line, the mix went about 24 hours after the email, the
token was cancelled), the chain result, the daily anchors with the hash the file gives now at each anchor's line, the
audits, and what the job's folder holds now.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import logging
import os
import re
import shutil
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
HASH_CACHE_MAX = 50_000          # entries of ``DeletionLog.hashes``; the oldest go first (a job under a legal hold keeps its files)
HASHED_KINDS = frozenset({"upload", "song", "mix", "error_file", "record", "invoice"})          # the rest: size and mtime
# Why a file went. The spec's list plus ``record_expired`` (the 6 and 7 year purges) and ``temp_discarded`` (a temp
# file or folder a step made and threw away). ``account_deleted`` is for the accounts code (``log_deletion``).
# ``malware_refused`` and ``scan_failed``: the uploads of an order the malware scan flagged or could not complete
# (``avscan.py``).
REASONS = frozenset({"render_ready", "link_expired", "job_failed", "withdrawn", "account_deleted", "takedown",
                     "stray_24h", "legal_hold_lifted", "record_expired", "temp_discarded", "order_refused",
                     "blocked", "malware_refused", "scan_failed"})
ACTIVE: "DeletionLog | None" = None          # the running app's log, for code that has no manager (``log_deletion``)


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def remove(p: Path) -> None:
    """Raises when it cannot delete: a job is never marked deleted while audio remains. One locked file
    in a folder does not save the rest of the folder."""
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p, ignore_errors=True)
        if p.exists():
            shutil.rmtree(p)          # again, for the real error
    else:
        p.unlink(missing_ok=True)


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


def inventory(root: Path, base: Path | None = None, kind: str | None = None, cache: dict | None = None) -> list[dict]:
    """Every regular file at or under ``root`` with its size, times and (for ``HASHED_KINDS``) SHA-256, taken before
    anything is deleted. ``base`` is the job's folder, for the path class; ``kind`` forces one (the temp and stray
    cases). ``cache`` maps (device, inode, size, mtime) to a hash: a hash taken earlier, off any lock, is reused while
    the file is still the same size and age, and a hard link (an upload and its song) is hashed once. A file that
    cannot be read is listed without a hash and is deleted all the same: deletion is never held up by evidence.
    Links are not followed."""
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
        try:
            k = kind or path_class(p.relative_to(base).parts if base else ())
        except ValueError:
            k = kind or "work"
        entry = {"path": p, "kind": k, "bytes": st.st_size, "created": iso(min(st.st_mtime, st.st_ctime)),
                 "mtime": iso(st.st_mtime), "sha256": None}
        if k in HASHED_KINDS:
            key = (st.st_dev, st.st_ino or str(p), st.st_size, st.st_mtime_ns)
            entry["_key"] = key
            try:
                if cache is not None and key in cache:
                    entry["sha256"] = cache[key]
                else:
                    entry["sha256"] = file_sha256(p)
                    if cache is not None:
                        if len(cache) >= HASH_CACHE_MAX:
                            with contextlib.suppress(RuntimeError, StopIteration):          # another thread changed it
                                cache.pop(next(iter(cache)), None)
                        cache[key] = entry["sha256"]
            except OSError as exc:
                entry["hash_error"] = type(exc).__name__
        out.append(entry)
    return out


@contextlib.contextmanager
def _file_lock(path: Path):
    """An exclusive lock on ``path`` (created if absent) across processes. POSIX ``flock``; Windows ``msvcrt``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as f:
        if os.name == "nt":
            import msvcrt          # deferred: Windows only; the module does not exist elsewhere
            while True:
                f.seek(0)
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.005)
        else:
            import fcntl          # deferred: POSIX only; the module does not exist on Windows
            fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == "nt":
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


class DeletionLog:
    """The append-only chained file. Safe across threads and processes; ``append`` returns after the lines are on
    disk (fsync)."""

    def __init__(self, path: Path, clock=time.time):
        self.path = Path(path)
        self.lock_path = self.path.with_name(self.path.stem + ".lock")
        self.clock = clock
        self.hashes: dict = {}          # see ``inventory``'s cache
        self._lock = threading.Lock()
        self._seq = 0
        self._last = GENESIS
        self._size = -1          # the file's size when this process last read or wrote it; -1: not read yet
        self.on_alert = None          # alerts.py sets it: (key, subject, lines) -> the operator's email as well as the log
        self.early_alerts: list = []          # raised before it was set (the file is read in the constructor's caller)

    def _alert(self, key: str, subject: str, *lines: str) -> None:
        """Every ALERT below is also an email to the operator, once per ``key`` (alerts.py). Never raises."""
        if self.on_alert is None:
            self.early_alerts.append((key, subject, list(lines)))
            return
        try:
            self.on_alert(key, subject, list(lines))
        except Exception as exc:          # noqa: BLE001 - the type only
            log.warning("could not queue the alert email %s (%s)", key, type(exc).__name__)

    # ponytail: the whole file is read when another process has appended; seek from the end if it passes ~100 MB
    def _load(self) -> None:
        self._seq, self._last = 0, GENESIS
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            self._size = 0
            return
        if raw and not raw.endswith(b"\n"):          # a torn write: it never reported success, so it goes
            keep = raw.rfind(b"\n") + 1
            with open(self.path, "r+b") as f:
                f.truncate(keep)
            raw = raw[:keep]
            log.error("ALERT: the deletion log ended in a partial line (a crash during a write); it was cut off")
            self._alert(f"deletion_log_cut:{iso(self.clock())[:10]}", "deletion log cut",
                        "The deletion log ended in a partial line (a crash during a write); it was cut off.")
        lines = raw.splitlines()
        if lines:
            self._seq = json.loads(lines[-1])["seq"]
            self._last = hashlib.sha256(lines[-1]).hexdigest()
        self._size = len(raw)

    def _sync(self) -> None:
        """Read the tail again unless the file is the size this process left it (caller holds both locks)."""
        try:
            size = self.path.stat().st_size
        except FileNotFoundError:
            size = 0
        if size != self._size:
            self._load()

    def append(self, *entries: dict) -> list[dict]:
        """Add one line per entry (``op`` and its fields; ``seq``, ``at`` and ``prev`` are set here)."""
        if not entries:
            return []
        with self._lock, _file_lock(self.lock_path):
            try:
                self._sync()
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
                    self._size = f.tell()
            except Exception:
                self._size = -1          # the file may have a torn tail: read it afresh next time
                raise
            self._seq, self._last = seq, prev
            return records

    def tail(self) -> tuple[int, str]:
        """The latest line number and its hash: what the daily anchor email carries."""
        with self._lock, _file_lock(self.lock_path):
            self._sync()
            return self._seq, self._last

    def record_deleted(self, entries: list[dict], *, job: str | None, reason: str, method: str,
                       op: str = "deleted") -> int:
        """Log the files of an ``inventory`` that no longer exist, so a failed deletion is never claimed. Never
        raises: the files are gone already, so a log that cannot be written is an ERROR for the operator, not a
        reason to fail the job (the self-audit and the daily anchor still show the gap)."""
        gone = [e for e in entries if not os.path.lexists(e["path"])]
        for e in gone:
            self.hashes.pop(e.get("_key"), None)
        if not gone:
            return 0
        try:
            self.append(*({"op": op, "job": job, "kind": e["kind"], "sha256": e["sha256"], "bytes": e["bytes"],
                           "created": e["created"], "mtime": e["mtime"], "method": method, "reason": reason,
                           **({"hash_error": e["hash_error"]} if "hash_error" in e else {})} for e in gone))
        except Exception as exc:          # noqa: BLE001 - the type only
            log.error("ALERT: %d deletions of job %s could not be written to the deletion log (%s); "
                      "the evidence has a gap", len(gone), job, type(exc).__name__)
            self._alert(f"deletion_log_gap:{job}", "deletion log has a gap",
                        f"{len(gone)} deletions of job {job} could not be written to the deletion log "
                        f"({type(exc).__name__}); the evidence has a gap.")
            return 0
        return len(gone)

    def event(self, op: str, job: str | None, **fields) -> None:
        """One non-file line (``token_cancelled``, ``hold_set``, ``audit`` ...); same no-raise rule."""
        try:
            self.append({"op": op, "job": job, **fields})
        except Exception as exc:          # noqa: BLE001
            log.error("ALERT: a %s line for job %s could not be written to the deletion log (%s)",
                      op, job, type(exc).__name__)
            self._alert(f"deletion_log_line:{op}:{job}", "deletion log line not written",
                        f"A {op} line for job {job} could not be written to the deletion log ({type(exc).__name__}).")

    def read(self) -> list[dict]:
        try:
            return [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines() if x.strip()]
        except FileNotFoundError:
            return []


def log_deletion(path: Path, reason: str, *, job: str | None = None, kind: str | None = None,
                 base: Path | None = None, op: str = "deleted", log: DeletionLog | None = None,
                 remove=remove) -> None:
    """Delete ``path`` (a file or a folder) and write one line for each file really gone: hashed first where the
    class is hashed, logged after, so a file that would not go is never claimed. Raises what ``remove`` raises. The
    one door for code that deletes audio or its derivatives: the job manager, MVSEP, the accounts code (reason
    ``account_deleted``). ``log`` defaults to the running app's."""
    if reason not in REASONS:
        raise ValueError(f"unknown deletion reason {reason!r}")
    log = log or ACTIVE
    path = Path(path)
    entries = inventory(path, base, kind or ("work" if base is None else None), log.hashes if log else None)
    method = "rmtree" if path.is_dir() and not path.is_symlink() else "unlink"
    try:
        remove(path)
    finally:
        if log is not None:
            log.record_deleted(entries, job=job, reason=reason, method=method, op=op)


def parse_anchor(text: str) -> tuple[int, str]:
    """``SEQ:SHA``, as in the daily anchor email."""
    seq, _, sha = text.partition(":")
    if not seq.isdigit() or int(seq) < 1 or not re.fullmatch(r"[0-9a-f]{64}", sha.lower()):
        raise ValueError(f"an anchor is SEQ:SHA256, not {text!r}")
    return int(seq), sha.lower()


def verify(path: Path, anchors: list[tuple[int, str]] | tuple = ()) -> dict:
    """Check every line's JSON, ``seq`` (1, 2, 3 ...) and ``prev`` (the hash of the line before), and then each
    anchor ``(seq, sha)``: the hash of line ``seq`` must be the one that was emailed. ``ok`` is False at the first
    fault, which ``error`` names by line number. An empty or absent log is valid and has no lines."""
    path = Path(path)
    result = {"ok": True, "lines": 0, "last_seq": 0, "last_hash": GENESIS, "error": None, "anchors_checked": 0}
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        raw = b""

    def fail(n, why):
        return {**result, "ok": False, "error": f"line {n}: {why}"}
    if raw and not raw.endswith(b"\n"):
        return fail(raw.count(b"\n") + 1, "partial last line")
    want = {}
    for seq, sha in anchors:
        want.setdefault(seq, set()).add(sha)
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
        if n in want:
            if prev not in want[n]:
                return fail(n, "the hash of this line is not the one emailed as the anchor (the log was rewritten)")
            result["anchors_checked"] += len(want.pop(n))
    if want:
        return fail(min(want), f"an anchor names a line beyond the end of the log ({result['lines']} lines): "
                               "the log was cut short")
    return result


def stored_anchors(data: Path) -> list[tuple[int, str]]:
    """The anchors this service has emailed: the ``log_tail`` of every ``audits/<day>.json`` whose email went."""
    out = []
    for p in sorted((Path(data) / "audits").glob("*.json")):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            if rec.get("anchor_emailed"):
                out.append((int(rec["log_tail"]["seq"]), rec["log_tail"]["sha256"]))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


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


def line_hashes(path: Path, seqs: set[int]) -> dict[int, str]:
    """The hash of the text of each wanted line, as the file has it now."""
    out = {}
    try:
        for n, line in enumerate(Path(path).read_bytes().split(b"\n"), 1):
            if n in seqs:
                out[n] = hashlib.sha256(line).hexdigest()
    except FileNotFoundError:
        pass
    return out


def report(data: Path, *, job: str | None = None, since: str | None = None, until: str | None = None,
           anchors: list[tuple[int, str]] | tuple = ()) -> dict:
    """The evidence pack for a job or a date range (UTC days, inclusive). The chain is checked over the whole log,
    against every anchor the service emailed (from ``audits/``) and any given."""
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
    mine = list(anchors)
    emailed = stored_anchors(data)
    now_at = line_hashes(path, {s for s, _ in [*emailed, *mine]})
    return {
        "generated_at": iso(time.time()), "scope": {"job": job, "from": since, "to": until},
        "chain": verify(path, [*emailed, *mine]), "log_lines": len(lines),
        "anchors": [{"seq": s, "emailed_sha256": h, "sha256_now": now_at.get(s), "match": now_at.get(s) == h}
                    for s, h in [*emailed, *mine]],
        "jobs": [_job_section(data, j, lines) for j in jobs],
        "audits": audits,
        "note": ("'anchors' lists each anchor the service emailed (and any you gave) with the hash the file gives now "
                 "at that line; compare 'emailed_sha256' with the anchor emails themselves. The log proves what the "
                 "software recorded; see DELETION-PROOF.md section 5 for its limits."),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m djai.lean.web.deletion_log", description=__doc__.split("\n\n")[0])
    ap.add_argument("--data", default=os.environ.get("DJAI_DATA", "./djai-data"), help="DJAI_DATA (default: env)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify", help="check the hash chain and any anchors; exit 1 if it is broken")
    r = sub.add_parser("report", help="the deletion report for a job or a date range")
    r.add_argument("--job")
    r.add_argument("--from", dest="since", metavar="YYYY-MM-DD")
    r.add_argument("--to", dest="until", metavar="YYYY-MM-DD")
    for p in (v, r):
        p.add_argument("--anchor", action="append", default=[], metavar="SEQ:SHA",
                       help="a line number and hash from a daily anchor email (repeat for several); the anchors "
                            "the service emailed are checked from audits/ as well")
    args = ap.parse_args(argv)
    data = Path(args.data)
    try:
        given = [parse_anchor(a) for a in args.anchor]
    except ValueError as exc:
        ap.error(str(exc))
    if args.cmd == "verify":
        res = verify(data / LOG_FILE, [*stored_anchors(data), *given])
        print(json.dumps(res, indent=1))
        return 0 if res["ok"] else 1
    if not (args.job or args.since or args.until):
        ap.error("report needs --job, or --from and/or --to")
    try:
        out = report(data, job=args.job, since=args.since, until=args.until, anchors=given)
    except ValueError as exc:
        ap.error(str(exc))
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0 if out["chain"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
