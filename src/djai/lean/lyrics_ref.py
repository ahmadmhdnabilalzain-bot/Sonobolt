"""Reference (time-synced) lyrics from LRCLIB, cached per track.

Method: artist/title come from the file's ID3 tags (ffprobe), else from the
playlist input manifest filename. LRCLIB ``/api/get`` (exact signature) and
``/api/search`` are queried with a cleaned title ("feat.", "Remastered",
"Original 1996" ... removed) and the primary artist; the candidate whose
``duration`` best matches the file wins, synced lyrics preferred. The chosen
record is cached to ``<track>/lyrics_ref.json`` (work dir only: lyrics are
copyrighted and never go into the repository).

Limits: LRCLIB is crowd-sourced; line times are typically within ~0.5 s but
can belong to another edit of the song (the alignment step in ``structure``
re-times every line on this file's own Whisper words). Offline / no match ->
``None`` (callers fall back to ASR-only structure).

Switch (AGENTS.md: no API calls in the analysis path; CODE-CHANGES C14): ``DJAI_LYRICS_LOOKUP=1`` allows the
LRCLIB request, ``0`` forbids it. Unset, it is off when ``DJAI_PRODUCTION=1`` (the customer app) and on
elsewhere (research runs). Off, nothing is sent and the structure and word timing use the transcribed words only.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

API = "https://lrclib.net/api"
USER_AGENT = "Sonobolt/1.0 (https://sonobolt.com; support@sonobolt.com)"          # C9: who is asking, and how to reach us
CACHE_NAME = "lyrics_ref.json"

def lookup_allowed() -> bool:
    """Whether this process may ask LRCLIB (module doc). Read at each call."""
    value = os.environ.get("DJAI_LYRICS_LOOKUP", "").strip()
    return value == "1" if value else os.environ.get("DJAI_PRODUCTION") != "1"


_LRC_TIME = re.compile(r"\[(\d+):(\d+(?:[.:]\d+)?)\]")


# ---------------------------------------------------------------- metadata
def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^\w]+", " ", s).strip()


def clean_title(title: str) -> str:
    t = re.sub(r"\s*[\(\[](feat|ft|with)\.?[^\)\]]*[\)\]]", "", title or "", flags=re.I)
    t = re.sub(r"\s+-\s+(.*remaster.*|original.*|radio edit.*|single version.*|pilule bleue.*|"
               r"live.*|edit.*|extended.*|mono.*|stereo.*)$", "", t, flags=re.I)
    return t.strip().rstrip(".").strip()


def primary_artist(artist: str) -> str:
    return re.split(r"\s*(?:/|,|&|;| feat\.? | ft\.? | x )\s*", artist or "", flags=re.I)[0].strip()


def _audio_path(track_dir: Path, record: dict | None) -> Path | None:
    num = track_dir.name
    cands = []
    if record:
        p = Path(record.get("source", {}).get("path", ""))
        if p.is_absolute():
            cands.append(p)
        else:
            cands += [track_dir.parent.parent / p, track_dir.parent / p, Path.cwd() / p]
    cands.append(track_dir.parent.parent / "inputs" / f"{num}.mp3")
    return next((c for c in cands if c.is_file()), None)


def ffprobe_tags(path: Path) -> dict:
    try:
        out = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
                             capture_output=True, text=True, timeout=30, check=True).stdout
        fmt = json.loads(out).get("format", {})
    except Exception:
        return {}
    tags = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
    return {"artist": tags.get("artist", ""), "title": tags.get("title", ""),
            "album": tags.get("album", ""), "duration": float(fmt.get("duration") or 0) or None}


def track_meta(track_dir: str | Path) -> dict:
    """Artist / title / duration of a work track dir (``tracks/NN``)."""
    track_dir = Path(track_dir)
    rec = None
    if (track_dir / "analysis.json").exists():
        rec = json.loads((track_dir / "analysis.json").read_text())
    meta = {"artist": "", "title": "", "album": "", "duration": None, "path": None}
    path = _audio_path(track_dir, rec)
    if path is not None:
        meta.update({k: v for k, v in ffprobe_tags(path).items() if v})
        meta["path"] = str(path)
    if rec:
        meta["duration"] = float(rec["source"]["duration_s"])
    if not meta["title"]:
        manifest = track_dir.parent.parent / "inputs" / "playlist24-inputs.json"
        if manifest.exists():
            for f in json.loads(manifest.read_text()).get("files", []):
                if f"{int(f.get('order', -1)):02d}" == track_dir.name:
                    meta["title"] = re.sub(r"^\d+\.\s*", "", Path(f["filename"]).stem)
    return meta


# ---------------------------------------------------------------- LRC parsing
def parse_lrc(text: str | None) -> list[dict]:
    """``[mm:ss.xx] text`` -> [{"t": seconds, "text": str}] sorted by time.
    Empty-text lines are kept: LRCLIB uses them to mark instrumental gaps."""
    out = []
    for raw in (text or "").splitlines():
        stamps = list(_LRC_TIME.finditer(raw))
        if not stamps:
            continue
        body = _LRC_TIME.sub("", raw).strip()
        for m in stamps:
            sec = float(m.group(2).replace(":", "."))
            out.append({"t": int(m.group(1)) * 60 + sec, "text": body})
    out.sort(key=lambda d: d["t"])
    return out


def plain_lines(text: str | None) -> list[dict]:
    return [{"t": None, "text": ln.strip()} for ln in (text or "").splitlines()]


def reference_lines(ref: dict | None) -> list[dict]:
    if not ref or not ref.get("found"):
        return []
    if ref.get("syncedLyrics"):
        return parse_lrc(ref["syncedLyrics"])
    return plain_lines(ref.get("plainLyrics"))


# ---------------------------------------------------------------- candidate choice
def _sim(a: str, b: str) -> float:
    a, b = _fold(a), _fold(b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


def score_candidate(c: dict, duration: float | None, title: str, artist: str) -> float:
    if c.get("instrumental"):
        return -1e9
    ts = _sim(clean_title(c.get("trackName", "")), title)
    ar = max(_sim(c.get("artistName", ""), artist), _sim(primary_artist(c.get("artistName", "")),
                                                           primary_artist(artist))) if artist else 0.5
    if ts < 0.55:
        return -1e9
    dd = abs(float(c.get("duration") or 0) - duration) if duration and c.get("duration") else 30.0
    return (-min(dd, 60.0) + (25.0 if c.get("syncedLyrics") else 0.0) + 10 * ts + 8 * ar
            - (5.0 if not (c.get("syncedLyrics") or c.get("plainLyrics")) else 0.0))


def best_candidate(cands: list[dict], duration: float | None, title: str, artist: str) -> dict | None:
    scored = [(score_candidate(c, duration, title, artist), c) for c in cands]
    scored = [x for x in scored if x[0] > -1e8 and (x[1].get("syncedLyrics") or x[1].get("plainLyrics"))]
    if not scored:
        return None
    scored.sort(key=lambda x: -x[0])
    return scored[0][1]


# ---------------------------------------------------------------- network
def _get(session, url: str, params: dict, timeout: float):
    r = session.get(url, params=params, timeout=timeout, headers={"User-Agent": USER_AGENT})
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def search_lrclib(title: str, artist: str, duration: float | None, *, timeout: float = 15.0,
                  session=None, retries: int = 1) -> list[dict]:
    """All candidates from get + search queries (deduplicated by id). Raises
    ``ConnectionError`` only when every query failed (one 5xx is tolerated)."""
    import requests     # deferred: requests is only needed when LRCLIB is queried

    s = session or requests.Session()
    t, a = clean_title(title), primary_artist(artist)
    found: dict[int, dict] = {}
    queries = []
    if a and duration:
        queries.append(("get", {"track_name": t, "artist_name": a, "duration": int(round(duration))}))
    if a:
        queries.append(("search", {"track_name": t, "artist_name": a}))
    queries.append(("search", {"q": f"{t} {a}".strip()}))
    if a and a != artist:
        queries.append(("search", {"track_name": t, "artist_name": artist}))
    errors = 0
    for kind, params in queries:
        res = None
        for attempt in range(retries + 1):
            try:
                res = _get(s, f"{API}/{kind}", params, timeout)
                break
            except Exception:
                if attempt == retries:
                    errors += 1
                else:
                    time.sleep(1.5 * (attempt + 1))
        if isinstance(res, dict):
            res = [res]
        for c in res or []:
            if isinstance(c, dict) and "id" in c:
                found.setdefault(int(c["id"]), c)
        best = best_candidate(list(found.values()), duration, t, artist)
        if best and best.get("syncedLyrics") and duration and \
                abs(float(best.get("duration") or 0) - duration) <= 2.0:
            break
    if errors == len(queries):
        raise ConnectionError("LRCLIB unreachable")
    return list(found.values())


def fetch_reference(track_dir: str | Path, *, refresh: bool = False, offline: bool = False,
                    timeout: float = 15.0, session=None) -> dict | None:
    """Cached LRCLIB reference for ``tracks/NN`` or ``None`` (not found / offline).

    The cache keeps negative results too (``found: false``) so a batch does not
    re-query; ``refresh=True`` ignores the cache. Network errors are *not* cached.
    """
    track_dir = Path(track_dir)
    cache = track_dir / CACHE_NAME
    if cache.exists() and not refresh:
        try:
            ref = json.loads(cache.read_text())
            return ref if ref.get("found") else None
        except (OSError, ValueError):
            pass
    if offline or not lookup_allowed():
        return None
    meta = track_meta(track_dir)
    if not meta.get("title"):
        return None
    try:
        cands = search_lrclib(meta["title"], meta.get("artist", ""), meta.get("duration"),
                              timeout=timeout, session=session)
    except Exception:
        return None          # offline / provider down: degrade, do not cache
    best = best_candidate(cands, meta.get("duration"), clean_title(meta["title"]), meta.get("artist", ""))
    ref = {"version": 1, "provider": "lrclib", "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "query": {"title": meta["title"], "artist": meta.get("artist", ""), "duration": meta.get("duration")},
           "found": best is not None,
           "candidates": [{"id": c.get("id"), "duration": c.get("duration"), "synced": bool(c.get("syncedLyrics")),
                           "track": c.get("trackName"), "artist": c.get("artistName")} for c in cands][:40]}
    if best is not None:
        ref.update({k: best.get(k) for k in ("id", "trackName", "artistName", "albumName", "duration",
                                             "syncedLyrics", "plainLyrics")})
        ref["synced"] = bool(best.get("syncedLyrics"))
    try:
        cache.write_text(json.dumps(ref, ensure_ascii=False, indent=1))
    except OSError:
        pass
    return ref if ref["found"] else None


# ---------------------------------------------------------------- published section labels (DJAI-077)
SECTION_CACHE = "section_ref.json"
SECTION_TYPES = ("lyrics_site", "chord_sheet")       # published sources; "manual" labels are not imported


def section_kind(label: str, has_chorus_label: bool = True) -> str:
    """Published section header ("[Pre-Chorus]", "Refrain", "Coro", "Couplet 2", ...) -> kind:
    verse | prechorus | chorus | postchorus | bridge | refrain | intro | outro | inst | other.
    "Refrain" / "Refrán" is the chorus unless the same page also labels a [Chorus] / [Coro]."""
    lab = re.sub(r"[^a-zé\- ]", "", (label or "").lower())
    if "post" in lab:
        return "postchorus"
    if "pre" in lab or "pré" in lab:
        return "prechorus"
    if "chorus" in lab or "coro" in lab:
        return "chorus"
    if "refrain" in lab or "refrán" in lab or "refran" in lab:
        return "refrain" if has_chorus_label else "chorus"
    if "verse" in lab or "verso" in lab or "couplet" in lab:
        return "verse"
    if "bridge" in lab or "puente" in lab or "pont" in lab or "breakdown" in lab:
        return "bridge"
    if "intro" in lab:
        return "intro"
    if "outro" in lab:
        return "outro"
    if "interlud" in lab:
        return "inst"
    return "other"


def load_section_reference(track_dir: str | Path, ref: dict | None = None) -> dict | None:
    """Cached published section labels (``<track>/section_ref.json``) or None.

    Format: {"version": 1, "lrclib_id", "n_lines", "source", "source_type",
    "sections": [{"label", "kind", "lines": [first, last]}]} - line indices in
    ``structure.align_lines`` order (LRCLIB lines that hold words); labels and
    indices only, no lyrics. The record only applies to the LRCLIB lyrics it was
    mapped on: a different ``lrclib_id`` or line count -> None. Offline-safe (no
    network). There is no online provider: Genius / Musixmatch block automated
    access, so labels are looked up by hand (``work/structure_reference.json``)
    and imported with ``import_section_reference``."""
    p = Path(track_dir) / SECTION_CACHE
    if not p.exists():
        return None
    try:
        rec = json.loads(p.read_text())
    except (OSError, ValueError):
        return None
    if not rec.get("sections") or rec.get("source_type") not in SECTION_TYPES:
        return None
    if ref is not None:
        if rec.get("lrclib_id") is not None and ref.get("id") != rec["lrclib_id"]:
            return None
        if rec.get("n_lines") is not None and not _same_count(ref, rec):
            return None
    return rec


def _same_count(ref: dict, rec: dict) -> bool:
    # deferred: structure imports this module (cycle); same line filter as structure.align_lines
    from .structure.tokens import tokenize

    return len([r for r in reference_lines(ref) if tokenize(r.get("text", ""))]) == rec["n_lines"]


def import_section_reference(reference_json: str | Path, tracks_root: str | Path,
                             types: tuple = SECTION_TYPES) -> list[str]:
    """Write ``<tracks_root>/<id>/section_ref.json`` from a ``structure_reference.json``
    (songs -> {lrclib_id, n_lines, source, source_type, sections}); returns the ids written."""
    data = json.loads(Path(reference_json).read_text())
    out = []
    for sid, e in sorted(data.get("songs", {}).items()):
        d = Path(tracks_root) / sid
        if e.get("source_type") not in types or not e.get("sections") or not d.is_dir():
            continue
        rec = {"version": 1, "lrclib_id": e.get("lrclib_id"), "n_lines": e.get("n_lines"),
               "source": e.get("source"), "source_type": e["source_type"],
               "sections": [{"label": s["label"], "kind": s["kind"], "lines": s["lines"]} for s in e["sections"]]}
        (d / SECTION_CACHE).write_text(json.dumps(rec, ensure_ascii=False, indent=1))
        out.append(sid)
    return out
