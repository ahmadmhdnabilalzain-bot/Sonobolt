"""The groove intro's loop: where the song takes over and which bars of the song are looped before it.

``choose_entry(song)`` returns the song bar that plays right after the intro; ``build(song)`` returns the intro as a
``Groove``: the song's own drums, bass and melody, a clean phrase repeated to ``n_bars``, at the song's own level.

Method: per-beat levels of every stem, three bands and chroma. Every bar-aligned window of 4, 8 and 2 bars is scored
in "badness" units (roughly dB): missing layers, band levels unlike the eight bars after the entry, vocal residue,
uneven bars or an end fill, different chords, a rough wrap, distance from the entry. The mix itself is looped when the
vocal is far enough under it for the whole window; otherwise drums + bass + other.

Limits: the scores are heuristics, not listening. Vocal activity and vocal bleed rest on the separator: a lead that the
separator put entirely into ``other`` is invisible here. Phrase lines are estimated from level and chroma changes.
Nothing is normalised and nothing is synthesised; a song with no usable groove gets ``report["usable"] = False``.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from scipy.signal import butter, sosfilt, stft

from .groove_types import BEATS, STEMS, Groove, Song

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
PHRASE_LEVEL_DB = 14.0               # a phrase is sung within this of the singer's loud level: leaks and breaths are not
PHRASE_GOES_ON = 0.15                # ... and singing goes on in the six bars after its first two (a lone ad-lib does not)
PICKUP_MAX_BEATS = (
    2.0  # a vocal starting this close before a bar line is a pickup into it
)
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
MIX_MAX_VOCAL_DB = (
    -35.0
)  # the mix is looped only if every beat's vocal is this far under the groove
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

# rendering
MIN_FADE_MS = 2.0  # less audio than this before the window: no crossfade, a declick at the join instead
DECLICK_JOIN_MS = 1.0
NEAR_SILENT = 0.01  # power ratio (-20 dB) under which the audio before the window counts as silence
WRAP_FADE_MS = 8.0  # crossfade at each wrap
WRAP_LEAD_MS = (
    3.0  # ... ending this long before the bar line, so the downbeat attack is untouched
)

# usability
NO_DRUMS_DB = -18.0  # drums this far under the instrumental: no beat to speak of
SPARSE_BADNESS = 25.0  # missing-layer badness at which the best window is not a groove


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


def vocal_onset(song: Song, f: Features) -> float | None:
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
        if np.percentile(under[i : i + 32][head], 90) < -PHRASE_LEVEL_DB:
            continue
        if len(later) and later.mean() < PHRASE_GOES_ON:
            continue
        return (first + int(i)) / 16
    return None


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


def _entry(song: Song, f: Features) -> dict:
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
    bar = int(np.clip(bar, 0, max(f.bars - 2, 0)))
    return {
        "entry_bar": bar,
        "reason": reason,
        "pickup_beats": round(float(pickup), 2),
        "vocal_onset_bar": None if onset is None else round(float(onset), 2),
        "earlier_voice_bar": earlier,
        "opening_bars_cut": bar,
        "drums_at_entry": bool(full[bar]),
        "entry_under_fullest_db": round(under_fullest_db(f, bar), 1),
        "phrase_phase": phase,
    }


def choose_entry(song: Song) -> dict:
    """The song bar that takes over after the intro, with the reason, the pickup before it (in beats, to be kept by
    the finishing stage), the vocal onset and the phrase phase."""
    song = match_stems(song)[0]
    return _entry(song, features(song))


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
    }


def rank_windows(
    song: Song, f: Features, entry: int, phase: int, n_bars: int
) -> list[dict]:
    """Every window that divides ``n_bars``, best first; the wrap is scored for the leading candidates only."""
    ref = _references(f, entry)
    lengths = [n for n in WINDOW_BARS if n_bars % n == 0 and n <= f.bars]
    scored = [
        score_window(f, ref, w, n, entry, phase)
        for n in lengths
        for w in range(f.bars - n + 1)
    ]
    scored.sort(key=lambda c: c["total"])
    lead = scored[:40]
    groove_mono, mix_mono = _mono(song.instrumental), _mono(song.mix)
    for c in lead:
        seam = _seam_db(
            song,
            mix_mono if c["source"] == "mix" else groove_mono,
            c["window_bar"],
            c["window_bars"],
        )
        c["seam_db"] = round(seam, 2)
        c["parts"]["seam"] = round(0.6 * max(seam - 3.0, 0.0), 2)
        c["total"] = round(c["total"] + c["parts"]["seam"], 2)
    lead.sort(key=lambda c: c["total"])
    return lead


def render_loop(
    x: np.ndarray, song: Song, window_bar: int, window_bars: int, n_bars: int
) -> np.ndarray:
    """``window_bars`` of ``x`` from ``window_bar``, repeated to exactly ``round(n_bars * song.bar)`` frames.

    Repeat k starts at ``round(k * period)``. At each wrap the window's end crossfades into the audio that naturally
    precedes the window start; the fade ends ``WRAP_LEAD_MS`` before the bar line, so what still sounds rings into
    the fade and the downbeat attack is the song's own."""
    period = window_bars * song.bar
    total = int(round(n_bars * song.bar))
    start = song.at(window_bar)
    lead = min(int(round(WRAP_LEAD_MS * 1e-3 * song.rate)), start)
    fade = min(int(round(WRAP_FADE_MS * 1e-3 * song.rate)), start - lead)     # only audio that exists, never padding
    if fade < int(round(MIN_FADE_MS * 1e-3 * song.rate)):
        fade = lead = 0                                  # nothing precedes the window: only the step is smoothed
    elif np.mean(x[start - lead - fade : start - lead] ** 2) < NEAR_SILENT * np.mean(x[start : start + fade] ** 2):
        fade = lead = 0                                  # silence precedes it: fading into that would cut a hole
    step = int(round(DECLICK_JOIN_MS * 1e-3 * song.rate))
    after = max(start + int(np.ceil(period)) + 1 - len(x), 0)
    padded = np.pad(x, ((0, after), (0, 0))) if after else x
    out = np.zeros((total, x.shape[1]), np.float32)
    up = np.sin(0.5 * np.pi * np.linspace(0.0, 1.0, fade, dtype=np.float32)) ** 2    # equal gain: same material
    k = 0
    while True:
        a = int(round(k * period))
        if a >= total:
            break
        b = min(int(round((k + 1) * period)), total)
        out[a:b] = padded[start : start + b - a]
        if a and fade:
            f0, f1 = a - lead - fade, a - lead
            incoming = padded[start - lead - fade : start - lead]
            out[f0:f1] = out[f0:f1] * (1.0 - up)[:, None] + incoming * up[:, None]
            out[f1:a] = padded[start - lead : start]
        elif a:                                          # bend the last samples to meet the downbeat: no dip
            ramp = np.linspace(0.0, 1.0, step, dtype=np.float32)[:, None] ** 2
            out[a - step : a] += (out[a] - out[a - 1]) * ramp
        k += 1
    return out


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


def _unusable(f: Features, best: dict) -> str | None:
    sl = _beats(best["window_bar"], best["window_bars"])
    if float(_db(f.stem["drums"][sl].mean()) - _db(f.groove[sl].mean())) < NO_DRUMS_DB:
        return "the best window has no drums to speak of"
    if best["parts"]["missing"] >= MISSING_WEIGHT * SPARSE_BADNESS:
        return "the song never plays a full enough groove: the best window is missing layers"
    return None


def _asked(song: Song, f: Features, entry: int, phase: int, n_bars: int, window: dict) -> dict:
    """The score of the caller's window, with its seam; a ``source`` in the request overrides the scored one."""
    w, length = int(window["window_bar"]), int(window["window_bars"])
    if length < 1 or n_bars % length or w < 0 or w + length > song.bars:
        raise ValueError(f"window of {length} bars at bar {w} does not fit {n_bars} intro bars and {song.bars} song bars")
    source = window.get("source")
    if source not in (None, "mix", "stems"):
        raise ValueError(f"unknown window source {source!r}")
    c = score_window(f, _references(f, entry), w, length, entry, phase)
    c["source"] = source or c["source"]
    x = song.mix if c["source"] == "mix" else song.instrumental
    c["seam_db"] = round(_seam_db(song, _mono(x), w, length), 2)
    return c


def build(
    song: Song, *, n_bars: int = 8, entry_bar: int | None = None, window: dict | None = None
) -> Groove:
    """The intro: the best window looped to ``n_bars`` bars at the song's own level. ``window`` asks for a given one
    instead: ``{"window_bar", "window_bars"[, "source"]}``, so an entry of ``report["candidates"]`` can be passed
    back. Raises ``ValueError`` for a song too short to hold a two-bar window or a window that does not fit."""
    if song.bars < 2 or n_bars < 2:
        raise ValueError("the groove loop needs at least two bars of song and of intro")
    song, stem_gain, stem_miss = match_stems(song)
    f = features(song)
    entry = _entry(song, f)
    if entry_bar is not None:
        entry = {
            **entry,
            "entry_bar": int(entry_bar),
            "reason": "given by the caller",
            "pickup_beats": 0.0,
        }
    bar = int(np.clip(entry["entry_bar"], 0, song.bars - 1))
    ranked = rank_windows(song, f, bar, entry["phrase_phase"], n_bars)
    if not ranked:
        raise ValueError(f"no window length divides {n_bars} bars")
    phase = entry["phrase_phase"]
    best = ranked[0] if window is None else _asked(song, f, bar, phase, n_bars, window)
    w, length, source = best["window_bar"], best["window_bars"], best["source"]
    layers = {
        s: render_loop(song.stems[s], song, w, length, n_bars) for s in GROOVE_STEMS
    }
    if source == "mix":
        audio = render_loop(song.mix, song, w, length, n_bars)
        layers["rest"] = audio - layers["drums"] - layers["bass"] - layers["other"]
    else:
        audio = layers["drums"] + layers["bass"] + layers["other"]
    why = _unusable(f, best)
    report = {
        "entry": entry,
        "pickup_beats": entry["pickup_beats"],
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
        "seam_db": best["seam_db"],
        "stem_gain": round(stem_gain, 3),
        "stems_miss_mix_db": round(stem_miss, 1),
        "candidates": ranked[:5],
    }
    return Groove(
        audio=audio,
        n_bars=n_bars,
        entry_bar=bar,
        source=source,
        window_bar=w,
        window_bars=length,
        layers=layers,
        report=report,
    )
