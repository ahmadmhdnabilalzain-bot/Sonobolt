"""Small helpers the web modules share: file names, JSON on disk, time text and the operations log."""
from __future__ import annotations

import json
import logging
import math
import os
import re
import shutil
import threading
import time
import unicodedata
from pathlib import Path

ALLOWED_EXTENSIONS = (".mp3", ".wav", ".m4a", ".flac")
AUDIO_FORMATS = {"mp3", "wav", "flac", "m4a"}   # ffprobe's format names for ALLOWED_EXTENSIONS
LOG = logging.getLogger("djai.jobs")
WINDOWS_DEVICES = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}


def event(name: str, **fields) -> None:
    """One JSON line for operators: ids, stages, times, counts and error types. Never titles, file names,
    customer details or engine messages, which can quote lyrics."""
    LOG.info(json.dumps({"time": round(time.time(), 3), "event": name, **fields}, default=str))


def sanitize_filename(name: str, *, max_len: int = 120) -> str:
    """Safe single path component that keeps letters of any script, digits,
    spaces, ``.-_()``. Directory parts, control characters and leading dots go."""
    name = unicodedata.normalize("NFKC", str(name or ""))
    name = re.split(r"[\\/]", name)[-1]                        # basename on any OS
    name = "".join(c for c in name if unicodedata.category(c)[0] != "C")
    name = re.sub(r"[^\w\s.\-()\[\]&,'+]", "_", name, flags=re.UNICODE)
    m = re.search(r"\.([A-Za-z0-9]{1,5})$", name)
    ext = "." + m.group(1) if m else ""
    stem = name[: len(name) - len(ext)]
    stem = re.sub(r"\.{2,}", ".", re.sub(r"\s+", " ", stem)).strip(" .")
    name = stem + ext
    if len(name) > max_len:
        stem = stem[: max_len - len(ext)].rstrip(" .")
    if not stem.strip(" ._-") or stem.split(".")[0].upper() in WINDOWS_DEVICES:
        stem = "song"
    return stem + ext


def display_title(filename: str) -> str:
    """Readable title from an upload name: ``01. Artist_-_Title (HD).mp3``
    -> ``Artist - Title``."""
    stem = os.path.splitext(re.split(r"[\\/]", unicodedata.normalize("NFKC", filename or ""))[-1])[0]
    stem = "".join(c for c in stem if unicodedata.category(c)[0] != "C")
    stem = stem.replace("_", " ")
    stem = re.sub(r"[\(\[][^)\]]*(official|video|audio|lyric|lyrics|visualizer|\bhd\b|\bhq\b)[^)\]]*[\)\]]",
                  "", stem, flags=re.I)
    stem = re.sub(r"^\s*\d{1,3}\s*[.\-)_:]\s*", "", stem)       # leading track number
    stem = re.sub(r"\s+", " ", stem).strip(" -.")
    return stem[:150] or "Untitled"


def sniff_audio(head: bytes, ext: str) -> bool:
    """Cheap container check of the first bytes against the claimed extension."""
    ext = ext.lower()
    if ext == ".wav":
        return head[:4] in (b"RIFF", b"RF64") and head[8:12] == b"WAVE"
    if ext == ".flac":
        return head[:4] == b"fLaC" or (head[:3] == b"ID3" and b"fLaC" in head)
    if ext == ".m4a":
        return head[4:8] == b"ftyp"
    if ext == ".mp3":
        return head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)
    return False


def json_safe(x):
    """Replace NaN/inf (setplan uses -inf for infeasible joints) so browsers can parse."""
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {str(k): json_safe(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [json_safe(v) for v in x]
    if isinstance(x, Path):
        return str(x)
    if hasattr(x, "item") and callable(x.item):          # numpy scalars
        try:
            return json_safe(x.item())
        except Exception:
            return str(x)
    return x


def atomic_write_json(path: Path, value) -> None:
    tmp = path.with_name(path.name + f".{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(json_safe(value), indent=1, ensure_ascii=False, allow_nan=False))
    for attempt in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:       # Windows: a reader (scanner, indexer) has the file open for a moment
            if attempt == 39:
                raise
            time.sleep(0.05)


def fmt_time(s: float | None) -> str:
    if s is None:
        return ""
    s = max(0, int(round(float(s))))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def link_or_copy(src: Path, dst: Path) -> None:
    if dst.exists():              # a resumed job
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)
