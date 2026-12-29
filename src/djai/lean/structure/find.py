"""Which published text could be this recording's? A wide search on LRCLIB, ranked by the words heard (DJAI-571).

One search for title and artist together often finds nothing where the title alone does, or the artist alone does,
and Arabic titles are filed with their letters taken literally. So: the title alone, the artist alone, and each
Arabic spelling of both. The hits are only candidates; the gate on the recording decides (``folder``).

Only titles and artist names are sent, behind ``DJAI_LYRICS_REF``. Nothing here knows a song.
"""
from __future__ import annotations

import re
import time
from collections.abc import Callable
from pathlib import Path

from .. import lyrics_ref

MAX_QUERIES, MAX_CANDIDATES, DEADLINE_S = 16, 8, 60.0
HEARD_MIN = 0.25             # a text unlike the heard words is not worth an alignment run
_ARABIC = re.compile(r"[\u0600-\u06ff]")
_SWAPS = (("ة", "ه"), ("ه", "ة"), ("ى", "ي"), ("ي", "ى"))       # as written at the end of a word


def spellings(name: str) -> list[str]:
    """The name as given and, for Arabic, the ways its letters are commonly typed."""
    name = " ".join(name.split())
    if not name:
        return []
    out = [name]
    if _ARABIC.search(name):
        plain = re.sub(r"[\u064b-\u065f\u0640]", "", name)
        plain = re.sub("[أإآ]", "ا", plain)
        out.append(plain)
        for old, new in _SWAPS:
            out.append(re.sub(old + r"(?=\s|$)", new, plain))
    return list(dict.fromkeys(out))


def from_file_name(path: Path) -> tuple[str, str]:
    """``(title, artist)`` of "07 - Artist - Title.mp3" and the like, for a file without tags."""
    parts = [p.strip() for p in re.sub(r"_+", " ", path.stem).split(" - ")]
    parts = [p for p in parts if p and not p.isdigit()]
    if not parts:
        return "", ""
    title = re.sub(r"^\d{1,3}[.)\s-]+", "", parts[-1]).strip()
    return title, parts[-2] if len(parts) > 1 else ""


def queries(title: str, artist: str) -> list[dict]:
    titles = [t for x in (lyrics_ref.clean_title(title), title) for t in spellings(x)]
    artists = [a for x in (lyrics_ref.primary_artist(artist), artist) for a in spellings(x)]
    out = [{"track_name": titles[0], "artist_name": artists[0]}] if titles and artists else []
    out += [{"q": t} for t in titles] + [{"q": a} for a in artists]
    return [dict(q) for q in dict.fromkeys(tuple(q.items()) for q in out)][:MAX_QUERIES]


def search(title: str, artist: str, *, get: Callable[[dict], list] | None = None) -> list[dict]:
    """Every distinct record the queries return. A failing query is passed over; all failing raises."""
    if not lyrics_ref.lookup_allowed():
        return []
    if get is None:
        import requests      # deferred: only an allowed lookup sends anything

        session = requests.Session()

        def get(params: dict) -> list:
            response = session.get(f"{lyrics_ref.API}/search", params=params, timeout=lyrics_ref.request_timeout(),
                                   headers={"User-Agent": lyrics_ref.USER_AGENT})
            response.raise_for_status()
            return response.json()

    found: dict[object, dict] = {}
    asked, failed, stop = queries(title, artist), 0, time.monotonic() + DEADLINE_S
    for params in asked:
        if time.monotonic() > stop:
            break
        try:
            for record in get(params) or []:
                if isinstance(record, dict) and "id" in record and not record.get("instrumental"):
                    found.setdefault(record["id"], record)
        except Exception:
            failed += 1
    if asked and failed == len(asked):
        raise ConnectionError("LRCLIB unreachable")
    return list(found.values())


def rank(records: list[dict], title: str, artist: str, duration_s: float, heard: str = "") -> list[dict]:
    """Best candidates first. With heard words they decide, and a record unlike them is dropped, whatever its title.
    Without, only a record whose title matches is kept: title, then artist, then the nearer length."""
    want = lyrics_ref.clean_title(title)

    def near(r: dict) -> float:
        return -abs(float(r.get("duration") or 0) - duration_s)

    scored = []
    for r in records:
        text = r.get("plainLyrics") or " ".join(x["text"] for x in lyrics_ref.parse_lrc(r.get("syncedLyrics")))
        if not text:
            continue
        if heard:
            likeness = lyrics_ref.text_dice(text, heard)
            if likeness >= HEARD_MIN:
                scored.append(((likeness, near(r)), r))
        else:
            score = lyrics_ref.score_candidate(r, None, want, artist)
            if score > -1e8:
                scored.append(((score, near(r)), r))
    return [r for _, r in sorted(scored, key=lambda x: x[0], reverse=True)][:MAX_CANDIDATES]
