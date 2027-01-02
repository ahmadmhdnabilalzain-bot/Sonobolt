"""The groove intro's loop: where the song takes over and which bars of the song are looped before it.

``choose_entry(song)`` returns the song bar that plays right after the intro (verse 1); ``build(song)`` returns the
intro as a ``Groove``; ``beat_under`` adds the beat it says it needs; ``render_like`` lays any other array out the same.

The intro: the song's own opening, its last ``n_bars`` running into verse 1 without a cut (a shorter one of 2 or 3
bars is repeated into 4-bar phrases), never rejected for being thin. An opening of 0 or 1 bar gets a loop: bars nobody
sings on first (4 or 8 bars, else 2 repeated), else sung bars with the voice removed. ``opening_from`` leaves out what
is before it (a scene that is not part of the song).

Verse 1 (``vocal_onset``): the first loud sung phrase, or sustained singing where that is a quieter verse well before it
or where the "phrase" is only called-out words with gaps. The thresholds are set by hand on 52 songs; lyrics, where
there are any, are a better witness (``groove_build``).

Limits: the scores are heuristics, not listening. Vocal activity and vocal bleed rest on the separator: a lead that the
separator put entirely into ``other`` is invisible here. Chord and held-note measures are rough. Nothing is normalised;
a loop with no usable groove gets ``report["usable"] = False``.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt, stft

from . import beat_layer, file_check, stem_clean
from .groove_types import BEATS, STEMS, Groove, Song
from .seam import early_hit
from .song_map import MEDIUM as VERSE_SURE

GROOVE_STEMS = ("drums", "bass", "other")
BAND_EDGES_HZ = (150.0, 2000.0)  # low / mid / high: kick and bass, body, hats and air
BANDS = ("low", "mid", "high")
FLOOR_DB = -100.0  # digital silence for the dB maths

# entry
PHRASE_ON_REL_DB = (
    20.0  # vocal frames this far under the singer's loud level still count as singing
)
PHRASE_UNDER_GROOVE_DB = (
    22.0  # ... but not if this far under the groove: that is separator leakage
)
PHRASE_SHARE_2 = 0.40  # a phrase: active for this share of its first two bars
PHRASE_SHARE_4 = 0.30  # ... and of its first four
MAX_SKIP_BARS = 32  # an instrumental never loses more than this (a sung song enters where the singing starts)
PHRASE_LEVEL_DB = 11.0  # half of a phrase is sung within this of the singer's loud level: murmurs, leaks are not
PHRASE_GOES_ON = 0.15                # ... and singing goes on in the six bars after its first two (a lone ad-lib does not)
SUSTAINED_BEATS = 8                    # sustained singing: two bars ...
SUSTAINED_MIN = 6                      # ... with voice on most of their beats,
SUSTAINED_UNDER_SUNG_DB = 12.0         # ... within this of the song's usual sung level (a quiet verse 1 is 6-8 dB under)
SUSTAINED_UNDER_OTHER_DB = 10.0        # ... and no further under the "other" stem: further is separator leakage
CALLS_SHARE = 0.6                      # a "phrase" with voice on fewer of its first four bars' beats is called-out words
PICKUP_MAX_BEATS = (
    2.0  # a vocal starting this close before a bar line is a pickup into it
)
ONE_BAR_SHORT = (3, 7)  # an opening of this many bars wants one more to make whole 4-bar phrases of an 8-bar intro
ACTIVE_UNDER_TYPICAL_DB = {
    "drums": 9.0,
    "bass": 10.0,
    "other": 12.0,
}  # a bar "has" the layer within this

NOVELTY_CAP = 12.0                  # one huge change (a drop) must not outvote every other phrase line

# fullness of the entry (acceptance point 2)
FULLNESS_BARS = 8                    # levels are compared over this much of the song
FULLEST_REACH_BARS = 40              # ... and the fullest such stretch is looked for this far after the entry
THIN_ENTRY_DB = 4.0                  # an entry this far under the fullest stretch is thin: look for a fuller line
INTRO_UNDER_FULLEST_DB = (3.5, 1.5)  # aim for the loop: the references sit 2.2 dB under the fullest stretch
INTRO_AROUND_ENTRY_DB = 2.0          # ... and within this of the entry where that is not thin

# window
REFERENCE_BARS = 8                   # the loop is compared with this much of the song's groove
WINDOW_BARS = (4, 8, 2)  # a 4-bar phrase first; 8 and 2 are fallbacks
LENGTH_COST = {4: 0.0, 8: 0.8, 2: 2.5}
MIX_MAX_VOCAL_DB = -32.0  # "no singing": every beat's vocal this far under the groove (the stem cleaner's line)
UNSUNG_LENGTHS = (4, 8)  # an unsung window of these lengths is preferred over any window that needs separated stems,
UNSUNG_MISSING = 2.0     # ... if it has the full groove (the missing-layer cost),
UNSUNG_UNDER_FULLEST_DB = 4.0  # ... keeps the level rule: at most this under the fullest eight bars
UNSUNG_AROUND_ENTRY_DB = 3.0   # ... and within this of the eight bars after the entry,
UNSUNG_STEADY = 5.0      # ... is not plainly uneven or ending in a fill,
UNSUNG_SEAM_DB = 6.0     # ... and wraps without a jump; the bass rule is BASS_LIMIT_DB
MISSING_WEIGHT = 1.5  # a missing layer is the worst fault: the intro is meant to be the full groove
STEM_VOCAL_SLOPE = 0.2  # low: the vocal stem is left out, only its bleed can be heard
STEM_GAIN_LIMITS = (0.5, 2.0)  # a larger mismatch than 6 dB means the stems are not of this mix
MIX_BONUS = 2.0  # the mix has no separation artefacts
STEM_VOCAL_FREE_DB = (
    -25.0
)  # stems: residue above this starts to cost (bleed follows the singer)
BLEED_FREE_DB = (
    -15.0
)  # leaked vocal energy in ``other`` above this share starts to cost
QUIET_SLOPE = 1.5  # cost per dB under the allowed range: a quiet intro was the complaint from the floor
LOUD_SLOPE = 2.0  # ... and per dB louder than the song, which makes the hand-over sound like a drop in level
BAND_LIMIT_DB = 5.0  # past this a band is plainly another arrangement: 1 per dB more
REFERENCE_UNDER_TYPICAL_DB = 5.0  # reference bars are within this of the song's usual groove level
BASS_LIMIT_DB = 3.0  # acceptance: the intro's bass within 3 dB of the song's
BASS_SLOPE = 1.5  # extra cost per dB beyond that
BAND_TOL_DB = 1.5
DISTANCE_COST_PER_BAR = 0.05
OPENING_BONUS = 1.0                  # a full-groove window from the opening keeps the riff people know
OFF_PHRASE_COST = {
    0: 0.0,
    1: 2.0,
    2: 0.8,
    3: 2.0,
}  # window start against the 4-bar phrase lines

# phrase (DJAI-479); the song's own opening comes first (DJAI-481, DJAI-484: of a longer one, the last 8 bars)
CHORD_TIE = 0.02                     # shift 0 this close to the best shift counts as tied (the measure's noise)
CROP_DB = -16.0                      # held melody lost at a cut, against the groove there: above this it is heard as cropped
CROP_WINDOW = 4096                   # samples on each side of a cut (93 ms): resolves neighbouring notes
CROP_HELD = (0.6, 1.6)               # a partial this steady across an instant is a held note, not a new one
CROP_GONE = 0.5                      # ... and this much weaker on the other side of the cut, it has been cut off
LEAD_DRUM_GAPS = 1                   # the song's own lead-in may drop the drums for this many bars (its own build-up)
LEAD_BASS_GAPS = 2                   # ... and the bass for this many
PREROLL_S = 0.010                    # as groove_finish.PREROLL_S: that module imports this one
APART_BARS = 2                       # an opening split into music and bare drums: at least this many bars of each
DONOR_CHORDS, DONOR_LEVEL_DB = 0.8, 6.0  # a bar whose melody may stand in for another's (``donor_bar``)
ON_ONE_OF = 6                        # loops looked through for one whose low drum lands on beat 1
LEAD_SILENT_DB = 30.0                # this far under the song's level is silence at the entry
DRUMLESS_VERSE_BARS = 16             # verse 1 of a song without drums, when the section map names no chorus
PICKUP_PAD_BEATS = 0.125             # the pickup is taken from the mix from this much before its first note
OPENING_VOICE_DB = -20.0             # the own opening stays the untouched mix unless a voice is this loud under the groove
QUIET_UNDER_DB = 12.0                # intro bar whose music (beat aside) is this far under the fullest part's: too quiet
QUIET_LIFT_DB = 6.0                  # most the opening's own music is raised; more would bring up noise and leak
NEAR_EMPTY_UNDER_DB = 30.0           # an opening this far under holds nothing worth raising: straight to borrowing
SILENCE_DBFS = -70.0                 # a bar of the song's own music under this is silence, whatever its neighbours hold
BED_UNDER_DB = 10.0                  # borrowed bass and music sit here, inside the owner's 8 to 12 dB under
VOICE_LEFT_DB = -20.0                # a voice taken out of a bar may still explain this much of it (the file check's line)
VOICE_LEFT_S, VOICE_LEFT_STEP_S = 1.2, 0.4  # ... read over stretches this long (as ``ear_audit`` does): a bar's sum hides half a line
SPLIT_STEM_DB = -15.0                # a vocal stem the other stem explains better than this is an instrument cut in two
FALLS_AWAY_DB = 5.0  # an own opening whose last bar is this far under its first half has fallen apart ...
FALLEN_DB = 2.0      # ... over the bars at its end that are this far under: they get the raise and the borrowed music
HOLE_DB = 3.0                        # intro bar 8 may be this much over verse bar 1; more is heard as a hole
LEAK_UNDER_OTHER_DB = 10.0           # ... and no further than this under the other stem: fainter than that is its leak
BREAK_BARS = 2                       # a silent stretch this long is the song's own break and stays
SILENT_BAR_DB = 19.0                 # one opening bar this far under after the raise is a gap: it gets borrowed music
TIERS = {"o": "the song's own opening, running into verse 1 without a cut",
         "a": "the song's own bars straight into the entry", "b": "the song's own 4 bars into the entry, after a phrase",
         "c": "the bars that lead into a later verse or chorus", "d": "another phrase on the same phrase line"}

# rendering
MIN_FADE_MS = 2.0  # less audio than this before the window: no crossfade, a declick at the join instead
DECLICK_JOIN_MS = 1.0
NEAR_SILENT = 0.01  # power ratio (-20 dB) under which the audio before the window counts as silence
WRAP_FADE_MS = 8.0  # crossfade at each wrap
SEAM_MARGIN_MS = 2.0  # ... or this long before a hit that starts earlier still (``seam.early_hit``)
WRAP_LEAD_MS = (
    3.0  # ... ending this long before the bar line, so the downbeat attack is untouched
)

# usability
NO_DRUMS_DB = -18.0  # drums this far under the instrumental: no beat to speak of
SPARSE_BADNESS = 25.0  # missing-layer badness at which the best window is not a groove


class NoLoop(ValueError):
    """The song has no loop for its intro: an answer, not a crash (the sheet faults a crash, ``song_check.sheet``)."""


@dataclass
class Features:
    """Per-beat facts of one song. Powers are mean squares of the mono signal."""

    stem: dict[str, np.ndarray]  # beat power per stem
    groove: np.ndarray  # beat power of drums+bass+other
    mix: np.ndarray  # beat power of the mix
    band: np.ndarray  # (beats, 3) band power of drums+bass+other
    chroma: np.ndarray  # (beats, 12) of bass+other
    onset: np.ndarray  # (beats, 4) 16th-note drum level in dB
    leak: np.ndarray  # beat energy of vocal found in ``other``
    other_mid: np.ndarray  # beat energy of ``other`` in the same band
    bars: int
    half: np.ndarray = None           # (bars, 2, 12) chroma of each half bar, drums+bass+other
    half_mix: np.ndarray = None       # the same of the mix: what the listener compares the intro with


def _db(power) -> np.ndarray:
    return 10.0 * np.log10(np.maximum(power, 1e-10))


def _mono(x: np.ndarray) -> np.ndarray:
    return x.mean(axis=1, dtype=np.float32)


def _edges(song: Song, per_beat: int = 1) -> np.ndarray:
    """Frame edges of every beat (or 1/per_beat beat) of the full bars."""
    n = song.bars * BEATS * per_beat
    e = np.round(song.beat0 + np.arange(n + 1) * song.bar / (BEATS * per_beat)).astype(
        np.int64
    )
    return np.clip(e, 0, len(song.mix))


def _power(x: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Mean square of ``x`` between consecutive edges."""
    total = np.concatenate(([0.0], np.cumsum(np.square(x, dtype=np.float64))))
    return np.diff(total[edges]) / np.maximum(np.diff(edges), 1)


def _bands(x: np.ndarray, rate: int, edges: np.ndarray) -> np.ndarray:
    lo, hi = BAND_EDGES_HZ
    out = []
    for freq, kind in ((lo, "lowpass"), ((lo, hi), "bandpass"), (hi, "highpass")):
        out.append(
            _power(sosfilt(butter(4, freq, kind, fs=rate, output="sos"), x), edges)
        )
    return np.stack(out, axis=1)


def _chroma(x: np.ndarray, rate: int, edges: np.ndarray) -> np.ndarray:
    nper = 8192
    f, t, z = stft(x, fs=rate, nperseg=nper, noverlap=nper * 3 // 4)
    use = (f >= 55.0) & (f <= 2000.0)
    mag = np.abs(z[use])
    cls = np.round(12 * np.log2(f[use] / 440.0)).astype(int) % 12
    frames = np.stack([mag[cls == k].sum(axis=0) for k in range(12)])
    at = t * rate
    out = np.zeros((len(edges) - 1, 12))
    for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        i0, i1 = np.searchsorted(at, (a, b))
        out[i] = (
            frames[:, i0 : max(i1, i0 + 1)].sum(axis=1) if i0 < frames.shape[1] else 0.0
        )
    return out


def _coherent(o: np.ndarray, v: np.ndarray, k: int) -> np.ndarray:
    """Per bin and block of ``k`` frames, the energy of ``o`` that is linearly explained by ``v``."""
    n = o.shape[1] // k
    o = o[:, : n * k].reshape(len(o), n, k)
    v = v[:, : n * k].reshape(len(v), n, k)
    power_v = np.sum(np.abs(v) ** 2, axis=2)
    return np.abs(np.sum(o * np.conj(v), axis=2)) ** 2 / np.maximum(power_v, 1e-20)


def _leak(other: np.ndarray, vocals: np.ndarray, rate: int, edges: np.ndarray, bar: float
          ) -> tuple[np.ndarray, np.ndarray]:
    """Vocal energy linearly present in ``other``: the part of ``other`` coherent with the vocal stem, minus what the
    vocal of one bar earlier explains as well (same rhythm and spectrum, other words: that share is chance)."""
    f, t, o = stft(other, fs=rate, nperseg=1024)
    _, _, v = stft(vocals, fs=rate, nperseg=1024)
    use = (f >= 200.0) & (f <= 5000.0)
    o, v = o[use], v[use]
    k = 16
    n = o.shape[1] // k
    if n == 0:
        zero = np.zeros(len(edges) - 1)
        return zero, zero
    shifted = np.roll(v, int(round(bar / 512)), axis=1)
    leak = np.maximum(_coherent(o, v, k) - _coherent(o, shifted, k), 0.0).sum(axis=0)
    total = np.sum(np.abs(o[:, : n * k]) ** 2, axis=0).reshape(n, k).sum(axis=1)
    centre = t[: n * k].reshape(n, k).mean(axis=1) * rate
    mid = 0.5 * (edges[:-1] + edges[1:])
    step = np.maximum(np.diff(edges), 1) / (k * 512)
    return np.interp(mid, centre, leak) * step, np.interp(mid, centre, total) * step


def match_stems(song: Song) -> tuple[Song, float, float]:
    """The song with its stems at the mix's level, the gain applied and what the stems then miss of the mix (dB).

    A separator may work on a level-changed copy of the file: without this a loop built from stems would come out
    quieter or louder than the song. One gain for the whole song, fitted by least squares."""
    total = sum(song.stems[s] for s in STEMS)
    mix, parts = _mono(song.mix).astype(np.float64), _mono(total).astype(np.float64)
    power = float(np.dot(parts, parts))
    gain = float(np.dot(mix, parts) / power) if power > 0 else 1.0
    gain = float(np.clip(gain, *STEM_GAIN_LIMITS))
    miss = float(_db(np.mean((mix - gain * parts) ** 2) / max(np.mean(mix**2), 1e-20)))
    stems = {s: (song.stems[s] * np.float32(gain)) for s in STEMS}
    return replace(song, stems=stems), gain, miss


def _half_chroma(x: np.ndarray, song: Song) -> np.ndarray:
    """Chroma of every half bar (55-1200 Hz), as the phrase measurement hears it."""
    edges = _edges(song, 1)[:: BEATS // 2]
    longest = int(np.diff(edges).max(initial=2))
    size = 1 << int(np.ceil(np.log2(max(longest, 2))))
    freq = np.fft.rfftfreq(size, 1.0 / song.rate)
    use = (freq > 55.0) & (freq < 1200.0)
    cls = np.round(12 * np.log2(freq[use] / 440.0)).astype(int) % 12
    out = np.zeros((len(edges) - 1, 12))
    for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        if b - a > 1:
            mag = np.abs(np.fft.rfft(x[a:b] * np.hanning(b - a), size))[use]
            out[i] = np.bincount(cls, np.sqrt(mag), 12)
    return out.reshape(-1, 2, 12)


def features(song: Song) -> Features:
    edges = _edges(song)
    mono = {s: _mono(song.stems[s]) for s in STEMS}
    groove = mono["drums"] + mono["bass"] + mono["other"]
    sixteenth = _power(mono["drums"], _edges(song, 4))
    leak, other_mid = _leak(mono["other"], mono["vocals"], song.rate, edges, song.bar)
    return Features(
        stem={s: _power(mono[s], edges) for s in STEMS},
        groove=_power(groove, edges),
        mix=_power(_mono(song.mix), edges),
        band=_bands(groove, song.rate, edges),
        chroma=_chroma(mono["bass"] + mono["other"], song.rate, edges),
        onset=_db(sixteenth).reshape(-1, 4),
        leak=leak,
        other_mid=other_mid,
        bars=song.bars,
        half=_half_chroma(groove, song),
        half_mix=_half_chroma(_mono(song.mix), song),
    )


def _bar_db(power: np.ndarray) -> np.ndarray:
    return _db(power.reshape(-1, BEATS).mean(axis=1))


def _typical_db(bar_db: np.ndarray) -> float:
    """The level of the layer where it really plays (80th percentile of the bars)."""
    return float(np.percentile(bar_db, 80)) if len(bar_db) else FLOOR_DB


def full_bars(f: Features) -> np.ndarray:
    """Bars in which drums, bass and melody all play."""
    full = np.ones(f.bars, bool)
    for s in GROOVE_STEMS:
        level = _bar_db(f.stem[s])
        full &= level > max(_typical_db(level) - ACTIVE_UNDER_TYPICAL_DB[s], -60.0)
    if full.any():
        return full
    drums = _bar_db(
        f.stem["drums"]
    )  # a song without one of the layers: fall back to the loud bars
    total = _bar_db(f.groove)
    return (total > _typical_db(total) - 8.0) & (drums > _typical_db(drums) - 9.0)


def phrase_phase(f: Features) -> int:
    """Which bar number modulo 4 starts the phrases: the one where levels and chords change most."""
    feats = [np.clip(_bar_db(f.stem[s]), -50.0, None) for s in STEMS]
    levels = np.stack(feats, axis=1)
    chroma = f.chroma.reshape(-1, BEATS, 12).sum(axis=1)
    chroma = chroma / np.maximum(np.linalg.norm(chroma, axis=1, keepdims=True), 1e-9)
    novelty = np.zeros(f.bars)
    novelty[1:] = np.abs(np.diff(levels, axis=0)).mean(axis=1) + 6.0 * np.linalg.norm(
        np.diff(chroma, axis=0), axis=1
    )
    novelty = np.minimum(novelty, NOVELTY_CAP)
    return int(
        np.argmax([novelty[p::4].mean() if p < f.bars else 0.0 for p in range(4)])
    )


def _vocal_activity(song: Song, f: Features) -> tuple[int, np.ndarray, np.ndarray] | None:
    """(first sixteenth counted from beat0, singing per sixteenth of a bar, level of it under the singer's loud level in
    dB); None if nobody sings."""
    step = song.bar / 16
    first = -int(song.beat0 // step)
    last = int((len(song.mix) - song.beat0) // step)
    edges = np.clip(np.round(song.beat0 + np.arange(first, last + 1) * step).astype(np.int64), 0, len(song.mix))
    level = _db(_power(_mono(song.stems["vocals"]), edges))
    loud = level[level > -60.0]
    if len(loud) < 16:
        return None
    top = float(np.percentile(loud, 95))
    threshold = max(top - PHRASE_ON_REL_DB, _typical_db(_bar_db(f.groove)) - PHRASE_UNDER_GROOVE_DB, -55.0)
    return first, level > threshold, level - top


def _loud_phrase(song: Song, f: Features) -> float | None:
    """Position (bars from beat0, fractional) of the first sustained sung phrase; None for an instrumental. Negative
    when the singing starts before the first full bar.

    A phrase starts on a sung beat, is active for enough of its first two and four bars, is sung out (near the singer's
    loud level) and is followed by more singing. One ad-lib, a breath or separator leakage fails one of these."""
    found = _vocal_activity(song, f)
    if found is None:
        return None
    first, active, under = found
    for i in np.flatnonzero(active):
        head, start, later = active[i : i + 32], active[i : i + 64], active[i + 32 : i + 128]
        if active[i : i + BEATS].mean() < 0.5 or head.mean() < PHRASE_SHARE_2 or start.mean() < PHRASE_SHARE_4:
            continue
        if np.median(under[i : i + 32][head]) < -PHRASE_LEVEL_DB:
            continue
        if len(later) and later.mean() < PHRASE_GOES_ON:
            continue
        return (first + int(i)) / 16
    return None


def _sung_beats(song: Song) -> tuple[int, np.ndarray]:
    """(first beat counted from beat0, voice on each beat): within SUSTAINED_UNDER_SUNG_DB of the song's usual sung
    level and not under the "other" stem by more than SUSTAINED_UNDER_OTHER_DB."""
    step = song.bar / BEATS
    first = -int(song.beat0 // step)
    last = int((len(song.mix) - song.beat0) // step)
    edges = np.clip(np.round(song.beat0 + np.arange(first, last + 1) * step).astype(np.int64), 0, len(song.mix))
    voice, other = (_db(_power(_mono(song.stems[k]), edges)) for k in ("vocals", "other"))
    loud = voice[voice > -60.0]
    if not len(loud):
        return first, np.zeros(len(voice), bool)
    sung = float(np.median(loud[loud > np.percentile(loud, 95) - 20.0]))
    on = (voice > max(sung - SUSTAINED_UNDER_SUNG_DB, -55.0)) & (voice > other - SUSTAINED_UNDER_OTHER_DB)
    return first, on


def sung_between(song: Song, a: int, b: int) -> bool:
    """Whether some bar has voice on two beats or more among the beats ``[a, b)``, counted from beat0 (negative: before
    it)."""
    first, on = _sung_beats(match_stems(song)[0])
    heard = np.zeros(len(on), bool)
    heard[max(a - first, 0) : max(b - first, 0)] = True
    heard &= on
    bars = (np.flatnonzero(heard) + first) // BEATS
    return bool(len(bars) and np.unique(bars, return_counts=True)[1].max() >= 2)


def _sustained_beat(on: np.ndarray) -> int | None:
    """The first voiced beat that starts two bars with voice on most beats. A call just ahead of the line (a voiced beat
    or two, then two silent ones) is stepped over."""
    for i in range(len(on) - SUSTAINED_BEATS + 1):
        if not on[i] or on[i : i + SUSTAINED_BEATS].sum() < SUSTAINED_MIN:
            continue
        gap = next((k for k in range(1, 3) if not on[i + k : i + k + 2].any()), None)
        if gap is None:
            return i
    return None


def vocal_onset(song: Song, f: Features) -> float | None:
    """Position (bars from beat0) where verse 1's singing starts; None for an instrumental.

    Two readings of the vocal stem. The loud phrase (``_loud_phrase``) and sustained singing: the first voiced beat that
    starts two bars with voice on most beats, at any level near the song's usual sung one. The loud phrase holds, except:
    sustained singing more than a bar before it is a quieter verse 1; a loud phrase with voice on under CALLS_SHARE of
    its beats, ahead of sustained singing, is called-out words; so is one voiced beat followed by two silent ones."""
    loud = _loud_phrase(song, f)
    first, on = _sung_beats(song)
    steady = _sustained_beat(on)
    steady = None if steady is None else (first + steady) / BEATS
    if loud is None or steady is None:
        return steady if loud is None else loud
    if steady < loud - 1.0:
        return steady
    i = max(int(np.floor(loud * BEATS + 1e-6)) - first, 0)
    if steady > loud + 0.5 and on[i : i + 4 * BEATS].mean() < CALLS_SHARE:
        return steady
    if on[i] and not on[i + 1 : i + 3].any() and on[i + 3 :].any():
        return (first + i + 3 + int(np.argmax(on[i + 3 :]))) / BEATS
    return loud


def earlier_voice(song: Song, f: Features, onset: float) -> float | None:
    """The first sung-out beat before the phrase that was not counted (an ad-lib, or a phrase to check by ear)."""
    found = _vocal_activity(song, f)
    if found is None:
        return None
    first, active, under = found
    sung = active & (under >= -PHRASE_LEVEL_DB)
    for i in np.flatnonzero(sung[: max(int(round(onset * 16)) - first - 16, 0)]):
        if sung[i : i + BEATS].all():
            return round((first + int(i)) / 16, 2)
    return None


def held_voice(song: Song, bar: int, until: float, pickup_beats: float = 0.0) -> float | None:
    """Position (bars from beat0) from which verse 1's voice (``vocal_onset``) is heard at the entry bar ``bar``, or as
    the ``pickup_beats`` the file keeps before it, and goes on to ``until``: voice on CALLS_SHARE of the beats in between, the first of them
    voiced. None when it is not: a few calls and a long wait are not singing."""
    song = match_stems(song)[0]
    onset = vocal_onset(song, features(song))
    if onset is None:
        return None
    start = max(onset, bar - pickup_beats / BEATS)        # what is earlier is cut or has its voice removed
    first, on = _sung_beats(song)
    voiced = on[max(int(np.floor(start * BEATS)) - first, 0) : max(int(until * BEATS) - first, 0)]
    if not len(voiced) or not voiced[:2].any() or voiced.mean() < CALLS_SHARE:
        return None
    return float(start)


def fullness_db(f: Features, bar: int) -> float:
    """Level of the mix over the eight bars from ``bar``."""
    bar = int(np.clip(bar, 0, max(f.bars - FULLNESS_BARS, 0)))
    return float(_db(f.mix[_beats(bar, FULLNESS_BARS)].mean()))


def _fullest(f: Features, entry: int) -> tuple[int, float]:
    """(first bar, level) of the fullest eight bars within the first forty after ``entry``."""
    last = max(min(entry + FULLEST_REACH_BARS, f.bars) - FULLNESS_BARS, 0)
    starts = range(min(entry, last), last + 1)
    best = max(starts, key=lambda b: fullness_db(f, b))
    return best, fullness_db(f, best)


def under_fullest_db(f: Features, entry: int) -> float:
    """How far the eight bars after ``entry`` are under the fullest eight bars (0 or more)."""
    return max(_fullest(f, entry)[1] - fullness_db(f, entry), 0.0)


def _phrase_line(song: Song, bar: int, onset: float | None, phase: int) -> int:
    """``bar``, or the next one when the singer starts over the last bar of the opening's phrase: the opening is one bar
    short of whole phrases there, and the song's own phrases (``phrase_phase``) start one bar later. Taking the voice's
    bar as the entry cut that bar off and put another in front, so the whole intro ran a bar out of step (DJAI-507).
    Not after a scene, where the bars before the entry are not the song's opening."""
    early = onset is not None and bar - 0.5 <= onset < bar + 1
    if early and bar in ONE_BAR_SHORT and (phase - bar) % 4 == 1 and not song.report.get("scene"):
        return bar + 1
    return bar


def _entry(song: Song, f: Features, verse_bar: int | None = None) -> dict:
    full, phase = full_bars(f), phrase_phase(f)
    onset = vocal_onset(song, f)
    cap = min(MAX_SKIP_BARS, max(f.bars - 8, 0))
    lines = [b for b in range(phase, cap + 1, 4) if full[b : b + 4].all()]

    def first_groove() -> tuple[int, str]:
        if full[: min(4, f.bars)].all():
            return 0, "the song opens on its full groove"
        if lines:
            return lines[0], "first phrase line with the full groove"
        later = np.flatnonzero(full[: cap + 1])
        return (
            (int(later[0]), "first full-groove bar")
            if len(later)
            else (0, "no full groove found")
        )

    pickup, earlier = 0.0, None
    if onset is None:
        bar, reason = first_groove()
        reason = "instrumental: " + reason
    else:
        bar = int(np.floor(onset))
        if (bar + 1 - onset) * BEATS <= PICKUP_MAX_BEATS + 1e-6:
            bar += 1                                     # the singer leads into the next line
        bar, reason = max(bar, 0), "bar line of the first sustained sung phrase"
        if bar > 0:
            pickup = max(bar - onset, 0.0) * BEATS
        earlier = earlier_voice(song, f, onset)
    source = "none: instrumental" if onset is None else "first sustained sung phrase"
    if verse_bar is not None:
        bar, reason, source = int(verse_bar), "verse 1 from the section map", "section map"
        pickup = max(bar - onset, 0.0) * BEATS if onset is not None and 0 <= bar - onset <= 1 else 0.0
    whole = _phrase_line(song, bar, onset, phase)
    if whole != bar:
        bar, reason = whole, f"{reason}, one bar later: the voice leads into the phrase that starts there"
        pickup = float(BEATS)                            # sung all through the bar before the entry
    bar = int(np.clip(bar, 0, max(f.bars - 2, 0)))
    return {
        "entry_bar": bar,
        "verse_source": source,
        "reason": reason,
        "pickup_beats": round(float(pickup), 2),
        "vocal_onset_bar": None if onset is None else round(float(onset), 2),
        "earlier_voice_bar": earlier,
        "opening_bars_cut": bar,
        "drums_at_entry": bool(full[bar]),
        "entry_under_fullest_db": round(under_fullest_db(f, bar), 1),
        "phrase_phase": phase,
    }


def choose_entry(song: Song, *, verse_bar: int | None = None) -> dict:
    """The song bar that takes over after the intro (verse 1: ``verse_bar`` from a section map when given, else the
    first sustained sung phrase), with the reason, the pickup before it and the vocal onset."""
    song = match_stems(song)[0]
    return _entry(song, features(song), verse_bar)


def _beats(bar: int, bars: int) -> slice:
    return slice(bar * BEATS, (bar + bars) * BEATS)


def reference_bars(f: Features, entry: int) -> np.ndarray:
    """Eight bars that show the song's groove around the entry: full bars from the entry on, or, if the song is thin
    there (singing before the beat), the full bars nearest to it."""
    if under_fullest_db(f, entry) > THIN_ENTRY_DB:
        entry = _fullest(f, entry)[0]
    level = _bar_db(f.groove)
    full = full_bars(f)
    full &= level > _typical_db(level) - REFERENCE_UNDER_TYPICAL_DB     # a quiet build-up is not the song's groove
    near = np.flatnonzero(full[entry:entry + 3 * REFERENCE_BARS])[:REFERENCE_BARS] + entry
    if len(near) >= REFERENCE_BARS // 2:
        return near
    every = np.flatnonzero(full)
    if len(every):
        return np.sort(every[np.argsort(np.abs(every - entry), kind="stable")][:REFERENCE_BARS])
    return np.arange(entry, min(entry + REFERENCE_BARS, f.bars))


def _references(f: Features, entry: int) -> dict:
    """Levels of the reference bars, and each layer's level where the song plays it fully."""
    bars = reference_bars(f, entry)
    after = (bars[:, None] * BEATS + np.arange(BEATS)).ravel()
    stems = {}
    for s in GROOVE_STEMS:
        near = float(_db(f.stem[s][after].mean()))
        stems[s] = max(near, _typical_db(_bar_db(f.stem[s])) - 6.0)
    drum_bars = f.onset.reshape(-1, BEATS * 4)
    return {"stem": stems, "bands": _db(f.band[after].mean(axis=0)), "mix": float(_db(f.mix[after].mean())),
            "groove": float(_db(f.groove[after].mean())), "bars": bars,
            "after_db": fullness_db(f, entry), "top_db": _fullest(f, entry)[1],
            "hat_floor": float(np.percentile(drum_bars, 95)) - 30.0}


def _cos_distance(a: np.ndarray, b: np.ndarray) -> float:
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    norm = np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1)
    keep = norm > 1e-9
    return (
        float(1.0 - np.mean(np.sum(a[keep] * b[keep], axis=1) / norm[keep]))
        if keep.any()
        else 0.0
    )


def _chord_cost(f: Features, w: int, length: int, entry: int) -> float:
    """Chroma distance of the window to the four bars after (or before) the entry, bar for bar modulo four."""
    costs = []
    for ref in (entry, entry - 4):
        if ref < 0 or ref + 4 > f.bars:
            continue
        target = f.chroma[_beats(ref, 4)]
        reps = np.concatenate([target] * int(np.ceil(length / 4)))
        costs.append(_cos_distance(f.chroma[_beats(w, length)], reps))
    return min(costs) if costs else 0.0


def _steadiness(
    f: Features, w: int, length: int, floor: float
) -> tuple[float, float, float]:
    """(level spread between bars in dB, drum pattern dissimilarity, end fill or crash cost)."""
    bars = _db(f.groove[_beats(w, length)].reshape(length, BEATS).mean(axis=1))
    spread = float(bars.max() - bars.min())
    hits = np.maximum(f.onset[_beats(w, length)].reshape(length, -1), floor)
    hits = hits - hits.mean(axis=1, keepdims=True)
    norm = np.maximum(np.linalg.norm(hits, axis=1), 1e-9)
    typical = np.median(hits, axis=0)
    corr = hits @ typical / (norm * max(np.linalg.norm(typical), 1e-9))
    pattern = (
        float(1.0 - np.clip(corr, -1.0, 1.0).mean()) if np.ptp(typical) > 1.0 else 0.0
    )
    high = _db(f.band[_beats(w, length), 2])
    mid_level = np.median(high)
    crash = max(0.0, float(max(high[0], high[-1]) - mid_level) - 3.0)
    fill = 0.0
    if np.ptp(typical) > 1.0:
        tail, usual = hits[-1, -4:], typical[-4:]
        fill = float(np.mean(np.abs(tail - usual)))
        fill = max(0.0, fill - 3.0)
    return spread, pattern, crash + fill


def _seam_db(song: Song, groove_mono: np.ndarray, w: int, length: int) -> float:
    """Spectral difference between the half beat that ends the window and the half beat that naturally precedes it."""
    half = int(round(song.bar / (BEATS * 2)))
    a, b = song.at(w + length), song.at(w)
    if b - half < 0 or a > len(groove_mono):
        return 0.0
    spec = []
    for end in (a, b):
        power = (
            np.abs(np.fft.rfft(groove_mono[end - half : end] * np.hanning(half))) ** 2
        )
        freq = np.fft.rfftfreq(half, 1.0 / song.rate)
        bins = np.searchsorted(freq, np.geomspace(40.0, 16000.0, 21))
        spec.append(
            _db(np.add.reduceat(power, np.minimum(bins[:-1], len(power) - 1)) / half)
        )
    loud = np.maximum(spec[0], spec[1])
    weight = np.clip(loud - loud.max() + 40.0, 0.0, None)
    return float(np.sum(weight * np.abs(spec[0] - spec[1])) / max(weight.sum(), 1e-9))


def _distance_cost(w: int, length: int, entry: int, missing: float) -> float:
    """Far from the entry costs; the song's own opening (before the entry) does not, and a full one is preferred."""
    if w + length <= entry:
        return -OPENING_BONUS if missing <= 0.0 else 0.0
    return DISTANCE_COST_PER_BAR * min(abs(w - entry), 64)


def score_window(
    f: Features, ref: dict, w: int, length: int, entry: int, phase: int
) -> dict:
    """Badness of one window, every part separate. ``source`` is "mix" or "stems"; ``total`` excludes the seam."""
    sl = _beats(w, length)
    missing = 0.0
    for s, weight in (("drums", 1.0), ("bass", 1.0), ("other", 0.6)):
        if ref["stem"][s] < -55.0:
            continue
        level = float(_db(f.stem[s][sl].mean()))
        missing += weight * min(max(ref["stem"][s] - level - 1.5, 0.0), 20.0)
        bars = _db(f.stem[s][sl].reshape(length, BEATS).mean(axis=1))
        missing += 4.0 * weight * float(np.sum(bars < ref["stem"][s] - 10.0))
    vocal_beats = _db(f.stem["vocals"][sl]) - np.maximum(
        _db(f.groove[sl]), ref["groove"] - 12.0
    )
    residue_max = float(vocal_beats.max())
    source = "mix" if residue_max <= MIX_MAX_VOCAL_DB else "stems"
    bleed = float(_db(f.leak[sl].sum() / max(f.other_mid[sl].sum(), 1e-12)))
    level = float(_db((f.mix if source == "mix" else f.groove)[sl].mean()))
    quiet, loud = INTRO_UNDER_FULLEST_DB
    low = max(ref["after_db"] - INTRO_AROUND_ENTRY_DB, ref["top_db"] - quiet)
    high = max(ref["after_db"] + INTRO_AROUND_ENTRY_DB, ref["top_db"] - loud)
    bands = _db(f.band[sl].mean(axis=0)) - ref["bands"]
    spread, pattern, end = _steadiness(f, w, length, ref["hat_floor"])
    parts = {
        "missing": MISSING_WEIGHT * missing,
        "level": QUIET_SLOPE * max(low - level, 0.0) + LOUD_SLOPE * max(level - high, 0.0),
        "bands": 0.8 * float(np.sum(np.clip(np.abs(bands) - BAND_TOL_DB, 0.0, 15.0)))
        + float(np.sum(np.clip(np.abs(bands) - BAND_LIMIT_DB, 0.0, None)))
        + BASS_SLOPE * max(abs(float(bands[0])) - BASS_LIMIT_DB, 0.0),
        "vocal": (
            -MIX_BONUS
            if source == "mix"
            else STEM_VOCAL_SLOPE
            * max(float(np.percentile(vocal_beats, 90)) - STEM_VOCAL_FREE_DB, 0.0)
            + 0.3 * max(bleed - BLEED_FREE_DB, 0.0)
        ),
        "steady": max(spread - 1.0, 0.0) + 8.0 * pattern + 0.8 * end,
        "chords": 12.0 * _chord_cost(f, w, length, entry),
        "place": _distance_cost(w, length, entry, missing)
        + OFF_PHRASE_COST[(w - phase) % 4]
        + LENGTH_COST.get(length, 0.0),
    }
    return {
        "window_bar": w,
        "window_bars": length,
        "source": source,
        "total": float(sum(parts.values())),
        "parts": {k: round(float(v), 2) for k, v in parts.items()},
        "vocal_max_db": round(residue_max, 1),
        "vocal_db": round(
            float(_db(f.stem["vocals"][sl].mean()) - _db(f.groove[sl].mean())), 1
        ),
        "bleed_db": round(bleed, 1),
        "bass_db": round(float(bands[0]), 1),
        "under_fullest_db": round(ref["top_db"] - level, 1),
        "over_entry_db": round(level - ref["after_db"], 1),
    }


def _assemble(parts: list, song: Song) -> np.ndarray:
    """``parts`` of ``(audio, first frame, bars)`` one after another; part k starts at ``round(bars before it)``.

    At each join that the audio does not itself continue, what sounds crossfades into what naturally precedes the next
    part; the fade ends ``WRAP_LEAD_MS`` before the bar line, so the downbeat attack is the song's own."""
    step = int(round(DECLICK_JOIN_MS * 1e-3 * song.rate))
    total = int(round(sum(bars for *_, bars in parts) * song.bar))
    out = np.zeros((total, parts[0][0].shape[1]), np.float32)
    done, previous = 0.0, None
    for x, start, bars in parts:
        a, b = int(round(done * song.bar)), min(int(round((done + bars) * song.bar)), total)
        done += bars
        lead = int(round(WRAP_LEAD_MS * 1e-3 * song.rate))
        early = 0
        if previous is not None:  # the cut goes before a hit that either side plays ahead of its line
            early = max(early_hit(song.stems["drums"], song.rate, at) for at in (start, previous[1]))
            lead = max(lead, early + int(round(SEAM_MARGIN_MS * 1e-3 * song.rate))) if early else lead
        lead = min(lead, start)
        fade = min(int(round(WRAP_FADE_MS * 1e-3 * song.rate)), start - lead)     # only audio that exists
        if fade < int(round(MIN_FADE_MS * 1e-3 * song.rate)):
            fade = lead = 0                                  # nothing precedes: only the step is smoothed
        elif np.mean(x[start - lead - fade : start - lead] ** 2) < NEAR_SILENT * np.mean(x[start : start + fade] ** 2):
            fade = int(round(MIN_FADE_MS * 1e-3 * song.rate)) if early else 0   # silence precedes: fading into that
            lead = lead if early else 0                                          # would cut a hole; an early hit stays
        piece = x[start : start + b - a]
        out[a : a + len(piece)] = piece
        continues = previous is not None and previous[0] is x and abs(previous[1] - start) <= 1
        previous = (x, start + b - a)
        if not a or continues:
            continue
        if fade:
            up = np.sin(0.5 * np.pi * np.linspace(0.0, 1.0, fade, dtype=np.float32)) ** 2    # equal gain
            f0, f1 = a - lead - fade, a - lead
            out[f0:f1] = out[f0:f1] * (1.0 - up)[:, None] + x[start - lead - fade : start - lead] * up[:, None]
            out[f1:a] = x[start - lead : start]
        else:                                                # bend the last samples to meet the downbeat: no dip
            ramp = np.linspace(0.0, 1.0, step, dtype=np.float32)[:, None] ** 2
            out[a - step : a] += (out[a] - out[a - 1]) * ramp
    return out


def render_loop(x: np.ndarray, song: Song, window_bar: int, window_bars: int, n_bars: int) -> np.ndarray:
    """``window_bars`` of ``x`` from ``window_bar``, repeated to exactly ``round(n_bars * song.bar)`` frames."""
    reps = int(np.ceil(n_bars / window_bars))
    start = song.at(window_bar)
    need = start + int(np.ceil(window_bars * song.bar)) + 1
    if need > len(x):
        x = np.pad(x, ((0, need - len(x)), (0, 0)))
    bars = [min(window_bars, n_bars - k * window_bars) for k in range(reps)]
    return _assemble([(x, start, n) for n in bars], song)


def render_like(x: np.ndarray, song: Song, groove: Groove) -> np.ndarray:
    """``x`` (the mix, a stem, any array on the song's clock) laid out bar for bar as ``groove``'s intro is."""
    parts = []
    for w, length, source in groove.report["segments"]:
        start = song.at(groove.entry_bar) - int(round(length * song.bar)) if source == "lead" else song.at(w)
        start = max(start, 0)
        need = start + int(np.ceil(length * song.bar)) + 1
        parts.append((np.pad(x, ((0, need - len(x)), (0, 0))) if need > len(x) else x, start, length))
    return _assemble(parts, song)


def voice_left(audio: np.ndarray, voice: np.ndarray, rate: int) -> float:
    """The most voice any short stretch of ``audio`` holds (``stem_clean.residue_db`` over ``VOICE_LEFT_S``, both channels
    together: the finished file is read that way), dB."""
    audio, voice = (_mono(x)[:, None] for x in (audio, voice))
    size, step = int(VOICE_LEFT_S * rate), int(VOICE_LEFT_STEP_S * rate)
    last = max(len(audio) - size, 0)
    return max(stem_clean.residue_db(audio[a : a + size], voice[a : a + size], rate) for a in (*range(0, last, step), last))


def beat_under(song: Song, groove: Groove) -> dict:
    """The beat for an intro and the verse after it: ``dict(intro=, song=, report=)``. ``intro`` is added to
    ``groove.audio``, ``song`` (as long as the song, on its clock) to the song from the entry on. Call it with the
    song ``match_stems`` returns. All zeros when no bar needs a beat."""
    report = groove.report
    held = [w + i for w, length, _ in report["segments"] for i in range(int(length))]
    bars = sorted({held[i] for i in report["needs_beat_bars"]} | set(report["verse_needs_beat_bars"]))
    zero = np.zeros_like(groove.audio)
    if not bars:
        return {"intro": zero, "song": np.zeros((len(song.mix), 2), np.float32), "report": {"runs": []}}
    under = beat_layer.underlay(song, bars, phase_bar=groove.entry_bar)
    layer = under["audio"]      # the song's own places: the made beat listens to it there; the intro is rendered without that
    intro = render_like(under.get("plain", layer), song, groove) if report["needs_beat_bars"] else zero
    if report["needs_beat_bars"]:
        carried = beat_layer.carry_through_stops(intro, groove.audio, song, held)
        if carried:
            under["report"]["beats_carried_through_stops"] = carried
    if _drumless(beat_layer.drum_states(song)):
        _carry_music(layer, song, groove, under["report"])
    return {"intro": intro, "song": layer, "report": under["report"]}


CARRY_LEAD_S = 0.06  # more than ``groove_build.beat_from_entry`` keeps before the entry


def _carry_music(layer: np.ndarray, song: Song, groove: Groove, report: dict) -> None:
    """A song without drums may start its entry bar in silence, where a made beat leaves holes between its hits. The
    intro's own music then goes on (its repeat) into ``layer`` until the song sounds, fading out over half a beat. It is
    under way at the entry, not started there: the join has left the intro by then, and a start on the line would click."""
    beat = int(round(song.bar / BEATS))
    at, frame = song.at(groove.entry_bar), int(0.01 * song.rate)
    heard = _mono(song.mix[at : at + int(round(song.bar))])
    level = _db(np.mean(np.square(heard[: len(heard) // frame * frame].reshape(-1, frame)), axis=1))
    loud = np.flatnonzero(level > _measured_db(song.mix) - LEAD_SILENT_DB)
    silent = (loud[0] if len(loud) else len(level)) * frame
    if silent < beat / 2:
        return
    n = min(silent + beat // 2, len(groove.audio), len(layer) - at)
    tail = groove.audio[:n].copy()
    tail[silent:] *= np.linspace(1.0, 0.0, len(tail) - silent, dtype=np.float32)[:, None]
    layer[at : at + n] += tail
    lead = min(at, int(CARRY_LEAD_S * song.rate), len(groove.audio))
    if lead:
        layer[at - lead : at] += groove.audio[-lead:]
    report["music_carried_s"] = round(n / song.rate, 2)


def _bed_window(ph: "_Phrases") -> int | None:
    """The first full, unsung 4-bar phrase on the entry's phrase line whose chords fit; else the best-fitting one."""
    e, f = ph.entry, ph.f
    full = [w for w in range(e % 4, f.bars - 3, 4) if ph.states[w : w + 4] == ["full"] * 4]
    unsung = [w for w in full if not ph.voiced[w : w + 4].any()]
    fits = []
    for w in unsung or full:
        shifts = shift_scores(f, list(range(w, w + 4)) * 2, e)
        margin = float(shifts[0] - shifts[1:].max())
        if margin >= -CHORD_TIE and w >= e:
            return w
        fits.append((margin, -w, w))
    return max(fits)[2] if fits else None


def _bar_levels(song: Song, x: np.ndarray) -> np.ndarray:
    mono = _mono(x)
    edges = [int(round(i * song.bar)) for i in range(int(round(len(mono) / song.bar)) + 1)]
    return np.array([float(_db(np.mean(np.square(mono[a:b], dtype=np.float64)))) for a, b in zip(edges[:-1], edges[1:])])


def fallen_bars(levels: np.ndarray) -> list[int]:
    """The bars at the end of an opening that has fallen apart (two or more; else none)."""
    usual = float(np.median(levels[: len(levels) // 2]))
    if levels[-1] > usual - FALLS_AWAY_DB:
        return []
    first = len(levels) - 1
    while first > len(levels) // 2 and levels[first - 1] < usual - FALLEN_DB:
        first -= 1
    return list(range(first, len(levels))) if len(levels) - first >= 2 else []


def _lift_quiet(ph: "_Phrases", groove: Groove) -> Groove | None:
    """An own opening whose music (the beat aside) is too quiet to be recognised or mixed: raise it, then lay the
    song's own bass and music under it. None when neither is enough (the caller takes a loop instead)."""
    song, n, e = ph.song, groove.n_bars, ph.entry
    first = _fullest(ph.f, e)[0]
    full = song.stems["bass"] + song.stems["other"]
    top = float(_db(np.mean(np.square(_mono(full[song.at(first) : song.at(first + FULLNESS_BARS)]), dtype=np.float64))))
    music = groove.layers["bass"] + groove.layers["other"]      # instrumental: a lone voice is not the opening's music
    under = top - _bar_levels(song, music)
    beat = beat_under(song, groove)
    verse = slice(song.at(e), song.at(e + 1))
    first_bar = float(_db(np.mean(np.square(_mono(song.mix[verse] + beat["song"][verse]), dtype=np.float64))))

    def step(x: np.ndarray) -> float:                        # from intro bar 8 to verse bar 1, beat included
        return round(first_bar - float(_bar_levels(song, x + beat["intro"])[-1]), 1)

    info = {"action": "none", "gain_db": 0.0, "bed_bar": None, "under_before_db": [round(float(v), 1) for v in under],
            "step_before_db": step(groove.audio)}
    info |= {"under_after_db": info["under_before_db"], "step_after_db": info["step_before_db"]}
    groove.report["quiet_opening"] = info
    triggered = int((under > QUIET_UNDER_DB).sum()) > n // 2
    total = len(groove.audio)
    env = np.ones(total, np.float32)
    gain = 0.0
    raise_bars = triggered & (under > QUIET_UNDER_DB) & (under <= NEAR_EMPTY_UNDER_DB)  # silence and noise stay
    if float(np.median(under)) <= NEAR_EMPTY_UNDER_DB and raise_bars.any():
        gain = float(min(np.median(under[raise_bars]) - QUIET_UNDER_DB + 1.0, QUIET_LIFT_DB))
        for i in np.flatnonzero(raise_bars):
            env[int(round(i * song.bar)) : int(round((i + 1) * song.bar))] = 10 ** (gain / 20)
        fade = int(round(song.bar / BEATS))
        env = np.convolve(np.pad(env, fade, mode="edge"), np.ones(fade, np.float32) / fade, "same")[fade:-fade]
        pickup = int(round((ph.pickup + PICKUP_PAD_BEATS) * song.bar / BEATS)) if ph.pickup else 0
        end, back = total - pickup, int(round(song.bar / 2))     # back at its own level for the switch and the pickup
        env[end - back : end] = 1.0 + (env[end - back : end] - 1.0) * np.linspace(1.0, 0.0, back, dtype=np.float32)
        env[end:] = 1.0
        env = env.astype(np.float32)
        info |= {"action": "raised", "gain_db": round(gain, 1)}
    added = {k: groove.layers[k] * (env - 1.0)[:, None] for k in ("bass", "other")}
    under = top - _bar_levels(song, music * env[:, None])
    want = np.zeros(n)                                        # how much of the borrowed music each bar gets
    if triggered and int((under > QUIET_UNDER_DB).sum()) > n // 2:
        want = np.clip((under - QUIET_UNDER_DB + 3.0) / 3.0, 0.0, 1.0)
    silent = under > SILENT_BAR_DB
    fallen = [] if triggered else fallen_bars(_bar_levels(song, groove.audio + beat["intro"]))
    if fallen:                              # finishing hands it over to the raise and the music, if the file gains by it
        info |= {"fallen_bars": fallen, "fallen_bed_bar": _bed_window(ph)}
    stop = bool(silent[n - 1] and not silent[n - 2])          # the song's own one-bar stop before the voice
    if stop:
        silent[n - 1] = False
    if not triggered:                                         # only a long gap, or that stop copied further back
        bars = [w + i for w, length, _ in groove.report["segments"] for i in range(int(length))]
        keep = np.zeros(n, bool)
        for i in np.flatnonzero(silent):
            run = 1 + next((k for k, x in enumerate(silent[i + 1 :]) if not x), n - i - 1)
            run += next((k for k, x in enumerate(silent[:i][::-1]) if not x), i)
            keep[i] = run > BREAK_BARS or (stop and bars[i] == bars[n - 1])
        silent &= keep
    fill = bool(silent[want == 0].any())
    want[silent] = 1.0
    if not want.any() and not gain:
        return groove
    w = _bed_window(ph) if want.any() else None
    if want.any() and w is None and triggered:
        return None
    if w is not None:
        bed = {s: render_loop(x, song, w, 4, n) for s, x in (("bass", song.stems["bass"]), ("other", song.melody))}
        level = float(_db(np.mean(np.square(_mono(bed["bass"] + bed["other"]), dtype=np.float64))))
        ramp = np.zeros(total, np.float32)
        for i, q in enumerate(want):
            ramp[int(round(i * song.bar)) : int(round((i + 1) * song.bar))] = q
        fade = int(round(song.bar / BEATS / 2))              # in and out on the bar lines
        ramp = np.convolve(np.pad(ramp, fade, mode="edge"), np.ones(fade, np.float32) / fade, "same")[fade:-fade]
        ramp = ramp.astype(np.float32)
        ramp[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        ramp *= np.float32(min(10 ** ((top - BED_UNDER_DB - level) / 20), 10 ** (QUIET_LIFT_DB / 20)))
        for s, x in bed.items():
            added[s] = added.get(s, 0.0) + x * ramp[:, None]
        under = top - _bar_levels(song, music + sum(added.values()))
        action = "raised+bed" if gain else "bed"
        info |= {"action": action + ("+fill" if fill and triggered else "") if triggered else "fill", "bed_bar": w,
                 "filled_bars": [int(i) for i in np.flatnonzero(want)]}
        if triggered and int((under > QUIET_UNDER_DB).sum()) > n // 2:
            return None
    last = int(round((n - 1) * song.bar))
    for keep in (1.0, 0.75, 0.5, 0.25, 0.0):                  # what was added gives way in bar 8 if it leaves a hole
        taper = np.ones(total, np.float32)
        taper[last:] = np.linspace(1.0, keep, total - last, dtype=np.float32)
        audio = groove.audio + sum(added.values()) * taper[:, None]
        if step(audio) >= min(-HOLE_DB, info["step_before_db"]):
            break
    layers = {k: (v + added[k] * taper[:, None] if k in added else v) for k, v in groove.layers.items()}
    info |= {"under_after_db": [round(float(v), 1) for v in top - _bar_levels(song, layers["bass"] + layers["other"])],
             "step_after_db": step(audio), "kept_in_bar_8": keep}
    return replace(groove, audio=audio.astype(np.float32), layers=layers)


def _measured_db(x: np.ndarray) -> float:
    return float(_db(np.mean(np.square(_mono(x), dtype=np.float64))))


def _measure(song: Song, x: np.ndarray) -> tuple[np.ndarray, float]:
    mono = _mono(x)
    edges = np.array([0, len(mono)])
    return _db(_bands(mono, song.rate, edges)[0]), float(_db(_power(mono, edges)[0]))


def _levels(song: Song, audio: np.ndarray, bars: np.ndarray) -> dict:
    """The rendered loop against ``bars`` of the song: bands against its instrumental, total against its mix."""
    spans = [slice(song.at(int(b)), song.at(int(b) + 1)) for b in bars]
    bands, total = _measure(song, audio)
    instrumental = song.instrumental
    inst = _measure(song, np.concatenate([instrumental[s] for s in spans]))[0]
    mix = _measure(song, np.concatenate([song.mix[s] for s in spans]))[1]
    return {**{name: round(float(v), 1) for name, v in zip(BANDS, bands - inst)}, "total_vs_song": round(total - mix, 1)}


def _drumless(states: list[str]) -> bool:
    """The song has no drums of its own anywhere (beat_layer.drum_states)."""
    return bool(states) and all(s == "none" for s in states)


def _unusable(f: Features, best: dict, drumless: bool = False) -> str | None:
    """Why the loop cannot carry the intro; None when it can. A drumless song's loop is its own music: a window
    without drums is what there is, and beat_under lays the made beat under it."""
    sl = _beats(best["window_bar"], best["window_bars"])
    if not drumless and float(_db(f.stem["drums"][sl].mean()) - _db(f.groove[sl].mean())) < NO_DRUMS_DB:
        return "the best window has no drums to speak of"
    if best["parts"]["missing"] >= MISSING_WEIGHT * SPARSE_BADNESS:
        return "the song never plays a full enough groove: the best window is missing layers"
    return None


def shift_scores(f: Features, intro: list[int], entry: int) -> np.ndarray:
    """How well the intro's bars (song bar numbers, in order) fold onto the eight bars from the entry when moved by 0,
    1, 2 and 3 bars. Bar 1 of the intro is at its place in the chord cycle when shift 0 is the largest."""
    ref = [min(entry + i, f.bars - 1) for i in range(min(16, max(f.bars - entry, 8)))]
    c = np.concatenate((f.half[intro], f.half_mix[ref])).astype(float)
    c = c - c.mean(axis=(0, 1), keepdims=True)
    c /= np.linalg.norm(c, axis=2, keepdims=True) + 1e-9
    n = len(intro)
    after = c[n : n + 8]
    out = []
    for shift in range(4):
        sims = [float((c[i] * after[((i + shift) % 4 + 4 * k) % len(after)]).sum(axis=1).mean())
                for i in range(n) for k in range(2)]
        out.append(float(np.mean(sims)))
    return np.array(out)


def _spectrum(x: np.ndarray, a: int) -> np.ndarray:
    seg = x[max(a, 0) : max(a, 0) + CROP_WINDOW]
    seg = np.pad(seg, (0, CROP_WINDOW - len(seg)))
    return np.abs(np.fft.rfft(seg * np.hanning(CROP_WINDOW))) * 4.0 / CROP_WINDOW


def _held(x: np.ndarray, t: int, rate: int) -> list[tuple[int, float]]:
    """(bin, amplitude) of the partials that sound on both sides of frame ``t``: notes held across it."""
    gap = int(0.005 * rate)
    if t - CROP_WINDOW - gap < 0:
        return []
    before, after = _spectrum(x, t - CROP_WINDOW - gap), _spectrum(x, t + gap)
    lo, hi = int(150 * CROP_WINDOW / rate), int(4000 * CROP_WINDOW / rate)
    mid = before[lo:hi]
    peaks = np.flatnonzero((mid[1:-1] > mid[:-2]) & (mid[1:-1] >= mid[2:]) & (mid[1:-1] > 0.1 * mid.max(initial=0.0))) + lo + 1
    out = []
    for k in peaks:
        ratio = after[k - 1 : k + 2].max() / max(before[k], 1e-12)
        if CROP_HELD[0] <= ratio <= CROP_HELD[1]:
            out.append((int(k), float(before[k])))
    return out


def _lost(held: list, other_side: np.ndarray) -> float:
    return float(sum(amp**2 for k, amp in held if other_side[k - 1 : k + 2].max() < CROP_GONE * amp))


def crop_db(x: np.ndarray, groove: np.ndarray, rate: int, joins: list[tuple[int | None, int]]) -> float:
    """The worst held melody that the joins cut off, in dB against the groove there. ``joins`` are (end of what was
    playing, start of what follows) as frames of the song; an end of None is the file's first frame. A note the song
    holds past the end must go on after the start, and a note already held into the start must have been sounding.

    At the file's first frame only a tail counts: a note held from before that is gone half a second later."""
    worst = 1e-12
    gap = int(0.005 * rate)
    floor = 0.3 * float(np.mean(np.square(groove, dtype=np.float64)))   # 10 dB under the song: silence divides nothing
    for end, start in joins:
        level = max(float(np.sum(_spectrum(groove, start + gap) ** 2)), floor) + 1e-12
        if end is None:
            lost = _lost(_held(x, start, rate), _spectrum(x, start + rate // 2))     # a tail that dies at once
        elif abs(end - start) <= 1:
            continue
        else:
            lost = max(_lost(_held(x, end, rate), _spectrum(x, start + gap)),
                       _lost(_held(x, start, rate), _spectrum(x, end - CROP_WINDOW - gap)))
        worst = max(worst, lost / level)
    return float(10.0 * np.log10(worst))


def _voice_not_leak(f: Features, loud: np.ndarray, entry: int) -> np.ndarray:
    """``loud`` bars whose vocal stem is not far under the other stem. The opening's loud bars are first judged
    together: when they are far under as a whole, it is the separator's leak and no bar of it counts."""
    voice = f.stem["vocals"].reshape(-1, BEATS).sum(axis=1)
    other = f.stem["other"].reshape(-1, BEATS).sum(axis=1)
    heard = loud & (_db(voice) - _db(other) > -LEAK_UNDER_OTHER_DB)
    opening = np.flatnonzero(loud[:entry])
    if len(opening) and _db(voice[opening].sum()) - _db(other[opening].sum()) <= -LEAK_UNDER_OTHER_DB:
        heard[:entry] = False
    return heard


class _Phrases:
    """The intro candidates of one song and how each is rendered."""

    def __init__(self, song: Song, f: Features, entry: dict, n_bars: int, opening_from: int = 0):
        self.song, self.f, self.n = song, f, n_bars
        self.first = opening_from                                  # the song's own opening starts here (after a scene)
        self.after_scene = opening_from > 0
        self.entry = entry["entry_bar"]
        self.pickup = entry["pickup_beats"]
        self.ref = _references(f, self.entry)
        ref_groove = np.maximum(_db(f.groove), self.ref["groove"] - 12.0)
        self.voiced = (_db(f.stem["vocals"]) - ref_groove > MIX_MAX_VOCAL_DB).reshape(-1, BEATS).any(axis=1)
        pickup_from = self.entry * BEATS - (int(np.ceil(self.pickup + PICKUP_PAD_BEATS)) if self.pickup else 0)
        loud = _db(f.stem["vocals"]) - ref_groove > OPENING_VOICE_DB
        loud[max(pickup_from, 0) : self.entry * BEATS] = False         # the pickup belongs to verse 1: it stays
        self.loud = loud.reshape(-1, BEATS).any(axis=1)
        self.heard = _voice_not_leak(f, self.loud, self.entry)
        self.instrumental = song.instrumental                    # measured
        self.voiceless_song = song.voiceless                      # heard
        self.other = _mono(song.stems["other"])
        self.groove_mono = _mono(self.instrumental)
        self.mix_mono = _mono(song.mix)
        self.present = {s: _bar_db(f.stem[s]) > _typical_db(_bar_db(f.stem[s])) - ACTIVE_UNDER_TYPICAL_DB[s]
                        for s in GROOVE_STEMS}
        self.states = beat_layer.drum_states(song)               # the one definition of a bar with a beat
        self.windows: dict = {}
        self.tier_o = False

    def faint_voices(self) -> np.ndarray:
        """Opening bars with a voice far under the instruments that is still too much for the intro: the vocal stem
        explains more of the mix than the file may hold (``VOICE_LEFT_DB``), and it is not a part of the instruments
        (the other stem explains next to none of it)."""
        song, out = self.song, np.zeros(self.f.bars, bool)
        stop = song.at(self.entry) - int(round((self.pickup + PICKUP_PAD_BEATS) * song.bar / BEATS)) if self.pickup else song.at(self.entry)
        for b in np.flatnonzero(self.loud[: self.entry] & ~self.heard[: self.entry]):
            a, c = max(song.at(b), 0), min(song.at(b + 1), stop)
            if c - a < song.bar / BEATS:
                continue
            voice = song.stems["vocals"][a:c]
            out[b] = (stem_clean.residue_db(song.mix[a:c], voice, song.rate) > VOICE_LEFT_DB
                      and stem_clean.residue_db(voice, song.stems["other"][a:c], song.rate) < SPLIT_STEM_DB)
        return out

    def scored(self, w: int, length: int) -> dict:
        if (w, length) not in self.windows:
            self.windows[w, length] = score_window(self.f, self.ref, w, length, self.entry, self.entry % 4)
        return self.windows[w, length]

    def carries(self, w: int, length: int) -> bool:
        """Drums and bass play through these bars (a short gap, the song's own build-up, is allowed)."""
        sl = slice(w, w + length)
        return (sum(x != "full" for x in self.states[sl]) <= LEAD_DRUM_GAPS
                and int((~self.present["bass"][sl]).sum()) <= LEAD_BASS_GAPS)

    def loop(self, w: int, length: int, source: str | None = None) -> tuple:
        return (w, length, source or ("stems" if self.voiced[w : w + length].any() else "mix"))

    def own(self, w: int, length: int) -> tuple:
        """A run that extends the song's opening: the mix, but for the bars with a voice."""
        return (w, length, "open")

    def candidates(self) -> list[tuple[str, list]]:
        e, n, f = self.entry, self.n, self.f
        out = []
        if e >= n and self.carries(e - n, n):
            out.append(("a", [(e - n, n, "lead")]))
        half = n - 4
        if n == 8 and e >= 4 and self.carries(e - 4, 4):
            out.append(("b", [self.loop(e - 4, 4), (e - 4, 4, "lead")]))
            others = [w for w in range(e % 4, f.bars - half + 1, 4) if w + half <= e - 4 or w >= e]
            others = sorted((w for w in others if not self.voiced[w : w + half].any()),
                            key=lambda w: self.scored(w, half)["total"])
            out += [("b", [self.loop(w, half), (e - 4, 4, "lead")]) for w in others[:2]]
        lengths = [k for k in (4, 8) if n % k == 0]
        for k in lengths:
            for w in range(e % 4, f.bars - k + 1, 4):
                later = w + k                                # a verse or chorus that starts after this window
                leads = (later > e and later < f.bars - 4 and self.voiced[later] and not self.voiced[w:later].any()
                         and shift_scores(f, list(range(later, later + 4)) * 2, e)[0] > 0.3)
                out.append(("c" if leads else "d", [self.loop(w, k)] * (n // k)))
        return out

    def music_from(self) -> int:
        """The first bar of the opening in which the song's own music sounds (the entry where none does). Before it a bar
        lies ``NEAR_EMPTY_UNDER_DB`` or more under the opening's loudest, or under ``SILENCE_DBFS``: silence before the
        music is not the opening, and those bars are never played."""
        song = self.song
        music = song.stems["drums"] + song.stems["bass"] + song.stems["other"]
        levels = []
        for b in range(self.first, self.entry):
            part = music[max(song.at(b), 0) : max(song.at(b + 1), 0)]
            levels.append(_measured_db(part) if len(part) else FLOOR_DB)
        floor = max(max(levels, default=FLOOR_DB) - NEAR_EMPTY_UNDER_DB, SILENCE_DBFS)
        return next((self.first + i for i, level in enumerate(levels) if level > floor), self.entry)

    def opening(self) -> list | None:
        """Segments made of the song's own opening, ending with its bars straight into verse 1; None without one.

        The whole intro is the opening's last ``n`` bars. A shorter one is put behind a run of its own bars (the same
        place in the 4-bar cycle). Two bars are repeated. Three make 4-bar phrases by playing the first bar twice:
        1 1 2 3, 1 1 2 3. One bar cannot make a phrase: None, the caller takes a loop."""
        n = self.n
        sounds = self.music_from()
        if sounds > max(self.first, self.entry - n):    # the intro would hold silence: the opening starts where it sounds
            self.first = sounds
        o = self.first
        e = self.entry - o                              # bars the opening has
        if e < 2:
            return None
        self.heard |= self.faint_voices()
        lead = (o, min(e, n), "lead")
        if e >= n:
            return [(self.entry - n, n, "lead")]
        if e == 2:
            return [self.own(o, 2)] * ((n - 2) // 2) + [lead]
        if e == 3 and n == 8:
            return [self.own(o, 1), self.own(o, 3), self.own(o, 1), lead]
        missing = n - e
        block = min(missing, e)
        choices = []
        for start in range(0, e - block + 1):
            out = [self.own(o + (start + k) % e, 1) for k in range(missing - block)]
            out = [self.own(o + start, block)] + out + [lead]
            c = self.evaluate("o", out)
            margin = c["shifts"][0] - max(c["shifts"][1:])
            in_step = start == (e - n) % 4              # the same place in the four-bar cycle
            choices.append(((c["cropped"], not in_step, not c["phrase_ok"], -margin), out))
        return min(choices, key=lambda x: x[0])[1]

    def loops(self) -> list[dict]:
        """The loop candidates, best first, when there is no opening to use. Bars nobody sings on are preferred: where
        no 4 or 8 bar phrase is free of voice, a 2-bar one repeated goes before sung bars with the voice taken out."""
        ranked = [c for c in self.ranked() if min(w for w, *_ in c["segments"]) >= self.first]
        if self.after_scene:                            # after a scene the bars at verse 1 are the song
            return ranked
        unsung = [c for c in ranked
                  if c["phrase_ok"] and not any(self.heard[w : w + k].any() for w, k, _ in c["segments"])]
        whole = [c for c in unsung if not c["cropped"]]
        if whole:
            return whole
        two = [self.evaluate("d", [self.loop(w, 2)] * (self.n // 2))
               for w in range(self.entry % 2, self.f.bars - 1, 2)
               if not self.heard[w : w + 2].any() and self.states[w : w + 2] == ["full"] * 2]
        two = sorted((c for c in two if c["phrase_ok"]), key=lambda c: (c["cropped"], not c["level_ok"], c["total"]))
        if two and not two[0]["cropped"]:
            return two[:1] + ranked
        return unsung or two[:1] + ranked

    def needs_beat(self, segments: list) -> list[int]:
        """Intro bars (0 = first) whose song bars have no drum beat."""
        bars = [w + i for w, length, _ in segments for i in range(int(length))]
        return [i for i, b in enumerate(bars) if self.states[b] != "full"]

    def verse_needs_beat(self) -> list[int]:
        """Song bars from the entry that get the made beat. The song decides: up to where its own drums come in and stay
        (two bars in a row), and no further than the first chorus of the section map. A song whose drums say nothing (none
        anywhere) takes that chorus; when the map doubts its verse 1, at most ``DRUMLESS_VERSE_BARS`` of it."""
        found = self.song.report.get("song_map") or {}
        chorus = [x["start_bar"] for x in found.get("sections") or [] if x["label"] == "chorus" and x["start_bar"] > self.entry]
        sure = (found.get("verse1_confidence") or 0.0) >= VERSE_SURE
        cap = min(chorus) if chorus else None       # a doubted map may shorten the beat, never lengthen it
        if _drumless(self.states):
            drums = beat_layer.low_drums_enter(self.song, self.entry)
            most = cap if cap is not None and sure else min(cap or self.f.bars, self.entry + DRUMLESS_VERSE_BARS)
            end = drums if drums is not None else most
        else:
            end = self.entry
            while end < self.f.bars and self.states[end : end + 2] != ["full", "full"][: self.f.bars - end]:
                end += 1
        if cap is not None:
            end = min(end, cap)
        return list(range(self.entry, min(end, self.f.bars)))

    def replaced_bars(self, segments: list) -> list[int]:
        """Intro bars of the song's opening that are played without their voice."""
        bars = [(w + i, source) for w, length, source in segments for i in range(int(length))]
        early = self.pickup_bars()
        return [i for i, (b, source) in enumerate(bars) if self.heard[b] or (source == "open" and b in early)]

    def pickup_bars(self) -> range:
        """Song bars before verse 1 that hold some of its pickup."""
        if not self.pickup:
            return range(0)
        return range(self.entry - int(np.ceil((self.pickup + PICKUP_PAD_BEATS) / BEATS)), self.entry)

    def voiceless(self, gone: np.ndarray) -> np.ndarray:
        """The instrumental, cleaned further in the bars taken from it (``gone``) where the voice can still be heard:
        first ``stem_clean.clean_instrumental``, then, if that is not enough, the cancellation of its leak."""
        song, out = self.song, self.voiceless_song
        fade = int(round(WRAP_FADE_MS * 1e-3 * song.rate))
        for b in range(self.entry):
            a, c = max(song.at(b), 0), song.at(b + 1)
            if c - a < 2 or gone[a:c].mean() < 0.05:
                continue
            voice = song.stems["vocals"][a:c]
            if stem_clean.residue_db(out[a:c], voice, song.rate) <= VOICE_LEFT_DB:
                continue
            lo, hi = max(a - fade, 0), min(c + fade, len(song.mix))
            made = stem_clean.cancel_leak(out[lo:hi], song.stems["vocals"][lo:hi]) if song.played else None
            if made is None or stem_clean.residue_db(made[a - lo : c - lo], voice, song.rate) > VOICE_LEFT_DB:
                made = stem_clean.clean_instrumental(song.mix, song.stems, song.rate, lo, hi, song.bar)["audio"]
            if stem_clean.residue_db(made[a - lo : c - lo], voice, song.rate) > VOICE_LEFT_DB:
                made = stem_clean.cancel_leak(made, song.stems["vocals"][lo:hi])
            if out is self.voiceless_song:
                out = out.copy()
            up = np.ones(hi - lo, np.float32)
            up[: a - lo] = np.linspace(0.0, 1.0, a - lo, dtype=np.float32)
            up[c - lo :] = np.linspace(1.0, 0.0, hi - c, dtype=np.float32)
            out[lo:hi] += (made - out[lo:hi]) * up[:, None]
        return out

    def open_mix(self, repeat: bool = False) -> np.ndarray:
        """The untouched mix, but for the whole bars before verse 1 where a voice is heard: those are instrumental.

        The pickup stays where the opening runs into verse 1. A ``repeat`` of those bars earlier in the intro is
        instrumental there: verse 1's first notes are not sung before their place."""
        cache = "_again" if repeat else "_open"
        if not hasattr(self, cache):
            song = self.song
            fade = int(round(WRAP_FADE_MS * 1e-3 * song.rate))
            gone = np.zeros(len(song.mix), np.float32)
            for b in np.flatnonzero(self.heard[: self.entry]):
                gone[max(song.at(b) - fade, 0) : song.at(b + 1) - fade] = 1.0
            pickup = song.at(self.entry) - int(round((self.pickup + PICKUP_PAD_BEATS) * song.bar / BEATS))
            if repeat and self.pickup:
                gone[max(pickup - fade // 2, 0) : song.at(self.entry)] = 1.0
            gone = np.convolve(gone, np.ones(fade, np.float32) / max(fade, 1), "same")[:, None].astype(np.float32)
            if self.pickup and not repeat:                              # untouched from just before the pickup
                gone[max(pickup, 0) :] = 0.0
            gone[song.at(self.entry) :] = 0.0
            setattr(self, cache, song.mix + (self.voiceless(gone[:, 0]) - song.mix) * gone)
        return getattr(self, cache)

    def parts(self, segments: list, stem: str | None) -> list:
        """(audio, first frame, bars) of every segment for the whole intro (``stem`` None) or for one layer."""
        song, out = self.song, []
        for w, length, source in segments:
            if source == "lead":
                start = max(song.at(self.entry) - int(round(length * song.bar)), 0)
            else:
                start = song.at(w)
            if stem is not None:
                x = song.stems[stem]
            elif source == "open" or (source == "lead" and self.tier_o):
                x = self.open_mix(repeat=source == "open")
            elif source == "mix" or (source == "lead" and not self.voiced[w : w + length].any()):
                x = song.mix
            elif source == "lead":
                x = self.lead_in()
            else:
                x = self.voiceless_song
            need = start + int(np.ceil(length * song.bar)) + 1
            if need > len(x):
                x = np.pad(x, ((0, need - len(x)), (0, 0)))
            out.append((x, start, length))
        return out

    def lead_in(self) -> np.ndarray:
        """The instrumental, turning into the untouched mix just before the vocal pickup (the entry without one)."""
        if not hasattr(self, "_lead"):
            song = self.song
            beat = song.bar / BEATS
            at = song.at(self.entry) - int(round((self.pickup + PICKUP_PAD_BEATS) * beat if self.pickup else 0))
            n = int(round(WRAP_FADE_MS * 1e-3 * song.rate))
            x = self.voiceless_song.copy()
            a = max(at - n, 0)
            up = np.linspace(0.0, 1.0, at - a, dtype=np.float32)[:, None]
            x[a:at] = x[a:at] * (1.0 - up) + song.mix[a:at] * up
            x[at:] = song.mix[at:]
            self._lead = x
        return self._lead

    def joins(self, segments: list) -> list:
        song, out, end = self.song, [], None
        for w, length, source in segments:
            start = (song.at(self.entry) - int(round(length * song.bar))) if source == "lead" else song.at(w)
            out.append((end, max(start, 0)))
            end = max(start, 0) + int(round(length * song.bar))
        out.append((end, song.at(self.entry)))               # the switch
        return out

    def evaluate(self, tier: str, segments: list) -> dict:
        f, ref, e = self.f, self.ref, self.entry
        main_w, main_len, main_src = segments[-1]
        scored = [self.scored(w, length) for w, length, _ in segments]
        weight = np.array([length for _, length, _ in segments], float)
        weight /= weight.sum()
        parts = {k: round(float(sum(wt * c["parts"][k] for wt, c in zip(weight, scored))), 2) for k in scored[0]["parts"]}
        level = 10.0 * np.log10(sum(wt * 10 ** ((ref["top_db"] - c["under_fullest_db"]) / 10) for wt, c in zip(weight, scored)))
        intro = [w + i for w, length, _ in segments for i in range(length)]
        shifts = shift_scores(f, intro, e)
        continuous = main_src == "lead"
        if tier == "o":
            voice = self.replaced_bars(segments)
        joins = self.joins(segments)
        voice_free = not voice if tier == "o" else all(source == "mix" for *_, source in segments)
        crop = crop_db(self.other, self.groove_mono, self.song.rate, joins)
        if voice_free:                                       # the mix is heard: a voice left in it can be cut too
            crop = max(crop, crop_db(self.mix_mono - self.groove_mono, self.groove_mono, self.song.rate, joins[:-1]))
        under = ref["top_db"] - level
        over = level - ref["after_db"]
        return {
            "tier": tier, "segments": [list(s) for s in segments], "window_bar": main_w, "window_bars": main_len,
            "source": "mix" if voice_free or (tier != "o" and continuous and not self.voiced[intro].any()) else "stems",
            "continuous": continuous,
            "total": round(float(sum(parts.values())), 2), "parts": parts,
            "shifts": [round(float(v), 2) for v in shifts],
            "phrase_ok": bool(shifts[0] >= shifts[1:].max() - CHORD_TIE),
            "crop_db": round(crop, 1), "cropped": bool(crop > CROP_DB),
            "level_ok": bool(under <= UNSUNG_UNDER_FULLEST_DB),
            "under_fullest_db": round(float(under), 1), "over_entry_db": round(float(over), 1),
            "vocal_db": round(max(c["vocal_db"] for c in scored), 1),
            "vocal_max_db": round(max(c["vocal_max_db"] for c in scored), 1),
            "bleed_db": round(max(c["bleed_db"] for c in scored), 1),
            "bass_db": round(float(sum(wt * c["bass_db"] for wt, c in zip(weight, scored))), 1),
        }

    def ranked(self) -> list[dict]:
        """Phrase position first, then whether a melody is cropped, the level rule, the tier and the cost."""
        out = [self.evaluate(tier, segments) for tier, segments in self.candidates()]
        out.sort(key=lambda c: (not c["phrase_ok"], c["cropped"], c["parts"]["missing"] > SPARSE_BADNESS,
                                not c["level_ok"], c["tier"],
                                c["source"] != "mix", c["total"]))
        return out

    def render(self, c: dict, melody: bool) -> tuple[np.ndarray, dict]:
        segments = [tuple(s) for s in c["segments"]]
        self.tier_o = c["tier"] == "o"
        layers = {s: _assemble(self.parts(segments, s), self.song) for s in GROOVE_STEMS}
        if not melody:
            layers["other"] = np.zeros_like(layers["other"])
            if self.song.played:
                layers["bass"] = self.beat_bass(segments) - layers["drums"]
            return layers["drums"] + layers["bass"], layers
        if c["source"] == "mix" or c["continuous"]:
            audio = _assemble(self.parts(segments, None), self.song)
            layers["rest"] = audio - layers["drums"] - layers["bass"] - layers["other"]
            return audio, layers
        if self.song.played:                                     # the layers still add up to what is heard
            audio, beat = _assemble(self.parts(segments, None), self.song), self.beat_bass(segments)
            layers["bass"], layers["other"] = beat - layers["drums"], audio - beat
            return audio, layers
        return layers["drums"] + layers["bass"] + layers["other"], layers

    def beat_bass(self, segments: list) -> np.ndarray:
        """The beat with the bass of these segments, as it is heard."""
        x = self.song.played["beat_bass"]
        return _assemble([(np.pad(x, ((0, len(like) - len(x)), (0, 0))) if len(like) > len(x) else x, start, n)
                          for like, start, n in self.parts(segments, "bass")], self.song)


def _asked(ph: "_Phrases", window: dict) -> dict:
    """The caller's candidate (an entry of ``report["candidates"]``, or a window bar and length), scored."""
    song, n_bars = ph.song, ph.n
    if "segments" in window:
        segments = [(int(w), int(k), str(src)) for w, k, src in window["segments"]]
    else:
        w, length = int(window["window_bar"]), int(window["window_bars"])
        if length < 1 or n_bars % length:
            raise ValueError(f"window of {length} bars does not fit {n_bars} intro bars")
        segments = [(w, length, window.get("source"))] * (n_bars // length)
    if any(w < 0 or w + k > song.bars for w, k, _ in segments) or sum(k for _, k, _ in segments) != n_bars:
        raise ValueError(f"segments {segments} do not fit {n_bars} intro bars and {song.bars} song bars")
    if any(src not in (None, "mix", "stems", "lead", "open") for *_, src in segments):
        raise ValueError(f"unknown window source in {segments}")
    segments = [ph.loop(w, k, src) for w, k, src in segments]
    return ph.evaluate(str(window.get("tier", "d")), segments)


def _silent_start(ph: "_Phrases") -> bool:
    """A long instrumental start of the song (longer than the intro) whose last bars, the ones the intro would be, are
    mostly too quiet to be mixed and in places near silence: it is replaced, not raised over borrowed music
    (DJAI-478). A quiet start that holds its music throughout stays the song's own (DJAI-484), and so does one that
    its drums carry."""
    song, e, n = ph.song, ph.entry, ph.n
    if e - ph.first <= n:
        return False
    first = _fullest(ph.f, e)[0]
    spans = [slice(song.at(b), song.at(b + 1)) for b in range(e - n, e)]

    def under(x: np.ndarray) -> np.ndarray:               # each of those bars against the fullest part's same stems
        top = _measured_db(x[song.at(first) : song.at(first + FULLNESS_BARS)])
        return np.array([top - _measured_db(x[span]) for span in spans])

    music = song.stems["bass"] + song.stems["other"]
    quiet = under(music)
    return bool(quiet.max() > NEAR_EMPTY_UNDER_DB and (quiet > QUIET_UNDER_DB).sum() > n // 2
                and (under(music + song.stems["drums"]) > QUIET_UNDER_DB).sum() > n // 2)


def _split_opening(ph: "_Phrases") -> bool:
    """An opening in which the music and the beat take turns: bars of music without the drums, then bars of drums with
    nothing over them, and at most one bar with both. As an intro it changes its sound world half way (DJAI-511, 515).
    An opening of music alone stays (a beat goes under it), and so does one of drums alone or one that builds up."""
    e = ph.entry
    bars = range(max(ph.first, e - ph.n), e)
    beat = np.array([ph.states[b] == "full" for b in bars], bool)
    music = np.array([bool(ph.present["bass"][b] or ph.present["other"][b]) for b in bars], bool)
    return bool((beat & music).sum() <= 1 and (beat & ~music).sum() >= APART_BARS and (music & ~beat).sum() >= APART_BARS)


def _lands_on_one(ph: "_Phrases", c: dict) -> bool:
    """The loop's own low drum or clap says where beat 1 is: ``file_check.check_start`` over two turns of it, after
    the pre-roll the finished file has (``groove_finish.PREROLL_S``)."""
    mono = _mono(ph.render(c, True)[0])
    turns = np.concatenate((mono[-int(PREROLL_S * ph.song.rate) :], mono, mono))
    x = resample_poly(turns, file_check.ASR, ph.song.rate).astype(np.float32)
    return file_check.check_start(x, ph.song.bpm).passed


def _bass_of_the_verse(ph: "_Phrases", c: dict) -> bool:
    """The finished file's own bass check (``file_check.check_level``) on the loop followed by the verse alone: a
    fuller part after it would excuse a loop with a bass the verse does not have. Its level is the finish's to set
    (``groove_finish.own_gain``); a bass far from the verse's cannot be set there."""
    song, e = ph.song, ph.entry
    after = song.mix[song.at(e) : song.at(e + file_check.AFTER_BARS)]
    x = resample_poly(_mono(np.concatenate((ph.render(c, True)[0], after))), file_check.ASR, song.rate)
    return all(k.passed for k in file_check.check_level(x, song.bpm, ph.n) if k.name == "intro_bass")


def _replacement(ph: "_Phrases") -> list[dict]:
    """The loops that can stand in for a silent start: bars of the song from verse 1 on, with its drums, in step with
    the verse and with its bass, so a part the verse does not play is not asked for. Of the best few, the first one
    whose low drum lands on beat 1 leads, as a DJ counts it in."""
    ranked = [c for c in ph.ranked()
              if c["phrase_ok"] and not c["cropped"] and min(w for w, *_ in c["segments"]) >= ph.entry
              and not ph.needs_beat(c["segments"]) and _bass_of_the_verse(ph, c)]
    lead = next((c for c in ranked[:ON_ONE_OF] if _lands_on_one(ph, c)), None)
    return ranked if lead is None else [lead, *(c for c in ranked if c is not lead)]


def donor_bar(song: Song, source: int, limit_db: float) -> int | None:
    """The song bar whose melody may stand in for bar ``source``'s: the same chords (half bars at ``DONOR_CHORDS`` or
    more), a level within ``DONOR_LEVEL_DB`` and a melody stem of which the vocal stem there explains no more than
    ``limit_db`` (``voice_left``). The closest in chords, then in level; None where there is none."""
    song = match_stems(song)[0]
    f = features(song)
    unit = lambda x: (x - x.mean(axis=-1, keepdims=True)) / (np.linalg.norm(x - x.mean(axis=-1, keepdims=True), axis=-1, keepdims=True) + 1e-9)
    level = _db(f.stem["other"].reshape(-1, BEATS).mean(axis=1))
    found = []
    for w in range(min(song.bars - 1, len(level), len(f.half))):
        off = abs(float(level[w] - level[source]))
        same = float((unit(f.half[w]) * unit(f.half[source])).sum(axis=-1).mean())
        if w == source or off > DONOR_LEVEL_DB or same < DONOR_CHORDS:
            continue
        a, b = song.at(w), song.at(w + 1)
        if voice_left(song.stems["other"][a:b], song.stems["vocals"][a:b], song.rate) <= limit_db:
            found.append((-same, off, w))
    return min(found)[2] if found else None


def build(
    song: Song, *, n_bars: int = 8, entry_bar: int | None = None, window: dict | None = None, verse_bar: int | None = None,
    opening_from: int | None = None, unvoiced: list[int] | None = None, own_opening: bool = True,
) -> Groove:
    """The intro: the best window looped to ``n_bars`` bars at the song's own level. ``window`` asks for a given one
    instead: ``{"window_bar", "window_bars"[, "source"]}``, so an entry of ``report["candidates"]`` can be passed
    back. ``unvoiced``: intro bars (0 = first) of the song's own opening to play without their voice, whatever the
    loop stage heard there. ``own_opening=False``: a loop of the song from verse 1 on, even where it has an opening.
    Raises ``ValueError`` for a song too short to hold a two-bar window, a window that does not fit, or no such loop."""
    if song.bars < 2 or n_bars < 2:
        raise NoLoop("the groove loop needs at least two bars of song and of intro")
    song, stem_gain, stem_miss = match_stems(song)
    f = features(song)
    entry = _entry(song, f, verse_bar)
    if entry_bar is not None:
        entry = {
            **entry,
            "entry_bar": int(entry_bar),
            "reason": "given by the caller",
            "pickup_beats": 0.0,
        }
    bar = int(np.clip(entry["entry_bar"], 0, max(song.bars - 2, 0)))
    ph = _Phrases(song, f, {**entry, "entry_bar": bar}, n_bars, int(np.clip(opening_from or 0, 0, bar)))
    if window is not None and window.get("tier") == "o":
        ph.heard |= ph.faint_voices()                 # a chosen opening is cleaned as the engine's own would be
    split = window is None and own_opening and _split_opening(ph)
    replaced = _replacement(ph) if window is None and (not own_opening or split or _silent_start(ph)) else []
    if not own_opening and not replaced:
        raise NoLoop("no loop of the song can stand in for its opening")
    opening = ph.opening() if window is None and not replaced else None
    if opening is not None:
        sources = [w + i for w, k, _ in opening for i in range(k)]
        ph.heard[[sources[i] for i in unvoiced or ()]] = True
        ranked = [ph.evaluate("o", opening)]
    elif replaced:
        ranked = replaced
    else:
        ranked = ph.loops() if window is None else [_asked(ph, window)]
    if not ranked:
        raise NoLoop(f"no 4 or 8 bar phrase fits {n_bars} intro bars")
    best = ranked[0]
    melody = not (window is None and best["tier"] != "o" and best["cropped"])   # every phrase cropped: no melody
    if window is not None:
        melody = bool(window.get("melody", True))
    audio, layers = ph.render(best, melody)
    continuous = best["continuous"] and melody
    w, length = best["window_bar"], best["window_bars"]
    source = best["source"] if melody else "stems"
    opened = best["tier"] == "o" or best["continuous"]
    # the opening is never rejected (it gets a beat), and a replacement loop has passed its own tests
    chosen = bool(window and window.get("chosen"))              # an entry of ``list_intros``: it was taken knowingly
    why = None if opened or replaced or chosen else _unusable(f, best, _drumless(ph.states))
    report = {
        "entry": entry,
        "continuous": continuous,
        "opening_bars": bar - ph.first,
        "needs_beat_bars": ph.needs_beat(best["segments"]),
        "verse_needs_beat_bars": ph.verse_needs_beat(),
        "pickup_beats": 0.0 if continuous else entry["pickup_beats"],
        "pickup_in_audio_beats": entry["pickup_beats"] if continuous else 0.0,
        "tier": best["tier"],
        "tier_is": TIERS[best["tier"]],
        "segments": best["segments"],
        "melody": "kept" if melody else "dropped: every phrase would crop it, drums and bass carry the intro",
        "chord_shifts": best["shifts"],
        "phrase_ok": best["phrase_ok"],
        "crop_db": best["crop_db"],
        "window_bar": w,
        "window_bars": length,
        "source": source,
        "usable": why is None,
        "why": why or ("window given by the caller" if window else "full groove window found"),
        "level_db": _levels(song, audio, reference_bars(f, bar)),
        "under_fullest_db": round(_fullest(f, bar)[1] - _measured_db(audio), 1),
        "level_after_entry_db": _levels(song, audio, np.arange(bar, min(bar + REFERENCE_BARS, song.bars))),
        "reference_bars": reference_bars(f, bar).tolist(),
        "vocal_residue_db": best["vocal_db"],
        "vocal_residue_max_db": best["vocal_max_db"],
        "bleed_db": best["bleed_db"],
        "seam_db": round(_seam_db(song, ph.groove_mono, w, length), 2),
        "stem_gain": round(stem_gain, 3),
        "stems_miss_mix_db": round(stem_miss, 1),
        "candidates": ranked[:8],
        **({"chosen": True} if chosen else {}),
    }
    if replaced:
        why_replaced = "its music and its drums take turns" if split else "it is long and near silent"
        report["opening_replaced"] = f"the song's own start is not used, {why_replaced}: the intro is full bars of the song"
    report["voice_replaced_bars"] = ph.replaced_bars(best["segments"]) if best["tier"] == "o" else []
    groove = Groove(audio=audio, n_bars=n_bars, entry_bar=bar, source=source, window_bar=w, window_bars=length,
                    layers=layers, report=report)
    if best["tier"] != "o":
        return groove
    lifted = _lift_quiet(ph, groove)
    if lifted is not None:
        return lifted
    loop = build(song, n_bars=n_bars, entry_bar=bar, window=ph.loops()[0])      # last choice: a DJAI-479 loop
    loop.report |= {"entry": entry, "pickup_beats": entry["pickup_beats"],
                    "quiet_opening": {**report["quiet_opening"], "action": "loop"}}
    return loop


# ------------------------------------------------------------------ the intros one song offers (DJAI-533)
def _kick_beats(drums: np.ndarray, song: Song) -> list[int]:
    """Per song bar, on how many of its four beats the low drum strikes."""
    mono = resample_poly(_mono(drums), file_check.ASR, song.rate)
    rise = file_check.band_rise(mono, *file_check.BANDS[0])
    per_s = file_check.ASR / file_check.HOP
    strong = 0.25 * float(np.percentile(rise, 99)) if len(rise) else 0.0
    out = []
    for bar in range(song.bars):
        hits = 0
        for beat in range(BEATS):
            t = (song.at(bar) + beat * song.bar / BEATS) / song.rate
            part = rise[max(int((t - 0.03) * per_s), 0) : max(int((t + 0.08) * per_s), 0)]
            hits += bool(len(part) and strong > 0 and part.max() >= strong)
        out.append(int(hits))
    return out


def _listed(ph: "_Phrases", c: dict, kicks: list[int], what: str, choice: dict | None) -> dict:
    """The facts of one intro, for whoever chooses, with bars counted from 1. Heuristic readings, not probabilities;
    ``groove_build`` adds what the built file of the choice says."""
    song, e = ph.song, ph.entry
    segments = [tuple(s) for s in c["segments"]]
    melody = not (c["tier"] != "o" and c["cropped"]) if choice is None else choice["melody"]
    bars = []
    for w, k, source in segments:
        first = e - k if source == "lead" else w
        bars += [first + i for i in range(int(k))]
    ph.tier_o = c["tier"] == "o"
    loop = ph.render(c, melody)[0]
    after = song.mix[song.at(e) : song.at(e + file_check.PHRASE_SONG_BARS)]
    x = resample_poly(_mono(np.concatenate((loop, after))), file_check.ASR, song.rate).astype(np.float32)
    phrase = file_check.check_phrase(x, song.bpm, ph.n)
    beat_one = file_check.check_start(x, song.bpm)
    chroma = file_check.bar_chroma(x, song.bpm, ph.n + file_check.PHRASE_SONG_BARS)
    steps = int(np.argmax(file_check.phrase_scores(chroma, ph.n))) if phrase.judged else None
    word = lambda k: "passed" if k.judged and k.passed else "failed" if k.judged else "not judged"
    shown = [b + 1 for b in bars]
    return {
        "what": what, "choice": choice, "tier": c["tier"], "segments": c["segments"], "bars": shown,
        "times_s": [round(song.at(b) / song.rate, 3) for b in bars],
        "repeats": {int(b): shown.count(b) for b in dict.fromkeys(shown) if shown.count(b) > 1},
        "phrase_loop": bool(c["phrase_ok"]), "phrase_file": word(phrase), "phrase_why": phrase.why,
        "phrase_steps_out": steps, "beat_one": word(beat_one),
        "cuts_held_note": bool(c["cropped"]), "crop_db": c["crop_db"], "melody": "kept" if melody else "dropped",
        "per_bar": [{"bar": b + 1, "drums": ph.states[b], "kick_beats": kicks[b], "bass": bool(ph.present["bass"][b]),
                     "melody": bool(ph.present["other"][b]), "voice": bool(ph.voiced[b])} for b in bars],
        "under_fullest_db": c["under_fullest_db"], "bass_db": c["bass_db"], "vocal_residue_db": c["vocal_max_db"],
        "beat_needed_bars": [i + 1 for i in ph.needs_beat(c["segments"])], "score": c["total"],
    }


def entry_bars(ph: "_Phrases") -> list[dict]:
    """The bars the song may be entered on, counted from 1: the engine's first, then every bar a whole number of
    four-bar phrases from where drums and bass come in (the first of four bars with both), in the first third of the
    song and no later than its first chorus of the section map after that. Whether each one holds is decided by building
    it and running the checks of any intro (``groove_build``); this only says where to look. No drop is detected."""
    song, e = ph.song, ph.entry
    at = lambda b, why: {"bar": b + 1, "time_s": round(song.at(b) / song.rate, 3), "why": why}
    out = [at(e, "the engine's entry: " + str(song.report.get("entry_reason") or "the first sustained sung phrase"))]
    band = next((b for b in range(ph.f.bars - 3)
                 if ph.states[b : b + 4] == ["full"] * 4 and ph.present["bass"][b : b + 4].all()), None)
    if band is None:
        return out
    sections = (song.report.get("song_map") or {}).get("sections") or []
    chorus = min((int(x["start_bar"]) for x in sections if x["label"] == "chorus" and x["start_bar"] > band),
                 default=ph.f.bars)
    for b in range(band % 4, min(ph.f.bars // 3, chorus, ph.f.bars - 4) + 1, 4):
        if b != e:
            where = "where" if b == band else f"{abs(b - band)} bars {'before' if b < band else 'after'} bar {band + 1}, where"
            out.append(at(b, f"{where} drums and bass come in: on a four-bar phrase of the band"))
    return out


def list_intros(
    song: Song, *, n_bars: int = 8, limit: int = 4, verse_bar: int | None = None, opening_from: int | None = None,
) -> list[dict]:
    """Up to ``limit`` different intros for one song, each with plain facts and a ``choice`` that ``build(window=...)``
    takes. Nothing is changed: the first entry is what ``build`` does on its own (``choice`` None). After it, the song's
    own opening where that was not taken, the engine's best-ranked loop, then loops from other places: any bar, on the
    engine's four-bar grid or off it, with drums and bass in every bar, those in step by the finished file's phrase check
    first, then those that cut no held note, then the engine's cost. A loop that would cut a held note drops its melody."""
    default = build(song, n_bars=n_bars, verse_bar=verse_bar, opening_from=opening_from).report
    song = match_stems(song)[0]
    f = features(song)
    bar = int(np.clip(default["entry"]["entry_bar"], 0, max(song.bars - 2, 0)))
    ph = _Phrases(song, f, {**default["entry"], "entry_bar": bar}, n_bars, int(np.clip(opening_from or 0, 0, bar)))
    kicks = _kick_beats(song.stems["drums"], song)
    taken = next((c for c in default["candidates"] if c["segments"] == default["segments"]), default["candidates"][0])
    out = [{**_listed(ph, taken, kicks, "default", None), "not_offered_by_engine": None,
            "entries": entry_bars(ph)}]

    def add(c: dict, what: str, why: str | None) -> None:
        choice = {"tier": c["tier"], "segments": c["segments"], "melody": c["tier"] == "o" or not c["cropped"],
                  "chosen": True}
        out.append({**_listed(ph, c, kicks, what, choice), "not_offered_by_engine": why})

    opening = None if default["tier"] == "o" else ph.opening()
    if opening is not None and len(out) < limit:
        add(ph.evaluate("o", opening), "opening", "the engine took a loop")
    engine = {tuple((s[0], s[1]) for s in segments) for _, segments in ph.candidates()}
    grid = bar % 4
    pool = []
    for k in (8, 4):
        if n_bars % k:
            continue
        for w in range(ph.first, f.bars - k + 1):
            if ph.states[w : w + k] != ["full"] * k or not ph.present["bass"][w : w + k].all():
                continue
            c = ph.evaluate("d", [ph.loop(w, k)] * (n_bars // k))
            if c["parts"]["missing"] <= SPARSE_BADNESS:
                pool.append(c)

    def why(c: dict) -> str | None:
        key = tuple((s[0], s[1]) for s in c["segments"])
        if default["tier"] == "o":
            return "the song's opening was taken alone: no loop was compared with it"
        if key in engine:
            return None
        return ("it starts off the entry's four-bar grid" if (c["window_bar"] - grid) % 4
                else "not one of the engine's candidates")

    apart = lambda c: all(c["window_bar"] + c["window_bars"] <= x["bars"][0] or x["bars"][-1] < c["window_bar"]
                          for x in out if x["choice"] is None or x["choice"]["tier"] != "o")
    for c in ph.ranked():                                  # the engine's own order: its best loop that is another place
        if len(out) < limit and apart(c):
            add(c, "loop", why(c))
            break
    in_step = []
    for c in pool:
        loop = ph.render(c, not c["cropped"])[0]
        after = song.mix[song.at(bar) : song.at(bar + file_check.PHRASE_SONG_BARS)]
        x = resample_poly(_mono(np.concatenate((loop, after))), file_check.ASR, song.rate).astype(np.float32)
        check = file_check.check_phrase(x, song.bpm, n_bars)
        in_step.append((not (check.judged and check.passed), c["cropped"], c["total"], len(in_step), c))
    for *_, c in sorted(in_step, key=lambda t: t[:4]):
        if len(out) < limit and apart(c):
            add(c, "loop", why(c))
    for i, entry in enumerate(out):
        entry["id"] = i
    return out

