"""Zoom, recording a mix, intake, kept pairs, saved rules, backup, split, cue remarks, censor and sections by hand."""
import json
import zipfile

import numpy as np
import pytest
import soundfile as sf

from djai.lean.booth import intake, library, notes, record, sections, shelf, zoom
from djai.lean.booth import song as deck_song

RATE = 44100
BAR = 2 * RATE


def _folder(tmp_path, no, bars=8, drums=True):
    folder = tmp_path / no
    folder.mkdir(parents=True)
    silent = np.zeros((bars * BAR, 2), np.int16)
    hit = silent.copy()
    for k in range(bars * 4):                      # a kick on every beat
        hit[k * RATE // 2:k * RATE // 2 + 2000] = 12000
    for name in shelf.PARTS:
        np.save(folder / f"{name}.npy", hit if name == "mix" or (name == "drums" and drums) else silent)
    (folder / "song.json").write_text(json.dumps({"no": no, "bpm": 120.0, "beat0": 0, "bars": bars, "scale": 1 / 20000,
                                                  "sections": [], "confidence": "high"}))
    (folder / "sheet.json").write_text(json.dumps({"steps": {"drums": [7 if drums else 0] * bars, "bass": [0] * bars}}))
    return folder


def test_zoom_shows_sixteenths(tmp_path):
    said = zoom.text(_folder(tmp_path, "01"), 2, 3).splitlines()
    assert said[1].startswith("bar | drums | bass") and said[2].startswith("2 | 9... 9... 9... 9... | .... ....")
    assert said[3].startswith("3 | ") and len(said) == 4
    with pytest.raises(ValueError):
        zoom.text(tmp_path / "01", 8, 9)


def test_bars_of_a_mix_are_kept_as_a_sound(tmp_path):
    mix = tmp_path / "mix.wav"
    x = np.zeros((8 * BAR, 2))
    x[2 * BAR:4 * BAR] = 0.3 * np.sin(np.arange(2 * BAR) / 30)[:, None]
    sf.write(mix, x, RATE)
    score = {"tempo": [[1, 120]], "bars": 8}
    folder = record.record(score, mix, 3, 2, tmp_path, "loop1")
    song = deck_song.load(folder)
    assert round(song.bpm) == 120 and np.abs(song.read("mix", 0, 2 * BAR)).max() > 0.05
    for wrong in (lambda: record.record(score, mix, 3, 2, tmp_path, "loop1"), lambda: record.record(score, mix, 8, 2, tmp_path, "x")):
        with pytest.raises(ValueError):
            wrong()


def test_intake_makes_each_folder_once_and_says_what_is_not_ready(tmp_path):
    inbox, songs = tmp_path / "inbox", tmp_path / "songs"
    for name, data in (("a", b"one"), ("b", b"one"), ("c", b"two"), ("d", b"three")):
        (inbox / name / "stems").mkdir(parents=True)
        (inbox / name / "r.mp3").write_bytes(data)
    (inbox / "e").mkdir()

    def make(recording, stems, out, no, sections):
        if no == "d":
            raise ValueError("no beat found")
        return _folder(out, no, drums=no != "c")

    assert intake.intake(inbox, songs, make=make) == [
        "a: made", "b: duplicate of song a, not made again", "c: made", "d: FAILED ValueError: no beat found",
        "e: needs one recording and a stems folder"]
    assert intake.intake(inbox, songs, make=make)[0] == "a: duplicate of song a, not made again"
    ready = dict(line.split(": ", 1) for line in intake.readiness(songs))
    assert "the drums part is silent" in ready["c"] and "no title or artist" in ready["a"] and "drums part is silent" not in ready["a"]


def test_kept_pairs_saved_rules_and_backup(tmp_path, capsys):
    songs = tmp_path / "songs"
    for no in ("01", "02", "03"):
        _folder(songs, no)
    notes.set_fields(songs / "02", genre="shaabi")
    shelf.keep(songs, "01", "02", "out of the chorus")
    shelf.keep(songs, "02", "01", "better here")
    assert shelf.partners(songs) == {"01": ["02 (better here)"], "02": ["01 (better here)"]}
    assert "has worked with 02 (better here)" in library.text(library.rows(songs))
    with pytest.raises(ValueError):
        shelf.keep(songs, "01", "99")
    shelf.main([str(songs), "find", "--genre", "shaabi", "--save", "s"])
    capsys.readouterr()
    shelf.main([str(songs), "find", "--rule", "s"])
    said = capsys.readouterr().out
    assert "\n  02 |" in said and "\n  01 |" not in said
    count = shelf.backup(songs, tmp_path / "b.zip")
    names = zipfile.ZipFile(tmp_path / "b.zip").namelist()
    assert count == len(names) and {"kept.json", "rules.json", "02/notes.json"} <= set(names)
    assert not [n for n in names if n.endswith(".npy")]


def test_split_and_cue_remarks(tmp_path):
    _folder(tmp_path, "01")
    _folder(tmp_path, "02")
    notes.set_fields(tmp_path / "02", title="Two", artist="B")
    score = {"tempo": [[1, 120]], "bars": 8, "plays": [{"song": "01", "at": 1, "bars": 4}, {"song": "02", "at": 5, "bars": 4}],
             "shots": [{"song": "01", "at": [3, 6], "from": 1, "beats": 1, "part": "voice"}],
             "scratches": [{"song": "02", "at": 4}]}
    listed = library.rows(tmp_path)
    cue = shelf.tracklist(score, listed, "cue")
    assert [x for x in cue.splitlines() if x.startswith("REM")] == [
        "REM SHOT 0:04 song 01 voice", "REM SCRATCH 0:06 song 02", "REM SHOT 0:10 song 01 voice"]
    mix = tmp_path / "mix.wav"
    sf.write(mix, np.zeros((8 * BAR + RATE, 2)), RATE)
    files = shelf.split(score, listed, mix, tmp_path / "out")
    assert [f.name for f in files] == ["01 - song 01.flac", "02 - B - Two.flac"]
    assert [sf.info(f).frames for f in files] == [4 * BAR, 4 * BAR + RATE]


def test_censor_marks_and_sections_by_hand(tmp_path):
    folder = _folder(tmp_path, "01")
    notes.add_censor(folder, 3.5, 1, "word")
    assert 'censor at bar 3.5, 1 beats: "word"' in notes.saved_text(notes.read(folder))
    line = {"text": "la", "start_s": 7.9, "end_s": 9.0, "words": []}
    (folder / "structure.json").write_text(json.dumps({"version": 2, "audio_s": 16, "song": {}, "warnings": [],
                                                       "sections": [{"label": "verse", "lines": [line]}]}))
    sections.main([str(folder), "--set", "intro:1,chorus:5"])
    assert [(s["label"], s["start_bar"], s["end_bar"]) for s in json.loads((folder / "song.json").read_text())["sections"]] \
        == [("intro", 0, 4), ("chorus", 4, 8)]
    found = sections.read(folder)["sections"]
    assert [len(s["lines"]) for s in found] == [0, 1]              # sung a tenth before bar 5: a pickup of the chorus
    with pytest.raises(ValueError):
        sections.by_hand(folder, "chorus:5,intro:1")
