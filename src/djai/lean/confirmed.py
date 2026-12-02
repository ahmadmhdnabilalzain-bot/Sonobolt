"""Facts about a song confirmed from outside the audio (DJAI-323).

The engine's own first-vocal decision rests on the vocal stem and the lyrics transcription, and both can be wrong: a
sung opening chorus that the transcription missed was skipped (seen on a real song, 2 Dec 2026). The owner's rule: a confirming
agent checks the song's structure (verse / chorus order) against a source that labels it, today Genius, and the
engine uses what the agent confirmed. Until the agent runs on its own (planned: the Anthropic API), the person or
session acting as that agent writes ``WORK/<song stem>/confirmed.json``::

    {"source": "genius.com + owner", "checked_by": "claude session", "first_vocal_s": 45.0,
     "opens_with": "chorus", "note": "free text"}

``first_vocal_s`` is the time in the original recording where the first main vocal section (verse or chorus) begins.
The engine moves its first-vocal bar to the bar that starts nearest to that time and records what it changed in
``analysis.json`` under ``confirmed``. A missing file changes nothing. A malformed file is an error, never ignored.
Method and limits: the bar is the grid's nearest bar start, so the grid's own error (tens of ms) carries over; the
file is trusted as given, and nothing here checks it against the audio.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

CONFIRMED_FILE = "confirmed.json"
MAX_TOLERANCE_BARS = 0.75          # the confirmed time may sit at most this far (in bars) from a bar start


def load_confirmed(work: Path) -> dict | None:
    """The confirmed facts of the song whose work folder is ``work``, or None when there is no file."""
    path = Path(work) / CONFIRMED_FILE
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{CONFIRMED_FILE} is not valid JSON ({type(exc).__name__})") from None
    return validate_confirmed(data)


def validate_confirmed(data) -> dict:
    """``data`` itself when it is a valid confirmed record, else ValueError (the rules ``load_confirmed`` applies)."""
    if not isinstance(data, dict):
        raise ValueError(f"{CONFIRMED_FILE} must hold a JSON object")
    t = data.get("first_vocal_s")
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not np.isfinite(t) or t < 0:
        raise ValueError(f"{CONFIRMED_FILE}: first_vocal_s must be a number of seconds, 0 or more")
    return data


# --- the confirming-agent interface: requests out, answers in (a person or an agent fills the answers) -------------
REQUEST_WORDS = 12                 # first transcribed words listed per request (engineering policy)
ANSWER_KEYS = ("first_vocal_s", "source", "genius_url", "genius_order", "opens_with", "note", "checked_by")


def _read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def first_words(work: Path, n: int = REQUEST_WORDS) -> list[dict]:
    """The first ``n`` transcribed words of a work folder as ``{word, start_s}`` (``asr_mvsep.json`` first, as
    ``analyze`` reads it, else ``asr.json``); empty when there is no transcription."""
    for name in ("asr_mvsep.json", "asr.json"):
        asr = _read_json(Path(work) / name)
        if isinstance(asr, dict) and asr.get("words"):
            return [{"word": str(w.get("word", "")).strip(), "start_s": round(float(w["start"]), 2)}
                    for w in asr["words"][:n]]
    return []


def request_for(song: Path, work: Path, *, include_all: bool = False) -> dict | None:
    """One confirm request for ``song`` (work folder ``work``), or None when it needs none.

    Default: every song that has an ``analysis.json`` (so a first-vocal cue to confirm) and no ``confirmed.json`` yet.
    That includes every song flagged ``possible_missed_opening_vocal`` (the flag is never raised for a confirmed song),
    and its request carries the proposed time. ``include_all`` also lists songs that are already confirmed.
    A song without ``analysis.json`` has no cue: None. Tags come from the file (ffprobe), no network."""
    from . import lyrics_ref
    from .intro_flags import scenario_flags

    rec = _read_json(Path(work) / "analysis.json")
    if not isinstance(rec, dict) or rec.get("first_vocal_bar") is None:
        return None
    has_conf = (Path(work) / CONFIRMED_FILE).exists()
    if has_conf and not include_all:
        return None
    flags = scenario_flags({}, rec, has_confirmed=has_conf)
    missed = next((f for f in flags if f["flag"] == "possible_missed_opening_vocal"), None)
    bars = (rec.get("grid") or {}).get("bars") or []
    cue = int(rec["first_vocal_bar"])
    tags = lyrics_ref.ffprobe_tags(Path(song))
    return {"stem": Path(song).stem, "title": tags.get("title", ""), "artist": tags.get("artist", ""),
            "album": tags.get("album", ""), "has_confirmed": has_conf,
            "engine_first_vocal_s": round(float(bars[cue]), 2) if 0 <= cue < len(bars) else None,
            "engine_cue_bar": cue, "first_words": first_words(work),
            "flags": [f["flag"] for f in flags],
            "proposed_first_vocal_s": missed.get("proposed_first_vocal_s") if missed else None}


def confirm_requests(songs: list[Path], work_root: Path, *, include_all: bool = False) -> list[dict]:
    """Requests for every song that needs one (see ``request_for``); ``work_root/<stem>`` is each song's work folder."""
    out = []
    for s in songs:
        req = request_for(s, Path(work_root) / Path(s).stem, include_all=include_all)
        if req is not None:
            out.append(req)
    return out


def apply_answer(answer: dict, work_root: Path) -> dict:
    """Write ``work_root/<stem>/confirmed.json`` from one answer and return a result row
    ``{stem, status: written|error, ...}``. Never raises for a bad answer: the row says why."""
    stem = answer.get("stem") if isinstance(answer, dict) else None
    if not isinstance(stem, str) or not stem or stem != Path(stem).name or stem in (".", ".."):
        return {"stem": stem if isinstance(stem, str) else None, "status": "error",
                "reason": "stem missing or not a plain name"}
    folder = Path(work_root) / stem
    if not folder.is_dir():
        return {"stem": stem, "status": "error", "reason": f"unknown stem: no work folder '{stem}'"}
    data = {k: answer[k] for k in ANSWER_KEYS if k in answer and answer[k] is not None}
    try:
        validate_confirmed(data)
    except ValueError as exc:
        return {"stem": stem, "status": "error", "reason": str(exc)}
    rec = _read_json(folder / "analysis.json")
    dur = ((rec or {}).get("source") or {}).get("duration_s") if isinstance(rec, dict) else None
    if isinstance(dur, (int, float)) and data["first_vocal_s"] >= dur:
        return {"stem": stem, "status": "error",
                "reason": f"first_vocal_s {data['first_vocal_s']} is not inside the song ({dur:.1f} s)"}
    (folder / CONFIRMED_FILE).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"stem": stem, "status": "written", "first_vocal_s": data["first_vocal_s"],
            "file": str(folder / CONFIRMED_FILE)}


def confirm_apply(answers_file: Path, work_root: Path) -> list[dict]:
    """``confirm-apply``: read a JSON list of answers, write each ``confirmed.json``, return the result rows."""
    answers = _read_json(answers_file)
    if not isinstance(answers, list):
        raise ValueError("the answers file must hold a JSON list of answers")
    return [apply_answer(a, work_root) for a in answers]


def bar_for_time(bar_times, t_s: float) -> int | None:
    """Index of the bar whose start is nearest to ``t_s``, or None when the time is more than
    ``MAX_TOLERANCE_BARS`` bars away from every bar start (the confirmed time does not fit the grid)."""
    bars = np.asarray(bar_times, dtype=float)
    if len(bars) < 2:
        return None
    k = int(np.argmin(np.abs(bars[:-1] - t_s)))
    bar_len = float(bars[k + 1] - bars[k])
    return k if abs(float(bars[k]) - t_s) <= MAX_TOLERANCE_BARS * bar_len else None
