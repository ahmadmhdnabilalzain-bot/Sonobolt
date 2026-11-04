"""The "senior engineer" rulebook: the DJ's mixing rules as automation (DJAI-055/057/058/068/069).

Each function turns one rule into lanes/clips/devices for an ``Arrangement``;
callers (song rebuilds, transitions, later genre remixes) compose them.
Bars passed in are timeline bar indices (0-based); docstrings speak of the
DJ's 1-based overlap bars ("bars 1-4"). Every value here is a heuristic from
the requirements ledger, not a listening-verified optimum.

Rules
-----
R1  Gain staging (DJAI-068): every song's played part peaks at -3 dBTP (static
    trim); the master is a -3 dBTP true-peak brickwall. -> ``song_trim_db``
R2  Never two basslines (DJAI-055/068), 8-bar overlap: incoming bass knob at
    -12 dB for bars 1-4, knobs cross over bars 5-6, from bar 7 only the
    incoming bass, the outgoing song fades inside bar 8 and is gone after it.
    -> ``bass_swap``; QA -> ``two_bass_seconds``
R3  Effects end on the bar line (DJAI-058/059): sweeps/risers/echoes occupy the
    last 1/2 or 1 bar before an event and never extend past its downbeat.
    -> ``fx_window``, ``echo_out``, ``filter_sweep``
R4  Echo-out (DJAI-057): 1/8-note (half-beat) feedback echo on the outgoing
    last bar, high-passed at 250 Hz, send -6 dB (repeats stack on a dry signal
    still fading: at 0 dB they pushed tracks/16's bar peak 3.7 dB over the
    song peak), repeats silent at the cue. -> ``echo_out``
R5  Fill levels (DJAI-069): rolls/hits -12 dB, sweeps -15 dB under the music's
    short-term RMS, peak <= 0.5 x music peak, high-passed (200 Hz), ending on
    the frame before the downbeat. -> ``fill_clip``
R6  Two full mixes overlapping (e.g. outro chorus over a full-mix entry): cut
    the outgoing low-mids (bell at 300 Hz, -4 dB) so the vocals/chords don't
    pile up into mud. -> ``lowmid_cut``
R7  Returns carry no low end: delay feedback HP 250 Hz, reverb input HP 200 Hz.
    -> ``echo_bus_devices``, ``reverb_bus_devices``
R8  Sweeps without resonance, 12 dB/oct by default: a resonant HP on the kick at
    the start of a sweep (Q 1.1, 24 dB) raised tracks/16's bar peak 3.8 dB;
    Butterworth 24 dB still adds ~1.3 dB (phase rotation of the kick), 12 dB
    ~0.5 dB. No FX may push a bar over the song peak -> QA ``bars_over``
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import SAMPLE_RATE
from .automation import KILL_DB, Lane, gain_to_db
from .clips import SampleClip
from .devices import Filter, Reverb, TempoDelay
from .timeline import Position, TempoMap

SONG_PEAK_DBTP = -3.0         # R1
MASTER_CEILING_DBTP = -3.0    # R1
BASS_KNOB_MIN_DB = -12.0      # R2
OVERLAP_BARS = 8              # R2
ECHO_BEATS = 0.5              # R4 (1/8 note)
ECHO_FEEDBACK = 0.5           # R4
ECHO_HP_HZ = 250.0            # R4/R7
ECHO_SEND_DB = -6.0           # R4
SWEEP_Q = 0.7071              # R8
SWEEP_SLOPE = 12              # R8
REVERB_HP_HZ = 200.0          # R7
LOWMID_HZ = 300.0             # R6
LOWMID_Q = 0.8                # R6
LOWMID_CUT_DB = -4.0          # R6


def _amp_db(fn):
    """Amplitude curve -> dB values (KILL_DB for silence) for dense lanes."""
    return lambda u: gain_to_db(np.clip(fn(u), 0.0, None))


# --------------------------------------------------------------------------- #
# R1 gain staging
# --------------------------------------------------------------------------- #

def song_trim_db(played: np.ndarray, target_dbtp: float = SONG_PEAK_DBTP,
                 limit_db: float = 18.0) -> float:
    """R1 / DJAI-068: static trim putting the played part's true peak at -3 dBTP
    (a song peaking at -6 gets +3 dB). Clipped to +-18 dB like ``levels``."""
    from ..levels import true_peak_db
    return float(np.clip(target_dbtp - true_peak_db(np.asarray(played, np.float32)),
                         -limit_db, limit_db))


# --------------------------------------------------------------------------- #
# R2 bass swap
# --------------------------------------------------------------------------- #

@dataclass
class BassSwap:
    incoming_low: Lane        # DJEQ3 low band (dB) of the incoming deck
    outgoing_low: Lane        # DJEQ3 low band (dB) of the outgoing deck
    outgoing_fader: Lane      # fader (dB) of the outgoing deck
    bars: dict                # frame of each overlap bar boundary (1-based keys)


def bass_swap(tempo: TempoMap, overlap_start_bar: int, overlap_bars: int = OVERLAP_BARS,
              knob_min_db: float = BASS_KNOB_MIN_DB) -> BassSwap:
    """R2 / DJAI-055: the DJ's bass-knob exchange over an ``overlap_bars`` overlap.

    Bars 1-4: incoming low at ``knob_min_db`` (-12 dB), outgoing low untouched.
    Bars 5-6: incoming low rises to 0 dB (S-curve, a knob turn) while the
    outgoing low falls (cosine in amplitude) to a full kill.
    Bar 7: incoming bass only. Bar 8: the outgoing fader fades out (raised
    cosine), silent from the end of bar 8. Shorter overlaps scale the bar
    numbers (x/8) as ``mix.py`` does."""
    ov = int(overlap_bars)
    b = {k: tempo.bar_frame(overlap_start_bar + k - 1) for k in range(1, ov + 2)}
    k5 = round(4 * ov / 8) + 1          # first crossing bar (5 for 8 bars)
    k7 = round(6 * ov / 8) + 1          # incoming-only bar (7 for 8 bars)
    inc = Lane([(b[1], knob_min_db), (b[k5], knob_min_db, "scurve"), (b[k7], 0.0)],
               name="incoming_low")
    out = Lane([(b[1], 0.0)], name="outgoing_low").extend(
        Lane.from_function(b[k5], b[k7], _amp_db(lambda u: np.cos(0.5 * np.pi * u))))
    out.add(b[k7], KILL_DB)
    fad = Lane([(b[1], 0.0)], name="outgoing_fader").extend(
        Lane.from_function(b[ov], b[ov + 1], _amp_db(lambda u: 0.5 + 0.5 * np.cos(np.pi * u))))
    fad.add(b[ov + 1], KILL_DB)
    return BassSwap(inc, out, fad, b)


def two_bass_seconds(low_db_a: np.ndarray, low_db_b: np.ndarray, env_block: int,
                     rate: int = SAMPLE_RATE, floor_db: float = -40.0,
                     within_db: float = 6.0) -> float:
    """R2 QA on render envelopes (< 150 Hz RMS): seconds where both decks' low
    bands are above ``floor_db`` and within ``within_db`` of each other."""
    a, b = np.asarray(low_db_a), np.asarray(low_db_b)
    n = min(len(a), len(b))
    both = (a[:n] > floor_db) & (b[:n] > floor_db) & (np.abs(a[:n] - b[:n]) < within_db)
    return float(both.sum() * env_block / rate)


def bars_over(audio: np.ndarray, tempo: TempoMap, first_bar: int = 0, last_bar: int | None = None,
              ceiling_dbtp: float = SONG_PEAK_DBTP, tolerance_db: float = 0.5) -> list[dict]:
    """R1/R8 QA on a render *before* the master limiter (``render(limit=False)``):
    bars whose true peak exceeds ``ceiling_dbtp + tolerance_db`` -- the places
    where an effect, fill or overlap, not the songs, would make the limiter work."""
    from ..levels import true_peak_db
    last = last_bar if last_bar is not None else tempo.n_bars
    out = []
    for k in range(first_bar, last):
        a, b = tempo.bar_frame(k), min(len(audio), tempo.bar_frame(k + 1))
        if b <= a:
            break
        tp = true_peak_db(np.asarray(audio[a:b], np.float32))
        if tp > ceiling_dbtp + tolerance_db:
            out.append({"bar": k, "true_peak_dbtp": round(tp, 2)})
    return out


# --------------------------------------------------------------------------- #
# R3/R4 effects windows, echo-out, filter sweeps
# --------------------------------------------------------------------------- #

def fx_window(tempo: TempoMap, event_bar: float, length_bars: float = 1.0) -> tuple[int, int]:
    """R3 / DJAI-058: frames [start, end) of an effect that ends exactly on the
    event downbeat (``end`` = the event's first frame). Only 1/2 or 1 bar."""
    if not 0.5 <= length_bars <= 1.0:
        raise ValueError("transition effects occupy the last 1/2 to 1 bar before the event")
    return tempo.frame(Position(event_bar - length_bars)), tempo.bar_frame(event_bar)


@dataclass
class EchoOut:
    send: Lane            # outgoing channel's send (dB) to the echo bus
    dry_fader: Lane       # outgoing channel's fader (dB)
    return_level: Lane    # echo bus fader (dB): repeats silent at the event
    window: tuple[int, int]


def echo_out(tempo: TempoMap, event_bar: float, *, length_bars: float = 1.0,
             send_db: float = ECHO_SEND_DB, return_fade_beats: float = 1.0,
             dry_fade: str = "full") -> EchoOut:
    """R3/R4 / DJAI-057/058: echo-out over the last bar before ``event_bar``.

    The send opens (5 ms ramp) at the window start; the dry fader falls across
    the window (cos^2, ``dry_fade="full"``) or is cut at the event only
    (``"none"``); the echo return fades out over the last ``return_fade_beats``
    and is silent from the event downbeat on, so no repeat crosses the bar line."""
    a, e = fx_window(tempo, event_bar, length_bars)
    r = int(0.005 * tempo.rate)
    send = Lane([(a, KILL_DB), (a + r, send_db), (e, send_db), (e, KILL_DB)], name="echo_send")
    if dry_fade == "full":
        dry = Lane([(a, 0.0)], name="echo_dry").extend(
            Lane.from_function(a, e, _amp_db(lambda u: np.cos(0.5 * np.pi * u) ** 2)))
    else:
        dry = Lane([(e - r, 0.0)], name="echo_dry")
    dry.add(e, KILL_DB)
    f0 = max(a, e - int(round(return_fade_beats * tempo.beat_frames_at(max(0, e - 1)))))
    ret = Lane([(f0, 0.0)], name="echo_return").extend(
        Lane.from_function(f0, e, _amp_db(lambda u: np.cos(0.5 * np.pi * u))))
    ret.add(e, KILL_DB)
    return EchoOut(send, dry, ret, (a, e))


@dataclass
class FilterSweep:
    cutoff: Lane
    wet: Lane
    window: tuple[int, int]

    def device(self, mode: str = "hp", q: float = SWEEP_Q, slope: int = SWEEP_SLOPE) -> Filter:
        return Filter(mode, cutoff=self.cutoff, q=q, wet=self.wet, slope=slope)


def filter_sweep(tempo: TempoMap, event_bar: float, *, length_bars: float = 1.0,
                 mode: str = "hp", f_from: float | None = None, f_to: float | None = None,
                 engage_ms: float = 20.0, release_ms: float = 10.0) -> FilterSweep:
    """R3 / DJAI-058/059: a DJ filter sweep into an event.

    HP 30 Hz -> 1.2 kHz (``mode="hp"``) or LP 18 kHz -> 500 Hz (``"lp"``),
    exponential in frequency across the window; the filter engages over
    ``engage_ms`` at the window start and snaps back (``release_ms`` ending
    exactly on the event frame), so the event's downbeat plays unfiltered."""
    a, e = fx_window(tempo, event_bar, length_bars)
    if mode == "hp":
        f_from, f_to = f_from or 30.0, f_to or 1200.0
    elif mode == "lp":
        f_from, f_to = f_from or 18000.0, f_to or 500.0
    else:
        raise ValueError("sweep mode is 'hp' or 'lp'")
    rate = tempo.rate
    cut = Lane([(a, f_from, "exp"), (e, f_to, "hold"), (e, f_from)], name="sweep_cutoff")
    rel = max(1, int(release_ms * 1e-3 * rate))
    wet = Lane([(a, 0.0), (a + int(engage_ms * 1e-3 * rate), 1.0), (e - rel, 1.0), (e, 0.0)],
               name="sweep_wet")
    return FilterSweep(cut, wet, (a, e))


# --------------------------------------------------------------------------- #
# R5 fills
# --------------------------------------------------------------------------- #

def fill_level_db(kind: str) -> float:
    """R5 / DJAI-069: fill level re the music's short-term RMS (fills.DEFAULT_LEVELS)."""
    from ..fills import DEFAULT_LEVELS
    return float(DEFAULT_LEVELS.get(kind, DEFAULT_LEVELS["clap_roll"]))


def fill_clip(fill, tempo: TempoMap, event_bar: float, music_ref: np.ndarray, *,
              level_db: float | None = None, rate: int = SAMPLE_RATE) -> SampleClip:
    """R5: a fill (``fills.make_fill`` output or pcm) as a ``SampleClip`` whose
    last sample is the frame before ``event_bar``'s downbeat, high-passed and
    levelled against ``music_ref`` (the music under it) by ``fills.place_fill``."""
    from ..fills import place_fill
    pcm = fill[0] if isinstance(fill, tuple) else fill
    buf = np.zeros((len(pcm), 2), np.float32)
    info = place_fill(buf, fill, len(buf), level_db, music_ref_segment=music_ref, rate=rate)
    clip = SampleClip(buf, Position(event_bar), anchor="end", name="fill")
    clip.info = info
    return clip


# --------------------------------------------------------------------------- #
# R6 / R7 EQ of overlaps and returns
# --------------------------------------------------------------------------- #

def lowmid_cut(tempo: TempoMap, start_bar: float, end_bar: float, *,
               depth_db: float = LOWMID_CUT_DB, ramp_bars: float = 1.0) -> Lane:
    """R6: gain lane (dB) for a 300 Hz bell on the *outgoing* deck while two full
    mixes overlap: eases to ``depth_db`` over ``ramp_bars`` from ``start_bar``,
    holds, returns to 0 dB at ``end_bar``. Use with ``lowmid_filter``."""
    a = tempo.frame(Position(start_bar))
    m = tempo.frame(Position(start_bar + ramp_bars))
    e = tempo.frame(Position(end_bar))
    return Lane([(a, 0.0, "scurve"), (m, depth_db), (e, depth_db, "hold"), (e, 0.0)],
                name="lowmid_cut")


def lowmid_filter(gain_lane: Lane) -> Filter:
    return Filter("bell", cutoff=LOWMID_HZ, q=LOWMID_Q, gain_db=gain_lane)


def echo_bus_devices(beats: float = ECHO_BEATS, feedback: float = ECHO_FEEDBACK) -> list:
    """R4/R7: the echo return's insert chain."""
    return [TempoDelay(beats, feedback, hp_hz=ECHO_HP_HZ, lp_hz=9000.0)]


def reverb_bus_devices(room: float = 0.55, damp: float = 0.5) -> list:
    """R7: the reverb return's insert chain."""
    return [Reverb(room, damp, hp_hz=REVERB_HP_HZ)]
