"""Sound events, sections and cut alignment: the fine layer under ``timeline`` (DJAI-311).

* ``detect_onsets``: onset times from a spectral-flux envelope, each moved to the start of its attack on a 1 ms
  envelope (so a trim made at that time does not clip the transient).
* ``describe_events``: for each onset, how far the sound rises over the background just before it, in which band, how
  loud it is, and (with the text-audio layer) a calibrated tag chosen among our event vocabulary.
* ``sections``: where the music changes character, from a novelty curve over a self-similarity matrix of band shares,
  loudness, onset rate and (when available) CLAP window embeddings.
* ``cut_alignment``: how many milliseconds early or late the sound events land against a list of cue times (DJ cue
  points, transition points, or picture cuts).

Event times are measured. Event tags are hints: the tag of one short snippet inside a dense mix is a weak signal.
"""
from __future__ import annotations

import logging

import numpy as np

from . import calib, clap, measure, semantic, vocab
from .audio import Clip
from .words import r

log = logging.getLogger(__name__)

FRAME_S = 0.005
FINE_S = 0.001
RATE48 = 48000                    # envelope frames of 5 ms and 1 ms are whole samples only at 48 kHz
SNIPPET = (-0.05, 0.75)             # seconds around an onset that are embedded for the tag
MAX_TAGGED = 40
EVENT_KEYS = ("kick", "snare", "clap", "hihat_closed", "hihat_open", "crash", "tom", "shaker", "tambourine", "cowbell",
              "bongo", "conga", "darbuka_dum", "darbuka_tak", "scratching", "scratch_baby", "scratch_chirp",
              "fader_cuts", "backspin", "tape_stop", "riser", "impact", "reverse_cymbal", "airhorn_siren",
              "loop_stutter", "dj_shout", "vocal_chops", "crowd", "horn_stab", "bells_mallets", "sub_bass",
              "vinyl_crackle")
NOVELTY_Z = 3.0
MIN_SECTION_S = 8.0
KERNEL_WINDOWS = 4

METHODS = {
    "onsets": {"method": "spectral flux of a 22.05 kHz mel spectrogram (5.8 ms hop), peaks over a moving average, then "
                         "each peak moved to the first 1 ms RMS frame within +-30 ms that reaches 25 dB below the local "
                         "maximum (and 8 dB over the quiet floor)",
               "limits": "dense mixes hide quiet hits under loud ones; two hits less than ~30 ms apart merge"},
    "rise": {"method": "peak 5 ms level in the 100 ms after the onset minus the median level of the 0.5 s before it "
                       "(leaving out the last 30 ms)", "limits": "in a loud mix almost everything rises only a few dB"},
    "event_tag": {"method": "CLAP embedding of the 0.8 s around the onset (repeated to fill the window), z among our "
                            "event vocabulary after subtracting each description's mean on reference onsets",
                  "limits": "a hint: short snippets inside dense music are tagged right far less often than isolated "
                            "one-shots; the tag is not validated on music"},
    "sections": {"method": "novelty (checkerboard kernel, 4 windows) over a cosine self-similarity matrix of 4 s windows; "
                           "a boundary is a novelty peak 3 robust deviations above the median, at least 8 s from the next",
                 "limits": "finds changes of sound, not verses and choruses; a slow build can pass as one section"},
    "cuts": {"method": "for each cue time, the nearest sound event within 250 ms; offset = event minus cue",
             "limits": "a positive offset means the sound lands after the cue; a cue with no event nearby is reported "
                       "as a miss"},
}


def env_db(x: np.ndarray, sr: int, frame_s: float) -> np.ndarray:
    n = max(1, int(round(frame_s * sr)))
    k = len(x) // n
    if k == 0:
        return np.array([-120.0])
    ms = (x[:k * n].astype(np.float64) ** 2).reshape(k, n).mean(axis=1)
    return 10 * np.log10(np.maximum(ms, 1e-12))


def detect_onsets(clip: Clip, min_gap_s: float = 0.03) -> np.ndarray:
    """Onset times in seconds, each at the start of its attack."""
    import librosa
    y = clip.at(22050)
    if len(y) < 4096:
        return np.empty(0)
    hop = 128
    env = librosa.onset.onset_strength(y=y, sr=22050, hop_length=hop, n_mels=64, fmax=11000)
    pk = librosa.util.peak_pick(env, pre_max=3, post_max=3, pre_avg=12, post_avg=12, delta=max(0.07 * float(env.max()), 1e-3),
                                wait=max(1, int(min_gap_s * 22050 / hop)))
    t = pk * hop / 22050
    fine = env_db(clip.at(RATE48), RATE48, FINE_S)
    floor = float(np.percentile(fine, 10))
    out = []
    for o in t:
        i0, i1 = max(0, int((o - 0.03) * 1000)), min(len(fine), int((o + 0.03) * 1000))
        seg = fine[i0:i1]
        if not len(seg):
            continue
        k = int(np.argmax(seg >= max(floor + 8.0, seg.max() - 25.0)))
        out.append((i0 + k) * FINE_S)
    return np.unique(np.round(np.array(out), 4)) if out else np.empty(0)


def _band_rise(clip: Clip, t: float) -> str | None:
    x = clip.mono
    sr = clip.rate
    a0, a1 = int(max(0.0, t - 0.13) * sr), int(max(0.0, t - 0.03) * sr)
    b0, b1 = int(t * sr), int(min(clip.duration, t + 0.1) * sr)
    if b1 - b0 < 256 or a1 - a0 < 256:
        return None
    n = 1 << int(np.floor(np.log2(min(b1 - b0, 4096))))
    freqs = np.fft.rfftfreq(n, 1.0 / sr)

    def power(s0, s1):
        seg = x[s0:s1]
        k = max(1, len(seg) // n)
        p = np.zeros(len(freqs))
        for i in range(k):
            f = seg[i * n:(i + 1) * n]
            if len(f) == n:
                p += np.abs(np.fft.rfft(f * np.hanning(n))) ** 2
        return p / k

    pb, pa = power(b0, b1), power(a0, a1)
    best, name = -1e9, None
    fb, fa = max(float(pb.sum()) * 1e-6, 1e-18), max(float(pa.sum()) * 1e-6, 1e-18)     # a band 60 dB down is not a rise
    for nm, lo, hi in measure.BANDS:
        m = (freqs >= lo) & (freqs < hi)
        if m.any():
            d = 10 * np.log10(max(pb[m].sum(), fb)) - 10 * np.log10(max(pa[m].sum(), fa))
            if d > best:
                best, name = d, nm
    return name


def describe_events(clip: Clip, onsets: np.ndarray | None = None, tags: bool = True, max_tagged: int = MAX_TAGGED) -> dict:
    """Events with level, rise over background, band and (optionally) a tag. Returns ``{events, unavailable}``."""
    onsets = detect_onsets(clip) if onsets is None else np.asarray(onsets, float)
    env = env_db(clip.at(RATE48), RATE48, FRAME_S)
    floor = float(np.percentile(env, 10))
    ev = []
    for t in onsets:
        i = int(t / FRAME_S)
        peak = float(env[i:i + max(2, int(0.1 / FRAME_S))].max()) if i < len(env) else floor
        pre = env[max(0, i - int(0.5 / FRAME_S)):max(0, i - int(0.03 / FRAME_S))]
        bg = float(np.median(pre)) if len(pre) else floor
        ev.append({"t": round(float(t), 3), "level_dbfs": round(peak, 1), "rise_db": round(peak - bg, 1),
                   "band": _band_rise(clip, float(t))})
    unavailable: list[dict] = []
    if tags and ev:
        ok, why = semantic.available()
        if ok:
            _tag(clip, ev, max_tagged)
        else:
            unavailable.append({"field": "event tags", "why": why})
    elif not tags:
        unavailable.append({"field": "event tags", "why": "tags were switched off"})
    return {"events": ev, "unavailable": unavailable}


def event_scores(emb: np.ndarray, cal: calib.Calibration) -> np.ndarray:
    """z of each EVENT_KEYS description for snippet embeddings (n, D), using the event bias when the fit has one."""
    idx = [vocab.KEYS.index(k) for k in EVENT_KEYS]
    bias = np.asarray(cal.meta.get("event_bias") or cal.bias)[idx]
    s = np.atleast_2d(emb) @ cal.desc[idx].T - bias[None, :]
    return (s - s.mean(axis=1, keepdims=True)) / np.maximum(s.std(axis=1, keepdims=True), 1e-9)


def _snippet_embeddings(clip: Clip, times: list[float]) -> np.ndarray:
    be = semantic.backend()
    sr = clap.RATE
    x = clip.at(sr)
    arrays = [x[max(0, int((t + SNIPPET[0]) * sr)):int((t + SNIPPET[1]) * sr)] for t in times]
    if hasattr(be, "model") and hasattr(be.model, "embed_arrays"):
        return be.model.embed_arrays(arrays)
    return np.vstack([be.embed_audio([Clip(np.stack([a, a], axis=1).astype(np.float32))]) for a in arrays])


def _tag(clip: Clip, ev: list[dict], max_tagged: int) -> None:
    cal = semantic.calibration()
    order = sorted(range(len(ev)), key=lambda i: -ev[i]["rise_db"])[:max_tagged]
    emb = _snippet_embeddings(clip, [ev[i]["t"] for i in order])
    z = event_scores(emb, cal)
    for row, i in zip(z, order):
        top = np.argsort(-row)[:2]
        ev[i]["tag"] = {"key": EVENT_KEYS[top[0]], "description": semantic.label(EVENT_KEYS[top[0]]),
                        "z": round(float(row[top[0]]), 2), "verdict": calib.verdict(float(row[top[0]]), cal),
                        "runner_up": EVENT_KEYS[top[1]]}


# ----------------------------------------------------------------------------------------------------- sections
def _features(clip: Clip, hop: float, win: float) -> tuple[np.ndarray, np.ndarray]:
    sp = measure.spectro(clip)
    masks = measure.band_masks(sp["freqs"])
    p = sp["power"].astype(np.float64)
    hs = sp["hop"] / clip.rate
    bands = np.stack([10 * np.log10(np.maximum(p[:, masks[n]].sum(axis=1), 1e-18)) for n, _, _ in measure.BANDS], axis=1)
    loud = measure.loudness_track(clip)
    onsets = detect_onsets(clip)
    starts = np.arange(0.0, max(clip.duration - win, 0.0) + 1e-6, hop)
    rows = []
    for s in starts:
        i, j = int(s / hs), max(int(s / hs) + 1, int((s + win) / hs))
        b = bands[i:j].mean(axis=0)
        lu = loud.over(s, s + win)
        d = float(((onsets >= s) & (onsets < s + win)).sum() / win)
        rows.append(np.concatenate([b - b.mean(), [lu if lu is not None else -70.0, np.log2(d + 0.1)]]))
    return starts, np.array(rows)


def novelty_curve(F: np.ndarray, kernel: int = KERNEL_WINDOWS) -> np.ndarray:
    """Checkerboard novelty over the cosine self-similarity of row-standardised features F (windows, d)."""
    Z = (F - F.mean(axis=0)) / np.maximum(F.std(axis=0), 1e-9)
    Z /= np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-9)
    S = Z @ Z.T
    n = len(S)
    nov = np.zeros(n)
    sign = np.concatenate([-np.ones(kernel), np.ones(kernel)])
    K = np.outer(sign, sign)
    for i in range(kernel, n - kernel):
        nov[i] = float((S[i - kernel:i + kernel, i - kernel:i + kernel] * K).sum())
    return nov


def sections(clip: Clip, use_clap: bool = True, window_s: float = 4.0, hop_s: float = 2.0) -> dict:
    """Sections of a clip: ``{sections, boundaries, unavailable}`` (needs about 40 s of audio)."""
    if clip.duration < 40.0:
        return {"sections": [], "boundaries": [], "unavailable": [{"field": "sections", "why": "under 40 s of audio"}]}
    starts, F = _features(clip, hop_s, window_s)
    unavailable: list[dict] = []
    if use_clap:
        ok, why = semantic.available()
        if ok:
            step = max(5.0, clip.duration / 24.0)
            spans = [(s, s + clap.WINDOW_S) for s in np.arange(0.0, clip.duration - clap.WINDOW_S + 1e-6, step)]
            E, spans = semantic.windows(clip, spans)
            mid = np.array([(a + b) / 2 for a, b in spans])
            idx = np.array([int(np.argmin(np.abs(mid - (s + window_s / 2)))) for s in starts])
            F = np.hstack([F, 4.0 * E[idx]])
        else:
            unavailable.append({"field": "section embeddings", "why": why})
    nov = novelty_curve(F)
    med = float(np.median(nov))
    mad = max(1.4826 * float(np.median(np.abs(nov - med))), 1e-9)
    z = (nov - med) / mad
    cand = [i for i in range(1, len(z) - 1) if z[i] >= NOVELTY_Z and z[i] >= z[i - 1] and z[i] >= z[i + 1]]
    picked: list[int] = []
    for i in sorted(cand, key=lambda i: -z[i]):
        if all(abs(starts[i] - starts[j]) >= MIN_SECTION_S for j in picked):
            picked.append(i)
    edges = [0.0] + sorted(float(starts[i] + window_s / 2) for i in picked) + [clip.duration]
    loud = measure.loudness_track(clip)
    secs = []
    for a, b in zip(edges[:-1], edges[1:]):
        lu = loud.over(a, b)
        secs.append({"start": round(a, 2), "end": round(b, 2), "lufs": r(lu), "length_s": round(b - a, 2)})
    return {"sections": secs, "boundaries": [{"t": round(float(starts[i] + window_s / 2), 2), "novelty_z": round(float(z[i]), 1)}
                                              for i in sorted(picked)], "unavailable": unavailable}


# ----------------------------------------------------------------------------------------------------- cuts
def cut_alignment(event_times: np.ndarray, cuts: list[float], frame_s: float = 0.04, reach_s: float = 0.25) -> dict:
    """Offset in ms of the nearest event to each cue (positive: the sound lands after the cue)."""
    ev = np.asarray(event_times, float)
    rows = []
    for c in cuts:
        if len(ev) == 0:
            rows.append({"cue": round(float(c), 3), "offset_ms": None, "lands": False})
            continue
        d = ev - c
        j = int(np.argmin(np.abs(d)))
        if abs(d[j]) > reach_s:
            rows.append({"cue": round(float(c), 3), "offset_ms": None, "lands": False})
        else:
            rows.append({"cue": round(float(c), 3), "offset_ms": round(float(d[j]) * 1000, 1), "lands": bool(abs(d[j]) <= frame_s)})
    got = [x["offset_ms"] for x in rows if x["offset_ms"] is not None]
    return {"cues": rows, "matched": len(got), "within_one_frame": int(sum(x["lands"] for x in rows)),
            "median_offset_ms": round(float(np.median(got)), 1) if got else None, "frame_ms": frame_s * 1000}
