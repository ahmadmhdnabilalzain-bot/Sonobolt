"""The examiner's form, on made-up records; no model is run (DJAI-569)."""
import json
import re
from pathlib import Path

import numpy as np
import soundfile as sf

from djai.lean.structure import answer, folder


def test_the_script_of_a_text_names_its_language():
    assert folder.language_of_text("قمر فوق البحر") == "ar"
    assert folder.language_of_text("नदी के पार") == "hi"
    assert folder.language_of_text("a made up line, قمر") is None and folder.language_of_text("123") is None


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


def test_the_one_splitter_is_ours():
    """Architecture (DJAI-628): no HDemucs anywhere in the engine."""
    root = Path(answer.__file__).parents[1]
    assert [p.name for p in root.rglob("*.py") if re.search("hdemucs", p.read_text(encoding="utf-8"), re.I)] == []


def _stand():
    """A separator with stand-in heads under the real recipe."""
    from djai.lean.splitter_service.recipes import DEFAULT, RECIPES

    class Stand:
        recipe = RECIPES[DEFAULT]

        def heads(self, mix, tick=lambda f: None):
            names = {*self.recipe.heads, *self.recipe.measure}
            return {name: np.asarray(mix, np.float32) * 0.1 for name in names}

    return Stand


def test_the_four_parts_come_from_our_splitters_own_code():
    """The model is replaced, the splitting and its recipe are the real ones."""
    Stand = _stand()
    mix = np.random.default_rng(0).normal(0, 0.1, (44100 * 3, 2)).astype(np.float32)
    got = answer.split_parts(mix, Stand())
    assert set(got) == {"drums", "bass", "other", "vocals"} and all(v.shape == mix.shape for v in got.values())
    np.testing.assert_allclose(sum(got.values()), mix, atol=1e-5)


def test_the_command_splits_a_song_that_has_no_prepared_parts(tmp_path, monkeypatch):
    """No ``--voice``: the command splits the song itself (the examiner's KeyError 'drums'). The models are replaced;
    reading, splitting, borders and the written answer are the real ones."""
    from djai.lean import grid
    from djai.lean.splitter_service import model

    audio, ref, out = tmp_path / "song.wav", tmp_path / "ref.json", tmp_path / "answer.json"
    sf.write(audio, np.random.default_rng(0).normal(0, 0.1, (44100 * 20, 2)).astype(np.float32), 44100)
    ref.write_text(json.dumps({"plainLyrics": "purple kettles hum\nseven paper boats"}), encoding="utf-8")
    monkeypatch.setattr(model, "Separator", _stand())
    monkeypatch.setattr(grid, "estimate_beats", lambda path: (None, np.arange(0.0, 20.0, 2.0)))
    monkeypatch.setattr(answer, "_speech", lambda: (lambda voice: "en", lambda voice: []))
    monkeypatch.setattr(answer, "models", lambda language, weights: lambda voice, text: [])

    assert answer.main(["--audio", str(audio), "--reference", str(ref), "--out", str(out)]) == 0
    got = json.loads(out.read_text(encoding="utf-8"))
    assert got["match"] is False and got["words"] == [] and got["sections"]
