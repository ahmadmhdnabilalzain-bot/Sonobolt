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

Use (owner decision 3 Dec 2026, DJAI-339): the lookup is INTERNAL evidence for sections and line timing and is
allowed in production. Only title, artist and duration are sent, never audio. The fetched text stays in the job's work
directory (``lyrics_ref.json``) and goes with the job; it is never written into the analysis record, a log or Git and
never shown to a customer. Scraped lyric sites and NetEase are never used.

Switch: ``DJAI_LYRICS_REF=on|off`` (default on) allows / forbids the request; off, nothing is sent and structure and
word timing use the transcribed words only. ``DJAI_LYRICS_REF_TIMEOUT_S`` (default 15) bounds each request and the
whole lookup is bounded at ``LOOKUP_DEADLINE_S``; a timeout or any failure degrades to ASR-only (and is not cached).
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

from .analysis import metadata as _md

API = "https://lrclib.net/api"
USER_AGENT = "Sonobolt/1.0 (https://sonobolt.com; support@sonobolt.com)"          # C9: who is asking, and how to reach us
CACHE_NAME = "lyrics_ref.json"

LOOKUP_DEADLINE_S = 45.0       # whole lookup (all queries and retries), not just one request
_OFF = {"off", "0", "false", "no"}


def lookup_allowed() -> bool:
    """Whether this process may ask LRCLIB (module doc): ``DJAI_LYRICS_REF`` is not off. Read at each call."""
    return os.environ.get("DJAI_LYRICS_REF", "on").strip().lower() not in _OFF


def request_timeout() -> float:
    """Per-request timeout in seconds: ``DJAI_LYRICS_REF_TIMEOUT_S`` (default 15)."""
    try:
        return max(1.0, float(os.environ.get("DJAI_LYRICS_REF_TIMEOUT_S", "15")))
    except ValueError:
        return 15.0


# ---------------------------------------------------------------- metadata
def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^\w]+", " ", s).strip()


def clean_title(title: str) -> str:
    """Title for a lookup: ``analysis.metadata.query_title`` (the one cleaner; the record keeps remix names)."""
    return _md.query_title(title or "")


def primary_artist(artist: str) -> str:
    return _md.primary_artist(artist)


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
_STAMP = r"\[(\d+):(\d{1,2})(?:[.:](\d+))?\]"
_LEAD_STAMPS = re.compile(rf"^\s*(?:{_STAMP}\s*)+")
_ONE_STAMP = re.compile(_STAMP)
_WORD_TAG = re.compile(r"<(\d+):(\d{1,2})(?:[.:](\d+))?>")
_HEADER_TAG = re.compile(r"^\s*\[([A-Za-z]+)\s*:(.*)\]\s*$")
_CREDIT_KW = (r"lyrics?|words?|music|composer|composed|written|writer|lyricist|produced|producer|arranged|arranger|"
              r"arrangement|mixed|mixing|mastered|mastering|engineer(?:ed)?|vocals?|artist|title|album|publisher|"
              r"label|original|performed|translation|translated|كلمات|الكلمات|ألحان|لحن|توزيع|غناء|إنتاج|تأليف|"
              r"作词|作曲|编曲|原唱|词|曲")
_CREDIT = re.compile(rf"^\s*(?:(?:{_CREDIT_KW})(?:\s+\w+){{0,2}}\s*[:：]|"
                     r"(?:lyrics|music|words|written|composed|produced|arranged|mixed|mastered|performed)"
                     r"(?:\s+and\s+\w+)?\s+by\b)", re.I | re.U)
CREDIT_WINDOW_S = 15.0       # credit lines are only dropped in the leading block, before the first sung line


def _stamp_seconds(minutes: str, seconds: str, frac: str | None) -> float:
    """``mm:ss`` plus a 1-3+ digit fraction ("5" is half a second, "50" and "500" too, "05" is 50 ms)."""
    return int(minutes) * 60 + int(seconds) + (int(frac) / 10 ** len(frac) if frac else 0.0)


def parse_lrc_ex(text: str | None) -> dict:
    """Parse LRC text. Returns {"lines": [{"t", "text"[, "words"]}] sorted by time, "offset_s", "dropped"}.

    * ``[offset:+500]`` is milliseconds; per the LRC convention a positive value shows the lyrics EARLIER, so every
      time is ``stamp - offset`` (clamped at 0). ``offset_s`` is the shift applied (``-offset``).
    * Enhanced word tags ``<mm:ss.xx>`` never stay in the text; they become ``words`` [{"t","text"}] (also shifted).
    * Several stamps on one line give one entry each. Empty-text lines are kept (instrumental gap markers).
    * Header tags ([ar:] [ti:] ...) and credit lines in the leading block (``CREDIT_WINDOW_S``) are dropped;
      ``dropped`` counts them (a number, never the text).
    """
    offset_ms, dropped, raw_lines = 0.0, 0, []
    for raw in (text or "").splitlines():
        h = _HEADER_TAG.match(raw)
        if h:
            if h.group(1).lower() == "offset":
                try:
                    offset_ms = float(h.group(2).strip())
                except ValueError:
                    pass
            dropped += 1
            continue
        lead = _LEAD_STAMPS.match(raw)
        if not lead:
            continue
        stamps = [_stamp_seconds(*m.groups()) for m in _ONE_STAMP.finditer(lead.group(0))]
        raw_lines.append((stamps, raw[lead.end():]))
    shift = -offset_ms / 1000.0
    out = []
    for stamps, body in raw_lines:
        tags = list(_WORD_TAG.finditer(body))
        words, plain = [], body
        if tags:
            plain = _WORD_TAG.sub("", body)
            head = body[:tags[0].start()].strip()
            if head:
                words.append({"t": stamps[0], "text": head})
            for k, m in enumerate(tags):
                end = tags[k + 1].start() if k + 1 < len(tags) else len(body)
                seg = body[m.end():end].strip()
                if seg:
                    words.append({"t": _stamp_seconds(*m.groups()), "text": seg})
        plain = re.sub(r"\s+", " ", plain).strip()
        for st in stamps:
            entry = {"t": max(0.0, st + shift), "text": plain}
            if words:
                d = st - stamps[0]
                entry["words"] = [{"t": max(0.0, w["t"] + d + shift), "text": w["text"]} for w in words]
            out.append(entry)
    out.sort(key=lambda d: d["t"])
    kept, leading = [], True
    for e in out:
        if leading and e["text"]:
            if e["t"] <= CREDIT_WINDOW_S and _CREDIT.match(e["text"]):
                dropped += 1
                continue
            leading = False
        kept.append(e)
    return {"lines": kept, "offset_s": shift, "dropped": dropped}


def parse_lrc(text: str | None) -> list[dict]:
    """``[mm:ss.xx] text`` -> [{"t": seconds, "text": str}] sorted by time (see ``parse_lrc_ex``)."""
    return parse_lrc_ex(text)["lines"]


def plain_lines(text: str | None) -> list[dict]:
    return [{"t": None, "text": ln.strip()} for ln in (text or "").splitlines()]


def reference_lines(ref: dict | None) -> list[dict]:
    if not ref or not ref.get("found"):
        return []
    if ref.get("syncedLyrics"):
        return parse_lrc(ref["syncedLyrics"])
    return plain_lines(ref.get("plainLyrics"))


# ---------------------------------------------------------------- candidate choice
TITLE_MIN = 0.7          # title similarity below this is a different song
ARTIST_MIN = 0.35        # best credited-artist similarity below this is another artist
DURATION_TOL_S = 20.0    # candidate length vs this file; a longer gap is another edit, not this recording
CONTAIN_CAP = 0.65       # containment ("Love" in "Lovely Day", "Yellow" in "Yellow Submarine") never reaches TITLE_MIN


def _contains_tokens(short: list[str], long: list[str]) -> bool:
    n = len(short)
    return n > 0 and any(long[i:i + n] == short for i in range(len(long) - n + 1))


def _sim(a: str, b: str) -> float:
    """Folded similarity 0..1. Equal -> 1.0. One side's words inside the other's -> at most ``CONTAIN_CAP``
    (a shared word is not the same title); otherwise the character-sequence ratio."""
    fa, fb = _fold(a), _fold(b)
    if not fa or not fb:
        return 0.0
    if fa == fb:
        return 1.0
    ta, tb = fa.split(), fb.split()
    short, long_ = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    ratio = SequenceMatcher(None, fa, fb).ratio()
    if _contains_tokens(short, long_) or fa in fb or fb in fa:
        return min(ratio, CONTAIN_CAP)
    return ratio


def artist_sim(requested: str, credited: str) -> float:
    """Best match of any requested artist against any artist credited on the candidate ("A feat. B" vs "B")."""
    want = _md.split_artists(requested) + ([requested] if requested else [])
    have = _md.split_artists(credited) + ([credited] if credited else [])
    return max((_sim(x, y) for x in want for y in have), default=0.0)


def score_candidate(c: dict, duration: float | None, title: str, artist: str) -> float:
    """Higher is better; -1e9 rejects. Rejected: instrumental, title below ``TITLE_MIN``, artist below ``ARTIST_MIN``
    (when an artist was given), length further than ``DURATION_TOL_S`` from this file (when both are known)."""
    if c.get("instrumental"):
        return -1e9
    want = clean_title(title)
    cand_raw = c.get("trackName", "")
    cand = clean_title(cand_raw)
    exact = bool(_fold(want)) and _fold(cand) == _fold(want)          # exact tier before fuzzy scoring
    ts = 1.0 if exact else max(_sim(cand, want), _sim(cand_raw, title))
    if ts < TITLE_MIN:
        return -1e9
    ar = artist_sim(artist, c.get("artistName", "")) if artist else 0.5
    if artist and ar < ARTIST_MIN:
        return -1e9
    have_dur = bool(duration and c.get("duration"))
    dd = abs(float(c.get("duration") or 0) - duration) if have_dur else 30.0
    if have_dur and dd > DURATION_TOL_S:
        return -1e9
    return (-min(dd, 60.0) + (25.0 if c.get("syncedLyrics") else 0.0) + 10 * ts + 8 * ar
            + (4.0 if exact else 0.0)
            - (5.0 if not (c.get("syncedLyrics") or c.get("plainLyrics")) else 0.0))


def best_candidate(cands: list[dict], duration: float | None, title: str, artist: str) -> dict | None:
    scored = [(score_candidate(c, duration, title, artist), c) for c in cands]
    scored = [x for x in scored if x[0] > -1e8 and (x[1].get("syncedLyrics") or x[1].get("plainLyrics"))]
    if not scored:
        return None
    scored.sort(key=lambda x: -x[0])
    return scored[0][1]


# ---------------------------------------------------------------- wrong-song guard (BL-1)
TEXT_GATE_DICE = 0.5     # a placeholder from a published method, not measured on our songs
GATE_MIN_CHARS = 20      # below this much text on either side the check has no evidence and does not reject


def _bigrams(text: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for i in range(len(text) - 1):
        out[text[i:i + 2]] = out.get(text[i:i + 2], 0) + 1
    return out


def text_dice(a: str, b: str) -> float:
    """Character-bigram Dice coefficient (multiset) of two folded texts, 0..1. Empty / one-letter input gives 0."""
    ba, bb = _bigrams(_fold(a).replace(" ", "")), _bigrams(_fold(b).replace(" ", ""))
    na, nb = sum(ba.values()), sum(bb.values())
    if not na or not nb:
        return 0.0
    return 2.0 * sum(min(n, bb.get(g, 0)) for g, n in ba.items()) / (na + nb)


def text_gate(ref_lines: list[dict], words: list[dict], threshold: float = TEXT_GATE_DICE) -> dict:
    """Is this reference the same song as the transcription? Dice between the reference text and our own ASR words.
    Returns {"dice", "ok", "checked"}; ``checked`` False (and ``ok`` True) when either side is too short to judge."""
    ref_text = " ".join(r.get("text", "") for r in ref_lines)
    asr_text = " ".join(str(w.get("word", "")) for w in words)
    if min(len(_fold(ref_text).replace(" ", "")), len(_fold(asr_text).replace(" ", ""))) < GATE_MIN_CHARS:
        return {"dice": None, "ok": True, "checked": False}
    d = text_dice(ref_text, asr_text)
    return {"dice": round(d, 4), "ok": d >= threshold, "checked": True}


# ---------------------------------------------------------------- network
def _get(session, url: str, params: dict, timeout: float):
    r = session.get(url, params=params, timeout=timeout, headers={"User-Agent": USER_AGENT})
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def search_lrclib(title: str, artist: str, duration: float | None, *, timeout: float = 15.0,
                  session=None, retries: int = 1, deadline_s: float = LOOKUP_DEADLINE_S) -> list[dict]:
    """All candidates from get + search queries (deduplicated by id). Raises
    ``ConnectionError`` only when every query failed (one 5xx is tolerated)."""
    import requests     # deferred: requests is only needed when LRCLIB is queried

    s = session or requests.Session()
    ladder = _md.query_ladder(title, artist)
    if not ladder:                       # placeholder metadata ("Unknown", "Track 01"): nothing to ask
        return []
    if _md.is_placeholder(artist):
        artist = ""
    t, a = _md.query_title(title), _md.primary_artist(artist)    # the bracket-stripped rung leads
    found: dict[int, dict] = {}
    queries = []
    if a and duration:
        queries.append(("get", {"track_name": t, "artist_name": a, "duration": int(round(duration))}))
    if a:
        queries.append(("search", {"track_name": t, "artist_name": a}))
    queries.append(("search", {"q": f"{t} {a}".strip()}))
    if a and a != artist:
        queries.append(("search", {"track_name": t, "artist_name": artist}))
    for rt, ra in ladder:                # exact title as given, then the track-number-stripped title
        if (rt, ra) != (t, a):
            queries.append(("search", {"track_name": rt, "artist_name": ra} if ra else {"q": rt}))
    errors = 0
    t_end = time.monotonic() + deadline_s
    for kind, params in queries:
        res = None
        if time.monotonic() > t_end:        # out of time: stop asking, keep what came back
            errors += 1
            continue
        for attempt in range(retries + 1):
            try:
                res = _get(s, f"{API}/{kind}", params, timeout)
                break
            except Exception:
                if attempt == retries or time.monotonic() > t_end:
                    errors += 1
                    break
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
                    timeout: float | None = None, session=None) -> dict | None:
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
    try:       # only title, artist and duration leave the machine
        cands = search_lrclib(meta["title"], meta.get("artist", ""), meta.get("duration"),
                              timeout=timeout if timeout is not None else request_timeout(), session=session)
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
