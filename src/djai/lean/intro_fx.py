"""Intros v2, PR-2: transition FX under one control, "Transition Energy" (docs/products/INTROS-V2.md section 6).

``plan_fx`` maps (level, BPM, family) to the effects of plan 6.4; ``shape_loop`` applies the ones that change the loop
(HPF sweep, width collapse), ``riser_bus`` renders the generated layer, ``post_fx`` is the one shared stage that every
generated layer passes (golden rules R1-R3). The last-beat mute is not an effect: it belongs to every level
(``intro_loop.apply_mute``).

Built here: Clean, Club and Hype with sweep, width collapse and the noise riser. **Not built in this PR** (plan 6.2 items
3 sidechain pump, 4, 5, 7, 8, 9): snare roll, reverse suck-back, tape stop, dub echo throw, sub-kill. A level whose table
entry needs one of them runs the built effects only; ``plan_fx`` says so in ``skipped``. All parameters are starting
values [mine] or the plan's [owner]; nothing is measured on real songs and nothing has been listened to.

Reused, not copied (DJAI-368): ``mix.effects.hp_sweep`` (the one sweep), ``fx.render_fx`` and ``fx.place_fx`` (the riser).
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from . import fx
from .mix.effects import hp_sweep

LEVELS = ("clean", "club", "hype")            # Transition Energy; Club is the default
HOUSE_LIKE = ("house", "disco", "edm", "techno")
CLUB_SWEEP_HZ = (30.0, 600.0)                 # [plan 6.1 preset `club`]
SWEEP_BEATS = 2                               # [owner] over the 2 beats before the mute
WIDTH_BARS = 2                                # [plan 6.2 item 6] Side 100 % -> 0 % over the last 2 bars
MONO_LOOP_DB = -60.0                          # Side this far under Mid: the loop is already mono (skip, flag)
RISER_PRESET = "up_white_bp_classic"          # an existing `fx` uplifter; the plan's Q 4 / 200 Hz-8 kHz preset is not built
RISER_BARS = {"A": 2, "B": 4, "C": 4}         # [mine] class A has no tape stop here, so a shorter riser
RISER_LEVEL_DB = -14.0                        # `fx.DEFAULT_LEVEL_DB`: loudest 400 ms this far under the loop
DUCK_DB = 2.0                                 # [owner 1.5-2.5, my pick] R1: the loop under a riser
DUCK_BARS = 1                                 # [mine] ... over the last bar (the last beat is muted already)
DUCK_RAMP_S = 0.015
GENERATED_HP_HZ = 120.0                       # [owner] R2: 4th order
CUT_BEFORE_S = 0.005                          # [owner] R3: layers are gone this long before the downbeat
CUT_RAMP_S = 0.003


def bpm_class(bpm: float, family: str | None) -> str:
    """A 85-115, B 118-132, C 133-175 (plan 6.4). 115-118: B for house/disco/edm/techno, else A; under 85 the doubled
    tempo is used (so 70 BPM reads as 140: C); over 175: C."""
    b = bpm * 2.0 if bpm < 85.0 else bpm
    if b <= 115.0:
        return "A"
    if b < 118.0:
        return "B" if family in HOUSE_LIKE else "A"
    return "B" if b <= 132.0 else "C"


def plan_fx(level: str, bpm: float, family: str | None) -> dict:
    """Effects for ``level`` at ``bpm`` (the BPM decides; a family that disagrees with the BPM class is recorded as
    ``fx_genre_conflict``). ``effects`` in render order; ``skipped`` names what the plan lists and this PR lacks."""
    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}; choose from {LEVELS}")
    cls = bpm_class(bpm, family)
    expect = {"hip_hop": "A", "rnb": "A", "reggaeton": "A", "pop": "A", "house": "B", "disco": "B", "edm": "C",
              "techno": "C", "dnb": "C", "trance": "C"}.get(family or "")
    out = {"level": level, "bpm_class": cls, "effects": [], "skipped": [],
           "flags": ["fx_genre_conflict"] if expect and expect != cls else []}
    if level == "clean":
        return out
    if level == "club":
        out["effects"] = (["hp_sweep"] if cls != "A" else []) + ["width_collapse"]
        if cls == "A":
            out["skipped"].append("suck_back_if_melodic")
    else:
        out["effects"] = (["hp_sweep"] if cls != "A" else []) + ["riser"]
        if cls == "A":
            out["skipped"].append("tape_stop")
        else:
            out["skipped"].append("riser_sidechain_pump")
            if cls == "C" or bpm >= 128:
                out["skipped"].append("snare_roll")
    return out


def shape_loop(loop: np.ndarray, rate: int, entry: int, beat: int, mute_start: int, effects: list[str]) -> tuple[
        np.ndarray, list[str]]:
    """The effects that change the loop itself, before the mute: the HPF sweep (``mix.effects.hp_sweep``, 30 -> 600 Hz) over
    the ``SWEEP_BEATS`` beats before ``mute_start``; the width collapse over the last ``WIDTH_BARS`` bars. Returns the loop
    and the flags (``mono_loop`` when the width collapse had nothing to collapse)."""
    y, flags = np.array(loop, copy=True), []
    if "hp_sweep" in effects:
        a = mute_start - SWEEP_BEATS * beat
        y[a:mute_start] = hp_sweep(y[a:mute_start], rate, *CLUB_SWEEP_HZ)
    if "width_collapse" in effects:
        a = entry - WIDTH_BARS * 4 * beat
        mid, side = (y[a:, 0] + y[a:, 1]) / 2, (y[a:, 0] - y[a:, 1]) / 2
        if 20 * np.log10(np.sqrt(np.mean(side ** 2)) + 1e-12) - 20 * np.log10(np.sqrt(np.mean(mid ** 2)) + 1e-12) < MONO_LOOP_DB:
            flags.append("mono_loop")
        else:
            side *= np.linspace(1.0, 0.0, len(side), dtype=np.float32)
            y[a:, 0], y[a:, 1] = mid + side, mid - side
    return y, flags


def riser_bus(loop: np.ndarray, rate: int, entry: int, bar: int, bars: int, seed: int) -> np.ndarray:
    """The noise riser (an ``fx`` uplifter) over the last ``bars`` bars, placed ``RISER_LEVEL_DB`` under the loop it rides
    on. Deterministic for a seed. Not yet through ``post_fx``."""
    n = bars * bar
    ride = loop[entry - n:entry]
    rise = fx.render_fx(RISER_PRESET, n, rate, seed, beats=4.0 * bars)
    bus = np.zeros((len(loop), 2), np.float32)
    bus[entry - n:entry] = fx.place_fx(rise, ride, rate, RISER_LEVEL_DB)
    return bus


def post_fx(loop: np.ndarray, layers: list[np.ndarray], rate: int, entry: int, bar: int) -> np.ndarray:
    """The shared stage: every generated layer passes R2 (4th-order 120 Hz high-pass) and R3 (cut to zero ``CUT_BEFORE_S``
    before the downbeat); when a layer plays, R1 ducks the loop by ``DUCK_DB`` over its last ``DUCK_BARS`` bar(s) with a
    15 ms ramp. Returns loop + layers."""
    y = np.array(loop, copy=True)
    if not layers:
        return y
    hp = butter(4, GENERATED_HP_HZ, "high", fs=rate, output="sos")
    cut = entry - int(round(CUT_BEFORE_S * rate))
    r = int(round(CUT_RAMP_S * rate))
    duck = np.ones(len(y), np.float32)
    a = entry - DUCK_BARS * bar
    ramp = int(round(DUCK_RAMP_S * rate))
    duck[a:] = 10 ** (-DUCK_DB / 20)
    duck[a - ramp:a] = np.linspace(1.0, 10 ** (-DUCK_DB / 20), ramp, endpoint=False)
    y *= duck[:, None]
    for layer in layers:
        x = sosfilt(hp, np.asarray(layer, np.float64), axis=0).astype(np.float32)
        x[cut:] = 0.0
        x[cut - r:cut] *= np.linspace(1.0, 0.0, r, endpoint=False, dtype=np.float32)[:, None]
        y += x
    return y
