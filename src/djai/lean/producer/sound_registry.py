"""The one place an instrument plugs into the producer's studio (DJAI-683). A module ``producer/sounds_<family>.py`` calls
``register``; it is found by its name, and the score, its checks, the renderer and the producer's manual know the sound then.

Two kinds. ``drum``: a single hit, asked for by pattern. ``notes``: an instrument that plays pitches.

``make(events, rate, values) -> (frames, 2) float32``: the whole part at once, frame 0 being time 0 of the events, as long as
its last tail needs. The same events, rate and values give the same samples every time. ``values`` holds every parameter of
the sound, a number each. A drum reads ``start`` and ``velocity`` of an event and ignores ``length`` and ``pitch``; repeated
hits differ a little (``Event.nth`` seeds it), as a player's do.

Nothing here opens the network. A sound whose files are missing is ``ready() -> False``: the manual leaves it out and a score
that names it is refused, so that a remix never comes out with a silent part.
"""
from __future__ import annotations

import importlib
import pkgutil
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

import numpy as np

KINDS = ("drum", "notes")


@dataclass(frozen=True)
class Event:
    start: float                # seconds from the start of the part
    length: float               # seconds the key is held
    pitch: float                # MIDI number, fractions allowed: 64.5 is a quarter tone over E4. 0 for a drum
    velocity: float             # 0 to 1
    nth: int = 0                # how many events of this part came before: seeds small differences


@dataclass(frozen=True)
class Param:
    low: float
    high: float
    default: float
    words: str = ""


@dataclass(frozen=True)
class Sound:
    name: str                   # "family.name", as "kick.punch" or "lead.supersaw"
    kind: str                   # one of KINDS
    role: str                   # one of score.ROLES: what the automatic balance takes it for
    words: str                  # how it sounds and what it is good for, in one line for the producer
    make: Callable[[Sequence[Event], int, dict], np.ndarray]
    licence: str                # "own synth", or the pack and its licence
    low: float = 0.0            # lowest and highest pitch it sounds good at (MIDI); notes only
    high: float = 127.0
    params: dict[str, Param] = field(default_factory=dict)
    ready: Callable[[], bool] = lambda: True

    def values(self, given: dict | None = None) -> dict:
        return {k: float((given or {}).get(k, p.default)) for k, p in self.params.items()}


_SOUNDS: dict[str, Sound] = {}
_FILE: dict[str, str] = {}                  # the ``sounds_*`` file each sound came in with
_found = False


def register(sound: Sound) -> Sound:
    if sound.name in _SOUNDS:
        raise ValueError(f"the sound {sound.name} is registered twice")
    if sound.kind not in KINDS or "." not in sound.name or not sound.licence:
        raise ValueError(f"the sound {sound.name} needs a kind, a family and a licence")
    _SOUNDS[sound.name] = sound
    frame = sys._getframe(1)
    while frame and not (frame.f_code.co_name == "<module>" and frame.f_globals.get("__name__", "").startswith(f"{__package__}.sounds_")):
        frame = frame.f_back
    if frame:
        _FILE[sound.name] = frame.f_globals["__name__"]
    return sound


def sounds() -> dict[str, Sound]:
    """Every sound by name, ready or not: the ``sounds_*`` modules beside this one are read on the first call. One that does
    not load raises ``RuntimeError`` with its name, on this call and on every later one: never half a registry."""
    global _found
    if not _found:
        for m in pkgutil.iter_modules(importlib.import_module(__package__).__path__):
            if m.name.startswith("sounds_"):
                _load(f"{__package__}.{m.name}")
        _found = True
    return _SOUNDS


def _load(module: str) -> None:
    try:
        importlib.import_module(module)
    except Exception as exc:
        # what it registered before it failed goes again, so that the next try meets the same fault and not "registered twice"
        for name in [n for n, file in _FILE.items() if file not in sys.modules]:
            _SOUNDS.pop(name, None)
            del _FILE[name]
        raise RuntimeError(f"the sound file {module.rsplit('.', 1)[-1]} does not load: {type(exc).__name__}: {exc}") from exc


def manual() -> str:
    """All ready sounds as the producer reads them, by family."""
    rows = [f"- {s.name} ({s.kind}, {s.role}" + (f", MIDI {s.low:g} to {s.high:g}" if s.kind == "notes" else "") + f"): {s.words}"
            + "".join(f" [{k} {p.low:g} to {p.high:g}, usually {p.default:g}{': ' + p.words if p.words else ''}]" for k, p in s.params.items())
            for s in sorted(sounds().values(), key=lambda s: s.name) if s.ready()]
    return "THE SOUNDS\n" + ("\n".join(rows) if rows else "none is ready")
