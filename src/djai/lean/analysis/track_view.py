"""Read-only questions about one analysis record: the functions the engine and the DJ and producer agents call.

Every function takes the record (a ``dict`` from :func:`djai.lean.analysis.record.load`), is pure, loads no audio
and changes nothing. Conventions: times are seconds on the ffmpeg-decode timeline, bars are 0-based (bar 0 starts
on the first downbeat), beats inside a bar are 1-based (1.0 is the downbeat, 2.5 is half way through beat 2),
ranges of bars are ``[start_bar, end_bar)``.

**Unknown is not "no".** A function whose block is missing, ``not_run`` or ``failed`` returns ``None``; an empty list
means the block ran and found nothing. :func:`status` says why. Records written before a block existed load fine
and answer ``None`` for it.

Limits: the answers are only as good as the record. Positions, phrases, key and vocals are heuristic estimates.
"""
from __future__ import annotations

from bisect import bisect_right
from statistics import median
from typing import Any

from .schema import block_statuses, is_status_block

Record = dict
_EPS = 1e-6          # a time this close before a downbeat (float rounding in JSON) still counts as on it


def _block(rec: Record, name: str) -> Any:
    block = rec.get(name)
    return None if block is None or is_status_block(block) else block


def status(rec: Record, name: str) -> dict:
    """``{"status": "ok"|"uncertain"|"failed"|"not_run", "reason": str}`` of one block."""
    return block_statuses(rec).get(name, {"status": "not_run", "reason": "the record has no such block"})


# ------------------------------------------------------------------ grid
def _grid(rec: Record) -> tuple[list[float], list[float], list[int], int] | None:
    g = _block(rec, "beat_grid")
    if not g:
        return None
    beats, downs, index = g.get("beats"), g.get("downbeats"), g.get("downbeat_beat_index")
    if not beats or not downs or not index or len(beats) < 2 or len(downs) != len(index):
        return None
    return beats, downs, index, int(g.get("beats_per_bar") or 4)


def _beat_time(beats: list[float], i: float) -> float:
    """Time of fractional beat index ``i``; past the last beat the last beat length repeats."""
    k = min(max(int(i), 0), len(beats) - 2)
    return beats[k] + (i - k) * (beats[k + 1] - beats[k])


def _beats_in_bar(index: list[int], bar: int, per_bar: int) -> int:
    return index[bar + 1] - index[bar] if bar + 1 < len(index) else per_bar


def bar_count(rec: Record) -> int | None:
    """Number of bars on the grid."""
    g = _grid(rec)
    return len(g[1]) if g else None


def time_of(rec: Record, bar: int, beat: float = 1.0) -> float | None:
    """Time of ``beat`` (1-based, may be fractional) in ``bar``. ``bar == bar_count`` with beat 1 is the end of
    the last bar. ``None`` without a grid; ``ValueError`` for a bar or beat the grid does not have."""
    g = _grid(rec)
    if g is None:
        return None
    beats, _, index, per_bar = g
    n = len(index)
    if bar == n and beat == 1.0:
        return _beat_time(beats, index[-1] + per_bar)
    if not 0 <= bar < n:
        raise ValueError(f"bar {bar} is outside 0..{n - 1}")
    length = _beats_in_bar(index, bar, per_bar)
    if not 1.0 <= beat < length + 1:
        raise ValueError(f"beat {beat} is outside bar {bar}, which has {length} beats")
    return _beat_time(beats, index[bar] + beat - 1.0)


def bar_at(rec: Record, time_s: float) -> int | None:
    """Bar holding ``time_s``; ``None`` without a grid, before bar 0 (pickup) or after the last bar."""
    g = _grid(rec)
    if g is None:
        return None
    downs = g[1]
    bar = bisect_right(downs, time_s + _EPS) - 1
    if bar < 0 or time_s >= time_of(rec, len(downs)):
        return None
    return bar


def position(rec: Record, time_s: float) -> tuple[int, float] | None:
    """``(bar, beat)`` at ``time_s``; ``None`` where :func:`bar_at` is."""
    bar = bar_at(rec, time_s)
    if bar is None:
        return None
    beats, _, index, per_bar = _grid(rec)
    k = min(max(bisect_right(beats, time_s + _EPS) - 1, index[bar]), index[bar] + _beats_in_bar(index, bar, per_bar) - 1)
    length = _beat_time(beats, k + 1) - _beat_time(beats, k)
    frac = max(0.0, (time_s - _beat_time(beats, k)) / length) if length > 0 else 0.0
    return bar, round(k - index[bar] + 1 + frac, 4)


def tempo(rec: Record, at_s: float | None = None) -> dict | None:
    """``{"bpm", "mode": "static"|"dynamic"|None, "beats_per_bar", "bpm_at"}``. ``bpm`` is the headline value of
    the ``bpm`` block (else the grid's median); ``bpm_at`` is the tempo at ``at_s`` from the grid's tempo map."""
    g, b = _block(rec, "beat_grid"), _block(rec, "bpm")
    grid = _grid(rec)
    value = b.get("value") if b else None
    if value is None and grid:
        beats = grid[0]
        value = 60.0 / median(q - p for p, q in zip(beats, beats[1:]))
    if value is None:
        return None
    at = None
    if at_s is not None and g:
        at = next((seg["bpm"] for seg in g.get("tempo_map") or [] if seg["start_s"] <= at_s < seg["end_s"]), None)
    return {"bpm": round(float(value), 3), "mode": g.get("mode") if g else None,
            "beats_per_bar": grid[3] if grid else None, "bpm_at": at}


def key(rec: Record, at_s: float | None = None) -> dict | None:
    """``{"camelot", "traditional", "ambiguous", "margin"}`` of the track, or of the section key at ``at_s``
    when the record has section keys."""
    k = _block(rec, "key")
    if not k:
        return None
    part = k
    if at_s is not None:
        part = next((s for s in k.get("section_keys") or [] if s["start"] <= at_s < s["end"]), k)
    return {"camelot": part["camelot"], "traditional": part["traditional"],
            "ambiguous": bool(part.get("ambiguous", False)), "margin": part.get("margin")}


# ------------------------------------------------------------------ phrases
def phrases(rec: Record) -> list[dict] | None:
    """All phrases (sections) in time order."""
    state = (rec.get("sections_status") or {}).get("status")
    if state in (None, "not_run", "failed"):
        return None
    return [dict(s) for s in rec.get("sections") or []]


def phrase_at(rec: Record, bar: int) -> dict | None:
    """The phrase holding ``bar``."""
    return next((p for p in phrases(rec) or [] if p["start_bar"] <= bar < p["end_bar"]), None)


def next_phrase(rec: Record, bar: int, label: str | None = None) -> dict | None:
    """The first phrase that starts after ``bar`` (of ``label``, e.g. ``"chorus"``, when given)."""
    return next((p for p in phrases(rec) or [] if p["start_bar"] > bar and label in (None, p["label"])), None)


def mood(rec: Record) -> str | None:
    """Track-level phrase mood (``"high"``, ``"mid"`` or ``"low"``) when the phrase block gave one."""
    value = (rec.get("sections_status") or {}).get("mood")
    return value if isinstance(value, str) else None


def fills(rec: Record) -> list[dict] | None:
    """Fill-ins found at phrase ends (``kind``, ``bar``, ``start_beat`` 0-based in that bar, ``start_s``)."""
    found = phrases(rec)
    if "no_energy_features" in ((rec.get("sections_status") or {}).get("flags") or []):
        found = None                                                    # fills need the waveform: never checked
    return None if found is None else [dict(p["fill"]) for p in found if p.get("fill")]


# ------------------------------------------------------------------ vocals
def vocals_between(rec: Record, start_s: float, end_s: float) -> list[dict] | None:
    """Sung spans overlapping ``[start_s, end_s)``, clipped to it. ``[]`` = nothing sung there; ``None`` =
    unknown (vocals not analysed). Check ``status(rec, "vocals")`` before trusting a mix-only result."""
    v = _block(rec, "vocals")
    if v is None:
        return None
    out = []
    for s in v.get("spans") or []:
        if s["start_s"] < end_s and s["end_s"] > start_s:
            a, b = max(s["start_s"], start_s), min(s["end_s"], end_s)
            last = bar_at(rec, b - 2 * _EPS)                            # bar numbers follow the clipped times
            out.append({**s, "start_s": a, "end_s": b, "start_bar": bar_at(rec, a),
                        "end_bar": None if last is None else last + 1})
    return out


def sung_share(rec: Record, start_bar: int, end_bar: int) -> float | None:
    """Mean sung fraction of bars ``[start_bar, end_bar)``; ``None`` when unknown."""
    v = _block(rec, "vocals")
    part = (v.get("bar_share") or [])[max(start_bar, 0):max(end_bar, 0)] if v else []
    return round(sum(part) / len(part), 4) if part else None


# ------------------------------------------------------------------ cues, loops, level
def cues(rec: Record, kind: str = "hot") -> list[dict] | None:
    """Hot cues (``kind="hot"``) or memory cues (``"memory"``) in time order."""
    if kind not in ("hot", "memory"):
        raise ValueError("kind must be 'hot' or 'memory'")
    c = _block(rec, "cues")
    return None if c is None else [dict(x) for x in c.get(kind) or []]


def loops(rec: Record, bars: int | None = None) -> list[dict] | None:
    """Saved loops, optionally only those ``bars`` long."""
    c = _block(rec, "cues")
    return None if c is None else [dict(x) for x in c.get("loops") or [] if bars in (None, x.get("bars"))]


def mix_points(rec: Record) -> dict | None:
    """``{"mix_in", "mix_out", "fade_in", "fade_out"}``; each is a marker or ``None``."""
    c = _block(rec, "cues")
    return None if c is None else {name: c.get(name) for name in ("mix_in", "mix_out", "fade_in", "fade_out")}


def gain(rec: Record) -> dict | None:
    """The auto-gain block: integrated LUFS, peaks and the suggested ``gain_db``."""
    g = _block(rec, "autogain")
    return None if g is None else dict(g)


def summary(rec: Record) -> dict:
    """A compact card of the track, for an agent's first look."""
    n = bar_count(rec)
    found = phrases(rec)
    return {"track_id": rec.get("track_id"), "duration_s": (rec.get("source") or {}).get("duration_s"),
            "tempo": tempo(rec), "key": key(rec), "bars": n, "mood": mood(rec),
            "phrases": None if found is None else [(p["label"], p["start_bar"], p["end_bar"]) for p in found],
            "mix": mix_points(rec), "gain_db": (gain(rec) or {}).get("gain_db"),
            "status": {name: s["status"] for name, s in block_statuses(rec).items()}}
