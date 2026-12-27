"""Beat 1 ("the one") by weighted vote of independent evidence (DJAI-062).

``build_grid`` takes the bar phase from Beat This! downbeats and settles a split
half-bar vote by the kick alone (``grid.resolve_half_bar_phase``). Here every
available cue votes on which beat position of the bar is beat 1:

==============  ==========================================================  ======
evidence        per-beat value                                              weight
==============  ==========================================================  ======
downbeats       Beat This! ``final0`` downbeat on this beat (1/0)            0.30
second_tracker  a second tracker's downbeat (Beat This ``small0``), 1/0      0.15
kick            30-120 Hz rise of the drum stem at the beat (+-30 ms)        0.20
bass            spectral flux (linear, 30-300 Hz) of the bass stem           0.10
harmony         chroma change of the OTHER stem: 2 beats before vs after     0.05
vocals          sung phrase starts: vocal-stem onset after >= 0.2 s rest,   0.00
                confirmed by a Whisper word (weight = word probability)
lyric_lines     reference-lyric (LRCLIB) line onsets aligned to Whisper       0.00
                (``structure.align_lines``) and section first words
phrase          stem-level change peaks, best on an 8-bar periodic grid      0.08
novelty         section novelty of the mix (``downbeat_evidence``)           0.00
start_prior     first loud beat of the music (``downbeat_evidence``)         0.00
==============  ==========================================================  ======

Weights were checked on the 30-song playlist against the songs where Beat
This ``final0``, ``small0`` and the madmom DBN decoding agree (29 songs; not
human labels): the song-level favourite of kick agreed on 25, harmony 26,
bass 21, phrase 17 and vocal phrase starts on only 9 (chance ~7): singers
start lines on beat 2, 3 or the "and" as often as on beat 1, so vocal phrase
starts are computed and reported but get weight 0. Aligned reference-lyric
line onsets did no better (11/29; the strongest line profiles, songs 09, 16,
19, 20, sit one beat before or after the one: pickups), so ``lyric_lines``
also has weight 0. Audio cues alone (no tracker) agreed on 27/29.

For every evidence ``e`` the beats are cut into bars in the beat-index frame
(beats ``m*bpb .. m*bpb+bpb-1``) and each bar's values are normalised to a
distribution over the ``bpb`` positions; their mean is the profile ``P_e``.

* ``u_e = (P_e - 1/bpb) / (max P_e - 1/bpb)`` -- shape, 1 at the evidence's
  favourite position, negative where it is below uniform,
* ``k_e`` = consistency: share of bars whose own favourite is that position,
  rescaled so chance (1/bpb) is 0 and every bar agreeing is 1 (needs >= 4 bars
  with signal, scaled down below that).

Score ``S[p] = sum_e w_e k_e u_e[p] / sum_e w_e`` over the evidence present;
the phase is ``argmax S``; ``margin = S[best] - S[second]`` (0..1). The margin
is a heuristic agreement score, not a probability.
``certainty_of`` turns margin and tracker agreement into a certainty and a
"certain"/"uncertain" verdict; ``runner_up`` is the second-best beat. The phrase evidence is not
per bar: it scores each phase by the stem-change peaks that land on its
beat-1 positions of the best 8-bar phrase grid (strength = relative gap to the
runner-up).

The same vote is repeated on windows of ``section_bars`` bars; a window whose
own winner differs from the song's with a clear margin is a suspected phase
shift (an inserted/dropped beat, or a section the evidence counts differently).

Limits: no labelled downbeats exist for the 30-song playlist. Weights were
first set by musical reasoning, then harmony was lowered and second_tracker
raised on public hand-labelled and synthetic data
(docs/analysis/measurements/beat-grid.md), which is not commercial DJ music. Kick evidence separates beats 1/3 from 2/4 but not 1 from 3 in
four-on-the-floor or kick-on-1-and-3 patterns; bass, harmony, vocals and
phrase cues carry that decision. Vocal line starts include pickups (a line
starting on the "and" of 4 is rounded to the nearer beat).
"""
from __future__ import annotations

from math import gcd

import numpy as np
from scipy.signal import resample_poly

from .lyrics import drop_hallucinations

WEIGHTS = {"downbeats": 0.30, "second_tracker": 0.15, "kick": 0.20, "bass": 0.10,
           "harmony": 0.05, "vocals": 0.0, "lyric_lines": 0.0, "phrase": 0.08,
           # analysis/downbeat_evidence.py: reported but not counted; what they would add is in
           # docs/analysis/measurements/beat-grid.md
           "novelty": 0.0, "start_prior": 0.0}
LOW_MARGIN = 0.12          # margin below this is flagged (heuristic, see report)
CERTAIN_MARGIN = 0.4       # margin that gives certainty 1.0
MIN_CERTAINTY = 0.5        # below this the verdict is "uncertain" (tuning half: see beat-grid.md)
TRACKER_DISAGREE = 0.4     # certainty factor when a tracker's favourite beat is not the voted one
LOW_RATE = 11025


# --- feature extraction -------------------------------------------------------------

def _mono_low(x: np.ndarray, rate: int, target: int = LOW_RATE) -> tuple[np.ndarray, int]:
    x = x.mean(axis=1) if x.ndim == 2 else x
    x = np.asarray(x, np.float32)
    if rate % target == 0 and rate != target:
        return resample_poly(x, 1, rate // target).astype(np.float32), target
    return x, rate


def band_onset(x: np.ndarray, rate: int, times: np.ndarray, lo: float, hi: float, *,
               mode: str = "band", window_s: float = 0.03, n_fft_s: float = 0.046,
               hop_s: float = 0.005) -> np.ndarray:
    """Onset strength in ``lo..hi`` Hz at each of ``times`` (largest value
    within +-``window_s``). ``mode="band"``: rise of the summed band magnitude
    (a kick: grows with how hard it hits); ``mode="flux"``: sum of per-bin
    magnitude rises (a new bass note also shows when the level stays equal)."""
    y, sr = _mono_low(x, rate)
    n_fft = 1 << int(np.ceil(np.log2(n_fft_s * sr)))
    hop = max(1, int(round(hop_s * sr)))
    times = np.asarray(times, float)
    if len(y) < n_fft + hop:
        return np.zeros(len(times))
    nfr = 1 + (len(y) - n_fft) // hop
    f = np.fft.rfftfreq(n_fft, 1 / sr)
    sel = (f >= lo) & (f < hi)
    win = np.hanning(n_fft).astype(np.float32)
    env = np.zeros(nfr)
    prev = None
    for a in range(0, nfr, 4096):
        fr = np.arange(a, min(nfr, a + 4096))
        idx = np.arange(n_fft)[None, :] + hop * fr[:, None]
        mag = np.abs(np.fft.rfft(y[idx] * win, axis=1))[:, sel]
        if mode == "band":
            env[fr] = mag.sum(axis=1)
        else:
            if prev is None:
                prev = mag[:1]
            d = np.diff(np.concatenate((prev, mag)), axis=0)
            env[fr] = np.maximum(d, 0).sum(axis=1)
            prev = mag[-1:]
    onset = np.maximum(np.diff(env, prepend=env[:1]), 0) if mode == "band" else env
    centers = (np.arange(nfr) * hop + n_fft / 2) / sr
    w = max(1, int(round(window_s / hop_s)))
    c = np.searchsorted(centers, times)
    out = np.zeros(len(times))
    for i, ci in enumerate(c):
        a, b = max(0, ci - w), min(nfr, ci + w + 1)
        out[i] = onset[a:b].max() if b > a else 0.0
    return out


def chroma_change(x: np.ndarray, rate: int, beats: np.ndarray, span: int = 2) -> np.ndarray:
    """Harmonic change at every beat: cosine distance between the mean chroma of
    the ``span`` beats before and the ``span`` beats after it (chroma_stft at
    22.05 kHz, hop 512). Silence gives 0."""
    import librosa     # deferred: librosa is heavy, only this path needs it

    y = x.mean(axis=1) if x.ndim == 2 else x
    y = np.asarray(y, np.float32)
    sr = 22050
    if rate != sr:
        g = gcd(rate, sr)
        y = resample_poly(y, sr // g, rate // g).astype(np.float32)
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512)) ** 2
    C = librosa.feature.chroma_stft(S=S, sr=sr, norm=None)
    energy = S.sum(axis=0)
    del S
    t = librosa.frames_to_time(np.arange(C.shape[1]), sr=sr, hop_length=512)
    beats = np.asarray(beats, float)
    edges = np.searchsorted(t, np.append(beats, beats[-1] + np.median(np.diff(beats))))
    seg = np.zeros((len(beats), 12))
    loud = np.zeros(len(beats))
    for j in range(len(beats)):
        a, b = edges[j], max(edges[j] + 1, edges[j + 1])
        seg[j] = C[:, a:b].mean(axis=1) if b <= C.shape[1] and b > a else 0.0
        loud[j] = energy[a:b].mean() if b <= len(energy) and b > a else 0.0
    gate = loud > 1e-3 * (np.percentile(loud, 95) + 1e-12)
    nov = np.zeros(len(beats))
    for j in range(span, len(beats) - span):
        if not (gate[j - span:j].all() and gate[j:j + span].all()):
            continue
        a, b = seg[j - span:j].mean(0), seg[j:j + span].mean(0)
        nov[j] = 1 - float(a @ b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12)
    return nov


def line_starts(words: list[dict], min_gap_s: float = 0.6, min_p: float = 0.3,
                max_word_s: float = 3.0) -> tuple[np.ndarray, np.ndarray]:
    """Start times (and ASR probabilities) of sung lines: the first word, and
    every word starting >= ``min_gap_s`` after the previous word ended.
    Caption artefacts, low-probability and over-long words are skipped."""
    ws = [w for w in drop_hallucinations(words or [])
          if w.get("p", 1.0) >= min_p and 0 <= w["end"] - w["start"] <= max_word_s]
    ws.sort(key=lambda w: w["start"])
    t, p, last_end = [], [], -1e9
    for w in ws:
        if w["start"] - last_end >= min_gap_s:
            t.append(float(w["start"]))
            p.append(float(w.get("p", 1.0)))
        last_end = max(last_end, float(w["end"]))
    return np.asarray(t), np.asarray(p)


def vocal_phrase_starts(vocals: np.ndarray, rate: int, words: list[dict] | None = None, *,
                        rest_s: float = 0.2, floor_db: float = 15.0, min_p: float = 0.3,
                        word_window: tuple[float, float] = (-1.0, 1.0)) -> tuple[np.ndarray, np.ndarray]:
    """Sung phrase starts: vocal-stem onsets (20 ms RMS above the 95th
    percentile - ``floor_db``) after >= ``rest_s`` of rest. Whisper's word
    times are contiguous (each word ends where the next starts), so pauses
    are taken from the stem; ASR words confirm that a phrase is sung text,
    not a breath or bleed: with ``words`` given, only onsets with a word
    starting within ``word_window`` s are kept, weighted by its probability."""
    y, sr = _mono_low(vocals, rate)
    hop = int(0.01 * sr)
    win = 2 * hop
    n = (len(y) - win) // hop
    if n <= 0:
        return np.zeros(0), np.zeros(0)
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    db = 10 * np.log10(np.mean(y[idx].astype(np.float64) ** 2, axis=1) + 1e-12)
    act = db > max(np.percentile(db, 95) - floor_db, -50.0)
    need = int(round(rest_s / 0.01))
    t, w = [], []
    ws = None
    if words:
        ws = [x for x in drop_hallucinations(words) if x.get("p", 1.0) >= min_p]
        ws_t = np.array([x["start"] for x in ws]) if ws else np.zeros(0)
        ws_p = np.array([x.get("p", 1.0) for x in ws]) if ws else np.zeros(0)
    rest = need
    for i in range(n):
        if act[i]:
            if rest >= need:
                ti = (i * hop + win / 2) / sr
                if ws is None:
                    t.append(ti); w.append(0.5)
                else:
                    sel = (ws_t >= ti + word_window[0]) & (ws_t <= ti + word_window[1])
                    if sel.any():
                        t.append(ti); w.append(float(ws_p[sel].max()))
            rest = 0
        else:
            rest += 1
    return np.asarray(t), np.asarray(w)


def events_on_beats(beats: np.ndarray, times: np.ndarray, weights: np.ndarray | None = None,
                    tol: float = 0.25) -> np.ndarray:
    """Per-beat sum of event weights whose nearest beat is within ``tol`` beat."""
    beats = np.asarray(beats, float)
    out = np.zeros(len(beats))
    times = np.asarray(times, float)
    if not len(times) or len(beats) < 2:
        return out
    w = np.ones(len(times)) if weights is None else np.asarray(weights, float)
    per = np.gradient(beats)
    i = np.clip(np.searchsorted(beats, times), 1, len(beats) - 1)
    j = np.where(np.abs(times - beats[i - 1]) <= np.abs(beats[i] - times), i - 1, i)
    ok = np.abs(times - beats[j]) <= tol * per[j]
    np.add.at(out, j[ok], w[ok])
    return out


def beat_levels_db(x: np.ndarray, rate: int, beats: np.ndarray) -> np.ndarray:
    """Mean-square level (dB) of every beat interval."""
    y = x.mean(axis=1) if x.ndim == 2 else x
    beats = np.asarray(beats, float)
    ends = np.append(beats[1:], beats[-1] + np.median(np.diff(beats)))
    out = np.full(len(beats), -100.0)
    for j, (a, b) in enumerate(zip(beats, ends)):
        seg = np.asarray(y[int(a * rate):int(b * rate)], np.float64)
        if len(seg):
            out[j] = 10 * np.log10(np.mean(seg ** 2) + 1e-10)
    return out


def section_change(levels: dict, bpb: int) -> np.ndarray:
    """Per-beat stem-level change: sum over stems of |mean dB of the next bar -
    mean dB of the previous bar| (each stem floored at -60 dB, capped at 12 dB),
    kept only at local maxima within +-half a bar that exceed the 75th
    percentile -- entries/exits of instruments, which a DJ hears on beat 1."""
    n = len(next(iter(levels.values())))
    nov = np.zeros(n)
    for db in levels.values():
        db = np.maximum(np.asarray(db, float), -60.0)
        c = np.concatenate(([0.0], np.cumsum(db)))
        for j in range(bpb, n - bpb):
            a = (c[j] - c[j - bpb]) / bpb
            b = (c[j + bpb] - c[j]) / bpb
            nov[j] += min(abs(b - a), 12.0)
    thr = np.percentile(nov[nov > 0], 75) if (nov > 0).any() else 0.0
    h = max(1, bpb // 2)
    peak = np.zeros(n)
    for j in range(n):
        lo, hi = max(0, j - h), min(n, j + h + 1)
        if nov[j] > thr and nov[j] >= nov[lo:hi].max():
            peak[j] = nov[j]
    return peak


# --- voting -------------------------------------------------------------------------

def position_profile(v: np.ndarray, bpb: int, lo: int = 0, hi: int | None = None) -> dict:
    """Mean per-bar distribution of ``v`` over the bar positions (beat index mod
    ``bpb``), consistency of the per-bar favourite, shape ``u`` and strength ``k``."""
    v = np.asarray(v, float)
    hi = len(v) if hi is None else hi
    m0 = -(-lo // bpb)                       # first full bar in the frame
    rows = []
    for m in range(m0, hi // bpb):
        seg = v[m * bpb:(m + 1) * bpb]
        s = seg.sum()
        if len(seg) == bpb and s > 1e-12:
            rows.append(seg / s)
    if not rows:
        return {"P": [1.0 / bpb] * bpb, "u": [0.0] * bpb, "k": 0.0, "bars": 0, "best": None}
    R = np.array(rows)
    P = R.mean(axis=0)
    best = int(np.argmax(P))
    top = P.max() - 1.0 / bpb
    u = (P - 1.0 / bpb) / top if top > 1e-9 else np.zeros(bpb)
    # a bar whose maximum is shared (two downbeats predicted in one bar) counts
    # 1/ties for each tied position, so ties do not favour the lowest index
    tops = R >= R.max(axis=1, keepdims=True) - 1e-9
    cons = float(np.mean(tops[:, best] / tops.sum(axis=1)))
    k = max(0.0, (cons - 1.0 / bpb) / (1 - 1.0 / bpb)) * min(1.0, len(rows) / 4)
    return {"P": P.round(4).tolist(), "u": u.round(4).tolist(), "k": round(k, 4),
            "bars": len(rows), "best": best, "consistency": round(cons, 3)}


def phrase_profile(peaks: np.ndarray, bpb: int, lo: int = 0, hi: int | None = None,
                   period_bars: int = 8) -> dict:
    """Score each phase by the stem-change peaks on its beat 1 of the best
    ``period_bars``-periodic phrase grid (summed peak strength)."""
    peaks = np.asarray(peaks, float)
    hi = len(peaks) if hi is None else hi
    j = np.arange(lo, hi)
    score = np.zeros(bpb)
    offs = np.zeros(bpb, np.int64)
    period = bpb * period_bars
    for p in range(bpb):
        best = -1.0
        for q in range(period_bars):
            sel = (j % period) == (p + q * bpb) % period
            s = float(peaks[j[sel]].sum())
            if s > best:
                best, offs[p] = s, q
        score[p] = best
    if score.max() <= 0:
        return {"P": [1.0 / bpb] * bpb, "u": [0.0] * bpb, "k": 0.0, "bars": 0, "best": None}
    P = score / score.sum()
    order = np.argsort(score)[::-1]
    best = int(order[0])
    top = P.max() - 1.0 / bpb
    u = (P - 1.0 / bpb) / top if top > 1e-9 else np.zeros(bpb)
    k = float(np.clip(2 * (score[order[0]] - score[order[1]]) / score[order[0]], 0, 1))
    n_peaks = int((peaks[lo:hi] > 0).sum())
    k *= min(1.0, n_peaks / 6)
    return {"P": P.round(4).tolist(), "u": u.round(4).tolist(), "k": round(k, 4),
            "bars": n_peaks, "best": best, "phrase_bar_offset": int(offs[best])}


def certainty_of(margin: float, agree: dict) -> tuple[float, str]:
    """``(certainty, verdict)`` for a vote: certainty = min(1, margin / ``CERTAIN_MARGIN``), times
    ``TRACKER_DISAGREE`` when either beat tracker's downbeat favourite differs from the voted beat. Verdict
    ``"uncertain"`` below ``MIN_CERTAINTY``, else ``"certain"``. A heuristic ranking, not a probability:
    "certain" answers can still be wrong (error rates in docs/analysis/measurements/beat-grid.md)."""
    certainty = min(1.0, max(0.0, margin) / CERTAIN_MARGIN)
    if any(agree.get(e) is False for e in ("downbeats", "second_tracker")):
        certainty *= TRACKER_DISAGREE
    certainty = round(certainty, 3)
    return certainty, "certain" if certainty >= MIN_CERTAINTY else "uncertain"


def combine(profiles: dict, bpb: int, weights: dict = WEIGHTS) -> dict:
    """Weighted vote over the evidence profiles (see module doc)."""
    present = {e: p for e, p in profiles.items() if p is not None and e in weights}
    wsum = sum(weights[e] for e in present) or 1.0
    S = np.zeros(bpb)
    for e, p in present.items():
        S += weights[e] * p["k"] * np.asarray(p["u"], float)
    S /= wsum
    order = np.argsort(S)[::-1]
    best = int(order[0])
    margin = float(S[order[0]] - S[order[1]]) if bpb > 1 else 1.0
    half = None
    if bpb % 2 == 0:
        half = float(S[best] - S[(best + bpb // 2) % bpb])
    agree = {e: (p["best"] == best if p["best"] is not None and p["k"] > 0 else None)
             for e, p in present.items()}
    certainty, verdict = certainty_of(margin, agree)
    return {"phase": best, "margin": round(margin, 4), "certainty": certainty, "verdict": verdict,
            "half_bar_margin": round(half, 4) if half is not None else None,
            "scores": S.round(4).tolist(), "runner_up": int(order[1]) if bpb > 1 else None,
            "agree": agree}


def beat_evidence(beats: np.ndarray, bpb: int, rate: int, *, downbeats=None, alt_downbeats=None,
                  drums=None, bass=None, other=None, vocals=None, words=None, stems=None,
                  lyric_lines=None) -> dict:
    """Per-beat evidence arrays (only for the inputs given)."""
    beats = np.asarray(beats, float)
    ev: dict = {}
    if downbeats is not None and len(downbeats):
        ev["downbeats"] = events_on_beats(beats, downbeats)
    if alt_downbeats is not None and len(alt_downbeats):
        ev["second_tracker"] = events_on_beats(beats, alt_downbeats)
    if drums is not None:
        ev["kick"] = band_onset(drums, rate, beats, 30, 120, mode="band")
    if bass is not None:
        ev["bass"] = band_onset(bass, rate, beats, 30, 300, mode="flux")
    if other is not None:
        ev["harmony"] = chroma_change(other, rate, beats)
    if vocals is not None:
        t, p = vocal_phrase_starts(vocals, rate, words)
    elif words:
        t, p = line_starts(words)
    else:
        t = np.zeros(0)
    if len(t) >= 4:
        ev["vocals"] = events_on_beats(beats, t, p, tol=0.35)
    if lyric_lines is not None and len(lyric_lines) >= 4:
        ev["lyric_lines"] = events_on_beats(beats, np.asarray(lyric_lines, float), tol=0.35)
    if stems:
        levels = {k: beat_levels_db(v, rate, beats) for k, v in stems.items()}
        ev["phrase"] = section_change(levels, bpb)
    return ev


def vote_phase(evidence: dict, bpb: int, *, section_bars: int = 16, weights: dict = WEIGHTS,
               low_margin: float = LOW_MARGIN, extra_profiles: dict | None = None) -> dict:
    """Song-level and per-section phase votes from ``beat_evidence`` arrays. ``extra_profiles`` are ready-made
    evidence profiles (``{"P","u","k","bars","best"}``, e.g. ``downbeat_evidence``) for the song-level vote only; a
    profile whose weight is 0 is reported in ``agree`` and changes nothing."""
    n = len(next(iter(evidence.values()))) if evidence else 0

    def profiles(lo, hi):
        out = {}
        for e, v in evidence.items():
            out[e] = phrase_profile(v, bpb, lo, hi) if e == "phrase" else position_profile(v, bpb, lo, hi)
        return out

    glob = profiles(0, n)
    glob.update({e: p for e, p in (extra_profiles or {}).items() if p is not None})
    res = combine(glob, bpb, weights)
    res["evidence"] = {e: {k: p[k] for k in ("P", "k", "best", "bars") if k in p} |
                       ({"phrase_bar_offset": p["phrase_bar_offset"]} if "phrase_bar_offset" in p else {})
                       for e, p in glob.items()}
    res["low_margin"] = bool(res["margin"] < low_margin)
    sections = []
    step = section_bars * bpb
    for lo in range(0, n, step):
        hi = min(n, lo + step)
        if hi - lo < 4 * bpb:
            break
        c = combine(profiles(lo, hi), bpb, weights)
        sections.append({"start_beat": lo, "end_beat": hi, "phase": c["phase"], "margin": c["margin"],
                         "differs": c["phase"] != res["phase"],
                         "low_margin": bool(c["margin"] < low_margin)})
    res["sections"] = sections
    res["shift_suspects"] = [s for s in sections if s["differs"] and s["margin"] >= low_margin]
    res["weights"] = {e: weights[e] for e in (*evidence, *(extra_profiles or {})) if e in weights}
    res["method"] = ("weighted vote: sum_e w_e * consistency_e * shape_e[phase]; margin = best - "
                     "second score (heuristic, not a probability)")
    return res


def decide_phase(beats: np.ndarray, bpb: int, rate: int, **inputs) -> dict:
    """``beat_evidence`` + ``vote_phase`` in one call; ``inputs`` are the keyword
    arguments of ``beat_evidence`` plus ``section_bars``/``weights``/``low_margin``."""
    opts = {k: inputs.pop(k) for k in ("section_bars", "weights", "low_margin") if k in inputs}
    extra = {k: inputs.pop(k) for k in ("novelty", "start_prior") if k in inputs}
    if extra:
        opts["extra_profiles"] = extra
    ev = beat_evidence(beats, bpb, rate, **inputs)
    if not ev:
        return {"phase": 0, "margin": 0.0, "low_margin": True, "certainty": 0.0, "verdict": "uncertain",
                "runner_up": None, "sections": [], "evidence": {},
                "shift_suspects": [], "method": "no evidence"}
    out = vote_phase(ev, bpb, **opts)
    out["_arrays"] = ev
    return out
