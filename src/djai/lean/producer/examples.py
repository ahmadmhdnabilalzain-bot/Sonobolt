"""One finished remix score a style, ``examples/<style>.json``: what the producer is shown of how a score looks, and the
renderer's integration test (DJAI-685). All are written for the same made-up song, ``SONG``; none has been heard.

``names()``, ``example(style) -> dict`` and ``text(style) -> str``. The sounds they name are the studio's; a test checks each
against ``score.check`` with stand-ins and against its style's own rules.
"""
from __future__ import annotations

import json
from pathlib import Path

FOLDER = Path(__file__).parent / "examples"
SONG = {"bars": 80, "parts": ["voice", "music", "melody"], "tunes": ["hook", "riff"]}      # as score.check takes a song
_HEAD = ("AN EXAMPLE of a finished score in the style \"{style}\", written for a made-up song of {bars} bars (parts {parts}; tunes {tunes}). "
         "It shows the form and the habits of a finished remix. Its bars, chords and choices are not your song's: do not copy them.")


def names() -> list[str]:
    return sorted(p.stem for p in FOLDER.glob("*.json"))


def _read(style: str) -> str:
    if style not in names():
        raise ValueError(f"there is no example for {style!r}: {', '.join(names()) or 'none'}")
    return (FOLDER / f"{style}.json").read_text(encoding="utf-8")


def example(style: str) -> dict:
    """The score, a fresh copy each time."""
    return json.loads(_read(style))


def text(style: str) -> str:
    """The same score as the producer's brief shows it."""
    head = _HEAD.format(style=style, bars=SONG["bars"], parts=", ".join(SONG["parts"]), tunes=", ".join(SONG["tunes"]))
    return f"{head}\n{_read(style).strip()}"
