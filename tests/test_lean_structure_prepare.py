"""The lyric reader as a step of preparing a booth song; made-up audio, text and models (DJAI-569, 572)."""
import json

import numpy as np
import pytest
from test_lean_structure_folder import SUNG, text, witness

from djai.lean.structure import prepare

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
