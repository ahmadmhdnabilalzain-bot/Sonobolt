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


def test_a_tempo_that_rises_over_bars_is_heard_to_rise(songs):
    score = _score(bpm=[[1, 104], [3, 104], [7, 130], [9, 130]])
    kicks = _kicks(score, songs)
    gaps = dict(zip(np.round(kicks[:-1] / (BAR / RATE)).astype(float), np.diff(kicks)))
    assert gaps[1.0] == pytest.approx(60 / 104, abs=0.006) and gaps[7.0] == pytest.approx(60 / 130, abs=0.006), gaps
    middle = [g for bar, g in sorted(gaps.items()) if 2 <= bar <= 6]
    assert all(a >= b - 0.003 for a, b in zip(middle, middle[1:])) and middle[0] > middle[-1] + 0.08
    from djai.lean.booth.run import load_songs

    for wrong, words in (({"bpm": [[3, 100], [2, 120]]}, "rising bars"), ({"bpm": [[1, 100], [8, 120]], "loop": 2}, "no loop")):
        assert words in sc.check(_score(**wrong), load_songs(_score(), songs), RATE)[0][0]


def test_a_bend_pushes_the_record_on_and_it_stays_there(songs):
    plain = _kicks(_score(), songs)
    bent = _kicks(_score(bend=[{"at": 3, "beats": 4, "percent": 5}]), songs)
    n = min(len(plain), len(bent))
    off = 1000 * (bent[:n] - plain[:n])
    before, after = off[plain[:n] < 3.8], off[plain[:n] > 6.2]                 # the bend lasts from 4 s to 6 s
    assert np.abs(before).max() < 3 and np.median(after) == pytest.approx(-100, abs=6), off     # 5 % of 2 s earlier
    from djai.lean.booth.run import load_songs

    for wrong, words in (([{"at": 3, "beats": 4, "percent": 40}], "up to 16"), ([{"at": 3, "beats": 32, "percent": 5}], "up to 16"),
                         ([{"at": 3, "percent": 5}], "bend is")):
        assert words in sc.check(_score(bend=wrong), load_songs(_score(), songs), RATE)[0][0]


def test_a_fade_can_keep_the_whole_track_with_its_long_lead_in(tmp_path):
    from djai.lean.booth.run import load_songs

    _folder(tmp_path / "01", "01")
    lead = 3 * BAR                                                             # three bars of song before bar 1
    for name in ("mix", "drums", "bass", "vocals", "other", "instrumental", "beat_bass"):
        x = np.load(tmp_path / "01" / f"{name}.npy")
        head = np.zeros((lead, 2), x.dtype)
        head[1000:1400] = 0.5 if name in ("mix", "drums", "instrumental", "beat_bass") else 0
        np.save(tmp_path / "01" / f"{name}.npy", np.concatenate((head, x)))
    import json

    record = json.loads((tmp_path / "01" / "song.json").read_text())
    (tmp_path / "01" / "song.json").write_text(json.dumps({**record, "beat0": lead}))
    score = {"bars": 24, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": -2, "at": 1, "bars": 19}]}
    songs = load_songs(score, tmp_path)
    assert not sc.check(score, songs, RATE)[0], sc.check(score, songs, RATE)[0]
    out = engine.render(score, songs, limit=False).audio
    assert np.abs(out[900:1500]).max() > 0.1                                   # the first sound of the file is there
    too_far = {**score, "plays": [{**score["plays"][0], "from": -3}]}
    assert "its file runs from bar -2" in sc.check(too_far, songs, RATE)[0][0]
