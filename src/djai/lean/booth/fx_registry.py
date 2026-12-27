"""Every effect of the ``fx_*`` families behind one door (DJAI-576), so the engine needs one insert point for all of them.

An effect in a score::

    {"kind": "delay.dub", "at": 9, "beats": 8, "feedback": [[9, 0.3], [13, 0.8]], "level": -4, ...}

``at`` is the mix bar it starts, ``beats`` how long it hears the sound; what it holds rings on. Every other setting is a
number, or a move ``[[mix bar, value], ...]`` (held before the first point and after the last). Because ``beats`` is the
span, the delay time of the delays is written ``time`` (beats).

``check`` says in words what cannot be played, ``make`` gives the ``lean.daw`` insert, ``tail_beats`` how long it rings,
``manual`` the lines the DJ reads. A new family is one module and one line in ``FAMILIES``.
"""
from __future__ import annotations

from collections.abc import Callable

from ..daw.devices import Device
from . import fx_delay
from .song import BEATS

FAMILIES = {"delay": fx_delay}
SPAN_BEATS = (0.125, 256.0)
OWN = {"kind", "at", "beats", "why", "part"}
RENAMED = {"time": "beats", "to_time": "to_beats"}       # in a score -> in the family: ``beats`` is the span there


def kinds() -> list[str]:
    return [f"{family}.{kind}" for family, module in FAMILIES.items() for kind in module.KINDS]


def _split(item: dict):
    family, _, kind = str(item.get("kind", "")).partition(".")
    module = FAMILIES.get(family)
    if module is None or kind not in module.KINDS:
        raise ValueError(f"effect kinds are {', '.join(kinds())}")
    if stray := set(item) & set(RENAMED.values()) - OWN:
        raise ValueError(f"{', '.join(sorted(stray))}: write the delay time as time")
    return module, kind, {RENAMED.get(k, k): v for k, v in item.items() if k not in OWN}


def check(item: dict, first: float, last: float) -> list[str]:
    """What cannot be played, for an effect that has to lie in mix bars ``first`` to ``last``."""
    try:
        module, kind, given = _split(item)
        at, beats = float(item["at"]), float(item["beats"])
        module.settings(kind, given)
    except (KeyError, TypeError) as exc:
        return [f"an effect is {{\"kind\", \"at\": mix bar, \"beats\": how long, ...}}: {exc} is missing or wrong"]
    except ValueError as exc:
        return [str(exc)]
    if not SPAN_BEATS[0] <= beats <= SPAN_BEATS[1]:
        return [f"{item['kind']}: beats from {SPAN_BEATS[0]:g} to {SPAN_BEATS[1]:g}"]
    if at < first - 1e-6 or at + beats / BEATS > last + 1e-6:
        return [f"{item['kind']}: it lies outside mix bars {first:g} to {last:g}"]
    return []


def make(item: dict, frame_of: Callable[[float], int]) -> Device:
    """The insert. ``frame_of``: the frame of a mix bar in the arrangement it goes into."""
    module, kind, given = _split(item)
    moved = {k: [[frame_of(bar), v] for bar, v in value] if isinstance(value, list) else value for k, value in given.items()}
    start = frame_of(float(item["at"]))
    return module.build(kind, start, frame_of(float(item["at"]) + float(item["beats"]) / BEATS), moved)


def tail_beats(item: dict) -> float:
    module, kind, given = _split(item)
    return module.tail_beats(kind, given)


def manual() -> str:
    out = ['EFFECTS: "fx": [{"kind", "at": mix bar, "beats": how long, settings}] on a play ("part" for one part), a shot, a',
           'scratch or "master"; they act in the order written and ring on after they end. A setting may move: [[bar, value], ...].',
           'The delay time is "time", in beats.']
    for family, module in FAMILIES.items():
        for kind in module.KINDS:
            parts = []
            for name in module.names(kind):
                low, high, default = module.SETTINGS[name]
                shown = next((k for k, v in RENAMED.items() if v == name), name)
                parts.append(f"{shown} {low:g} to {high:g} ({default:g})")
            out.append(f"{family}.{kind}: {module.USE[kind]}; {', '.join(parts)}")
    return "\n".join(out)
