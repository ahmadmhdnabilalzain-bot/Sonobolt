"""The one place an effect plugs into the booth (DJAI-576). A module ``booth/fx_<family>.py`` calls ``register``; it is found
by its name, and the score, its checks, the engine and the DJ's manual know the effect from then on.

In a score, ``"fx": [{"kind": "delay.dub", "at": 9, "beats": 8, ...}]`` on a play (with ``"part"``: that part alone), a shot,
a scratch or ``"master"``: a chain, in the order written, after the colour effects. A parameter is a number, or where the
effect lets it move, ``[[mix bar, value, shape], ...]`` as a play's moves are.

``register(kind, make, params, words=..., tail_beats=...)``: ``make(fx)`` returns a ``lean.daw`` ``Device``. ``fx.start`` and
``fx.stop`` are frames of the render (``at`` and ``at + beats``), ``fx.lane(name)`` a ``Lane`` of the parameter,
``fx.value(name)`` its number, ``fx.frame(beats)`` the frame that many beats after ``at``. The device passes the sound
through before ``start``; if something rings on after ``stop`` its ``tail_silent`` says False until it has died.
"""
from __future__ import annotations

import importlib
import pkgutil
from dataclasses import dataclass, field
from pathlib import Path

from ..daw.automation import Lane
from .song import BEATS

MAX_FX, MAX_BEATS = 8, 64.0
CURVES = ("linear", "scurve", "slow", "fast", "hold")


@dataclass(frozen=True)
class Param:
    low: float
    high: float
    default: float
    movable: bool = True        # may be written as points over mix bars
    hz: bool = False            # a frequency: moves evenly in pitch


@dataclass(frozen=True)
class Effect:
    make: object
    params: dict
    words: str
    tail_beats: object = 0.0    # beats it rings after ``beats``: a number or a function of the item


@dataclass
class Fx:
    """What ``make`` is given. ``at_frame(bar)``: frame of a mix bar in this render; ``lane_of(points, hz)``: the engine's
    moves."""
    item: dict
    params: dict
    at_frame: object
    lane_of: object
    start: int = field(init=False)
    stop: int = field(init=False)

    def __post_init__(self):
        self.start, self.stop = self.frame(0), self.frame(float(self.item["beats"]))

    def frame(self, beats: float) -> int:
        return self.at_frame(float(self.item["at"]) + beats / BEATS)

    def value(self, name: str) -> float:
        return float(self.item.get(name, self.params[name].default))

    def lane(self, name: str) -> Lane:
        value = self.item.get(name, self.params[name].default)
        if isinstance(value, list):
            return self.lane_of(value, self.params[name].hz)
        return Lane.const(float(value), name)


_EFFECTS: dict[str, Effect] = {}
_found = False


def register(kind: str, make, params: dict | None = None, *, words: str, tail_beats=0.0) -> None:
    if kind in _EFFECTS:
        raise ValueError(f"the effect {kind} is registered twice")
    _EFFECTS[kind] = Effect(make, dict(params or {}), words, tail_beats)


def effects() -> dict[str, Effect]:
    """Every effect, by kind: the ``fx_*`` modules beside this one are read on the first call."""
    global _found
    if not _found:
        _found = True
        for m in pkgutil.iter_modules([str(Path(__file__).parent)]):
            if m.name.startswith("fx_") and m.name != "fx_registry":
                importlib.import_module(f"{__package__}.{m.name}")
    return _EFFECTS


def check(chain, lo_bar: float, hi_bar: float, *, parts: tuple = ()) -> list[str]:
    """What is wrong with an ``fx`` list that must lie in mix bars [lo_bar, hi_bar]; ``parts``: the part names it may name."""
    if not isinstance(chain, list) or len(chain) > MAX_FX:
        return [f"fx is a list of at most {MAX_FX}"]
    out = []
    for item in chain:
        if not isinstance(item, dict) or item.get("kind") not in effects():
            out.append(f"fx: kind is one of {', '.join(sorted(effects())) or '(none yet)'}")
            continue
        kind, known = item["kind"], effects()[item["kind"]].params
        keys = {"kind", "at", "beats", *known, *(("part",) if parts else ())}
        if set(item) - keys or not {"at", "beats"} <= set(item):
            out.append(f"fx {kind} takes {', '.join(sorted(keys))}")
            continue
        if "part" in item and item["part"] not in parts:
            out.append(f"fx {kind}: part is one of {', '.join(parts)}")
        try:
            at, beats = float(item["at"]), float(item["beats"])
            if not 0 < beats <= MAX_BEATS or not lo_bar - 1e-6 <= at <= hi_bar - beats / BEATS + 1e-6:
                out.append(f"fx {kind}: beats up to {MAX_BEATS:g}, within mix bars {lo_bar:g} to {hi_bar:g}")
            for name, p in known.items():
                if name not in item:
                    continue
                value = item[name]
                if isinstance(value, list):
                    if not p.movable:
                        out.append(f"fx {kind}: {name} does not move, give one number")
                        continue
                    if not value or any(len(pt) not in (2, 3) or (len(pt) == 3 and pt[2] not in CURVES) for pt in value) or any(
                            a[0] > b[0] for a, b in zip(value, value[1:])):
                        out.append(f"fx {kind}: {name} moves as [[bar, value, shape], ...] in order")
                        continue
                    numbers = [float(pt[1]) for pt in value]
                else:
                    numbers = [float(value)]
                if not all(p.low <= v <= p.high for v in numbers):
                    out.append(f"fx {kind}: {name} is from {p.low:g} to {p.high:g}")
        except (TypeError, ValueError) as exc:
            out.append(f"fx {kind}: {type(exc).__name__} {exc}")
    return out


def make(item: dict, at_frame, lane_of):
    """The ``Device`` of one item."""
    effect = effects()[item["kind"]]
    return effect.make(Fx(item, effect.params, at_frame, lane_of))


def tail_beats(item: dict) -> float:
    tail = effects()[item["kind"]].tail_beats
    return float(tail(item) if callable(tail) else tail)


def manual() -> str:
    """What the DJ reads about the effects."""
    if not effects():
        return ""
    lines = ['EFFECTS for "fx" (a play, a shot, a scratch or "master"): kind, what it is for; settings (low to high, usual)']
    for kind, e in sorted(effects().items()):
        settings = "; ".join(f"{n} {p.low:g} to {p.high:g}, {p.default:g}{', can move' if p.movable else ''}"
                             for n, p in e.params.items())
        lines.append(f"- {kind}: {e.words}" + (f" ({settings})" if settings else ""))
    return "\n".join(lines)
