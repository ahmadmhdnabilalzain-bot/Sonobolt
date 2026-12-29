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
from . import dj_names, find
from .acoustic import RATE
from .borders import finder, from_music
from .folder import (Hear, Text, analyse, bar_levels, folder_borders, language_of_text, load_folder, lookup, models,
                     write)
from .parts import BarGrid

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
        music, namer = folder_borders(folder), dj_names.of_folder(folder)
        if texts:
            record = analyse(voice, grid, levels, texts, listen, transcribe, borders=music, namer=namer)
        if (record is None or record["song"] is None) and heard_text:       # no title led to it: the words pick
            again = ask(title, artist, duration, heard_text)
            if again and again != texts:
                record = analyse(voice, grid, levels, again, listen, transcribe, borders=music, namer=namer)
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


# ---------------------------------------------------------------- a customer's song (web app)
_EDIT_LABELS = {"instrumental": "inst"}       # djedit's name for it


SUNG_LINES = "sung_lines.json"


def edit_record(record: dict, bars: list[float]) -> dict:
    """The reader's record as ``djedit`` reads ``structure.json``: bars counted on the analysis's own bar lines."""
    sections = [{"label": _EDIT_LABELS.get(x["label"], x["label"]), "index": x["number"] - 1,
                 "start_bar": x["start_bar"], "end_bar": min(x["end_bar"], len(bars) - 1),
                 "start_s": float(bars[x["start_bar"]]), "first_word_s": x["first_word_s"],
                 "confidence": {"sure": 0.9, "likely": 0.6, "unsure": 0.3}[x["certainty"]]}
                for x in record["sections"] if x["start_bar"] < len(bars) - 1]
    choruses = [x for x in sections if x["label"] == "chorus"]
    verse = next((x for x in sections if x["label"] == "verse"), None)
    return {"version": 1, "method": "lyrics_aligned", "source": "published text timed on this recording",
            "sections": sections, "verse1": verse, "choruses": choruses, "warnings": list(record["warnings"]),
            **({"dj": record["dj"]} if "dj" in record else {})}


def _stems(track_dir: Path, analysis: dict) -> dict[str, Path]:
    out = {}
    for name, value in ((analysis.get("stems") or {}).get("paths") or {}).items():
        path = Path(value)
        for place in ([path] if path.is_absolute() else [track_dir.parent.parent / path, track_dir / path]):
            if place.is_file():
                out[name] = place
                break
    return out


def read_track(track_dir: str | Path, accept: Callable[[dict], object], *, hear: Hear | None = None,
               ask: Callable[[str, str, float, str], list[Text]] = lookup) -> list[str]:
    """The same step where a customer's song is prepared: after ``structure.run_track``, on the splitter's vocals and
    the analysis's bar lines. ``structure.json`` is replaced only when a published text matched and ``accept`` (the
    mix planner) takes the result without raising; otherwise it stays as it was. Returns warnings; never raises."""
    track_dir = Path(track_dir)
    if not enabled():
        return []
    try:
        import librosa          # deferred: slow to import
        import soundfile as sf

        analysis = json.loads((track_dir / "analysis.json").read_text(encoding="utf-8"))
        bars = [float(x) for x in analysis["grid"]["bars"]]
        stems = _stems(track_dir, analysis)
        if "vocals" not in stems:
            return ["lyrics reader: no vocal stem"]
        voice = librosa.load(str(stems["vocals"]), sr=RATE, mono=True)[0]
        grid = BarGrid(tuple(bars))
        levels = []
        for name in ("drums", "bass", "other"):
            if name in stems:
                audio, rate = sf.read(str(stems[name]), dtype="float32", always_2d=True)
                levels.append(bar_levels(audio, 1.0, rate, grid))
        meta = lyrics_ref.track_meta(track_dir)
        asr = track_dir / "asr.json"
        words = json.loads(asr.read_text(encoding="utf-8")).get("words") if asr.is_file() else None
        transcribe = (lambda _: list(words)) if words else None
        title, artist, duration = meta.get("title", ""), meta.get("artist", ""), len(voice) / RATE
        record, listen = None, hear or _listen()
        music = namer = None
        source = meta.get("path")
        if from_music() and source and len(stems) == 4:
            audio = {n: librosa.load(str(p), sr=RATE, mono=True)[0] for n, p in stems.items()}
            music = finder(librosa.load(source, sr=RATE, mono=True)[0], RATE, audio, bars)
            namer = dj_names.from_env(audio, RATE)
        texts = ask(title, artist, duration, "")
        if texts:
            record = analyse(voice, grid, levels, texts, listen, transcribe, borders=music, namer=namer)
        if (record is None or record["song"] is None) and words:
            again = ask(title, artist, duration, " ".join(str(w.get("word", "")) for w in words))
            if again and again != texts:
                record = analyse(voice, grid, levels, again, listen, transcribe, borders=music, namer=namer)
        if record is None or record["song"] is None:
            return ["lyrics reader: no published text matched this recording"]
        new = edit_record(record, bars)
        accept(new)
        (track_dir / "structure.json").write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
        # every line with its place and certainty, for a clean version (``clean_song``); lyric text, so it goes with the song's working files
        lines = [line for x in record["sections"] for line in x["lines"]]
        (track_dir / SUNG_LINES).write_text(json.dumps(lines, ensure_ascii=False), encoding="utf-8")
        return []
    except Exception as exc:  # noqa: BLE001 - the job goes on with what it had
        log.warning("lyrics reader failed (%s)", type(exc).__name__)
        return [f"lyrics reader did not replace the sections ({type(exc).__name__})"]
