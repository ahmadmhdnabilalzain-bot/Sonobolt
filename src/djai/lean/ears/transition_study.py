"""Bar-by-bar measurement of how a recorded DJ set moves between songs.

Offline study tool behind ``docs/TRANSITION-STUDY.md``. Signals only: nothing here
stores audio or words beyond the caller's temp folder, and nothing calls the network.

Methods and limits:

* ``novelty``: Foote-style before/after distance on log-mel and chroma. Finds a change
  of material; a section change inside one song looks the same.
* ``song_presence``: how much of each song's distinctive spectrum (log-frequency bins
  loudest in that song compared to the other) is still in a bar: 1 at its own level, 0 at
  the other song's. Levels add, so two songs can both score high, which a dictionary split
  could not show (NMF was tried and rejected against our own per-deck truth: 0-13 dB
  between songs). Needs song regions either side of the seam; song sections that change
  inside those regions read as presence changes. Heuristic, not a probability.
* ``sweep_velocity``: frame-to-frame shift of a log-frequency spectrum. A record moved
  by hand shifts every partial together, which sung notes and drums do not.
* Every label strength is a rule margin, not a probability.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import stft

RATE = 22050
BANDS = {"low": (20.0, 180.0), "mid": (180.0, 3000.0), "high": (3000.0, 11000.0)}
PRESENT = 0.35           # presence above this counts as "playing"; set against our own per-deck truth

# Scratch detector (validated in tests on a warped sample against plain music).
SWEEP_MIN_ST_S = 80.0    # Hansen et al.: about 21 semitones per 93 ms tone, sung slides sit lower
SWEEP_MIN_CORR = 0.55
SWEEP_LAG_S = 0.01
SWEEP_MIN_GAIN = 0.1     # the shift must beat standing still by this much
SCRATCH_MIN_STROKES = 4  # strokes within SCRATCH_WINDOW_S make a scratch passage
SCRATCH_WINDOW_S = 1.5
BRAKE_MIN_S = 0.3        # coherent downward pitch this long = spin-back or brake
LOOP_MIN_NCC = 0.9       # waveform match between consecutive repeats
LOOP_MIN_REPEATS = 3
CUT_MAX_ZONE_BARS = 3    # known-truth cuts read as a zone of 2-3 bars, 8-bar blends as 6-8
CUT_MAX_BEATS = 1.2      # change this short at most = a cut (see cut_sharpness)
FILTER_MIN_DB = 15.0     # steady high/low balance move that counts as a filter


def db(p, floor: float = 1e-10):
    return 10.0 * np.log10(np.maximum(p, floor))


def novelty(feat: np.ndarray, half: int) -> np.ndarray:
    """Distance between the mean of ``half`` frames before and after each frame."""
    n = len(feat)
    c = np.vstack((np.zeros((1, feat.shape[1])), np.cumsum(feat, axis=0)))
    out = np.zeros(n)
    idx = np.arange(half, n - half)
    if len(idx):
        before = (c[idx] - c[idx - half]) / half
        after = (c[idx + half] - c[idx]) / half
        out[idx] = np.sqrt(((after - before) ** 2).mean(axis=1))
    return out


def pick_peaks(curve: np.ndarray, min_sep: int, min_height: float) -> np.ndarray:
    """Strongest-first peak picking with a minimum separation."""
    order = np.argsort(curve)[::-1]
    taken = np.zeros(len(curve), bool)
    keep = []
    for i in order:
        if curve[i] < min_height:
            break
        if not taken[i]:
            keep.append(i)
            taken[max(0, i - min_sep):i + min_sep + 1] = True
    return np.array(sorted(keep), int)


def mel_power(x: np.ndarray, rate: int = RATE, n_fft: int = 2048, hop: int = 512, bands: int = 64,
              fmin: float = 30.0, fmax: float = 11000.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(frames x bands power, frame times, band centres)."""
    import librosa  # deferred: librosa is heavy and only this path needs it
    S = np.abs(librosa.stft(x.astype(np.float32), n_fft=n_fft, hop_length=hop, center=True)) ** 2
    fb = librosa.filters.mel(sr=rate, n_fft=n_fft, n_mels=bands, fmin=fmin, fmax=fmax)
    centres = librosa.mel_frequencies(bands + 2, fmin=fmin, fmax=fmax)[1:-1]
    return (fb @ S).T, np.arange(S.shape[1]) * hop / rate, centres


def logfreq_power(x: np.ndarray, rate: int = RATE, fmin: float = 40.0, fmax: float = 8000.0, per_oct: int = 36,
                  n_fft: int = 4096, hop: int = 512) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(frames x bins power, frame times, bin frequencies), fine enough to separate notes."""
    import librosa  # deferred: librosa is heavy and only this path needs it
    S = np.abs(librosa.stft(x.astype(np.float32), n_fft=n_fft, hop_length=hop)) ** 2
    f = librosa.fft_frequencies(sr=rate, n_fft=n_fft)
    n = int(np.log2(fmax / fmin) * per_oct)
    edges = fmin * 2 ** (np.arange(n + 1) / per_oct)
    idx = np.clip(np.searchsorted(f, edges), 0, len(f) - 1)
    out = np.stack([S[idx[j]:max(idx[j] + 1, idx[j + 1])].sum(0) for j in range(n)], axis=1)
    return out, np.arange(out.shape[0]) * hop / rate, edges[:-1]


def song_presence(level_db: np.ndarray, region_a: np.ndarray, region_b: np.ndarray, share: float = 0.2,
                  min_bins: int = 8) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Per-row presence of songs A and B from rows x bins dB, with the dB that tell them apart."""
    a, b = np.median(level_db[region_a], axis=0), np.median(level_db[region_b], axis=0)
    d = a - b
    n = max(min_bins, int(share * len(d)))
    ia, ib = np.argsort(d)[::-1][:n], np.argsort(d)[:n]
    pa = np.clip((level_db[:, ia] - b[ia]) / (a[ia] - b[ia] + 1e-9), -0.5, 1.5).mean(axis=1)
    pb = np.clip((level_db[:, ib] - a[ib]) / (b[ib] - a[ib] + 1e-9), -0.5, 1.5).mean(axis=1)
    return pa, pb, float(d[ia].mean()), float(-d[ib].mean())


def transition_zone(pa: np.ndarray, pb: np.ndarray, centre: int, margin: float = 0.5) -> tuple[int, int]:
    """Bars around ``centre`` where neither song leads by ``margin``: (first, last + 1).

    An empty zone means the lead flips between two bars, a cut. A quiet bed under a full
    song and a crossfade through the middle both stay inside the zone.
    """
    lead = pb - pa
    n = len(lead)
    a = centre
    while a - 1 >= 0 and not (lead[a - 1] <= -margin):
        a -= 1
    b = centre
    while b < n and not (lead[b] >= margin):
        b += 1
    if a < n and centre < n and lead[centre] >= margin:
        # centre already belongs to B: walk back to the last bar A led
        return a, centre
    return a, b


def vocal_tail(env_db: np.ndarray, top_db: float, hop_s: float, beat_s: float) -> dict | None:
    """How the outgoing vocal dies after the cut, from its stem, where no new vocal follows.

    ``env_db`` starts at the cut. None when the stem never falls 30 dB (another vocal took
    over, so this seam cannot say). Repeats at a beat fraction call the tail an echo.
    """
    below = np.where(env_db < top_db - 30.0)[0]
    if not len(below):
        return None
    n = int(below[0])
    where, top = None, 0.0
    if n >= 8:
        q = env_db[:n] - np.linspace(env_db[0], env_db[n - 1], n)
        if q.std() > 0.5:
            ac = np.correlate(q, q, mode="full")[n - 1:]
            ac = ac / (ac[0] + 1e-9)
            for frac in (0.25, 0.5, 0.75, 1.0):
                j = int(round(frac * beat_s / hop_s))
                if 2 <= j < n and ac[j] > top:
                    top, where = float(ac[j]), frac
    echo = top >= 0.35
    return {"tail_beats": n * hop_s / beat_s, "echo": echo, "echo_beats": where if echo else None}


def bar_edges(beats: np.ndarray, down: np.ndarray, t: float, before: int = 16, after: int = 16) -> np.ndarray:
    """Bar boundaries around ``t``: tracked downbeats, four beats where the tracker has none."""
    if len(beats) < 8:
        raise ValueError("too few beats")
    period = float(np.median(np.diff(beats[max(0, np.searchsorted(beats, t) - 16):np.searchsorted(beats, t) + 16])))
    bar = 4 * period
    use = down if len(down) >= 4 else beats[::4]
    k = int(np.argmin(np.abs(use - t)))
    edges = [float(use[k])]
    for j in range(k + 1, len(use)):
        if len(edges) > after:
            break
        gap = use[j] - edges[-1]
        if 0.6 * bar <= gap <= 1.5 * bar:
            edges.append(float(use[j]))
    while len(edges) <= after:
        edges.append(edges[-1] + bar)
    head = []
    last = edges[0]
    for j in range(k - 1, -1, -1):
        if len(head) >= before:
            break
        gap = last - use[j]
        if 0.6 * bar <= gap <= 1.5 * bar:
            head.append(float(use[j]))
            last = float(use[j])
    while len(head) < before:
        last -= bar
        head.append(last)
    return np.array(head[::-1] + edges)


def bar_sum(p: np.ndarray, times: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Mean of ``p`` in each bar; NaN where a bar has no frames."""
    out = np.full(len(edges) - 1, np.nan)
    i = np.searchsorted(times, edges)
    for b in range(len(out)):
        if i[b + 1] > i[b]:
            out[b] = float(p[i[b]:i[b + 1]].mean())
    return out


def cut_sharpness(V_db: np.ndarray, times: np.ndarray, t: float, beat_s: float, search_s: float,
                  direction: np.ndarray | None = None) -> dict:
    """Where the sound changes most near ``t`` and how long that change takes.

    Compares the beat before and the beat after each moment, which cancels the kick and
    snare. With ``direction`` (song B's spectrum minus song A's) only change towards B
    counts, so a section change inside a song does not win. A hard cut is a triangle about
    0.6 beat wide at 70 % of its peak; a fade is a plateau about as long as the fade.
    """
    dt = float(times[1] - times[0])
    w = max(1, int(round(beat_s / dt)))
    c = np.vstack((np.zeros((1, V_db.shape[1])), np.cumsum(V_db, axis=0)))
    idx = np.arange(w, len(V_db) - w)
    if not len(idx):
        return {"cut_s": t, "width_beats": None, "step_db": None}
    step = ((c[idx + w] - c[idx]) - (c[idx] - c[idx - w])) / w
    if direction is None:
        d = np.sqrt((step ** 2).mean(axis=1))
    else:
        d = step @ (direction / (np.linalg.norm(direction) + 1e-9)) / np.sqrt(V_db.shape[1])
    near = np.abs(times[idx] - t) <= search_s
    if not near.any():
        return {"cut_s": t, "width_beats": None, "step_db": None}
    k = int(np.where(near)[0][np.argmax(d[near])])
    top = d[k]
    a = k
    while a > 0 and d[a - 1] >= 0.7 * top:
        a -= 1
    b = k
    while b + 1 < len(d) and d[b + 1] >= 0.7 * top:
        b += 1
    return {"cut_s": float(times[idx[k]]), "width_beats": float((b - a + 1) * dt / beat_s), "step_db": float(top)}


def filter_sweep(high_db: np.ndarray, low_db: np.ndarray, min_db: float = FILTER_MIN_DB) -> dict:
    """Largest steady move of the high band against the low band, per half bar or bar.

    Lowpass closing: high falls against low. Highpass opening: low falls against high. Music
    steps; a filter moves the balance in one direction across several steps.
    """
    balance = high_db - low_db
    best = {"filter_db": 0.0, "filter_steps": 0, "filter_kind": None}
    n = len(balance)
    for L in (2, 3, 4, 6, 8, 12, 16):
        for i in range(n - L):
            piece = balance[i:i + L + 1]
            if not np.isfinite(piece).all():
                continue
            d = float(piece[-1] - piece[0]); steps = np.diff(piece)
            steady = (steps <= 1.0).all() if d < 0 else (steps >= -1.0).all()
            if abs(d) >= min_db and steady and abs(d) > best["filter_db"]:
                best = {"filter_db": abs(d), "filter_steps": L, "filter_kind": "lowpass" if d < 0 else "highpass"}
    return best


def sweep_velocity(x: np.ndarray, rate: int = RATE, fmin: float = 800.0, fmax: float = 10000.0,
                   per_oct: int = 24, hop_s: float = 0.005, n_fft: int = 256, lag_s: float = SWEEP_LAG_S,
                   min_gain: float = SWEEP_MIN_GAIN) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(semitones per second, match, times): the shift that best maps each frame to the next.

    ``match`` is the correlation at that shift less the correlation with no shift, floored at
    zero when no shift beats standing still. A short window keeps a 200 semitones/s stroke from smearing.
    """
    hop = int(hop_s * rate)
    freqs, times, Z = stft(x, fs=rate, nperseg=n_fft, noverlap=n_fft - hop, boundary=None, padded=False)
    S = np.log1p(np.abs(Z) * 50.0)
    n_bins = int(np.log2(fmax / fmin) * per_oct)
    grid = fmin * 2 ** (np.arange(n_bins) / per_oct)
    idx = np.clip(np.searchsorted(freqs, grid), 1, len(freqs) - 1)
    w = (grid - freqs[idx - 1]) / (freqs[idx] - freqs[idx - 1])
    L = S[idx - 1] * (1 - w[:, None]) + S[idx] * w[:, None]
    L -= L.mean(axis=0, keepdims=True)
    lag = max(1, int(round(lag_s / hop_s)))
    max_shift = per_oct // 2
    A, B = L[:, :-lag], L[:, lag:]
    norm = np.sqrt((A * A).sum(axis=0) * (B * B).sum(axis=0)) + 1e-9
    corr = np.stack([(A[max(0, -s):n_bins - max(0, s)] * B[max(0, s):n_bins - max(0, -s)]).sum(axis=0) / norm
                     for s in range(-max_shift, max_shift + 1)], axis=0)
    best = corr.argmax(axis=0)
    match = corr[best, np.arange(corr.shape[1])]
    match = np.where(match - corr[max_shift] >= min_gain, match, 0.0)
    st_per_s = (best - max_shift) * (12.0 / per_oct) / lag_s
    return st_per_s, match, times[:len(st_per_s)]


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    d = np.diff(np.concatenate(([0], mask.astype(int), [0])))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def scratch_events(x: np.ndarray, rate: int = RATE) -> dict:
    """Strokes (fast coherent pitch sweeps), scratch passages, and sustained falls (brakes)."""
    v, m, t = sweep_velocity(x, rate)
    if not len(v):
        return {"strokes": [], "passages": [], "brakes": []}
    hop = int(0.005 * rate)
    n = len(x) // hop
    p = (x[:n * hop].reshape(n, hop) ** 2).mean(axis=1)
    p = np.interp(t, (np.arange(n) + 0.5) * hop / rate, p)
    loud = p > 10 ** (-40 / 10) * max(float(np.percentile(p, 99)), 1e-12)
    fast = (np.abs(v) >= SWEEP_MIN_ST_S) & (m >= SWEEP_MIN_CORR) & loud
    strokes = []
    for i, j in _runs(fast):
        if j - i >= 3:
            part = v[i:j]
            strokes.append({"t": float(t[i]), "dur": float(t[j - 1] - t[i]), "sign": int(np.sign(np.median(part))),
                            "st_per_s": float(np.median(np.abs(part)))})
    passages = []
    k = 0
    while k < len(strokes):
        e = k
        while e + 1 < len(strokes) and strokes[e + 1]["t"] - strokes[e]["t"] <= SCRATCH_WINDOW_S / 2:
            e += 1
        group = strokes[k:e + 1]
        signs = [s["sign"] for s in group]
        if len(group) >= SCRATCH_MIN_STROKES and len(set(signs)) == 2:
            start, end = group[0]["t"], group[-1]["t"] + group[-1]["dur"]
            flips = sum(a != b for a, b in zip(signs, signs[1:])) / max(1, len(signs) - 1)
            passages.append({"start": start, "end": end, "strokes": len(group),
                             "rate_per_s": len(group) / max(end - start, 0.1), "flip_ratio": float(flips),
                             "up_share": float(np.mean(np.array(signs) > 0)),
                             "gate_db": _gate_depth(x, rate, start, end),
                             "median_st_per_s": float(np.median([s["st_per_s"] for s in group]))})
        k = e + 1
    # A hand or motor slowing the record falls slowly, so measure over a longer lag
    vb, mb, tb = sweep_velocity(x, rate, fmin=300.0, fmax=6000.0, hop_s=0.01, n_fft=1024, lag_s=0.04, min_gain=0.05)
    fall = (vb <= -12.5) & (mb >= SWEEP_MIN_CORR)
    closed = np.convolve(fall.astype(float), np.ones(5), mode="same") >= 3   # bridge 20 ms gaps
    brakes = [{"t": float(tb[i]), "dur": float(tb[j - 1] - tb[i])} for i, j in _runs(closed)
              if tb[j - 1] - tb[i] >= BRAKE_MIN_S]
    return {"strokes": strokes, "passages": passages, "brakes": brakes}


def _gate_depth(x: np.ndarray, rate: int, start: float, end: float) -> float:
    """p95 minus p10 of the 5 ms level: how hard a crossfader cuts the passage."""
    seg = x[int(start * rate):int(end * rate)]
    w = max(1, int(0.005 * rate))
    if len(seg) < 4 * w:
        return 0.0
    p = np.array([np.mean(seg[i:i + w] ** 2) for i in range(0, len(seg) - w, w)])
    return float(db(np.percentile(p, 95)) - db(np.percentile(p, 10)))


def scratch_style(p: dict) -> str:
    """Coarse name for a passage. Low strength by construction: audio only, no fader data."""
    if p["gate_db"] >= 25 and p["rate_per_s"] >= 8:
        return "transformer_or_flare_like"
    if p["gate_db"] >= 18 and abs(p["up_share"] - 0.5) >= 0.2:
        return "chirp_like"
    if p["flip_ratio"] >= 0.6:
        return "baby_like"
    return "other_scratch"


def loop_repeats(x: np.ndarray, rate: int, beat_s: float,
                 beats: tuple[float, ...] = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)) -> list[dict]:
    """Runs of near-identical consecutive waveform segments at beat-related lengths."""
    found = []
    for nb in beats:
        lag = int(round(nb * beat_s * rate))
        if lag < 256 or 2 * lag > len(x):
            continue
        ncc = []
        for i in range(0, len(x) - 2 * lag, lag):
            a, b = x[i:i + lag], x[i + lag:i + 2 * lag]
            spec = np.fft.irfft(np.fft.rfft(a, 2 * lag) * np.conj(np.fft.rfft(b, 2 * lag)))
            # the true loop length can sit a few ms off the tracked beat
            w = min(int(0.006 * rate), lag // 4)
            near = np.concatenate((spec[:w + 1], spec[-w:]))
            ncc.append(float(near.max()) / (np.sqrt(np.sum(a * a) * np.sum(b * b)) + 1e-9))
        good = np.array(ncc) >= LOOP_MIN_NCC
        for i, j in _runs(good):
            if j - i >= LOOP_MIN_REPEATS - 1:
                found.append({"beats": nb, "repeats": int(j - i + 1), "start_s": i * lag / rate,
                              "end_s": (j + 1) * lag / rate, "ncc": float(np.mean(ncc[i:j]))})
    return found


def classify(f: dict) -> list[dict]:
    """Technique labels from the measures, strongest first. Strength is a rule margin, not a probability."""
    out = []
    ov, w = f.get("overlap_bars") or 0, f.get("cut_width_beats")
    bass = f.get("bass") or {}

    def add(name, strength):
        out.append({"technique": name, "strength": round(float(np.clip(strength, 0.05, 1.0)), 2)})

    if f.get("brake"):
        add("brake_or_spinback", 0.6)
    if f.get("scratch_at_seam"):
        add("scratch_transition", 0.4 + 0.1 * min(4, f["scratch_at_seam"]))
    if f.get("loop_before_exit"):
        add("loop_and_exit", 0.5 if f.get("loop_with_vocal") else 0.3)
    if f.get("echo_out"):
        add("echo_out", 0.5)
    elif (f.get("vocal_tail_beats") or 0) >= 1:
        add("vocal_tail", 0.4)
    if f.get("filter_db", 0) >= FILTER_MIN_DB:
        add("filter_fade", 0.3 + 0.02 * min(15, f["filter_db"] - FILTER_MIN_DB))
    if f.get("acapella_over"):
        add("acapella_over_instrumental", 0.35)
    if ov <= CUT_MAX_ZONE_BARS and w is not None and w <= CUT_MAX_BEATS:
        if f.get("kick_gap_bars", 0) >= 1 and f.get("entry_vs_peak_db", -99) >= -3:
            add("drop_swap", 0.6)
        add("quick_cut", 0.9 - 0.3 * w)
    elif ov >= 8:
        add("long_blend", 0.5 + 0.03 * min(ov, 16))
    elif ov > CUT_MAX_ZONE_BARS:
        add("short_blend", 0.5)
    elif w is not None:
        add("short_blend", 0.3)
    if bass.get("swap") and ov >= 4:
        add("bass_swap", 0.4 + 0.1 * bass["swap"])
    return sorted(out, key=lambda r: -r["strength"]) or [{"technique": "unclassified", "strength": 0.05}]


def aggregate_ranges(values, digits: int = 2) -> dict | None:
    """Only n and quartiles leave the study: nothing here can rebuild a set."""
    v = np.array([x for x in values if x is not None and np.isfinite(x)], float)
    if not len(v):
        return None
    q = np.percentile(v, [10, 25, 50, 75, 90])
    return {"n": int(len(v)), "p10": round(q[0], digits), "p25": round(q[1], digits), "median": round(q[2], digits),
            "p75": round(q[3], digits), "p90": round(q[4], digits)}
