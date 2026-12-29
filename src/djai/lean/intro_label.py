"""What may be printed of a song: its file number, never its title, artist or file name."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path


def label(path: str | Path, number: int | None = None) -> str:
    """The number the file name starts with, else ``number``, else a digest of the name."""
    found = re.match(r"\d+", Path(path).name)
    if found:
        return found.group(0)
    return f"{number:02d}" if number is not None else "x" + hashlib.sha256(Path(path).name.encode()).hexdigest()[:6]


def scrub(text: str, names) -> str:
    """``text`` with every one of ``names`` (longest first) replaced."""
    for name in sorted({str(n) for n in names if n and len(str(n)) > 2}, key=len, reverse=True):
        text = re.sub(re.escape(name), "#", text, flags=re.I)
    return text
