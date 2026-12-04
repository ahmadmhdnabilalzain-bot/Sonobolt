"""Label-free consistency checks. They need no human labels and no ground truth, so a pass means "self-consistent", never "right".

1. grid_vs_onsets    beats against drum-stem onsets (with a half-beat-shifted control, because dense drums match anything)
2. key_stability     the track key against keys estimated per section
3. tempo_halves      tempo of the first half against the second half
4. compare_records   the same song analysed twice (e.g. original and a re-encoded copy)
"""
from __future__ import annotations

import bisect
import statistics

from . import metrics as M

LIMITS = {
    "onsets": "The drum onsets come from a simple detector on the drum stem, so a wrong detector and a wrong grid can agree. "
              "The control (grid shifted by half a beat) shows how often a random grid would also land on an onset; read the gap "
              "between the two, not the raw rate. Songs without a drum stem or with swing, rubato or no drums mislead it.",
    "key_stability": "Needs per-section keys, which the record only has if the key stage wrote `section_keys` or `changes`. "
                     "A stable key can still be the wrong key; a real key change shows as instability.",
    "tempo_halves": "A song that really changes tempo, or whose grid mode is dynamic, is expected to differ. "
                    "Agreement says the two halves are consistent, not that the BPM is the one a DJ expects.",
    "reencode": "Only shows that small changes to the input (codec, bit rate) leave the output alone. It cannot show correctness: "
                "two identical wrong answers pass. The copy must be made outside the harness and analysed with the same engine and settings.",
}


def _nearest_offsets(beats, onsets):
    on = sorted(onsets)
    out = []
    for b in beats:
        i = bisect.bisect_left(on, b)
        c = [on[j] - b for j in (i - 1, i) if 0 <= j < len(on)]
        if c:
            out.append(min(c, key=abs))
    return out


def grid_vs_onsets(beats, onsets, tol: float = 0.05, min_time: float = 0.0) -> dict:
    """For each beat, the signed distance to the nearest drum onset (onset minus beat).

    on_onset: share of beats with an onset within +-tol. control_on_onset: the same with every beat moved half a beat later
    (a grid that is wrong by construction). median_offset_ms and iqr_ms describe the offsets (the IQR is the grid-to-drum-hit
    spread of docs/ANALYSIS-UPGRADE.md). A good grid has on_onset well above control_on_onset and a small IQR.
    """
    b = sorted(t for t in beats if t >= min_time)
    if len(b) < 4 or len(onsets) < 4:
        raise ValueError("need at least 4 beats and 4 onsets")
    ibi = statistics.median(y - x for x, y in zip(b, b[1:]))
    off = _nearest_offsets(b, onsets)
    ctl = _nearest_offsets([t + ibi / 2 for t in b], onsets)
    q = statistics.quantiles(off, n=4, method="inclusive")
    return {"n_beats": len(b), "on_onset": sum(abs(o) <= tol for o in off) / len(off),
            "control_on_onset": sum(abs(o) <= tol for o in ctl) / len(ctl),
            "median_offset_ms": 1000 * statistics.median(off), "iqr_ms": 1000 * (q[2] - q[0])}


def key_stability(global_key: str, sections, duration_s: float | None = None) -> dict:
    """sections: [(start_s, end_s, key)]. Time-weighted share of sections whose key equals the track key, the time-weighted mean
    MIREX score against it, and the number of distinct keys."""
    secs = [(float(s), float(e), k) for s, e, k in sections if e > s]
    if not secs:
        raise ValueError("no sections")
    total = sum(e - s for s, e, _ in secs)
    same = sum((e - s) for s, e, k in secs if M.mirex_key_score(global_key, k)[1] == "exact")
    mir = sum((e - s) * M.mirex_key_score(global_key, k)[0] for s, e, k in secs)
    return {"n_sections": len(secs), "same_key_share": same / total, "mirex_mean": mir / total,
            "distinct_keys": len({M.parse_key(k) for _, _, k in secs})}


def tempo_halves(beats, split: float | None = None) -> dict:
    """Median-inter-beat-interval tempo of each half (split at the midpoint of the beats by default)."""
    b = sorted(beats)
    if len(b) < 8:
        raise ValueError("need at least 8 beats")
    cut = split if split is not None else (b[0] + b[-1]) / 2
    a, c = [t for t in b if t <= cut], [t for t in b if t > cut]
    if len(a) < 4 or len(c) < 4:
        raise ValueError("each half needs at least 4 beats")
    bpm = lambda xs: 60.0 / statistics.median(y - x for x, y in zip(xs, xs[1:]))  # noqa: E731
    first, second = bpm(a), bpm(c)
    return {"first_bpm": first, "second_bpm": second, "diff_pct": 100 * (second - first) / first,
            "relation": M.tempo_score(first, second, 0.01)["relation"]}


def compare_records(a: dict, b: dict) -> dict:
    """Agreement of two prediction dicts (records.predictions output) for the same song. Fields missing in either are skipped."""
    out: dict = {}
    if a.get("bpm") and b.get("bpm"):
        s = M.tempo_score(a["bpm"], b["bpm"], 0.01)
        out["bpm"] = {"a": a["bpm"], "b": b["bpm"], "relation": s["relation"], "diff_pct": s["error_pct"]}
    if a.get("beats") and b.get("beats"):
        out["beats_f"] = M.beat_f_measure(a["beats"], b["beats"])["f"]
    if a.get("downbeats") and b.get("downbeats"):
        out["downbeats_f"] = M.beat_f_measure(a["downbeats"], b["downbeats"])["f"]
    ka, kb = a.get("key_camelot") or a.get("key_traditional"), b.get("key_camelot") or b.get("key_traditional")
    if ka and kb:
        out["key"] = {"a": ka, "b": kb, "mirex": M.mirex_key_score(ka, kb)[1]}
    if a.get("genre_ranked") and b.get("genre_ranked"):
        out["genre_same_top1"] = a["genre_ranked"][0] == b["genre_ranked"][0]
    if a.get("sections") and b.get("sections"):
        out["sections_f_3s"] = M.boundary_f_measure([s for s, *_ in a["sections"]], [s for s, *_ in b["sections"]], 3.0)["f"]
    if a.get("explicit_spans") is not None and b.get("explicit_spans") is not None:
        sp = M.span_hits(a["explicit_spans"], b["explicit_spans"])
        out["explicit"] = {"n_a": sp["n_ref"], "n_b": sp["n_est"], "n_match": sp["n_hit"]}
    return out
