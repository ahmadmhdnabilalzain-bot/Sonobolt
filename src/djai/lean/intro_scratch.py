"""Intros v2, PR-5: the turntable scratch in the last intro bar (owner spec DJAI-397/398; docs/products/INTROS-V2.md section 13).

The record is a position curve over a short slice of the song's own first syllable or stab; the groove is read at
that position with ``scratch.read_groove`` (the windowed-sinc, speed-tracking reader of ``scratch.py``: backward motion plays
reversed, the slope of the curve is the pitch, nothing folds back). A crossfader gate with 3 ms edges opens and closes the sound.
This module only builds the owner's pattern and the polish; ``scratch.py``'s technique tables, RIAA chain and sample chooser are
not used (the owner's pattern is not a ``Technique``, and its chain has no cartridge model).

Pattern, in beats of the last bar (0-based; the owner's "beat 3 (3.0-3.75)" is beat 3's first 3/4): beats 1 and 2 a baby scratch
(0 -> 70 % of the slice at 1.2x and back at 1.2x, fader open); beat 3, 0-0.75: two double-chirp units at 1.6x, the fader shut at
each forward peak [my reading of "two 1/8 double chirps"]; beat 4 a 3-click flare: a forward push 0 -> 100 % across the beat, fader
ON/OFF/ON/OFF/ON in five equal bursts, the last ending at the entry.

Polish: slice high-passed at 250 Hz, soft clip tanh(1.5 x), then the layer band-passed 300 Hz-6.5 kHz in one filter run (state carried
over the whole layer; band-passing after the clip keeps its products out of the low end, which the owner's order would not),
gain-compensated to the input's own peak (never np.clip). Starting values: [owner] where the owner gave the number,
[proposal] otherwise. Nothing is measured on real songs and nothing has been listened to.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from . import fades, fx
from .ears.common import to_mono
from .intro_fx import Layer
from .scratch import read_groove

SLICE_BEATS = (0.5, 1.0)       # [owner] slice length
SLICE_MAX_BEATS = 0.85         # [proposal] the baby scratch (0.7 of the slice out and back at 1.2x) must fit in one beat
PRE_S = 0.005                  # [owner] the slice starts this long before its transient
SLICE_HP_HZ = 250.0            # [owner]
SLICE_DROP_DB = 20.0           # [proposal] the syllable ends where its envelope falls this far under its peak
BABY_SPEED, BABY_REACH = 1.2, 0.7          # [owner]
CHIRP_SPEED = 1.6                           # [owner]
CHIRP_UNITS, CHIRP_UNIT_BEATS = 2, 0.375    # [proposal] two units fill the 0.75 beat of the owner's window
FLARE_BURSTS = 5                            # [owner] ON OFF ON OFF ON: three clicks
GATE_EDGE_S = 0.003                         # [owner] 3 ms edges
BAND_HZ = (300.0, 6500.0)                   # [owner]
BAND_ORDER = 8                               # [proposal] steep, so the gate edges leave nothing under 200 Hz
DRIVE = 1.5                                 # [owner] tanh(1.5 x)
LEVEL_DB = -9.0                             # [proposal] the loudest 400 ms under the loop's; at -6 dB the mud check (intro R_mud) failed on the fixture
THIN_HP_HZ, THIN_DB = 400.0, -6.0           # [owner] the drums under beats 3-4
CREST_MIN = 4.5                             # [owner, DJAI-398] crest factor of the first 0.5 beat at B_first
BPM_RANGE = (80.0, 115.0)                   # [owner, DJAI-398]
RED_FAMILIES = ("house", "tech_house", "techno", "melodic_techno", "trance", "dnb")    # [owner] never a scratch
FLOOR_DBFS = -45.0                          # a stem below this at B_first holds no syllable


def crest(x: np.ndarray) -> float:
    """Peak over RMS of a signal (any channel count)."""
    m = to_mono(x).astype(np.float64)
    return float(np.abs(m).max() / (np.sqrt(np.mean(m ** 2)) + 1e-12))


def eligibility(vocals: np.ndarray, other: np.ndarray, rate: int, entry: int, beat: int, bpm: float,
                family: str | None) -> dict:
    """Which of the owner's conditions hold, for the report: (1) 80 <= BPM <= 115; (2) the first 0.5 beat at B_first has crest
    factor over 4.5, in the vocals or else the melody; red lights: a house/tech house/melodic techno/trance/dnb family (a
    four-on-the-floor track at 120-145 BPM is outside (1) already). (3), Transition Energy not Clean, is applied in
    ``intro_pick.effects_for``. Genre is a supporting signal: an unknown one qualifies."""
    n = beat // 2
    out = {"bpm_ok": BPM_RANGE[0] <= bpm <= BPM_RANGE[1], "crest": None, "crest_ok": False, "source": None,
           "family": family, "red_light": family if family in RED_FAMILIES else None}
    for name, stem in (("vocals", vocals), ("melody", other)):
        win = stem[entry:entry + n]
        if len(win) and 10 * np.log10(np.mean(win.astype(np.float64) ** 2) + 1e-12) > FLOOR_DBFS:
            out.update(crest=round(crest(win), 2), source=name)
            out["crest_ok"] = out["crest"] > CREST_MIN
            break
    out["eligible"] = bool(out["bpm_ok"] and out["crest_ok"] and not out["red_light"])
    return out


def cut_slice(stem: np.ndarray, rate: int, entry: int, beat: int) -> dict | None:
    """The first syllable or stab at B_first: from 5 ms before its transient (the first sample over a quarter of the first 0.5 beat's
    peak) to where its 5 ms envelope falls 20 dB under its peak, 0.5-0.85 beat long [owner 0.5-1.0, shortened to fit the baby
    scratch], high-passed at 250 Hz. ``attack`` is the frame of the slice the cue sits on. None when there is no transient."""
    head = to_mono(stem)[entry:entry + beat // 2]
    if not len(head) or np.abs(head).max() < 1e-4:
        return None
    t = entry + int(np.argmax(np.abs(head) > 0.25 * np.abs(head).max()))
    a = max(0, t - int(PRE_S * rate))
    w = int(0.005 * rate)
    seg = to_mono(stem)[t:t + int(SLICE_BEATS[1] * beat)]
    env = 20 * np.log10(np.sqrt(np.convolve(seg ** 2, np.ones(w) / w, "same")) + 1e-12)
    low = np.flatnonzero(env < env.max() - SLICE_DROP_DB)
    low = low[low > int(np.argmax(env))]
    n = int(np.clip(low[0] if len(low) else len(seg), SLICE_BEATS[0] * beat, SLICE_MAX_BEATS * beat))
    sl = stem[a:t + n].astype(np.float64)
    sl = sosfilt(butter(4, SLICE_HP_HZ, "high", fs=rate, output="sos"), sl, axis=0)
    return {"audio": sl, "attack": t - a, "crest": crest(head)}


def pattern(beat: int, length: int, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """``(position, gate)`` over the bar (4 beats of ``beat`` frames): the needle's position in slice frames and the fader, 0-1 with
    3 ms edges. ``length``: frames of the slice after the cue."""
    bar = 4 * beat
    knots, gates = [], []                        # (time in beats, position as a share of the slice)
    reach = BABY_REACH
    for b in (0.0, 1.0):                         # beats 1 and 2: out and back at 1.2x, fader open throughout
        d = reach * length / BABY_SPEED / beat   # beats the stroke takes each way
        knots += [(b, 0.0), (b + d, reach), (b + 2 * d, 0.0)]
        gates.append((b, b + 2 * d))
    f = CHIRP_UNIT_BEATS / 2
    for k in range(CHIRP_UNITS):                 # beat 3: forward at 1.6x, shut at the peak, back at 1.6x
        t0 = 2.0 + k * CHIRP_UNIT_BEATS
        share = min(CHIRP_SPEED * f * beat / length, 1.0)
        knots += [(t0, 0.0), (t0 + f, share), (t0 + 2 * f, 0.0)]
        gates.append((t0, t0 + f))
    knots += [(3.0, 0.0), (4.0, 1.0)]            # beat 4: one forward push across the beat
    burst = 1.0 / FLARE_BURSTS
    gates += [(3.0 + i * burst, 3.0 + (i + 1) * burst) for i in range(0, FLARE_BURSTS, 2)]
    t = np.arange(bar) / beat
    kt, kp = zip(*sorted(knots))
    pos = np.interp(t, kt, kp) * length
    gate = np.zeros(bar)
    for a, b in gates:
        gate[int(round(a * beat)):int(round(b * beat))] = 1.0
    e = max(1, int(round(GATE_EDGE_S * rate)))
    smooth = np.convolve(np.concatenate([np.zeros(e), gate, np.zeros(e)]), np.ones(e) / e, "same")[e:e + bar]
    smooth[-e:] = np.minimum(smooth[-e:], np.linspace(1.0, 0.0, e))             # the last burst closes as the song enters
    return pos, smooth


def scratch_layer(sl: dict, loop: np.ndarray, rate: int, entry: int, beat: int) -> Layer:
    """The scratch in the last bar as a layer that ends at the entry. The slice is read by ``scratch.read_groove`` along the
    position curve, gated, band-passed 300 Hz-6.5 kHz in one pass, soft-clipped by tanh(1.5 x) and scaled back to its own peak
    (so the edit's true-peak rule is not raised), then placed 9 dB under the loop it rides on."""
    pos, gate = pattern(beat, len(sl["audio"]) - sl["attack"], rate)
    speed = np.gradient(pos)                       # slice frames per frame: the speed against nominal (+ forward)
    x = read_groove(sl["audio"], sl["attack"] + pos, speed) * gate[:, None]
    peak = np.abs(x).max()
    y = sosfilt(butter(BAND_ORDER, BAND_HZ, "bandpass", fs=rate, output="sos"), np.tanh(DRIVE * x), axis=0)   # clip, then band-limit its products
    x = y * (peak / (np.abs(y).max() + 1e-12))                                                        # back to the input's own peak
    bar = np.zeros((entry, 2), np.float32)
    bar[entry - 4 * beat:] = fx.place_fx(x.astype(np.float32), loop[entry - 4 * beat:entry], rate, LEVEL_DB)
    return Layer(bar, hard_cut=True)


def thin_drums(loop: np.ndarray, rate: int, entry: int, beat: int, mute_start: int) -> np.ndarray:
    """The drums under beats 3-4 high-passed at 400 Hz and 6 dB down, entering with a 3 ms crossfade (the last beat is muted
    afterwards anyway)."""
    y = np.array(loop, copy=True)
    a = entry - 2 * beat
    n = int(GATE_EDGE_S * rate)
    dry = y[a:a + n].copy()
    y[a:mute_start] = sosfilt(butter(4, THIN_HP_HZ, "high", fs=rate, output="sos"), y[a:mute_start], axis=0) * 10 ** (THIN_DB / 20)
    y[a:a + n] = fades.crossfade(dry, y[a:a + n], 0.0)
    return y
