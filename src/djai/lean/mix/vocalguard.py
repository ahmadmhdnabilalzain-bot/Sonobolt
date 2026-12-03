"""Vocal clash guard (package K, owner priority of 3 Dec 2026: "vocal clash is very important feature").

In every blend overlap at most one deck's vocal may be active. "Active" is the engine's one rule
(``report.vocal_active``: 50 ms stem RMS above the stem's p95 - 15 dB and above -45 dBFS); nothing here
defines a second one.

Remedies, in the order the owner's coordinator gave:
1. Move the handover to a vocal gap within +-2 bars on the phrase line: ``shift_candidates`` only MEASURES the
   options (seconds of two-vocal overlap for each whole-bar shift of the incoming deck). Applying a shift changes the
   plan, which this render pass does not own: it is a planner hook, not applied here (``remedy`` never says "shift").
2. Duck the lower-priority vocal (the incoming deck's: the outgoing one is finishing its chorus) over the clash
   windows, fades of ``FADE_S`` (30 ms) or less, edges moved to word boundaries when the ducked deck's words are
   known (``duck_gain``): a word is never cut half way. Without word times the edges sit where the 50 ms activity
   rule found the stem quiet, which is an estimate of a boundary, not proof of one.
3. Shorten the overlap: also a planner hook (reported as not applied).

``guard_overlap`` then re-measures on the ducked vocal. Past ``BOUND_S`` it re-does the transition once with forced
ducking (the whole span from the first to the last clash). Still past it: ``remedy`` is "failed" and the pipeline
holds the mix for review (``web/pipeline.py``), never delivers it.

``BOUND_S`` = 0.25 s of two-vocal overlap per transition is a first value, a heuristic bound, not a measured
perceptual threshold. Stem bleed makes the activity an estimate of singing.

Harmonic clash of a vocal over the other deck's instrumental is package J's ``mashup.transition_clash`` (#373):
``harmonic_clash`` is its marked hook; this module does not copy its code.
"""
from __future__ import annotations

import numpy as np

from .report import vocal_active

WIN_S = 0.05
FADE_S = 0.030            # the longest duck fade (the owner's coordinator: 30 ms or less)
BOUND_S = 0.25            # two-vocal seconds a transition may keep: a first value, a heuristic bound
SHIFT_BARS = 2            # handover shifts measured (planner hook)


def windows_of(mask: np.ndarray, win_s: float = WIN_S, offset_s: float = 0.0) -> list[tuple[float, float]]:
    """Runs of True in a per-window mask as (start_s, end_s)."""
    out, start = [], None
    for i, on in enumerate(np.append(np.asarray(mask, bool), False)):
        if on and start is None:
            start = i
        elif not on and start is not None:
            out.append((offset_s + start * win_s, offset_s + i * win_s))
            start = None
    return out


def word_safe(t0: float, t1: float, words: list[tuple[float, float]] | None) -> tuple[float, float]:
    """Move a window's edges out to the edges of any word they fall inside (never half a word ducked)."""
    for ws, we in words or []:
        if ws < t0 < we:
            t0 = ws
        if ws < t1 < we:
            t1 = we
    return t0, t1


def duck_gain(n: int, rate: int, windows: list[tuple[float, float]], words: list[tuple[float, float]] | None = None,
              fade_s: float = FADE_S, offset_s: float = 0.0) -> np.ndarray:
    """Gain (1 outside, 0 inside each window) over ``n`` frames, windows in seconds from ``offset_s``. Edges move to word
    boundaries (``word_safe``); each fade is at most ``fade_s`` and sits outside the window, shortened to the gap before
    the neighbouring word so it never runs through a word."""
    g = np.ones(n, np.float32)
    words = sorted(words or [])
    for t0, t1 in windows:
        t0, t1 = word_safe(t0, t1, words)
        a, b = int(round((t0 - offset_s) * rate)), int(round((t1 - offset_s) * rate))
        a, b = max(0, min(n, a)), max(0, min(n, b))
        if b <= a:
            continue
        prev_end = max([we for ws, we in words if we <= t0] or [t0 - fade_s])
        next_start = min([ws for ws, we in words if ws >= t1] or [t1 + fade_s])
        f_in = int(min(fade_s, max(0.0, t0 - prev_end)) * rate)
        f_out = int(min(fade_s, max(0.0, next_start - t1)) * rate)
        g[a:b] = 0.0
        if f_in:
            lo = max(0, a - f_in)
            g[lo:a] = np.minimum(g[lo:a], np.linspace(1.0, 0.0, a - lo, endpoint=False, dtype=np.float32))
        if f_out:
            hi = min(n, b + f_out)
            g[b:hi] = np.minimum(g[b:hi], np.linspace(0.0, 1.0, hi - b, endpoint=False, dtype=np.float32))
    return g


def both_seconds(va: np.ndarray, vb: np.ndarray, rate: int, ref_a: np.ndarray | None = None,
                 ref_b: np.ndarray | None = None) -> tuple[float, np.ndarray]:
    """(seconds of two-vocal overlap, the per-window mask) of two output-aligned mono vocal spans."""
    aa, ab = vocal_active(va, rate, WIN_S, ref_a), vocal_active(vb, rate, WIN_S, ref_b)
    n = min(len(aa), len(ab))
    both = aa[:n] & ab[:n]
    return float(both.sum() * WIN_S), both


def shift_candidates(va: np.ndarray, vb: np.ndarray, rate: int, bar_s: float, max_bars: int = SHIFT_BARS) -> list[dict]:
    """PLANNER HOOK, measured only: the two-vocal seconds if the incoming deck's vocal sat ``k`` whole bars earlier or later
    (k = -max_bars..max_bars), best first. A shift moves the handover on the phrase line; the render does not apply it."""
    rows = []
    for k in range(-max_bars, max_bars + 1):
        s = int(round(k * bar_s * rate))
        a, b = (va[s:], vb) if s >= 0 else (va, vb[-s:])
        n = min(len(a), len(b))
        if n < int(WIN_S * rate):
            continue
        sec, _ = both_seconds(a[:n], b[:n], rate)
        rows.append({"bars": k, "seconds": round(sec, 2)})
    return sorted(rows, key=lambda r: (r["seconds"], abs(r["bars"])))


def harmonic_clash(outgoing, incoming, overlap_bars: int):          # noqa: ARG001
    """HOOK (not wired): package J's ``mashup.transition_clash(outgoing, incoming, overlap_bars)`` (#373) measures a vocal
    over the other deck's instrumental. Call it here once it is on main; this module does not copy its code."""
    return None


def guard_overlap(va: np.ndarray, vb: np.ndarray, rate: int, *, words_b: list[tuple[float, float]] | None = None,
                  ref_a: np.ndarray | None = None, ref_b: np.ndarray | None = None, bound_s: float = BOUND_S,
                  bar_s: float | None = None) -> dict:
    """Guard one overlap. ``va`` outgoing, ``vb`` incoming (the one ducked), mono, output-aligned, same length; ``words_b``
    the incoming deck's word spans in seconds from the start of the span (optional). Returns
    ``{before_s, after_s, remedy, windows, rerendered, gain}``: ``gain`` is None when nothing clashes (the render is then
    untouched, bit for bit); ``remedy`` is "none", "duck", "duck_forced" or "failed"."""
    before, both = both_seconds(va, vb, rate, ref_a, ref_b)
    row = {"before_s": round(before, 2), "after_s": round(before, 2), "remedy": "none", "windows": [],
           "rerendered": False, "gain": None}
    if bar_s:
        row["shift_candidates"] = shift_candidates(va, vb, rate, bar_s)          # planner hook: measured, not applied
    if before <= 0.0:
        return row
    wins = windows_of(both)
    row["windows"] = [(round(a, 2), round(b, 2)) for a, b in wins[:50]]

    def after(gain: np.ndarray) -> float:
        return both_seconds(va, vb * gain, rate, ref_a, ref_b if ref_b is not None else vb)[0]
    gain = duck_gain(len(vb), rate, wins, words_b)
    row.update(remedy="duck", gain=gain, after_s=round(after(gain), 2))
    if row["after_s"] > bound_s:          # one forced re-do of this transition: duck from the first clash to the last
        forced = duck_gain(len(vb), rate, [(wins[0][0], wins[-1][1])], words_b)
        row.update(remedy="duck_forced", gain=forced, rerendered=True, after_s=round(after(forced), 2))
        if row["after_s"] > bound_s:
            row["remedy"] = "failed"
    return row


def guard_render(st, dk) -> None:
    """Called by ``render`` for each deck once it is mixed and before it is committed: guards its overlap with the
    previous deck (a blend only). Rewrites ``dk.y`` and ``dk.vv_full`` where it ducks; appends a row to ``st.vocal_clash``."""
    if not dk.incoming or not st.spans:
        return
    prev = st.spans[-1]
    vp = np.load(st.out_dir / prev["vocal"])
    o_p, o_n = int(prev["offset_frames"]), int(dk.o0)
    a0, a1 = max(o_p, o_n), min(o_p + len(vp), o_n + len(dk.vv_full))
    row = {"from": prev["name"], "to": dk.d.name, "before_s": 0.0, "after_s": 0.0, "remedy": "none", "windows": [],
           "rerendered": False}
    if a1 - a0 >= int(WIN_S * st.rate):
        va = np.asarray(vp[a0 - o_p:a1 - o_p], np.float32)
        vb = np.asarray(dk.vv_full[a0 - o_n:a1 - o_n], np.float32)
        words = (dk.d.info.get("words_out") or None)          # incoming word spans in output seconds, when the deck knows them
        words_b = [(float(w[0]) - a0 / st.rate, float(w[1]) - a0 / st.rate) for w in words] if words else None
        r = guard_overlap(va, vb, st.rate, words_b=words_b, ref_a=np.asarray(vp, np.float32), ref_b=np.asarray(dk.vv_full, np.float32))
        gain = r.pop("gain")
        row.update({k: v for k, v in r.items()})
        row["windows"] = [(round(a + a0 / st.rate, 2), round(b + a0 / st.rate, 2)) for a, b in r["windows"]]
        if gain is not None:
            cut = (1.0 - gain)
            dk.y[a0 - o_n:a1 - o_n] -= (vb * cut)[:, None].astype(dk.y.dtype)
            dk.vv_full[a0 - o_n:a1 - o_n] = vb * gain
    st.vocal_clash.append(row)
