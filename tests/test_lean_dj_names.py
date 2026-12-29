"""The DJ's naming of parts on made-up songs; he is a stand-in, no model is called (DJAI-569)."""
import json

import numpy as np

from djai.lean.structure import dj_names, folder
from djai.lean.structure.borders import Music
from test_lean_structure_folder import GRID, LEVELS, SUNG, hear, text, voice

MUSIC = Music((4, 8, 12, 16, 18), (-10.0,) * 24, (0.5,) * 24)
RATE = 22050


def stems():
    noise = np.random.default_rng(0).normal(0, 0.1, 48 * RATE).astype(np.float32)
    return {"drums": noise, "bass": noise, "other": noise}


def reply(name, how="sure", sheets=None):
    """A DJ who gives every part of the sheet the same name."""
    def ask(brief, sheet):
        assert brief == dj_names.BRIEF
        if sheets is not None:
            sheets.append(sheet)
        count = sum(row.startswith("PART ") for row in sheet.split("\n"))
        return "Here: " + json.dumps({"parts": [{"no": i + 1, "name": name, "certainty": how, "reason": "x"}
                                                for i in range(count)]})
    return ask


def record(namer, texts=None, sung=SUNG):
    return folder.analyse(voice(), GRID, LEVELS, texts or [text()], hear(sung), borders=lambda words: MUSIC, namer=namer)


def on(monkeypatch, ask):
    monkeypatch.setenv(dj_names.SWITCH, "on")
    return dj_names.from_env(stems(), RATE, ask)


def test_it_is_off_unless_switched_on_and_a_model_is_named(monkeypatch):
    monkeypatch.delenv(dj_names.SWITCH, raising=False)
    assert dj_names.from_env(stems(), RATE, reply("verse")) is None
    monkeypatch.setenv(dj_names.SWITCH, "on")
    monkeypatch.delenv(dj_names.MODEL, raising=False)
    assert dj_names.from_env(stems(), RATE) is None and dj_names.from_env({}, RATE, reply("verse")) is None


def test_the_sheet_holds_every_part_and_the_first_words_of_its_lines(monkeypatch):
    seen = []
    record(on(monkeypatch, reply("verse", sheets=seen)))
    assert seen[0].startswith("SONG of 24 bars, 120 BPM. 6 parts.")
    assert "PART 2: bars 5-8" in seen[0] and "    abc def [stanza 0]" in seen[0] and "alike: part" in seen[0]


def test_his_names_stand_on_the_readers_borders_and_his_sure_needs_the_classifier(monkeypatch):
    plain = record(None)
    got = record(on(monkeypatch, reply("chorus")))
    assert [s["start_bar"] for s in got["sections"]] == [s["start_bar"] for s in plain["sections"]]
    assert {s["label"] for s in got["sections"]} == {"chorus"}
    for before, after in zip(plain["sections"], got["sections"]):
        assert after["certainty"] != "sure" or before["label"] == "chorus"


def test_build_and_drop_are_other_and_unsure_stays_unsure(monkeypatch):
    got = record(on(monkeypatch, reply("drop", "unsure")))
    assert {(s["label"], s["certainty"]) for s in got["sections"]} == {("other", "unsure")}


def test_without_an_answer_in_form_the_classifiers_names_stand(monkeypatch):
    def silent(brief, sheet):
        raise RuntimeError("no answer")

    plain = record(None)
    for ask in (silent, lambda b, s: "chorus", reply("refrain"), lambda b, s: '{"parts": [{"no": 1}]}'):
        got = record(on(monkeypatch, ask))
        assert got["sections"] == plain["sections"]
        assert "the DJ did not name the parts: the classifier's names stand" in got["warnings"]


def test_a_song_sung_in_arabic_is_not_sent_to_him(monkeypatch):
    def ask(brief, sheet):
        raise AssertionError("asked")

    monkeypatch.setattr(folder, "language_of_text", lambda s: "ar")
    got = record(on(monkeypatch, ask))
    assert got["song"]                                      # the text matched: only the language keeps him out
    assert not any("DJ" in w for w in got["warnings"])


def test_a_song_folders_stems_are_read_with_its_scale(tmp_path, monkeypatch):
    monkeypatch.setenv(dj_names.SWITCH, "on")
    monkeypatch.setenv(dj_names.MODEL, "made-up-model")
    (tmp_path / "song.json").write_text(json.dumps({"scale": 0.5}))
    for name in ("drums", "bass", "other"):
        np.save(tmp_path / f"{name}.npy", np.full((100, 2), 4, np.int16))
    namer = dj_names.of_folder(tmp_path)
    assert namer.sound.drums.shape == (100, 2) and namer.sound.drums.max() == 2.0 and namer.sound.harmony.max() == 4.0
