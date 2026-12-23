"""Score one prediction against one case, and aggregate. Pure functions; definitions come from ``metrics.py``.

Rules that keep the numbers honest:
* a metric is counted only when the case has that label and the program gives that kind of value at all;
* a program that gives the kind of value but none for this song (or crashed) counts as a miss (0), never as excluded;
* millisecond metrics need matched beats, so songs without a match are left out and the ``n`` shows it.
"""
from __future__ import annotations

import statistics

from . import metrics as M

TEMPO_TOL_BPM = 0.05
BEAT_WINDOW = 0.070
BEAT_WINDOW_TIGHT = 0.020
VOCAL_FRAME_S = 0.01
VOCAL_ONSET_WINDOW = 0.5

# name -> (label, kind). kind: "rate" mean of 0..1; "ms" median of absolute milliseconds; "sec" mean seconds.
METRICS = {
    "tempo_005": ("tempo within 0.05 BPM", "rate"),
    "tempo_4pct": ("tempo within 4 %", "rate"),
    "tempo_half_double": ("half/double tempo errors", "rate"),
    "beat_f70": ("beat F 70 ms", "rate"),
    "beat_f20": ("beat F 20 ms", "rate"),
    "grid_offset_ms": ("grid offset, median abs ms", "ms"),
    "grid_drift_ms": ("grid drift, median abs ms", "ms"),
    "beat1": ("beat 1 correct", "rate"),
    "downbeat_f70": ("downbeat F 70 ms", "rate"),
    "key_exact": ("key exact", "rate"),
    "key_mirex": ("key MIREX weighted", "rate"),
    "boundary_f05": ("phrase boundary F 0.5 s", "rate"),
    "boundary_f1bar": ("phrase boundary F 1 bar", "rate"),
    "section_label": ("phrase label accuracy (time)", "rate"),
    "vocal_f": ("vocal position F (10 ms frames)", "rate"),
    "vocal_onset": ("vocal line starts found (0.5 s)", "rate"),
    "vocal_false_s": ("voice claimed on voiceless songs, s", "sec"),
}

# metric -> the prediction key that carries it (a program without that key is "not applicable")
NEEDS = {m: k for k, ms in {
    "bpm": ("tempo_005", "tempo_4pct", "tempo_half_double"),
    "beats": ("beat_f70", "beat_f20", "grid_offset_ms", "grid_drift_ms"),
    "downbeats": ("beat1", "downbeat_f70"),
    "key": ("key_exact", "key_mirex"),
    "sections": ("boundary_f05", "boundary_f1bar", "section_label"),
    "vocal_spans": ("vocal_f", "vocal_onset", "vocal_false_s"),
}.items() for m in ms}


def bar_seconds(case: dict) -> float:
    """One bar of this song: the median gap of its labelled downbeats, else 4 beats at its tempo, else 2 s."""
    downs = case.get("downbeats") or []
    if len(downs) > 1:
        return statistics.median(b - a for a, b in zip(downs, downs[1:]))
    return 240.0 / case["bpm"] if case.get("bpm") else 2.0


def signed_errors(ref, est, window: float = BEAT_WINDOW) -> list[tuple[float, float]]:
    """(reference time, est - ref in seconds) for every reference beat with an estimate within the window."""
    est = sorted(est)
    out, i = [], 0
    for r in sorted(ref):
        while i + 1 < len(est) and abs(est[i + 1] - r) <= abs(est[i] - r):
            i += 1
        if est and abs(est[i] - r) <= window:
            out.append((r, est[i] - r))
    return out


def offset_and_drift(ref, est) -> tuple[float | None, float | None]:
    """Median signed offset (ms) and drift (ms): the slope of the error over the song times the matched span."""
    pairs = signed_errors(ref, est)
    if not pairs:
        return None, None
    offset = 1000 * statistics.median(e for _, e in pairs)
    span = pairs[-1][0] - pairs[0][0]
    if len(pairs) < 8 or span <= 0:
        return offset, None
    slope = statistics.linear_regression([t for t, _ in pairs], [e for _, e in pairs]).slope
    return offset, 1000 * slope * span


def _frames(spans, duration: float) -> set[int]:
    n = int(duration / VOCAL_FRAME_S)
    return {i for s, e in spans for i in range(max(0, round(s / VOCAL_FRAME_S)), min(n, round(e / VOCAL_FRAME_S)))}


def vocal_scores(truth, est, duration: float) -> dict:
    ref, got = _frames(truth, duration), _frames(est, duration)
    if not truth:
        return {"vocal_false_s": len(got) * VOCAL_FRAME_S}
    hit = len(ref & got)
    starts = M.match_events([s for s, _ in truth], [s for s, _ in est], VOCAL_ONSET_WINDOW)
    return {"vocal_f": 2 * hit / (len(ref) + len(got)) if ref or got else 1.0, "vocal_onset": starts / len(truth)}


def _tempo(case, pred) -> dict:
    ref, est = case.get("bpm"), pred.get("bpm")
    if not ref:
        return {}
    if not est:
        return {"tempo_005": 0.0, "tempo_4pct": 0.0, "tempo_half_double": 0.0}
    rel = M.tempo_score(ref, est)["relation"]
    return {"tempo_005": float(abs(est - ref) <= TEMPO_TOL_BPM + 1e-9), "tempo_4pct": float(rel == "exact"),
            "tempo_half_double": float(rel in ("half", "double"))}


def _beats(case, pred) -> dict:
    ref, est = case.get("beats"), pred.get("beats") or []
    if not ref:
        return {}
    offset, drift = offset_and_drift(ref, est)
    return {"beat_f70": M.beat_f_measure(ref, est, BEAT_WINDOW)["f"],
            "beat_f20": M.beat_f_measure(ref, est, BEAT_WINDOW_TIGHT)["f"],
            "grid_offset_ms": offset, "grid_drift_ms": drift}


def _downbeats(case, pred) -> dict:
    ref, est = case.get("downbeats"), pred.get("downbeats") or []
    if not ref:
        return {}
    # A tracker often cannot place a beat on the file's first sample. When it has none there, judge the bar
    # phase on the next labelled downbeat; when it has one, the first downbeat is judged as usual.
    bar1 = ref[0]
    if len(ref) > 1 and ref[0] <= BEAT_WINDOW and not any(
            abs(t - ref[0]) <= BEAT_WINDOW for t in pred.get("beats") or []):
        bar1 = ref[1]
    first = M.bar1_check(bar1, est, pred.get("beats") or [], BEAT_WINDOW)
    return {"beat1": float(first["status"] == "hit"), "downbeat_f70": M.beat_f_measure(ref, est, BEAT_WINDOW)["f"]}


def _key(case, pred) -> dict:
    if not case.get("key"):
        return {}
    if not pred.get("key"):
        return {"key_exact": 0.0, "key_mirex": 0.0}
    score, category = M.mirex_key_score(case["key"], pred["key"])
    return {"key_exact": float(category == "exact"), "key_mirex": score}


def _sections(case, pred) -> dict:
    ref, est = case.get("sections"), pred.get("sections") or []
    if not ref:
        return {}
    starts_ref, starts_est = [s for s, _ in ref], [s for s, *_ in est]
    out = {"boundary_f05": M.boundary_f_measure(starts_ref, starts_est, 0.5)["f"],
           "boundary_f1bar": M.boundary_f_measure(starts_ref, starts_est, bar_seconds(case))["f"]}
    if case.get("section_labels") == "engine" and case.get("duration_s"):
        out["section_label"] = M.label_agreement([tuple(x) for x in ref], [(s, lab) for s, lab, *_ in est],
                                                 case["duration_s"])
    return out


def _vocals(case, pred) -> dict:
    ref = case.get("vocal_spans")
    if ref is None or not case.get("duration_s"):
        return {}
    return vocal_scores(ref, pred.get("vocal_spans") or [], case["duration_s"])


def score(case: dict, prediction: dict, provides) -> dict:
    """{metric: value or None} for the metrics this case and program support."""
    out: dict = {}
    for part in (_tempo, _beats, _downbeats, _key, _sections, _vocals):
        out.update(part(case, prediction))
    return {k: v for k, v in out.items() if NEEDS[k] in provides}


def aggregate(rows: list[dict]) -> dict:
    """rows: score() results. -> {metric: {"value": float|None, "n": int}}; n = songs with a value."""
    out = {}
    for name, (_, kind) in METRICS.items():
        vals = [r[name] for r in rows if r.get(name) is not None]
        if not any(name in r for r in rows):
            continue
        if not vals:
            value = None
        elif kind == "ms":
            value = statistics.median(abs(v) for v in vals)
        else:
            value = sum(vals) / len(vals)
        out[name] = {"value": value, "n": len(vals)}
    return out
