"""Where a word really starts and ends on the voice (DJAI-647). Made-up sounds: the model's time is off by known amounts."""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import run, sections, wordtimes  # noqa: E402

RATE = 44100
SAID = [(2.0, 2.45, "yalla"), (4.0, 4.3, "habibi"), (6.0, 7.0, "leil")]        # where each really starts and ends


def _folder(tmp_path):
    folder = tmp_path / "07"
    folder.mkdir()
    n = 24 * RATE
    voice = np.zeros(n)
    for a, b, _ in SAID:
        t = np.arange(int((b - a) * RATE)) / RATE
        voice[int(a * RATE):int(a * RATE) + len(t)] = 0.3 * np.sin(2 * np.pi * 330 * t) * np.clip((t[::-1]) / 0.01, 0, 1)
    for name in ("mix", "drums", "bass", "vocals", "other"):
        x = voice if name in ("mix", "vocals") else np.zeros(n)
        np.save(folder / f"{name}.npy", np.stack((x, x), 1).astype(np.float32))
    (folder / "song.json").write_text(json.dumps({"no": "07", "bpm": 120.0, "beat0": 0, "bars": 12, "sections": []}))
    wrong = [{"start": a + d, "end": b + d, "word": w, "p": 0.9} for (a, b, w), d in zip(SAID, (0.018, -0.07, 0.05))]
    wrong.append({"start": 9.0, "end": 9.4, "word": "nothing", "p": 0.2})               # no sound there at all
    (folder / "words.json").write_text(json.dumps(wrong))
    return folder


def test_each_word_is_put_on_its_attack_and_end_and_one_without_is_said(tmp_path):
    folder = _folder(tmp_path)
    found = wordtimes.measured(folder)
    for (a, b, word), w in zip(SAID, found):
        assert w["word"] == word and w["measured"]
        assert w["start"] == pytest.approx(a, abs=0.004) and w["end"] == pytest.approx(b, abs=0.04), w
    assert not found[-1]["measured"] and found[-1]["start"] == 9.0
    assert (folder / "words_measured.json").is_file() and wordtimes.measured(folder) == found


def test_the_checks_and_the_dj_get_the_measured_edges(tmp_path):
    folder = _folder(tmp_path)
    words = run.word_times(tmp_path, ["07"])["07"]["words"]
    assert words[1][0] == pytest.approx(4.0, abs=0.004)
    line = {"start_s": 2.0, "end_s": 7.0, "text": "yalla habibi leil", "certainty": "likely", "words": []}
    said = sections._words_at({"bpm": 120.0, "beat0": 0, "bars": 12}, line, wordtimes.measured(folder))
    assert "words, measured" in said and "habibi 2.998-3.1" in said, said
    assert wordtimes.measured(tmp_path) is None
