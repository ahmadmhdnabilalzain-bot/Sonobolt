"""Intros v2, PR-4: the automated effect picker (owner spec DJAI-394/396; docs/products/INTROS-V2.md section 12).

It replaces the genre-Auto choice of PR-2. ``signals`` measures four things from the song, ``pick`` applies the owner's
rules in priority order and says which fired and why, ``effects_for`` scales the pick by Transition Energy.

Thresholds are the owner's where marked [owner]; those marked [proposal] are mine, with no data behind them. The
rules choose an effect from four numbers, so a pick is a heuristic, not a judgement about sound.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfilt

from .ears.common import to_mono
from .intro_anchor import _pickup_before

PICKUP_MIN_S = 0.3             # [owner] a vocal pickup of at least this long before B_first
PICKUP_MAX_S = 1.8             # [owner] ... and at most this; the detector looks back half a bar, so under 120 BPM it is shorter
DE_DROP_DB = 4.0               # [owner] chorus-1 bar 1 over the bar before it
RISER_MIN_BPM = 124.0          # [owner]
SWEEP_BPM = (116.0, 132.0)     # [owner]
BASS_BPM = (85.0, 116.0)       # [owner]
R_SUB_HIGH = 0.5               # [proposal] share of sustained notes at or over this is "high"
SUSTAINED_S, SHORT_S = 0.3, 0.2    # [owner] a note over 0.3 s is sustained, under 0.2 s short
NOTE_FRAME_S = 0.01            # [proposal] bass envelope frame
NOTE_ABS_DB = -60.0            # [proposal] and above this level, so a silent stem holds no note
NOTE_FLOOR_DB = -12.0          # [proposal] a note is a run of frames within this of the stem's 95th percentile level
MODERATE_DB = 3.0              # [proposal] "moderate energy": the entry bar is at most this over the song's median bar
PRIMARIES = ("riser", "hp_sweep", "bass_dropout", "suck_back")
LEVELS = ("clean", "club", "hype")


def level_db(x: np.ndarray) -> float:
    return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12))


def delta_e_drop(mix: np.ndarray, rate: int, chorus1_s: float, bar_s: float) -> float | None:
    """RMS dB of the first bar of chorus 1 minus the bar before it; None without a usable pair of bars."""
    a, b, c = (int(round(t * rate)) for t in (chorus1_s - bar_s, chorus1_s, chorus1_s + bar_s))
    if a < 0 or c > len(mix):
        return None
    return level_db(mix[b:c]) - level_db(mix[a:b])


def r_sub(bass: np.ndarray, rate: int) -> float | None:
    """Share of sustained bass notes (> 0.3 s) among the sustained and the short (< 0.2 s) ones. Notes are runs of
    10 ms frames of the bass stem's low band within 12 dB of its 95th-percentile level [proposal; the B3 detector of
    #424 is not on main]. None when the stem holds no such note."""
    x = sosfilt(butter(4, 250.0, "low", fs=rate, output="sos"), to_mono(bass).astype(np.float64))
    n = int(NOTE_FRAME_S * rate)
    f = len(x) // n
    db = 10 * np.log10(np.mean(x[:f * n].reshape(f, n) ** 2, axis=1) + 1e-12)
    on = (db > np.percentile(db, 95) + NOTE_FLOOR_DB) & (db > NOTE_ABS_DB)
    edges = np.flatnonzero(np.diff(np.concatenate(([0], on.astype(int), [0]))))
    dur = (edges[1::2] - edges[::2]) * NOTE_FRAME_S
    sustained, short = int(np.sum(dur > SUSTAINED_S)), int(np.sum(dur < SHORT_S))
    return sustained / (sustained + short) if sustained + short else None


def vocal_start(vocals: np.ndarray, mix: np.ndarray, rate: int, entry_s: float, bar_s: float) -> dict:
    """``pickup`` (vocal running up to B_first for 0.3-1.8 s), ``immediate`` (vocal in the first beat of the song, no
    pickup) or ``none``; ``moderate`` says the entry bar is at most 3 dB over the song's median bar [proposal]."""
    p = _pickup_before(vocals, rate, entry_s, bar_s)
    beat = int(round(bar_s / 4 * rate))
    e = int(round(entry_s * rate))
    first = to_mono(vocals)[e:e + beat]
    v = to_mono(vocals)
    w = int(0.05 * rate)
    fr = 10 * np.log10(np.mean(v[:len(v) // w * w].reshape(-1, w) ** 2, axis=1) + 1e-12)
    floor = max(float(np.percentile(fr, 95)) - 15.0, -45.0) if len(fr) else -45.0     # as mashup.vocal_activity
    bar = int(round(bar_s * rate))
    bars = [level_db(mix[i:i + bar]) for i in range(e, len(mix) - bar, bar)] or [0.0]
    out = {"pickup_s": round(p, 3), "moderate": bool(bars[0] <= float(np.median(bars)) + MODERATE_DB)}
    if PICKUP_MIN_S <= p <= PICKUP_MAX_S:
        out["kind"] = "pickup"
    elif len(first) and level_db(first) > floor:
        out["kind"] = "immediate"
    else:
        out["kind"] = "none"
    return out


def signals(mix: np.ndarray, vocals: np.ndarray, bass: np.ndarray, rate: int, *, entry_s: float, bar_s: float,
            sections: dict | None, flags: list[str]) -> dict:
    """The four signals of the picker. ``sections``: ``{"chorus1_s", ...}`` from the analysis record (None = unknown)."""
    de = None
    if sections and sections.get("chorus1_s") is not None:
        de = delta_e_drop(mix, rate, float(sections["chorus1_s"]), bar_s)
    return {"bpm": round(240.0 / bar_s, 2), "delta_e_drop_db": None if de is None else round(de, 2),
            "r_sub": None if (r := r_sub(bass, rate)) is None else round(r, 3),
            "vocal_start": vocal_start(vocals, mix, rate, entry_s, bar_s), "flags": list(flags)}


def pick(sig: dict) -> dict:
    """The owner's rules in priority order. ``primary`` is the one driver of the intro; ``effects`` what it needs
    (the beat-4 mute is under every pick and not listed). Fallback when no rule fires or the grid flags say the song
    is not trustworthy: no effects, the plain pre-transient crossfade."""
    bpm, de, vs = sig["bpm"], sig["delta_e_drop_db"], sig["vocal_start"]
    high_sub = sig["r_sub"] is not None and sig["r_sub"] >= R_SUB_HIGH
    if sig["flags"]:
        return {"rule": "fallback", "primary": None, "effects": [], "why": f"grid flags {sig['flags']}"}
    if vs["kind"] == "pickup":
        return {"rule": 1, "primary": None, "effects": [],
                "why": f"vocal pickup of {vs['pickup_s']} s: the beat-4 mute lets it speak"}
    if de is not None and bpm >= RISER_MIN_BPM and de > DE_DROP_DB:
        return {"rule": 2, "primary": "riser", "effects": ["riser", "snare_roll"],
                "why": f"{bpm} BPM >= {RISER_MIN_BPM:g} and the chorus lifts {de} dB (> {DE_DROP_DB:g})"}
    if de is not None and SWEEP_BPM[0] <= bpm <= SWEEP_BPM[1] and de <= DE_DROP_DB:
        return {"rule": 3, "primary": "hp_sweep", "effects": ["hp_sweep", "width_collapse"],
                "why": f"{bpm} BPM in {SWEEP_BPM} and the chorus lifts only {de} dB"}
    if BASS_BPM[0] <= bpm < BASS_BPM[1] and high_sub:
        return {"rule": 4, "primary": "bass_dropout", "effects": ["bass_dropout"],
                "why": f"{bpm} BPM in [{BASS_BPM[0]:g}, {BASS_BPM[1]:g}) and {sig['r_sub']} of the bass notes are sustained"}
    if vs["kind"] == "immediate" and vs["moderate"]:
        return {"rule": 5, "primary": "suck_back", "effects": ["suck_back"],
                "why": "a vocal on beat 1 at moderate energy"}
    return {"rule": "fallback", "primary": None, "effects": [], "why": "no rule matched"}


def effects_for(level: str, p: dict, *, hook: bool) -> list[str]:
    """Transition Energy applied to a pick. Clean: only the HPF sweep survives (the mute and the crossfade are under
    every level). Club: the pick. Hype: the pick plus at most one compatible support layer: the vocal echo throw when a
    hook was found and the primary is not the suck-back (both are vocal); never a riser with a suck-back."""
    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}; choose from {LEVELS}")
    if level == "clean":
        return [e for e in p["effects"] if e == "hp_sweep"]
    fx = list(p["effects"])
    if level == "hype" and hook and p["primary"] != "suck_back" and "vocal_echo" not in fx:
        fx.append("vocal_echo")
    assert not ("riser" in fx and "suck_back" in fx)         # one primary driver per intro
    return fx
