"""The lyric reader as one step of preparing a booth song (DJAI-569, DJAI-572).

Runs on the song folder, so on our splitter's vocals after ``one_tempo``'s remake, and every time written is on the
folder's own grid. It writes ``structure.json`` and ``words.json`` only when a published text passed the gate on this
recording; otherwise what the preparation made before stays. Nothing here ever stops the preparation: a missing
model, a refused network or a song without words ends in one warning.

``DJAI_LYRICS_STRUCTURE=off`` switches the step off. A ``words.json`` somebody corrected or approved, written as
``{"approved": true, "words": [...]}`` (or ``"corrected": true``), is never overwritten.

Only titles and artist names are sent, to LRCLIB, behind ``DJAI_LYRICS_REF``. No lyric text is logged or put in a
warning.
"""
from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable
from pathlib import Path

import numpy as np

from .. import lyrics_ref
from . import find
from .folder import Hear, Text, analyse, language_of_text, load_folder, lookup, models, write

log = logging.getLogger("djai.lean.structure.prepare")

SWITCH = "DJAI_LYRICS_STRUCTURE"
_OFF = {"off", "0", "false", "no"}
_SURENESS = {"sure": 1.0, "likely": 0.8, "unsure": 0.4}      # words.json's "p": a grade, not a probability


def enabled() -> bool:
    return os.environ.get(SWITCH, "on").strip().lower() not in _OFF


def approved(folder: Path) -> bool:
    """Has a person corrected or approved this folder's words?"""
    try:
        data = json.loads((folder / "words.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and bool(data.get("approved") or data.get("corrected"))


def booth_words(record: dict) -> list[dict]:
    """The record's words as the booth reads them: ``{start, end, word, p}`` in time order."""
    out = [{"start": w["start_s"], "end": w["end_s"], "word": w["w"], "p": _SURENESS[line["certainty"]]}
           for s in record["sections"] for line in s["lines"] for w in line["words"]]
    return sorted(out, key=lambda w: w["start"])


def names_of(recording: Path) -> tuple[str, str]:
    """``(title, artist)`` from the tags, else from the file name."""
    tags = lyrics_ref.ffprobe_tags(recording)
    title, artist = tags.get("title", ""), tags.get("artist", "")
    if not title:
        title, named = find.from_file_name(recording)
        artist = artist or named
    return title, artist


def _listen() -> Hear:
    """The two models; the second is chosen by the text's script, else by the language heard."""
    def language(voice: np.ndarray) -> str:
        from ..lyrics import detect_language, load_model

        return detect_language(load_model("large-v3-turbo"), voice)

    by_script: list[str] = []
    hear = models(lambda voice: by_script[-1] if by_script else language(voice))

    def heard(voice: np.ndarray, text: str) -> list:
        by_script[:] = [code] if (code := language_of_text(text)) else []
        return hear(voice, text)

    return heard


def _camelot(folder: Path, record: dict) -> None:
    """Each section keeps the key ``deck.make`` found for the section starting on the same bar."""
    song = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    keys = {p.get("start_bar"): p.get("camelot") for p in song.get("sections") or [] if p.get("camelot")}
    for section in record["sections"]:
        if section["start_bar"] in keys:
            section["camelot"] = keys[section["start_bar"]]


def read_song(folder: str | Path, recording: str | Path, words: list[dict] | None, *, hear: Hear | None = None,
              ask: Callable[[str, str, float, str], list[Text]] = lookup) -> list[str]:
    """Reads the lyrics of a finished song folder. ``words``: the transcription of this folder's voice, if the
    preparation made one. Returns the warnings to keep with the song; [] when there is nothing to say."""
    folder = Path(folder)
    if not enabled():
        return []
    try:
        voice, grid, levels = load_folder(folder)
        title, artist = names_of(Path(recording))
        duration = len(voice) / 16000
        heard_text = " ".join(str(w.get("word", "")) for w in words or [])
        texts = ask(title, artist, duration, "")
        record = None
        listen = hear or _listen()
        transcribe = (lambda _: list(words)) if words else None
        if texts:
            record = analyse(voice, grid, levels, texts, listen, transcribe)
        if (record is None or record["song"] is None) and heard_text:       # no title led to it: the words pick
            again = ask(title, artist, duration, heard_text)
            if again and again != texts:
                record = analyse(voice, grid, levels, again, listen, transcribe)
        if record is None or record["song"] is None:
            return ["lyrics reader: no published text matched this recording; sections are from the heard words"]
        _camelot(folder, record)
        write(folder, record)
        if approved(folder):
            return ["lyrics reader: words.json was approved by a person and is kept"]
        (folder / "words.json").write_text(json.dumps(booth_words(record), ensure_ascii=False), encoding="utf-8")
        return []
    except Exception as exc:  # noqa: BLE001 - whatever goes wrong, the song is still prepared
        log.warning("lyrics reader failed (%s)", type(exc).__name__)          # no message: it could quote words
        return [f"lyrics reader did not run ({type(exc).__name__}); sections are from the heard words"]
