"""The cleanest instrumental for a stretch of a song, from the mix and its separated stems.

``clean_instrumental(mix, stems, rate, a, b, bar=None) -> dict(audio, source, report)``; ``residue_db`` scores windows;
``cancel_leak`` takes out what is still left.

Where the vocal stem is silent the raw mix is used: it has no separation artefacts. Elsewhere drums+bass+other is
attenuated (never boosted) by a soft time-frequency gain: the vocal stem predicts where residue is likely, and other
repeats of the same bar (found at the bar period, aligned on the waveform) say how loud the instruments really are.
Drums are protected on their attacks. The stems are first brought to the mix's level (``stem_gain``). The result is
kept only when the measures below say it is no worse than plain drums+bass+other; otherwise that sum is returned.

Measured: on made leaks the gains lower the error; on real bars that occur both with and without singing they
change it by about nothing (see the limits below before relying on them).

Limits: nothing here can put back what the separator removed. A vocal the separator missed entirely (not in the vocal
stem) is invisible to every measure, so ``residue_db`` near silence does not prove silence. ``residue_db`` sees only
residue that is linearly tied to the vocal stem, block by block; reverb tails and watery modulation are only partly
counted. The repeat median needs a song that repeats its bars; without repeats only the vocal-driven gain acts.
Nothing here is listening-accepted.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import (
    binary_dilation,
    maximum_filter1d,
    median_filter,
    uniform_filter,
    uniform_filter1d,
)
from scipy.signal import correlate, istft, stft

NFFT, HOP = (
    2048,
    512,
)  # 46 ms window, 12 ms hop at 44.1 kHz: resolves sung partials, keeps attacks
EPS = 1e-12
SILENT_DB = (
    -32.0
)  # vocal this far under the mix's level counts as not there (masked by the groove)
SILENT_PAD_S = (
    0.10  # a vocal frame also claims this much around it: breaths, tails, consonants
)
BETA = 0.25                            # assumed leak of the vocal, -12 dB: 0.35 removed more and lost more (odd songs)
FLOOR = (
    0.25  # never cut a bin more than 12 dB: deeper cuts leave holes heard as "watery"
)
DRUM_FLOOR = 0.5  # drums at most 6 dB: they carry the groove and leak little
LOW_HZ = 120.0  # no sung energy to speak of below this: bass and kick pass untouched
SMOOTH = (
    3,
    3,
)  # gain smoothed over (bins, frames): lone open or shut bins are musical noise
HELD_STRETCH_S = 0.2  # a partial is judged over this long: a syllable
REPEAT_MIN_SIM = (
    0.80  # spectral cosine a bar needs to count as a repeat of the same music
)
REPEAT_MIN_CORR = (
    0.35  # and drums+bass waveform correlation after alignment: same hits, same place
)
REPEAT_MAX = 8  # repeats used per bar; the median stops improving well before this
ALIGN_STEP = 4                         # samples averaged for that search: 0.1 ms steps, far finer than the STFT
ALIGN_S = (
    0.030  # alignment search around the arithmetic bar position (tracked tempo error)
)
BLOCK = 32                             # STFT frames per projection block in residue_db (0.4 s)
DAMAGE_HF_DB = (
    1.5  # most high end (8 kHz up) the cleaned audio may lose against the plain sum
)
DAMAGE_LEVEL_DB = 1.5  # and most overall level
GAIN_LIMITS = (0.5, 2.0)               # a fitted stem gain outside +-6 dB means the stems are not this song's
ONSET_RATIO = 1.6  # drum frame energy over its running median that marks an attack


def _db(power: float) -> float:
    return float(10.0 * np.log10(power + EPS))


def _spec(x: np.ndarray) -> np.ndarray:
    """STFT of ``(frames, channels)`` as ``(channels, bins, steps)``."""
    return stft(x.T, nperseg=NFFT, noverlap=NFFT - HOP, boundary="zeros")[2]


def _unspec(s: np.ndarray, n: int) -> np.ndarray:
    y = istft(s, nperseg=NFFT, noverlap=NFFT - HOP, boundary=True)[1]
    return y[:, :n].T.astype(np.float32)


def _cut(x: np.ndarray, a: int, b: int) -> np.ndarray:
    """``x[a:b]``, zero-padded where the range leaves the file."""
    out = np.zeros((b - a, x.shape[1]), np.float32)
    lo, hi = max(a, 0), min(b, len(x))
    if hi > lo:
        out[lo - a : hi - a] = x[lo:hi]
    return out


def _coherent(x: np.ndarray, v: np.ndarray) -> float:
    """Energy of ``x`` (spectra) explained by ``v``, one complex factor per bin and block.

    The factor is at most 1: a leak cannot be louder than the vocal it comes from, so a faint vocal stem that merely
    resembles the audio does not count as much residue.
    """
    n = x.shape[-1] // BLOCK * BLOCK
    if n == 0:
        return 0.0
    xb, vb = (s[..., :n].reshape(*s.shape[:-1], -1, BLOCK) for s in (x, v))
    power = np.sum(np.abs(vb) ** 2, -1)
    factor = np.minimum(np.abs(np.sum(xb * np.conj(vb), -1)) / (power + EPS), 1.0)
    return float(np.sum(factor ** 2 * power))


def residue_db(audio: np.ndarray, vocals: np.ndarray, rate: int) -> float:
    """Estimated vocal residue in ``audio``, dB under ``audio`` (lower is cleaner; -60 = none found).

    What the vocal stem explains, minus what a time-shifted copy of it explains by chance. Both ``(frames, 2)``.
    """
    x, v = _spec(audio), _spec(vocals)
    total = float(np.sum(np.abs(x) ** 2))
    if total <= EPS or float(np.sum(vocals ** 2)) <= EPS * len(vocals):
        return -60.0
    shift = v.shape[-1] // 2                      # half the window away: same spectrum, unrelated timing
    excess = _coherent(x, v) - _coherent(x, np.roll(v, shift, axis=-1))
    return max(_db(excess / total) if excess > 0 else -60.0, -60.0)


def unheld_part(x: np.ndarray, rate: int, max_cents: float) -> np.ndarray:
    """``x`` (``(frames, 2)``, both channels together as the leftover-voice alarm hears them) less its held partials,
    ``(frames, 2)``. A partial is held where, over ``HELD_STRETCH_S`` around it (a syllable), it moves no more than
    ``max_cents`` from one frame to the next on average, and lasts at least that long. All else stays: partials that move
    or are shorter, noise, consonants. Judged partial by partial, so a loud held chord cannot hide a voice that moves.
    Limit: a voice held perfectly still reads like an instrument."""
    mono = x.mean(axis=1, dtype=np.float64)
    size = 2 ** int(round(np.log2(0.186 * rate)))
    hop = size // 16
    freqs, _, spec = stft(mono, fs=rate, nperseg=size, noverlap=size - hop)
    mag = np.abs(spec)
    top = int(np.searchsorted(freqs, 6000.0))
    floor = mag[:top].max() * 10 ** (-50 / 20) if mag.size else 0.0
    peaks = []
    for column in mag[:top].T:
        k = np.flatnonzero((column[1:-1] > column[:-2]) & (column[1:-1] >= column[2:])) + 1
        k = k[(freqs[k] > 80.0) & (column[k] > floor)]
        a, b, c = (np.log(column[k + d] + EPS) for d in (-1, 0, 1))
        exact = (k + 0.5 * (a - c) / (a - 2 * b + c - EPS)) * rate / size            # the top of a parabola
        peaks.append((k, 1200 * np.log2(exact)))
    tracks, open_ = [], {}
    for t, (k, cents) in enumerate(peaks):
        now = {}
        for i in np.argsort(mag[k, t])[::-1]:           # the strongest first: a faint peak beside it takes no track of its
            near = [(abs(cents[i] - track[-1][2]), j) for j, track in open_.items()]
            far, j = min(near, default=(np.inf, None))
            if far <= 100.0:
                track = open_.pop(j)
            else:
                track = []
                tracks.append(track)
            track.append((t, int(k[i]), float(cents[i])))
            now[id(track)] = track
        open_ = now
    held = np.zeros(mag.shape, bool)
    long = max(int(round(HELD_STRETCH_S * rate / hop)), 2)
    for track in tracks:
        if len(track) < long:
            continue
        moves = np.minimum(np.abs(np.diff([c for _, _, c in track])), 100.0)
        local = uniform_filter1d(moves, long, mode="nearest")
        for n, (t, k, _) in enumerate(track):
            if local[min(n, len(local) - 1)] <= max_cents:
                held[max(k - 3, 0): k + 4, t] = True
    _, rest = istft(np.where(held, 0.0, spec), fs=rate, nperseg=size, noverlap=size - hop)
    rest = np.pad(rest, (0, max(len(mono) - len(rest), 0)))[: len(mono)].astype(np.float32)
    return np.stack([rest, rest], axis=1)


def cancel_leak(audio: np.ndarray, vocals: np.ndarray) -> np.ndarray:
    """``audio`` less the part the vocal stem explains, bin by bin over ``BLOCK`` frames around each moment (what
    ``residue_db`` counts). For a voice the gains of ``clean_instrumental`` leave too loud; it takes with it whatever
    else moves exactly with that stem, so never for bars where the stem may hold an instrument. Both ``(frames, 2)``."""
    x, v = _spec(audio), _spec(vocals)

    def around(y: np.ndarray) -> np.ndarray:
        return uniform_filter1d(y, BLOCK, axis=-1, mode="nearest")

    cross = x * np.conj(v)
    power = around(np.abs(v) ** 2)
    factor = (around(cross.real) + 1j * around(cross.imag)) / (power + EPS)
    factor /= np.maximum(np.abs(factor), 1.0)     # a leak is never louder than the vocal it comes from
    return _unspec(x - factor * v, len(audio))


def silent_frames(vocals: np.ndarray, level: float, rate: int) -> np.ndarray:
    """Per STFT hop: True where the vocal stem is at least ``SILENT_DB`` under ``level`` (mix power), padded."""
    n = len(vocals) // HOP + 1
    power = uniform_filter1d(np.mean(vocals**2, axis=1), NFFT, mode="constant")[::HOP]
    power = np.pad(power, (0, max(n - len(power), 0)), mode="edge")[:n]
    loud = 10 * np.log10(power + EPS) > _db(level) + SILENT_DB
    return ~binary_dilation(loud, iterations=max(int(SILENT_PAD_S * rate / HOP), 1))


def _correlation(ref: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Normalised correlation of ``ref`` with ``x`` at every start position."""
    num = correlate(x, ref, mode="valid", method="fft")
    energy = np.concatenate(([0.0], np.cumsum(x.astype(np.float64) ** 2)))
    part = np.maximum(energy[len(ref):] - energy[:-len(ref)], 0)
    den = np.sqrt(part * np.sum(ref.astype(np.float64) ** 2))
    return np.where(part > EPS * len(ref), num / (den + EPS), 0.0)


def _thin(x: np.ndarray) -> np.ndarray:
    """Block means of ``ALIGN_STEP`` samples: the alignment search at a quarter of the cost."""
    n = len(x) // ALIGN_STEP * ALIGN_STEP
    return x[:n].reshape(-1, ALIGN_STEP).mean(axis=1)


def find_repeats(inst: np.ndarray, rhythm: np.ndarray, a: int, b: int, bar: float, rate: int) -> list[int]:
    """Start frames of other places that play the same music as ``a..b``, best first.

    ``inst`` and ``rhythm`` are mono. Candidates lie whole bars from ``a``; each is aligned on ``rhythm`` within
    ``ALIGN_S`` and must match it and have nearly the same spectrum over time as ``inst``.
    """
    n, pad = b - a, int(ALIGN_S * rate)
    if a < 0 or b > len(rhythm) or n < NFFT or float(np.sum(rhythm[a:b] ** 2)) <= EPS * n:
        return []
    low = _thin(rhythm)
    lo, m, p = a // ALIGN_STEP, n // ALIGN_STEP, pad // ALIGN_STEP
    if lo + m > len(low) or len(low) < m + 2 * p:
        return []
    corr = _correlation(low[lo:lo + m], low)
    aligned = []
    for k in range(-int((a - pad) // bar), int((len(inst) - b - pad) // bar) + 1):
        at = lo + int(round(k * bar / ALIGN_STEP))
        if k == 0 or at - p < 0 or at + p >= len(corr):
            continue
        best = at - p + int(np.argmax(corr[at - p:at + p + 1]))
        start = a + (best - lo) * ALIGN_STEP
        if corr[best] >= REPEAT_MIN_CORR and 0 <= start <= len(inst) - n:
            aligned.append((float(corr[best]), start))

    def shape(start: int) -> np.ndarray:
        s = np.abs(stft(inst[start:start + n], nperseg=NFFT, noverlap=NFFT - HOP)[2])
        return np.sqrt(uniform_filter(s, (5, 5)))

    own = shape(a)
    found = []
    for c, start in sorted(aligned, reverse=True)[:3 * REPEAT_MAX]:
        other = shape(start)
        sim = float(np.sum(own * other) / (np.linalg.norm(own) * np.linalg.norm(other) + EPS))
        if sim >= REPEAT_MIN_SIM:
            found.append((sim + c, start))
    return [start for _, start in sorted(found, reverse=True)[:REPEAT_MAX]]


def _subtract_gain(inst: np.ndarray, voc: np.ndarray, floor: float) -> np.ndarray:
    """Power subtraction of the assumed leak ``BETA * voc`` from ``inst`` (magnitudes), floored."""
    return np.sqrt(np.clip(1.0 - (BETA * voc / (inst + EPS)) ** 2, floor**2, 1.0))


def _repeat_gain(
    mag: np.ndarray, voc: np.ndarray, reps: list[np.ndarray], quiet: list[bool]
) -> np.ndarray:
    """Gain down to the median magnitude of the repeats, weighted by how much the vocal occupies each bin.

    Repeats without a vocal are the best evidence and are used alone; otherwise this bar joins the vote.
    """
    clean = [r for r, q in zip(reps, quiet) if q]
    pool = clean or ([mag, *reps] if len(reps) >= 2 else [])
    if not pool:
        return np.ones_like(mag)
    target = np.median(np.stack(pool), axis=0)
    gain = np.clip(target / (mag + EPS), FLOOR, 1.0)
    share = (BETA * voc) ** 2 / (
        (BETA * voc) ** 2 + 0.25 * mag**2 + EPS
    )  # 0: no vocal here, leave it
    return 1.0 - np.sqrt(share) * (1.0 - gain)


def _attacks(drums_mag: np.ndarray) -> np.ndarray:
    energy = np.sum(drums_mag**2, axis=(0, 1))
    hit = energy > ONSET_RATIO * median_filter(energy, size=17) + EPS
    return binary_dilation(hit, iterations=2)


def _smooth(gain: np.ndarray, floor: float) -> np.ndarray:
    return np.clip(uniform_filter(gain, size=(1, *SMOOTH)), floor, 1.0)


def _clean_bar(
    parts: dict[str, np.ndarray],
    reps: list[int],
    rep_quiet: list[bool],
    a: int,
    b: int,
    rate: int,
) -> np.ndarray:
    """Cleaned drums+bass+other for ``a..b``, processed with half a window of context."""
    lo, hi = a - NFFT, b + NFFT
    drums = _spec(_cut(parts["drums"], lo, hi))
    tonal = _spec(_cut(parts["bass"], lo, hi) + _cut(parts["other"], lo, hi))
    voc = np.abs(_spec(_cut(parts["vocals"], lo, hi)))
    voc = maximum_filter1d(voc, 3, axis=-1)
    total = np.abs(drums + tonal)
    mags = []
    for start in reps:
        s = start - NFFT
        mags.append(
            np.abs(
                sum(
                    _spec(_cut(parts[k], s, s + hi - lo))
                    for k in ("drums", "bass", "other")
                )
            )
        )
    rep = _repeat_gain(total, voc, mags, rep_quiet)
    low = int(LOW_HZ * NFFT / rate) + 1
    g_tonal = _smooth(_subtract_gain(np.abs(tonal), voc, FLOOR) * rep, FLOOR)
    g_drums = _smooth(_subtract_gain(np.abs(drums), voc, DRUM_FLOOR), DRUM_FLOOR)
    g_drums[..., _attacks(np.abs(drums))] = 1.0
    g_tonal[:, :low] = 1.0
    g_drums[:, :low] = 1.0
    return _unspec(tonal * g_tonal + drums * g_drums, hi - lo)[NFFT : NFFT + b - a]


def _damage(cleaned: np.ndarray, plain: np.ndarray, rate: int) -> tuple[float, float]:
    """Level lost against the plain sum, dB: overall, and above 8 kHz."""
    c, p = np.abs(_spec(cleaned)) ** 2, np.abs(_spec(plain)) ** 2
    high = int(8000 * NFFT / rate)
    return (
        _db(float(p.sum())) - _db(float(c.sum())),
        _db(float(p[:, high:].sum())) - _db(float(c[:, high:].sum())),
    )


def stem_gain(mix: np.ndarray, stems: dict[str, np.ndarray]) -> float:
    """The one gain that puts the stems at the mix's level (least squares over the whole song).

    A separator that lowers a hot file before working returns stems a few dB under the song. The same fit as
    ``groove_loop.match_stems``; 1.0 when the caller has already matched them.
    """
    total = sum(stems[k] for k in ("drums", "bass", "vocals", "other")).mean(axis=1, dtype=np.float64)
    power = float(np.dot(total, total))
    if power <= 0:
        return 1.0
    return float(np.clip(np.dot(mix.mean(axis=1, dtype=np.float64), total) / power, *GAIN_LIMITS))


def _blend_silent(
    cleaned: np.ndarray, mix: np.ndarray, silent: np.ndarray
) -> np.ndarray:
    """The raw mix where ``silent`` (per hop), with about 25 ms crossfades that stay inside the silent part."""
    w = np.repeat(silent.astype(np.float32), HOP)[: len(mix)]
    w = np.pad(w, (0, len(mix) - len(w)), mode="edge")
    ramp = 2 * HOP
    w = uniform_filter1d(
        (uniform_filter1d(w, ramp, mode="nearest") > 0.999).astype(np.float32),
        ramp,
        mode="nearest",
    )[:, None]
    return (w * mix + (1.0 - w) * cleaned).astype(np.float32)


def clean_instrumental(
    mix: np.ndarray,
    stems: dict[str, np.ndarray],
    rate: int,
    a: int,
    b: int,
    bar: float | None = None,
) -> dict:
    """The cleanest instrumental for frames ``a..b`` of a song.

    ``stems`` holds drums, bass, vocals, other, each ``(frames, 2)`` like ``mix``. ``bar`` is the bar length in
    frames (``Song.bar``); without it no repeats are used. Returns ``audio`` (``b - a`` frames), ``source`` ("mix":
    vocal silent throughout; "cleaned": gains applied, with the mix in silent parts; "stems": plain sum, because
    cleaning did not measure better) and a JSON-able ``report``.
    """
    if not 0 <= a < b <= len(mix):
        raise ValueError(f"window {a}..{b} is outside the song ({len(mix)} frames)")
    gain = stem_gain(mix, stems)
    stems = {k: (v * np.float32(gain)) for k, v in stems.items()}
    raw = mix[a:b].astype(np.float32)
    plain = sum(stems[k][a:b] for k in ("drums", "bass", "other")).astype(np.float32)
    vocals = stems["vocals"][a:b]
    level = float(np.mean(mix**2))
    silent = silent_frames(vocals, level, rate)
    share = float(np.mean(silent))
    report = {
        "silent_share": round(share, 3),
        "stem_gain": round(gain, 3),
        "residue_plain_db": round(residue_db(plain, vocals, rate), 1),
    }
    if silent.all():
        report["residue_db"] = -60.0
        return dict(audio=raw.copy(), source="mix", report=report)

    cleaned = plain.copy()
    step = int(round(bar)) if bar else b - a
    counts = []
    if bar:
        inst = (
            sum(stems[k] for k in ("drums", "bass", "other"))
            .mean(axis=1)
            .astype(np.float32)
        )
        rhythm = (stems["drums"] + stems["bass"]).mean(axis=1).astype(np.float32)
    for i in range(max(int(np.ceil((b - a) / step - 0.02)), 1)):
        s = a + int(round(i * (bar or step)))
        e = min(a + int(round((i + 1) * (bar or step))), b)
        if e <= s:
            break
        reps = find_repeats(inst, rhythm, s, e, bar, rate) if bar else []
        quiet = [
            bool(silent_frames(stems["vocals"][r : r + e - s], level, rate).all())
            for r in reps
        ]
        counts.append((len(reps), sum(quiet)))
        if not silent[(s - a) // HOP : (e - a) // HOP + 1].all():
            cleaned[s - a : e - a] = _clean_bar(stems, reps, quiet, s, e, rate)
    cleaned = _blend_silent(cleaned, raw, silent)

    after = residue_db(cleaned, vocals, rate)
    lost, lost_high = _damage(cleaned, plain, rate)
    report.update(
        residue_db=round(after, 1),
        level_lost_db=round(lost, 2),
        high_lost_db=round(lost_high, 2),
        repeats=[c[0] for c in counts],
        silent_repeats=[c[1] for c in counts],
    )
    if (
        after > report["residue_plain_db"]
        or lost > DAMAGE_LEVEL_DB
        or lost_high > DAMAGE_HF_DB
    ):
        report["rejected_residue_db"], report["residue_db"] = (
            report["residue_db"],
            report["residue_plain_db"],
        )
        return dict(audio=plain, source="stems", report=report)
    return dict(audio=cleaned, source="cleaned", report=report)
