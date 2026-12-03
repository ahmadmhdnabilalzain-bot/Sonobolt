"""Song title and artist from the file itself: ID3/container tags, else the file name, else what the customer typed.

No audio fingerprint and no outside service (docs/analysis/ANALYSIS-SPEC.md, decision 8): tags are read with the
local ``ffprobe``, names are cleaned with the rules below. The record says which source gave the title.

Limits: tags and file names are whatever the uploader had; a wrong tag is reported as ``tags``. A file name
without " - " gives a title and no artist (guessing the split would be wrong more often than right).
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

SOURCES = ("tags", "filename", "user", "unknown")

_NOISE = (r"official(?:\s+(?:music|lyric|lyrics|audio|video|hd|4k))*(?:\s+video)?", r"music\s+video",
          r"lyric(?:s)?(?:\s+video)?", r"audio", r"visuali[sz]er", r"hd", r"hq", r"4k", r"explicit", r"clean",
          r"video\s+clip", r"clip\s+officiel", r"full\s+song", r"(?:remaster(?:ed)?|re-?master)(?:\s+\d{2,4})?",
          r"\d{4}\s+remaster(?:ed)?", r"radio\s+edit", r"single\s+version", r"mono|stereo")
_NOISE_RE = "|".join(f"(?:{n})" for n in _NOISE)
_BRACKETED_NOISE = re.compile(rf"\s*[\(\[]\s*(?:{_NOISE_RE})\s*[\)\]]", re.I)
_BRACKETED_FEAT = re.compile(r"\s*[\(\[]\s*(?:feat|ft|featuring|with)\b\.?[^\)\]]*[\)\]]", re.I)
_PIPE_TAIL = re.compile(rf"\s*[|｜]\s*(?:{_NOISE_RE}).*$", re.I)
_DASH_TAIL = re.compile(rf"\s+[-–—]\s+(?:{_NOISE_RE})(?:\s+\d{{2,4}})?\s*$", re.I)
_LEADING_NUMBER = re.compile(r"^\s*\d{1,3}\s*(?:[.\-_)]\s*|\s+-\s+)")
_SEPARATOR = re.compile(r"\s+[-–—]\s+")


def _tidy(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("_", " ")).strip(" .-–—|")


def clean_title(raw: str) -> str:
    """Remove "(Official Video)", "[Lyrics]", "(feat. X)", " - Remastered 2011", "| Official Audio" and the like."""
    text = raw or ""
    for rx in (_BRACKETED_NOISE, _BRACKETED_FEAT, _PIPE_TAIL, _DASH_TAIL):
        text = rx.sub("", text)
    return _tidy(text)


def split_filename(name: str) -> tuple[str | None, str | None]:
    """``(artist, title)`` from a file name or stem. Only "Artist - Title" (spaced dash) is split."""
    stem = Path(name).stem if re.search(r"\.[A-Za-z0-9]{2,4}$", name or "") else (name or "")
    stem = _LEADING_NUMBER.sub("", stem.replace("_", " "))
    stem = _tidy(_PIPE_TAIL.sub("", stem))
    if not stem:
        return None, None
    parts = _SEPARATOR.split(stem, maxsplit=1)
    if len(parts) == 2 and parts[0].strip() and parts[1].strip():
        return parts[0].strip(), parts[1].strip()
    return None, stem


def read_tags(path: str | Path) -> dict:
    """``{"title", "artist", "album"}`` (empty strings become None) from the container tags; ``{}`` when ffprobe
    is missing or the file has none. Local only."""
    try:
        out = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
                             capture_output=True, text=True, timeout=30, check=True).stdout
        tags = {k.lower(): v for k, v in (json.loads(out).get("format", {}).get("tags") or {}).items()}
    except Exception:
        return {}
    return {k: (str(tags.get(k) or "").strip() or None) for k in ("title", "artist", "album")}


def _meta(title, artist, album, source, cleaned_from, language) -> dict:
    return {"title": title, "artist": artist, "album": album, "source": source,
            "cleaned_from": cleaned_from, "language": language}


def _cleaned(raw: str) -> tuple[str | None, str | None]:
    """(clean title, raw when cleaning changed it)."""
    title = clean_title(raw)
    return (title or None), (raw if title and title != raw.strip() else None)


def build(path: str | Path | None = None, tags: dict | None = None, filename: str | None = None,
          user: dict | None = None, language: str | None = None) -> dict:
    """The record's ``metadata`` block. Order: ``user`` (what the order form supplied), ``tags`` (given, else read
    from ``path``), the file name (``filename``, else ``path``'s name), else unknown. Title and artist always come
    from the same source."""
    user = user or {}
    if str(user.get("title") or "").strip():
        title, was = _cleaned(str(user["title"]).strip())
        return _meta(title, str(user.get("artist") or "").strip() or None,
                     str(user.get("album") or "").strip() or None, "user", was, language)
    if tags is None and path is not None:
        tags = read_tags(path)
    tags = tags or {}
    if str(tags.get("title") or "").strip():
        title, was = _cleaned(str(tags["title"]).strip())
        return _meta(title, str(tags.get("artist") or "").strip() or None,
                     str(tags.get("album") or "").strip() or None, "tags", was, language)
    name = filename or (Path(path).name if path is not None else None)
    if name:
        artist, raw_title = split_filename(name)
        if raw_title:
            title, was = _cleaned(raw_title)
            if title:
                return _meta(title, artist, None, "filename", was, language)
    return _meta(None, str(tags.get("artist") or "").strip() or None,
                 str(tags.get("album") or "").strip() or None, "unknown", None, language)


def read_genre_tag(path: str | Path) -> str | None:
    """The raw ``genre`` container tag (ID3 TCON, Vorbis GENRE, MP4 ``©gen``) as text, or None. Local ``ffprobe`` only.
    Kept apart from ``read_tags`` so that function's result is unchanged. The text is whatever the uploader had:
    normalise it with ``djai.lean.genre_fit.tag_prior``, which turns it into a weak prior and never an override."""
    try:
        out = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
                             capture_output=True, text=True, timeout=30, check=True).stdout
        tags = {k.lower(): v for k, v in (json.loads(out).get("format", {}).get("tags") or {}).items()}
    except Exception:
        return None
    return str(tags.get("genre") or "").strip() or None
