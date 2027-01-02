"""The producer's desk (DJAI-683): what a channel strip, a bus and the master of a remix are built of, behind one door.

::

    d = strip("compressor", ratio=4, threshold_db=-10)          # one device, settings checked; ``manual()`` lists them
    y = run(d, x)                                               # (frames, 2) float32 at 44.1 kHz in, the same out
    y = run(preset("bass", "club"), x)                          # a starting chain for a role in a style
    problems([{"kind": "compressor", "ratio": 4}])              # what is wrong with a score's "strip"; [] here
    y = run(chain_of([{"kind": "compressor", "ratio": 4}]), x)  # and the chain it means
    grooved([(0, 1), (0, 3)], grooves()["swing.medium"], 0.5)   # a track's "groove": (bar, step) moved half the way
    y = run(strip("duck", hits=times, bpm=122, depth_db=9, beats=0.5), x)     # the score's "duck"
    y = run(strip("move", what="highpass", curve=hz_per_frame), x)           # the score's "moves", already drawn
    wet = run(returns("hall"), sent)                            # the score's "sends": room, hall, echo
    y = run(strip("dynamic_eq", **clear("kick_over_bass"), key=kick), bass)   # give way only while the other plays
    m = master("club", lufs=-9); y = run(m, mix); m.report      # the last chain, and what it reached

**How a strip is called.** A strip takes the **whole part at once** (``process(x, 0)`` of a ``daw`` ``Device``; ``run``
does it): it may look ahead, and it refuses a second chunk. The output is as long as the input. A reverb or an echo says in
``tail_s`` (after the call) how long it rings: give it that much silence at the end if the tail matters. Nothing here
changes the input array. Settings at their neutral value change nothing, bit for bit. The same input and settings give the
same output.

The families live in ``devices_tone`` (EQ, saturation, clipper, width), ``devices_dyn`` (compressors, dynamic EQ,
de-esser, transient, duck), ``devices_repair`` (gate, resonance tamer), ``devices_finish``
(colour, widen and the finishing chain of each element: ``finish(element, bpm)``), ``devices_space`` (chorus, doubler, reverbs, echo), ``devices_moves``, ``devices_master``; the chains
by role and style in ``devices_presets``, the groove templates in ``devices_groove`` (``grooves()``).

Limits: textbook devices of our own, measured on test signals for doing what is written; how they sound is not judged.
"""
from __future__ import annotations

import numpy as np

from .devices_base import Choice, Data, Num, Strip, gain
from .devices_dyn import Compressor, DeEsser, Duck, DynamicEQ, Glue, Transient
from .devices_finish import ELEMENTS, Colour, Widen, finish
from .devices_groove import Groove, grooved, grooves
from .devices_groove import manual as groove_manual
from .devices_master import CEILING_DBTP, Master
from .devices_moves import Move
from .devices_presets import STYLES, bus_for, chain_for, clear_for, master_for
from .devices_repair import Gate, Resonance, resonances
from .devices_space import Chorus, Doubler, Echo, Reverb
from .devices_tone import EQ, Clip, MidSide, Saturation, Tilt, Width


def _settings(step: dict) -> dict:
    return {k: v for k, v in step.items() if k not in ("kind", "why")}


def _steps(name: str, value) -> list:
    """A list of devices, each a ``Strip`` already made, ``(kind, settings)`` or ``{"kind": ..., settings}`` as a score
    writes it."""
    out = []
    for step in value:
        if isinstance(step, dict) and "kind" in step:
            out.append(strip(step["kind"], **_settings(step)))
        elif isinstance(step, Strip):
            out.append(step)
        elif isinstance(step, (list, tuple)) and len(step) == 2 and isinstance(step[1], dict):
            out.append(strip(step[0], **step[1]))
        else:
            raise ValueError(f"{name}: each step is a device or (kind, settings)")
    return out


class Chain(Strip):
    kind = "chain"
    words = "devices one after the other"
    PARAMS = {"steps": Data((), "[(kind, settings), ...] or devices, in order", _steps)}

    def through(self, x):
        self.tail_s = 0.0
        for d in self.set["steps"]:
            x = d.process(x, 0)
            self.tail_s += d.tail_s
        self.report = {f"{i} {d.kind}": d.report for i, d in enumerate(self.set["steps"]) if d.report}
        return x

    def apply(self, x):
        return self.through(x)

    def said(self) -> str:
        """The steps' sentences, in order; a step that changed nothing is left out."""
        done = [d.said() for d in self.set["steps"] if d.changed] if self.changed else []
        return " Then ".join(done) if done else f"{self.kind} changed nothing"


class Parallel(Chain):
    kind = "parallel"
    words = "the sound plus a worked copy of it beside it (parallel compression, parallel dirt)"
    PARAMS = {**Chain.PARAMS,
              "level_db": Num(-96, 12, -96, "the worked copy; -96 is off"),
              "dry_db": Num(-96, 12, 0, "the sound itself")}

    def apply(self, x):
        s = self.set
        dry = x if s["dry_db"] == 0 else x * (float(gain(s["dry_db"])) if s["dry_db"] > -96 else 0.0)
        if s["level_db"] <= -96 or not s["steps"]:
            return dry
        return dry + self.through(x) * float(gain(s["level_db"]))

    def said(self) -> str:
        if not self.changed:
            return "parallel changed nothing"
        return f"parallel: a copy at {self.set['level_db']:g} dB beside the sound, worked so: {super().said()}"


KINDS: dict[str, type[Strip]] = {c.kind: c for c in (
    EQ, Tilt, Saturation, Clip, Width, Compressor, Glue, DynamicEQ, DeEsser, Transient, Duck, Chorus, Doubler, Reverb, Echo,
    Move, Master, Chain, Parallel, Gate, Resonance, MidSide, Colour, Widen)}


# What a score's ``strip`` may not hold, and what to write instead.
NOT_IN_A_STRIP = {"duck": "write the track's \"duck\"", "move": "write the track's \"moves\"",
                  "master": "the score's \"master\" is the only one"}
MAX_STEPS = 12


def problems(chain, tracks=()) -> list[str]:
    """What is wrong with the ``strip`` of a score (a track's or a bus's), in words its writer can act on; [] when every
    device can be made. ``tracks``: the names a ``"key"`` may stand for (a device that listens to another track); whoever
    passes them must hand their signals to ``chain_of``."""
    if not isinstance(chain, (list, tuple)) or len(chain) > MAX_STEPS:
        return [f"a strip is a list of at most {MAX_STEPS} devices"]
    out = []
    for at, step in enumerate(chain, 1):
        if not isinstance(step, dict) or not isinstance(step.get("kind"), str):
            out.append(f"device {at}: {{\"kind\": ..., settings}}")
            continue
        kind, settings = step["kind"], _settings(step)
        said = f"device {at} ({kind})"
        if kind in NOT_IN_A_STRIP:
            out.append(f"{said}: not in a strip; {NOT_IN_A_STRIP[kind]}")
        elif kind not in KINDS:
            out.append(f"{said}: there is no such device: {', '.join(k for k in KINDS if k not in NOT_IN_A_STRIP)}")
        elif "key" in settings and not ("key" in KINDS[kind].PARAMS and isinstance(settings["key"], str)
                                        and settings["key"] in tracks):
            out.append(f"{said}: a score cannot hand over a signal: \"key\" is the name of a track that is listened to"
                       + (f" ({', '.join(tracks)})" if tracks else ", and this renderer takes none: leave it out")
                       + "; to make way for another track on its hits write \"duck\"")
        elif kind == "echo" and "bpm" not in settings:
            out.append(f"{said}: give \"bpm\", the remix's tempo, or use the track's \"sends\" to \"echo\"")
        elif kind in ("chain", "parallel"):
            inner = settings.get("steps")
            if not isinstance(inner, list):
                out.append(f"{said}: needs \"steps\", a list of devices")
                continue
            out += [f"{said}: {wrong}" for wrong in problems(inner, tracks)]
            try:
                strip(kind, **{**settings, "steps": []})
            except (ValueError, TypeError) as exc:
                out.append(f"{said}: {exc}")
        else:
            try:
                strip(kind, **{k: v for k, v in settings.items() if k != "key"})
            except (ValueError, TypeError) as exc:
                out.append(f"{said}: {exc}")
    return out


def keyed(steps, keys: dict) -> list:
    """``steps`` (each ``{"kind": ...}`` or ``(kind, settings)``) with every ``"key": "<track>"`` replaced by that track's
    signal from ``keys``; ``ValueError`` when a named one is not there."""
    out = []
    for step in steps:
        kind, settings = (step["kind"], _settings(step)) if isinstance(step, dict) else (step[0], dict(step[1]))
        if isinstance(settings.get("key"), str):
            if settings["key"] not in keys:
                raise ValueError(f"{kind}: there is no signal for the key {settings['key']!r}")
            settings["key"] = keys[settings["key"]]
        if "steps" in settings:
            settings["steps"] = keyed(settings["steps"], keys)
        out.append((kind, settings))
    return out


def chain_of(steps, keys: dict | None = None) -> Chain:
    """The ``Chain`` of a score's ``strip``; ``ValueError`` with the ``problems`` when it has any. ``keys``: {track name:
    its signal}, for the devices that name one as their ``key``."""
    if wrong := problems(steps, tuple(keys or ())):
        raise ValueError("; ".join(wrong))
    return Chain(steps=keyed(steps, keys or {}))


def strip(kind: str, **settings) -> Strip:
    """One device of the desk, its settings checked: ``ValueError`` says what is wrong."""
    if kind not in KINDS:
        raise ValueError(f"there is no device {kind!r}: {', '.join(KINDS)}")
    return KINDS[kind](**settings)


def chain(*steps) -> Chain:
    return Chain(steps=list(steps))


def run(device, x: np.ndarray, tail_s: float = 0.0) -> np.ndarray:
    """``x`` (frames, 2) through ``device`` (bound or not), float32. ``tail_s``: that much silence is added first, so a
    reverb or an echo can ring out."""
    x = np.asarray(x, np.float32)
    if tail_s > 0:
        x = np.concatenate((x, np.zeros((int(round(tail_s * 44100)), 2), np.float32)))
    return np.asarray(device.process(x, 0), np.float32)


def preset(role: str, style: str = "house") -> Chain:
    """The starting chain of a part: ``role`` as ``score.ROLES``; an unknown style gets the plain chain."""
    return chain(*chain_for(role, style))


def bus(name: str) -> Chain:
    """``drums``, ``drums.parallel``, ``music`` or ``voice``."""
    return chain(*bus_for(name))


def master(style: str = "house", **settings) -> Master:
    """The master chain of a style; ``lufs`` and anything else in ``settings`` wins over the style's."""
    return Master(**{**master_for(style), **settings})


def returns(name: str, bpm: float = 120) -> Strip:
    """The return a score's send goes to: ``room``, ``hall`` or ``echo`` (the repeats alone: add them to the mix)."""
    if name in ("room", "hall"):
        return Reverb(space=name)
    if name == "echo":
        return Echo(bpm=bpm, beats=0.75, feedback=0.35, pingpong=True, duck_db=6.0)
    raise ValueError("a return is room, hall or echo")


def clear(name: str) -> dict:
    """Settings of a ``dynamic_eq`` that keeps one part clear of another: ``voice_over_music`` (1 to 4 kHz, only while
    singing), ``voice_over_lead``, ``voice_over_chords``, ``kick_over_bass``. Add the ``key``."""
    return clear_for(name)


def manual() -> str:
    """Every device a score's ``strip`` may hold, in the score's own notation, the others in a line each, and the grooves."""
    rows = []
    for kind, c in KINDS.items():
        if kind in NOT_IN_A_STRIP:
            continue
        needs = ' Give "bpm" in a strip.' if kind == "echo" else ""
        rows.append(f'- {{"kind": "{kind}"}}: {c.words}.{needs}')
        rows += ["    " + ('"steps": [{"kind": ...}, ...]: devices, in order' if name == "steps" else p.said(f'"{name}"' if isinstance(p, Data) else f'"{name}":'))
                 for name, p in c.PARAMS.items() if name != "key"]
    rest = [f'- {kind} (not in a strip; {how}): {KINDS[kind].words}' for kind, how in NOT_IN_A_STRIP.items()]
    example = '"strip": [{"kind": "eq", "highpass": 120, "bands": [[900, -3, 1.4]]}, {"kind": "compressor", "ratio": 4}]'
    return (f"THE DEVICES. In a score: {example}. A setting left out is at its usual value; 'why' may stand beside any.\n"
            + "\n".join(rows + rest)
            + f"\n\nFINISHING CHAINS, ready as a \"strip\" for {', '.join(ELEMENTS)}: widen, colour and space a sound would "
              "otherwise be dry and flat without.\n\n" + groove_manual())


__all__ = ["finish", "ELEMENTS", "keyed", "resonances", "problems", "chain_of", "grooved", "strip", "chain", "run", "preset", "bus", "master", "returns", "clear", "manual", "grooves", "Groove", "Strip", "Chain",
           "KINDS", "STYLES", "CEILING_DBTP", "Choice"]
