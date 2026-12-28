"""A deck at its own tempo, not the mix's (sync off). Made-up clicks: where each lands and at what pitch is measured."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import engine, rehearse, score as sc  # noqa: E402
from test_lean_booth_rehearse import BAR, RATE, _folder  # noqa: E402


def _score(**play):
    return {"bars": 10, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8, **play}]}


@pytest.fixture(scope="module")
def songs(tmp_path_factory):
    root = tmp_path_factory.mktemp("own")
    _folder(root / "01", "01")
    _folder(root / "02", "02")
    return root


def _kicks(score, songs):
    from djai.lean.booth.run import load_songs
    x = engine.render(score, load_songs(score, songs), only={"a"}, limit=False, measure="drums").audio.mean(axis=1)
    loud = np.abs(x) > 0.2 * np.abs(x).max()
    starts = np.flatnonzero(loud[1:] & ~loud[:-1]) / RATE
    return starts[np.r_[True, np.diff(starts) > 0.2]]


def test_its_beats_come_at_its_own_tempo_and_at_the_pitch_it_had(songs):
    gaps = np.diff(_kicks(_score(bpm=108), songs))
    assert np.median(gaps) == pytest.approx(60 / 108, abs=0.004), gaps[:6]
    assert np.median(np.diff(_kicks(_score(), songs))) == pytest.approx(0.5, abs=0.004)
    from djai.lean.booth.run import load_songs

    score = _score(bpm=108, moves={"voice": [[1, -60]], "music": [[1, -60]]})
    y = engine.render(score, load_songs(score, songs), limit=False).audio[2 * BAR:6 * BAR, 0]
    s = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    assert np.argmax(s) * RATE / len(y) == pytest.approx(55, abs=1.0)                 # beat and bass keep their pitch


@pytest.mark.parametrize("play, words", [({"bpm": 300}, "from 50 to 200"), ({"bpm": 100, "time": 2}, "not both"),
                                         ({"bpm": 60}, "times its speed")])
def test_an_own_tempo_that_cannot_be_played_is_refused_in_words(songs, play, words):
    from djai.lean.booth.run import load_songs

    score = _score(**play)
    refused, _ = sc.check(score, load_songs(score, songs), RATE)
    assert refused and words in refused[0], refused
    moving = {**_score(bpm=110), "tempo": [[1, 120], [5, 126]]}
    assert "one tempo" in sc.check(moving, load_songs(moving, songs), RATE)[0][0]


def test_alone_it_passes_and_over_a_deck_on_the_grid_the_drift_is_found(songs, tmp_path):
    alone = rehearse.rehearse(_score(bpm=108), songs, 3, 7, cache=tmp_path)
    assert "refused" not in alone, alone["text"]
    failed = {f["name"] for f in alone["findings"] if f["judged"] and not f["passed"] and not f["advisory"]}
    assert failed == set(), (failed, alone["text"])
    score = _score(bpm=112)
    score["plays"].append({"id": "b", "song": "02", "from": 1, "at": 3, "bars": 6})
    both = rehearse.rehearse(score, songs, 3, 7, cache=tmp_path)
    assert "kicks" in " ".join(p["what"] for p in both["problems"]), both["text"]
