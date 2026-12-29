"""Every control the DJ has, by the name a task carries in ``control``. The engine's own lists are read where it has
them, so a new effect or scratch without a task fails the drill's test."""
from __future__ import annotations

from djai.lean import scratch
from djai.lean.booth import crossfader, fx_registry, score

# play fields, moves, master, mixer and score tops that have no list of their own in the engine
HAND_WRITTEN = (
    # deck (a play)
    "from", "at", "bars", "loop", "key", "time", "bpm", "bend", "reverse", "echo_beats", "echo_feedback", "echo_pingpong",
    "resonance", "reverb_size", "reverb_damping", "wide", "stretcher", "ride", "nudge_ms", "duck", "trim_db", "eq_hz",
    "polarity", "fade_in_ms", "fade_out_ms", "fade_shape", "roll", "gate", "brake", "spinback", "spinup", "compressor",
    "tune_off", "pickup_before_bar_1",
    # moves
    "moves.voice", "moves.music", "moves.beat", "moves.level", "moves.low", "moves.mid", "moves.high", "moves.hp",
    "moves.lp", "moves.echo", "moves.reverb", "moves.part.control", "moves.shapes",
    # master
    "master.moves", "master.compressor", "master.colour",
    # score tops
    "tempo", "tune_to", "crossfader.cut", "crossfader.blend", "stops", "meant", "tones",
    # shots
    "shots", "shots.key", "shots.time", "shots.filter_echo",
    # scratches and the turntable
    "scratch.level", "scratch.part", "scratch.cue_onset", "scratch.chain", "turntable.hand", "turntable.motor",
    "turntable.release", "turntable.stop", "turntable.fader", "turntable.part_open", "turntable.human",
)


def required() -> list[str]:
    named = [f"scratch.{n}" for n in (*scratch.TECHNIQUES, *scratch.PHRASES)]
    fx = [f"fx.{k}" for k in fx_registry.effects()]
    colour = [f"colour.{k}" for k in score.COLOURS]
    effects = [f"effect.{k}" for k in score.KINDS]
    assert crossfader.CURVES == ("cut", "blend")
    return [*HAND_WRITTEN, *named, *fx, *colour, *effects]
