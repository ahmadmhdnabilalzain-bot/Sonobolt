"""The examiner's form, on made-up records; no model is run (DJAI-569)."""
import numpy as np

from djai.lean.structure import answer, voice


def test_the_script_of_a_text_names_its_language():
    assert answer.language_of_text("قمر فوق البحر") == "ar"
    assert answer.language_of_text("नदी के पार") == "hi"
    assert answer.language_of_text("a made up line, قمر") is None and answer.language_of_text("123") is None


def test_bars_are_carried_back_to_the_start():
    grid = answer.grid_of(np.array([4.5, 6.5, 8.5]), 21.0)
    assert (grid.first_s, grid.bpm, grid.bars) == (0.5, 120.0, 10)
    assert answer.grid_of(np.array([]), 10.0).bars == 5


def test_the_record_takes_the_examiners_shape():
    def part(label, certainty, lines=()):
        return {"label": label, "start_s": 1.0, "end_s": 2.0, "certainty": certainty, "lines": list(lines)}

    line = {"certainty": "likely", "words": [{"w": "abc", "start_s": 1.5, "end_s": 1.7}]}
    got = answer.shape({"song": None, "sections": [part("prechorus", "sure", [line]), part("instrumental", "unsure")]})
    assert got["match"] is False and [s["label"] for s in got["sections"]] == ["other", "break"]
    assert [s["sure"] for s in got["sections"]] == [True, False]
    assert got["words"] == [{"start_s": 1.5, "text": "abc", "sure": False}]


def test_segments_are_joined_without_a_seam():
    x = np.random.default_rng(0).normal(0, 0.1, (2, 1_000_000)).astype(np.float32)
    np.testing.assert_allclose(voice.overlap_add(x, lambda piece: piece), x, atol=1e-6)
    np.testing.assert_allclose(voice.overlap_add(x[:, :1000], lambda piece: piece), x[:, :1000], atol=1e-6)
