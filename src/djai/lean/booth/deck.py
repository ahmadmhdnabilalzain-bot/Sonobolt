"""Puts a recording on a booth deck: the song folder ``song.load`` reads, made with the lean pipeline's own analysis
(DJAI-556). The song is remade to one exact whole-number tempo (``one_tempo``), its stems levelled to the mix first.

The folder holds ``song.json`` (no, bpm, beat0, bars, scale, key, sections with their own key, confidence), ``mix.npy`` and the four stems as
int16 (value x ``scale``) and ``sheet.json``, the numbers of the song sheet. No title or artist is written. The recording is
only read.

With ``sections``, the lyric reader (``structure.prepare``) then times a published text on the folder's voice and,
when one matches, replaces ``structure.json`` and ``words.json``; ``DJAI_LYRICS_STRUCTURE=off`` skips it.

A wrong grid is put right in one step: ``fix(folder, shift_beats=1)`` moves bar 1 one beat later, ``shift_ms=-12`` sets
a grid that sits late by 12 ms, ``tempo="half"`` or ``"double"`` recounts the beats, ``bpm=100.5`` types the tempo.
``song.json`` and ``sheet.json`` are rewritten, the audio is not touched, and the opposite fix puts it back. A score
written against the old grid points at other places afterwards. Sections go to the nearest new bar.

A grid that is right in one place and wrong in another is pinned at several (DJAI flexible grid):
``fix(folder, anchors=[[9, 9.0], [41, 41.25]])`` says "what the grid now calls bar 41.25 is the start of bar 41". The
first pin moves bar 1; every later one stretches the audio between two pins, so that all of them stand on the one tempo
(a stretch of at most 1.2 % is resampled, a larger one keeps the pitch with Rubber Band). The audio as it was is kept
(``*.asmade.npy``); pins are read on the grid of the song as made, a new list replaces the old one and ``anchors=[]``
puts it back. Words and sections keep their places in the music.

``lock=True`` keeps a grid that was put right: no further fix and no new making of the folder until ``lock=False``.

Limits: the grid, key, sections and words are estimates; ``confidence`` says how the grid was found. A sample over 1.5 is
clipped and counted.
"""
from __future__ import annotations

import json
import logging
import shutil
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
    if _record(folder).get("locked"):
        raise ValueError(f"song {no} is locked: its grid was put right by hand (deck fix --unlock first)")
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
MAX_ANCHORS = 32
ASMADE = ".asmade.npy"         # the audio before hand pins stretched it
MAX_STRETCH = 0.25              # a pin that asks for more than this is a wrong pin


def _record(folder: Path) -> dict:
    try:
        return json.loads((folder / "song.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(folder: Path, record: dict) -> None:
    new = folder / "song.json.new"
    new.write_text(json.dumps(record), encoding="utf-8")
    new.replace(folder / "song.json")
    (folder / "sheet.json").write_text(json.dumps(sheet.measure(deck_song.load(folder))), encoding="utf-8")


def _time_map(anchors: list, record: dict) -> tuple[list, list]:
    """``(frames of the song as made, the frames they belong at)`` for the pins ``[bar, is_at_bar]``, both counted on the
    made grid. The first pin stays where the music is and moves bar 1; the ends run on at their own speed."""
    bar_frames = 4 * 60.0 * SAMPLE_RATE / float(record["bpm"])
    pins = sorted((float(bar), float(at)) for bar, at in anchors)
    if len(pins) > MAX_ANCHORS or any(b2 <= b1 or a2 <= a1 for (b1, a1), (b2, a2) in zip(pins, pins[1:])):
        raise ValueError(f"up to {MAX_ANCHORS} pins [bar, is_at_bar], both rising")
    if any(bar < 1 or at < 1 for bar, at in pins):
        raise ValueError("pins are on bars from 1 of the song")
    source = [record["beat0"] + (at - 1) * bar_frames for _, at in pins]
    target = [source[0] + (bar - pins[0][0]) * bar_frames for bar, _ in pins]
    for (s1, t1), (s2, t2) in zip(zip(source, target), zip(source[1:], target[1:])):
        if abs((s2 - s1) / (t2 - t1) - 1) > MAX_STRETCH:
            raise ValueError(f"two pins ask for a stretch over {MAX_STRETCH:.0%}: one of them is wrong")
    return source, target


def _mapped(x: float, source: list, target: list) -> float:
    """A frame of the song as made, where the pins put it."""
    if x <= source[0]:
        return x + target[0] - source[0]
    if x >= source[-1]:
        return x + target[-1] - source[-1]
    return float(np.interp(x, source, target))


def _warp(x: np.ndarray, source: list, target: list, n_out: int) -> np.ndarray:
    from ..one_tempo import VARISPEED_MAX, keyframe_stretch, read_at

    ends_s = [0.0, *source, float(len(x))]
    ends_t = [_mapped(0.0, source, target), *target, _mapped(float(len(x)), source, target)]
    speeds = [abs((s2 - s1) / (t2 - t1) - 1) for s1, s2, t1, t2 in zip(ends_s, ends_s[1:], ends_t, ends_t[1:]) if t2 > t1]
    if max(speeds, default=0.0) <= VARISPEED_MAX:
        at = np.interp(np.arange(n_out), ends_t, ends_s, left=-SAMPLE_RATE, right=len(x) + SAMPLE_RATE)
        return read_at(x, at, SAMPLE_RATE)
    frames = [(int(round(s)), int(round(max(t, 0)))) for s, t in zip(ends_s[1:-1], ends_t[1:-1])]
    return keyframe_stretch(x, frames, SAMPLE_RATE, n_out)


def _pin(folder: Path, record: dict, anchors: list) -> dict:
    """The record of the folder with its audio stretched to the pins (or put back, with none)."""
    files = sorted(p for p in folder.glob("*.npy") if not p.name.endswith(ASMADE))
    made = record.get("asmade") or {k: record[k] for k in ("bpm", "beat0", "sections", "bars")}
    for path in files:
        kept = path.with_name(path.stem + ASMADE)
        if not kept.is_file():
            if not anchors:
                continue
            shutil.copyfile(path, kept)
    base = {**record, **made}
    source, target = _time_map(anchors, base) if anchors else ([0.0], [0.0])
    frames = len(np.load(folder / "mix.asmade.npy" if (folder / "mix.asmade.npy").is_file() else folder / "mix.npy",
                         mmap_mode="r"))
    n_out = max(1, int(round(_mapped(float(frames), source, target)))) if anchors else frames
    for path in files:
        kept = path.with_name(path.stem + ASMADE)
        if not kept.is_file():
            continue
        if not anchors:
            kept.replace(path)
            continue
        x = np.load(kept).astype(np.float32) * record["scale"]
        np.save(path, np.clip(np.rint(_warp(x, source, target, n_out) / record["scale"]), -32767, 32767).astype(np.int16))
    bar_frames = 4 * 60.0 * SAMPLE_RATE / float(base["bpm"])
    beat0 = _mapped(float(base["beat0"]), source, target) if anchors else base["beat0"]
    if anchors:                                             # bar 1 of the pinned grid, on the song's first pin
        beat0 = target[0] - (sorted(anchors)[0][0] - 1) * bar_frames
    while beat0 < -0.5:
        beat0 += bar_frames
    bars = int((n_out - beat0) // bar_frames)
    if bars < 1:
        raise ValueError("that leaves no full bar in the song")

    def moved_bar(index: int) -> int:
        frame = base["beat0"] + index * bar_frames
        return int(np.clip(round((_mapped(frame, source, target) - beat0) / bar_frames), 0, bars)) if anchors else index

    record.update(beat0=max(0, int(round(beat0))), bars=bars, bpm=base["bpm"],
                  sections=[s for s in ({**p, "start_bar": moved_bar(p["start_bar"]), "end_bar": moved_bar(p["end_bar"])}
                                        for p in base["sections"]) if s["end_bar"] > s["start_bar"]])
    record.pop("found", None)
    record.pop("bar_check", None)                           # it judged the audio as it was
    if anchors:
        record.update(anchors=sorted(anchors), asmade=made)
    else:
        record.pop("anchors", None)
        record.pop("asmade", None)
    old = record.get("anchors_times")
    times = (lambda t: _mapped(t * SAMPLE_RATE, source, target) / SAMPLE_RATE) if anchors else None
    _move_times(folder, old, (source, target) if anchors else None, times)
    record["anchors_times"] = [source, target] if anchors else None
    if not anchors:
        record.pop("anchors_times")
    (folder / "sounds.json").unlink(missing_ok=True)        # measured on the other audio
    return record


def _move_times(folder: Path, old: list | None, new: tuple | None, times) -> None:
    """The times in ``words.json`` and ``structure.json`` follow the audio: first back from the old pins, then to the new."""
    def move(t):
        x = float(t) * SAMPLE_RATE
        if old:
            x = _mapped(x, old[1], old[0])
        if new:
            x = _mapped(x, *new)
        return round(x / SAMPLE_RATE, 3)

    def walk(node):
        if isinstance(node, dict):
            return {k: (move(v) if k in ("start", "end", "start_s", "end_s", "first_word_s") and isinstance(v, (int, float))
                        else walk(v)) for k, v in node.items()}
        return [walk(v) for v in node] if isinstance(node, list) else node

    for name in ("words.json", section_file.NAME):
        path = folder / name
        if path.is_file():
            path.write_text(json.dumps(walk(json.loads(path.read_text(encoding="utf-8")))), encoding="utf-8")


def fix(folder: str | Path, shift_beats: int = 0, tempo: str | None = None, shift_ms: float = 0.0, *,
        bpm: float | None = None, anchors: list | None = None, lock: bool | None = None) -> dict:
    """Puts the grid of a song folder right; returns the new ``song.json``. See the module note."""
    folder = Path(folder)
    if type(shift_beats) is not int or not -16 <= shift_beats <= 16:
        raise ValueError("shift_beats is a whole number of beats from -16 to 16 (+ moves bar 1 later)")
    if tempo not in (None, "half", "double"):
        raise ValueError("tempo is half or double")
    if bpm is not None and tempo is not None:
        raise ValueError("give bpm or tempo, not both")
    if not -500 <= float(shift_ms) <= 500:
        raise ValueError("shift_ms is from -500 to 500 milliseconds (+ moves bar 1 later)")
    moves = bool(shift_beats or tempo or shift_ms or bpm is not None)
    if anchors is not None and moves:
        raise ValueError("pins are a fix of their own: give anchors alone")
    if not moves and anchors is None and lock is None:
        raise ValueError("nothing to put right: give shift_beats, shift_ms, tempo, bpm, anchors or lock")
    if not (folder / "song.json").is_file():
        raise ValueError(f"no song folder at {folder.name}: song.json is missing")
    record = json.loads((folder / "song.json").read_text(encoding="utf-8"))
    if record.get("locked") and (moves or anchors is not None) and lock is not False:
        raise ValueError("this grid is locked: unlock it to change it (deck fix --unlock)")
    if anchors is not None:
        record = _pin(folder, record, list(anchors))
    if moves:
        record = _moved(folder, record, shift_beats, tempo, float(shift_ms), bpm)
    if lock is not None:
        record["locked"] = lock
        if not lock:
            record.pop("locked")
    _save(folder, record)
    return record


def _moved(folder: Path, record: dict, shift_beats: int, tempo: str | None, shift_ms: float, typed: float | None) -> dict:
    found = record.setdefault("found", {k: record[k] for k in ("bpm", "beat0", "sections")})     # sections are redone from these
    bpm = float(typed) if typed is not None else float(record["bpm"]) * {None: 1.0, "half": 0.5, "double": 2.0}[tempo]
    if not BPM_LIMITS[0] <= bpm <= BPM_LIMITS[1]:
        raise ValueError(f"{bpm:g} BPM: a grid lies between {BPM_LIMITS[0]:g} and {BPM_LIMITS[1]:g}")
    frames = len(np.load(folder / "mix.npy", mmap_mode="r"))
    beat = 60.0 * SAMPLE_RATE / bpm
    beat0 = record["beat0"] + shift_beats * 60.0 * SAMPLE_RATE / float(record["bpm"])      # beats as counted now
    beat0 += shift_ms * SAMPLE_RATE / 1000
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
    record.pop("bar_check", None)                # it judged the old grid
    return record


def main(argv=None) -> None:
    """``python -m djai.lean.booth.deck RECORDING STEMS_DIR OUT NO``
    ``python -m djai.lean.booth.deck fix SONG_FOLDER [--shift-beats N] [--shift-ms N] [--tempo half|double | --bpm N]
    [--anchor BAR IS_AT ... | --no-anchors] [--lock | --unlock]``"""
    import argparse
    import logging
    import sys

    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["fix"]:
        ap = argparse.ArgumentParser(prog="djai.lean.booth.deck fix")
        ap.add_argument("folder")
        ap.add_argument("--shift-beats", type=int, default=0, help="move bar 1 this many beats later (negative: earlier)")
        ap.add_argument("--tempo", choices=("half", "double"))
        ap.add_argument("--bpm", type=float, help="type the tempo")
        ap.add_argument("--anchor", nargs=2, type=float, action="append", metavar=("BAR", "IS_AT"),
                        help="pin a bar: what the grid as made calls IS_AT is the start of BAR (repeatable)")
        ap.add_argument("--no-anchors", action="store_true", help="put the audio back as it was made")
        ap.add_argument("--lock", action="store_true")
        ap.add_argument("--unlock", action="store_true")
        ap.add_argument("--shift-ms", type=float, default=0.0, help="move bar 1 this many milliseconds later")
        a = ap.parse_args(argv[1:])
        try:
            if a.lock and a.unlock or (a.anchor and a.no_anchors):
                ap.error("--lock or --unlock, --anchor or --no-anchors")
            d = fix(a.folder, a.shift_beats, a.tempo, a.shift_ms, bpm=a.bpm, anchors=a.anchor or ([] if a.no_anchors else None),
                    lock=True if a.lock else False if a.unlock else None)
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
