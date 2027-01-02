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
import json
import math
import pkgutil
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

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

DROP_LEAD = "drop lead"     # the instrument that leads a drop
NARROW = 0.3                # a strip "width" this low or lower keeps a wide recording whole in mono


@dataclass(frozen=True)
class Limit:
    why: str                # what was measured
    narrow: bool = False    # the job is open to it where its track is narrowed to ``NARROW``


# The jobs a sound's own measurements rule out. Read at a hook's pitch (MIDI 62 and 70, velocity 0.85): the share of the
# power over 1 kHz or 2.5 kHz, and the level lost when left and right are added. Where the line is drawn is our choice;
# tests hold the numbers, and nobody has heard any of it.
def _dull(why: str) -> dict:
    return {DROP_LEAD: Limit(why)}


def _wide(db: float) -> dict:
    return {DROP_LEAD: Limit(f"it loses {db:g} dB of its level in mono", narrow=True)}


NOT_FOR = {
    "rack.deep_chord": _dull("dull: under 1 % of its power is over 1 kHz"),
    "epiano.rhodes": _dull("dull: under 1 % of its power is over 1 kHz"),
    "bell.dark": _dull("dull: under 1 % of its power is over 1 kHz"),
    "pad.dark": _dull("dull: under 1 % of its power is over 1 kHz"),
    "rack.pluck_wood_soft": _dull("soft: about 1 % of its power is over 2.5 kHz"),
    "synth.pluck_wood": _dull("soft: about 1 % of its power is over 2.5 kHz"),
    "piano.house": _wide(6.7), "fiddle.erhu": _wide(5.3), "fiddle.erhu_short": _wide(4.8), "strings.pizz": _wide(4.2),
    "mallet.marimba": _wide(4.1), "rack.marimba_glass": _wide(4.0), "zither.prime": _wide(3.8),
}

# The sounds that are struck or plucked and die by themselves; every other one is held, bowed or blown, and stops with the key.
STRUCK = frozenset((
    "piano.house", "piano.grand", "epiano.rhodes", "epiano.wurli", "epiano.fm", "keys.grand", "keys.house_piano", "keys.felt",
    "keys.tine", "keys.lofi", "keys.reed", "keys.epiano", "keys.piano", "keys.clav", "guitar.nylon", "guitar.steel",
    "guitar.electric", "guitar.muted", "string.guitar", "strings.pizz", "zither.qanun", "zither.tranh", "zither.prime",
    "lute.sitar", "lute.sitar_slide", "latin.tres", "mallet.balafon", "mallet.balafon_muted", "mallet.kalimba",
    "mallet.made_kalimba", "mallet.made_marimba", "mallet.marimba", "mallet.vibes", "bell.fm", "bell.dark",
    "pluck.pop", "pluck.deep", "pluck.festival", "pluck.sharp_string", "lead.pluck", "synth.pluck_bright",
    "synth.pluck_metal", "synth.pluck_wood", "rack.pluck_bright_spark", "rack.pluck_wood_soft", "rack.wide_pluck",
    "rack.marimba_glass", "rack.air_piano", "bass.finger", "bass.upright", "bass.pluck", "bass.latin_pluck"))


LEAD_MONO_DB = 1.0          # the most a sound that leads may lose in mono in any third octave
MONO_TABLE = Path(__file__).with_name("sound_mono.json")       # written by ``mono_loss``


@lru_cache(maxsize=1)
def mono_table() -> dict[str, float]:
    return json.loads(MONO_TABLE.read_text(encoding="utf-8")) if MONO_TABLE.exists() else {}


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
    needs: str = ""             # "surge": it plays on Surge XT, which a machine may not have
    not_for: dict[str, Limit] = field(default_factory=dict)      # {job: why not}; filled from ``NOT_FOR``
    mono_db: float | None = None    # dB lost in mono in its worst third octave (``mono_loss``); None: not measured
    struck: bool = False        # struck or plucked: it may still be heard over the notes after it; filled from ``STRUCK``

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
    if sound.name in NOT_FOR:
        sound = replace(sound, not_for=NOT_FOR[sound.name])
    if sound.name in mono_table():
        sound = replace(sound, mono_db=mono_table()[sound.name])
    if sound.name in STRUCK:
        sound = replace(sound, struck=True)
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


# older made sounds that measure weaker than a newer one (narrower, and further from a remix's tone): where the newer one can
# play, they are in no default and not in the producer's list
OLDER = {"lead.supersaw": "lead.club", "lead.pluck": "pluck.pop", "pluck.festival": "pluck.pop", "pluck.deep": "pluck.pop",
         "chords.supersaw": "chords.wide"}


def current(name: str) -> str:
    """``name``, or the newer sound that takes its place on this machine."""
    new = sounds().get(OLDER.get(name, ""))
    return new.name if new is not None and new.ready() else name


def without_surge() -> list[str]:
    """The sounds this machine lacks because Surge XT is not installed, by name: never a thing to pass over in silence."""
    return sorted(s.name for s in sounds().values() if s.needs == "surge" and not s.ready())


def unfit(sound: Sound, job: str, strip: list | None = None) -> str:
    """Why ``sound`` may not have ``job`` on a track with this ``strip``; "" where it may. The sound list and the score's
    check both ask here, so that neither offers what the other refuses."""
    limit = sound.not_for.get(job)
    if limit is None:
        return ""
    if not limit.narrow:
        return limit.why
    if any(d.get("kind") == "width" and d.get("width", 1.0) <= NARROW for d in strip or []):
        return ""
    width = min(NARROW, width_to_lead(sound) or NARROW)
    return f"{limit.why} unless its \"strip\" holds {{\"kind\": \"width\", \"width\": {width:g}}}"


def width_to_lead(sound: Sound) -> float | None:
    """The strip "width" that keeps ``sound`` within ``LEAD_MONO_DB`` in mono where it leads; None where it already is, or
    was not measured. For the mixer: ``{"kind": "width", "width": w}``."""
    if sound.mono_db is None or sound.mono_db <= LEAD_MONO_DB:
        return None
    side_over_mid = 10 ** (sound.mono_db / 10) - 1
    return math.floor(100 * math.sqrt((10 ** (LEAD_MONO_DB / 10) - 1) / side_over_mid)) / 100


def manual(everything: bool = False) -> str:
    """The ready sounds as the producer reads them, by family; ``everything``: the older ones too, which the list leaves out."""
    rows = [f"- {s.name} ({s.kind}, {s.role}" + (f", MIDI {s.low:g} to {s.high:g}" if s.kind == "notes" else "") + f"): {s.words}"
            + "".join(f" [{k} {p.low:g} to {p.high:g}, usually {p.default:g}{': ' + p.words if p.words else ''}]" for k, p in s.params.items())
            + "".join(f" [not a {job}: {unfit(s, job)}]" for job in s.not_for)
            + (f" [loses {s.mono_db:g} dB in mono: where it leads, give its strip width {width_to_lead(s):g}]" if width_to_lead(s) else "")
            for s in sorted(sounds().values(), key=lambda s: s.name) if s.ready() and (everything or current(s.name) == s.name)]
    if missing := without_surge():
        rows.append(f"WARNING: SURGE XT IS NOT INSTALLED ON THIS MACHINE. Missing: {', '.join(missing)}. Older sounds stand in their "
                    "places and the remix sounds cheaper than it should: say so in the score's \"why\". Install: bash "
                    "tools/ops/setup_surge.sh")
    return "THE SOUNDS\n" + ("\n".join(rows) if rows else "none is ready")
