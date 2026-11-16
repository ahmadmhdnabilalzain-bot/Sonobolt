"""Does it read as a real recording or as audio made in code? Readable indicators fitted on labelled windows.

HEURISTIC. The index is a logistic squash of a small fitted score (``realness_weights.json``); it is not a probability
and is not calibrated as one. The score adds up indicators that separated code-made music (our own composer's
renders) from recorded music (a set of commercial songs and DJ mixes, research use only) on windows cut from them.
Music made in a DAW from clean samples, and any quantised electronic track, can still read partly code-made: the index
says "this looks like the code-made examples it was fitted on", not "who made it".
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import measure, rhythm, texture
from .audio import Clip, load_clip
from .words import join_words, r

WEIGHTS_FILE = Path(__file__).with_name("realness_weights.json")
CODE_MADE_AT = 0.65
RECORDED_AT = 0.35
CLIP_SD = 2.5                     # standardised values are clipped to +-2.5, as in the fitting

METHODS = {
    "synthetic_likeness": {
        "method": "index = 1 / (1 + exp(-z)); z = intercept + sum of coefficient x clipped standardised value over nine "
                  "features (stereo width, share of single-line frames, tilt of the quietest passages, pitch wobble of "
                  "held tones, level movement, beat-timing spread, level of the quietest passages, spectral valley "
                  "depth, repetition), fitted by L2 logistic regression on 12 s windows; plus hand-set additions for "
                  "sample-exact copies and exact digital silence, which the fitting data did not contain",
        "limits": "HEURISTIC, not a probability. Fitted on few sources and one synthesiser (see realness_weights.json "
                  "for counts and held-out results). Bands (index >= 0.65 code-made, <= 0.35 recorded) are not "
                  "calibrated. Clips under about 6 s are outside what it was fitted on"},
    "indicators": {
        "method": "see each indicator's `how`; `vote` is that feature's contribution to z (positive = code-made)",
        "limits": "a feature that cannot be read for this clip contributes 0 (its fitted average) and is shown as "
                  "not informative; descriptive indicators have weight 0 and do not move the index"},
}
NOT_MEASURED = ["spectral-envelope fingerprints of specific synthesisers or codecs beyond a lowpass cliff",
                "dither shape (only 16-bit grid and lowpass cliff are read)",
                "reverb tail as evidence: it is reported but did not separate the fitted data, so it carries no weight"]


@lru_cache(maxsize=1)
def weights() -> dict:
    return json.loads(WEIGHTS_FILE.read_text(encoding="utf-8"))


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


def raw_features(clip: Clip) -> dict:
    """Every number the indicators and the fitted model read, from one clip (used by the calibration script too)."""
    bal = measure.balance(clip)
    nf = measure.noise_floor(clip)
    st = measure.stereo(clip)
    rh = rhythm.analyse(clip)
    corr, lag = _exact_repeat(clip)
    tail, nt, pw, cod = texture.reverb_tail(clip), texture.noise_texture(clip), texture.pitch_wobble(clip), \
        texture.codec_traces(clip)
    return {
        "digital_silence": nf["digital_silence_frame_share"], "quiet_dbfs": nf["quiet_frames_dbfs"],
        "quiet_informative": nf["informative"],
        "spectral_floor": _spectral_floor(clip, bal["bandwidth_hz"] or 12000.0), "tonal": _tonal_frames(clip),
        "timing_ms": rh["regularity_ms"] if rh["bpm"] and len(rh["beats"]) >= 16 else None,
        "repeat_r": corr, "repeat_lag_s": lag, "level_sd_db": _level_wobble(clip),
        "side_to_mid_db": st["side_to_mid_db"] if clip.source_channels == 2 else None,
        "mono": bool(st["mono"]) if clip.source_channels == 2 else None,
        "bandwidth_hz": bal["bandwidth_hz"],
        "tail_db": tail["tail_db"], "tail_gated": tail["gated_share"], "tail_n": tail["n"],
        "noise_kurtosis": nt["kurtosis"], "noise_slope": nt["slope_db_oct"], "noise_floor_dbfs": nt["floor_dbfs"],
        "wobble_cents": pw["wobble_cents"], "wobble_runs": pw["runs"],
        "cutoff_hz": cod["cutoff_hz"], "grid_16bit": cod["grid_16bit"]}




# name -> (feature key, unit, how, note); the nine fitted features
FITTED = {
    "stereo_width": ("side_to_mid_db", "dB", "side-to-mid power ratio of the whole clip",
                     "Our code-made renders are narrow (about -24 dB), recorded mixes wider (about -11 dB). Only a "
                     "measure of these examples: a wide synthetic mix or a narrow old recording will mislead it."),
    "tonal_frames": ("tonal", "share", "share of active frames where one spectral line holds over half the energy",
                     "A bare oscillator or clean synthetic chord is a few lines; recordings spread over noise and "
                     "overtones."),
    "quiet_tilt": ("noise_slope", "dB/oct", "spectral tilt (200 Hz to 10 kHz) of the quietest quarter of 50 ms frames",
                   "In dense music the quietest quarter is still music, not a room floor. Recordings tilt down "
                   "steeper than our renders. The strongest fitted feature and the one most tied to this one synth."),
    "pitch_wobble": ("wobble_cents", "cents", "median wobble of held tones: strongest peak 80-2000 Hz, runs of 0.37 s "
                     "or more within 40 cents, spread around a straight line",
                     "Played and sung notes drift by several cents; an oscillator holds. Best effort on a full mix."),
    "level_stationarity": ("level_sd_db", "dB", "standard deviation of 100 ms levels",
                           "Level that never moves is a drone or a test signal; recordings move more than our renders. Under 0.5 dB adds a "
                           "hand-set +3 (no fitted window was that steady)."),
    "timing": ("timing_ms", "ms", "standard deviation of beat intervals (tracker resolution about 2 ms)",
               "Beats locked to a grid point to a sequencer; many electronic records are quantised on purpose."),
    "quiet_level": ("noise_floor_dbfs", "dBFS", "level of the quietest quarter of 50 ms frames (exact zeros left out)",
                    "Not a room floor in dense music; sparse recordings reach lower than our renders."),
    "spectral_floor": ("spectral_floor", "dB", "in loud frames, the quiet bins versus the loudest bin, 60 Hz to 12 kHz",
                       "The old hand rule read any valley shallower than -70 dB as a recording, so every real mix "
                       "(valleys near -50 dB) voted that way; here it is graded and carries a small fitted weight."),
    "exact_repetition": ("repeat_r", "r", "highest autocorrelation at lags 0.25-8 s",
                         "Near 1 means a stretch repeats sample for sample. Our renders vary between bars (about 0.37), "
                         "so only sample-exact copies move the score (hand-set addition)."),
}


def _ind(name, how, value, unit, vote, weight, note, informative=True, fitted=True):
    toward = "not informative" if not informative else ("code-made" if vote > 0.15 else "recorded" if vote < -0.15
                                                        else "neutral")
    return {"name": name, "how": how, "value": r(value, 3) if value is not None else None, "unit": unit,
            "toward": toward, "vote": round(float(vote), 2) if informative else None, "weight": weight, "note": note,
            "fitted": fitted}


def score_features(f: dict) -> tuple[float, list[dict]]:
    """z and the indicator list from the raw features of one clip."""
    w = weights()
    coef = {x["name"]: x for x in w["features"]}
    inds, z = [], float(w["intercept"])
    for name, (key, unit, how, note) in FITTED.items():
        c = coef.get(key)
        v = f.get(key)
        if c is None:
            continue
        if v is None:
            inds.append(_ind(name, how, None, unit, 0.0, c["coef"], note + " Not readable here.", informative=False))
            continue
        part = c["coef"] * float(np.clip((v - c["mean"]) / c["sd"], -CLIP_SD, CLIP_SD))
        if key == "repeat_r":                 # sample-exact copies: absent from the fitting data, so hand-set
            part += 2.0 if v > 0.995 else 1.0 if v > 0.97 else 0.0
        if key == "level_sd_db" and v < 0.5:  # nothing moves: a drone, test tone or stationary noise (data minimum 0.99)
            part += 3.0
        z += part
        inds.append(_ind(name, how, v, unit, part, c["coef"], note))
    d = f.get("digital_silence")
    if d is not None:
        add = 1.5 if d > 0.2 else 0.7 if d > 0.02 else 0.0
        z += add
        inds.append(_ind("digital_silence", "share of 50 ms frames that are exactly zero (hand-set addition)", d, "share",
                         add, 1.0, "Exact zeros between sounds are what a generator leaves; trimmed or gated "
                         "recordings have them too. No window in the fitting data had any.", fitted=False))
    # descriptive: reported, weight 0
    if f.get("tail_db") is not None:
        inds.append(_ind("room_tail", "median level 150-400 ms after an isolated hit, relative to its peak (hits with "
                         f"a 0.6 s gap; {f['tail_n']} used)", f["tail_db"], "dB", 0.0, 0,
                         "Descriptive only: a room or reverb leaves a slowly falling tail, a gated hit falls to "
                         "nothing. Our renders (about -3.8 dB) and the recorded windows (about -5.3 dB) overlapped, "
                         "so it carries no weight.", fitted=False))
    if f.get("noise_kurtosis") is not None:
        inds.append(_ind("noise_texture", "excess kurtosis of the 2-10 kHz band in the quietest quarter of frames "
                         "(Gaussian noise is 0)", f["noise_kurtosis"], "kurtosis", 0.0, 0,
                         "Descriptive only: music in those frames is not noise, and the values overlapped between "
                         "renders and recordings.", fitted=False))
    cut = f.get("cutoff_hz")
    grid = f.get("grid_16bit")
    bits = []
    if cut is not None:
        bits.append(f"a lowpass cliff near {cut / 1000:.1f} kHz (lossy encoders leave this)")
    if grid is not None and grid > 0.95:
        bits.append("every sample on the 16-bit grid")
    inds.append(_ind("codec_traces", "lowpass cliff of 25 dB or more within 600 Hz above 10 kHz; share of samples on "
                     "the 16-bit grid", cut, "Hz", 0.0, 0,
                     "Delivery chain, not provenance: " + (join_words(bits) if bits else "no lossy cliff and no "
                     "16-bit grid found") + ". Weight 0 because the fitted recordings are all lossy files and the "
                     "renders were both left raw and encoded; it would only learn the file format.", fitted=False))
    return z, inds


CLAP_METHOD = {
    "method": "a logistic head on the CLAP embedding (mean over up to six 10 s windows) trained to tell finished records "
              "(his songs, the two reference DJ mixes) from our own renders, fused with the measurement score by weights "
              "fitted on held-out predictions (realness_clap.json)",
    "limits": "the label is 'our render' against 'finished record', not 'synthetic' against 'real'; few sources, one "
              "synthesiser family; held-out AUC is in realness_clap.json and docs/hear/PARITY.md"}


def _clap_part(clip: Clip, z_measure: float) -> tuple[dict | None, dict | None]:
    """(result, unavailable entry) of the CLAP head and the fusion for this clip."""
    from . import realclap, semantic
    w = realclap.load()
    if w is None:
        return None, {"field": "clap head", "why": "no realness_clap.json (python -m djai.lean.hear.calibfit fit)"}
    ok, why = semantic.available()
    if not ok:
        return None, {"field": "clap head", "why": why}
    if w.get("model_sha256") and semantic._OVERRIDE is None:
        from . import clap
        sha = clap._verified(str(clap.clap_dir()))["assets"]["model.safetensors"]["sha256"]
        if sha != w["model_sha256"]:
            return None, {"field": "clap head", "why": "realness_clap.json was fitted for different CLAP weights"}
    emb, spans = semantic.windows(clip)
    zc = realclap.head_z(emb, w)
    z_clap = float(zc.mean())
    zf = float(realclap.fuse(z_clap, float(np.clip(z_measure, -realclap.CLIP_Z, realclap.CLIP_Z)), w))
    idx = float(1.0 / (1.0 + np.exp(-np.clip(zf, -30.0, 30.0))))
    row = semantic.tags(semantic.embedding(clip), 1, False)["best_per_category"].get("character")
    ctx = [row] if row else []
    return {"context_reading": ({"description": ctx[0]["description"], "z": ctx[0]["z"], "verdict": ctx[0]["verdict"],
                                 "note": "weak context only; the trained head decides"} if ctx else None),
            "clap_z": r(z_clap, 2), "clap_index": r(float(1 / (1 + np.exp(-z_clap))), 2), "fused_z": r(zf, 2),
            "fused_index": r(idx, 2), "windows": len(spans), "fusion": w["fusion"],
            "heldout": w.get("report", {}).get("heldout_fused") or w.get("report", {}).get("heldout_clap_head")}, None


def realness(src, *, start: float | None = None, end: float | None = None, rate: int | None = None,
             names: bool = False, words: bool = True) -> dict:
    clip = load_clip(src, rate, start=start, end=end, names=names)
    peak_db = 20 * np.log10(max(float(np.abs(clip.stereo).max()), 1e-9))
    base = {"kind": "realness", "source": {"name": clip.name, "duration_s": r(clip.duration, 2)},
            "label": "HEURISTIC: a fitted score squashed to 0..1 over a few labelled examples, not a probability",
            "not_measured": NOT_MEASURED, "methods": METHODS}
    if peak_db < -70.0:
        base.update(verdict="silent", synthetic_likeness=None, indicators=[],
                    summary="Near-silent audio (peak below -70 dBFS): nothing to judge.")
        return base
    f = raw_features(clip)
    z, inds = score_features(f)
    z = float(np.clip(z, -30.0, 30.0))
    index = 1.0 / (1.0 + np.exp(-z))
    verdict = "reads as code-made" if index >= CODE_MADE_AT else "reads as recorded" if index <= RECORDED_AT \
        else "mixed or cannot tell"
    use = [i for i in inds if i["vote"] is not None and i["weight"] != 0]
    code = [i["name"].replace("_", " ") for i in use if i["toward"] == "code-made"]
    rec = [i["name"].replace("_", " ") for i in use if i["toward"] == "recorded"]
    s = f"Heuristic reading: {verdict} (index {index:.2f} of 1, not a probability)."
    if code:
        s += " Points to code: " + join_words(code) + "."
    if rec:
        s += " Points to a recording: " + join_words(rec) + "."
    skipped = [i["name"].replace("_", " ") for i in inds if i["vote"] is None]
    if skipped:
        s += " Not readable here: " + join_words(skipped) + "."
    if clip.duration < 6.0:
        s += " Under 6 s of audio: shorter than the windows this was fitted on."
    s += " Not measured: " + join_words(NOT_MEASURED) + "."
    base.update(verdict=verdict, synthetic_likeness=r(index, 2), score=r(z, 2), indicators=inds, summary=s,
                thresholds={"code_made_at": CODE_MADE_AT, "recorded_at": RECORDED_AT},
                fitted={"method": weights()["method"], "limits": weights()["limits"]}, unavailable=[])
    if words:
        part, missing = _clap_part(clip, z)
        if missing:
            base["unavailable"].append(missing)
        if part:
            fi = part["fused_index"]
            fv = "reads as code-made" if fi >= CODE_MADE_AT else "reads as recorded" if fi <= RECORDED_AT \
                else "mixed or cannot tell"
            base["measurement_only"] = {"verdict": verdict, "synthetic_likeness": r(index, 2)}
            base["clap"] = part
            base["verdict"], base["synthetic_likeness"] = fv, fi
            base["methods"] = {**METHODS, "clap_head": CLAP_METHOD}
            base["summary"] = (f"Heuristic reading: {fv} (fused index {fi:.2f} of 1: CLAP head {part['clap_index']:.2f}, "
                               f"measurement head {index:.2f}; not a probability). " + s.split(". ", 1)[1]
                               if ". " in s else s)
    return base
