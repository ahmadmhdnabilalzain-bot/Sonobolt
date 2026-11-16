"""hear: the engine's ears for an agent (DJAI-298).

Pure functions (each in its own module: ``describe.describe``, ``timeline.timeline`` ...) that take audio (a path or an array plus its sample rate) and return JSON-ready dicts with numbers,
their methods and limits, and a short plain-English ``summary``:

* ``describe(audio)``   what is this: tempo, key, loudness, spectrum, sound classes, vocals, genre, energy, events
* ``timeline(audio)``   per bar or per N seconds: what plays, level, energy, drops, breaks, vocals in and out
* ``compare(audio, refs)``  how it differs from reference recordings, in words
* ``realness(audio)``   heuristic: does it read as recorded or as made in code
* ``find(text, clips)`` which clip matches a text description (AudioSet vocabulary; embedding backend pluggable)
* ``perceive(audio)``   learned ears (Audiobox Aesthetics, Cnn14) per window; heuristic scores (docs/hear/PERCEPTION.md)
* ``taste.judge(audio, joins=...)``  how far from the reference DJs' level, per clip and per join, with reasons
* ``stems.judge_stems(mix, stems)``  audible bleed, artefacts and usability of separated stems

Audio never leaves the machine: no function here opens a network connection. Models are local and manifest-checked;
without them the fields that need them are omitted and named under ``unavailable``.
``hear.api.handle(op, params)`` is the single entry the planned authenticated endpoint will call (docs/hear/README.md).
"""
from __future__ import annotations

import importlib

__all__ = ["handle"]


def __getattr__(name: str):
    # The listening functions live in the submodule of the same name (``hear.describe.describe``): a package attribute
    # with the module's name would be ambiguous, so only the single entry point is exported here.
    if name == "handle":
        return importlib.import_module(".api", __name__).handle
    raise AttributeError(name)
