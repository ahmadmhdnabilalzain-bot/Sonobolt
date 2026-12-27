"""Fitted key estimator behind `setplan.estimate_key` (ledger DJAI-491).

Steps: long-window STFT; a median-filter harmonic mask that removes drum hits; interpolated spectral peaks,
whitened by the local spectral level; one tuning offset for the whole piece, removed before folding to pitch
classes; per-block chroma, bass chroma and triad votes, weighted by how tonal each block is; and a linear
score for the 24 keys whose weights are shared by all twelve tonics. The weights (`key_weights.py`) were
fitted on the tuning half of openly licensed labelled audio (docs/analysis/measurements/key.md).

The scores and every number derived from them are heuristics, not probabilities.
"""

from __future__ import annotations

import numpy as np

SR = 22050
N_FFT = 16384
HOP = 4096
FMIN, FMAX = 40.0, 3500.0
BASS_BELOW_MIDI = 48.0  # peaks below C3 form the bass chroma
BASS_IN_SUM = 0.6  # bass weight in the combined chroma and the triad votes
PEAK_FLOOR = 0.02  # a peak counts above this share of its frame's strongest bin
ENV_BINS = 101  # whitening: local mean over about 135 Hz
MASK_WIDTH = 9  # median filters of the harmonic mask (frames / bins)
BLOCK = 4                       # frames per block, about 0.74 s
VOTE_SHARPNESS = 12.0           # soft triad vote per block
MIN_TUNING_STRENGTH = 0.15

MAJOR_SCALE = (0, 2, 4, 5, 7, 9, 11)
MINOR_SCALE = (0, 2, 3, 5, 7, 8, 10)


def spectral_peaks(y: np.ndarray) -> dict:
    """Peaks of a mono 22.05 kHz signal: frame index, unrounded MIDI pitch, magnitude, local spectral level."""
    from scipy.ndimage import median_filter, uniform_filter1d

    y = np.asarray(y, np.float32)
    if len(y) < N_FFT:
        y = np.pad(y, (0, N_FFT - len(y)))
    n = 1 + (len(y) - N_FFT + HOP - 1) // HOP
    y = np.pad(y, (0, max(0, (n - 1) * HOP + N_FFT - len(y))))
    top = int(FMAX * N_FFT / SR) + 2
    window = np.hanning(N_FFT).astype(np.float32)
    mag = np.empty((top, n), np.float32)
    for i in range(n):
        mag[:, i] = np.abs(np.fft.rfft(y[i * HOP : i * HOP + N_FFT] * window))[:top]
    harmonic = median_filter(mag, size=(1, MASK_WIDTH), mode="nearest")
    percussive = median_filter(mag, size=(MASK_WIDTH, 1), mode="nearest")
    env = uniform_filter1d(mag, ENV_BINS, axis=0, mode="nearest")
    lo, hi = max(2, int(FMIN * N_FFT / SR)), top - 2
    c = mag[lo:hi]
    is_peak = (
        (c > mag[lo - 1 : hi - 1])
        & (c >= mag[lo + 1 : hi + 1])
        & (c > 1e-4)
        & (c > PEAK_FLOOR * mag.max(axis=0, keepdims=True))
        & (harmonic[lo:hi] >= percussive[lo:hi])
    )
    k, f = np.nonzero(is_peak)
    k = k + lo
    la, lc, lb = (np.log(mag[k + d, f] + 1e-12) for d in (-1, 0, 1))
    denom = la - 2 * lc + lb
    off = np.divide(
        0.5 * (la - lb), denom, out=np.zeros_like(lc), where=np.abs(denom) > 1e-9
    )
    freq = (k + np.clip(off, -0.5, 0.5)) * (SR / N_FFT)
    return {
        "frame": f.astype(np.int32),
        "midi": (69.0 + 12.0 * np.log2(freq / 440.0)).astype(np.float32),
        "mag": mag[k, f],
        "env": env[k, f],
        "frames": int(n),
    }


def tuning_of(midi: np.ndarray, weight: np.ndarray) -> tuple[float, float]:
    """(offset in semitones within +-0.5, strength 0-1) against A440: weighted circular mean."""
    total = float(weight.sum()) if len(midi) else 0.0
    if total <= 0:
        return 0.0, 0.0
    z = (weight * np.exp(2j * np.pi * (midi - np.round(midi)))).sum() / total
    return float(np.angle(z) / (2 * np.pi)), float(abs(z))


def blocks_of(peaks: dict) -> dict:
    """Per-block chroma and bass chroma (blocks, 12), block weights, tuning and the share of off-grid pitch."""
    frame, midi, mag, env = (
        peaks["frame"],
        peaks["midi"].astype(float),
        peaks["mag"],
        peaks["env"],
    )
    n_blocks = max(1, int(np.ceil(peaks["frames"] / BLOCK)))
    weight = np.sqrt(mag.astype(float)) * np.clip(mag / (env + 1e-12), 0.0, 8.0)
    offset, strength = tuning_of(midi, weight)
    if strength < MIN_TUNING_STRENGTH:
        offset = 0.0
    m = midi - offset
    near = np.round(m)
    dev = np.abs(m - near)
    off_grid = (
        float(weight[dev > 0.3].sum() / weight.sum())
        if len(m) and weight.sum() > 0
        else 0.0
    )
    v = weight * np.cos(np.pi * (m - near)) ** 2
    pc = near.astype(int) % 12
    blk = frame // BLOCK
    low = m < BASS_BELOW_MIDI
    def fold(mask: np.ndarray) -> np.ndarray:
        # astype: bincount of nothing comes back as integers
        return np.bincount(blk[mask] * 12 + pc[mask], v[mask], n_blocks * 12).astype(float).reshape(n_blocks, 12)

    chroma, bass = fold(~low), fold(low)
    quarters = np.bincount(np.round(2.0 * m).astype(int) % 24, weight, 24).astype(float)
    both = chroma + bass
    level = both.sum(axis=1)
    p = both / np.where(level > 0, level, 1.0)[:, None]
    entropy = -(p * np.log(np.where(p > 0, p, 1.0))).sum(axis=1) / np.log(12)
    tonal = np.where(level > 0, np.clip(1.0 - entropy, 0.0, 1.0), 0.0)
    ref = np.percentile(level[level > 0], 90) if np.any(level > 0) else 1.0
    w = tonal * np.clip(level / ref, 0.0, 1.0) ** 0.5
    return {
        "chroma": chroma,
        "bass": bass,
        "weight": w,
        "tuning_cents": 100.0 * offset,
        "tuning_strength": strength,
        "off_grid": off_grid, "quarters": quarters,
    }


def _unit_rows(a: np.ndarray) -> np.ndarray:
    s = a.max(axis=1, keepdims=True)
    return np.divide(a, s, out=np.zeros_like(a), where=s > 0)


_TRIADS = np.array(
    [
        np.roll(np.isin(np.arange(12), shape), root)
        for shape in ((0, 4, 7), (0, 3, 7))
        for root in range(12)
    ],
    float,
) / np.sqrt(3.0)


def pool(blocks: dict, lo: int = 0, hi: int | None = None) -> dict | None:
    """Summary of blocks [lo, hi): chroma, bass, triad votes (24) and first/last chord, or None if no pitch."""
    chroma, bass, w = (
        blocks["chroma"][lo:hi],
        blocks["bass"][lo:hi],
        blocks["weight"][lo:hi],
    )
    if w.sum() <= 0:
        return None
    c, b = _unit_rows(chroma), _unit_rows(bass)
    mean_c = (w[:, None] * c).sum(0) / w.sum()
    mean_b = (w[:, None] * b).sum(0) / w.sum()
    full = c + BASS_IN_SUM * b
    norm = np.linalg.norm(full, axis=1, keepdims=True)
    sim = np.divide(full, norm, out=np.zeros_like(full), where=norm > 0) @ _TRIADS.T
    vote = np.exp(VOTE_SHARPNESS * sim)
    vote /= vote.sum(axis=1, keepdims=True)
    chords = (w[:, None] * vote).sum(0) / w.sum()
    on = np.flatnonzero(w > 0.25 * w.max())
    edge_n = max(1, min(4, len(on) // 4))
    edges = 0.5 * (vote[on[:edge_n]].mean(0) + vote[on[-edge_n:]].mean(0))
    return {"chroma": mean_c, "bass": mean_b, "chords": chords, "edges": edges}


def design(summary: dict) -> np.ndarray:
    """(12, 72) matrix: row t is the summary seen with tonic t at index 0."""
    main, bass, chords, edges = (
        summary[k] for k in ("chroma", "bass", "chords", "edges")
    )

    def centred(v):
        v = v - v.mean()
        n = np.linalg.norm(v)
        return v / n if n > 0 else v

    # the bass enters through the combined chroma: as a vector of its own it scored worse on the tuning half
    main, full = centred(np.sqrt(main)), centred(main + BASS_IN_SUM * bass)
    rows = []
    for t in range(12):
        rows.append(
            np.concatenate(
                [np.roll(main, -t), np.roll(full, -t)]
                + [
                    np.roll(part, -t)
                    for v in (chords, edges)
                    for part in (v[:12], v[12:])
                ]
            )
        )
    return np.array(rows)


def key_scores(summary: dict, weights: np.ndarray | None = None) -> np.ndarray:
    """(2, 12) scores: row 0 major, row 1 minor. `weights` is (2, 73): 72 features and a bias."""
    if weights is None:
        from .key_weights import WEIGHTS as weights
    x = design(summary)
    return weights[:, :72] @ x.T + weights[:, 72:73]


def softmax(scores: np.ndarray) -> np.ndarray:
    e = np.exp(scores - scores.max())
    return e / e.sum()


# ---------------------------------------------------------------- is it major or minor at all?
MIN_SCALE_FIT = 0.72  # share of chroma on the scale of the chosen mode (chosen, see the measurement note)
MIN_THIRD_SHARE = 0.60  # the chosen third against the other third
MAX_NEUTRAL_SHARE = 0.45  # pitch half-way between the two semitone forms of a degree (quarter tones)
_NEUTRAL = (3, 7, 17, 21)  # quarter-tone steps above the tonic: neutral second, third, sixth, seventh


def neutral_share(blocks: dict, tonic: int) -> float:
    """How much of a second, third, sixth or seventh sits between the semitones (the largest of the four)."""
    q = blocks.get("quarters")
    if q is None or q.sum() <= 0:
        return 0.0
    q = np.roll(q, -2 * tonic)
    mean = q.sum() / 24.0
    shares = [q[n] / (q[n - 1] + q[n] + q[n + 1]) for n in _NEUTRAL
              if q[n] > 0.5 * mean]  # an interval that is hardly played says nothing
    return float(max(shares, default=0.0))


def mode_evidence(summary: dict, blocks: dict, tonic: int, mode: str) -> dict:
    """Does the material behave like the named major or minor scale? `certain` is False when it does not."""
    c = np.roll(summary["chroma"] + 0.5 * summary["bass"], -tonic)
    c = np.clip(c - c.min(), 0.0, None)
    total = float(c.sum()) or 1.0
    scale = MAJOR_SCALE if mode == "major" else MINOR_SCALE + (11,)
    fit = float(c[list(scale)].sum() / total)
    own, other = (4, 3) if mode == "major" else (3, 4)
    third = float(c[own] / (c[own] + c[other])) if c[own] + c[other] > 0 else 0.0
    neutral = neutral_share(blocks, tonic)
    reasons = []
    if fit < MIN_SCALE_FIT:
        reasons.append("notes outside the scale")
    if third < MIN_THIRD_SHARE:
        reasons.append("third unclear or absent")
    if c[1] > 2.0 * c[2] and c[1] > 0.5 * max(c[own], c[other]):
        reasons.append("flat second in place of the second")
    if neutral > MAX_NEUTRAL_SHARE:
        reasons.append("pitches between semitones")
    return {"certain": not reasons, "reasons": reasons, "scale_fit": round(fit, 3),
            "third_share": round(third, 3), "neutral_share": round(neutral, 3)}


# ---------------------------------------------------------------- key changes
TRACK_WINDOW_S = 12.0
TRACK_HOP_S = 2.0
TRACK_SWITCH_COST = (
    12.0  # cost of changing key, in score units summed over windows (tuned)
)
TRACK_MIN_S = 12.0


def key_track(
    blocks: dict,
    weights: np.ndarray | None = None,
    switch_cost: float = TRACK_SWITCH_COST,
    window_s: float = TRACK_WINDOW_S,
    min_s: float = TRACK_MIN_S,
) -> list[dict]:
    """Key segments [{start_s, end_s, tonic, mode}] by a Viterbi pass over sliding windows."""
    block_s = BLOCK * HOP / SR
    n = len(blocks["weight"])
    half = max(1, int(round(window_s / block_s / 2)))
    step = max(1, int(round(TRACK_HOP_S / block_s)))
    centres = list(range(0, n, step))
    emit = np.zeros((len(centres), 24))
    for i, c in enumerate(centres):
        s = pool(blocks, max(0, c - half), c + half)
        if s is not None:
            emit[i] = np.log(softmax(key_scores(s, weights)).ravel() + 1e-6)
    score, back = emit[0].copy(), np.zeros((len(centres), 24), int)
    for i in range(1, len(centres)):
        best = int(score.argmax())
        stay = score >= score[best] - switch_cost
        back[i] = np.where(stay, np.arange(24), best)
        score = np.where(stay, score, score[best] - switch_cost) + emit[i]
    path = [int(score.argmax())]
    for i in range(len(centres) - 1, 0, -1):
        path.append(int(back[i][path[-1]]))
    path.reverse()
    runs = []
    for i, state in enumerate(path):
        t = max(0.0, (centres[i] - step / 2) * block_s)
        if not runs or runs[-1][0] != state:
            runs.append([state, t])
    end = n * block_s
    spans = [
        [s, a, (runs[i + 1][1] if i + 1 < len(runs) else end)]
        for i, (s, a) in enumerate(runs)
    ]
    merged: list[list] = []
    for s, a, b in spans:
        if merged and (b - a < min_s or merged[-1][0] == s):
            merged[-1][2] = b
        else:
            merged.append([s, a, b])
    if len(merged) > 1 and merged[0][2] - merged[0][1] < min_s:
        merged[1][1] = merged[0][1]
        merged.pop(0)
    return [
        {
            "start_s": round(a, 2),
            "end_s": round(b, 2),
            "tonic": int(s % 12),
            "mode": "major" if s < 12 else "minor",
        }
        for s, a, b in merged
    ]
