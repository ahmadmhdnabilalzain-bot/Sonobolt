"""Vocal clash guard (package K, owner priority of 3 Dec 2026: "vocal clash is very important feature").

In every blend overlap at most one deck's vocal may be active. "Active" is the engine's one rule
(``report.vocal_active``: 50 ms stem RMS above the stem's p95 - 15 dB and above -45 dBFS); nothing here
defines a second one.

Remedies, in the order the owner's coordinator gave:
1. Move the handover to a vocal gap within +-2 bars on the phrase line: a PLANNER change (the incoming body would no
   longer start on the outgoing chorus end), not made here; the render pass does not own the plan.
2. Duck the lower-priority vocal (the incoming deck's: the outgoing one is finishing its chorus) over the clash
   windows, fades of ``FADE_S`` (30 ms) or less, edges moved to word boundaries when the ducked deck's words are
   known (``duck_gain``): a word is never cut half way. Without word times the edges sit where the 50 ms activity
   rule found the stem quiet, which is an estimate of a boundary, not proof of one.
3. Shorten the overlap: made in the PLAN (``shorten_overlaps``, called by ``mix.plan.plan``): the longest overlap whose
   two-vocal seconds, measured on the two decks' native vocal stems, stay within ``BOUND_S``; the render duck below is then
   the fallback. The handover is never moved: the incoming body still starts on the outgoing chorus end.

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

from dataclasses import replace

from .deck import cue_bar
from .report import vocal_active, vocal_top_db

WIN_S = 0.05
FADE_S = 0.030            # the longest duck fade (the owner's coordinator: 30 ms or less)
BOUND_S = 0.25            # two-vocal seconds a transition may keep: a first value, a heuristic bound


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


SLOTS_PER_BAR = 8
MIN_OVERLAP = 4            # bars: ``plan`` accepts 4..8


def _mono(x: np.ndarray) -> np.ndarray:
    return np.asarray(x.mean(axis=1) if x.ndim == 2 else x, np.float32)


def _active_slots(d, a: int, b: int, rate: int, n: int) -> np.ndarray:
    """The deck's vocal activity over native frames [a, b) as ``n`` equal slots (a slot is active when any 50 ms window in it
    is): both decks of an overlap are put on the same fractional timeline, as the tempo warp does."""
    top = d.info.setdefault("vocal_top_db", vocal_top_db(_mono(d.vocals), rate))
    act = vocal_active(_mono(d.vocals[a:b]), rate, WIN_S, top_db=top)
    if len(act) == 0:
        return np.zeros(n, bool)
    edges = np.linspace(0, len(act), n + 1).astype(int)
    return np.array([act[lo:max(hi, lo + 1)].any() for lo, hi in zip(edges[:-1], edges[1:])])


def overlap_clash_s(out_d, out_end: int, in_d, in_cue: int, overlap: int, rate: int) -> float:
    """Two-vocal seconds if ``out_d`` (leaving at prepared bar ``out_end``) and ``in_d`` (cue at ``in_cue``) overlap for
    ``overlap`` bars, on the decks' native vocal stems. Heuristic: the tempo warp is approximated by fractional position."""
    n = overlap * SLOTS_PER_BAR
    fa, fb = out_d.bar_frames, in_d.bar_frames
    if out_end - overlap < 0 or in_cue - overlap < 0 or out_end >= len(fa) or in_cue >= len(fb):
        return 0.0
    a = _active_slots(out_d, int(fa[out_end - overlap]), int(fa[out_end]), rate, n)
    b = _active_slots(in_d, int(fb[in_cue - overlap]), int(fb[in_cue]), rate, n)
    seconds = (fa[out_end] - fa[out_end - overlap]) / rate
    return float((a & b).sum() * seconds / n)


def shorten_overlaps(decks: list, shapes: list, cuts: list[bool], joins: list[dict], rate: int,
                     bound_s: float = BOUND_S) -> tuple[list, dict[int, dict]]:
    """The plan's overlap per blend join, shortened to the longest one (down to ``MIN_OVERLAP`` bars, in steps of 2 for
    half/double-time joins, which need an even overlap) whose two-vocal seconds are within ``bound_s``; when none is, the
    one with the least. Returns the new shapes and a note per changed join (``{from, to, two_vocal_s}``)."""
    out, notes = list(shapes), {}
    for k, (s, cut) in enumerate(zip(shapes, cuts)):
        a, b = decks[k], decks[k + 1]
        if cut or not s.overlap or getattr(a, "vocals", None) is None or getattr(b, "vocals", None) is None:
            continue
        end = a.exit_bar if a.exit_bar is not None else len(a.bar_frames) - 1
        step = 1 if joins[k]["mode"] == "direct" else 2
        tried = {ov: overlap_clash_s(a, end, b, cue_bar(b), ov, rate)
                 for ov in range(int(s.overlap), MIN_OVERLAP - 1, -step)}
        if not tried or tried[int(s.overlap)] <= bound_s:
            continue
        ok = [ov for ov, sec in tried.items() if sec <= bound_s]
        best = max(ok) if ok else min(tried, key=lambda ov: (tried[ov], -ov))
        if best != s.overlap:
            out[k] = replace(s, overlap=best)
            notes[k] = {"from": int(s.overlap), "to": int(best), "two_vocal_s": round(tried[best], 2)}
    return out, notes


def harmonic_clash(outgoing, incoming, overlap_bars: int):          # noqa: ARG001
    """HOOK (not wired): package J's ``mashup.transition_clash(outgoing, incoming, overlap_bars)`` (#373) measures a vocal
    over the other deck's instrumental. Call it here once it is on main; this module does not copy its code."""
    return None


def guard_overlap(va: np.ndarray, vb: np.ndarray, rate: int, *, words_b: list[tuple[float, float]] | None = None,
                  ref_a: np.ndarray | None = None, ref_b: np.ndarray | None = None, bound_s: float = BOUND_S) -> dict:
    """Guard one overlap. ``va`` outgoing, ``vb`` incoming (the one ducked), mono, output-aligned, same length; ``words_b``
    the incoming deck's word spans in seconds from the start of the span (optional). Returns
    ``{before_s, after_s, remedy, windows, rerendered, gain}``: ``gain`` is None when nothing clashes (the render is then
    untouched, bit for bit); ``remedy`` is "none", "duck", "duck_forced" or "failed"."""
    before, both = both_seconds(va, vb, rate, ref_a, ref_b)
    row = {"before_s": round(before, 2), "after_s": round(before, 2), "remedy": "none", "windows": [],
           "rerendered": False, "gain": None}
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


def words_output_s(dk, rate: int) -> list[tuple[float, float]]:
    """The incoming deck's word spans (``deck.info["words_prepared_s"]``, prepared-deck seconds) in output seconds, through the
    same bar map the render warped the deck with (``dk.src_b`` native bar frames -> ``dk.local`` output frames). [] when the
    deck has no words (the guard then keeps the 50 ms activity edges)."""
    words = dk.d.info.get("words_prepared_s") or []
    if not words:
        return []
    src = np.asarray(dk.src_b[:len(dk.local)], np.float64)
    loc = np.asarray(dk.local[:len(src)], np.float64)
    to_out = lambda s: (dk.o0 + float(np.interp(s * rate, src, loc))) / rate          # noqa: E731
    return [(to_out(a), to_out(b)) for a, b in words]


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
        words_b = [(a - a0 / st.rate, b - a0 / st.rate) for a, b in words_output_s(dk, st.rate)] or None
        r = guard_overlap(va, vb, st.rate, words_b=words_b, ref_a=np.asarray(vp, np.float32), ref_b=np.asarray(dk.vv_full, np.float32))
        gain = r.pop("gain")
        row.update({k: v for k, v in r.items()})
        row["windows"] = [(round(a + a0 / st.rate, 2), round(b + a0 / st.rate, 2)) for a, b in r["windows"]]
        if gain is not None:
            cut = (1.0 - gain)
            dk.y[a0 - o_n:a1 - o_n] -= (vb * cut)[:, None].astype(dk.y.dtype)
            dk.vv_full[a0 - o_n:a1 - o_n] = vb * gain
    st.vocal_clash.append(row)
