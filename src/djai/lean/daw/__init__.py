"""DJAI DAW core: an offline, DAW-class back end (DJAI-063).

Timeline (tempo map, musical positions) -> clips (audio regions, one-shots,
fades, warp) -> automation lanes -> devices (DJ EQ, filters, tempo delay,
reverb, compressor, master true-peak limiter) -> mixer (tracks, buses, sends,
master) -> chunked deterministic renderer. ``engineer`` codifies the DJ's
mixing rules as automation. See ``docs/DAW-CORE.md``.
"""
from .automation import KILL_DB, Lane, as_lane, db_to_gain, gain_to_db
from .clips import ArraySource, AudioClip, Fade, LazySource, SampleClip, WavSource, as_source
from .devices import (Compressor, DJEQ3, Filter, Gain, MasterLimiter, Pan, Reverb,
                      TempoDelay)
from .mixer import MASTER, Arrangement, Bus, Master, Track
from .render import RenderResult, render
from .timeline import TICKS_PER_BEAT, Position, TempoMap, bars

__all__ = [
    "KILL_DB", "Lane", "as_lane", "db_to_gain", "gain_to_db",
    "ArraySource", "AudioClip", "Fade", "LazySource", "SampleClip", "WavSource", "as_source",
    "Compressor", "DJEQ3", "Filter", "Gain", "MasterLimiter", "Pan", "Reverb", "TempoDelay",
    "MASTER", "Arrangement", "Bus", "Master", "Track", "RenderResult", "render",
    "TICKS_PER_BEAT", "Position", "TempoMap", "bars",
]
