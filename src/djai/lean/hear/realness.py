"""Does it read as a real recording or as audio made in code? A set of readable indicators, not a verdict of truth.

HEURISTIC. The index is a hand-weighted vote of indicators that code-made audio tends to show (no noise floor, pure
spectral lines, copy-pasted loops, level that never moves, exact digital silence). It is not a probability and was
not fitted to labelled data. Music made in a DAW from clean samples, and any quantised electronic track, will read
partly code-made by design: the index says "this is how clean and exact the audio is", not "who made it".
Indicators that are not measured yet are named in ``not_measured``.
"""
from __future__ import annotations

import numpy as np

from . import measure, rhythm
from .audio import Clip, load_clip
from .words import join_words, r

METHODS = {
    "synthetic_likeness": {
        "method": "weighted mean of indicator votes in [-1, 1] (+1 = code-made, -1 = recorded), mapped to 0..1 as "
                  "0.5 + 0.5 x mean. Weights are hand-set: tonal frames 1.5, noise floor 1.0, spectral floor 1.0, exact "
                  "repetition 1.0, timing 0.7, level stationarity 0.7, digital silence 0.5, dual mono 0.3",
        "limits": "HEURISTIC and uncalibrated: not a probability. Verdict bands (index >= 0.65 code-made, <= 0.35 "
                  "recorded) are first guesses. Not validated on labelled real-vs-synthetic songs; checked only on "
                  "synthetic test signals and a few songs"},
    "indicators": {
        "method": "see each indicator's `how`",
        "limits": "an indicator that cannot be read for this clip (for example a noise floor in music with no quiet "
                  "gaps) is reported as not informative and left out of the vote"},
}
NOT_MEASURED = ["room or reverb tail after hits", "noise texture (Gaussian versus natural)", "pitch wobble of held tones",
                "codec or dither fingerprints"]

CODE_MADE_AT = 0.65
RECORDED_AT = 0.35


def _tonal_frames(clip: Clip) -> float:
    """Share of active frames whose strongest spectral line (+-2 bins, the Hann main lobe) holds over half the energy."""
    p = measure.spectro(clip)["power"].astype(np.float64)
    e = p.sum(axis=1)
    active = e > e.max() * 1e-5
    if not active.any():
        return 0.0
    p = p[active]
    i = np.clip(p.argmax(axis=1), 2, p.shape[1] - 3)
    rows = np.arange(len(p))
    share = sum(p[rows, i + o] for o in (-2, -1, 0, 1, 2)) / p.sum(axis=1)
    return float(np.mean(share > 0.5))


def _spectral_floor(clip: Clip, top_hz: float) -> float | None:
    """Median over loud frames of (10th percentile bin power - strongest bin power) in dB, 60 Hz to ``top_hz``."""
    sp = measure.spectro(clip)
    f, p = sp["freqs"], sp["power"].astype(np.float64)
    sel = (f >= 60) & (f <= min(top_hz, 12000.0))
    if sel.sum() < 32:
        return None
    q = p[:, sel] + 1e-30
    e = q.sum(axis=1)
    loud = e > e.max() * 10 ** (-20 / 10)
    if loud.sum() < 3:
        return None
    q = 10 * np.log10(q[loud])
    return float(np.median(np.percentile(q, 10, axis=1) - q.max(axis=1)))


def _exact_repeat(clip: Clip) -> tuple[float | None, float | None]:
    """Highest normalised autocorrelation at lags 0.25-8 s on the first 60 s (22.05 kHz), and its lag in seconds."""
    y = clip.at(22050)[:22050 * 60].astype(np.float64)
    n = len(y)
    if n < 22050 * 4 or np.abs(y).max() < 1e-6:
        return None, None
    y = y - y.mean()
    size = 1 << int(np.ceil(np.log2(2 * n)))
    spec = np.fft.rfft(y, size)
    ac = np.fft.irfft(spec * np.conj(spec), size)[:n]
    lo, hi = int(0.25 * 22050), min(int(8 * 22050), n // 2)
    lags = np.arange(lo, hi)
    norm = ac[lags] / max(ac[0], 1e-30) * (n / (n - lags))
    k = int(np.argmax(norm))
    return float(norm[k]), float(lags[k] / 22050)


def _level_wobble(clip: Clip) -> float | None:
    """Standard deviation (dB) of 100 ms RMS levels over the frames within 40 dB of the loudest."""
    x = clip.mono.astype(np.float64)
    n = int(0.1 * clip.rate)
    k = len(x) // n
    if k < 20:
        return None
    lv = 10 * np.log10(np.mean(x[:k * n].reshape(k, n) ** 2, axis=1) + 1e-18)
    lv = lv[lv > lv.max() - 40]
    return float(lv.std()) if len(lv) >= 10 else None


def _ind(name, how, value, unit, vote, weight, note, informative=True):
    toward = "not informative" if not informative else ("code-made" if vote > 0.15 else "recorded" if vote < -0.15
                                                        else "neutral")
    return {"name": name, "how": how, "value": r(value, 3) if value is not None else None, "unit": unit,
            "toward": toward, "vote": round(float(vote), 2) if informative else None, "weight": weight, "note": note}


def realness(src, *, start: float | None = None, end: float | None = None, rate: int | None = None,
             names: bool = False) -> dict:
    clip = load_clip(src, rate, start=start, end=end, names=names)
    peak_db = 20 * np.log10(max(float(np.abs(clip.stereo).max()), 1e-9))
    base = {"kind": "realness", "source": {"name": clip.name, "duration_s": r(clip.duration, 2)},
            "label": "HEURISTIC: a hand-weighted vote of code-made indicators, not a probability",
            "not_measured": NOT_MEASURED, "methods": METHODS}
    if peak_db < -70.0:
        base.update(verdict="silent", synthetic_likeness=None, indicators=[],
                    summary="Near-silent audio (peak below -70 dBFS): nothing to judge.")
        return base
    bal = measure.balance(clip)
    nf = measure.noise_floor(clip)
    st = measure.stereo(clip)
    rh = rhythm.analyse(clip)
    inds = []

    d = nf["digital_silence_frame_share"]
    if d is not None:
        v = 0.8 if d > 0.2 else 0.3 if d > 0.02 else 0.0
        inds.append(_ind("digital_silence", "share of 50 ms frames that are exactly zero", d, "share", v, 0.5,
                         "Exact zeros between sounds are what a generator leaves; trimmed or gated recordings have "
                         "them too, so this is weak evidence."))
    p10 = nf["quiet_frames_dbfs"]
    if p10 is not None:
        if not nf["informative"]:
            inds.append(_ind("noise_floor", "10th percentile of 50 ms frame levels", p10, "dBFS", 0, 1.0,
                             "The music never gets quiet, so there is no gap to read a room or tape floor from.",
                             informative=False))
        else:
            v = 0.8 if p10 < -95 else 0.3 if p10 < -80 else -0.6 if -75 <= p10 <= -35 else 0.0
            inds.append(_ind("noise_floor", "10th percentile of 50 ms frame levels", p10, "dBFS", v, 1.0,
                             "A recording carries room, tape or amplifier noise; code-made audio drops to nothing."))
    sf = _spectral_floor(clip, bal["bandwidth_hz"] or 12000.0)
    if sf is not None:
        v = 0.7 if sf < -95 else 0.3 if sf < -85 else -0.4 if sf > -70 else 0.0
        inds.append(_ind("spectral_floor", "in loud frames, the quiet bins versus the loudest bin, 60 Hz to 12 kHz",
                         sf, "dB", v, 1.0,
                         "Between the partials a recording keeps noise; clean synthesis leaves a deep valley. Lossy "
                         "encoding also deepens the valley."))
    tonal = _tonal_frames(clip)
    v = 1.0 if tonal >= 0.8 else 0.4 if tonal >= 0.3 else -0.2
    inds.append(_ind("tonal_frames", "share of active frames where one spectral line holds over half the energy", tonal,
                     "share", v, 1.5, "A bare oscillator or test tone is one line; music and real instruments spread."))
    if rh["bpm"] and len(rh["beats"]) >= 16 and rh["regularity_ms"] is not None:
        reg = rh["regularity_ms"]
        v = 0.4 if reg < 3.0 else -0.4 if reg > 12.0 else 0.0
        inds.append(_ind("timing", "standard deviation of beat intervals (tracker resolution about 2 ms)", reg, "ms", v,
                         0.7, "Beats locked to a grid point to a sequencer. This is also true of most electronic "
                         "music, which is made in code by definition."))
    corr, lag = _exact_repeat(clip)
    if corr is not None:
        v = 0.8 if corr > 0.995 else 0.4 if corr > 0.97 else -0.2 if corr < 0.8 else 0.0
        inds.append(_ind("exact_repetition", f"highest autocorrelation at lags 0.25-8 s (at {lag:.2f} s)", corr, "r", v,
                         1.0, "A value near 1 means a stretch repeats sample for sample: a copied loop or a periodic "
                         "signal. Played music does not repeat exactly."))
    wob = _level_wobble(clip)
    if wob is not None:
        v = 0.5 if wob < 1.0 else -0.3 if wob > 4.0 else 0.0
        inds.append(_ind("level_stationarity", "standard deviation of 100 ms levels", wob, "dB", v, 0.7,
                         "Level that never moves is a drone, a test signal or stationary noise."))
    if clip.source_channels == 2:
        inds.append(_ind("dual_mono", "side-to-mid power below -60 dB", st["side_to_mid_db"], "dB",
                         0.5 if st["mono"] else -0.2, 0.3, "Identical channels are common in synthetic renders but "
                         "also in old or mono recordings."))
    use = [i for i in inds if i["vote"] is not None]
    wsum = sum(i["weight"] for i in use)
    index = 0.5 + 0.5 * sum(i["weight"] * i["vote"] for i in use) / wsum if wsum else None
    verdict = "cannot tell" if index is None else "reads as code-made" if index >= CODE_MADE_AT else \
        "reads as recorded" if index <= RECORDED_AT else "mixed or cannot tell"
    code = [i["name"].replace("_", " ") for i in use if i["toward"] == "code-made"]
    rec = [i["name"].replace("_", " ") for i in use if i["toward"] == "recorded"]
    s = f"Heuristic reading: {verdict}"
    if index is not None:
        s += f" (index {index:.2f} of 1, not a probability)"
    s += "."
    if code:
        s += " Points to code: " + join_words(code) + "."
    if rec:
        s += " Points to a recording: " + join_words(rec) + "."
    skipped = [i["name"].replace("_", " ") for i in inds if i["vote"] is None]
    if skipped:
        s += " Not readable here: " + join_words(skipped) + "."
    s += " Not measured yet: " + join_words(NOT_MEASURED) + "."
    base.update(verdict=verdict, synthetic_likeness=r(index, 2), indicators=inds, summary=s,
                thresholds={"code_made_at": CODE_MADE_AT, "recorded_at": RECORDED_AT})
    return base
