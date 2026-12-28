"""``structure.folder`` on made-up songs: the models are replaced, the text and audio are made up (DJAI-569)."""
import json

import numpy as np
import pytest

from djai.lean.structure import folder
from djai.lean.structure.acoustic import RATE, Emissions
from djai.lean.structure.parts import Grid
from djai.lean.structure.place import Witness

ALPHABET = " abcdefghij"
COLUMN = {c: i for i, c in enumerate(ALPHABET, start=1)}
GRID = Grid(0.0, 120.0, 24)


def witness(sung: list[tuple[float, str]], seconds: float = 48.0) -> Witness:
    frames = np.zeros(int(seconds / 0.02), int)
    for at, text in sung:
        row = int(at / 0.02)
        for ch in text:
            frames[row:row + 3] = COLUMN[ch]
            row += 4
    p = np.full((len(frames), len(ALPHABET) + 2), 1e-4)
    p[np.arange(len(frames)), frames] = 1.0
    return Witness(Emissions(np.log(p / p.sum(1, keepdims=True)), COLUMN), {c: i for i, c in enumerate(ALPHABET)})


VERSE, HOOK = ["abc def", "ghi jab"], ["jij ahead", "bad cafe"]
LYRICS = "\n".join([*VERSE, "", *HOOK, "", "fig dice", "hid beg", "", *HOOK])
SUNG = [(8.1, VERSE[0]), (10.1, VERSE[1]), (16.1, HOOK[0]), (18.1, HOOK[1]), (24.1, "fig dice"), (26.1, "hid beg"),
        (32.1, HOOK[0]), (34.1, HOOK[1])]
LEVELS = [[-30.0 if (bar // 4) % 2 else -10.0 for bar in range(24)]]


def hear(sung):
    return lambda voice, text: [witness(sung), witness(sung)]


def voice():
    return np.zeros(int(48 * RATE), np.float32)


def text(lyrics: str = LYRICS) -> folder.Text:
    return folder.text_of({"plainLyrics": lyrics, "trackName": "Made Up", "artistName": "Nobody"}, "test")


def test_blank_lines_make_stanzas_and_their_absence_is_said():
    assert text().stanzas == (0, 0, 1, 1, 2, 2, 3, 3)
    assert folder.text_of({"syncedLyrics": "[00:01.00] abc\n[00:02.00] def"}, "x").stanzas == (None, None)
    assert folder.text_of({"plainLyrics": " \n..."}, "x") is None


def test_a_song_comes_out_with_sections_bars_and_lines():
    got = folder.analyse(voice(), GRID, LEVELS, [text()], hear(SUNG))
    assert [(s["label"], s["number"], s["start_bar"], s["end_bar"]) for s in got["sections"]] == [
        ("intro", 1, 0, 4), ("verse", 1, 4, 8), ("chorus", 1, 8, 12), ("verse", 2, 12, 16), ("chorus", 2, 16, 18),
        ("outro", 1, 18, 24)]
    first = got["sections"][1]
    assert first["certainty"] == "sure" and first["level"] == "high" and first["start_s"] == 8.0
    assert [w["w"] for w in first["lines"][0]["words"]] == ["abc", "def"]
    assert got["song"]["title"] == "Made Up" and got["certainty"] == "sure"
    json.dumps(got)


def test_the_booth_reads_what_is_written(tmp_path):
    from djai.lean.booth import sections as booth

    (tmp_path / "song.json").write_text(json.dumps({"no": "01", "bpm": 120.0, "beat0": 0, "bars": 24}))
    folder.write(tmp_path, folder.analyse(voice(), GRID, LEVELS, [text()], hear(SUNG)))
    assert [(s["label"], s["start_bar"]) for s in booth.read(tmp_path)["sections"]][:3] == [
        ("intro", 0), ("verse", 4), ("chorus", 8)]
    assert "chorus 1" in booth.text(tmp_path) and "abc def" in booth.text(tmp_path)


def test_the_words_of_another_song_are_refused():
    other = folder.text_of({"plainLyrics": "hhh ccc\neee ii\ngag ha\nif he did\nace bed"}, "test")
    got = folder.analyse(voice(), GRID, LEVELS, [other], hear(SUNG))
    assert got["song"] is None and got["certainty"] == "unsure"
    assert any("refused" in w for w in got["warnings"])


def test_the_right_text_is_chosen_over_a_wrong_one():
    other = folder.text_of({"plainLyrics": "hhh ccc\neee ii\ngag ha\nif he did\nace bed"}, "test")
    chosen, sung, share, refused = folder.choose([other, text()], voice(), hear(SUNG))
    assert chosen.title == "Made Up" and share == 1.0 and refused == 1 and len(sung) == 8


def test_without_a_text_the_heard_words_are_used_and_nothing_is_sure():
    words = [{"start": 8.0 + k * 0.4, "end": 8.3 + k * 0.4, "word": w, "p": 0.9}
             for k, w in enumerate("one two three four".split())]
    got = folder.analyse(voice(), GRID, LEVELS, [], hear([]), lambda v: words)
    lines = [ln for s in got["sections"] for ln in s["lines"]]
    assert lines and {ln["from"] for ln in lines} == {"heard"} and {ln["certainty"] for ln in lines} == {"unsure"}


def test_nothing_sung_is_one_instrumental():
    got = folder.analyse(voice(), GRID, LEVELS, [], hear([]))
    assert [s["label"] for s in got["sections"]] == ["instrumental"] and got["warnings"]


def test_a_song_folder_is_read_and_written(tmp_path):
    rate, bpm = 44100, 120.0
    (tmp_path / "song.json").write_text(json.dumps({"bpm": bpm, "beat0": rate, "bars": 3, "scale": 1 / 32767}))
    for part in ("vocals", "drums", "bass", "other"):
        x = np.zeros((rate * 8, 2), np.int16)
        x[rate * 3:rate * 5] = 16000 if part == "drums" else 0
        np.save(tmp_path / f"{part}.npy", x)
    voice16, grid, levels = folder.load_folder(tmp_path)
    assert len(voice16) == pytest.approx(8 * RATE, abs=1) and grid.first_s == 1.0 and grid.bars == 3
    assert levels[0][1] > -7 and levels[0][0] < -100 and len(levels) == 3
    assert folder.write(tmp_path, {"a": 1}).name == "structure.json"


def test_nothing_is_looked_up_when_the_switch_is_off(monkeypatch):
    monkeypatch.setenv("DJAI_LYRICS_REF", "off")
    monkeypatch.setattr(folder.lyrics_ref, "search_lrclib", lambda *a, **k: pytest.fail("asked"))
    assert folder.lookup("Made Up", "Nobody", 100.0) == []


def test_with_one_model_the_transcribed_words_gate_and_nothing_is_sure():
    def one(voice, joined):
        return [witness(SUNG)]

    words = [{"start": 1.0, "end": 1.2, "word": w, "p": 0.9} for line in LYRICS.split("\n") for w in line.split()]
    got = folder.analyse(voice(), GRID, LEVELS, [text()], one, lambda v: words)
    assert got["song"]["certainty"] == "likely" and got["certainty"] == "unsure"
    assert folder.analyse(voice(), GRID, LEVELS, [text()], one, None)["song"] is None


def test_the_agents_part_names_go_to_the_blocks_that_open_the_same_way():
    finding = folder.Finding("Made Up", "Nobody", "", "radio", (
        ("verse", "abc def"), ("chorus", "jij ahead"), ("bridge", "fig dice"), ("outro", "no such words")),
        ("https://example.org/x",), 0.02)
    got = folder.analyse(voice(), GRID, LEVELS, [text()], hear(SUNG), finding=finding)
    assert [s["label"] for s in got["sections"] if s["lines"]] == ["verse", "chorus", "bridge", "chorus"]
    assert got["song"]["edition"] == "radio" and "https://example.org/x" in got["song"]["sources"]


def test_words_the_text_does_not_hold_are_kept_as_heard_lines():
    rap = [{"start": 40.0 + k * 0.3, "end": 40.2 + k * 0.3, "word": w, "p": 0.9}
           for k, w in enumerate("added words nobody wrote down".split())]
    stray = [{"start": 4.0, "end": 4.2, "word": "yeah", "p": 0.9}]
    got = folder.analyse(voice(), GRID, LEVELS, [text()], hear(SUNG), lambda v: stray + rap)
    heard = [ln for s in got["sections"] for ln in s["lines"] if ln["from"] == "heard"]
    assert [ln["certainty"] for ln in heard] == ["unsure"] and heard[0]["start_s"] == 40.0
    assert got["certainty"] == "sure"


def test_thin_names_and_arabic_are_never_called_sure():
    rows = [{"text": "قمر فوق البحر"}, {"text": "made up words"}]

    def part(label, i):
        return folder.Part(label, 0, 4, (i,), 0.0, "sure", ("x",))

    assert folder.capped(part("chorus", 0), rows).certainty == "likely"
    assert folder.capped(part("chorus", 1), rows).certainty == "sure"
    arabic_song = [{"text": "قمر فوق البحر"}, {"text": "نور على الماء"}, {"text": "ok"}]
    wordless = folder.Part("intro", 0, 4, (), None, "sure", ("x",))
    assert folder.capped(wordless, arabic_song).certainty == "likely"      # no words of its own, but an Arabic song
    assert folder.capped(part("chorus", 2), arabic_song).certainty == "likely"
    assert folder.capped(wordless, [{"text": "made up words"}]).certainty == "sure"
    assert folder.capped(part("bridge", 1), rows).certainty == "likely"
    assert folder.capped(part("prechorus", 1), rows).why[-1].startswith("a prechorus")
