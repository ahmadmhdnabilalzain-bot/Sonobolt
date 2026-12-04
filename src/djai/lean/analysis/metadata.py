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


# ------------------------------------------------------------------ placeholders, artists, query forms
_PLACEHOLDERS = frozenset({
    "unknown", "unknown artist", "unknown title", "unknown track", "unknown album", "track", "audio track",
    "untitled", "untitled track", "title", "artist", "album", "no title", "no artist", "various artists",
    "various", "undefined", "null", "none", "n a", "na", "no song playing", "غير معروف", "مجهول", "بدون عنوان"})


def is_placeholder(text: str | None) -> bool:
    """True when the whole string is an empty tag value ("Unknown", "Track 01", "Audio Track", "Untitled 3").
    Whole-string match only, so "Unknown Pleasures" is a real title."""
    raw = (text or "").casefold()
    t = re.sub(r"[\d_\W]+", " ", raw, flags=re.U).strip()
    if not t:
        return not re.search(r"\w", raw.replace("_", ""), re.U)       # "1999" is a title, "--" is nothing
    return t in _PLACEHOLDERS


_ARTIST_SPLIT = re.compile(r"\s*(?:\s(?:feat|ft|featuring|with|vs|x)\.?\s|[&×;,/])\s*", re.I)
_SHORT_SLASH = re.compile(r"\b[A-Za-z]{1,3}/[A-Za-z]{1,3}\b")


def split_artists(artist: str | None) -> list[str]:
    """Credited artists of one artist string, in order: "A feat. B", "A ft B", "A featuring B", "A with B",
    "A & B", "A × B", "A vs. B", "A x B", "A / B", "A, B", "A; B". "AC/DC" (short names around a slash) stays one."""
    text = (artist or "").strip()
    if not text:
        return []
    keep: dict[str, str] = {}
    for i, m in enumerate(_SHORT_SLASH.finditer(text)):
        keep[f"\x00{i}\x00"] = m.group(0)
    for k, v in keep.items():
        text = text.replace(v, k, 1)
    out = []
    for part in _ARTIST_SPLIT.split(text):
        for k, v in keep.items():
            part = part.replace(k, v)
        part = part.strip(" .")
        if part and part not in out:
            out.append(part)
    return out


def primary_artist(artist: str | None) -> str:
    return (split_artists(artist) or [""])[0]


_VARIANT_WORDS = r"(?:remix|mix|edit|version|live|acoustic|instrumental|karaoke|radio|extended|club|dub|rework|bootleg|demo)"
_BRACKETED_VARIANT = re.compile(rf"\s*[\(\[][^\)\]]*\b{_VARIANT_WORDS}\b[^\)\]]*[\)\]]", re.I)
_DASH_VARIANT = re.compile(rf"\s+[-–—]\s+[^-–—]*\b{_VARIANT_WORDS}\b[^-–—]*$", re.I)
_BRACKET_ANY = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_PADDED_NUMBER = re.compile(r"^\s*0\d{1,2}\s*(?:[.\-_)]\s*|\s+-\s+|\s+)")
_SEPARATED_NUMBER = re.compile(r"^\s*\d{1,3}\s*(?:[.\-_)]\s*|\s+-\s+)")


def query_title(raw: str) -> str:
    """Title for an outside lookup (a lyric reference): everything ``clean_title`` removes, plus remix / edit /
    live / version brackets. The record's own title keeps those (``clean_title``)."""
    text = clean_title(raw)
    for rx in (_BRACKETED_VARIANT, _DASH_VARIANT):
        text = rx.sub("", text)
    return _tidy(text) or _tidy(clean_title(raw))


def strip_track_number(raw: str) -> str:
    """Leading track number off a title. Zero-padded numbers ("01 Song") and numbers with a separator
    ("1. Song", "02 - Song") go; a bare "99 Luftballons", "21 Guns" or "1999" stay."""
    text = raw or ""
    for rx in (_SEPARATED_NUMBER, _PADDED_NUMBER):
        stripped = rx.sub("", text, count=1)
        if stripped.strip() and stripped != text:
            return stripped.strip()
    return text.strip()


def query_ladder(title: str | None, artist: str | None) -> list[tuple[str, str]]:
    """Ordered, de-duplicated (title, artist) pairs to try: exact as given, then the bracket-stripped title with the
    primary artist, then the track-number-stripped title. Placeholders ("Unknown", "Track 01") give no query."""
    if is_placeholder(title):
        return []
    art = "" if is_placeholder(artist) else (artist or "").strip()
    t0 = (title or "").strip()
    rungs = [(t0, art), (query_title(t0), primary_artist(art)), (query_title(strip_track_number(t0)), primary_artist(art))]
    out: list[tuple[str, str]] = []
    for t, a in rungs:
        if t and (t, a) not in out:
            out.append((t, a))
    return out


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
    tags = dict(tags or {})
    for key in ("title", "artist"):                      # "Unknown", "Track 01": not a tag, fall through
        if is_placeholder(tags.get(key)):
            tags[key] = None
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
