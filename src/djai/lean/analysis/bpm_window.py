"""Record block ``bpm``: per-genre BPM window, octave folding, integer-BPM flag (spec 3.3, study 8.3).

Pure functions of numbers and arrays; ``build(ctx)`` reads the PR-2 ``beat_grid`` block and, when present, a
genre record (``genre`` in ``profile.json`` or ``analysis.json``; the family itself arrives in PR-7, until then
its absence means "unknown").

Selection (all heuristic, not probabilities):

1. Window: the family window is used only when the genre margin is >= ``genre_margin_floor`` (0.15) *and* the
   detected tempo, its half or its double lies inside it (a prior with a gate, not an authority). Otherwise the
   default 70-180 applies and the family window is only a hint in the tie-break.
2. Candidates are x1, x2 and /2. Exactly one inside the window: take it. Several: prefer the one a half-time
   rhythm template points to, then the one inside the family hint window, then the log2-Gaussian tempo prior
   when its gap is decisive. Still tied: keep the detected value and set ``octave_ambiguous``. None inside:
   keep the detected value and set ``window_excluded``.
3. A fold writes ``correction {factor, from_value, reason}``. Bar boundaries never move: ``downbeats`` keep their
   times, ``beats_per_bar`` is multiplied by the factor, the unfolded grid stays in the ``beat_grid`` block.
4. ``integer_flag`` says only that a whole or half BPM explains the beats; it never changes the fitted value.

The window and prior constants are in ``bpm_priors.json`` and are provisional; none was tuned on audio.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import beat_grid
from .schema import status_block

_HERE = Path(__file__).resolve().parent
OCTAVES = (1.0, 2.0, 0.5)                       # the only factors a fold may apply
HARMONICS = (1.0, 0.5, 2.0, 1 / 3, 3.0, 2 / 3, 3 / 2)   # study 8.3: reported, not applied
HALF_TIME_PATTERNS = ("half_time_trap",)


@lru_cache(maxsize=1)
def priors() -> dict:
    return json.loads((_HERE / "bpm_priors.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _genre_rules() -> dict:
    return json.loads((_HERE.parent / "genre_rules.json").read_text(encoding="utf-8"))["families"]


def window_table() -> dict[str, dict]:
    """Family -> {window, alternate, source}; the three named rows from ``bpm_priors.json``, the rest from
    ``genre_rules.json``."""
    own = priors()["families"]
    table = {n: {"window": [float(x) for x in f["window"]], "alternate": f["alternate"], "source": "bpm_priors"}
             for n, f in own.items()}
    for n, f in _genre_rules().items():
        if n not in table:
            table[n] = {"window": [float(x) for x in f["bpm"]], "alternate": "octave", "source": "genre_rules"}
    return table


def default_window() -> list[float]:
    return [float(x) for x in priors()["default_window"]]


def _fits(bpm: float, win) -> bool:
    return win[0] <= bpm <= win[1]


def window_for(family: str | None, margin: float | None, bpm: float) -> dict:
    """The window to use for a detected ``bpm``: ``{min, max, chosen_by, family, hint}``.

    ``chosen_by`` is ``genre_prior`` only when the gate passes; otherwise ``default`` with the family (if any)
    in ``hint`` for the tie-break."""
    dflt = default_window()
    row = window_table().get(family) if family else None
    floor = priors()["genre_margin_floor"]
    if row is not None:
        win = row["window"]
        gate = margin is not None and margin >= floor and any(_fits(bpm * f, win) for f in OCTAVES)
        if gate:
            return {"min": win[0], "max": win[1], "chosen_by": "genre_prior", "family": family, "hint": None}
        return {"min": dflt[0], "max": dflt[1], "chosen_by": "default", "family": None,
                "hint": {"family": family, "window": win}}
    return {"min": dflt[0], "max": dflt[1], "chosen_by": "default", "family": None, "hint": None}


# --------------------------------------------------------------------------------------- candidates
def prior_logp(bpm: float) -> float:
    p = priors()["prior"]
    return -0.5 * (math.log2(bpm / p["centre_bpm"]) / p["sigma_octaves"]) ** 2


def coherence(beats, bpm: float) -> float:
    """|mean exp(2 pi i t / P)| of the beat times at tempo ``bpm`` (1 = every beat on one comb). The octave above
    is always fully coherent and the octave below is not, so this checks non-octave harmonics, not octaves."""
    b = np.asarray(beats, float)
    if len(b) < 2 or bpm <= 0:
        return 0.0
    return float(abs(np.exp(2j * np.pi * b * bpm / 60.0).mean()))


def tempo_candidates(bpm: float, beats=None, window=None) -> list[dict]:
    """bpm times {1, 1/2, 2, 1/3, 3, 2/3, 3/2} with window fit, log2-Gaussian prior and (with ``beats``) comb
    coherence. Only ``kind == "octave"`` candidates may be applied; the rest are diagnostics."""
    out = []
    for f in HARMONICS:
        v = bpm * f
        row = {"factor": round(f, 4), "bpm": round(v, 3), "kind": "octave" if f in OCTAVES else "harmonic",
               "log_prior": round(prior_logp(v), 3)}
        if window is not None:
            row["in_window"] = _fits(v, window)
        if beats is not None:
            row["coherence"] = round(coherence(beats, v), 3)
        out.append(row)
    return out


def choose(bpm: float, *, family: str | None = None, margin: float | None = None, rhythm: str | None = None) -> dict:
    """Pick the reported tempo. Returns ``{value, factor, window, octave_ambiguous, window_excluded, reason,
    alternate, candidates_in_window}``; ``factor`` is 1, 2 or 0.5 and ``value = bpm * factor``."""
    win = window_for(family, margin, bpm)
    lo, hi = win["min"], win["max"]
    inside = [f for f in OCTAVES if lo <= bpm * f <= hi]
    amb = excl = False
    if not inside:
        factor, excl = 1.0, True
        reason = f"no candidate (x1, x2, /2) inside {lo:g}-{hi:g}; detected value kept"
    elif len(inside) == 1:
        factor = inside[0]
        reason = (f"only x{factor:g} of the detected tempo lies inside {lo:g}-{hi:g}" if factor != 1.0
                  else f"detected tempo already the only candidate inside {lo:g}-{hi:g}")
    else:
        factor, reason = _tie_break(bpm, inside, win, rhythm)
        if factor is None:
            factor, amb = 1.0, True
            reason = f"x{'/'.join(f'{f:g}' for f in inside)} all fit {lo:g}-{hi:g}; no decisive evidence, detected value kept"
    value = bpm * factor
    alt = _alternate(bpm, value, inside, factor, amb, win, family)
    return {"value": value, "factor": factor, "window": win, "octave_ambiguous": amb, "window_excluded": excl,
            "reason": reason, "alternate": alt, "candidates_in_window": inside}


def _alternate(bpm, value, inside, factor, amb, win, family):
    """The other octave worth showing: the tied candidate when ambiguous; the half-time view for the named
    half-time families (dnb, dubstep, trap); else whichever of /2, x2 of the reported value is nearer the prior."""
    lo, hi = win["min"], win["max"]
    if amb:
        f2 = next(f for f in inside if f != factor)
        v2 = bpm * f2
    elif (family or (win.get("hint") or {}).get("family")) in priors()["families"]:
        v2 = value / 2
    else:
        v2 = max((value / 2, value * 2), key=prior_logp)
    return {"value": round(v2, 3), "factor": round(v2 / bpm, 4), "in_window": lo <= v2 <= hi}


def _tie_break(bpm, inside, win, rhythm):
    """Evidence order: half-time template, family hint window, decisive tempo prior. ``(None, "")`` if tied."""
    if rhythm in HALF_TIME_PATTERNS:
        f = min(inside, key=lambda f: f)
        if f != max(inside):
            return f, f"rhythm template '{rhythm}' points to the half-time view (x{f:g})"
    hint = win.get("hint")
    if hint:
        fit = [f for f in inside if _fits(bpm * f, hint["window"])]
        if len(fit) == 1:
            return fit[0], f"family hint {hint['family']} window {hint['window'][0]:g}-{hint['window'][1]:g} fits only x{fit[0]:g}"
    lp = {f: prior_logp(bpm * f) for f in inside}
    best = max(lp, key=lp.get)
    rest = sorted(lp.values(), reverse=True)
    if rest[0] - rest[1] >= priors()["prior"]["decisive_log_gap"]:
        return best, f"tempo prior (centre {priors()['prior']['centre_bpm']:g} BPM) prefers x{best:g}"
    return None, ""


# ------------------------------------------------------------------------------------- folding a grid
def fold_grid(beats, downbeat_idx, beats_per_bar: int, factor: float) -> dict:
    """Fold the beat list by ``factor`` (2 = insert the midpoint of every interval, 0.5 = keep every second beat,
    in phase with the first downbeat). Downbeat *times* are unchanged; their indices map onto the new list."""
    b = np.asarray(beats, float)
    d = [int(i) for i in downbeat_idx]
    if factor == 1.0:
        return {"beats": b.tolist(), "downbeats": [float(b[i]) for i in d if i < len(b)],
                "downbeat_beat_index": d, "beats_per_bar": int(beats_per_bar)}
    if factor == 2.0:
        mid = (b[:-1] + b[1:]) / 2
        out = np.empty(len(b) + len(mid))
        out[0::2], out[1::2] = b, mid
        idx = [2 * i for i in d]
        bpb = beats_per_bar * 2
    elif factor == 0.5:
        phase = (d[0] % 2) if d else 0
        keep = np.arange(phase, len(b), 2)
        out = b[keep]
        idx = [int((i - phase) // 2) for i in d if (i - phase) % 2 == 0]
        bpb = max(1, beats_per_bar // 2)
    else:
        raise ValueError(f"factor must be 1, 2 or 0.5, got {factor}")
    idx = [i for i in idx if i < len(out)]
    return {"beats": out.tolist(), "downbeats": [float(out[i]) for i in idx],
            "downbeat_beat_index": idx, "beats_per_bar": int(bpb)}


# ------------------------------------------------------------------------------------- integer flag
def integer_flag(beats, bpm: float | None = None) -> dict | None:
    """``{value, coherence_gain, delta_bpm, resid_ms}`` when a whole or half BPM explains the beats: the
    least-squares tempo is within ``max_delta_bpm`` of it and the beats sit within ``max_resid_ms`` of the fitted
    line. ``coherence_gain`` = coherence at that value minus the mean at +-0.25 BPM. Never changes the fitted
    tempo; None otherwise."""
    cfg = priors()["integer"]
    b = np.sort(np.asarray(beats, float))
    if len(b) < beat_grid.MIN_BEATS:
        return None
    period0 = 60.0 / bpm if bpm else float(np.median(np.diff(b)))
    period, t0 = beat_grid.fit_line(b, period0)
    fit = 60.0 / period
    snap = round(fit * 2) / 2
    delta = fit - snap
    k = np.round((b - t0) / period)
    resid = b - (t0 + k * period)
    resid_ms = float(np.abs(resid).max() * 1000)
    if abs(delta) > cfg["max_delta_bpm"] or resid_ms > cfg["max_resid_ms"]:
        return None
    gain = coherence(b, snap) - 0.5 * (coherence(b, snap - 0.25) + coherence(b, snap + 0.25))
    if gain <= 0:
        return None
    return {"value": snap, "coherence_gain": round(gain, 3), "delta_bpm": round(delta, 4),
            "resid_ms": round(resid_ms, 2)}


# ----------------------------------------------------------------------------------------- the block
def _genre_of(ctx) -> dict:
    """``{family, margin, rhythm}`` from a genre record when one exists (PR-7); absent = unknown."""
    for name in ("profile", "analysis"):
        g = (getattr(ctx, "caches", {}).get(name) or {}).get("genre")
        if isinstance(g, dict) and "status" not in g and g.get("family"):
            ranked = g.get("ranked") or []
            margin = g.get("margin")
            if margin is None and len(ranked) >= 2:
                try:
                    margin = float(ranked[0]["score"]) - float(ranked[1]["score"])
                except (KeyError, TypeError, ValueError):
                    margin = None
            r = g.get("rhythm")
            pattern = r.get("pattern") if isinstance(r, dict) else (r if isinstance(r, str) else None)
            return {"family": g["family"], "margin": margin, "rhythm": pattern}
    return {"family": None, "margin": None, "rhythm": None}


def from_grid(grid: dict, genre: dict | None = None) -> dict:
    """The ``bpm`` block from a ``beat_grid`` block (``beats``, ``downbeat_beat_index``, ``beats_per_bar``,
    ``tempo_map``) and an optional ``{family, margin, rhythm}``."""
    genre = genre or {"family": None, "margin": None, "rhythm": None}
    beats = np.asarray(grid["beats"], float)
    if len(beats) < 2:
        return status_block("not_run", "fewer than two beats")
    tm = grid.get("tempo_map") or []
    det = (float(np.average([s["bpm"] for s in tm], weights=[max(s["end_s"] - s["start_s"], 1e-6) for s in tm]))
           if tm else 60.0 / float(np.median(np.diff(beats))))
    if grid.get("mode") == "static" and tm:
        det = float(tm[0]["bpm"])
    pick = choose(det, family=genre["family"], margin=genre["margin"], rhythm=genre["rhythm"])
    w = pick["window"]
    factor = pick["factor"]
    block = {
        "value": round(pick["value"], 3),
        "detected": round(det, 3),
        "alternate": pick["alternate"],
        "window": {"min": w["min"], "max": w["max"], "chosen_by": w["chosen_by"], "folded": factor != 1.0,
                   "version": priors()["version"], "family": w["family"]},
        "octave_reason": pick["reason"],
        "octave_ambiguous": pick["octave_ambiguous"],
        "window_excluded": pick["window_excluded"],
        "correction": ({"factor": factor, "from_value": round(det, 3), "reason": pick["reason"]}
                       if factor != 1.0 else None),
        "candidates": tempo_candidates(det, beats, [w["min"], w["max"]]),
        "genre_used": {"family": genre["family"], "margin": genre["margin"], "rhythm": genre["rhythm"]},
        "limits": ["Heuristic window and prior; the three named families are DJ convention, not measured.",
                   "Octave choice is a ranking, not a probability."],
    }
    if factor != 1.0:
        block["folded_grid"] = fold_grid(beats, grid.get("downbeat_beat_index") or [], int(grid["beats_per_bar"]),
                                         factor)
    flag = integer_flag(beats, det) if grid.get("mode") == "static" else None
    if flag:
        flag = {**flag, "note": "whole/half BPM explains the beats; the least-squares fit is unchanged"}
    block["integer_flag"] = flag
    return block


def build(ctx) -> dict:
    if ctx is None:
        return status_block("not_run", "no track context")
    grid = beat_grid.build(ctx)
    if grid.get("status"):
        return status_block("not_run", "no beat_grid to read a tempo from: " + str(grid.get("reason", "")))
    return from_grid(grid, _genre_of(ctx))
