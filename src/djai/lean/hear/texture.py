"""Four readings that ``realness`` was missing: room tail, noise texture, pitch wobble and codec / bit-depth traces.

Plain DSP on a ``Clip``. Each function returns raw numbers (or ``None`` per field when the clip gives nothing to read);
``realness`` decides what they mean. All are best-effort on full mixes, where drums, bass and vocals mask each other.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt, stft

from .audio import Clip


# ------------------------------------------------------------------------------------------------ room tail
def reverb_tail(clip: Clip) -> dict:
    """What the level does 100-400 ms after a hit that is followed by a gap (``None`` when no such hit exists).

    ``tail_db``: median over isolated hits of (mean level 150-400 ms after the peak) minus the peak, in dB. A room or
    reverb leaves a slowly falling tail (about -10 to -25 dB); a gated or dry synthetic hit falls to nothing (below
    -40) and a sustained note stays near 0. ``gated_share``: share of those hits whose level 300 ms later is more
    than 45 dB under the peak. ``n``: how many hits were usable.
    """
    x = clip.mono.astype(np.float64)
    hop = int(0.005 * clip.rate)
    win = 2 * hop
    k = (len(x) - win) // hop
    if k < 100:
        return {"tail_db": None, "gated_share": None, "n": 0}
    idx = np.arange(win)[None, :] + hop * np.arange(k)[:, None]
    env = 10 * np.log10(np.mean(x[idx] ** 2, axis=1) + 1e-14)
    top = env.max()
    hits = []
    last = -1000
    for i in range(6, k - 90):
        if env[i] < top - 30 or env[i] < env[i - 1] or env[i] < env[i + 1]:
            continue
        if env[i] - env[i - 6:i - 1].min() < 8.0 or i - last < 20:
            continue                                 # not a sharp rise, or a re-trigger inside 100 ms
        hits.append(i)
        last = i
    tails, gated = [], []
    for a, b in zip(hits, hits[1:] + [k]):
        if (b - a) * 0.005 < 0.6:
            continue                                 # the next hit comes before the tail could be read
        peak = env[a]
        tails.append(env[a + 30:a + 80].mean() - peak)
        gated.append(float(env[a + 60] < peak - 45))
    if len(tails) < 3:
        return {"tail_db": None, "gated_share": None, "n": len(tails)}
    return {"tail_db": float(np.median(tails)), "gated_share": float(np.mean(gated)), "n": len(tails)}


# --------------------------------------------------------------------------------------------- noise texture
def noise_texture(clip: Clip) -> dict:
    """Texture of the quietest passages (lowest quarter of 50 ms frames that are not exact zeros).

    ``kurtosis``: excess kurtosis of the 2-10 kHz band in those frames (Gaussian noise is 0; rendered noise is close
    to it, a room is usually a little impulsive). ``slope_db_oct``: spectral tilt of those frames from 200 Hz to
    10 kHz in dB per octave (analogue and room noise tilt down; white rendered noise is flat, a dry render has no
    noise to tilt). In dense music the quietest quarter is still music, not a floor; ``floor_dbfs`` says how quiet it was.
    """
    x = clip.mono.astype(np.float64)
    n = int(0.05 * clip.rate)
    k = len(x) // n
    if k < 20:
        return {"kurtosis": None, "slope_db_oct": None, "floor_dbfs": None}
    fr = x[:k * n].reshape(k, n)
    lv = 10 * np.log10(np.mean(fr ** 2, axis=1) + 1e-18)
    live = lv > -120.0                                  # drop exact digital silence
    if live.sum() < 12:
        return {"kurtosis": None, "slope_db_oct": None, "floor_dbfs": None}
    cut = np.percentile(lv[live], 25)
    quiet = fr[live & (lv <= cut)]
    floor = float(np.median(10 * np.log10(np.mean(quiet ** 2, axis=1) + 1e-18)))
    sos = butter(4, [2000, 10000], btype="band", fs=clip.rate, output="sos")
    band = sosfilt(sos, quiet.reshape(-1))
    band = band[500:]
    s2 = band.var()
    kurt = float(np.mean((band - band.mean()) ** 4) / (s2 ** 2) - 3.0) if s2 > 1e-24 else None
    f, _, z = stft(quiet.reshape(-1), clip.rate, nperseg=2048, noverlap=0)
    ps = np.mean(np.abs(z) ** 2, axis=1)
    sel = (f >= 200) & (f <= 10000)
    slope = None
    if ps[sel].max() > 1e-20:
        lf = np.log2(f[sel])
        slope = float(np.polyfit(lf, 10 * np.log10(ps[sel] + 1e-30), 1)[0])
    return {"kurtosis": kurt, "slope_db_oct": slope, "floor_dbfs": floor}


# ----------------------------------------------------------------------------------------------- pitch wobble
def pitch_wobble(clip: Clip) -> dict:
    """Cents of wobble in held tones.

    The strongest spectral peak between 80 and 2000 Hz is tracked (4096-point frames at 22.05 kHz, hop 46 ms, parabolic
    interpolation). A run of 8 or more frames (0.37 s) that stays within 40 cents of its start is a held tone; its
    standard deviation around a straight line is the wobble. ``wobble_cents``: median over runs. Played and sung
    notes wobble by a few to tens of cents; a synthesiser oscillator holds within a fraction of a cent. ``None`` when
    fewer than 3 held tones are found.
    """
    y = clip.at(22050).astype(np.float64)
    nfft, hop = 4096, 1024
    if len(y) < nfft * 3:
        return {"wobble_cents": None, "runs": 0}
    w = np.hanning(nfft)
    k = (len(y) - nfft) // hop
    idx = np.arange(nfft)[None, :] + hop * np.arange(k)[:, None]
    mag = np.abs(np.fft.rfft(y[idx] * w, axis=1))
    f = np.fft.rfftfreq(nfft, 1 / 22050)
    sel = np.where((f >= 80) & (f <= 2000))[0]
    sub = mag[:, sel]
    p = sub.argmax(axis=1)
    i = sel[np.clip(p, 1, len(sel) - 2)]
    a, b, c = (np.log(mag[np.arange(k), i + o] + 1e-12) for o in (-1, 0, 1))
    delta = 0.5 * (a - c) / (a - 2 * b + c - 1e-12)
    freq = (i + np.clip(delta, -0.5, 0.5)) * 22050 / nfft
    ok = sub.max(axis=1) > mag.max() * 0.02
    cents = 1200 * np.log2(freq / 440.0)
    runs = []
    s = 0
    while s < k:
        if not ok[s]:
            s += 1
            continue
        e = s + 1
        while e < k and ok[e] and abs(cents[e] - cents[s]) < 40:
            e += 1
        if e - s >= 8:
            t = np.arange(e - s)
            seg = cents[s:e]
            resid = seg - np.polyval(np.polyfit(t, seg, 1), t)
            runs.append(float(resid.std()))
        s = e
    if len(runs) < 3:
        return {"wobble_cents": None, "runs": len(runs)}
    return {"wobble_cents": float(np.median(runs)), "runs": len(runs)}


# ------------------------------------------------------------------------------------- codec and bit-depth traces
def codec_traces(clip: Clip) -> dict:
    """Delivery-chain traces. These say how a file was stored, not who made the music.

    ``cutoff_hz``: frequency of a lowpass cliff above 10 kHz (a drop of 25 dB or more within 600 Hz in the long-term
    spectrum), as MP3/AAC encoders leave; ``None`` when there is none. ``grid_16bit``: share of non-zero samples that
    sit exactly on the 16-bit grid (about 1.0 for a decoded 16-bit file at 44.1 kHz that was not processed after
    decoding, about 0 for a lossy decode or a float render), ``None`` below 1000 non-zero samples.
    """
    x = clip.mono.astype(np.float64)
    f, _, z = stft(x, clip.rate, nperseg=4096, noverlap=2048)
    ps = 10 * np.log10(np.mean(np.abs(z) ** 2, axis=1) + 1e-30)
    cutoff = None
    hi = np.where((f >= 10000) & (f <= 21000))[0]
    if len(hi) > 8:
        step = int(round(600 / (f[1] - f[0])))
        sm = np.convolve(ps, np.ones(5) / 5, mode="same")
        best = 0.0
        for j in hi:
            if j + step >= len(ps):
                break
            d = sm[j] - sm[j + step]
            if d > 25 and d > best:
                best, cutoff = d, float(f[j])
    st = clip.stereo.astype(np.float64).reshape(-1) * 32768.0
    nz = st[np.abs(st) > 1e-9]
    grid = None
    if len(nz) >= 1000:
        grid = float(np.mean(np.abs(nz - np.round(nz)) < 1e-3))
    return {"cutoff_hz": cutoff, "grid_16bit": grid}
