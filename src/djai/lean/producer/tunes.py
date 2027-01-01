"""The song's tunes as notes (DJAI-683). First version: only the tuning; the reading of the tunes follows."""
from __future__ import annotations

VERSION = 0


class Tune(dict):
    """A read tune; every key is also an attribute."""

    def __getattr__(self, name: str):
        try:
            return self[name.rstrip("_")]
        except KeyError as exc:
            raise AttributeError(name) from exc


def read(song, sections: list, words: list, tuning: float) -> dict:
    return {"tunes": {}, "cents": int(tuning), "range": []}


def said(tunes: dict) -> list[str]:
    return []
