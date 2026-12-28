"""The examiner's form, on made-up records; no model is run (DJAI-569)."""
import re
from pathlib import Path

import numpy as np
import pytest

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


def test_it_refuses_unless_told_it_is_a_measurement(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("DJAI_MEASUREMENT", raising=False)
    monkeypatch.setattr(answer, "separate_voice", lambda *a, **k: pytest.fail("separated"))
    with pytest.raises(PermissionError, match="scientific use only"):
        answer.answer(tmp_path / "a.wav", {})
    for argv in (["--fetch"], ["--audio", "a", "--reference", "b", "--out", "c"]):
        with pytest.raises(SystemExit):
            answer.main(argv)
        assert "scientific use only" in capsys.readouterr().err
    monkeypatch.setenv("DJAI_MEASUREMENT", "1")
    answer.require_measurement()


def test_only_the_measuring_tool_reaches_the_scientific_weights():
    """Architecture: only the separator and the measuring tool name the HDemucs weights, and only ``structure/answer.py``
    imports it, so nothing that ships can use them."""
    root = Path(answer.__file__).parents[1]
    naming, importing = set(), set()
    for path in root.rglob("*.py"):
        text, name = path.read_text(encoding="utf-8"), path.relative_to(root).as_posix()
        if re.search("hdemucs", text, re.IGNORECASE):
            naming.add(name)
        if re.search(r"from \.voice |from \.\.structure\.voice|lean\.structure\.voice|structure import .*\bvoice\b", text):
            importing.add(name)
        if re.search(r"from \.structure\.answer|structure import .*\banswer\b|lean\.structure\.answer import", text):
            importing.add(name + " imports the tool")
    assert naming == {"structure/voice.py", "structure/answer.py"} and importing == {"structure/answer.py"}
