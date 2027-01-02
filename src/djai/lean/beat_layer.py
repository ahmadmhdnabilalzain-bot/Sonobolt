"""A programmed beat for intros: a full one when the song has no usable groove, a thin kick/clap layer when its
drums are weak (``docs/products/INTROS-V3.md``).

``make_beat`` renders drums only, placed by ``song.bar`` arithmetic. The pattern is read from the song's own drum
stem (16 steps and swing, over its steadiest bars) and falls back to a genre pattern. ``reinforce`` follows the
attacks that are already in the groove, hit by hit, and never quantises them. ``needs`` picks none / reinforce / beat
from measurements. ``underlay`` lays the song's own drum bars under a drumless opening or
verse. Sounds come from the CC0 library of ``sounds`` (or its CC0 synthesiser when there is none).

Limits: kick / snare / hat are told apart by frequency band only (a low tom counts as a kick, a bright rim as a hat
and a snare). Thresholds are heuristics set on a few dozen songs, not listening. Nobody has heard the output. A
separator that leaks vocals or bass into the drum stem will create false hits.
"""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.fft import next_fast_len
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import butter, find_peaks, istft, resample_poly, sosfiltfilt, stft

from . import sounds
from .genre_match import family_of
from .groove_types import Groove, Song

STEPS = 16
BANDS = {"kick": (35.0, 130.0), "snare": (1500.0, 5000.0), "hat": (7000.0, None)}
HIT_MIN = {
    "kick": 0.45,
    "snare": 0.45,
    "hat": 0.35,
}  # share of the band's loud rise (p99 over time, see _Drums.onsets) that counts as a hit
SELDOM_S = 4.0  # an instrument that is there at all hits at least this often (a bar at 60 BPM)
LOUD_OF_STRONG = 0.5  # the loud rise is at least this share of the strong hits'; p99 reads 0.43-0.95 when it works
BAND_FLOOR_DB = (
    -35.0
)  # a band this far under the whole drum stem holds no instrument of its own
FIRST_RISE = 0.4  # a rise this share of the steepest one nearby already is the start of the hit
KICK_ATTACK_HZ = 300.0  # kick attacks are timed under this
LOOK_BACK_S = {"kick": 0.075, "snare": 0.04, "hat": 0.035}  # a swelling kick peaks well after it starts
SHARP_S = {"kick": 0.025, "snare": 0.008}  # reinforcing samples reach their peak within this
MIN_RISE_DB = 0.5  # a layer that lifts its hits by less than this is not worth adding
MIN_GAP_S = {"kick": 0.11, "snare": 0.09, "hat": 0.07}  # closer than this is one hit with two humps
MAX_HIT_RISE_DB = 9.0  # a faint kick may be bleed: never lift a hit by more than this
SEARCH_S = 0.035  # a hit this close to a grid step belongs to it
MAX_SWING = 0.33  # in 16ths: 0.33 is a triplet shuffle
BEST_BARS = 8  # bars the song pattern is read from
PATTERN_SHARE = 0.5  # a step is in the pattern when this share of those bars plays it
MIN_STEADY = 0.45  # mean bar-to-bar agreement under this is not a repeating pattern
# needs(): all relative to the RMS of the music the drums sit in
BEAT_DRUMS_DB = -16.0  # drums quieter than this cannot carry an intro
BEAT_HITS = 1.5  # kick + snare hits per bar under this is no groove
BEAT_STEADY = 0.30  # drums this unrepeatable are replaced, not reinforced
WEAK_DRUMS_DB = -9.0
WEAK_KICK_DB = -6.0  # kick-band level in the 80 ms after a kick
# reinforce()
KICK_TARGET_DB = -3.0  # kick-band level at a hit after reinforcing
MAX_RISE_DB = 1.5  # "just enough": the added layer may raise the groove by at most this
# underlay(): drum levels of a bar against the song's full drum level (75th percentile bar)
NO_DRUMS_DB = 20.0  # 50 songs: bar levels have a valley from 16 to 30 dB under full
THIN_DRUMS_DB = 7.0  # a verse the owner heard as beatless has its "drum bars" 7.8 dB under the full ones
UNDER_DONOR_DB = 2.5  # borrowed bars against themselves where they came from: the owner approved 2 and 3 dB
FILL_UNDER_FULL_DB = 10.0  # hits quieter than this against full drums are bleed, not the song's own fill
BREAK_BARS = 2  # the song's own breaks up to this long stay as they are, with two full bars on each side
KICK_GONE_DB = 9.0  # a bar whose kick band is this far under the song's full bars has percussion but no kick
KICK_SONG_DB = 15.0  # only where the full bars carry a kick: their low band within this of their whole level
DONOR_SPREAD_DB = 4.0
DONOR_MIDDLE_LIKE = 0.5  # bars 2 and 3 of a donor phrase must be this like its usual bar: else it is a fill
GHOST_HIT_DB = -12.0  # a hit this near the song's loud hits of the same band counts
GHOST_HATS = 4.0  # hats a bar in the bars to cover: under this they are not a pattern
GHOST_KICKS = 1.0  # with this many kicks a bar the song's own drums there are a beat, which ours would double
GHOST_LEFT_DB = -24.0  # 52 songs: taken-out hats that still sound in the music read -18.7 to -21.1 dB, clean ones under -24
GHOST_MASK_DB = -6.0  # borrowed hats this near the song's own cover what is left of them
EFFECT_ON_GRID = 0.7  # share of hits near a 16th: 0.90 and 1.00 for real hats, 0.44 for a camera shutter (chance: 0.4)
EFFECT_NEAR = 0.2  # near: within this share of a 16th of where the hits usually fall
CLEAN_FROM_HZ = 1000.0  # what is left of an effect is taken out of the music above this
CLEAN_BIN = 0.25  # ... in the bins where the effect is at least this share of the music
CLEAN_AROUND_S = 0.4  # ... down to the usual level of the music this near on both sides
FILL_HITS = 3  # drum hits in the last half bar before the entry that count as the song's own fill
JOIN_S = 0.005
SHIFT_MAX_S = 0.04  # borrowed bars are moved at most this far to the timing of the drums at the entry
SHIFT_PAIRS = 6  # hit pairs needed to believe that timing
NO_STEM_DB = -22.0  # full drum bars quieter than this against the song: no drums to borrow
# measured on 50 songs: verse-1 drums sit 0.9 dB (quarter of songs: over 3.2) under the loudest drum passage, full
# drums 2.2 dB under the rest of the music, and the mix lifts 5 dB (median) where the drums first enter
UNDER_FULL_DB = 4.0
DRUMS_VS_MUSIC_DB = -2.0
MOST_UNDER_FULL_DB = 10.0
ARABIC_SCRIPT = re.compile("[\u0600-\u06ff\u0750-\u077f]")
ARABIC_TAG_MIN = 0.1  # "Middle Eastern music" score taken as Arabic; not calibrated
MAX_FLAM_S = 0.005
# a made beat listens to the song it is laid under
SONG_STROKE_HZ = (35.0, 120.0)
DOUBLE_S = 0.040  # a low stroke of the song this near a made kick is heard as the same beat, hit twice
ONE_S = 0.010  # a made kick may move this far off the grid, onto the song's stroke
DOUBLE_DB = -12.0  # a song's stroke this far under the made kick is no second hit
AS_STRONG_DB = -3.0  # ... and one within this of it carries the beat by itself
BREAK_UNDER_DB = 12.0  # a beat this far under the song's loud beats (75th percentile) is the song's own stop: nothing is laid
FILL_OVER_DB = 6.0  # a beat of the drum stem this far over the song's full drum bars (and able to carry a beat) ...
FILL_STROKES = 3  # ... with at least this many strokes in it is a fill; a lone big stroke is not
OWN_DRUMS_UNDER_DB = 24.0  # a bar's drum stem no further than this under the mix is the song's drums, not leakage ...
OWN_DRUM_GAP = 3  # bars without them between bars with them: ours stays out too, it does not flicker in and out
OWN_DRUM_STROKES = 2  # ... when it has low strokes on at least this many of its four beats: then nothing of ours plays
HOLE_DB = 10.0  # an intro beat this far under both its neighbours is a hole ...
CARRY_MOST = 4.0  # ... and the layer's beat carried into it is lifted at most this much (12 dB)
STEM_LIMIT_S = 0.008  # an added hit must be this close to the song's own drum stem, by its start and by its rise
MIN_KICKS_KEPT = 0.8  # fewer placeable kicks than this share: add nothing rather than a patchy beat
LAG_S = 0.003  # phase search around the measured attack; inside MAX_FLAM_S
PHASE_TRUST = 0.2  # low-end correlation under this says nothing about polarity or lag
CEILING = 10 ** (-1.0 / 20)  # -1 dBFS
# make_beat()
UNDER_SONG_DB = (
    -1.0
)  # drum-only reference intros measure -1.0 to +0.6 dB against their song
NO_KICK_UNDER_DB = -9.0  # the claps-only reference intro measures -9.8 dB
MID_REL_DB = -10.0  # 0.2-5 kHz against full band: references -8 to -13 dB
HIGH_REL_DB = -21.0  # over 6 kHz against full band: references -18 to -26 dB
KNEE = 0.5  # soft clip starts here (drum-only references peak at or above 0 dBFS)
MAX_PUSH_DB = (
    9.0  # most gain given to reach the level after the first peak hits the ceiling
)


def _pat(kick="", snare="", hat="", hat_open="", vel=None, swing=0.0, snare_is="clap"):
    steps = {
        k: {int(i): 1.0 for i in v.split()}
        for k, v in {
            "kick": kick,
            "snare": snare,
            "hat": hat,
            "hat_open": hat_open,
        }.items()
    }
    for role, soft in (vel or {}).items():
        steps[role].update(soft)
    return {
        "steps": {k: v for k, v in steps.items() if v},
        "swing": swing,
        "snare_is": snare_is,
    }


GENRE = {
    "four": _pat("0 4 8 12", "4 12", hat_open="2 6 10 14"),
    "dembow": _pat("0 4 8 12", "3 6 11 14", "0 2 4 6 8 10 12 14", snare_is="snare"),
    "afrobeats": _pat(
        "0 7 8", "3 6 12", "0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15", swing=0.12
    ),
    "boombap": _pat(
        "0 7 10", "4 12", "0 2 4 6 8 10 12 14", swing=0.18, snare_is="snare"
    ),
    "trap": _pat("0 6 10", "8", "0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15"),
    # Dum -> kick, Tek -> darbuka slap: Dum Tek . Tek Dum . Tek . in eighths
    "maqsum": _pat(
        "0 8",
        "2 6 12",
        "0 4 8 10 12 14",
        vel={"hat": {10: 0.6, 14: 0.6}},
        snare_is="tek",
    ),
    "khaleeji": _pat("0 3 8 11", "6 14", "0 2 4 6 8 10 12 14", snare_is="tek"),
    # no family known: a pulse with no backbeat, so it claims no genre
    "neutral": _pat("0 8", hat="0 4 8 12"),
    "halftime": _pat("0 10", "8", "0 2 4 6 8 10 12 14"),
}
ALIASES = {
    "house": "four",
    "reggaeton": "dembow",
    "afro": "afrobeats",
    "hip_hop": "boombap",
    "hiphop": "boombap",
    "arabic": "maqsum",
    "khaliji": "khaleeji",
    "ballad": "halftime",
}


def genre_for(family: str | None) -> str:
    """Genre pattern name for a family, else "neutral": tempo cannot tell a genre, and a guessed western beat under
    an Arabic song is worse than a plain pulse."""
    name = ALIASES.get((family or "").lower(), (family or "").lower())
    return name if name in GENRE else "neutral"


def family_evidence(song: Song, family: str | None = None) -> tuple[str | None, str]:
    """``(family, where it came from)`` from cheap evidence: the caller, ``song.report`` (family, lyric language,
    genre tag, Arabic script in the title or artist), then the AudioSet tagger when it is installed. (None, "none")
    when nothing says: silence is never read as "western"."""
    if family:
        return family, "caller"
    told = song.report
    if told.get("family"):
        return str(told["family"]), "song.report family"
    if (told.get("language") or (told.get("lyrics") or {}).get("language")) == "ar":
        return "arabic", "lyrics language"
    if family_of(told.get("genre")) == "arabic":
        return "arabic", "genre tag"
    if ARABIC_SCRIPT.search(" ".join(str(told.get(k) or "") for k in ("title", "artist", "genre"))):
        return "arabic", "Arabic script in the title or artist"
    if _says_arabic(song):
        return "arabic", "audio tagger (uncalibrated)"
    return None, "none"


def _says_arabic(song: Song) -> bool:
    """The tagger can only confirm Arabic, never rule it out. False when it is not installed or fails."""
    try:
        from . import genre

        if not genre.tagger_available():
            return False
        middle = len(song.mix) // 2
        scores = genre.tag_scores(np.asarray(song.mix[max(middle - 15 * song.rate, 0) : middle + 15 * song.rate]),
                                  song.rate)
        return scores.get("Middle Eastern music", 0.0) >= ARABIC_TAG_MIN
    except Exception:  # optional evidence: its absence already means "no family", never a western one
        return False


# --------------------------------------------------------------------------- #
# measuring
# --------------------------------------------------------------------------- #
def _db(x) -> float:
    return (
        float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12))
        if np.size(x)
        else -120.0
    )


def _mono(x: np.ndarray) -> np.ndarray:
    return x.mean(axis=1) if x.ndim == 2 else x


def _band(x: np.ndarray, rate: int, lo, hi) -> np.ndarray:
    if lo is None:
        sos = butter(4, hi, "lowpass", fs=rate, output="sos")
    elif hi is None:
        sos = butter(4, lo, "highpass", fs=rate, output="sos")
    else:
        sos = butter(4, (lo, hi), "bandpass", fs=rate, output="sos")
    return sosfiltfilt(sos, x)


def _envelope(x: np.ndarray, rate: int, win_s: float = 0.002) -> np.ndarray:
    """Centred moving RMS (running sum: linear time)."""
    n = max(int(win_s * rate), 1)
    total = np.concatenate(([0.0], np.cumsum(np.square(x, dtype=np.float64))))
    hi = np.minimum(np.arange(len(x)) + n - n // 2, len(x))
    lo = np.maximum(np.arange(len(x)) - n // 2, 0)
    return np.sqrt(np.maximum(total[hi] - total[lo], 0) / n).astype(np.float32)


def _attack_env(x: np.ndarray, rate: int, role: str) -> np.ndarray:
    """The envelope attacks are timed on: each instrument's own end of the spectrum, so that a hi-hat just before a
    kick is not taken for the kick."""
    if role == "kick":
        return _envelope(_band(x, rate, None, KICK_ATTACK_HZ), rate, 0.012)  # half a 40 Hz period: less would ripple
    return _envelope(_band(x, rate, BANDS[role][0], None), rate, 0.001)


def attack(env: np.ndarray, at: int, rate: int, before_s: float = 0.04, after_s: float = 0.02) -> int | None:
    """The frame where the hit nearest ``at`` starts: its envelope crosses 30 % of the way from the level before it
    to its peak. The same rule is applied to library samples, so aligned attacks mean no flam.
    """
    a, b = max(at - int(before_s * rate), 0), min(at + int(after_s * rate), len(env))
    if b - a < 8:
        return None
    step = max(int(0.003 * rate), 1)
    rise = env[a + step : b] - env[a : b - step]
    if not len(rise) or rise.max() <= 0:
        return None
    steep = a + int(np.argmax(rise >= FIRST_RISE * rise.max()))  # the first transient, not the later swell
    peak = steep + int(np.argmax(env[steep : steep + int(0.03 * rate)]))
    before = max(steep - int(0.015 * rate), 0)
    floor = float(env[before : steep + 1].min())
    # the last quiet frame before the rise itself; dips inside a ringing kick come later and do not count
    under = np.flatnonzero(env[before : min(steep + step, peak) + 1] < floor + 0.3 * (env[peak] - floor))
    return before + int(under[-1]) + 1 if len(under) else before


class _Drums:
    """Band envelopes of one drum signal."""

    def __init__(self, drums: np.ndarray, rate: int):
        mono = _mono(np.asarray(drums, np.float32))
        self.rate, self.n = rate, len(mono)
        self.att = {role: _attack_env(mono, rate, role) for role in BANDS}
        self.env, self.used = {}, set()
        for role, (lo, hi) in BANDS.items():
            y = _band(mono, rate, lo, hi)
            self.env[role] = _envelope(y, rate, 0.012 if role == "kick" else 0.003)
            if _db(y) - _db(mono) > BAND_FLOOR_DB:
                self.used.add(role)

    def onsets(self, role: str) -> tuple[np.ndarray, np.ndarray]:
        """(frames, strength 0..1) of the hits of one band, at most one per MIN_GAP_S."""
        if role not in self.used:
            return np.zeros(0, int), np.zeros(0)
        env = self.env[role]
        step = max(int(0.012 * self.rate), 1)
        rise = np.maximum(env - np.concatenate((np.zeros(step), env[:-step])), 0)
        peaks, _ = find_peaks(rise, distance=int(MIN_GAP_S[role] * self.rate))
        if not len(peaks):
            return np.zeros(0, int), np.zeros(0)
        # a snare once or twice a slow bar fills under 1 % of the time: the percentile then reads the hats' leak
        seldom = max(int(np.ceil(self.n / (SELDOM_S * self.rate))), 1)
        strong = float(np.median(np.sort(rise[peaks])[-seldom:]))
        loud = max(np.percentile(rise[::64], 99.0), LOUD_OF_STRONG * strong)
        if loud <= 0:
            return np.zeros(0, int), np.zeros(0)
        peaks = peaks[rise[peaks] >= HIT_MIN[role] * loud]
        times = [attack(self.att[role], int(p), self.rate, LOOK_BACK_S[role]) for p in peaks]
        keep = [
            (p if t is None else t, min(rise[p] / loud, 1.0))
            for t, p in zip(times, peaks)
        ]
        return (np.array([k[0] for k in keep], int), np.array([k[1] for k in keep]))


def _grid(onsets: dict, bar: float, start: int, bars: int) -> tuple[float, float]:
    """(phase, swing) in 16ths: how far the drums sit from the arithmetic grid, and the late off-16ths."""
    every = np.concatenate([onsets[r][0] for r in onsets] or [np.zeros(0)])
    u = (every - start) / (bar / STEPS)
    u = u[(u > -0.5) & (u < bars * STEPS)]
    if not len(u):
        return 0.0, 0.0
    near_even = (u + 1.0) % 2.0 - 1.0
    near_even = near_even[np.abs(near_even) < 0.4]
    phase = float(np.median(near_even)) if len(near_even) else 0.0
    odd = (u - phase) % 2.0 - 1.0
    odd = odd[(odd > -0.2) & (odd < 0.45)]
    swing = float(np.clip(np.median(odd), 0, MAX_SWING)) if len(odd) >= 6 else 0.0
    return phase, swing if swing > 0.06 else 0.0


def _matrix(
    onsets: dict,
    bar: float,
    start: int,
    bars: int,
    phase: float,
    swing: float,
    rate: int,
) -> np.ndarray:
    """(bars, roles, 16) strengths of the hits on each grid step; roles in BANDS order."""
    out = np.zeros((bars, len(BANDS), STEPS))
    sixteenth = bar / STEPS
    tol = max(SEARCH_S * rate, 0.3 * sixteenth)
    steps = np.arange(bars * STEPS)
    where = start + (steps + phase + swing * (steps % 2)) * sixteenth
    for r, role in enumerate(BANDS):
        t, s = onsets[role]
        if not len(t):
            continue
        for k, p in enumerate(where):
            close = np.abs(t - p) <= tol
            if close.any() and int(np.argmin(np.abs(where - t[close][0]))) == k:
                out[k // STEPS, r, k % STEPS] = s[close].max()
    return out


def _agreement(hits: np.ndarray) -> float:
    """Mean Jaccard overlap of the kick + snare steps of every pair of bars."""
    core = hits[:, :2].reshape(len(hits), -1) > 0
    if len(core) < 2:
        return 0.0
    both = core.astype(float) @ core.T.astype(float)
    either = core.sum(1)[:, None] + core.sum(1)[None, :] - both
    i = np.triu_indices(len(core), 1)
    return float(np.mean(both[i] / np.maximum(either[i], 1)))


def _no_click(m: np.ndarray) -> np.ndarray:
    """A kick's click also reaches the snare band. On a kick step a snare counts only if it clearly stands out."""
    out = m.copy()
    kick, snare = m[:, 0] > 0, m[:, 1]
    alone = snare[~kick & (snare > 0)]
    shared = snare[kick]  # kicks without a snare hit count as 0: they show that the kick does not click through
    need = max(0.55, 0.8 * float(np.median(alone)) if len(alone) else 0.0,
               1.35 * float(np.percentile(shared, 20)) if len(shared) else 0.0)
    out[:, 1][kick & (snare < need)] = 0
    return out


def _typical_score(hits: np.ndarray) -> np.ndarray:
    """How like the song's usual bar each bar is, kick and snare weighed equally. The usual steps of a role are
    counted over the bars that play it, so a breakdown without a kick cannot pass for the groove."""
    score = np.zeros(len(hits))
    for r in (0, 1):
        playing = hits[:, r][hits[:, r].any(axis=1)]
        if len(playing) * 4 < len(hits):
            continue
        usual = playing.mean(axis=0) >= PATTERN_SHARE
        score += (hits[:, r] & usual).sum(1) / np.maximum((hits[:, r] | usual).sum(1), 1)
    return score


def song_pattern(song: Song) -> dict:
    """The drum stem's own 16-step pattern over its steadiest bars. ``usable`` False says why not in ``reason``."""
    drums = song.stems["drums"]
    d = _Drums(drums, song.rate)
    onsets = {r: d.onsets(r) for r in BANDS}
    bars = max(song.bars, 0)
    phase, swing = _grid(onsets, song.bar, song.beat0, bars)
    m = _matrix(onsets, song.bar, song.beat0, bars, phase, swing, song.rate)
    level = np.array([_db(drums[song.at(i) : song.at(i + 1)]) for i in range(bars)])
    bad = {
        "usable": False,
        "steps": {},
        "swing": 0.0,
        "phase": phase,
        "bars": [],
        "steady": 0.0,
    }
    if bars < 4:
        return bad | {"reason": "fewer than 4 full bars"}
    if np.percentile(level, 75) - _db(song.mix) < BEAT_DRUMS_DB - 6:
        return bad | {"reason": "the drum stem is nearly silent"}
    active = np.flatnonzero(level > np.percentile(level, 75) - 6)
    like = _typical_score(m[active] > 0)
    best = np.sort(active[np.argsort(like, kind="stable")[::-1][:BEST_BARS]])
    picked = _no_click(m[best])
    share = (picked > 0).mean(0)
    steps = {}
    for r, role in enumerate(BANDS):
        on = {
            int(s): float(
                np.clip(np.median(picked[:, r, s][picked[:, r, s] > 0]), 0.45, 1.0)
            )
            for s in np.flatnonzero(share[r] >= PATTERN_SHARE)
        }
        if on:
            steps[role] = on
    steady = _agreement(picked)
    out = {
        "steps": steps,
        "swing": swing,
        "phase": phase,
        "bars": [int(b) for b in best],
        "steady": round(steady, 2),
        "snare_is": "snare",
    }
    n_kick, n_snare = len(steps.get("kick", {})), len(steps.get("snare", {}))
    reason = None
    if steady < MIN_STEADY:
        reason = f"no repeating drum pattern (agreement {steady:.2f})"
    elif 0 not in steps.get("kick", {}):
        reason = "no kick on beat 1: a DJ cannot count from it"
    elif not 1 <= n_kick <= 9 or n_kick + n_snare < 2:
        reason = f"{n_kick} kicks and {n_snare} snares a bar is not a pattern to copy"
    return out | {"usable": reason is None, "reason": reason}


# --------------------------------------------------------------------------- #
# sounds
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=4)
def _library(root: str | None) -> sounds.SoundLibrary:
    """The built library at ``root`` / ``DJAI_SOUND_LIB``, else the synthesised CC0 set in a temp folder."""
    if root and Path(root).is_dir():
        return sounds.SoundLibrary(root)
    out = Path(tempfile.mkdtemp(prefix="djai-synth-"))
    sounds.synthesize(
        out,
        categories=("kick", "clap", "snare", "hat_closed", "hat_open", "perc_other"),
    )
    return sounds.SoundLibrary(out)


def _resolve(library) -> sounds.SoundLibrary:
    if isinstance(library, sounds.SoundLibrary):
        return library
    return _library(str(library or os.environ.get("DJAI_SOUND_LIB") or "") or None)


def _sample(lib, entry, rate: int, role: str | None = None) -> tuple[np.ndarray, int]:
    """(stereo audio, frame of its attack). ``role`` None: where the sound itself starts (for the grid). With a role:
    timed by the rule that times that drum in a stem, so that laying one on the other cancels the rule's own bias
    (the frame may then be negative)."""
    x = lib.load(entry, rate)[: int(1.5 * rate)]
    pad = int(0.1 * rate)
    mono = _mono(np.pad(x, ((pad, 0), (0, 0))))
    env = _envelope(mono, rate, 0.001) if role is None else _attack_env(mono, rate, role)
    t = attack(env, int(np.argmax(env[: pad + int(0.08 * rate)])), rate, 0.08)
    onset = 0 if t is None else t - pad
    return x, max(onset, 0) if role is None else onset


def fundamental(
    x: np.ndarray, rate: int, lo: float = 38.0, hi: float = 110.0
) -> float | None:
    """The strongest low partial in Hz (padded FFT over the loudest 20 s at most)."""
    mono = _mono(x)
    if len(mono) > 20 * rate:
        sec = np.add.reduceat(np.abs(mono), np.arange(0, len(mono), rate))
        best = int(np.argmax(np.convolve(sec, np.ones(20), mode="valid")))
        mono = mono[best * rate : (best + 20) * rate]
    if len(mono) < 64 or _db(mono) < -70:
        return None
    n = next_fast_len(max(len(mono), 4 * rate))
    spec = np.abs(np.fft.rfft(mono, n))
    band = slice(int(lo * n / rate), int(hi * n / rate) + 1)
    return float((band.start + np.argmax(spec[band])) * rate / n)


def _semitones_to(f: float, target: float) -> float:
    """Shortest move from ``f`` to the note ``target`` or its fifth, in any octave."""
    moves = [(12 * np.log2(target * k / f) + 6) % 12 - 6 for k in (1.0, 1.5)]
    return float(min(moves, key=abs))


def _repitch(x: np.ndarray, semitones: float) -> np.ndarray:
    if abs(semitones) < 0.1:
        return x
    up = int(round(1000 / 2 ** (semitones / 12)))
    return resample_poly(x, up, 1000, axis=0).astype(np.float32)


def _pick(
    lib, role: str, snare_is: str, beat_s: float, target_hz: float | None, seed: int, sharp: bool = False
):
    """One library entry whose length and brightness fit the tempo (CC0 only)."""
    category = {
        "kick": "kick",
        "snare": "clap" if snare_is == "clap" else "snare",
        "hat": "hat_closed",
        "hat_open": "hat_open",
    }[role]
    if role == "snare" and snare_is == "tek":
        category = "perc_other"

    def free(name):
        return [e for e in lib.entries_for(name) if not e.uncertain and e.license in ("CC0-1.0", "unknown")]

    pool = free(category)
    if category == "perc_other":  # the category also holds log and talking drums, which play notes
        pool = [e for e in pool if "darbuka" in e.name]
    if not pool and role == "snare":  # a library without hand drums or snares: a clap will do
        snare_is = "clap"
        pool = free("clap")

    def fits(e):
        if role == "kick":
            return e.low_ratio >= 0.7 and 0.1 <= e.decay_s <= min(0.8 * beat_s, 0.5)
        if role == "snare" and snare_is == "tek":
            return "darbuka" in e.name and e.low_ratio < 0.15 and e.decay_s <= 0.3
        if role == "snare":
            return 900 <= e.centroid_hz <= 5000 and 0.08 <= e.decay_s <= min(
                beat_s, 0.45
            )
        return e.centroid_hz >= 5000 and e.decay_s <= (
            0.5 if role == "hat_open" else 0.2
        ) * max(beat_s, 0.4)

    good = sorted((e for e in pool if fits(e)), key=lambda e: e.path) or sorted(pool, key=lambda e: e.path)
    if sharp:  # reinforcing: a sample whose body comes late (a spread clap) is heard as a flam
        good = [e for e in good if e.attack_s <= SHARP_S[role]] or sorted(good, key=lambda e: e.attack_s)[:5]
    if not good:
        raise LookupError(f"the sound library has no {category!r}")
    if role == "kick" and target_hz:
        tuned = []
        for e in good:
            f = fundamental(
                lib.load(e)[: int(0.4 * sounds.SAMPLE_RATE)], sounds.SAMPLE_RATE
            )
            if f:
                tuned.append((abs(_semitones_to(f, target_hz)), e.path, e, f))
        near = sorted(tuned)[:5]
        if near:
            _, _, entry, f = near[seed % len(near)]
            return entry, float(np.clip(_semitones_to(f, target_hz), -2, 2))
    return (
        good[
            int(
                np.random.default_rng([seed, len(good), ord(role[0])]).integers(
                    len(good)
                )
            )
        ],
        0.0,
    )


def _place(
    out: np.ndarray, hit: np.ndarray, onset: int, at: float, gain: float, rate: int
) -> None:
    """Add ``hit`` so that its attack lands on frame ``at`` (rounded per hit, so errors never add up)."""
    a = int(round(at)) - onset
    cut = max(-a, 0)
    a += cut
    n = min(len(hit) - cut, len(out) - a)
    if n <= 0:
        return
    seg = hit[cut : cut + n] * gain
    if cut:
        fade = min(int(0.0005 * rate), n)
        seg[:fade] *= np.linspace(0, 1, fade)[:, None]
    fade = min(int(0.005 * rate), n)  # always: samples also stop while they still ring
    seg[-fade:] *= np.linspace(1, 0, fade)[:, None]
    out[a : a + n] += seg


def _finish_role(x: np.ndarray, role: str, rate: int) -> np.ndarray:
    """Kick mono; everything else keeps out of the sub."""
    if role == "kick":
        return np.repeat(x.mean(axis=1, keepdims=True), 2, axis=1)
    return sosfiltfilt(
        butter(2, 130, "highpass", fs=rate, output="sos"), x, axis=0
    ).astype(np.float32)


# --------------------------------------------------------------------------- #
# full beat
# --------------------------------------------------------------------------- #
def _song_level_db(song: Song) -> float:
    bars = [_db(song.mix[song.at(i) : song.at(i + 1)]) for i in range(song.bars)]
    return float(np.percentile(bars, 75)) if bars else _db(song.mix)


def _variation(steps: dict, i: int) -> dict:
    """Bars 4 and 8 (of every 8): a pickup kick, and on bar 8 a short two-hit fill."""
    out = {k: dict(v) for k, v in steps.items()}
    if i % 4 == 3 and "kick" in out:
        out["kick"].setdefault(14, 0.6)
    if i % 8 == 7 and "snare" in out:
        out["snare"].update({14: max(out["snare"].get(14, 0), 0.55), 15: 0.75})
    return out


def _balance(layers: dict, rate: int) -> None:
    """Scale the snare and hat layers so the mid and high bands sit where the drum-only references have them."""
    for role, lo, hi, rel in (
        ("snare", 200, 5000, MID_REL_DB),
        ("hat", 6000, None, HIGH_REL_DB),
    ):
        parts = [r for r in layers if r.startswith(role)]
        if not parts or "kick" not in layers:
            continue
        full = _db(sum(layers.values()))
        band = _db(_band(_mono(sum(layers[p] for p in parts)), rate, lo, hi))
        gain = 10 ** (float(np.clip(full + rel - band, -18, 12)) / 20)
        for p in parts:
            layers[p] = layers[p] * np.float32(gain)


def _soft_clip(x: np.ndarray) -> np.ndarray:
    """Gain curve (frames, 1) that bends peaks over KNEE under the ceiling."""
    peak = np.abs(x).max(axis=1)
    room = CEILING - KNEE
    out = np.where(peak <= KNEE, peak, KNEE + room * np.tanh((peak - KNEE) / room))
    return (out / np.maximum(peak, 1e-9))[:, None].astype(np.float32)


def make_beat(
    song: Song, n_bars: int, *, family: str | None = None, seed: int = 0, library=None
) -> dict:
    """``dict(audio, layers, report)``: ``round(n_bars * song.bar)`` frames of drums, beat 1 at frame 0."""
    rate, frames = song.rate, int(round(n_bars * song.bar))
    family, evidence = family_evidence(song, family)
    warnings = []
    found = song_pattern(song)
    if found["usable"]:
        steps = {("hat" if k == "hat" else k): v for k, v in found["steps"].items()}
        known = genre_for(family)
        snare_is = GENRE[known]["snare_is"] if known != "neutral" else found["snare_is"]
        swing, source = found["swing"], "song"
        if known == "neutral":
            warnings.append("family unknown: the song's own pattern is played on a western kit; pass family=")
    else:
        name = genre_for(family)
        steps, swing, snare_is = GENRE[name]["steps"], GENRE[name]["swing"], GENRE[name]["snare_is"]
        source = f"genre:{name}"
        if name == "neutral":
            warnings.append(f"no usable pattern in the song and no known family ({family or 'none given'}): a neutral "
                            "pulse with no backbeat was used; pass family= (for example 'arabic') and listen")
    lib = _resolve(library)
    named = library or os.environ.get("DJAI_SOUND_LIB")
    if named and not isinstance(library, sounds.SoundLibrary) and not Path(named).is_dir():
        warnings.append("the sound library folder is missing: synthesised drums were used")
    root = fundamental(song.stems["bass"], rate)
    rng = np.random.default_rng(seed)
    picks, layers = {}, {}
    for role in steps:
        entry, semis = _pick(lib, role, snare_is, 60 / song.bpm, root, seed)
        hit, onset = _sample(lib, entry, rate)
        hit = _repitch(hit, semis)
        onset = int(round(onset * 2 ** (-semis / 12)))
        picks[role] = (
            hit,
            onset,
            {
                "sound": entry.path,
                "licence": entry.license,
                "semitones": round(semis, 2),
            },
        )
        layers[role] = np.zeros((frames, 2), np.float32)
    spread = {"kick": 0.8, "snare": 1.0, "hat": 2.5, "hat_open": 2.0}
    base = {"kick": 0.7, "snare": 0.4, "hat": 0.14, "hat_open": 0.14}
    placed: dict[str, list] = {r: [] for r in steps}
    for i in range(n_bars):
        for role, on in _variation(steps, i).items():
            for step, vel in sorted(on.items()):
                at = (i * STEPS + step + swing * (step % 2)) * (song.bar / STEPS)
                jitter = (
                    0.0
                    if role == "kick" and step == 0
                    else rng.uniform(-spread[role], spread[role])
                )
                _place(
                    layers[role],
                    picks[role][0],
                    picks[role][1],
                    at,
                    base[role] * vel * 10 ** (jitter / 20),
                    rate,
                )
                placed[role].append(round(at / rate, 4))
    layers = {r: _finish_role(x, r, rate) for r, x in layers.items()}
    _balance(layers, rate)
    target = _song_level_db(song) + (
        UNDER_SONG_DB if "kick" in layers else NO_KICK_UNDER_DB
    )
    total = sum(layers.values())
    gain = 10 ** ((target - _db(total)) / 20)
    limit = CEILING / max(float(np.abs(total).max()), 1e-9) * 10 ** (MAX_PUSH_DB / 20)
    gain = min(gain, limit)
    curve = _soft_clip(total * gain) * np.float32(gain)
    layers = {r: (x * curve).astype(np.float32) for r, x in layers.items()}
    audio = sum(layers.values()).astype(np.float32)
    # where the song's own drums sit against the same arithmetic grid: the switch moves this far if not allowed for
    offset_ms = 1000 * found["phase"] * song.bar / STEPS / rate if found["bars"] else None
    report = {
        "song_drum_offset_ms": None if offset_ms is None else round(offset_ms, 1),
        "pattern": source,
        "family": family,
        "family_evidence": evidence,
        "warnings": warnings,
        "swing": round(swing, 3),
        "tuned_to_hz": root and round(root, 1),
        "steps": {r: sorted(v) for r, v in steps.items()},
        "sounds": {r: p[2] for r, p in picks.items()},
        "song_pattern": {k: found[k] for k in ("usable", "reason", "steady", "bars")},
        "level_vs_song_db": round(_db(audio) - _song_level_db(song), 2),
        "short_of_target_db": round(max(target - _db(audio), 0.0), 2),
        "kick_lead_s": round(picks["kick"][1] / rate, 6) if "kick" in picks else 0.0,  # a kick starts this long before its attack
        "peak_dbfs": round(20 * float(np.log10(np.abs(audio).max() + 1e-9)), 2),
        "hits_s": placed,
    }
    return {"audio": audio, "layers": layers, "report": report}


# --------------------------------------------------------------------------- #
# need and reinforcement
# --------------------------------------------------------------------------- #
def _groove_drums(
    groove: Groove | None, song: Song
) -> tuple[np.ndarray, np.ndarray, int]:
    """(drum signal, music it sits in, bars): the groove's drums layer, its window of the stem, or the 8 loudest
    drum bars of the song when there is no groove yet."""
    if groove is not None:
        frames = len(groove.audio)
        if "drums" in groove.layers:
            return groove.layers["drums"], groove.audio, groove.n_bars
        if groove.window_bar is not None:
            a = song.at(groove.window_bar)
            loop = song.stems["drums"][
                a : a + int(round(groove.window_bars * song.bar))
            ]
            if len(loop):
                return (
                    np.resize(loop, (frames, loop.shape[1])),
                    groove.audio,
                    groove.n_bars,
                )
        return np.zeros((frames, 2), np.float32), groove.audio, groove.n_bars
    n = min(8, max(song.bars, 1))
    power = [
        10 ** (_db(song.stems["drums"][song.at(i) : song.at(i + 1)]) / 10)
        for i in range(max(song.bars, 1))
    ]
    w = int(np.argmax(np.convolve(power, np.ones(n), mode="valid")))
    a, b = song.at(w), song.at(w + n)
    return song.stems["drums"][a:b], song.mix[a:b], n


def _hit_level(
    x: np.ndarray, times: np.ndarray, rate: int, length_s: float = 0.08
) -> float:
    """RMS in dB of ``x`` over the ``length_s`` after each hit."""
    n = int(length_s * rate)
    parts = [x[max(t, 0) : t + n] for t in times if t < len(x)]
    return _db(np.concatenate(parts)) if parts else -120.0


def needs(groove: Groove | None, song: Song) -> dict:
    """``dict(action="none"|"reinforce"|"beat", reason, ...measurements)``."""
    drums, music, bars = _groove_drums(groove, song)
    d = _Drums(drums, song.rate)
    onsets = {r: d.onsets(r) for r in BANDS}
    phase, swing = _grid(onsets, song.bar, 0, bars)
    m = _matrix(onsets, song.bar, 0, bars, phase, swing, song.rate)
    total = _db(music)
    kicks = onsets["kick"][0]
    low = _band(_mono(drums), song.rate, *BANDS["kick"])
    out = {
        "drums_db": round(_db(drums) - total, 1),
        "kick_db": round(_hit_level(low, kicks, song.rate) - total, 1),
        "hits_per_bar": round(float((m[:, :2] > 0).sum() / max(bars, 1)), 2),
        "steady": round(_agreement(m), 2),
    }
    if out["drums_db"] < BEAT_DRUMS_DB:
        action, why = "beat", f"the drums are {-out['drums_db']:.0f} dB under the music"
    elif out["hits_per_bar"] < BEAT_HITS:
        action, why = "beat", f"only {out['hits_per_bar']} kick or snare hits a bar"
    elif out["steady"] < BEAT_STEADY:
        action, why = (
            "beat",
            f"the drum pattern does not repeat (agreement {out['steady']})",
        )
    elif not len(kicks):
        action, why = (
            "reinforce" if len(onsets["snare"][0]) else "beat"
        ), "no kick in the drums"
    elif out["drums_db"] < WEAK_DRUMS_DB:
        action, why = (
            "reinforce",
            f"the drums are {-out['drums_db']:.0f} dB under the music",
        )
    elif out["kick_db"] < WEAK_KICK_DB:
        action, why = (
            "reinforce",
            f"the kick is {-out['kick_db']:.0f} dB under the music",
        )
    else:
        action, why = "none", "the song's own drums are strong enough"
    return out | {"action": action, "reason": why}


def _phase_fit(
    drum_low: np.ndarray, hit: np.ndarray, onset: int, times: np.ndarray, rate: int
) -> tuple:
    """(polarity, lag in frames, correlation) that best line the sample's low end up with the existing kick."""
    low = _band(_mono(hit), rate, *BANDS["kick"])[: int(0.12 * rate)]
    lags = np.arange(-int(LAG_S * rate), int(LAG_S * rate) + 1, 4)
    score = np.zeros(len(lags))
    norm = 0.0
    for t in times:
        for k, lag in enumerate(lags):
            a = t + lag - onset
            if a < 0 or a + len(low) > len(drum_low):
                continue
            score[k] += float(drum_low[a : a + len(low)] @ low)
        a = max(t - onset, 0)
        seg = drum_low[a : a + len(low)]
        norm += float(np.linalg.norm(seg) * np.linalg.norm(low[: len(seg)]))
    k = int(np.argmax(np.abs(score)))
    return (
        (1.0 if score[k] >= 0 else -1.0),
        int(lags[k]),
        float(abs(score[k]) / (norm + 1e-12)),
    )


def _under_ceiling(base: np.ndarray, add: np.ndarray, rate: int, ceiling: float | None = None) -> np.ndarray:
    """Turn the added layer (never the groove) down just where the sum would pass the groove's peak or -1 dBFS."""
    ceiling = max(float(np.abs(base).max(initial=0)), CEILING) if ceiling is None else ceiling
    room = np.where(add >= 0, ceiling - base, ceiling + base)
    keep = np.clip(room / np.maximum(np.abs(add), 1e-9), 0, 1).min(axis=1)
    n = max(int(0.004 * rate), 1)
    keep = uniform_filter1d(minimum_filter1d(keep, 2 * n + 1), n)
    return (add * keep[:, None]).astype(np.float32)


class _StemCheck:
    """Each hit of a layer against the song's own drum stem (not the groove, not the rendered sum)."""

    def __init__(self, groove: Groove, song: Song, role: str, hit: np.ndarray, onset: int):
        rate = song.rate
        self.song, self.groove, self.role = song, groove, role
        self.stem = _attack_env(_mono(song.stems["drums"]), rate, role)
        pad = int(0.2 * rate)
        self.alone = np.zeros((2 * pad + len(hit), 2), np.float32)
        _place(self.alone, hit, onset, pad, 1.0, rate)
        self.pad, self.sample = pad, _attack_env(_mono(self.alone), rate, role)

    def off_s(self, t: int) -> float | None:
        """The worse of two errors, in seconds, for a sample placed at groove frame ``t``: the stem's attack against
        ``t``, and the shift that best lays the sample's rise on the stem's. None: the stem shows no hit to judge."""
        rate, song, groove = self.song.rate, self.song, self.groove
        period = groove.window_bars * song.bar
        at = song.at(groove.window_bar) + t - int(round(int(max(t, 0) // period) * period))
        before, after, reach = int(0.05 * rate), int(0.08 * rate), int(0.06 * rate)
        if at - before - reach < 0:  # the first bar of the song: pad with the silence before it
            stem, at = np.pad(self.stem, (before + reach, 0)), at + before + reach
        else:
            stem = self.stem
        # timed from two places: a doubled or two-stage hit gives two answers, and the worse one counts
        found = [attack(stem, at + int(0.01 * rate), rate, LOOK_BACK_S[self.role] + 0.01, 0.02),
                 attack(stem, at + int(0.015 * rate), rate, 0.045, 0.01)]
        mine = np.maximum(np.diff(self.sample[self.pad - before : self.pad + after]), 0)
        lags = np.arange(-reach, reach + 1, max(rate // 2000, 1))
        score = np.full(len(lags), -1.0)
        for k, lag in enumerate(lags):
            seg = stem[at + lag - before : at + lag + after]
            if len(seg) == len(mine) + 1:
                score[k] = float(mine @ np.maximum(np.diff(seg), 0))
        if None in found or score.max() <= 0:
            return None
        return max(*(abs(f - at) / rate for f in found), abs(float(lags[int(np.argmax(score))])) / rate)


def _largest(ok, hi: float) -> float:
    """Largest gain in [0, hi] for which ``ok`` holds (``ok`` holds at 0)."""
    if ok(hi):
        return hi
    lo = 0.0
    for _ in range(14):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ok(mid) else (lo, mid)
    return lo


def reinforce(
    groove: Groove, song: Song, *, library=None, seed: int = 0, force: bool = False
) -> Groove:
    """``groove`` with a kick/clap layer on its own drum attacks, or unchanged with the reason in
    ``report["beat_layer"]``. ``force`` skips the need test (the hits still have to exist).
    """
    need = needs(groove, song)

    def unchanged(reason):
        return replace(
            groove,
            report=groove.report
            | {"beat_layer": need | {"added": False, "reason": reason}},
        )

    if need["action"] != "reinforce" and not force:
        return unchanged(need["reason"])
    if groove.window_bar is None:
        return unchanged("the groove names no song window, so no hit can be checked against the drum stem")
    rate = song.rate
    drums = _groove_drums(groove, song)[0]
    # the end of the loop leads into its start: without it beat 1 has no rise to time and is placed 6 ms late
    lead = min(int(0.2 * rate), len(drums))
    d = _Drums(np.concatenate((drums[-lead:], drums)), rate)
    lib = _resolve(library)
    total = _db(groove.audio)
    drum_low = _band(_mono(drums), rate, *BANDS["kick"])
    base = groove.audio.astype(np.float32)
    add = np.zeros_like(base)
    info: dict = {}
    for role in ("kick", "snare"):
        times, strength = d.onsets(role)
        near = times >= lead - int(SEARCH_S * rate)  # a hit just before frame 0 is beat 1's
        times, strength = times[near] - lead, strength[near]
        found = times
        if (
            role == "snare"
        ):  # a kick's click also reaches the snare band: keep hits with real mid energy
            level = np.array(
                [_hit_level(d.env["snare"], [t + lead], rate, 0.04) for t in times]
            )
            times = times[level > np.percentile(level, 75) - 6] if len(times) else times
        detected = times
        if not len(detected):
            continue
        target_hz = None
        if role == "kick" and len(times):
            ring = int(0.15 * rate)
            target_hz = fundamental(
                np.concatenate([drums[t : t + ring] for t in times[:32]]), rate
            )
            target_hz = target_hz or fundamental(song.stems["bass"], rate)
        entry, semis = _pick(lib, role, "clap", 60 / song.bpm, target_hz, seed, sharp=True)
        hit, onset = _sample(lib, entry, rate, role)
        hit = _finish_role(_repitch(hit, semis), role, rate)
        onset = int(round(onset * 2 ** (-semis / 12)))
        sign, lag, corr = (
            _phase_fit(drum_low, hit, onset, times, rate)
            if role == "kick" and len(times)
            else (1.0, 0, 0.0)
        )
        if role == "kick" and corr < PHASE_TRUST:
            sign, lag = 1.0, 0  # the two low ends are unrelated: keep the measured attack
        check = _StemCheck(groove, song, role, hit, onset)
        off = {int(t): check.off_s(int(t) + lag) for t in times}
        times = np.array([t for t in times if off[int(t)] is not None and off[int(t)] <= STEM_LIMIT_S], int)
        dropped = [{"t_s": round(float(t) / rate, 3),
                    "off_ms": None if off[int(t)] is None else round(1000 * off[int(t)], 1)}
                   for t in detected if t not in times]
        if role == "kick" and len(times) < MIN_KICKS_KEPT * len(detected):
            info[role] = {"added": False, "detected": int(len(detected)), "kept": int(len(times)), "dropped": dropped}
            why = (f"only {len(times)} of {len(detected)} kicks can be placed within {1000 * STEM_LIMIT_S:g} ms of "
                   "the drum stem: nothing was added")
            return replace(groove, report=groove.report | {
                "beat_layer": need | {"added": False, "reason": why, "parts": info}})
        if not len(times):
            info[role] = {"added": False, "reason": "no hit can be placed", "dropped": dropped}
            continue
        velocity = strength[np.isin(found, times)]
        layer = np.zeros_like(base)
        for t, v in zip(times, velocity):
            _place(layer, hit, onset, t + lag, sign * (0.7 + 0.3 * v), rate)
        lo, hi = BANDS[role]
        have = _band(_mono(drums), rate, lo, hi)  # the drums alone: a loud bass is not a kick
        new = _band(_mono(layer), rate, lo, hi)
        length = 0.08 if role == "kick" else 0.05
        now = _hit_level(have, times, rate, length)
        want = min(total + KICK_TARGET_DB, now + MAX_HIT_RISE_DB) if role == "kick" else now + 2.0
        if now >= want:
            info[role] = {"added": False, "reason": "already loud enough", "dropped": dropped}
            continue
        gain = _largest(
            lambda g: _hit_level(have + g * new, times, rate, length) <= want, 2.0
        )
        gain = _largest(lambda g: _db(base + add + g * layer) - total <= MAX_RISE_DB, gain)
        risen = _hit_level(have + gain * new, times, rate, length) - now
        if risen < MIN_RISE_DB:
            info[role] = {"added": False, "reason": "no room to add it audibly", "dropped": dropped}
            continue
        add += (gain * layer).astype(np.float32)
        info[role] = {
            "added": gain > 0,
            "hits": int(len(times)),
            "detected": int(len(detected)),
            "dropped": dropped,
            "sound": entry.path,
            "licence": entry.license,
            "semitones": round(semis, 2),
            "polarity": int(sign),
            "lag_ms": round(1000 * lag / rate, 2),
            "low_correlation": round(corr, 2),
            "rise_at_hits_db": round(risen, 1),
            "hits_s": [round(float(t + lag) / rate, 4) for t in times],
        }
    add = _under_ceiling(base, add, rate)
    if not np.any(add):
        return unchanged("no kick or clap attacks to follow, or no headroom")
    layers = dict(groove.layers) or {"groove": base}
    layers["beat"] = add
    report = need | {
        "added": True,
        "parts": info,
        "rise_db": round(_db(base + add) - total, 2),
    }
    return replace(
        groove,
        audio=base + add,
        layers=layers,
        source="stems+beat",
        report=groove.report | {"beat_layer": report},
    )


# --------------------------------------------------------------------------- #
# a made kick that a heavy sub covers (DJAI-528)
# --------------------------------------------------------------------------- #
# A kick is judged in two bands, each as its level just after the hit over the same window half a beat later. A phone plays
# little below about 150 Hz, so the attack is what shows there (DJAI-528, corrected).
KICK_BANDS = {"attack": (1500.0, 5000.0), "low end": (40.0, 110.0)}
KICK_WINDOW_S = 0.06
# Under these a part is too weak and the action is offered. From references, not from the song that asked (27 Dec 2026):
# full mixes of two songs with their own kick read 3.4 and -1.6 dB attack, 2.7 and 5.7 dB low end; a synthetic kick without
# a click reads 0.1 dB attack, one with a click 10 dB or more. Uncalibrated: no listener has judged these limits.
KICK_CLEAR_DB = {"attack": 3.0, "low end": 2.5}
# What a part that is too weak is raised to: the attack between the synthetic soft and clear clicks, the low end as in the
# trial sent to the owner (not yet answered).
CLEAR_KICK_TARGET_DB = {"attack": 12.0, "low end": 4.4}
DIP_GAIN, DIP_S = 0.45, 0.16     # the song's low end under each hit; the trial sent to the owner, not yet answered
_KICK_S = 0.16                   # length of the added kick


def _band_of(x: np.ndarray, rate: int, band) -> np.ndarray:
    return sosfiltfilt(butter(4, (band[0], min(band[1], 0.45 * rate)), "bandpass", fs=rate, output="sos"), x, axis=0)


def kick_standout_db(audio: np.ndarray, rate: int, hits, beat: float, part: str) -> float | None:
    """How much louder the band ``part`` of ``KICK_BANDS`` is just after the kicks (frames ``hits``) than half a beat later
    (``beat``: frames a beat), in dB. None under two hits."""
    hits = np.sort(np.asarray(hits, int))
    if len(hits) < 2:
        return None
    width = min(int(KICK_WINDOW_S * rate), int(0.4 * beat))
    mono = _mono(audio)
    y = _band_of(mono, rate, KICK_BANDS[part])
    floor = 1e-4 * float(np.mean(np.square(mono))) + 1e-12        # 40 dB under the programme: fainter is not a kick

    def power(starts):
        parts = [y[a:a + width] for a in starts if 0 <= a and a + width <= len(y)]
        return float(np.mean(np.square(np.concatenate(parts)))) if parts and width else 0.0

    on, between = power(hits), power(hits + int(beat / 2))
    return float(10 * np.log10((on + floor) / (between + floor)))


def kick_reading(audio: np.ndarray, rate: int, hits, beat: float) -> dict | None:
    """``{"attack": dB, "low end": dB}`` for the kicks, or None under two of them."""
    found = {part: kick_standout_db(audio, rate, hits, beat, part) for part in KICK_BANDS}
    return None if None in found.values() else {k: round(v, 1) for k, v in found.items()}


def kick_missing(reading: dict | None) -> list[str]:
    """Which of the two is too weak."""
    return [part for part, limit in KICK_CLEAR_DB.items() if reading and reading[part] < limit]


def _new_kick(rate: int) -> tuple[np.ndarray, np.ndarray]:
    """``(body, attack)``: a 110 to 50 Hz thump and a short 1.5 to 5 kHz click that a small speaker shows."""
    t = np.arange(int(_KICK_S * rate)) / rate
    sweep = 2 * np.pi * np.cumsum(50 + 60 * np.exp(-t * 35)) / rate
    body = np.tanh(2 * np.sin(sweep)) / np.tanh(2) * np.exp(-t * 9)      # saturated: more weight under the same peak * np.minimum(t / 0.002, 1.0) * np.clip((_KICK_S - t) / 0.02, 0, 1)
    noise = np.random.default_rng(0).standard_normal(len(t))
    click = sosfiltfilt(butter(4, (1500.0, min(5000.0, 0.45 * rate)), "bandpass", fs=rate, output="sos"), noise)
    click *= np.exp(-t * 350) * np.minimum(t / 0.0005, 1.0)
    return body.astype(np.float32), (click / max(np.abs(click).max(), 1e-9)).astype(np.float32)


def clear_kick(audio: np.ndarray, rate: int, hits, beat_frames: float, *, beat: np.ndarray | None = None, fix=None,
               target: dict | None = None) -> tuple[np.ndarray, dict]:
    """``(audio with a kick that is heard, report)``. For what is missing (``fix``, else ``kick_missing``): the low end of
    the music (``audio`` less ``beat``) dips to ``DIP_GAIN`` under each hit and a kick body is added for "low end"; a short
    click is added for "attack". Each is raised until its band reaches ``target``, never past the input's peak or -1 dBFS.
    Nothing outside the hits changes and nothing moves off ``hits``. ``reached`` says whether every target was met.
    Loudness is left to the file's final levelling."""
    hits = np.sort(np.asarray(hits, int))
    target = {**CLEAR_KICK_TARGET_DB, **(target or {})}
    before = kick_reading(audio, rate, hits, beat_frames)
    fix = kick_missing(before) if fix is None else list(fix)
    report = {"hits": len(hits), "fixed": fix, "before": before, "after": before, "reached": False}
    if before is None or not fix:
        return audio, report
    body, click = _new_kick(rate)
    window = np.zeros(len(audio), np.float32)
    n, up, down = int(DIP_S * rate), max(int(0.005 * rate), 1), max(int(0.02 * rate), 1)
    shape = np.concatenate([np.linspace(0, 1, up), np.ones(max(n - up - down, 0)), np.linspace(1, 0, down)])
    kick, tick = np.zeros(len(audio), np.float32), np.zeros(len(audio), np.float32)
    for hit in hits[(hits >= 0) & (hits < len(audio))]:
        start = max(hit - up, 0)
        piece = shape[:len(audio) - start]
        window[start:start + len(piece)] = np.maximum(window[start:start + len(piece)], piece)
        for out, sound in ((kick, body), (tick, click)):
            piece = sound[:len(audio) - hit]
            out[hit:hit + len(piece)] += piece
    base = audio
    if "low end" in fix:
        music = audio - (0 if beat is None else beat)
        base = (audio - (1 - DIP_GAIN) * _band_of(music, rate, (30.0, 120.0)) * window[:, None]).astype(np.float32)
    ceiling = max(float(np.abs(audio).max(initial=0)), CEILING)

    def raised(under: np.ndarray, sound: np.ndarray, part: str, signs) -> np.ndarray:
        def made(gain: float, sign: int):
            add = np.repeat((sign * gain * sound)[:, None], audio.shape[1], axis=1).astype(np.float32)
            out = under + _under_ceiling(under, add, rate, ceiling)
            return out, kick_standout_db(out, rate, hits, beat_frames, part)

        lo, hi = 0.0, 1.0
        (out, got), sign = max(((made(hi, s), s) for s in signs), key=lambda x: x[0][1])     # the sign that does not cancel
        if got >= target[part]:
            for _ in range(8):
                mid = (lo + hi) / 2
                trial, value = made(mid, sign)
                if value >= target[part]:
                    hi, out = mid, trial
                else:
                    lo = mid
        return out

    out = base
    if "low end" in fix:
        out = raised(out, kick, "low end", (1, -1))
    if "attack" in fix:
        out = raised(out, tick, "attack", (1,))
    after = kick_reading(out, rate, hits, beat_frames)
    return out, {**report, "after": after, "reached": all(after[p] >= target[p] - 0.05 for p in fix)}


# --------------------------------------------------------------------------- #
# a beat under the song's own drumless opening and verse (DJAI-481, DJAI-483)
# --------------------------------------------------------------------------- #
def drum_states(song: Song) -> list[str]:
    """Per bar: "none" (no drums), "thin" (some, or no kick) or "full", against the song's own full drum level."""
    level = _bar_drums_db(song)
    full = float(np.percentile(level, 75)) if len(level) else -120.0
    if full - _song_level_db(song) < NO_STEM_DB:
        return ["none"] * len(level)  # a song without drums: its own loudest bars are not a reference
    states = ["none" if x < full - NO_DRUMS_DB else "thin" if x < full - THIN_DRUMS_DB else "full" for x in level]
    low = _band(_mono(song.stems["drums"]), song.rate, *BANDS["kick"])
    kick = np.array([_db(low[song.at(i) : song.at(i + 1)]) for i in range(song.bars)])
    full_kick = float(np.percentile(kick, 75)) if len(kick) else -120.0
    if full_kick < full - KICK_SONG_DB:
        return states
    return ["thin" if x == "full" and k < full_kick - KICK_GONE_DB else x for x, k in zip(states, kick)]


def low_drums_enter(song: Song, from_bar: int) -> int | None:
    """The first bar from ``from_bar`` on where the song's own low drums (the kick band of its drum stem) are loud enough
    to carry a beat (``BEAT_DRUMS_DB`` against the whole song) two bars in a row. None when they never are. For songs
    whose drums are too few to count as their own loud bars (``drum_states`` says "none" everywhere)."""
    low = _band(_mono(song.stems["drums"]), song.rate, *BANDS["kick"])
    line = _song_level_db(song) + BEAT_DRUMS_DB
    heard = [_db(low[song.at(i) : song.at(i + 1)]) >= line for i in range(song.bars)]
    return next((b for b in range(max(from_bar, 0), song.bars - 1) if heard[b] and heard[b + 1]), None)


def _bar_drums_db(song: Song) -> np.ndarray:
    return np.array([_db(song.stems["drums"][song.at(i) : song.at(i + 1)]) for i in range(song.bars)])


def _runs(bars: list[int]) -> list[list[int]]:
    out: list[list[int]] = []
    for b in bars:
        if out and b == out[-1][-1] + 1:
            out[-1].append(b)
        else:
            out.append([b])
    return out


def _breaks(states: list[str]) -> set[int]:
    """Bars of the song's own breaks: up to BREAK_BARS without full drums, between two full bars on each side. Sparse
    bars that only alternate with full ones are not breaks: the drums have not entered yet."""
    gaps = _runs([i for i, s in enumerate(states) if s != "full"])
    return {b for g in gaps if len(g) <= BREAK_BARS and states[max(g[0] - 2, 0) : g[0]] == ["full"] * 2
            and states[g[-1] + 1 : g[-1] + 3] == ["full"] * 2 for b in g}


def _lone_full_bars(states: list[str], asked: list[int], breaks: set[int]) -> set[int]:
    """Single full bars with a bar to cover on each side: left alone, two different beats
    would take turns bar by bar."""
    cover = {b for b in asked if states[b] != "full" and b not in breaks}
    return {b for b in asked if states[b] == "full" and {b - 1, b + 1} <= cover}


def _drum_entry(states: list[str], after: int) -> int | None:
    """The first bar at or after ``after`` from which the drums play fully for four bars."""
    for b in range(max(after, 0), len(states) - 3):
        if states[b : b + 4] == ["full"] * 4:
            return b
    return None


def _jaccard(a: np.ndarray, b: np.ndarray) -> float:
    return float((a & b).sum() / max((a | b).sum(), 1))


def _donor(states: list[str], hits: np.ndarray, level: np.ndarray, entry: int | None, nearest: bool = False) -> dict | None:
    """The 4 drum bars to borrow: full, even, on the entry's phrase grid, no fill in the middle, nearest the entry.
    ``hits`` is (bars, roles * 16) booleans of kick and snare."""
    anchor = entry if entry is not None else 0
    best = None
    for start in range(anchor % 4, len(states) - 3, 4):
        four = range(start, start + 4)
        if any(states[b] != "full" for b in four) or np.ptp(level[list(four)]) > DONOR_SPREAD_DB:
            continue
        usual = hits[list(four)].mean(axis=0) >= 0.5
        like = [_jaccard(hits[b], usual) for b in four]
        if min(like[1:3]) < DONOR_MIDDLE_LIKE or not usual.any():
            continue
        away = abs(start - anchor) // 4
        score = float(np.mean(like)) - 0.02 * away
        if nearest:                                     # the closest phrase, the one before when two are as close
            score = -away + 0.001 * (start < anchor) + 0.0001 * float(np.mean(like))
        if best is None or score > best["score"]:
            best = {"bar": start, "score": score, "steady": round(float(np.mean(like)), 2), "usual": usual}
    return best


def _fill_bar(states: list[str], hits: np.ndarray, level: np.ndarray, donor: dict, entry: int) -> int | None:
    """A bar before a later phrase line whose pattern leaves the usual one: the song's own fill."""
    ref = float(np.median(level[donor["bar"] : donor["bar"] + 4]))
    for b in range(entry + 3, min(entry + 40, len(states)), 4):
        if states[b] == "full" and abs(level[b] - ref) <= DONOR_SPREAD_DB and _jaccard(hits[b], donor["usual"]) < 0.6:
            return b
    return None


def _stem_hits(drums: np.ndarray, rate: int, floor_db: float) -> np.ndarray:
    """Frames of the drum hits in a stretch of stem that are loud enough to be heard (not separator noise)."""
    d = _Drums(drums, rate)
    every = np.sort(np.concatenate([d.onsets(r)[0] for r in BANDS]))
    return np.array([t for t in every if _db(drums[t : t + int(0.05 * rate)]) > floor_db], int)


def _borrow(song: Song, run: list[int], donors: list[int], shift: int = 0) -> np.ndarray:
    """The donors' drum stem laid under ``run``, ``shift`` frames later than on their own lines (read from further back
    in the song, so a moved bar leaves no silence); joins crossfade just before each bar line, so no downbeat is touched
    and the last bar ends on the line."""
    stem = song.stems["drums"]
    start, n = song.at(run[0]), int(JOIN_S * song.rate)
    out = np.zeros((song.at(run[-1] + 1) - start + n, 2), np.float32)
    up = np.linspace(0, 1, n, dtype=np.float32)[:, None]
    for b, d in zip(run, donors):
        length = song.at(b + 1) - song.at(b)
        a = song.at(d) - n - shift
        seg = np.zeros((length + n, 2), np.float32)
        part = stem[max(a, 0) : a + length + n]
        seg[max(-a, 0) : max(-a, 0) + len(part)] = part
        seg[:n] *= up
        seg[-n:] *= 1 - up
        out[song.at(b) - start : song.at(b) - start + length + n] += seg
    return out  # begins ``n`` frames before the first bar line


def _hats_left_behind(song: Song, start: int, layer: np.ndarray) -> dict | None:
    """Facts when the song's own hats under ``layer`` cannot be taken out cleanly: the drum stem holds a busy hat
    pattern without a kick, the same hats still sound in the music without the drum stem, and the borrowed beat plays
    nothing over them. Taking the stem out then leaves a thin copy of the pattern beside our beat (DJAI-497).
    ``effect``: the hits do not follow the 16ths, so they are a sound effect (a camera shutter) and no hats (DJAI-498)."""
    rate, w, end = song.rate, int(0.05 * song.rate), start + len(layer)
    drums, bars = _mono(song.stems["drums"]), len(layer) / song.bar

    def hits(role: str) -> tuple[np.ndarray, np.ndarray]:
        env = _envelope(_band(drums, rate, *BANDS[role]), rate, 0.003)
        blocks = env[start:end][: len(layer) // w * w].reshape(-1, w)
        loud = blocks.max(axis=1) > np.percentile(env, 99) * 10 ** (GHOST_HIT_DB / 20)
        return (blocks.argmax(axis=1) + np.arange(len(blocks)) * w)[loud], blocks.max(axis=1)[loud]

    at, own = hits("hat")
    if len(at) < GHOST_HATS * bars or len(hits("kick")[0]) >= GHOST_KICKS * bars:
        return None
    music = song.mix[start:end] - song.stems["drums"][start:end]
    if "vocals" in song.stems:
        music = music - song.stems["vocals"][start:end]     # an "s" is no hat

    def beside(x: np.ndarray) -> float:
        env = _envelope(_band(_mono(x), rate, *BANDS["hat"]), rate, 0.003)
        there = np.array([env[max(t - w // 5, 0) : t + w // 5].max() for t in at])
        return float(np.median(20 * np.log10((there + 1e-9) / own)))

    left, ours = beside(music), beside(layer)
    if left < GHOST_LEFT_DB or ours > GHOST_MASK_DB:
        return None
    onsets = _Drums(song.stems["drums"][start:end], rate).onsets("hat")[0]
    onsets = onsets[[bool(np.abs(at - t).min() < w) for t in onsets]]
    place = np.exp(2j * np.pi * onsets / (song.bar / STEPS))
    off = np.abs(np.angle(place * np.conj(place.mean()))) / (2 * np.pi)
    on_grid = float(np.mean(off < EFFECT_NEAR)) if len(off) else 1.0
    return {"hats_per_bar": round(len(at) / bars, 1), "left_in_music_db": round(left, 1),
            "beat_over_them_db": round(ours, 1), "on_grid": round(on_grid, 2), "effect": on_grid < EFFECT_ON_GRID}


def _left_of_effect(music: np.ndarray, drums: np.ndarray, rate: int) -> np.ndarray:
    """What is still in ``music`` of the effect that ``drums`` holds, to be taken out: while the effect sounds, each bin
    it reaches above ``CLEAN_FROM_HZ`` comes down to the usual level of the music just before and after."""
    size, hop = 2048, 512
    freq, _, d = stft(_mono(drums), rate, nperseg=size, noverlap=size - hop)
    d, high = np.abs(d), freq >= CLEAN_FROM_HZ
    level = np.sqrt((d[high] ** 2).sum(axis=0))
    busy = level > np.percentile(level, 99) * 10 ** (GHOST_HIT_DB / 20)
    busy = np.convolve(busy, np.ones(3), "same") > 0            # the frames beside a hit hold a part of it
    around = int(CLEAN_AROUND_S * rate / hop)
    out = np.zeros_like(music)
    for ch in range(music.shape[1]):
        _, _, m = stft(music[:, ch], rate, nperseg=size, noverlap=size - hop)
        size_m, keep = np.abs(m), np.ones(m.shape)
        for k in np.flatnonzero(busy):
            near = np.arange(max(k - around, 0), min(k + around + 1, m.shape[1]))
            calm = near[~busy[near]]
            if len(calm) < 3:
                continue
            usual = np.median(size_m[:, calm], axis=1)
            hit = high & (d[:, k] > CLEAN_BIN * size_m[:, k]) & (size_m[:, k] > usual)
            keep[hit, k] = usual[hit] / size_m[hit, k]
        _, left = istft(m * (1.0 - keep), rate, nperseg=size, noverlap=size - hop)
        out[:, ch] = np.pad(left, (0, max(len(out) - len(left), 0)))[: len(out)]
    return out


def _timing_shift(song: Song, donor_bar: int, entry: int) -> int:
    """Frames to move the borrowed bars so that they sit where the drums at the entry sit: the median gap between hits
    at the same place in the bar (0 when too few hits pair up)."""
    def places(first: int) -> list[np.ndarray]:
        a = song.at(first)
        hits = _Drums(song.stems["drums"][a : song.at(min(first + 4, song.bars))], song.rate)
        t = np.sort(np.concatenate([hits.onsets(r)[0] for r in ("kick", "snare")]))
        return [t[(t >= song.at(b) - a) & (t < song.at(b + 1) - a)] - (song.at(b) - a)
                for b in range(first, min(first + 4, song.bars))]

    gaps = []
    for mine, theirs in zip(places(donor_bar), places(entry)):
        for t in mine:
            if len(theirs):
                gap = theirs[np.abs(theirs - t).argmin()] - t
                if abs(gap) <= SHIFT_MAX_S * song.rate:
                    gaps.append(gap)
    return int(np.median(gaps)) if len(gaps) >= SHIFT_PAIRS else 0


def _low_stroke(low: np.ndarray, at: int, rate: int) -> tuple[int, float] | None:
    """``(frame it begins, peak)`` of the low stroke near ``at``: where the 10 ms level has risen a third of the way from
    the dip before it to its peak. None when nothing rises 6 dB there."""
    a, b = max(at - int(0.14 * rate), 0), min(at + int(0.11 * rate), len(low))
    if b - a < int(0.05 * rate):
        return None
    env = np.sqrt(np.maximum(uniform_filter1d(np.square(low[a:b], dtype=np.float64), max(int(0.01 * rate), 1)), 0.0))
    lo, hi = max(at - int(0.045 * rate) - a, 0), min(at + int(0.09 * rate) - a, len(env))
    if hi <= lo:
        return None
    top = lo + int(np.argmax(env[lo:hi]))
    start = max(top - int(0.08 * rate), 0)
    dip = start + int(np.argmin(env[start : top + 1]))
    if env[top] <= 1e-5 or env[top] < 2 * env[dip]:
        return None
    return a + dip + int(np.argmax(env[dip : top + 1] >= env[dip] + 0.3 * (env[top] - env[dip]))), float(env[top])


def _one_stroke(kick: np.ndarray, song_low: np.ndarray, hits: list[int], lead: int, rate: int) -> tuple[np.ndarray, list, list]:
    """``(kick, moved, left_out)``, ``left_out`` as the (from, to) frames of each kick taken away: the made kick layer with one low stroke a beat. Where the song has its own within
    ``DOUBLE_S``: ours moves onto it (at most ``ONE_S``, and only while ours is clearly the stronger), else it is left out.
    Every other sample stays. ``hits``: the frames of our attacks; ``lead``: a hit starts this many frames before."""
    out, moved, dropped = kick.copy(), [], []
    mono = _band(_mono(kick), rate, *SONG_STROKE_HZ)
    ramp = max(int(0.002 * rate), 1)
    for i, at in enumerate(hits):
        ours, theirs = _low_stroke(mono, at, rate), _low_stroke(song_low, at, rate)
        if ours is None or theirs is None or theirs[1] < ours[1] * 10 ** (DOUBLE_DB / 20):
            continue
        off = theirs[0] - ours[0]
        if abs(off) > DOUBLE_S * rate:
            continue
        a = max(at - lead, 0)
        b = max(hits[i + 1] - lead, a) if i + 1 < len(hits) else len(kick)
        piece = kick[a:b].copy()
        fade = min(ramp, len(piece) // 2)
        out[a:b] = 0
        if fade:
            out[a : a + fade] = piece[:fade] * np.linspace(1, 0, fade, dtype=np.float32)[:, None]
        if abs(off) <= ONE_S * rate and theirs[1] < ours[1] * 10 ** (AS_STRONG_DB / 20):
            out[a:b] = 0
            x = max(a + off, 0)
            n = min(len(piece), len(out) - x)
            out[x : x + n] += piece[:n]
            moved.append((at, off))
        else:
            dropped.append((a, b))
    return out, moved, dropped


def _stops(song: Song, start: int, end: int) -> list[tuple[int, int]]:
    """The beats of the untouched song between ``start`` and ``end`` in which it stops: the whole mix ``BREAK_UNDER_DB``
    under its own loud beats. A singer or an instrument alone stays well over that line. Runs that touch are one."""
    beat = song.bar / 4
    edges = [int(round(song.beat0 + k * beat)) for k in range(int((len(song.mix) - song.beat0) / beat) + 1)]
    levels = [_db(song.mix[a:b]) for a, b in zip(edges[:-1], edges[1:]) if a >= 0 and b > a]
    if not levels:
        return []
    line = float(np.percentile(levels, 75)) - BREAK_UNDER_DB
    out: list[tuple[int, int]] = []
    for a, b in zip(edges[:-1], edges[1:]):
        if b <= start or a >= end or a < 0 or b <= a or _db(song.mix[a:b]) >= line:
            continue
        if out and out[-1][1] == a:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


def _beat_edges(song: Song, start: int, end: int) -> list[tuple[int, int]]:
    beat = song.bar / 4
    first, last = int(np.floor((start - song.beat0) / beat)), int(np.ceil((end - song.beat0) / beat))
    edges = [int(round(song.beat0 + k * beat)) for k in range(first, last + 1)]
    return [(max(a, 0), min(b, len(song.mix))) for a, b in zip(edges[:-1], edges[1:]) if b > start and a < end and b > 0]


def own_fills_kept() -> bool:
    """``DJAI_OWN_FILLS=1``: a fill of the song's own drums stays where a beat is laid. Off until it was measured on real songs by the listener."""
    return os.environ.get("DJAI_OWN_FILLS", "0").strip() == "1"


def _fills(song: Song, start: int, end: int) -> list[tuple[int, int]]:
    """The beats between ``start`` and ``end`` in which the song's own drums play a fill: the drum stem ``FILL_OVER_DB``
    over its full bars, loud enough to carry a beat, with ``FILL_STROKES`` strokes or more (rises a fifth of the beat's
    steepest, 50 ms apart at least). They stay, and nothing is laid over them."""
    full = float(np.percentile(_bar_drums_db(song), 75))
    line = max(full + FILL_OVER_DB, _song_level_db(song) + BEAT_DRUMS_DB)
    hop = max(int(0.005 * song.rate), 1)
    env = np.sqrt(np.maximum(uniform_filter1d(np.square(_mono(song.stems["drums"]), dtype=np.float64), 2 * hop), 0.0))[::hop]
    rise = np.maximum(np.diff(env, prepend=env[:1]), 0.0)          # over the whole stem: a beat's edge is not a stroke
    out = []
    for a, b in _beat_edges(song, start, end):
        here = rise[a // hop : b // hop]
        if b > a and _db(song.stems["drums"][a:b]) >= line and here.max(initial=0.0) > 0 \
                and len(find_peaks(here, height=0.2 * here.max(), distance=10)[0]) >= FILL_STROKES:
            out.append((a, b))
    return out


def _blank(x: np.ndarray, spans: list[tuple[int, int]], rate: int) -> None:
    """``x`` to silence over ``spans`` (its own frames), with 2 ms fades outside them."""
    ramp = max(int(0.002 * rate), 1)
    for a, b in spans:
        i, j = max(a, 0), min(b, len(x))
        if j <= i:
            continue
        x[i:j] = 0
        k = min(ramp, i)
        if k:
            x[i - k : i] *= np.linspace(1, 0, k, dtype=np.float32)[:, None]
        k = min(ramp, len(x) - j)
        if k:
            x[j : j + k] *= np.linspace(0, 1, k, dtype=np.float32)[:, None]


def drums_play(drums: np.ndarray, mix: np.ndarray, rate: int, a: int, b: int) -> bool:
    """Do the song's own drums play in the bar from frame ``a`` to ``b`` of the untouched song? Its drum stem is more than leakage (``OWN_DRUMS_UNDER_DB``) and has low strokes on
    ``OWN_DRUM_STROKES`` of the four beats. The one answer to this for the engine (``drums_there``) and for the check of the finished file (``song_check.sheet``)."""
    long, a, b = b - a, max(a, 0), min(b, len(mix), len(drums))
    if b - a < long / 2 or _db(drums[a:b]) < _db(mix[a:b]) - OWN_DRUMS_UNDER_DB:
        return False
    pad = int(0.2 * rate)
    lo, hi = max(a - pad, 0), min(b + pad, len(mix))
    low = _band(_mono(drums[lo:hi]), rate, *SONG_STROKE_HZ)
    strokes = sum(_low_stroke(low, int(a - lo + k * long / 4), rate) is not None for k in range(4))
    return strokes >= OWN_DRUM_STROKES


def drums_there(song: Song, bar: int) -> bool:
    """The untouched song plays its own drums in this bar (``drums_play``). After the entry nothing of ours plays in such a bar."""
    return drums_play(song.stems["drums"], song.mix, song.rate, song.at(bar), song.at(bar) + int(round(song.bar)))


def _late_by(layer: np.ndarray, song: np.ndarray, rate: int, most_s: float = 0.03) -> int:
    """Frames by which the song's strokes come after the layer's over the same stretch (negative: before), from the rises
    of their low and high drum bands; 0 when neither has strokes to go by."""
    hop = max(int(0.001 * rate), 1)

    def rises(x: np.ndarray, band) -> np.ndarray:
        y = _band(_mono(x), rate, *band)
        env = np.sqrt(np.maximum(uniform_filter1d(np.square(y, dtype=np.float64), max(int(0.004 * rate), 1)), 0.0))[::hop]
        return np.maximum(np.diff(env, prepend=env[:1]), 0.0)

    most = int(most_s * rate / hop)
    score = np.zeros(2 * most + 1)
    for band in (BANDS["kick"], BANDS["snare"]):
        a, b = rises(layer, band), rises(song, band)
        n = min(len(a), len(b))
        norm = float(np.sqrt(np.dot(a[:n], a[:n]) * np.dot(b[:n], b[:n])))
        if n <= 2 * most or norm <= 0:
            continue
        score += np.array([np.dot(a[most : n - most], b[most + d : n - most + d]) for d in range(-most, most + 1)]) / norm
    return (int(np.argmax(score)) - most) * hop if score.max() > 0 else 0


def _keeps_time(song: Song, start: int, end: int) -> bool:
    """The untouched song has a low stroke of its own on at least half the beats between ``start`` and ``end``."""
    low = _band(_mono(song.mix), song.rate, *SONG_STROKE_HZ)
    beats = [a for a, b in _beat_edges(song, start, end) if a >= start - song.bar / 16]
    return bool(beats) and 2 * sum(_low_stroke(low, a, song.rate) is not None for a in beats) >= len(beats)


def stays_out(song: Song, bars: list[int], *, borrowed: bool) -> list[int]:
    """Which of the song's ``bars`` after the entry get nothing of ours, whatever the layer is made from: those in which the
    song plays its own drums (``drums_there``), and, for drums borrowed from elsewhere in the song, all of them where the
    song keeps its own time on any instrument (they are its own strokes a second time)."""
    if borrowed and bars and _keeps_time(song, max(song.at(bars[0]), 0), min(song.at(bars[-1] + 1), len(song.mix))):
        return list(bars)
    theirs = [b for b in bars if drums_there(song, b)]
    for a, b in zip(theirs[:], theirs[1:]):
        if 1 < b - a <= OWN_DRUM_GAP + 1:
            theirs += range(a + 1, b)
    return sorted(b for b in set(theirs) if b in bars)


def carry_through_stops(layer: np.ndarray, under: np.ndarray, song: Song, held: list[int]) -> int:
    """An intro keeps its beat where the song it is made from stops: ``layer`` (the intro's added beat, on the intro's clock
    over ``under``) gets, in a beat that is a hole, the layer's beat two beats away, lifted to its neighbours' level. ``held``:
    the song bar each intro bar shows. Returns how many beats were carried."""
    music = song.mix - song.stems["vocals"] if "vocals" in song.stems else song.mix
    loud = float(np.percentile([_db(song.mix[a:b]) for a, b in _beat_edges(song, 0, len(song.mix)) if b > a], 75))
    beat = song.bar / 4
    edges = [int(round(k * beat)) for k in range(len(held) * 4 + 1)]
    spans = list(zip(edges[:-1], edges[1:]))
    level = [_db(under[a:b] + layer[a:b]) if b <= len(layer) else -120.0 for a, b in spans]
    carried = 0
    for k in range(1, len(spans) - 1):
        a, b = spans[k]
        bar, q = held[k // 4], k % 4
        sa = int(round(song.at(bar) + q * beat))
        if _db(music[sa : sa + (b - a)]) >= loud - BREAK_UNDER_DB or level[k] >= min(level[k - 1], level[k + 1]) - HOLE_DB / 2 \
                or level[k] >= float(np.median([level[k - 1], level[k + 1]])) - HOLE_DB:
            continue
        source = next((j for j in (k - 2, k + 2, k - 4, k + 4) if 0 <= j < len(spans)
                       and np.abs(layer[spans[j][0] : spans[j][1]]).max(initial=0.0) > 1e-3), None)
        if source is None:
            continue
        n = min(int(JOIN_S * song.rate), (b - a) // 2, a)
        start = spans[source][0]
        piece = layer[max(start - n, 0) : start + (b - a)].copy()          # with what leads into its stroke
        piece = np.pad(piece, ((n - min(start, n), 0), (0, 0)))
        piece = np.pad(piece, ((0, n + b - a - len(piece)), (0, 0)))
        want = float(np.median([level[k - 1], level[k + 1]]))
        gain = min(10 ** ((want - _db(piece[n:])) / 20), CARRY_MOST)
        piece *= np.float32(gain)
        # the layer rings through a beat's edges: cross over just before each stroke, neither stroke touched
        up = np.sin(0.5 * np.pi * np.linspace(0, 1, n, dtype=np.float32))[:, None] ** 2
        layer[a - n : a] += (piece[:n] - layer[a - n : a]) * up
        piece[len(piece) - n :] += (layer[b - n : b] - piece[len(piece) - n :]) * up
        layer[a:b] = piece[n:]
        carried += 1
    return carried


def underlay(song: Song, bars: list[int], *, phase_bar: int | None = None, library=None, seed: int = 0) -> dict:
    """``dict(audio, report)``: a drum layer, as long as the song, to add under the given song bars (the opening and
    verse bars before the song's own drums enter). Its own drum bars first, a made beat only without usable drums.

    Sparse drums the song has in those bars are replaced, not doubled: the layer takes the own drum stem out where
    ours sounds, so mix plus layer is the mix without its drums plus the borrowed groove. Hats that cannot be taken
    out cleanly stay whole (``_hats_left_behind``); an effect that ignores the beat goes, with what is left of it.

    ``phase_bar`` (the bar verse 1 starts on) sets the phrase grid and takes the donor nearest the bars it covers;
    without it both follow the drums' own entry.

    A made beat listens to the song (``report["runs"]``: "kicks_moved", "kicks_left_out", "stops_s"): see ``_one_stroke``
    and ``_stops``. ``plain`` is the layer before that, for the intro, which is not the song's own place."""
    rate = song.rate
    out = np.zeros((len(song.mix), 2), np.float32)
    plain = out.copy()
    states, level = drum_states(song), _bar_drums_db(song)
    asked = sorted({int(b) for b in bars if 0 <= int(b) < song.bars})
    breaks = _breaks(states)
    lone = _lone_full_bars(states, asked, breaks)
    skipped = {"has full drums": [b for b in asked if states[b] == "full" and b not in lone],
               "the song's own break": [b for b in asked if states[b] != "full" and b in breaks]}
    wanted = [b for b in asked if b in lone or (states[b] != "full" and b not in breaks)]
    report: dict = {"asked": asked, "covered": wanted, "skipped": {k: v for k, v in skipped.items() if v},
                    "runs": [], "warnings": []}
    if lone:
        report["replaced_lone_full_bars"] = sorted(lone)
    if not wanted:
        return {"audio": out, "plain": plain, "report": report}
    full_db = float(np.percentile(level, 75))
    usable = "full" in states
    if not usable:  # nothing of its own to set the level by: take the music
        full_db = _song_level_db(song) - 3.0
    hits = None
    if usable:
        d = _Drums(song.stems["drums"], rate)
        onsets = {r: d.onsets(r) for r in BANDS}
        phase, swing = _grid(onsets, song.bar, song.beat0, song.bars)
        hits = _matrix(onsets, song.bar, song.beat0, song.bars, phase, swing, rate)[:, :2].reshape(song.bars, -1) > 0
    n = int(JOIN_S * rate)
    for run in _runs(wanted):
        start, end = song.at(run[0]), song.at(run[-1] + 1)
        entry = _drum_entry(states, run[-1] + 1)
        info: dict = {"bars": [run[0], run[-1]], "drum_entry_bar": entry}
        grid = None if phase_bar is None else phase_bar % 4 + 4 * round((run[0] - phase_bar % 4) / 4)
        donor = _donor(states, hits, level, entry if grid is None else grid,
                       nearest=grid is not None) if usable else None
        if donor:
            anchor = phase_bar if phase_bar is not None else entry if entry is not None else run[0]
            donors = [donor["bar"] + (b - anchor) % 4 for b in run]
            if entry == run[-1] + 1 and phase_bar is None:
                fill = _fill_bar(states, hits, level, donor, entry)
                if fill is not None:
                    donors[-1], info["fill_from_bar"] = fill, fill
            shift = 0 if entry is None else _timing_shift(song, donor["bar"], entry)  # later entry drums: ours later
            layer = _borrow(song, run, donors, shift)
            if entry is not None:
                info["shift_ms"] = round(shift / rate * 1000, 1)
            info |= {"source": "own", "donor_bar": donor["bar"], "donor_steady": donor["steady"]}
        else:
            made = make_beat(song, len(run), library=library, seed=seed)
            layer = np.zeros((end - start + n, 2), np.float32)
            part = made["audio"][: end - start]
            layer[n : n + len(part)] = part
            info |= {"source": "made", "pattern": made["report"]["pattern"]}
            kicks = (made["layers"].get("kick"), [n + int(round(t * rate)) for t in made["report"]["hits_s"].get("kick", [])],
                     int(round(made["report"]["kick_lead_s"] * rate)))
            report["warnings"] += made["report"]["warnings"]
        lead = min(n, start)
        layer = layer[n - lead :]
        theirs = _stem_hits(song.stems["drums"][start - lead : end], rate, full_db - FILL_UNDER_FULL_DB)
        span = end - start + lead
        replaced = np.ones(span, np.float32)                # where the song's own sparse drums come out
        ramp = min(int(0.004 * rate), span // 2)
        replaced[:ramp] = np.linspace(0, 1, ramp, dtype=np.float32)
        replaced[-ramp:] = np.linspace(1, 0, ramp, dtype=np.float32)
        last = song.at(run[-1]) + (song.at(run[-1] + 1) - song.at(run[-1])) // 2 - (start - lead)
        own_fill = theirs[theirs >= last]
        if entry == run[-1] + 1 and len(own_fill) >= FILL_HITS:  # the song plays its own fill: ours stops before it
            stop = int(own_fill[0])
            fade = min(int(0.01 * rate), stop)
            layer[stop - fade : stop] *= np.linspace(1, 0, fade, dtype=np.float32)[:, None]
            layer[stop:] = 0
            replaced[max(stop - fade, 0) : stop] *= np.linspace(1, 0, stop - max(stop - fade, 0), dtype=np.float32)
            replaced[stop:] = 0
            info["own_fill_at_s"] = round((start - lead + stop) / rate, 3)
        rest = song.mix[start:end] - song.stems["drums"][start:end]
        target = float(np.clip(min(full_db - UNDER_FULL_DB, _db(rest) + DRUMS_VS_MUSIC_DB),
                               full_db - MOST_UNDER_FULL_DB, full_db - UNDER_FULL_DB))
        sounding = layer[np.abs(layer).max(axis=1) > 1e-4]
        gain = 10 ** ((target - _db(sounding)) / 20) if len(sounding) else 0.0
        if donor:                                           # the song's own groove: its own level, a little under
            gain = 10 ** (-UNDER_DONOR_DB / 20)
        kept = _hats_left_behind(song, start - lead, layer[:span] * gain) if donor else None
        if kept:
            info["own_effect_removed" if kept["effect"] else "own_hats_kept"] = kept
            if not kept["effect"]:
                replaced[:] = 0
        own = song.stems["drums"][start - lead : end] * replaced[:, None]
        if kept and kept["effect"]:
            music = song.mix[start - lead : end] - song.stems["drums"][start - lead : end]
            if "vocals" in song.stems:
                music = music - song.stems["vocals"][start - lead : end]
            own = own + _left_of_effect(music, song.stems["drums"][start - lead : end], rate) * replaced[:, None]
        layer = _under_ceiling(song.mix[start - lead : end] - own,
                               (layer[: end - start + lead] * gain).astype(np.float32), rate)
        theirs_bars = stays_out(song, [bar for bar in run if phase_bar is not None and bar >= phase_bar], borrowed=bool(donor))
        if donor and theirs_bars:  # the song plays its own drums after the entry: the intro's borrowed ones sit on them
            i = max(song.at(theirs_bars[0]) - (start - lead), 0)
            late = _late_by(layer[i:], song.mix[start - lead : end][i:], rate)
            if late:
                layer = np.roll(layer, late, axis=0)
                if late > 0:
                    layer[:late] = 0
                else:
                    layer[late:] = 0
                info["intro_drums_moved_ms"] = round(late / rate * 1000, 1)
        heard, taken, before = layer, own, layer - own
        rest_low = _band(_mono(song.mix[start - lead : end] - song.stems["drums"][start - lead : end]), rate, *SONG_STROKE_HZ)
        ours, struck, ahead = None, [], 0  # ours: the made beat's own kicks, and where they are struck
        if not donor and kicks[0] is not None and kicks[1]:
            full = np.zeros((end - start + n, 2), np.float32)
            full[n : n + len(part)] = kicks[0][: len(part)]
            ours = full[n - lead : n - lead + span] * np.float32(gain)
            struck, ahead = [k - (n - lead) for k in kicks[1]], kicks[2]
        if ours is not None and struck:
            new, moved, left = _one_stroke(ours, rest_low, struck, ahead, rate)
            heard = layer + (new - ours)
            info["kicks_moved"] = len(moved)
            info["kicks_left_out"] = len(left)
            if left:                              # no kick of ours there: the song's own drums are not taken out either
                back = np.ones(span, np.float32)
                ramp = max(int(0.004 * rate), 1)
                for a, b in left:
                    a, b = max(a, 0), min(b, span)
                    k = min(ramp, (b - a) // 2)
                    back[a + k : b - k] = 0
                    if k:
                        back[a : a + k] = np.minimum(back[a : a + k], np.linspace(1, 0, k, dtype=np.float32))
                        back[b - k : b] = np.minimum(back[b - k : b], np.linspace(0, 1, k, dtype=np.float32))
                taken = own * back[:, None]
        piece = heard - taken
        if not donor:
            here = start - lead
            fills = [(a - here, b - here) for a, b in _fills(song, start, end)] if own_fills_kept() else []
            _blank(piece, fills, rate)
            _blank(before, fills, rate)
            stops = _stops(song, start, end)
            _blank(piece, [(a - here, b - here) for a, b in stops], rate)
            if stops:
                info["stops_s"] = [[round(a / rate, 2), round(b / rate, 2)] for a, b in stops]
            if fills:
                info["own_fills_s"] = [[round((a + here) / rate, 2), round((b + here) / rate, 2)] for a, b in fills]
        if theirs_bars:            # after the entry the song's own drums play alone, whatever our layer was made from
            ramp = max(int(0.002 * rate), 1)                 # the fades lie inside those bars: nothing before them changes
            spans: list[list[int]] = []
            for bar in theirs_bars:
                a, b = song.at(bar) - (start - lead), song.at(bar + 1) - (start - lead)
                if spans and abs(spans[-1][1] - a) <= 1:
                    spans[-1][1] = b
                else:
                    spans.append([a, b])
            _blank(piece, [(a + ramp, b if b >= len(piece) else b - ramp) for a, b in spans], rate)
            info["own_drums_bars"] = theirs_bars
        if phase_bar is not None and run[-1] >= phase_bar and (softer := float(song.report.get("after_beat_db") or 0.0)):      # the DJ ordered less of it there
            i, ramp = max(song.at(phase_bar) - (start - lead), 0), max(int(0.005 * rate), 1)
            turned = np.full(len(piece), 10 ** (softer / 20), np.float32)
            turned[:i] = 1.0
            turned[i : i + ramp] = np.linspace(1.0, turned[-1], ramp, dtype=np.float32)[: len(turned) - i]
            piece = piece * turned[:, None]
            info["after_entry_db"] = softer
        if not donor and ours is not None and hits:         # where our kicks lie, for the check of the finished file (a hit there is written)
            shifted, body = dict(moved), (int(0.005 * rate), int(0.03 * rate))       # past the 2 ms fade a left-out kick keeps
            spots = (hit + shifted.get(hit, 0) for hit in hits)
            info["kicks_at_s"] = sorted(round((start - lead + p) / rate, 3) for p in spots
                                        if 0 <= p < span and all(np.abs(x[p + body[0] : p + body[1]]).max(initial=0) > 1e-4 for x in (new, piece)))
        plain[start - lead : end] += before
        out[start - lead : end] += piece
        info["own_drums_replaced_db"] = round(_db(own) - full_db, 1)
        info |= {"level_db": round(_db(layer[lead:]), 1), "under_full_drums_db": round(full_db - _db(layer[lead:]), 1),
                 "drums_vs_music_db": round(_db(layer[lead:]) - _db(rest), 1), "gain_db": round(
                     20 * float(np.log10(gain + 1e-9)), 1)}
        if entry == run[-1] + 1:
            after = slice(song.at(entry), song.at(min(entry + 4, song.bars)))
            before = slice(max(end - 4 * int(song.bar), start), end)
            info["lift_at_entry_db"] = round(_db(song.mix[after]) - _db(song.mix[before] + out[before]), 1)
            info["song_own_lift_db"] = round(_db(song.mix[after]) - _db(song.mix[before]), 1)
        report["runs"].append(info)
    return {"audio": out, "plain": plain, "report": report}
