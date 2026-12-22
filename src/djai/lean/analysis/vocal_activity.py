"""Where one track is sung: vocal spans in seconds and bars, each with a level (``record["vocals"]``).

Method, stem path (quality "normal"): on 10 ms frames of the vocal stem (16 kHz mono, 150-5000 Hz, 40 ms
window) a frame counts as voice when it is periodic (autocorrelation peak at 80-1000 Hz), above an absolute
floor and no more than ``RANGE_DB`` below the song's loud sung level, so soft singing is not judged against a
loud threshold. Breaths and noise bleed fail the periodicity test. Bleed from another instrument is dropped
when the stem is far quieter than the other stems at that moment, or clearly quieter and of the same spectral
shape. A decaying tail far below the sound of the last ``TAIL_LOOK_S`` seconds is cut. Short gaps are bridged,
very short blips dropped.

Method, mix path (quality "lower", always "uncertain"): keep the centre of the stereo image, remove steady
tones with a long-window harmonic/percussive split, then remove drum hits with a short-window split
(two-stage HPSS), and run the same frame test on what is left; near-constant-pitch spans are dropped.

Limits: this is not a voice detector. A lead instrument with vibrato or slides, in the middle of the mix or
loud in the vocal stem, counts as singing. Whispering, rap with little pitch and heavily distorted voice can be
missed. A very soft line that starts within ``TAIL_LOOK_S`` of a much louder one can be cut as a tail. Backing
vocals and vocal chops count. Scores are heuristics, not probabilities.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy import ndimage, signal

from ..audio_io import load
from ..grid import Grid
from .schema import status_block

RATE = 16000
HOP = 160                       # 10 ms
WIN = 640                       # 40 ms
BAND_HZ = (150.0, 5000.0)
LAG_MIN, LAG_MAX = RATE // 1000, RATE // 80

ABS_FLOOR_DB = -66.0            # frames below this (dBFS, band-limited) never count
RANGE_DB = 40.0                 # how far below the loud sung level (95th percentile) singing may be
SEED_PERIOD = 0.55              # periodicity that starts a span
HOLD_PERIOD = 0.34              # periodicity that may extend one
HOLD_S = 0.12                   # how far an extension may reach from a seed frame
LEAK_HARD_DB = -27.0            # stem this far below the other stems: bleed
LEAK_SOFT_DB = -12.0            # below this and spectrally alike: bleed
LEAK_SIMILARITY = 0.80
TAIL_DB = 17.0
TAIL_LOOK_S = 1.2
BRIDGE_S = 0.35
MIN_SPAN_S = 0.18
SOFT_DB, LOUD_DB = -6.0, 4.0    # span level against the song's typical sung level
MIX_SHARE_DB = -22.0            # mix path: enhanced signal at least this close to the whole band
BAR_SLACK_S = 0.06              # a span edge this close to a bar line does not reach into the other bar
MIX_PITCH_STD_ST = 0.12         # mix path: a span with less pitch movement than this is a held tone

METHOD_STEM = ("vocal stem: periodic 150-5000 Hz frames within 40 dB of the loud sung level, bleed and tail "
               "rejection, gaps under 0.35 s bridged, blips under 0.18 s dropped")
METHOD_MIX = ("mix only: stereo centre, two-stage harmonic/percussive split, then the periodicity test; "
              "lead instruments can be mistaken for singing")


def _mono16(x: np.ndarray, rate: int) -> np.ndarray:
    y = np.asarray(x, dtype=np.float32)
    if y.ndim == 2:
        y = y.mean(axis=1)
    y = np.nan_to_num(y)
    if rate != RATE and len(y):
        g = int(np.gcd(int(rate), RATE))
        y = signal.resample_poly(y, RATE // g, int(rate) // g).astype(np.float32)
    return y


def _bandpass(y: np.ndarray) -> np.ndarray:
    if len(y) < 64:
        return y
    sos = signal.butter(4, BAND_HZ, btype="bandpass", fs=RATE, output="sos")
    return signal.sosfiltfilt(sos, y).astype(np.float32)


def _frames(y: np.ndarray, n: int) -> np.ndarray:
    """``n`` windows of ``WIN`` samples, window k centred on sample ``k*HOP + HOP/2``."""
    lead = (WIN - HOP) // 2
    padded = np.zeros((n - 1) * HOP + WIN, np.float32)
    take = min(len(y), len(padded) - lead)
    padded[lead:lead + take] = y[:take]
    return np.lib.stride_tricks.sliding_window_view(padded, WIN)[::HOP]


def _features(y: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Per frame: level (dB), periodicity 0..1, f0 (Hz, 0 = none) and the magnitude spectrum."""
    frames = _frames(y, n)
    window = np.hanning(WIN).astype(np.float32)
    nfft = 2048
    w_ac = np.fft.irfft(np.abs(np.fft.rfft(window, nfft)) ** 2)[:LAG_MAX + 2]
    w_ac /= w_ac[0]
    db = np.empty(n)
    period = np.zeros(n)
    f0 = np.zeros(n)
    mags = np.empty((n, 128), np.float32)
    for a in range(0, n, 4096):                     # chunked to bound memory
        chunk = frames[a:a + 4096]
        b = a + len(chunk)
        db[a:b] = 10 * np.log10(np.mean(chunk.astype(np.float64) ** 2, axis=1) + 1e-12)
        spec = np.fft.rfft(chunk * window, nfft, axis=1)
        power = np.abs(spec) ** 2
        mags[a:b] = np.sqrt(power[:, :1024].reshape(len(chunk), 128, 8).sum(axis=2))
        ac = np.fft.irfft(power, axis=1)[:, :LAG_MAX + 2]
        norm = ac / (ac[:, :1] + 1e-12) / w_ac
        mid = norm[:, LAG_MIN:LAG_MAX + 1]
        peak = (mid > norm[:, LAG_MIN - 1:LAG_MAX]) & (mid >= norm[:, LAG_MIN + 1:LAG_MAX + 2])
        scored = np.where(peak, mid, 0.0)
        best = scored.max(axis=1)
        # the shortest lag close to the best peak, so a sub-octave does not win
        lag = np.argmax(scored >= 0.92 * best[:, None], axis=1) + LAG_MIN
        period[a:b] = np.clip(best, 0.0, 1.0)
        f0[a:b] = np.where(best > 0, RATE / lag, 0.0)
    return db, period, f0, mags


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    edges = np.flatnonzero(np.diff(np.concatenate(([0], mask.astype(np.int8), [0]))))
    return list(zip(edges[::2].tolist(), edges[1::2].tolist()))


def _leak(db: np.ndarray, mags: np.ndarray, others: list[np.ndarray], n: int) -> np.ndarray:
    """True where the vocal stem is better explained as bleed from the other stems."""
    power = 10 ** (db / 10)
    total = np.zeros(n)
    similar = np.zeros(n)
    for stem in others:
        o_db, _, _, o_mags = _features(stem, n)
        total += 10 ** (o_db / 10)
        cos = np.sum(mags * o_mags, axis=1) / (np.linalg.norm(mags, axis=1) * np.linalg.norm(o_mags, axis=1) + 1e-9)
        similar = np.maximum(similar, np.where(o_db > ABS_FLOOR_DB, cos, 0.0))
    ratio = ndimage.median_filter(10 * np.log10((power + 1e-12) / (total + 1e-12)), 15)
    similar = ndimage.median_filter(similar, 15)
    return (ratio < LEAK_HARD_DB) | ((ratio < LEAK_SOFT_DB) & (similar > LEAK_SIMILARITY))


def _spans_from_features(db: np.ndarray, period: np.ndarray, blocked: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The sung-frame mask and the seed (clearly periodic) frames."""
    n = len(db)
    level = ndimage.median_filter(db, 3)
    period = ndimage.median_filter(period, 5)
    raw = (period >= SEED_PERIOD) & (level > ABS_FLOOR_DB) & ~blocked
    if not raw.any():
        return np.zeros(n, bool), raw
    loud = float(np.percentile(level[raw], 95))
    floor = max(ABS_FLOOR_DB, loud - RANGE_DB)
    # trailing maximum over the last TAIL_LOOK_S: what a tail is compared with
    size = int(TAIL_LOOK_S * RATE / HOP)
    recent = ndimage.maximum_filter1d(np.where(raw, level, -200.0), size, origin=(size - 1) // 2, mode="constant",
                                      cval=-200.0)
    keep = (level > floor) & (level > recent - TAIL_DB) & ~blocked
    seeds = raw & keep
    near = ndimage.binary_dilation(seeds, iterations=int(HOLD_S * RATE / HOP))
    mask = keep & near & (period >= HOLD_PERIOD)
    for a, b in _runs(~mask):                                   # bridge short gaps inside a phrase
        if a > 0 and b < n and (b - a) * HOP / RATE < BRIDGE_S:
            mask[a:b] = True
    for a, b in _runs(mask):                                    # drop blips
        if (b - a) * HOP / RATE < MIN_SPAN_S or not seeds[a:b].any():
            mask[a:b] = False
    return mask, seeds


def _istft(spec: np.ndarray, nfft: int, hop: int, n: int) -> np.ndarray:
    _, y = signal.istft(spec, fs=RATE, nperseg=nfft, noverlap=nfft - hop)
    out = np.zeros(n, np.float32)
    out[:min(n, len(y))] = y[:n]
    return out


def _stft(y: np.ndarray, nfft: int, hop: int) -> np.ndarray:
    return signal.stft(y, fs=RATE, nperseg=nfft, noverlap=nfft - hop)[2].astype(np.complex64)


def _hpss_masks(mag: np.ndarray, t_size: int, f_size: int) -> tuple[np.ndarray, np.ndarray]:
    harm = ndimage.median_filter(mag, size=(1, t_size)) ** 2
    perc = ndimage.median_filter(mag, size=(f_size, 1)) ** 2
    total = harm + perc + 1e-12
    return harm / total, perc / total


def enhance_voice(mix: np.ndarray, rate: int) -> np.ndarray:
    """Mono 16 kHz signal in which centred, pitch-moving material (usually the lead voice) stands out."""
    x = np.nan_to_num(np.asarray(mix, dtype=np.float32))
    if x.ndim == 1:
        x = x[:, None]
    left, right = _mono16(x[:, 0], rate), _mono16(x[:, -1], rate)
    n = len(left)
    mid, side = 0.5 * (left + right), 0.5 * (left - right)
    spec = _stft(mid, 4096, 1024)
    centre = np.clip(1.0 - np.abs(_stft(side, 4096, 1024)) / (np.abs(spec) + 1e-9), 0.0, 1.0)
    spec = spec * centre
    _, perc = _hpss_masks(np.abs(spec), 9, 17)          # long window: steady tones are "harmonic", drop them
    moving = _istft(spec * perc, 4096, 1024, n)
    spec = _stft(moving, 512, HOP)
    harm, _ = _hpss_masks(np.abs(spec), 17, 17)         # short window: drum hits are "percussive", drop them
    return _istft(spec * harm, 512, HOP, n)


def _bar_edges(bars, duration: float) -> np.ndarray:
    """Bar start times plus the end of the last bar; empty when there is no usable grid."""
    b = np.asarray([] if bars is None else bars, dtype=float)
    b = b[np.isfinite(b)]
    if len(b) < 2 or np.any(np.diff(b) <= 0) or b[0] >= duration:
        return np.zeros(0)
    last = min(b[-1] + float(np.median(np.diff(b))), max(duration, b[-1]))
    return np.append(b, last) if last > b[-1] else b


def _block(mask: np.ndarray, db: np.ndarray, period: np.ndarray, bars, duration: float, *, source: str,
           status: str, reason: str) -> dict:
    step = HOP / RATE
    edges = _bar_edges(bars, duration)
    typical = float(np.median(db[mask])) if mask.any() else 0.0
    spans = []
    for a, b in _runs(mask):
        start, end = round(a * step, 3), round(min(b * step, duration), 3)
        rel = float(np.percentile(db[a:b], 60)) - typical
        if len(edges) and end > edges[0] and start < edges[-1]:      # outside the grid = no bar number
            first = max(0, int(np.searchsorted(edges, start + BAR_SLACK_S, side="right")) - 1)
            first = min(first, len(edges) - 2)
            stop = max(first, min(len(edges) - 1, int(np.searchsorted(edges, end - BAR_SLACK_S, side="right"))))
        else:
            first = stop = None
        score = float(np.clip((np.median(period[a:b]) - 0.3) / 0.6, 0.0, 1.0))
        spans.append({"start_s": start, "end_s": end, "start_bar": first, "end_bar": stop,
                      "level": "soft" if rel < SOFT_DB else "loud" if rel > LOUD_DB else "normal",
                      "level_db": round(rel, 1), "score": round(score * (0.6 if source == "mix" else 1.0), 3)})
    shares = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        sung = sum(max(0.0, min(hi, s["end_s"]) - max(lo, s["start_s"])) for s in spans)
        shares.append(round(float(np.clip(sung / (hi - lo), 0.0, 1.0)), 3))
    total = sum(s["end_s"] - s["start_s"] for s in spans)
    if not len(edges):
        status, reason = "uncertain", reason + "; no beat grid, so bar numbers are not set"
    return {"status": status, "reason": reason, "source": source,
            "quality": "normal" if source == "vocal_stem" else "lower", "spans": spans, "bar_share": shares,
            "share": round(float(np.clip(total / duration, 0.0, 1.0)), 3) if duration else 0.0,
            "score_kind": "heuristic", "method": METHOD_STEM if source == "vocal_stem" else METHOD_MIX}


def detect(vocals: np.ndarray, rate: int, bars=None, other_stems=None) -> dict:
    """The vocals block from a vocal stem (mono or (frames, channels)) at ``rate``. ``bars`` are downbeat times
    in seconds; ``other_stems`` is a mapping or list of the drums/bass/other stems at the same rate."""
    y = _mono16(vocals, rate)
    n = len(y) // HOP
    if n < WIN // HOP:
        return status_block("failed", "the vocal stem is empty or too short")
    db, period, _, mags = _features(_bandpass(y), n)
    stems = list(other_stems.values()) if isinstance(other_stems, dict) else list(other_stems or [])
    blocked = np.zeros(n, bool)
    if stems:
        blocked = _leak(db, mags, [_bandpass(_mono16(s, rate)) for s in stems], n)
    mask, _ = _spans_from_features(db, period, blocked)
    reason = "read from the vocal stem" if mask.any() else "no sung material found in the vocal stem"
    if mask.any() and not stems:
        reason += " (no other stems, so bleed is checked by periodicity and level only)"
    return _block(mask, db, period, bars, len(y) / RATE, source="vocal_stem",
                  status="ok" if stems else "uncertain", reason=reason)


def detect_mix(mix: np.ndarray, rate: int, bars=None) -> dict:
    """The vocals block from the full mix: the weaker heuristic, always "uncertain"."""
    x = np.asarray(mix, dtype=np.float32)
    voice = enhance_voice(x, rate)
    n = len(voice) // HOP
    if n < WIN // HOP:
        return status_block("failed", "the audio is empty or too short")
    db, period, f0, _ = _features(_bandpass(voice), n)
    whole = _features(_bandpass(_mono16(x, rate)), n)[0]
    share = ndimage.median_filter(db - whole, 25)
    mask, seeds = _spans_from_features(db, period, share < MIX_SHARE_DB)
    for a, b in _runs(mask):
        tones = f0[a:b][seeds[a:b]]
        if len(tones) and np.std(12 * np.log2(tones / np.median(tones))) < MIX_PITCH_STD_ST:
            mask[a:b] = False
    return _block(mask, db, period, bars, len(voice) / RATE, source="mix", status="uncertain",
                  reason="no vocal stem: estimated from the full mix, check by ear")


def _stem_file(track_dir: Path, stored) -> Path | None:
    """The stored stem path, or the same file under this track folder when the folder has moved."""
    if not isinstance(stored, str) or not stored:
        return None
    path = Path(stored)
    if path.is_file():
        return path
    parts = stored.replace("\\", "/").split("/")
    if "stems" not in parts:
        return None
    moved = Path(track_dir, *parts[len(parts) - 1 - parts[::-1].index("stems"):])
    return moved if moved.is_file() else None


def _bars(analysis: dict) -> np.ndarray:
    try:
        return np.asarray(Grid.from_json(analysis["grid"]).bars, dtype=float)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        return np.zeros(0)


def build(ctx) -> dict:
    """``record["vocals"]``: from the vocal stem when it can be read, else from the mix, else not_run."""
    try:
        analysis = ctx.caches.get("analysis") or {}
        bars = _bars(analysis)
        paths = (analysis.get("stems") or {}).get("paths") or {}
        vocal = _stem_file(ctx.track_dir, paths.get("vocals"))
        if vocal is not None:
            try:
                audio = load(vocal, RATE)
                others = {}
                for name in ("drums", "bass", "other"):
                    found = _stem_file(ctx.track_dir, paths.get(name))
                    if found is not None:
                        others[name] = load(found, RATE).mean(axis=1)
                return detect(audio.mean(axis=1), RATE, bars, others)
            except Exception:                   # an unreadable stem falls back to the mix
                pass
        if ctx.audio_path is None or not Path(ctx.audio_path).is_file():
            return status_block("not_run", "no vocal stem and no audio to read")
        return detect_mix(load(ctx.audio_path, RATE), RATE, bars)
    except Exception as exc:                    # never raise; the text can quote a path, so only the type
        return status_block("failed", f"{type(exc).__name__} while looking for vocals")
