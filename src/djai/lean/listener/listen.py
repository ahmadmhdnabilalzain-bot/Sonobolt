"""The DJ listener: a second reviewer that hears each join the way a DJ checks it before sharing a mix.

The critic (``ears``) asks whether the levels, harmony and phrasing follow the rules. This asks the owner's
question: does the join sound smooth? It reads only the sound of a clip around one join (6 s before the
blend to 8 s after the handover) and the two times that bound the blend, so the same code scores a join
of a full mix, of a two-song re-render and a rated clip.

Features (all measured on the clip; "solo" = the clip before the blend and after the handover):

* ``level_step_db``  1 s loudness after the handover minus before the blend.
* ``dip_db``         how far the quietest second in the join falls under the quieter solo side.
* ``bulge_db``       how far the loudest second in the join rises over the louder solo side.
* ``low_pile_db``    30-150 Hz level in the join over the louder solo side (two basslines read +3 dB and up).
* ``jump_ratio``     biggest change of tone colour (log-mel, 0.5 s steps) at the join over the usual step
                     inside the songs: an abrupt swap instead of a blend.
* ``pulse_ratio``    beat clarity (onset autocorrelation over 60-200 BPM) in the join over the weaker
                     solo side: a flam or two grooves against each other read under 1.
* ``rub_bits``       chroma entropy in the join over the more spread solo side: two keys smear the notes.
* ``gap_s``          longest stretch near silence (25 dB under the clip's median) around the join.

Score: 10 minus weighted penalties, each penalty a ramp between two limits. **Every limit and weight is a
first guess. Nobody has rated a join for it, so the score is uncalibrated: a heuristic, not a probability
and not the owner's ear.** With a model fitted on the owner's ratings (``fit``), the model's prediction is
the score and the penalties are kept only as the reasons.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE
from ..audio_io import encode_mp3, load, save_wav
from ..ears.common import SR, band, ramp, resample, short_term_lufs, to_mono

PRE_S, POST_S = 6.0, 8.0      # clip context: before the blend, after the handover
CUT_S = 0.5                   # a join shorter than this is a cut
WEAK = 6.5                    # flag under this score (uncalibrated)
HOP_S = 0.5                   # spectral frames for tone colour and notes
ONSET_HOP = 512               # onset envelope hop, samples at SR
FEATURES = ("level_step_db", "dip_db", "bulge_db", "low_pile_db", "jump_ratio", "pulse_ratio", "rub_bits", "gap_s")
# feature -> (limit where the penalty starts, limit where it is full, weight, DJ words); all first guesses
PENALTIES = {
    "level_step_db": (1.5, 4.0, 2.5, "the level jumps {v:+.1f} dB across the join"),
    "dip_db": (3.0, 9.0, 2.0, "the energy drops {v:.1f} dB in the middle of the join"),
    "bulge_db": (1.5, 4.0, 1.5, "it gets {v:.1f} dB louder while both songs play"),
    "low_pile_db": (2.0, 6.0, 2.0, "two low ends pile up ({v:+.1f} dB under 150 Hz)"),
    "jump_ratio": (3.0, 8.0, 2.5, "the sound swaps abruptly instead of blending ({v:.1f}x the songs' own changes)"),
    "pulse_ratio": (0.85, 0.5, 2.0, "the groove blurs: beats flam or fight ({v:.2f} of the songs' pulse)"),
    "rub_bits": (0.05, 0.25, 2.0, "the keys rub: the notes smear while both play (+{v:.2f} bits)"),
    "gap_s": (0.25, 1.0, 2.5, "a hole: {v:.1f} s near silence"),
}


# --------------------------------------------------------------------------- one clip
def clip_bounds(overlap_start_s: float, handover_s: float) -> tuple[float, float]:
    """Where a join's clip starts and ends in the mix."""
    return overlap_start_s - PRE_S, handover_s + POST_S


def regions(n_s: float, a: float, b: float) -> tuple[tuple, tuple, tuple]:
    """(pre, join, post) spans in clip seconds; a cut's join is the 2 s around its handover."""
    if b - a < CUT_S:
        a, b = b - 1.0, b + 1.0
    return (0.0, max(0.5, a)), (a, b), (min(b, n_s - 0.5), n_s)


def _span(t: np.ndarray, v: np.ndarray, r: tuple) -> np.ndarray:
    """Values of ``v`` whose times fall in ``r``; the nearest one when none does."""
    m = (t >= r[0]) & (t <= r[1])
    return v[m] if m.any() else v[[int(np.argmin(np.abs(t - 0.5 * (r[0] + r[1]))))]]


def _cols(frames: np.ndarray, r: tuple, per_s: float) -> np.ndarray:
    """The last axis of ``frames`` (samples or spectral columns) inside span ``r``, at least one entry."""
    i0 = int(r[0] * per_s)
    return frames[..., i0:max(i0 + 1, int(r[1] * per_s))]


def _entropy(c: np.ndarray) -> float:
    p = c / (c.sum() + 1e-12)
    return float(-(p * np.log2(p + 1e-12)).sum())


def _pulse(env: np.ndarray, rate: float) -> float:
    """Peak of the normalised onset autocorrelation between 60 and 200 BPM beat lags."""
    e = env - env.mean()
    if len(e) < 8 or not e.any():
        return 0.0
    ac = np.correlate(e, e, "full")[len(e) - 1:]
    ac = ac / (ac[0] + 1e-12)
    lo, hi = int(rate * 60 / 200), min(len(ac) - 1, int(rate * 60 / 60))
    return float(ac[lo:hi + 1].max()) if hi > lo else 0.0


def loudness_path(x: np.ndarray, rate: int, pre: tuple, mid: tuple, post: tuple) -> dict:
    """Level step, dip and bulge from 1 s K-weighted loudness."""
    t, lufs = short_term_lufs(np.asarray(x, np.float64), rate, win_s=1.0, hop_s=0.1)
    before, after = np.median(_span(t, lufs, pre)), np.median(_span(t, lufs, post))
    join = _span(t, lufs, (mid[0] - 0.5, mid[1] + 0.5))
    return {"level_step_db": after - before, "dip_db": max(0.0, min(before, after) - join.min()),
            "bulge_db": max(0.0, join.max() - max(before, after))}


def low_pile(y: np.ndarray, pre: tuple, mid: tuple, post: tuple) -> float:
    """30-150 Hz level in the join over the louder solo side, dB."""
    low = band(y, SR, 30.0, 150.0)

    def level(r):
        s = _cols(low, r, SR)
        return 10 * np.log10(np.mean(s * s) + 1e-12)
    return level(mid) - max(level(pre), level(post))


def tone_jump(mel: np.ndarray, mid: tuple) -> float:
    """Biggest change of log-mel shape near the join over the median change elsewhere in the clip."""
    u = mel / (np.linalg.norm(mel, axis=0, keepdims=True) + 1e-12)
    change = np.r_[0.0, 1.0 - (u[:, 1:] * u[:, :-1]).sum(axis=0)]
    t = np.arange(mel.shape[1]) * HOP_S
    near = (t >= mid[0] - 1.0) & (t <= mid[1] + 1.0)
    usual = change[~near & (t > 0.5)]
    return float(change[near].max() / (np.median(usual) + 1e-4)) if near.any() and usual.size else 1.0


def pulse_ratio(env: np.ndarray, pre: tuple, mid: tuple, post: tuple) -> float:
    """Beat clarity in the join over the weaker solo side; a short join is read with a second either side."""
    rate = SR / ONSET_HOP

    def pulse(r):
        return _pulse(_cols(env, r, rate), rate)
    m = mid if mid[1] - mid[0] >= 3.0 else (mid[0] - 1.0, mid[1] + 1.0)
    return pulse(m) / max(1e-3, min(pulse(pre), pulse(post)))


def key_rub(chroma: np.ndarray, pre: tuple, mid: tuple, post: tuple) -> float:
    """Chroma entropy in the join over the more spread solo side, bits."""
    def spread(r):
        return _entropy(_cols(chroma, r, 1.0 / HOP_S).mean(axis=1))
    return spread(mid) - max(spread(pre), spread(post))


def longest_hole(y: np.ndarray, mid: tuple) -> float:
    """Longest run of 50 ms frames 25 dB under the clip's median, from 1 s before the join to 2 s after."""
    w = int(0.05 * SR)
    level = 10 * np.log10(np.mean(y[:len(y) // w * w].reshape(-1, w) ** 2, axis=1) + 1e-12)
    t = (np.arange(len(level)) + 0.5) * 0.05
    quiet = (level < np.median(level) - 25.0) & (t >= mid[0] - 1.0) & (t <= mid[1] + 2.0)
    run = best = 0
    for q in quiet:
        run = run + 1 if q else 0
        best = max(best, run)
    return best * 0.05


def features(x: np.ndarray, rate: int, a: float, b: float) -> dict:
    """The listener's numbers for one clip (stereo or mono); ``a``/``b``: blend start and handover, clip seconds."""
    import librosa      # deferred: only the listener's spectral features need it
    y = resample(to_mono(x), rate, SR)
    pre, mid, post = regions(len(y) / SR, a, b)
    hop = int(HOP_S * SR)
    mel = np.log(librosa.feature.melspectrogram(y=y, sr=SR, n_fft=4096, hop_length=hop, n_mels=64) + 1e-6)
    chroma = librosa.feature.chroma_stft(y=y, sr=SR, n_fft=4096, hop_length=hop)
    env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=ONSET_HOP)
    f = {**loudness_path(x, rate, pre, mid, post), "low_pile_db": low_pile(y, pre, mid, post),
         "jump_ratio": tone_jump(mel, mid), "pulse_ratio": pulse_ratio(env, pre, mid, post),
         "rub_bits": key_rub(chroma, pre, mid, post), "gap_s": longest_hole(y, mid)}
    return {k: round(float(v), 3) for k, v in f.items()}


def penalties(f: dict) -> dict:
    """feature -> (penalty points, reason), only where the ramp starts."""
    out = {}
    for k, (lo, hi, wgt, words) in PENALTIES.items():
        v = f.get(k)
        if v is None:
            continue
        x = abs(v) if k == "level_step_db" else v
        if lo > hi:             # lower is worse (pulse)
            x, lo, hi = -x, -lo, -hi
        r = ramp(x, lo, hi, 0.0, 1.0) if x > lo else 0.0
        if r > 0:
            out[k] = (round(wgt * r, 2), words.format(v=v))
    return out


def score(f: dict, model: dict | None = None) -> dict:
    """Score 0-10, the reasons in DJ words, and how the score was made."""
    pen = penalties(f)
    reasons = [w for _, (p, w) in sorted(pen.items(), key=lambda kv: -kv[1][0]) if p >= 0.3]
    if model:
        s, how = predict(model, f), f"fitted on {model['n']} owner ratings (leave-one-out MAE {model['loo_mae']:.2f} of 1-5)"
    else:
        s, how = 10.0 - sum(p for p, _ in pen.values()), "uncalibrated heuristic: first-guess limits, no owner ratings yet"
    s = float(np.clip(s, 0.0, 10.0))
    return {"score": round(s, 1), "weak": s < WEAK, "reasons": reasons or ["nothing stood out"], "method": how}


# --------------------------------------------------------------------------- the owner's ratings
def fit(rows: list[dict], alpha: float = 1.0) -> dict:
    """Ridge regression of the owner's 1-5 ratings on the features. Leave-one-out error is reported next to the
    error of always guessing the mean, so a model that learned nothing says so."""
    X = np.array([[r["features"][k] for k in FEATURES] for r in rows], float)
    y = np.array([float(r["rating"]) for r in rows])
    mu, sd = X.mean(0), X.std(0) + 1e-9

    def solve(Xs, ys):
        Z = (Xs - mu) / sd
        A = Z.T @ Z + alpha * np.eye(Z.shape[1])
        return np.linalg.solve(A, Z.T @ (ys - ys.mean())), ys.mean()
    errs, base = [], []
    for i in range(len(y)):
        m = np.arange(len(y)) != i
        w, b0 = solve(X[m], y[m])
        errs.append(abs(((X[i] - mu) / sd) @ w + b0 - y[i]))
        base.append(abs(y[m].mean() - y[i]))
    w, b0 = solve(X, y)
    return {"features": list(FEATURES), "mu": mu.tolist(), "sd": sd.tolist(), "w": w.tolist(), "b": float(b0),
            "n": len(y), "loo_mae": float(np.mean(errs)), "mean_guess_mae": float(np.mean(base)), "alpha": alpha}


def predict(model: dict, f: dict) -> float:
    """Model rating (1-5) as a 0-10 score."""
    z = (np.array([f[k] for k in model["features"]]) - np.array(model["mu"])) / np.array(model["sd"])
    r = float(np.clip(z @ np.array(model["w"]) + model["b"], 1.0, 5.0))
    return (r - 1.0) * 2.5


# --------------------------------------------------------------------------- a rendered mix
def joins_of(out_dir: str | Path) -> list[dict]:
    """Each seam of a render: blend start, handover, and the critic's own rating when critique.json has one."""
    from ..ears.common import Timeline     # deferred: keeps the clip scorer importable without a render
    out_dir = Path(out_dir)
    rep = json.loads((out_dir / "mix_report.json").read_text())
    tl = Timeline(rep, float(rep.get("duration_s") or 0.0))
    crit = {}
    cp = out_dir / "critique.json"
    if cp.exists():
        crit = {j["seam"]: j for j in (json.loads(cp.read_text()).get("transitions") or {}).get("joins", [])}
    return [{"seam": s["index"], "name": f"{s['out']} -> {s['in']}", "a": s["overlap_start_s"], "b": s["handover_s"],
             "critic": (crit.get(s["index"]) or {}).get("rating"),
             "critic_summary": (crit.get(s["index"]) or {}).get("summary")} for s in tl.seams]


def read_clip(audio, rate: int, a: float, b: float) -> tuple[np.ndarray, float, float, float]:
    """(clip, blend start, handover, clip start in the mix) from a stereo mix array or ``stream.WavFrames``."""
    c0, c1 = clip_bounds(a, b)
    c0 = max(0.0, c0)
    i0, i1 = int(c0 * rate), min(len(audio), int(c1 * rate))
    return np.asarray(audio[i0:i1], np.float32), a - c0, b - c0, c0


def write_clip(path: Path, x: np.ndarray, rate: int) -> None:
    """A clip as MP3 (192 kbit/s: plenty for judging a join by ear)."""
    with tempfile.TemporaryDirectory() as td:
        save_wav(Path(td) / "clip.wav", x, rate)
        encode_mp3(Path(td) / "clip.wav", path, "192k")


def open_mix(out_dir: Path):
    """The render's sound, stereo at its own rate: mix.wav read lazily, else mix.mp3 decoded once."""
    from ..ears import stream     # deferred: stream pulls the critic package
    if (out_dir / "mix.wav").exists():
        w = stream.WavFrames(out_dir / "mix.wav")
        return w, w.rate
    return load(out_dir / "mix.mp3", SAMPLE_RATE), SAMPLE_RATE


def listen(out_dir: str | Path, model: dict | None = None) -> dict:
    """Score every join of a render; nothing is written."""
    out_dir = Path(out_dir)
    audio, rate = open_mix(out_dir)
    rows = []
    for j in joins_of(out_dir):
        x, a, b, _ = read_clip(audio, rate, j["a"], j["b"])
        f = features(x, rate, a, b)
        rows.append({**j, "features": f, **score(f, model)})
    return {"out_dir": str(out_dir), "joins": rows, "weak": [r["seam"] for r in rows if r["weak"]],
            "calibrated": bool(model), "note": None if model else
            "Uncalibrated: no owner ratings yet. The limits are first guesses; this is not the owner's ear."}
