"""The lyric reader as a step of preparing a booth song; made-up audio, text and models (DJAI-569, 572)."""
import json

import numpy as np
import pytest
import soundfile as sf
from test_lean_structure_folder import SUNG, text, witness

from djai.lean.structure import prepare
from djai.lean.structure.parts import BarGrid

RATE = 44100


def song(tmp_path, beat0: int = 0, words: object = None, camelot: bool = False):
    """A folder of 48 s at 120 BPM."""
    record = {"no": "01", "bpm": 120.0, "beat0": beat0, "bars": 23, "scale": 1 / 32767, "warnings": [],
              "sections": [{"start_bar": 4, "camelot": "8A"}] if camelot else []}
    (tmp_path / "song.json").write_text(json.dumps(record))
    for part in ("vocals", "drums", "bass", "other"):
        np.save(tmp_path / f"{part}.npy", np.zeros((RATE * 48, 2), np.int16))
    if words is not None:
        (tmp_path / "words.json").write_text(json.dumps(words))
    return tmp_path


def hear(voice, joined):
    return [witness(SUNG), witness(SUNG)]


def ask(title, artist, duration_s, heard):
    return [text()]


def read(folder, words=None, **kw):
    return prepare.read_song(folder, folder / "Nobody - Made Up.mp3", words, **{"hear": hear, "ask": ask, **kw})


def made(folder):
    return json.loads((folder / "structure.json").read_text()), json.loads((folder / "words.json").read_text())


def test_sections_and_words_are_written_on_the_folders_own_audio(tmp_path):
    assert read(song(tmp_path, camelot=True)) == []
    structure, words = made(tmp_path)
    assert [s["start_bar"] for s in structure["sections"] if s["lines"]][:2] == [4, 8]
    assert next(s for s in structure["sections"] if s["start_bar"] == 4)["camelot"] == "8A"
    assert words[0] == {"start": 8.1, "end": words[0]["end"], "word": "abc", "p": 1.0}
    assert [w["start"] for w in words] == sorted(w["start"] for w in words)


def test_a_shifted_grid_moves_the_bars_and_not_the_words(tmp_path):
    read(song(tmp_path, beat0=2 * RATE))                      # bar 1 of the folder starts one bar later
    structure, words = made(tmp_path)
    assert [s["start_bar"] for s in structure["sections"] if s["lines"]][:2] == [3, 7]
    assert words[0]["start"] == 8.1
    assert structure["sections"][1]["start_s"] == 8.0


def test_no_words_and_no_text_leave_what_was_there(tmp_path):
    before = [{"start": 1.0, "end": 1.2, "word": "kept", "p": 0.5}]
    said = read(song(tmp_path, words=before), ask=lambda *a: [])
    assert "no published text" in said[0] and not (tmp_path / "structure.json").exists()
    assert json.loads((tmp_path / "words.json").read_text()) == before


def test_the_heard_words_get_a_second_search(tmp_path):
    asked = []

    def second_time(title, artist, duration_s, heard):
        asked.append(heard)
        return [text()] if heard else []

    assert read(song(tmp_path), [{"start": 8.1, "end": 8.3, "word": "abc", "p": 1}], ask=second_time) == []
    assert asked == ["", "abc"] and made(tmp_path)[0]["song"]["title"] == "Made Up"


@pytest.mark.parametrize("broken", ["hear", "ask"])
def test_a_missing_model_or_a_refused_network_is_a_warning(tmp_path, broken):
    def fail(*a):
        raise OSError("secret words in the message")

    said = read(song(tmp_path), **{broken: fail})
    assert said == ["lyrics reader did not run (OSError); sections are from the heard words"]
    assert not (tmp_path / "structure.json").exists()


@pytest.mark.parametrize("mark", ["approved", "corrected"])
def test_words_a_person_approved_are_not_overwritten(tmp_path, mark):
    mine = {mark: True, "words": [{"start": 1.0, "end": 1.2, "word": "mine", "p": 1}]}
    said = read(song(tmp_path, words=mine))
    assert "approved by a person" in said[0]
    assert json.loads((tmp_path / "words.json").read_text()) == mine
    assert (tmp_path / "structure.json").exists()


def test_the_switch_turns_the_step_off(tmp_path, monkeypatch):
    monkeypatch.setenv("DJAI_LYRICS_STRUCTURE", "off")
    assert read(song(tmp_path), ask=lambda *a: pytest.fail("asked")) == []
    assert not (tmp_path / "structure.json").exists()


def test_names_come_from_the_file_name(tmp_path):
    assert prepare.names_of(tmp_path / "03 - Nobody - Made Up.mp3") == ("Made Up", "Nobody")


def track(tmp_path, seconds: float = 48.0):
    """A customer's work folder: analysis with bar lines, separated stems."""
    d = tmp_path / "tracks" / "01"
    (d / "stems").mkdir(parents=True)
    paths = {}
    for name in ("vocals", "drums", "bass", "other"):
        paths[name] = str(d / "stems" / f"{name}.wav")
        sf.write(paths[name], np.zeros((int(RATE * seconds), 2), np.float32), RATE)
    bars = [2.0 * k for k in range(24)]
    (d / "analysis.json").write_text(json.dumps(
        {"source": {"path": str(d / "x.mp3"), "duration_s": seconds}, "grid": {"bars": bars}, "stems": {"paths": paths}}))
    (d / "structure.json").write_text(json.dumps({"old": True}))
    return d


def test_a_customers_song_gets_sections_on_the_analysis_bar_lines(tmp_path):
    d, seen = track(tmp_path), []
    assert prepare.read_track(d, seen.append, hear=hear, ask=ask) == []
    got = json.loads((d / "structure.json").read_text())
    assert got == seen[0] and [c["start_bar"] for c in got["choruses"]] == [8, 16]
    assert got["verse1"]["start_bar"] == 4 and got["verse1"]["start_s"] == 8.0
    assert all(x["end_bar"] <= 23 for x in got["sections"])


@pytest.mark.parametrize("how", ["no text", "planner refuses", "no stem", "model missing", "switched off"])
def test_a_customers_record_stays_when_the_reader_cannot_do_better(tmp_path, monkeypatch, how):
    d = track(tmp_path)

    def refuse(new):
        raise ValueError("no chorus")

    def missing(voice, joined):
        raise OSError("no model")

    if how == "no stem":
        (d / "stems" / "vocals.wav").unlink()
    if how == "switched off":
        monkeypatch.setenv("DJAI_LYRICS_STRUCTURE", "off")
    said = prepare.read_track(d, refuse if how == "planner refuses" else (lambda new: None),
                              hear=missing if how == "model missing" else hear,
                              ask=(lambda *a: []) if how == "no text" else ask)
    assert json.loads((d / "structure.json").read_text()) == {"old": True}
    assert (said == []) == (how == "switched off")


def test_bar_lines_of_uneven_length():
    grid = BarGrid((1.0, 3.0, 5.5, 7.5))
    assert grid.bars == 3 and grid.bar(4.25) == 1.5 and grid.at(2) == 5.5 and grid.at(4) == 9.5 and grid.bar(0.0) == -0.5
