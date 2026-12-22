"""Tempo, beats, a bar guess, onsets and the key, from the mix alone (no stems, no neural beat tracker).

This is the light path so that ``hear`` works anywhere librosa does. The engine's own grid (Beat This!, stems) is
better when it exists; ``hear`` does not need it. Everything is a heuristic with stated limits (``METHODS``).
"""
from __future__ import annotations

import numpy as np

from ..setplan import estimate_key
from .audio import Clip
from .words import r

RATE = 22050
HOP = 512                                  # 23 ms onset-envelope frames
FINE_HOP = 128                             # 5.8 ms frames for refining beats
BPM_LO, BPM_HI = 70.0, 175.0               # the tempo octave we fold into (DJ range); half/double stay in the report
MIN_BEATS_FOR_GRID = 8
BEATS_PER_BAR = 4                          # assumed: the phase vote below cannot tell 3/4 from 4/4

METHODS = {
    "tempo.bpm": {
        "method": "librosa beat tracker on a 23 ms onset-strength envelope (start tempo 120, tightness 100); every beat "
                  "is snapped to the nearest 5.8 ms onset peak and the tempo is 60 / median beat interval; folded into "
                  "70-175 BPM",
        "limits": "octave errors (half or double time) are common; the alternative is listed. Tempo drift and "
                  "rubato are averaged. Unreliable under 8 beats or without a steady pulse"},
    "tempo.regularity_ms": {
        "method": "standard deviation of the beat intervals after snapping, in ms",
        "limits": "a measure of how even the detected pulse is, not of the musicians' timing: the tracker itself "
                  "smooths what it finds"},
    "bars.downbeat_phase": {
        "method": "assumes 4 beats per bar; picks the beat position (0-3) whose beats carry the most low-band "
                  "(under 150 Hz) onset energy",
        "limits": "a guess. Songs that start on the 'and', hold the kick back, or are in 3/4 or 6/8 break it. "
                  "`confidence` is the margin between the best and second-best position, not a probability"},
    "key": {
        "method": "setplan.estimate_key: tuning-corrected chroma, bass and triads scored by weights fitted on "
                  "labelled audio (analysis.key_model)",
        "limits": "global key only; confidence is the lead over the second key, a heuristic margin. Relative major/"
                  "minor and fifth neighbours are often close. Not meaningful for atonal or drum-only audio"},
}


def _fold(bpm: float) -> float:
    while bpm < BPM_LO:
        bpm *= 2
    while bpm >= BPM_HI:
        bpm /= 2
    return bpm


def onset_envelope(clip: Clip, hop: int = HOP) -> np.ndarray:
    import librosa     # deferred: librosa is heavy
    key = ("onenv", hop)
    if key not in clip.cache:
        clip.cache[key] = librosa.onset.onset_strength(y=clip.at(RATE), sr=RATE, hop_length=hop)
    return clip.cache[key]


def analyse(clip: Clip) -> dict:
    """Tempo, beats and bar starts. ``beats`` and ``bars`` are seconds; empty when no pulse was found."""
    if "rhythm" in clip.cache:
        return clip.cache["rhythm"]
    import librosa     # deferred: librosa is heavy
    y = clip.at(RATE)
    env = onset_envelope(clip)
    out = {"bpm": None, "bpm_alternatives": [], "beats": np.empty(0), "bars": np.empty(0), "regularity_ms": None,
           "pulse_clarity": None, "downbeat_confidence": None, "note": None}
    if clip.duration < 4.0 or env.max() <= 0:
        out["note"] = "Too short or too quiet to find a pulse."
        clip.cache["rhythm"] = out
        return out
    tempo, frames = librosa.beat.beat_track(onset_envelope=env, sr=RATE, hop_length=HOP, start_bpm=120.0,
                                            tightness=100.0, units="frames")
    beats = librosa.frames_to_time(frames, sr=RATE, hop_length=HOP)
    if len(beats) < 4:
        out["note"] = "No steady pulse found."
        clip.cache["rhythm"] = out
        return out
    fine = librosa.onset.onset_strength(y=y, sr=RATE, hop_length=FINE_HOP)
    snapped = []
    for b in beats:
        c = int(round(b * RATE / FINE_HOP))
        lo, hi = max(0, c - 7), min(len(fine), c + 8)           # +-40 ms
        snapped.append((lo + int(np.argmax(fine[lo:hi]))) * FINE_HOP / RATE if hi > lo else b)
    beats = np.array(snapped)
    iv = np.diff(beats)
    iv = iv[iv > 0.05]
    raw = 60.0 / float(np.median(iv)) if len(iv) else float(np.atleast_1d(tempo)[0])
    bpm = _fold(raw)
    out["bpm"] = bpm
    out["bpm_alternatives"] = [round(bpm / 2, 1), round(bpm * 2, 1)]
    out["beats"] = beats
    out["regularity_ms"] = float(np.std(iv) * 1000) if len(iv) > 2 else None
    # pulse clarity: height of the best autocorrelation peak of the onset envelope in the beat-period range
    e = env - env.mean()
    ac = np.correlate(e, e, "full")[len(e) - 1:]
    ac = ac / max(ac[0], 1e-12)
    period = int(round(60.0 / bpm * RATE / HOP))
    out["pulse_clarity"] = float(ac[max(1, period - 2):period + 3].max()) if period + 3 < len(ac) else None
    if len(beats) >= MIN_BEATS_FOR_GRID:
        phase, conf = _bar_phase(y, beats)
        out["downbeat_confidence"] = conf
        out["bars"] = beats[phase::BEATS_PER_BAR]
        out["beats_per_bar"] = BEATS_PER_BAR
    else:
        out["note"] = "Fewer than 8 beats: no bar grid."
    clip.cache["rhythm"] = out
    return out


def _bar_phase(y: np.ndarray, beats: np.ndarray) -> tuple[int, float]:
    """Beat position (0-3) with the most low-band onset energy, and the relative margin over the runner-up."""
    from scipy.signal import butter, sosfilt
    low = np.abs(sosfilt(butter(4, 150, "low", fs=RATE, output="sos"), y))
    env = np.convolve(low, np.ones(int(0.02 * RATE)) / int(0.02 * RATE), "same")
    at = []
    for b in beats:
        i = int(b * RATE)
        post = env[i:i + int(0.08 * RATE)]
        pre = env[max(0, i - int(0.08 * RATE)):i]
        at.append(max(0.0, (post.mean() if len(post) else 0.0) - (pre.mean() if len(pre) else 0.0)))
    at = np.array(at)
    sums = np.array([at[p::BEATS_PER_BAR].mean() if len(at[p::BEATS_PER_BAR]) else 0.0 for p in range(BEATS_PER_BAR)])
    order = np.argsort(-sums)
    top = sums[order[0]]
    conf = float((top - sums[order[1]]) / top) if top > 0 else 0.0
    return int(order[0]), conf


def key_of(clip: Clip) -> dict:
    if "key" not in clip.cache:
        k = estimate_key(clip.mono, clip.rate)
        clip.cache["key"] = {"key": k["key"], "camelot": k["camelot"], "confidence": r(k["confidence"], 3),
                             "runner_up": (k["runner_up"] or {}).get("key") if k.get("runner_up") else None,
                             "chroma": k.get("chroma")}
    return clip.cache["key"]


def key_relation(a: dict, b: dict) -> str | None:
    """Camelot relation of two key results (``same``, ``adjacent``, ``relative``, ``diagonal``, ``clash+N``)."""
    from ..setplan import camelot_relation
    if not a.get("camelot") or not b.get("camelot"):
        return None
    return camelot_relation(a["camelot"], b["camelot"])


__all__ = ["analyse", "key_of", "key_relation", "onset_envelope", "METHODS"]
