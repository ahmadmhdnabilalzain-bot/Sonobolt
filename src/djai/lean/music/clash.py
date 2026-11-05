"""Measured harmonic clash of two passages played together, beat for beat. Not a probability.

Method, three parts in 0-1, each the dissonance of A against B in excess of A and B each against
themselves, so a song never clashes for merely being busy:
* ``chord``: interval dissonance (ears.common.cross_dissonance) of the two decoded chords.
* ``chroma``: the same on the notes really sounding, including the vocal when it is in the passage.
* ``roughness``: Sethares' (1993) sensory dissonance, after Plomp and Levelt, between the strongest
  spectral peaks of A and of B.
``clash`` = 100 x the weighted sum, per beat, weighted by how audible the quieter passage is; a beat
where one side has nothing playing does not count. Bars and the worst bar are reported too.

Limits: assumes the passages are already tempo-locked and start together, one beat on one beat.
Levels are each passage's own: the transition's fades and EQ are not modelled, so pass the stems that
will really play. The only real-audio check is a chorus against the same song's later chorus, shifted
in pitch: mean 16.9 unshifted, about 72 at +-1 semitone, 70 at the tritone, 55 at +-5, and unshifted was
lower than +-1 and the tritone on all 35 songs. That is an easy case. Across 741 song pairs clash
correlates 0.62 (Spearman) with Camelot distance. No listener has rated these numbers, so treat them
as a ranking, not a verdict.

``rub`` is the number decisions read; ``clash`` stays the critic's. ``CHORD_SCALE`` saturates: 74 % of pairs of different chords
read at or over it (a fifth, C against G, 0.167, reads the same 1.0 as a tritone, 0.511), so on real joins the chord part is
about 1.0 and ``clash`` is 40 + 30 x chroma: a floor of 40 under every pairing of two songs. ``rub`` is the same sum with the chord
excess over the worst any two chords can reach, so C against Am reads 5 of its 40 points, C against Dm, the worst of the key's own
chords, 22, a tritone 40. Same limits: no listener has rated it.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import librosa
import numpy as np
from scipy.signal import find_peaks

from ..ears.common import band, cross_dissonance, resample
from ..setplan import camelot_distance
from . import chords as ch
from .track import SR, Track

DEFAULT_STEMS = ("other", "bass", "vocals")
HARMONIC_STEMS = ("other", "bass")
PART_WEIGHTS = {"chord": 0.4, "chroma": 0.3, "roughness": 0.3}
CHORD_SCALE = 0.15      # excess dissonance read as 1.0
CHORD_WORST = 0.511     # the largest excess of any two chords (C against Gb), for ``rub``: from the table, not fitted
CHROMA_SCALE = 0.10
ROUGHNESS_SCALE = 0.10
N_FFT = 4096
HOP = 1024
FMIN, FMAX = 80.0, 5000.0
N_PEAKS = 20
SILENT_DB = -35.0
HIGH_CLASH = 50.0       # a bar at or over this counts in ``clash_bars``


@dataclass
class Passage:
    """Per-beat harmony and spectrum of one passage."""
    states: np.ndarray      # chord state per beat
    chroma: np.ndarray      # (12, beats), unit sum, what really sounds
    spectrum: np.ndarray    # (bins, beats), magnitude, what really sounds
    level_db: np.ndarray    # per beat, against the passage's own 95th percentile
    beat_bars: np.ndarray   # bar of each beat, from 0 at the passage start
    camelot: str | None = None


def from_audio(heard: np.ndarray, harmonic: np.ndarray, bass: np.ndarray | None, beats: np.ndarray, beats_per_bar: int = 4,
               bar_of_beat: np.ndarray | None = None) -> Passage:
    """Passage from mono audio at ``SR``: ``heard`` = all that plays, ``harmonic`` = no vocal, no drums.
    ``beats`` are in seconds from the start of the audio."""
    end = min(len(heard), len(harmonic)) / SR
    keep = beats < end
    beats = beats[keep]
    bar = np.arange(len(beats)) // beats_per_bar if bar_of_beat is None else bar_of_beat[keep] - bar_of_beat[keep][0]
    pos = np.arange(len(beats)) % beats_per_bar if bar_of_beat is None else None
    if pos is None:
        pos = np.zeros(len(beats), int)
        first = 0
        for i in range(len(beats)):
            first = i if i == 0 or bar[i] != bar[i - 1] else first
            pos[i] = i - first
    harm = ch.beat_chroma(harmonic, bass, beats, end)
    states = ch.decode_chords(harm, pos, beats_per_bar)["states"]
    cq = librosa.feature.chroma_cqt(y=heard, sr=SR, hop_length=HOP, fmin=librosa.note_to_hz("C2"), n_octaves=5,
                                    bins_per_octave=36, norm=None, threshold=0.0)
    cq = ch.beat_median(cq, beats, end, hop=HOP, sr=SR) ** 2
    cq /= cq.sum(axis=0, keepdims=True) + 1e-12
    spec = ch.beat_median(np.abs(librosa.stft(heard, n_fft=N_FFT, hop_length=HOP)), beats, end, hop=HOP, sr=SR)
    level = spec.sum(axis=0)
    level_db = 20 * np.log10(level / (np.percentile(level, 95) + 1e-12) + 1e-9)
    return Passage(states, cq, spec, level_db, bar)


def from_deck(mix: np.ndarray, vocals: np.ndarray, rate: int, beat_s: float, beats_per_bar: int = 4) -> Passage:
    """Passage from a prepared deck's stereo audio: what the critic would read of it, with no import of the critic. No vocal
    in the harmonic part, and no drums (HPSS, as ``transition_judge.harmonic_part``)."""
    x = resample(np.asarray(mix).mean(axis=1), rate, SR).astype(np.float32)
    v = resample(np.asarray(vocals).mean(axis=1), rate, SR).astype(np.float32)
    n = min(len(x), len(v))
    harmonic = librosa.effects.harmonic(x[:n] - v[:n], margin=2.0)
    return from_audio(x, harmonic, band(x, SR, None, 150).astype(np.float32), np.arange(0.0, len(x) / SR, beat_s), beats_per_bar)


def passage(track: str | Track, start_bar: int, end_bar: int, stems: tuple[str, ...] = DEFAULT_STEMS) -> Passage:
    """Passage from a track's bars ``[start_bar, end_bar)``, decoded fresh from its stems."""
    t = track if isinstance(track, Track) else Track.open(track)
    if not 0 <= start_bar < end_bar <= len(t.bars):
        raise ValueError(f"bars {start_bar}-{end_bar} outside 0-{len(t.bars)}")
    a, b = t.bar_time(start_bar), t.bar_time(end_bar)
    sel = (t.beats >= a - 1e-3) & (t.beats < b - 1e-3)
    beats = t.beats[sel] - a
    harmonic = t.mixed_stems(HARMONIC_STEMS, a, b)
    bass = t.stem("bass", a, b)
    heard = t.mixed_stems(stems, a, b) if tuple(stems) != HARMONIC_STEMS else harmonic
    p = from_audio(heard, harmonic, bass, beats, t.beats_per_bar, t.bar_of_beat[sel])
    key = t.record.get("key", {})
    p.camelot = key.get("camelot") if isinstance(key, dict) else None
    return p


def _peaks(spectrum_column: np.ndarray, shift: float) -> tuple[np.ndarray, np.ndarray]:
    freqs = librosa.fft_frequencies(sr=SR, n_fft=N_FFT) * 2 ** (shift / 12)
    band = (freqs >= FMIN) & (freqs <= FMAX)
    x = spectrum_column[band]
    idx = find_peaks(x)[0]
    if idx.size == 0:
        return np.zeros(0), np.zeros(0)
    idx = idx[np.argsort(x[idx])[-N_PEAKS:]]
    return freqs[band][idx], x[idx] / (x[idx].sum() + 1e-12)


def _roughness(fa: np.ndarray, aa: np.ndarray, fb: np.ndarray, ab: np.ndarray) -> float:
    """Sethares' dissonance between two peak sets, amplitudes summing to 1 on each side."""
    if not fa.size or not fb.size:
        return 0.0
    low = np.minimum(fa[:, None], fb[None, :])
    s = 0.24 / (0.021 * low + 19.0)
    d = np.abs(fa[:, None] - fb[None, :])
    return float((aa[:, None] * ab[None, :] * (np.exp(-3.5 * s * d) - np.exp(-5.75 * s * d))).sum())


def _chord_vector(state: int, shift: int) -> np.ndarray:
    v = np.zeros(12)
    for pc in ch.chord_pcs(int(state)):
        v[(pc + shift) % 12] = 1.0
    return v


_DISSONANCE = np.array([[cross_dissonance(np.eye(12)[i], np.eye(12)[j]) for j in range(12)] for i in range(12)])


def _cross(a: np.ndarray, b: np.ndarray) -> float:
    """``cross_dissonance`` with its table built once: it rebuilds it on every call, and a set's order asks n squared times."""
    return float(a @ _DISSONANCE @ b) / (float(a.sum() * b.sum()) + 1e-12)


def _excess(a: np.ndarray, b: np.ndarray) -> float:
    return _cross(a, b) - 0.5 * (_cross(a, a) + _cross(b, b))


@lru_cache(maxsize=None)     # 61 chord states and 3 shifts: a bounded table
def _chord_excess(sa: int, sb: int, shift: int) -> float:
    return _excess(_chord_vector(sa, 0), _chord_vector(sb, shift))


def clash(a: Passage, b: Passage, b_semitones: int = 0) -> dict:
    """How much two passages rub, beat for beat over their common length. ``b_semitones``: B's pitch shift."""
    n = min(a.states.size, b.states.size)
    if n == 0:
        raise ValueError("empty passage")
    parts = {k: np.zeros(n) for k in PART_WEIGHTS}
    weight = np.zeros(n)
    chord_rub = np.zeros(n)
    pairs: dict[str, int] = {}
    spectra = bool(a.spectrum.any() and b.spectrum.any())      # saved chroma has none: nothing to rub, and no peaks to look for
    for i in range(n):
        audible = min(a.level_db[i], b.level_db[i])
        if audible < SILENT_DB:
            continue
        weight[i] = 1.0 - audible / SILENT_DB
        sa, sb = int(a.states[i]), int(b.states[i])
        if sa != ch.NO_CHORD and sb != ch.NO_CHORD:
            excess = _chord_excess(sa, sb, b_semitones)
            parts["chord"][i] = excess / CHORD_SCALE
            chord_rub[i] = excess / CHORD_WORST
            shifted = ((sb // len(ch.QUALITIES) + b_semitones) % 12) * len(ch.QUALITIES) + sb % len(ch.QUALITIES)
            name = f"{ch.chord_name(sa)}/{ch.chord_name(shifted)}"
            pairs[name] = pairs.get(name, 0) + 1
        parts["chroma"][i] = _excess(a.chroma[:, i], np.roll(b.chroma[:, i], b_semitones)) / CHROMA_SCALE
        if not spectra:
            continue
        fa, aa = _peaks(a.spectrum[:, i], 0.0)
        fb, ab = _peaks(b.spectrum[:, i], float(b_semitones))
        rough = _roughness(fa, aa, fb, ab) - 0.5 * (_roughness(fa, aa, fa, aa) + _roughness(fb, ab, fb, ab))
        parts["roughness"][i] = rough / ROUGHNESS_SCALE
    per_beat = 100 * sum(PART_WEIGHTS[k] * np.clip(parts[k], 0, 1) for k in parts)
    total = weight.sum() + 1e-9
    rub = per_beat + 100 * PART_WEIGHTS["chord"] * (np.clip(chord_rub, 0, 1) - np.clip(parts["chord"], 0, 1))
    bars = a.beat_bars[:n]
    per_bar = [round(float((per_beat * weight)[bars == x].sum() / (weight[bars == x].sum() + 1e-9)), 1) for x in np.unique(bars)]
    out = {"clash": round(float((per_beat * weight).sum() / total), 1), "rub": round(float((rub * weight).sum() / total), 1), "per_bar": per_bar,
           "worst_bar": int(np.argmax(per_bar)), "worst_bar_clash": float(max(per_bar)),
           "clash_bars": int(sum(x >= HIGH_CLASH for x in per_bar)),
           **{k: round(float((np.clip(v, 0, 1) * weight).sum() / total), 3) for k, v in parts.items()},
           "beats_compared": int((weight > 0).sum()), "b_semitones": b_semitones,
           "common_chord_pairs": sorted(pairs, key=pairs.get, reverse=True)[:3]}
    if a.camelot and b.camelot:
        out["camelot_distance_for_comparison"] = int(camelot_distance(a.camelot, b.camelot))
    return out
