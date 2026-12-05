"""Intros v2: transition FX (docs/products/INTROS-V2.md sections 6 and 12). The picker (``intro_pick``) chooses; this
module renders and passes every generated layer through one shared stage, ``post_fx`` (golden rules R1-R3).

Effects that change the loop itself (``shape_loop``, ``bass_dropout``) run before the last-beat mute; the generated layers
(``riser_layer``, ``snare_roll_layer``, ``suck_back_layer``, ``echo_layer``) are separate ``Layer`` objects mixed in by ``post_fx``.
The last-beat mute is not an effect: it is under every level (``intro_loop.apply_mute``).

Starting values: [owner] where the owner gave the number, [proposal] otherwise. Nothing is measured on real songs and
nothing has been listened to. Not built: tape stop, sub-kill (plan 6.2 items 7, 9).

Reused, not copied (DJAI-368): ``mix.effects.hp_sweep`` (the one sweep), ``fx.render_fx`` / ``fx.place_fx`` (the riser),
``mix.effects`` filters through ``scipy``, ``fades.crossfade``, ``ears.common.band``.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, lfilter, sosfilt

from . import fades, fx
from .ears.common import band, to_mono
from .mix.effects import hp_sweep

# DJAI-408: the sweep spans the last 2 bars before the mute (8 beats), not 2 beats. Measured on song 31 (rule 1, main
# 9c7d3430): with 2 beats, 30 -> 700 Hz and the 1.6 curve, the cutoff stays under 120 Hz for the first ~two thirds of the
# sweep, so the 20-120 Hz band sat at full level until ~1 s before the entry and the "sweep" was a ~1 s notch beside the mute.
SWEEP_HZ = (30.0, 1200.0)                     # as on main. 600 Hz kept the last bar of song 39 nearer its groove, but on the
                                              # test fixtures it tripped the splice and mud checks (CI on PR #463); the build floor fills instead
SWEEP_BARS = 2
SWEEP_CURVE = 1.0                             # exponential in time: the cutoff has left the bass by the middle of the sweep (mix.effects default is 1.6)
SWEEP_BEATS = 4 * SWEEP_BARS
WIDTH_BARS = 2                                # Side 100 % -> 0 % over the last 2 bars
MONO_LOOP_DB = -60.0                          # Side this far under Mid: the loop is already mono (skip, flag)
RISER_PRESET = "up_white_bp_classic"          # an existing `fx` uplifter
RISER_BARS = 4                                # [owner] 4-bar noise riser
RISER_LEVEL_DB = -14.0                        # `fx.DEFAULT_LEVEL_DB`
PUMP_DB, PUMP_TAU_S = -6.0, 0.12              # [proposal] sidechain pump on each quarter note
DUCK_DB = 2.0                                 # [owner 1.5-2.5, my pick] R1: the loop under a riser (last bar)
ECHO_DUCK_DB = 2.5                            # [owner] the loop under the vocal echo
DUCK_RAMP_S = 0.015
GENERATED_HP_HZ = 120.0                       # [owner] R2: 4th order
CUT_BEFORE_S = 0.005                          # [owner] R3: layers are gone this long before the downbeat
CUT_RAMP_S = 0.003
# 1 reverse suck-back [owner]
REVERB_ROOM, REVERB_DAMP, REVERB_TAIL_S = 0.85, 0.4, 1.5
SUCK_HP_HZ, SUCK_DB = 250.0, (-36.0, -6.0)
SUCK_LP_HZ = 11000.0                          # [mine] PR #463: a swell placed against the groove is low-passed here. Its >12 kHz content at the
                                              # hard cut read as a click at the splice (pickup fixture: HF +3.03 dB over the bar before, limit +3;
                                              # with this low-pass -11.9 dB), the band the build floor's fill also stays under (BUILD_BAND_HZ)
FLOOR_DBFS = -45.0                            # the vocal at B_first is "silent" below this: use the melody
# 2 vocal echo throw [owner]
ECHO_BAND = (400.0, 3000.0)
ECHO_FEEDBACK = 0.45
HOOK_BEATS = (1.0, 2.0)                       # an isolated hook is 1-2 beats long
HOOK_SILENCE_BEATS = 1.0                      # [proposal] with this much silence on both sides
HOOK_FRAME_S = 0.05
# 3 snare roll [owner]
ROLL_HITS = (0.0, 1.0, 2.0, 2.5, 3.0, 3.25, 3.5)   # beats of the last bar: 2 quarters, 2 eighths, 3 sixteenths (the 4th is silent)
ROLL_SWEEP_HZ = (120.0, 1200.0)
ROLL_RAMP_DB = (-4.0, 0.0)
ROLL_PRE_S = 0.005                            # the slice starts this long before its transient
CREST_MIN = 4.0                               # [owner] the snare must be at least this peaky, else the HPF sweep
CREST_WIN_S = 0.05
# 4 bass drop-out [owner]
BASS_LEVEL = 0.5                              # 40-60 %, 50 % used
BASS_FADE_S = 0.010
DROP_HP_HZ = 150.0
# the build floor (DJAI-405..430: the last bar is heard and builds into the first beat; no hole, no slam). Measured on the
# renders of 3 Dec (songs 39, 07, 21; scratchpad measurements in the PR): the bar before the entry sat 9-13 dB under the
# loop's groove (the 30 -> 1200 Hz sweep leaves little of a drum loop, the last beat is muted, the swell was peak-normalised
# from a quiet reverb tail), the muted beat 13-16 dB under it, and the song then came in that much over it. The floor is
# the least the last two bars may sit at, re the loop's own groove level; where the loop and its layers fall under it, a
# noise riser (``BUILD_PRESET``) fills exactly the difference.
BUILD_BARS = 2
BUILD_DB = (-10.0, -4.0)                      # [mine] the floor rises from 10 dB under the groove 2 bars out to 4 dB under it at the entry (K-weighted)
BUILD_FRAME_S = 0.02                          # [mine] level frames of the floor
BUILD_SMOOTH_S = 0.04                         # [mine] the fill's envelope is smoothed over this (no zipper)
BUILD_PRESET = RISER_PRESET
BUILD_BAND_ORDER = 8                          # [mine] steep skirts: no fill leaks under 3 kHz into the mud band
BUILD_BAND_HZ = (5000.0, 10000.0)             # [mine] the fill is a bright noise riser: over the mud band (QA: 300-3000 Hz) and under the >12 kHz band the splice check reads as a click
BUILD_WEIGHTING = "k"                         # [mine] the floor and the groove are read K-weighted (BS.1770, what a LUFS meter shows):
                                              # full-band RMS is ruled by the sub a sweep takes out and asks for a hiss as loud as the kick
SUCK_END_REL_DB: float | None = -3.0          # [mine] the swell's last quarter beat sits this far under the groove (None: peak-normalised as on main).
                                              # Peak-normalised, the swell sat 10-15 dB under the build floor's fill and was masked by it (suck_back's
                                              # fx_audible signature: 0.2-0.4 dB rise, -30.3..-30.6 dBFS fill on 4 test fixtures, CI on PR #463).
                                              # At -3 it can raise the intro's 300-3000 Hz share (mud); mud is advisory (DJAI-435, intro_qa.ADVISORY)
LOW_MONO_HZ = 150.0                           # DJAI-430: the intro's Side under this is removed (the bass is mono)
RUMBLE_HZ = 28.0                              # DJAI-430: zero-phase 2nd-order high-pass on the intro (no sub rumble, no DC)
# DJAI-432: the last bar takes one of two shapes. "riser": the floor above, a wedge that grows and brightens to beat 4 and
# bleeds over the bar line; "drop" (the song enters with a vocal pickup): the drums stop after beat 1 of the last bar and
# only a thin, fading reverb tail of that beat plus the pickup are left.
SHAPES = ("riser", "drop")
SEAM_TAPER_S = 0.03                           # [mine] the fill eases off this long before the entry ...
SEAM_TAPER_DB = -4.0                          # ... by this much (the splice check compares the seam with the bar before it)
BLEED_INTO_SONG = False                       # [mine] off: the song after the entry is the source, untouched (pinned by tests);
                                              # DJAI-432's tail over the bar line waits for the owner to choose between the two
BLEED_BEATS = 1.0                             # [mine] the riser's tail runs this long into the song ...
BLEED_DECAY_DB = 30.0                         # ... falling this much over it (not sliced at the bar line)
DROP_KEEP_BEATS = 1                           # drop: the loop plays beat 1 of the last bar, then stops
DROP_TAIL_DB = -8.0                           # [mine] drop: the reverb tail of beat 1 starts this far under the groove
DROP_FLOOR_DB = -18.0                         # [mine] drop: nothing in the last 3 beats falls under this (no dead air)
LASTBAR_PEAK_DBFS = -3.0                      # [mine] DJAI-432: the last bar keeps this much headroom (beat 1 of the song keeps its punch)


@dataclass
class Layer:
    """A generated layer: ``audio`` on the intro's time axis; ``duck`` = (start, end, dB) the loop is lowered over while it
    plays (R1); ``hard_cut`` ends it exactly at the entry instead of 5 ms before (the suck-back, by the owner's spec)."""
    audio: np.ndarray
    duck: tuple[int, int, float] | None = None
    hard_cut: bool = False


MAKEUP_MAX_DB = 2.5                           # [mine] the 2-bar sweep thins the intro; give back at most this much loudness


def loudness_makeup(ref: np.ndarray, y: np.ndarray, rate: int, entry: int, peak: float = 1.0) -> tuple[np.ndarray, float]:
    """The intro with the effects on, raised to the integrated loudness of ``ref`` (the same loop without them) by at most
    ``MAKEUP_MAX_DB`` and never past a sample ``peak`` (the source's) (DJAI-408: the 2-bar HPF sweep takes about 1.3 LU off a short intro; the calibrated loop-to-body target
    would otherwise be missed). Returns ``(y, gain_dB)``; never lowers, 0 dB when either level cannot be measured."""
    from .loudness import _lufs
    a, b = _lufs(np.asarray(ref[:entry], np.float32), rate), _lufs(np.asarray(y[:entry], np.float32), rate)
    if not (np.isfinite(a) and np.isfinite(b)):
        return y, 0.0
    top = float(np.abs(y[:entry]).max())
    room = 20 * np.log10(peak / top) if top > 0 else 0.0
    g = float(np.clip(min(a - b, room), 0.0, MAKEUP_MAX_DB))
    return (y * np.float32(10 ** (g / 20)) if g else y), round(g, 2)


# --------------------------------------------------------------------------------------- loop-shaping effects
def shape_loop(loop: np.ndarray, rate: int, entry: int, beat: int, mute_start: int, effects: list[str]) -> tuple[
        np.ndarray, list[str]]:
    """The effects that change the loop itself, before the mute: the HPF sweep (``mix.effects.hp_sweep``, 30 -> 1200 Hz)
    over the 2 bars before ``mute_start``; the width collapse over the last 2 bars. Returns the loop and the flags
    (``mono_loop`` when the width collapse had nothing to collapse)."""
    y, flags = np.array(loop, copy=True), []
    if "hp_sweep" in effects:
        a = max(0, mute_start - SWEEP_BEATS * beat)
        y[a:mute_start] = hp_sweep(y[a:mute_start], rate, *SWEEP_HZ, curve=SWEEP_CURVE)
    if "width_collapse" in effects:
        a = entry - WIDTH_BARS * 4 * beat
        mid, side = (y[a:, 0] + y[a:, 1]) / 2, (y[a:, 0] - y[a:, 1]) / 2
        if 20 * np.log10(np.sqrt(np.mean(side ** 2)) + 1e-12) - 20 * np.log10(np.sqrt(np.mean(mid ** 2)) + 1e-12) < MONO_LOOP_DB:
            flags.append("mono_loop")
        else:
            side *= np.linspace(1.0, 0.0, len(side), dtype=np.float32)
            y[a:, 0], y[a:, 1] = mid + side, mid - side
    return y, flags


def bass_dropout(loop: np.ndarray, bass: np.ndarray, rate: int, entry: int, beat: int, mute_start: int) -> np.ndarray:
    """808/bass drop-out. ``bass`` is the bass layer aligned with ``loop`` at the loop's own level. It enters at 50 % for the last
    4 bars up to bar-N beat 2 (bars 5-7 and bar 8 beats 1-2 of 8; the last 4 bars of a 16-bar intro), is muted at bar-N
    beat 3 by a 10 ms fade that ends on a zero crossing of the bass, and the drums are high-passed at 150 Hz for the
    two beats of the drop (``mute_start`` ends it: the last beat is muted anyway). The song's own bass is back at the entry."""
    y = np.array(loop, copy=True)
    t = entry - 2 * beat                                        # beat 3 of the last bar
    lo = int(t - 0.005 * rate)
    seg = to_mono(bass)[lo:int(t + 0.005 * rate)]
    z = np.flatnonzero(np.signbit(seg[:-1]) != np.signbit(seg[1:]))
    end = lo + int(z[np.argmin(np.abs(z - 0.005 * rate))]) + 1 if len(z) else t
    env = np.zeros(len(y), np.float32)
    env[entry - 16 * beat:end] = BASS_LEVEL
    f = int(round(BASS_FADE_S * rate))
    env[end - f:end] *= np.linspace(1.0, 0.0, f, endpoint=False, dtype=np.float32)
    n = int(CUT_RAMP_S * rate)
    dry = y[t:t + n].copy()
    y[t:mute_start] = sosfilt(butter(4, DROP_HP_HZ, "high", fs=rate, output="sos"), y[t:mute_start], axis=0)
    y[t:t + n] = fades.crossfade(dry, y[t:t + n], 0.0)
    return y + bass * env[:, None]


# --------------------------------------------------------------------------------------- generated layers
def riser_layer(loop: np.ndarray, rate: int, entry: int, beat: int, seed: int) -> Layer:
    """The 4-bar noise riser (an ``fx`` uplifter) placed 14 dB under the loop it rides on, pumped by a sidechain dip on each
    quarter note [proposal: -6 dB, 120 ms recovery]; R1 ducks the loop 2 dB over the last bar."""
    n = RISER_BARS * 4 * beat
    rise = fx.render_fx(RISER_PRESET, n, rate, seed, beats=4.0 * RISER_BARS)
    pos = (np.arange(n) % beat) / rate
    pump = (1.0 - (1.0 - 10 ** (PUMP_DB / 20)) * np.exp(-pos / PUMP_TAU_S)).astype(np.float32)
    bus = np.zeros((len(loop), 2), np.float32)
    bus[entry - n:entry] = fx.place_fx(rise, loop[entry - n:entry], rate, RISER_LEVEL_DB) * pump[:, None]
    return Layer(bus, (entry - 4 * beat, entry, DUCK_DB))


def snare_slice(loop: np.ndarray, rate: int, beat: int, first_attack: int) -> tuple[np.ndarray, float] | None:
    """The beat-2 snare of the loop's first bar: a 1/8-note slice starting 5 ms before its transient, and its crest factor
    (peak / RMS over the first 50 ms). None when there is nothing there."""
    c = first_attack + beat
    w = int(0.025 * rate)
    seg = to_mono(loop)[c - w:c + w]
    if not len(seg) or np.abs(seg).max() < 1e-4:
        return None
    t = c - w + int(np.argmax(np.abs(seg) > 0.25 * np.abs(seg).max()))
    a = t - int(ROLL_PRE_S * rate)
    sl = loop[a:a + beat // 2]
    body = to_mono(loop)[t:t + int(CREST_WIN_S * rate)]
    return sl, float(np.abs(body).max() / (np.sqrt(np.mean(body ** 2)) + 1e-12))


def snare_roll_layer(sl: np.ndarray, rate: int, entry: int, beat: int) -> Layer:
    """The roll in the last bar: the slice on beats 1 and 2, twice on beat 3 (eighths), three times on beat 4 (sixteenths,
    the fourth silent); HPF sweep 120 Hz -> 1.2 kHz and a volume ramp -4 -> 0 dB across the bar."""
    bar = 4 * beat
    out = np.zeros((len(sl) + entry, 2), np.float32)
    starts = [int(round(h * beat)) for h in ROLL_HITS] + [int(round(3.75 * beat))]      # the last sixteenth stays silent
    for s, nxt in zip(starts, starts[1:]):
        seg = sl[:max(1, nxt - s)].copy()
        r = min(len(seg), int(CUT_RAMP_S * rate))
        seg[-r:] *= np.linspace(1.0, 0.0, r, endpoint=False, dtype=np.float32)[:, None]
        out[entry - bar + s:entry - bar + s + len(seg)] += seg
    out = out[:entry]
    out[entry - bar:entry] = hp_sweep(out[entry - bar:entry], rate, *ROLL_SWEEP_HZ)
    db = np.linspace(ROLL_RAMP_DB[0], ROLL_RAMP_DB[1], bar)
    out[entry - bar:entry] *= (10 ** (db / 20)).astype(np.float32)[:, None]
    return Layer(out)


def freeverb(x: np.ndarray, rate: int, room: float = REVERB_ROOM, damp: float = REVERB_DAMP) -> np.ndarray:
    """A small Freeverb in numpy/scipy (8 damped feedback combs and 4 allpasses per channel, right channel 23 samples
    longer), wet signal only. The delay lines run block by block (one delay length per block), so it is vectorised."""
    scale = rate / 44100.0
    combs, aps = (1116, 1188, 1277, 1356, 1422, 1491, 1557, 1617), (556, 441, 341, 225)
    fb = room * 0.28 + 0.7
    out = np.zeros_like(x, dtype=np.float64)
    for ch in range(x.shape[1]):
        spread = 23 if ch else 0
        wet = np.zeros(len(x))
        for d in combs:
            d = int(round((d + spread) * scale))
            buf, zi = np.zeros(len(x) + d), np.zeros(1)
            for a in range(0, len(x), d):
                o = buf[a:a + min(d, len(x) - a)].copy()           # out = buf[n - D]: the block written D samples ago
                s, zi = lfilter([1.0 - damp], [1.0, -damp], o, zi=zi)
                blk = x[a:a + d, ch] * 0.015 + fb * s
                buf[a + d:a + d + len(blk)] = blk
                wet[a:a + len(blk)] += o[:len(blk)]
        for d in aps:
            d = int(round((d + spread) * scale))
            buf = np.zeros(len(x) + d)
            y = np.zeros(len(x))
            for a in range(0, len(x), d):
                prev = buf[a:a + min(d, len(x) - a)].copy()
                blk = wet[a:a + d]
                y[a:a + len(blk)] = prev[:len(blk)] - blk
                buf[a + d:a + d + len(blk)] = blk + 0.5 * prev[:len(blk)]
            wet = y
        out[:, ch] = wet
    return out.astype(np.float32)


def suck_back_layer(first_beat: np.ndarray, rate: int, entry: int, beat: int, ref_db: float | None = None) -> Layer:
    """Reverse suck-back: the first beat of the song's vocals (the caller passes the melody when the vocal is silent),
    padded with 1.5 s of silence, through the reverb (room 0.85, damping 0.4), reversed, trimmed to exactly 2 beats,
    high-passed at 250 Hz, faded in exponentially from -36 to -6 dBFS (of its peak); it ends at the entry with a hard cut.
    ``ref_db`` (the loop's groove level, dBFS mono RMS): the same 30 dB swell is placed so its last quarter beat sits
    ``SUCK_END_REL_DB`` under it, whatever the crest factor of the reverb tail (peak-normalised, it sat far under the loop),
    after a ``SUCK_LP_HZ`` low-pass (nothing over 12 kHz at the hard cut, where the splice check listens for a click)."""
    x = np.concatenate([first_beat, np.zeros((int(REVERB_TAIL_S * rate), 2), np.float32)])
    y = (x + freeverb(x, rate) * 8.0)[::-1][-2 * beat:]
    y = sosfilt(butter(4, SUCK_HP_HZ, "high", fs=rate, output="sos"), y, axis=0)
    y = y / (np.abs(y).max() + 1e-12)
    db = np.linspace(SUCK_DB[0], SUCK_DB[1], 2 * beat)
    y = (y * (10 ** (db / 20))[:, None]).astype(np.float32)
    if ref_db is not None:
        y = sosfilt(butter(4, SUCK_LP_HZ, "low", fs=rate, output="sos"), y.astype(np.float64), axis=0).astype(np.float32)
        end = _level_db(to_mono(y[-max(1, beat // 4):]))
        if end > -100.0:
            y = y * np.float32(10 ** ((ref_db + SUCK_END_REL_DB - end) / 20))
    bus = np.zeros((entry, 2), np.float32)
    bus[entry - 2 * beat:] = y
    return Layer(bus, hard_cut=True)


def find_hook(vocals: np.ndarray, rate: int, beat: int, span: tuple[int, int]) -> tuple[int, int] | None:
    """An isolated 1-2 beat vocal hook inside ``span`` (verse 1 up to chorus 1, in samples): a run of vocal-active 50 ms frames
    of that length with at least a beat of silence either side [proposal]. The first one; None when there is none."""
    v = to_mono(vocals)
    w = int(HOOK_FRAME_S * rate)
    f0, f1 = span[0] // w, min(span[1], len(v)) // w
    db = 10 * np.log10(np.mean(v[:len(v) // w * w].reshape(-1, w) ** 2, axis=1) + 1e-12)
    on = db > max(float(np.percentile(db, 95)) - 15.0, FLOOR_DBFS)
    gap = int(round(HOOK_SILENCE_BEATS * beat / w))
    edges = np.flatnonzero(np.diff(np.concatenate(([0], on.astype(int), [0]))))
    for a, b in zip(edges[::2], edges[1::2]):
        n = (b - a) * w / beat
        if a >= f0 and b <= f1 and HOOK_BEATS[0] <= n <= HOOK_BEATS[1] and not on[max(0, a - gap):a].any() \
                and not on[b:b + gap].any() and a - gap >= f0 and b + gap <= f1:
            return a * w, b * w
    return None


def echo_layer(hook: np.ndarray, rate: int, entry: int, beat: int, bpm: float) -> Layer:
    """Vocal echo throw: the hook band-passed at 400 Hz-3 kHz into a ping-pong delay (feedback 0.45; a quarter note under
    100 BPM, else a dotted eighth [proposal]); it starts at bar N-1 beat 1 (bar 7 of 8) and fades out by the entry; the loop
    is ducked 2.5 dB while it plays."""
    d = int(round((60.0 / bpm if bpm < 100.0 else 0.75 * 60.0 / bpm) * rate))
    h = band(to_mono(hook), rate, *ECHO_BAND, zero_phase=True).astype(np.float32)
    t0 = entry - 8 * beat
    out = np.zeros((entry, 2), np.float32)
    out[t0:t0 + len(h), :] += h[:entry - t0, None] * 0.5
    k = 1
    while t0 + k * d < entry:
        a = t0 + k * d
        seg = h[:entry - a] * ECHO_FEEDBACK ** k
        out[a:a + len(seg), k % 2] += seg                       # ping-pong: odd taps right, even taps left
        k += 1
    fade = min(entry - t0, beat)
    out[entry - fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
    return Layer(out, (t0, entry, ECHO_DUCK_DB))


# --------------------------------------------------------------------------------------- the shared stage
def _level_db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12))


def _weigh(x: np.ndarray, rate: int) -> np.ndarray:
    """``x`` (mono) K-weighted (``loudness.k_weight``) when ``BUILD_WEIGHTING`` is ``k``, else as it is."""
    if BUILD_WEIGHTING != "k":
        return x
    from .loudness import k_weight
    return k_weight(x, rate)


def groove_db(loop: np.ndarray, rate: int, entry: int, beat: int, weighted: bool = False) -> float:
    """The loop's steady level (mono RMS, dBFS) the build floor is measured against: bars N-3 and N-2 (before the 2-bar
    sweep and any last-bar effect), or the whole loop before the last 2 bars when the intro is shorter. ``weighted``:
    read through ``BUILD_WEIGHTING``."""
    a, b = max(0, entry - 16 * beat), max(0, entry - 8 * beat)
    seg = to_mono(loop[a:b] if b - a >= beat else loop[:max(beat, b)])
    return _level_db(_weigh(seg, rate) if weighted else seg)


def _moving_rms(x: np.ndarray, n: int) -> np.ndarray:
    """RMS over a centred ``n``-sample window; the edges repeat the end samples' power (no fall-off at the ends)."""
    n = max(1, min(int(n), len(x)))
    p = np.pad(np.square(x, dtype=np.float64), (n // 2, n - 1 - n // 2), mode="edge")
    return np.sqrt(np.maximum(np.convolve(p, np.ones(n) / n, "valid"), 0.0))


def build_layer(y: np.ndarray, rate: int, entry: int, beat: int, ref_db: float, seed: int = 0,
                floor_db: tuple[float, float] = BUILD_DB, bleed: bool = True) -> tuple[Layer, np.ndarray]:
    """The build floor (DJAI-405..430): over the last ``BUILD_BARS`` bars before ``entry`` the floor rises linearly in dB
    from ``BUILD_DB[0]`` to ``BUILD_DB[1]`` re ``ref_db`` (the groove read through ``BUILD_WEIGHTING``). Where ``y`` (the intro with its effects and layers) sits under
    it in ``BUILD_FRAME_S`` frames (read in the same band), a noise riser (``BUILD_PRESET`` band-passed to ``BUILD_BAND_HZ``,
    so R2's 120 Hz high-pass holds; flattened to unit
    level) is added at exactly the missing level (power sum), its envelope smoothed over ``BUILD_SMOOTH_S``. Nothing is
    added where the intro is already loud enough, so a sweep or a swell that carries the bar is heard as it is.
    Returns the layer (R2 applied, running to the entry: ``hard_cut``) and its tail past the entry (``BLEED_BEATS``,
    falling ``BLEED_DECAY_DB``; empty when ``bleed`` is off), the same noise without a break at the bar line."""
    n = min(entry, BUILD_BARS * 4 * beat)
    a = entry - n
    bus = np.zeros((entry, 2), np.float32)
    nb = int(round(BLEED_BEATS * beat)) if bleed else 0
    if n < beat:
        return Layer(bus, hard_cut=True), np.zeros((0, 2), np.float32)
    floor = 10 ** ((ref_db + np.linspace(floor_db[0], floor_db[1], n)) / 20)
    frame = int(BUILD_FRAME_S * rate)
    have = _moving_rms(_weigh(to_mono(y[a:entry]), rate), frame)
    need = np.sqrt(np.maximum(floor ** 2 - have ** 2, 0.0))
    k = max(1, int(BUILD_SMOOTH_S * rate))
    need = np.convolve(np.pad(need, (k // 2, k - 1 - k // 2), mode="edge"), np.ones(k) / k, "valid")
    m = min(n, int(SEAM_TAPER_S * rate))
    if m and SEAM_TAPER_DB:
        need[n - m:] *= 10 ** (np.linspace(0.0, SEAM_TAPER_DB, m) / 20)
    noise = fx.render_fx(BUILD_PRESET, n + nb, rate, seed + 1, beats=(n + nb) / beat)
    noise = sosfilt(butter(BUILD_BAND_ORDER, BUILD_BAND_HZ, "band", fs=rate, output="sos"), noise.astype(np.float64), axis=0)
    noise = np.repeat(noise.mean(axis=1, keepdims=True), 2, axis=1)    # mono: it adds no width (width_collapse, DJAI-430)
    unit = noise / np.maximum(_moving_rms(_weigh(to_mono(noise), rate), 4 * frame), 1e-9)[:, None]
    bus[a:entry] = (unit[:n] * need[:, None]).astype(np.float32)
    decay = need[-1] * 10 ** (-BLEED_DECAY_DB * np.arange(nb) / max(1, nb) / 20)
    return Layer(bus, hard_cut=True), (unit[n:] * decay[:, None]).astype(np.float32)


def drop_tail_layer(y: np.ndarray, rate: int, entry: int, beat: int, ref_db: float) -> Layer:
    """Drop shape (DJAI-432): the reverb (``freeverb``) of the loop's beat 1 of the last bar, high-passed at 250 Hz, starting
    ``DROP_TAIL_DB`` under the groove where the drums stop and fading by itself over the last 3 beats: a tapering tail,
    not a cut to silence."""
    a = entry - 4 * beat
    src = np.concatenate([y[a:a + beat], np.zeros((3 * beat, 2), np.float32)])
    wet = sosfilt(butter(4, SUCK_HP_HZ, "high", fs=rate, output="sos"), freeverb(src, rate).astype(np.float64), axis=0)
    wet = wet[beat:4 * beat]
    wet = np.repeat(wet.mean(axis=1, keepdims=True), 2, axis=1)        # mono, as the riser fill
    head = _level_db(to_mono(wet[:max(1, beat // 4)]))
    bus = np.zeros((entry, 2), np.float32)
    if head > -100.0:
        bus[entry - 3 * beat:] = (wet * 10 ** ((ref_db + DROP_TAIL_DB - head) / 20)).astype(np.float32)
    return Layer(bus, hard_cut=True)


def tidy_low_end(y: np.ndarray, rate: int) -> np.ndarray:
    """DJAI-430: no Side under ``LOW_MONO_HZ`` (the bass is mono, nothing cancels in a mono sum) and a zero-phase
    ``RUMBLE_HZ`` high-pass (no sub rumble between the kicks, no DC). Zero-phase, so no attack moves."""
    from scipy.signal import sosfiltfilt
    if len(y) < 4 * rate // 10:
        return np.array(y, copy=True)
    x = sosfiltfilt(butter(2, RUMBLE_HZ, "high", fs=rate, output="sos"), np.asarray(y, np.float64), axis=0)
    side = (x[:, 0] - x[:, 1]) / 2
    side_low = sosfiltfilt(butter(4, LOW_MONO_HZ, "low", fs=rate, output="sos"), side)
    x[:, 0] -= side_low
    x[:, 1] += side_low
    return x.astype(np.float32)


def swell_source(vocals: np.ndarray, other: np.ndarray, mix: np.ndarray, first: int, beat: int) -> np.ndarray:
    """The first beat of the song the suck-back swell is built from: the vocal stem, or the melody stem when the vocal is
    under ``FLOOR_DBFS``, or the mix when that is quiet too (DJAI-408: never an empty swell)."""
    for stem in (vocals, other):
        if _level_db(stem[first:first + beat]) >= FLOOR_DBFS:
            return stem[first:first + beat]
    return mix[first:first + beat]


def last_bar_transition(loop: np.ndarray, rate: int, entry: int, beat: int, effects=("hp_sweep", "suck_back"), *,
                        mix=None, vocals=None, other=None, first: int = 0, swell_src=None, seed: int = 0, peak: float = 1.0,
                        bass=None, scratch_slice=None, snare=None, hook=None, bpm: float | None = None,
                        shape: str = "riser") -> tuple[np.ndarray, dict]:
    """The audible ending of an intro, the one last-bar path (DJAI-408, DJAI-368): ``render_edit``'s attempts and the fallback
    tiers both call it. In order: the loop-shaping effects (``shape_loop``: the 2-bar sweep, the width collapse) -> the bass
    drop-out (needs ``bass``, the bass layer aligned with ``loop``) -> the scratch's drum thinning -> the 1-beat mute -> the
    layers (scratch ``scratch_slice``; riser; snare roll ``snare``; the swell from ``swell_src`` or, when that is None, from
    ``swell_source(vocals, other, mix, first, beat)``; the vocal echo from ``hook`` = the isolated vocal slice, at ``bpm``)
    -> ``post_fx`` -> the build floor (``build_layer``: the last 2 bars never fall more than 6 -> 1.5 dB under the
    groove) -> ``loudness_makeup`` to the loudness of ``loop`` without the effects, never past ``peak`` (a look-ahead
    limiter takes any sample over it). The loop first loses its low Side and its sub rumble (``tidy_low_end``).
    ``shape`` (DJAI-432): ``riser`` (the floor, a wedge to beat 4 whose tail bleeds into the song: ``info["bleed"]``,
    added after the splice by ``intro_render._assemble``) or ``drop`` (the drums stop after beat 1 of the last bar; a
    fading reverb tail and a low floor are left, for a song that enters with a vocal pickup). The last bar's peak stays
    under ``LASTBAR_PEAK_DBFS`` (and ``peak``).
    Returns ``(intro, {"flags", "makeup_db", "mute_start", "groove_db", "shape", "bleed"})``. Default ``effects`` are ``intro_pick.SAFE_DEFAULT``;
    ``intro_qa.check_fx_audible`` / ``check_no_gap`` / ``check_transition`` judge the assembled edit."""
    from . import intro_loop, intro_scratch
    fx_list = list(effects)
    if shape not in SHAPES:
        raise ValueError(f"shape must be one of {SHAPES}, not {shape!r}")
    if "suck_back" in fx_list and swell_src is None:
        if vocals is None or other is None or mix is None:
            raise ValueError("suck_back needs swell_src, or vocals + other + mix and the first sample of the song")
        swell_src = swell_source(vocals, other, mix, first, beat)
    mute_start = entry - beat - int(round(intro_loop.MUTE_GUARD_S * rate))
    loop = tidy_low_end(loop, rate)
    ref = groove_db(loop, rate, entry, beat)
    y, flags = shape_loop(loop, rate, entry, beat, mute_start, fx_list)
    if "bass_dropout" in fx_list:
        y = bass_dropout(y, bass, rate, entry, beat, mute_start)
    if "scratch" in fx_list:
        y = intro_scratch.thin_drums(y, rate, entry, beat, mute_start)
    y = intro_loop.apply_mute(y, rate, entry, beat, 4 - DROP_KEEP_BEATS if shape == "drop" else intro_loop.MUTE_BEATS)
    layers = [drop_tail_layer(y, rate, entry, beat, ref)] if shape == "drop" else []
    if "scratch" in fx_list:
        layers.append(intro_scratch.scratch_layer(scratch_slice, y, rate, entry, beat))
    if "riser" in fx_list:
        layers.append(riser_layer(y, rate, entry, beat, seed))
    if "snare_roll" in fx_list:
        layers.append(snare_roll_layer(snare, rate, entry, beat))
    if "suck_back" in fx_list:
        layers.append(suck_back_layer(swell_src[:beat], rate, entry, beat, ref_db=None if SUCK_END_REL_DB is None else ref))
    if "vocal_echo" in fx_list:
        layers.append(echo_layer(hook, rate, entry, beat, bpm))
    y = post_fx(y, layers, rate, entry)
    floor = BUILD_DB if shape == "riser" else (DROP_FLOOR_DB, DROP_FLOOR_DB)
    ref_p = groove_db(loop, rate, entry, beat, weighted=True)
    fill, bleed = build_layer(y, rate, entry, beat, ref_p, seed, floor, bleed=shape == "riser" and BLEED_INTO_SONG)   # the floor, on what is there now
    y = y + fill.audio                              # R2 is applied inside; it runs to the entry and on as ``bleed``
    y, makeup = loudness_makeup(loop, y, rate, entry, peak)
    g = 10 ** (makeup / 20)
    bleed = bleed * np.float32(g)
    a = max(0, entry - 4 * beat)
    cap = min(peak, 10 ** (LASTBAR_PEAK_DBFS / 20))
    if float(np.abs(y[a:entry]).max()) > cap:       # headroom on the last bar: a look-ahead limiter on its overs only
        y[a:entry], _ = intro_loop.limit_peak(y[a:entry], cap, rate)
        bleed = bleed * np.float32(min(1.0, cap / max(float(np.abs(bleed).max()) if len(bleed) else 0.0, 1e-9)))
    if float(np.abs(y[:entry]).max()) > peak:       # nothing in the intro clips
        y[:entry], _ = intro_loop.limit_peak(y[:entry], peak, rate)
    return y, {"flags": flags, "makeup_db": makeup, "mute_start": mute_start, "groove_db": round(ref, 2), "shape": shape,
               "bleed": bleed}


def post_fx(loop: np.ndarray, layers: list[Layer], rate: int, entry: int) -> np.ndarray:
    """The shared stage: every generated layer passes R2 (4th-order 120 Hz high-pass) and R3 (cut to zero 5 ms before the
    downbeat; the suck-back, by the owner's spec, runs to the entry and is cut there); each layer's R1 duck lowers the loop
    over its span with 15 ms ramps. Returns loop + layers."""
    y = np.array(loop, copy=True)
    hp = butter(4, GENERATED_HP_HZ, "high", fs=rate, output="sos")
    ramp = int(round(DUCK_RAMP_S * rate))
    r = int(round(CUT_RAMP_S * rate))
    duck = np.ones(len(y), np.float32)
    for layer in layers:
        if layer.duck:
            a, b, db = layer.duck
            g = 10 ** (-db / 20)
            duck[a:b] *= g
            duck[a - ramp:a] *= np.linspace(1.0, g, ramp, endpoint=False)
    y *= duck[:, None]
    for layer in layers:
        x = sosfilt(hp, np.asarray(layer.audio, np.float64), axis=0).astype(np.float32)
        if layer.hard_cut:                      # DJAI-429: it runs to the entry, closed by a 3 ms fade (no step, no click)
            x[entry:] = 0.0
            x[entry - r:entry] *= np.linspace(1.0, 0.0, r, endpoint=False, dtype=np.float32)[:, None]
        else:
            cut = entry - int(round(CUT_BEFORE_S * rate))
            x[cut:] = 0.0
            x[cut - r:cut] *= np.linspace(1.0, 0.0, r, endpoint=False, dtype=np.float32)[:, None]
        y += x
    return y
