"""The one door to the free synthesizer Surge XT (GPL-3): every sound that plays on it comes through here, and nothing else
imports ``surgepy``. No Surge code, patch or wavetable is in this repository: a patch is named by its path among the ones the
install step puts in ``DJAI_SURGE_DIR`` (``tools/ops/setup_surge.sh``), and what we change in it is our own values.

    ready()                                              # False when Surge is not installed: leave its sounds out
    patches("Pluck")                                     # names such as "patches_factory/Plucks/....fxp"
    parameters(patch)                                    # every parameter: {name: (value, lowest, highest, as shown)}
    play(events, rate, patch, {name: value}, bpm=128, glide=0.0, seed=0) -> (frames, 2) float32

``events`` are the registry's ``Event``s: any pitch between the semitones (played by a per-note bend, within 0.6 cents), velocity
as the patch answers it. Frame 0 is time 0 of the events; the end is where the patch has died away. ``bpm`` times what the patch
ties to the tempo. ``glide`` (seconds) makes it one voice that slides where a note begins before the one before has ended.
The same arguments give the same samples: every render runs in a copy of this process (``fork``) that has never played a
note, because parts of the synthesizer keep their own random state between instances. So it needs Linux.

Limits: notes start and end on a grid of 32 frames (0.7 ms). One patch's own level is what it is: a builder or the renderer
sets the level. With a fraction of a semitone in the part the synthesizer runs in its per-note mode (MPE), where a patch that
listens to aftertouch or slide hears none. Nobody has heard what comes out.
"""
from __future__ import annotations

import ctypes
import math
import os
import pickle
import sys
import traceback
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path

import numpy as np

from .sound_registry import Event

ENV = "DJAI_SURGE_DIR"
BEND_RANGE = 48                 # semitones a per-note bend reaches: one step of 8192 is 0.6 cents
SILENT = 1e-4                   # -80 dB: below this a tail has died
MOST_TAIL = 10.0                # seconds rendered after the last note, at most
PREROLL = 64                    # blocks run before time 0, while the patch and its effects settle in
M_PERTURB = -6                 # glibc's mallopt: new memory is filled with the complement of the value given
POLY, ONE_VOICE = 0, 2          # Surge's play modes: 2 is "mono, single trigger": a slide, not a new strike


def home() -> Path:
    return Path(os.environ.get(ENV) or Path.home() / ".cache" / "djai" / "surge")


def data() -> Path:
    return home() / "data"


@lru_cache(maxsize=None)
def _load(folder: str):
    """``surgepy`` from ``folder``, or None: missing, built for another Python, or built without our changes."""
    if not list(Path(folder).glob("surgepy*.so")) or not (Path(folder) / "data").is_dir():
        return None
    os.environ["SURGE_DATA_HOME"] = str(Path(folder) / "data")
    sys.path.insert(0, folder)
    try:
        import surgepy
    except ImportError:
        return None
    finally:
        sys.path.remove(folder)
    return surgepy


def ready() -> bool:
    module = _load(str(home())) if hasattr(os, "fork") else None
    return module is not None and any(hasattr(getattr(module, n), "restart") for n in dir(module))


def _apart(do):
    """``do()`` in a forked copy of this process, which never makes a synthesizer itself: its result, or its error."""
    read, write = os.pipe()
    child = os.fork()
    if child == 0:
        try:
            os.close(read)
            # Surge reads some memory before it writes it: every new block is zeroed, so that it reads the same each time
            ctypes.CDLL(None).mallopt(M_PERTURB, 0xFF)
            try:
                said = pickle.dumps((True, do()), protocol=5)
            except BaseException as exc:          # it goes back to the caller, whatever it is
                exc.add_note(traceback.format_exc())
                said = pickle.dumps((False, exc), protocol=5)
            with os.fdopen(write, "wb") as pipe:
                pipe.write(said)
        finally:
            os._exit(0)
    os.close(write)
    with os.fdopen(read, "rb") as pipe:
        said = pipe.read()
    status = os.waitpid(child, 0)[1]
    if not said:
        raise RuntimeError(f"the synthesizer stopped without an answer (status {status})")
    ok, value = pickle.loads(said)
    if not ok:
        raise value
    return value


def patches(contains: str = "") -> list[str]:
    """Every installed patch whose name holds ``contains`` (case ignored), as ``play`` takes it."""
    found = (p.relative_to(data()).as_posix() for folder in ("patches_factory", "patches_3rdparty") for p in (data() / folder).rglob("*.fxp"))
    return sorted(n for n in found if contains.lower() in n.lower())


def _open(patch: str | None, rate: int):
    if not ready():
        raise RuntimeError(f"Surge XT is not installed in {home()}: run tools/ops/setup_surge.sh")
    synth = _load(str(home())).createSurge(rate)
    if patch is not None:
        path = (data() / patch).resolve()
        if data().resolve() not in path.parents or not path.is_file():
            raise ValueError(f"there is no patch {patch!r}")
        synth.loadPatch(str(path))
    return synth


def _named(synth) -> dict:
    """``{parameter name: its handle}`` out of the synthesizer's nested table."""
    out, left = {}, [synth.getPatch()]
    while left:
        item = left.pop()
        if isinstance(item, dict):
            left += item.values()
        elif isinstance(item, (list, tuple)):
            left += item
        elif hasattr(item, "getId"):
            out[synth.getParameterName(item.getId())] = item
    return out


def parameters(patch: str | None, rate: int = 44100) -> dict:
    def read():
        synth = _open(patch, rate)
        return {name: (synth.getParamVal(p), synth.getParamMin(p), synth.getParamMax(p), synth.getParamDisplay(p))
                for name, p in sorted(_named(synth).items())}

    if not ready():
        _open(patch, rate)          # says what is missing
    return _apart(read)


# ---- when each key goes down and up ------------------------------------------------------------------------------------

def schedule(events: Sequence[Event], rate: int, block: int, glide: float = 0.0) -> tuple[list, dict]:
    """``(actions, bends)``: actions ``(block, 0 release or 1 strike, channel, key, velocity, slides)`` in order, and the bend of
    each channel in Surge's units. ``slides``: with a ``glide``, the strike begins before the note before it has ended. All whole semitones play on channel 0; otherwise each distinct fraction has a channel of its own
    (1 to 15), so that many notes a quarter tone off share one."""
    notes = []
    for e in sorted(events, key=lambda e: (e.start, e.pitch, e.nth)):
        key = int(math.floor(e.pitch + 0.5))
        bend = int(round((e.pitch - key) / BEND_RANGE * 8192))
        on = max(int(round(e.start * rate / block)), 0)
        off = max(int(round((e.start + e.length) * rate / block)), on + 1)
        notes.append([on, off, key, bend, int(min(max(round(e.velocity * 127), 1), 127))])
    fractions = sorted({n[3] for n in notes})
    if len(fractions) > 15:
        raise ValueError("more than 15 different fractions of a semitone in one part")
    channel = {b: i + 1 for i, b in enumerate(fractions)} if any(fractions) else {0: 0}
    if glide > 0:          # one voice: a note that only touches the one before must not slide, so that one is let go first
        for i, n in enumerate(notes):
            for m in notes[i + 1:]:
                if m[0] > n[0]:
                    if n[1] == m[0]:
                        n[1] = max(m[0] - 1, n[0] + 1)
                    break
    last: dict = {}
    for n in notes:          # the same key struck again on a channel: let it go first, or the release would take both
        before = last.get((channel[n[3]], n[2]))
        if before and before[1] >= n[0]:
            before[1] = max(n[0] - 1, before[0] + 1) if before[1] > before[0] + 1 else before[1]
        last[(channel[n[3]], n[2])] = n
    slides = [glide > 0 and i > 0 and notes[i - 1][0] < n[0] < notes[i - 1][1] for i, n in enumerate(notes)]
    actions = [(on, 1, channel[bend], key, vel, slide) for (on, off, key, bend, vel), slide in zip(notes, slides)]
    actions += [(off, 0, channel[bend], key, 0, False) for on, off, key, bend, vel in notes]
    return sorted(actions), {c: b for b, c in channel.items()}


# ---- playing -------------------------------------------------------------------------------------------------------------

def play(events: Sequence[Event], rate: int, patch: str | None, values: dict | None = None, *, bpm: float = 120.0,
         glide: float = 0.0, seed: int = 0) -> np.ndarray:
    """``patch`` (None: Surge's plain starting sound) with ``values`` (``{parameter name: value}`` in Surge's own units)."""
    if not events:
        return np.zeros((0, 2), np.float32)
    if not ready():
        _open(patch, rate)          # says what is missing
    return _apart(lambda: _render(list(events), rate, patch, values, bpm, glide, seed))


def _render(events, rate, patch, values, bpm, glide, seed) -> np.ndarray:
    synth = _open(patch, rate)
    names = _named(synth)
    if wrong := sorted(set(values or {}) - set(names)):
        raise ValueError(f"no parameter {', '.join(map(repr, wrong))}: see parameters({patch!r})")
    for name, value in (values or {}).items():
        synth.setParamVal(names[name], float(value))
    if glide > 0:
        for scene in ("A", "B"):
            synth.setParamVal(names[f"{scene} Play Mode"], ONE_VOICE)
    sliding = None
    block = synth.getBlockSize()
    actions, bends = schedule(events, rate, block, glide)
    if any(bends.values()):
        synth.mpeEnabled = True
        for controller, value in ((101, 0), (100, 0), (6, BEND_RANGE)):          # the bend range, said the MPE way
            synth.channelController(1, controller, value)
    for _ in range(PREROLL):
        synth.process()
    synth.restart(seed & 0xFFFFFFFF, float(bpm))
    for channel, bend in bends.items():
        if bend or channel:
            synth.pitchBend(channel, bend)
    chunk = int(0.25 * rate) // block
    most = actions[-1][0] + int(MOST_TAIL * rate) // block + chunk
    out = synth.createMultiBlock(most)
    at = 0

    def run(to: int) -> None:
        nonlocal at
        if to > at:
            synth.processMultiBlock(out, at, to - at)
            at = to

    for when, strike, channel, key, velocity, slides in actions:
        run(when)
        if strike and glide > 0 and slides != sliding:          # Surge would slide from any earlier key: only into an overlap
            sliding = slides
            for scene in ("A", "B"):
                portamento = names[f"{scene} Portamento"]
                synth.setParamVal(portamento, math.log2(glide) if slides else synth.getParamMin(portamento))
        if strike:
            synth.playNote(channel, key, velocity, 0)
        else:
            synth.releaseNote(channel, key, 0)
    quiet = 0
    while at < most and quiet < 2:          # until half a second of nothing
        start = at
        run(min(at + chunk, most))
        quiet = quiet + 1 if np.abs(out[:, start * block:at * block]).max() < SILENT else 0
    y = np.array(out[:, :at * block].T, np.float32)
    loud = np.flatnonzero(np.abs(y).max(axis=1) >= SILENT)
    end = min((loud[-1] if len(loud) else 0) + int(0.005 * rate), len(y))
    y = y[:max(end, actions[-1][0] * block + 1)]
    k = min(int(0.005 * rate), len(y))
    y[-k:] *= np.linspace(1.0, 0.0, k, dtype=np.float32)[:, None]
    return y
