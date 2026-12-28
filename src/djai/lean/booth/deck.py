"""Puts a recording on a booth deck: the song folder ``song.load`` reads, made with the lean pipeline's own analysis
(DJAI-556). The song is remade to one exact whole-number tempo (``one_tempo``), its stems levelled to the mix first.

The folder holds ``song.json`` (no, bpm, beat0, bars, scale, key, sections with their own key, confidence), ``mix.npy`` and the four stems as
int16 (value x ``scale``) and ``sheet.json``, the numbers of the song sheet. No title or artist is written. The recording is
only read.

With ``sections``, the lyric reader (``structure.prepare``) then times a published text on the folder's voice and,
when one matches, replaces ``structure.json`` and ``words.json``; ``DJAI_LYRICS_STRUCTURE=off`` skips it.

A wrong grid is put right in one step: ``fix(folder, shift_beats=1)`` moves bar 1 one beat later, ``shift_ms=-12`` sets
a grid that sits late by 12 ms, ``tempo="half"`` or
``"double"`` recounts the beats. ``song.json`` and ``sheet.json`` are rewritten, the audio is not touched, and the opposite
fix puts it back. A score written against the old grid points at other places afterwards. Sections go to the nearest new bar.

Limits: the grid, key, sections and words are estimates; ``confidence`` says how the grid was found. A sample over 1.5 is
clipped and counted.
"""
from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path

import numpy as np

from .. import SAMPLE_RATE, groove_build
from ..setplan import estimate_key
from ..structure import prepare as lyrics_reader
from . import heard, notes, sections as section_file, sheet, song as deck_song
from .song import FILES

SCALE = 1.5 / 32767          # int16 with 3.5 dB of room over full scale: separated stems can exceed it
PLAYED_AS = (".flac", ".wav", ".mp3", ".m4a", ".ogg")
MIN_KEY_S = 10.0             # a section shorter than this gets no key of its own: too little to estimate from


def _int16(x: np.ndarray) -> tuple[np.ndarray, int]:
    v = np.asarray(x, np.float64) / SCALE
    over = int(np.count_nonzero(np.abs(v) > 32767))
    return np.clip(np.rint(v), -32767, 32767).astype(np.int16), over


def _level(mix: np.ndarray, whole: np.ndarray) -> float:
    """The one gain that puts the instrumental and the voice together at the recording's level (least squares)."""
    total = whole.mean(axis=1, dtype=np.float64)
    power = float(np.dot(total, total))
    return float(np.clip(np.dot(mix.mean(axis=1, dtype=np.float64), total) / power, 0.25, 4.0)) if power > 0 else 1.0


def read_files(recording: str | Path, stems_dir: str | Path, trace: list, warnings: list) -> tuple:
    """``(mix, measuring stems, the files to play)`` at the recording's level. ``stems_dir``: the splitter's folder, with
    ``instrumental`` and ``beat_bass`` files and the measuring stems beside them or under ``measuring/``."""
    parts = Path(stems_dir)
    files = groove_build.find_stems(parts / "measuring" if (parts / "measuring").is_dir() else parts)
    if files is None:
        raise ValueError("drums, bass, vocals and other (or melody) stems are needed, to read")
    played = {name: next((p for p in sorted(parts.glob(f"{name}.*")) if p.suffix.lower() in PLAYED_AS), None) for name in FILES}
    if missing := [name for name, path in played.items() if path is None]:
        raise ValueError(f"the files to play are needed beside the recording: {', '.join(missing)}")
    mix, stems = groove_build.load_audio(Path(recording), files)
    _, three = groove_build.load_audio(Path(recording), played)
    stems = groove_build.level_stems(mix, stems, trace, warnings)
    gain = _level(mix, three["instrumental"] + stems["vocals"])          # the splitter writes its files a little lower
    return mix, stems, {name: x * np.float32(gain) for name, x in three.items()}


def make(recording: str | Path, stems_dir: str | Path, out: str | Path, no: str, *, beats=None,
         sections: bool = True,
         mend: bool = True) -> Path:
    """``out / no``. ``beats``: ``(beats_s, downbeats_s)`` to skip the tracker; ``sections``: hear the words for them."""
    from .. import bar_mend
    from ..one_tempo import remake

    recording, folder = Path(recording), Path(out) / no
    trace, warnings = [], []
    mix, stems, three = read_files(recording, stems_dir, trace, warnings)
    times, downs = groove_build._track(recording, beats, trace, warnings)          # the builder's own tracking step
    if mend:      # beats given: no tracker model here, the check reads the parts alone
        track = None
        if beats is None:
            from ..grid import estimate_beats as track
        song = bar_mend.remake_mended(mix, stems, times, downs, SAMPLE_RATE, extra=three, track=track)
    else:
        song = remake(mix, stems, times, downs, SAMPLE_RATE, extra=three)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "song.json").unlink(missing_ok=True)                                 # written last: no half folder
    if sections:
        song.report.update(groove_build.tag_hints(recording, warnings))
        groove_build.section_map(song, recording, folder / "work", len(mix) / SAMPLE_RATE, trace, warnings)
        for copy in (folder / "work").glob("*.wav"):      # the words stay cached; the audio copies are a third of a GB a song
            copy.unlink()
    clipped = 0
    for name, audio in (("mix", song.mix), *song.stems.items()):
        data, over = _int16(audio)
        clipped += over
        np.save(folder / f"{name}.npy", data)
    found = estimate_key({k: song.stems[k] for k in ("bass", "other")}, song.rate)
    parts = [{"label": s["label"], "start_bar": int(s["start_bar"]), "end_bar": int(s["end_bar"]), "level": s.get("level")}
             for s in (song.report.get("song_map") or {}).get("sections") or []]
    for part in parts:                                  # a song may change key: each section's own, on bass and melody
        a, b = song.at(part["start_bar"]), song.at(part["end_bar"])
        if b - a >= MIN_KEY_S * song.rate:
            part["camelot"] = estimate_key({k: song.stems[k][a:b] for k in ("bass", "other")}, song.rate).get("camelot")
    record = {"no": no, "bpm": float(song.bpm), "beat0": int(song.beat0), "bars": int(song.bars), "scale": SCALE,
              "key": {k: found.get(k) for k in ("key", "camelot", "confidence")}, "sections": parts,
              "confidence": song.report.get("confidence"), "warnings": warnings + list(song.report.get("reasons") or []),
              "clipped_samples": clipped}
    if mend:
        record["bar_check"] = song.report["bar_check"]
    (folder / "song.json").write_text(json.dumps(record), encoding="utf-8")
    measured = sheet.measure(deck_song.load(folder))
    (folder / "sheet.json").write_text(json.dumps(measured), encoding="utf-8")
    try:
        notes.tags_from(folder, recording)               # title, artist, genre as the file gives them
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        logging.getLogger(__name__).warning("tags not read: %s", exc)
    (folder / section_file.NAME).unlink(missing_ok=True)                           # of the audio that was here before
    if getattr(song, "words", None) and not lyrics_reader.approved(folder):        # the transcription of this audio
        (folder / "words.json").write_text(json.dumps(song.words, default=float), encoding="utf-8")
    heard.heard(folder)          # now, while the song is being made, not when the DJ is waiting for his list
    if section_file.words_of(folder):
        section_file.build(folder, result=song.report.get("song_map"))
    if sections:                                      # published words timed on this audio, when a text matches it
        said = lyrics_reader.read_song(folder, recording, getattr(song, "words", None))
        if said:
            record["warnings"] += said
            (folder / "song.json").write_text(json.dumps(record), encoding="utf-8")
    return folder


BPM_LIMITS = (40.0, 220.0)      # a halved or doubled tempo outside this is a mistake, not a grid


def fix(folder: str | Path, shift_beats: int = 0, tempo: str | None = None, shift_ms: float = 0.0) -> dict:
    """Puts the grid of a song folder right; returns the new ``song.json``. See the module note."""
    folder = Path(folder)
    if type(shift_beats) is not int or not -16 <= shift_beats <= 16:
        raise ValueError("shift_beats is a whole number of beats from -16 to 16 (+ moves bar 1 later)")
    if tempo not in (None, "half", "double"):
        raise ValueError("tempo is half or double")
    if not -500 <= float(shift_ms) <= 500:
        raise ValueError("shift_ms is from -500 to 500 milliseconds (+ moves bar 1 later)")
    if not shift_beats and tempo is None and not shift_ms:
        raise ValueError("nothing to put right: give shift_beats, shift_ms, or tempo half or double")
    if not (folder / "song.json").is_file():
        raise ValueError(f"no song folder at {folder.name}: song.json is missing")
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    found = record.setdefault("found", {k: record[k] for k in ("bpm", "beat0", "sections")})     # sections are redone from these
    bpm = float(record["bpm"]) * {None: 1.0, "half": 0.5, "double": 2.0}[tempo]
    if not BPM_LIMITS[0] <= bpm <= BPM_LIMITS[1]:
        raise ValueError(f"{tempo} tempo would be {bpm:g} BPM; a grid lies between {BPM_LIMITS[0]:g} and {BPM_LIMITS[1]:g}")
    frames = len(np.load(folder / "mix.npy", mmap_mode="r"))
    beat = 60.0 * SAMPLE_RATE / bpm
    beat0 = record["beat0"] + shift_beats * 60.0 * SAMPLE_RATE / float(record["bpm"])      # beats as counted now
    beat0 += float(shift_ms) * SAMPLE_RATE / 1000
    while beat0 < -0.5:
        beat0 += 4 * beat                        # before the file starts: the same bar line one bar later
    bars = int((frames - beat0) // (4 * beat))
    if bars < 1:
        raise ValueError("that leaves no full bar in the song")

    def moved(index):      # a bar line counted on the found grid, to the nearest bar of the new one
        frame = found["beat0"] + index * 4 * 60.0 * SAMPLE_RATE / found["bpm"]
        return int(np.clip(round((frame - beat0) / (4 * beat)), 0, bars))

    parts = [{**s, "start_bar": moved(s["start_bar"]), "end_bar": moved(s["end_bar"])} for s in found["sections"]]
    record.update(bpm=bpm, beat0=max(0, int(round(beat0))), bars=bars,
                  sections=[s for s in parts if s["end_bar"] > s["start_bar"]])
    new = folder / "song.json.new"
    new.write_text(json.dumps(record), encoding="utf-8")
    new.replace(folder / "song.json")
    (folder / "sheet.json").write_text(json.dumps(sheet.measure(deck_song.load(folder))), encoding="utf-8")
    return record


def main(argv=None) -> None:
    """``python -m djai.lean.booth.deck RECORDING STEMS_DIR OUT NO``
    ``python -m djai.lean.booth.deck fix SONG_FOLDER [--shift-beats N] [--shift-ms N] [--tempo half|double]``"""
    import argparse
    import logging
    import sys

    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["fix"]:
        ap = argparse.ArgumentParser(prog="djai.lean.booth.deck fix")
        ap.add_argument("folder")
        ap.add_argument("--shift-beats", type=int, default=0, help="move bar 1 this many beats later (negative: earlier)")
        ap.add_argument("--tempo", choices=("half", "double"))
        ap.add_argument("--shift-ms", type=float, default=0.0, help="move bar 1 this many milliseconds later")
        a = ap.parse_args(argv[1:])
        try:
            d = fix(a.folder, a.shift_beats, a.tempo, a.shift_ms)
        except ValueError as exc:
            ap.error(str(exc))
        logging.getLogger(__name__).warning("grid put right: %g BPM, bar 1 at frame %d, %d bars", d["bpm"], d["beat0"], d["bars"])
        return

    ap = argparse.ArgumentParser(prog="djai.lean.booth.deck")
    for name in ("recording", "stems", "out", "no"):
        ap.add_argument(name)
    ap.add_argument("--no-sections", action="store_true", help="skip hearing the words for the section map")
    a = ap.parse_args(argv)
    logging.getLogger(__name__).warning("song folder written: %s",
                                        make(a.recording, a.stems, a.out, a.no, sections=not a.no_sections))


if __name__ == "__main__":
    main()
