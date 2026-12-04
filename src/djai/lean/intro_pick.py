"""Intros v2, PR-4: the automated effect picker (owner spec DJAI-394/396; docs/products/INTROS-V2.md section 12).

It replaces the genre-Auto choice of PR-2. ``signals`` measures four things from the song, ``pick`` applies the owner's
rules in priority order and says which fired and why, ``effects_for`` scales the pick by Transition Energy.

Thresholds are the owner's where marked [owner]; those marked [proposal] are mine, with no data behind them. The
rules choose an effect from four numbers, so a pick is a heuristic, not a judgement about sound.
"""
from __future__ import annotations

import numpy as np

from . import intro_scratch, stem_gates
from .ears.common import to_mono
from .intro_anchor import _pickup_before

PICKUP_MIN_S = 0.3             # [owner] a vocal pickup of at least this long before B_first
PICKUP_MAX_S = 1.8             # [owner] ... and at most this: the look-back is 1.8 s at any tempo
DE_DROP_DB = 4.0               # [owner] chorus-1 bar 1 over the bar before it
RISER_MIN_BPM = 124.0          # [owner]
SWEEP_BPM = (116.0, 132.0)     # [owner]
BASS_BPM = (85.0, 116.0)       # [owner]
R_SUB_HIGH = 0.5               # [proposal] share of sustained notes at or over this is "high"
MODERATE_DB = 3.0              # [proposal] "moderate energy": the entry bar is at most this over the song's median bar
# DJAI-408: every default intro has an audible transition effect at the switch into the song. The safe default is an HPF
# sweep over the 2 beats before the mute (``intro_fx.shape_loop``) plus the reverse swell over the last 2 beats
# (``intro_fx.suck_back_layer``, the song's own first beat reversed through the reverb, ending hard on the entry). The
# render has no short riser: ``riser`` is the 4-bar noise riser, too long for a default, so the swell is the second part.
SAFE_DEFAULT = ("hp_sweep", "suck_back")
LAST_BAR_ELEMENT = frozenset({"suck_back", "riser", "snare_roll", "scratch"})    # each one is heard in the last bar and the muted beat
# Plan flags that are information only: they describe the song or the grid but say nothing against any effect, so they
# neither pick the fallback rule nor remove effects (``intro_anchor`` raises them; ``intro_render`` reads them separately).
INFO_FLAGS = frozenset({"whole_song_drift", "whole_song_outliers", "tempo_change_later", "tempo_change_before",
                        "tempo_folded", "has_dj_intro", "b0_unrefined", "tempo_event_ignored", "live_drift_local_ok", "b0_from_fit", "b0_fit_rejected"})
# Flags that really make a grid-timed effect unsafe: with no usable bar grid, the bar-long effects (riser, snare roll,
# width collapse, scratch, bass drop-out) land off the beat. Only these select the fallback rule, which keeps the beat-level
# safe default.
GRID_UNSAFE_FLAGS = frozenset({"live_drift", "tempo_change", "tempo_fold_failed"})
# Clean = the matrix pick reduced to mute / crossfade / HPF sweep, per rule (the mute and the crossfade are under every
# level). Clean is the safe default for every rule: the sweep and the last-bar swell, so no level ends bare or on a silent beat.
CLEAN = {r: list(SAFE_DEFAULT) for r in (1, "1b", 2, 3, 4, 5, "fallback", "forced")}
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
    """Share of sustained bass notes (> 0.3 s) among the sustained and the short (< 0.2 s) ones, from the sub-bass events of
    ``stem_gates.sub_events`` (the B3 detector of #424, band 30-120 Hz). None when the stem holds no such note."""
    dur = np.array([e["duration_s"] for e in stem_gates.sub_events(stem_gates._band(stem_gates.mono(bass), rate,
                                                                                    *stem_gates.SUB_BAND_HZ), rate)])
    sustained, short = int(np.sum(dur > stem_gates.LONG_EVENT_S)), int(np.sum(dur < stem_gates.SHORT_EVENT_S))
    return sustained / (sustained + short) if sustained + short else None


def vocal_start(vocals: np.ndarray, mix: np.ndarray, rate: int, entry_s: float, bar_s: float) -> dict:
    """``pickup`` (vocal running up to B_first for 0.3-1.8 s), ``immediate`` (vocal in the first beat of the song, no
    pickup) or ``none``; ``moderate`` says the entry bar is at most 3 dB over the song's median bar [proposal]."""
    p = _pickup_before(vocals, rate, entry_s, 2 * PICKUP_MAX_S)     # the detector looks back half its 'bar': the owner's full 1.8 s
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


def signals(mix: np.ndarray, vocals: np.ndarray, bass: np.ndarray, other: np.ndarray, rate: int, *, entry_s: float,
            bar_s: float, sections: dict | None, flags: list[str], family: str | None = None) -> dict:
    """The four signals of the picker. ``sections``: ``{"chorus1_s", ...}`` from the analysis record (None = unknown)."""
    de = None
    if sections and sections.get("chorus1_s") is not None:
        de = delta_e_drop(mix, rate, float(sections["chorus1_s"]), bar_s)
    return {"bpm": round(240.0 / bar_s, 2), "delta_e_drop_db": None if de is None else round(de, 2),
            "r_sub": None if (r := r_sub(bass, rate)) is None else round(r, 3),
            "vocal_start": vocal_start(vocals, mix, rate, entry_s, bar_s), "flags": list(flags),
            "scratch": intro_scratch.eligibility(vocals, other, rate, int(round(entry_s * rate)),
                                                 int(round(bar_s / 4 * rate)), 240.0 / bar_s, family)}


def pick(sig: dict) -> dict:
    """The owner's rules in priority order. ``primary`` is the one driver of the intro; ``effects`` what it needs
    (the beat-4 mute is under every pick and not listed). Fallback when no rule fires or the grid cannot time a bar-long
    effect (``GRID_UNSAFE_FLAGS``): the safe default (``SAFE_DEFAULT``), never an empty list (DJAI-408). Info-only flags
    (``INFO_FLAGS``) never change the choice."""
    bpm, de, vs = sig["bpm"], sig["delta_e_drop_db"], sig["vocal_start"]
    high_sub = sig["r_sub"] is not None and sig["r_sub"] >= R_SUB_HIGH
    unsafe = sorted(set(sig["flags"]) & GRID_UNSAFE_FLAGS)
    if unsafe:
        return {"rule": "fallback", "primary": None, "effects": list(SAFE_DEFAULT),
                "why": f"grid flags {unsafe}: bar-timed effects are unsafe, the beat-level default stays"}
    if vs["kind"] == "pickup":      # the pickup overlay is added after the mute and the sweep, so the sweep does not mask it
        return {"rule": 1, "primary": "hp_sweep", "effects": list(SAFE_DEFAULT),
                "why": f"vocal pickup of {vs['pickup_s']} s: the beat-4 mute lets it speak, the sweep and the swell lead it in"}
    sc = sig["scratch"]
    if sc["eligible"]:                       # DJAI-398: BPM 80-115, a sharp first 0.5 beat, no red light (Clean is stripped later)
        return {"rule": "1b", "primary": "scratch", "effects": ["scratch"],
                "why": f"{bpm} BPM in {intro_scratch.BPM_RANGE}, crest {sc['crest']} > {intro_scratch.CREST_MIN:g} in the {sc['source']}"}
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
    return {"rule": "fallback", "primary": None, "effects": list(SAFE_DEFAULT), "why": "no rule matched: the safe default"}


def effects_for(level: str, p: dict, *, hook: bool) -> list[str]:
    """Transition Energy applied to a pick. Clean: per rule, the mute and the crossfade only, plus the HPF sweep for the
    riser rule (2) and the sweep rule (3) (``CLEAN``); it never scratches. Club: the pick plus the 2-bar HPF sweep when it
    has none (not under the bass drop-out). Hype: the same plus at most one
    compatible support layer: the vocal echo throw when a hook was found and the primary is neither the suck-back nor the
    scratch (all are vocal); never a riser with a suck-back or a scratch."""
    if level not in LEVELS:
        raise ValueError(f"unknown level {level!r}; choose from {LEVELS}")
    if level == "clean":
        return list(CLEAN[p["rule"]])
    fx = list(p["effects"])
    if "hp_sweep" not in fx and "bass_dropout" not in fx:      # DJAI-408: the 2-bar sweep is under every pick that can carry it
        fx.append("hp_sweep")                                   # (the bass drop-out re-adds the bass layer over the sweep: it stays without)
    if not LAST_BAR_ELEMENT & set(fx):                          # ... and the last bar carries an element: it also fills the muted beat
        fx.append("suck_back")
    if level == "hype" and hook and p["primary"] not in ("suck_back", "scratch") and "vocal_echo" not in fx:
        fx.append("vocal_echo")
    assert not ("scratch" in fx and ("riser" in fx or "suck_back" in fx)) and not ("riser" in fx and "suck_back" in fx)
    return fx
