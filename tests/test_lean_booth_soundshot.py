"""A ready sound called by name lands where it is heard (DJAI-632). A made-up box of one click and one tone."""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("scipy")
sf = pytest.importorskip("soundfile")

from djai.lean.booth import rehearse, soundshot  # noqa: E402
from test_lean_booth_rehearse import BAR, RATE, _folder, _score  # noqa: E402


@pytest.fixture
def box(tmp_path, monkeypatch):
    n = np.arange(int(0.2 * RATE)) / RATE
    late = int(0.03 * RATE)                                                     # 30 ms of nothing before the hit
    hit = np.concatenate((np.zeros(late), 0.8 * np.sin(2 * np.pi * 900 * n) * np.exp(-n / 0.03)))
    tone = 0.5 * np.sin(2 * np.pi * 220 * np.arange(RATE // 2) / RATE)
    facts = {"click": {"what": "a click", "note": "no pitch", "attack_ms": 30},
             "tone": {"what": "a tone", "note": "A3 +0 cents", "attack_ms": 0}}
    for name, x in (("click", hit), ("tone", tone)):
        sf.write(tmp_path / f"{name}.wav", np.stack((x, x), 1).astype(np.float32), RATE, subtype="PCM_24")
    rest = {"loudest_ms": 5, "body_ms": 30, "tail_ms": 100, "lufs": -12.0, "under_120_pct": 0, "middle_pct": 90, "above_2k_pct": 10}
    (tmp_path / "box.json").write_text(json.dumps({n: {**rest, **f} for n, f in facts.items()}))
    monkeypatch.setenv(soundshot.ENV, str(tmp_path))
    return tmp_path


def test_a_sound_is_heard_where_it_is_asked_for(box, tmp_path_factory):
    songs = tmp_path_factory.mktemp("s")
    _folder(songs / "01", "01")
    score = {"bars": 8, "tempo": [[1, 120]], "plays": [], "shots": [{"sound": "click", "at": [3.5], "level": -3}]}
    new, loaded = soundshot.expand(score, {})
    from djai.lean.booth import engine
    x = np.abs(engine.render(new, loaded, limit=False).audio).max(1)
    first = np.flatnonzero(x > 0.1)[0]
    assert abs(first - 2.5 * BAR) < 0.004 * RATE, (first - 2.5 * BAR) / RATE
    assert new["shots"][0]["song"] == "sound:click" and "sound" in score["shots"][0]        # what he wrote stays


def test_a_note_repitches_one_that_has_a_note_and_the_rest_is_refused(box, tmp_path_factory):
    songs = tmp_path_factory.mktemp("s")
    for no in ("01", "02"):
        _folder(songs / no, no)
    base = _score()
    shot = {"sound": "tone", "at": [6], "note": "C4"}
    new, _ = soundshot.expand({**base, "shots": [shot]}, {})
    assert new["shots"][0]["key"] == pytest.approx(3)
    r = rehearse.rehearse({**base, "shots": [shot]}, songs, 5, 9)
    assert "refused" not in r and "shot 1" in r["beats"][4]["thrown"], r["text"]
    for wrong, words in (({"sound": "click", "at": [6], "note": "A3"}, "no pitch"), ({"sound": "gong", "at": [6]}, "no sound"),
                         ({"sound": "tone", "at": [6], "from": 2}, "unknown ['from']")):
        assert words in rehearse.rehearse({**base, "shots": [wrong]}, songs, 5, 9)["text"]
    assert "click" in soundshot.manual() and "tone" in soundshot.manual()


def test_without_a_box_a_sound_shot_says_so(tmp_path_factory, monkeypatch):
    monkeypatch.delenv(soundshot.ENV, raising=False)
    songs = tmp_path_factory.mktemp("s")
    _folder(songs / "01", "01")
    text = rehearse.rehearse({**_score(), "shots": [{"sound": "click", "at": [6]}]}, songs, 5, 9)["text"]
    assert "NOT PLAYED" in text and "no sound box" in text and soundshot.manual() == ""
