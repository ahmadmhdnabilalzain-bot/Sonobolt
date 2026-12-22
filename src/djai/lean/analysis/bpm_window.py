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

5. Soft score (BUILD-LIST item 9): when the earlier evidence leaves several octaves inside the window and the
   caller passes ``support`` (``{factor: {acf, fourier}}`` from ``coh.support_for_candidates``), the
   tie-break ranks them by ``acf * sqrt(fourier) * window-centred log-normal prior`` and takes a winner only if
   the log-score gap is decisive. Without ``support`` the plain prior above applies, as before.
6. Flags only (items 10, 11, 12, 13, 14): ``checks`` (coherence, mirror-lobe test, tempo-change/phase-jump flag),
   ``integer_snap`` (whole-BPM snap, accepted at >= 85 % of the hit support, never applied), ``tempo_map_bounded``
   and ``headline`` (piecewise tempo with an error bound, average/min/max for a dynamic track) and
   ``second_estimate`` (the hook for item 14). None of them changes ``value``.

The window and prior constants are in ``bpm_priors.json`` and are provisional; none was tuned on audio.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import beat_grid, tempo_map, xcheck_tempo
from . import coherence as coh      # the module; ``coherence`` below is the old beat-comb helper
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


def window_prior_logp(bpm: float, lo: float, hi: float) -> float:
    """Log-normal prior centred on the geometric mean of the window with sigma = half its width in octaves
    (floor 0.05), so it peaks in the middle of the range in use (study 360 F4). Not a probability."""
    centre = math.sqrt(lo * hi)
    sigma = max(0.5 * math.log2(hi / lo), 0.05)
    return -0.5 * (math.log2(bpm / centre) / sigma) ** 2


def soft_score(bpm: float, lo: float, hi: float, support: dict | None) -> float | None:
    """``log(acf) + 0.5 * log(fourier) + window prior`` for one candidate; ``None`` without support. Support
    terms are floored at 1e-3 so one missing term does not make the log infinite."""
    if not support:
        return None
    floor = priors()["soft_score"]["support_floor"]
    acf = max(float(support.get("acf", 0.0)), floor)
    fou = max(float(support.get("fourier", 0.0)), floor)
    return math.log(acf) + 0.5 * math.log(fou) + window_prior_logp(bpm, lo, hi)


def fold_to_window(bpm: float, lo: float, hi: float, *, support: dict | None = None, rhythm: str | None = None,
                   hint_window=None) -> tuple[float, float, str]:
    """``(value, factor, reason)`` for a fixed window ``[lo, hi]``: the candidates are x1, x2 and /2.
    Exactly one inside: take it. Several: half-time template, then ``hint_window``, then the soft score
    (``support`` = ``{factor: {acf, fourier}}``), then the plain tempo prior; still tied: the detected value
    (``factor`` 1) with a reason that says so. None inside: the detected value, reason says the window excluded
    it. Never moves a bar boundary; see ``fold_grid`` for the beats."""
    win = {"min": lo, "max": hi, "hint": ({"family": "hint", "window": list(hint_window)} if hint_window else None)}
    inside = [f for f in OCTAVES if lo <= bpm * f <= hi]
    if not inside:
        return bpm, 1.0, f"no candidate (x1, x2, /2) inside {lo:g}-{hi:g}; detected value kept"
    if len(inside) == 1:
        f = inside[0]
        return bpm * f, f, f"only x{f:g} of the detected tempo lies inside {lo:g}-{hi:g}"
    f, why = _tie_break(bpm, inside, win, rhythm, support)
    if f is None:
        return bpm, 1.0, f"x{'/'.join(f'{g:g}' for g in inside)} all fit {lo:g}-{hi:g}; no decisive evidence, detected value kept"
    return bpm * f, f, why


def choose(bpm: float, *, family: str | None = None, margin: float | None = None, rhythm: str | None = None,
           support: dict | None = None, keep: bool = False) -> dict:
    """Pick the reported tempo. Returns ``{value, factor, window, octave_ambiguous, window_excluded, reason,
    alternate, candidates_in_window}``; ``factor`` is 1, 2 or 0.5 and ``value = bpm * factor``.
    ``keep``: the pulse level was already chosen from the audio (``tempo_level``), so ``bpm`` is not folded."""
    win = window_for(family, margin, bpm)
    lo, hi = win["min"], win["max"]
    inside = [f for f in OCTAVES if lo <= bpm * f <= hi]
    amb = excl = False
    if keep:
        factor, reason = 1.0, "beat level chosen from the onsets (tempo_level); not folded"
    elif not inside:
        factor, excl = 1.0, True
        reason = f"no candidate (x1, x2, /2) inside {lo:g}-{hi:g}; detected value kept"
    elif len(inside) == 1:
        factor = inside[0]
        reason = (f"only x{factor:g} of the detected tempo lies inside {lo:g}-{hi:g}" if factor != 1.0
                  else f"detected tempo already the only candidate inside {lo:g}-{hi:g}")
    else:
        factor, reason = _tie_break(bpm, inside, win, rhythm, support)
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


def _tie_break(bpm, inside, win, rhythm, support=None):
    """Evidence order: half-time template, family hint window, soft score (needs ``support``), decisive tempo
    prior. ``(None, "")`` if tied."""
    if rhythm in HALF_TIME_PATTERNS:
        f = min(inside, key=lambda f: f)
        if f != max(inside):
            return f, f"rhythm template '{rhythm}' points to the half-time view (x{f:g})"
    hint = win.get("hint")
    if hint:
        fit = [f for f in inside if _fits(bpm * f, hint["window"])]
        if len(fit) == 1:
            return fit[0], f"family hint {hint['family']} window {hint['window'][0]:g}-{hint['window'][1]:g} fits only x{fit[0]:g}"
    if support:
        sc = {f: soft_score(bpm * f, win["min"], win["max"], support.get(f)) for f in inside}
        if all(v is not None for v in sc.values()):
            ranked = sorted(sc.values(), reverse=True)
            if ranked[0] - ranked[1] >= priors()["soft_score"]["decisive_log_gap"]:
                best = max(sc, key=sc.get)
                return best, (f"soft score acf*sqrt(fourier)*prior prefers x{best:g} "
                              f"(log gap {ranked[0] - ranked[1]:.2f})")
    lp = {f: prior_logp(bpm * f) for f in inside}
    best = max(lp, key=lp.get)
    rest = sorted(lp.values(), reverse=True)
    if rest[0] - rest[1] >= priors()["prior"]["decisive_log_gap"]:
        return best, f"tempo prior (centre {priors()['prior']['centre_bpm']:g} BPM) prefers x{best:g}"
    return None, ""


# ------------------------------------------------------------------------------ per-window tempos
CLUSTER_BIN = 0.03              # +-3 % (about 0.043 octave) in log2 space
RUNNER_UP_SHARE = 0.30          # the runner-up cluster holds >= 30 % of the windows: octave_ambiguous


def aggregate_windows(tempos, *, centre: float | None = None) -> dict:
    """Octave-aware aggregate of per-window tempos (study bpm-detectors-1 B4). A median of 5 x 128 and 5 x 64 is
    96, a tempo no window supports; here the tempos are clustered in log2 space (a tempo joins a cluster whose
    running centre is within +-3 %), the cluster with the most windows wins (a tie goes to the one nearer
    ``centre``, default the geometric centre of the default window), and the reported tempo is the median
    *inside* that cluster. ``octave_ambiguous`` when the runner-up holds at least 30 % of the windows.

    Returns ``{bpm, agreement, octave_ambiguous, clusters: [{bpm, windows}]}`` (clusters by size, then by
    nearness to ``centre``); ``agreement`` = share of windows in the winning cluster. Empty input: ``bpm`` None."""
    v = np.asarray([t for t in tempos if t and t > 0], float)
    if not len(v):
        return {"bpm": None, "agreement": 0.0, "octave_ambiguous": False, "clusters": []}
    lo, hi = default_window()
    centre = centre or math.sqrt(lo * hi)
    groups: list[list[float]] = []
    for t in sorted(v):
        for g in groups:
            if abs(math.log2(t / float(np.median(g)))) <= math.log2(1 + CLUSTER_BIN):
                g.append(t)
                break
        else:
            groups.append([t])
    groups.sort(key=lambda g: (-len(g), abs(math.log2(float(np.median(g)) / centre))))
    clusters = [{"bpm": round(float(np.median(g)), 3), "windows": len(g)} for g in groups]
    runner = clusters[1]["windows"] / len(v) if len(clusters) > 1 else 0.0
    return {"bpm": clusters[0]["bpm"], "agreement": round(clusters[0]["windows"] / len(v), 3),
            "octave_ambiguous": bool(runner >= RUNNER_UP_SHARE), "clusters": clusters}


def cluster_of(bpm: float, clusters: list[dict]) -> int:
    """Index of the cluster whose tempo is nearest ``bpm`` in log2 space."""
    return int(np.argmin([abs(math.log2(bpm / c["bpm"])) for c in clusters]))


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


def _hit_support(hits: np.ndarray, heights: np.ndarray, t0: float, period: float, tol_s: float) -> float:
    k = np.round((hits - t0) / period)
    off = np.abs(hits - (t0 + k * period))
    return float((heights * np.clip(1.0 - off / tol_s, 0.0, None)).sum())


def integer_snap(beats, bpm: float, *, hits=None, heights=None) -> dict | None:
    """Whole-BPM snap as a flag only (BUILD-LIST item 11; study 349 G3).

    Candidate = the nearest whole BPM to the least-squares ``bpm`` (within ``max_delta_bpm``). Support of a grid =
    sum over hits of ``height * max(0, 1 - |offset| / 10 ms)``, offset to the nearest grid line. The measured
    grid is the least-squares line; the whole-BPM grid keeps the same first beat and changes only the period, so
    its drift over the track is what costs support. ``accepted`` = support ratio >= 0.85. The fitted tempo is
    never replaced. ``hits`` default to the beats themselves (``hits_from: "beats"``): that proves the whole-BPM
    grid still lands on the detected beats, not on the audio; pass drum-onset times and heights for the latter.
    Returns None for fewer than ``beat_grid.MIN_BEATS`` beats or a tempo too far from a whole BPM."""
    cfg = priors()["integer_snap"]
    b = np.sort(np.asarray(beats, float))
    if len(b) < beat_grid.MIN_BEATS:
        return None
    cand = float(round(bpm))
    if cand <= 0 or abs(bpm - cand) > cfg["max_delta_bpm"]:
        return None
    period, t0 = beat_grid.fit_line(b, 60.0 / bpm)
    fit_bpm = 60.0 / period
    h = b if hits is None else np.sort(np.asarray(hits, float))
    w = np.ones(len(h)) if heights is None or hits is None else np.asarray(heights, float)
    tol = cfg["hit_tol_ms"] / 1000.0
    s_fit = _hit_support(h, w, t0, period, tol)
    s_int = _hit_support(h, w, t0, 60.0 / cand, tol)
    ratio = s_int / s_fit if s_fit > 0 else 0.0
    last = float(max(b[-1], h[-1]) - t0)
    drift_ms = last * abs(1.0 - fit_bpm / cand) * 1000.0
    return {"candidate": cand, "fitted": round(fit_bpm, 3), "delta_bpm": round(fit_bpm - cand, 4),
            "support_ratio": round(ratio, 3), "accepted": bool(ratio >= cfg["min_support_ratio"]),
            "drift_if_snapped_ms": round(drift_ms, 1), "hits_from": "beats" if hits is None else "onsets",
            "min_support_ratio": cfg["min_support_ratio"],
            "limits": ["Flag only: the least-squares tempo is kept.",
                       "Support ratio is a heuristic, not a probability; the 0.85 threshold was not tuned on audio.",
                       "The whole-BPM grid keeps the first beat; anchoring elsewhere changes the drift."]}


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


def from_grid(grid: dict, genre: dict | None = None, *, onset: tuple | None = None, hits: tuple | None = None,
              second_estimate: float | None = None, xcheck: tuple | None = None, acf: dict | None = None,
              keep: bool = False) -> dict:
    """The ``bpm`` block from a ``beat_grid`` block (``beats``, ``downbeat_beat_index``, ``beats_per_bar``,
    ``tempo_map``) and an optional ``{family, margin, rhythm}``.

    Optional evidence, each of which only adds flags or breaks an octave tie: ``onset`` = ``(envelope,
    frame_s)`` of the drum onset flux (gives the soft score and audio-based coherence), ``hits`` = ``(times,
    heights)`` of drum onsets (gives the whole-BPM snap its hit support), ``second_estimate`` = the second
    estimator's tempo (item 14 hook), ``xcheck`` = ``(onset_times, strengths)`` for the IOI-cluster estimator in
    ``xcheck_tempo`` (item 14): it fills ``second_estimate`` when none is given, writes ``xcheck_tempo`` and
    can set ``octave_ambiguous`` (never clear it) and an ``alternate`` from the evidence at twice the tempo;
    ``acf`` = ``tempo_acf.windowed`` output on the audio, reported as ``xcheck_tempo.audio_acf`` with its
    agreement with the detected tempo, and it too can only set ``octave_ambiguous``."""
    genre = genre or {"family": None, "margin": None, "rhythm": None}
    beats = np.asarray(grid["beats"], float)
    if len(beats) < 2:
        return status_block("not_run", "fewer than two beats")
    tm = grid.get("tempo_map") or []
    det = (float(np.average([s["bpm"] for s in tm], weights=[max(s["end_s"] - s["start_s"], 1e-6) for s in tm]))
           if tm else 60.0 / float(np.median(np.diff(beats))))
    if grid.get("mode") == "static" and tm:
        det = float(tm[0]["bpm"])
    support = coh.support_for_candidates(onset[0], onset[1], det) if onset is not None else None
    pick = choose(det, family=genre["family"], margin=genre["margin"], rhythm=genre["rhythm"], support=support,
                  keep=keep)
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
    xc = _xcheck(det, factor, xcheck, block) if xcheck is not None else None
    if acf is not None and "bpm" in acf:
        xc = xc or {}
        xc["audio_acf"] = {**{k: acf[k] for k in ("bpm", "agreement", "octave_ambiguous", "clusters", "tempo_change",
                                                 "change_points", "skipped", "limits") if k in acf},
                           "agreement_with_grid": xcheck_tempo.agreement(det, acf)}
        if acf["octave_ambiguous"]:
            block["octave_ambiguous"] = True
            block["octave_reason"] += "; the per-window audio tempos split between two octaves (tempo_acf)"
    if xc is not None and second_estimate is None and xc.get("estimate", {}).get("bpm"):
        second_estimate = xc["estimate"]["bpm"]
    block.update(_tempo_checks(grid, beats, det, factor, onset, hits, support, second_estimate))
    if xc is not None:
        block["xcheck_tempo"] = xc
    return block


def _xcheck(det: float, factor: float, xcheck: tuple, block: dict) -> dict:
    """The IOI-cluster second opinion. Adds to the block only: ``octave_ambiguous`` can become True (never
    False) and, when the reported value is the detected one and the double tempo has support, ``alternate``
    becomes that double with ``source: "xcheck_tempo"``. ``value`` is never changed."""
    onsets, strengths = xcheck
    est = xcheck_tempo.tempo_from_onsets(onsets, strengths)
    ev = xcheck_tempo.octave_evidence(onsets, strengths, det)
    out = {"estimate": {k: v for k, v in est.items() if k != "limits"}, "octave_evidence": ev,
           "agreement": xcheck_tempo.agreement(det, est), "limits": est.get("limits", [])}
    if "status" not in ev and ev["octave_ambiguous"]:
        block["octave_ambiguous"] = True
        block["octave_reason"] += (f"; onset evidence at x2 is {ev['ratio_2x']:.2f} of the detected tempo's "
                                   "(xcheck_tempo), so both octaves have support")
        if factor == 1.0:
            lo, hi = block["window"]["min"], block["window"]["max"]
            v2 = det * 2
            block["alternate"] = {"value": round(v2, 3), "factor": 2.0, "in_window": lo <= v2 <= hi,
                                  "source": "xcheck_tempo"}
    return out


def _tempo_checks(grid, beats, det, factor, onset, hits, support, second_estimate) -> dict:
    """Optional ``bpm`` fields of items 9-14: flags and evidence only, none changes ``value``."""
    static = grid.get("mode") == "static"
    if onset is not None:
        env, fs = onset
        basis = "onset"
        coh_fn = lambda b: coh.tempo_coherence(env, fs, b)          # noqa: E731
        fit = coh.fit_check(env, fs, det)
    else:
        basis = "beat_times"
        env = coh.envelope_from_times(beats)
        coh_fn = lambda b: coh.tempo_coherence(env, coh.HOP_S, b)   # noqa: E731
        fit = coh.fit_check(env, coh.HOP_S, det)
    mirror = coh.mirror_lobe_test(coh_fn, det)
    change = tempo_map.tempo_change_flags(beats)
    checks = {"basis": basis, "fit": fit, "mirror": mirror, "tempo_change": change,
              "phase_jump_suspect": bool(mirror["lobes"] or change["phase_jump"]),
              "limits": ["Coherence from beat times checks the grid's own consistency, not the audio.",
                         "Thresholds are provisional and untuned; a flag is a prompt to look, not a verdict."]}
    out: dict = {"checks": checks}
    if support is not None:
        out["tempo_support"] = {str(f): v for f, v in support.items()}
    pieces = tempo_map.segments(beats)
    tmb = tempo_map.tempo_map_block(beats)
    out["tempo_map_bounded"] = tmb
    h = tempo_map.headline(beats, mode="static" if static else "dynamic", value=det, pieces=pieces)
    if "status" not in h and factor != 1.0:
        h = {**h, **{k: round(h[k] * factor, 3) for k in ("average", "min", "max", "average_time_weighted")}}
    if "status" not in h:
        h["octave_factor"] = factor
    out["headline"] = h
    out["integer_snap"] = (integer_snap(beats, det, hits=hits[0] if hits else None,
                                        heights=hits[1] if hits else None) if static else None)
    out["second_estimate"] = tempo_map.compare_estimates(det, second_estimate)
    return out


def build(ctx) -> dict:
    if ctx is None:
        return status_block("not_run", "no track context")
    grid = beat_grid.build(ctx)
    if grid.get("status"):
        return status_block("not_run", "no beat_grid to read a tempo from: " + str(grid.get("reason", "")))
    on = xcheck_tempo.load_drum_onsets(ctx)       # cached by upgrade_analysis; absent = beat-list evidence only
    acf = (xcheck_tempo.load_drum_cache(ctx) or {}).get("acf")
    level = (getattr(ctx, "caches", {}).get("analysis") or {}).get("tempo_level") or {}
    keep = level.get("certainty") == "evidence"
    if on is None:
        return from_grid(grid, _genre_of(ctx), acf=acf, keep=keep)
    return from_grid(grid, _genre_of(ctx), onset=(coh.envelope_from_times(on[0], on[1]), coh.HOP_S), hits=on,
                     xcheck=on, acf=acf, keep=keep)
