"""The one insert point for effects (DJAI-576): a registered effect goes on a play, a part, a shot, a scratch and the mix, its
settings move, and what is wrong with it is refused in words."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import engine, fx_registry  # noqa: E402
from djai.lean.daw.devices import Device  # noqa: E402
from test_lean_booth_controls import BAR, RATE, _burst, _level, _score, _tones  # noqa: E402


class _Cut(Device):
    """A gain in dB from ``at`` for ``beats``."""

    def __init__(self, fx):
        self.db, self.first, self.last = fx.lane("db"), fx.start, fx.stop

    def process(self, x, a):
        t = np.arange(a, a + len(x))
        gain = np.where((t >= self.first) & (t < self.last), 10 ** (self.db.values(a, a + len(x)) / 20), 1.0)
        return x * gain[:, None]


@pytest.fixture(autouse=True)
def cut():
    fx_registry.effects()
    fx_registry.register("test.cut", _Cut, {"db": fx_registry.Param(-60, 0, -20)}, words="a test", tail_beats=1)
    yield
    del fx_registry._EFFECTS["test.cut"]


@pytest.fixture(scope="module")
def songs():
    return {"01": _tones(), "03": _burst()}


def _render(score, songs):
    refused, _ = engine.sc.check(score, songs, RATE)
    assert not refused, refused
    return engine.render(score, songs, limit=False).audio


def _item(**more):
    return {"kind": "test.cut", "at": 3, "beats": 4, **more}


def _db(out, plain, hz, at=2):
    part = slice(at * BAR + 2000, at * BAR + BAR - 2000)
    return 20 * np.log10(_level(out[part], hz) / _level(plain[part], hz) + 1e-9)


def test_an_effect_on_a_play_a_part_and_the_mix_acts_where_it_is_written(songs):
    plain = _render(_score(), songs)
    for score in (_score(fx=[_item()]), {**_score(), "master": {"fx": [_item()]}}):
        out = _render(score, songs)
        assert _db(out, plain, 55) == pytest.approx(-20, abs=0.3) and _db(out, plain, 1000) == pytest.approx(-20, abs=0.3)
        assert _db(out, plain, 55, at=4) == pytest.approx(0, abs=0.3)
    own = _render(_score(fx=[_item(part="voice")]), songs)
    assert _db(own, plain, 1000) == pytest.approx(-20, abs=0.3) and _db(own, plain, 55) == pytest.approx(0, abs=0.3)
    two = _render(_score(fx=[_item(), _item()]), songs)
    assert _db(two, plain, 55) == pytest.approx(-40, abs=0.5)                                  # a chain


def test_a_setting_moves_as_written(songs):
    plain = _render(_score(), songs)
    out = _render(_score(fx=[_item(db=[[3, 0], [4, -40]])]), songs)
    mid = slice(2 * BAR + BAR // 2 - 500, 2 * BAR + BAR // 2 + 500)
    assert 20 * np.log10(_level(out[mid], 55) / _level(plain[mid], 55)) == pytest.approx(-20, abs=1)


def test_an_effect_on_a_shot_and_a_scratch(songs):
    score = _score(moves={p: [[1, -60]] for p in ("drums", "bass", "voice", "melody")})
    score["shots"] = [{"song": "01", "part": "voice", "from": 1, "beats": 4, "at": [3]}]
    plain = _render(score, songs)
    score["shots"][0]["fx"] = [_item()]
    assert _db(_render(score, songs), plain, 1000) == pytest.approx(-20, abs=0.3)
    del score["shots"]
    score["scratches"] = [{"at": 3, "song": "01", "part": "voice", "cue_bar": 2,
                           "spec": {"pattern": "baby", "beats": 4}}]
    plain = _render(score, songs)
    score["scratches"][0]["fx"] = [_item()]
    assert np.abs(_render(score, songs)).max() < 0.2 * np.abs(plain).max()


def test_the_colour_effects_sound_the_same_through_the_registry(songs):
    settings = {"at": 3, "beats": 8, "amount": 0.7}
    old = _render(_score(colour=[{"kind": "flanger", "every": 2, **settings}]), songs)
    new = _render(_score(fx=[{"kind": "colour.flanger", "every": 2, **settings}]), songs)
    assert np.array_equal(old, new)


@pytest.mark.parametrize("item, words", [({"kind": "nothing"}, "kind is one of"), (_item(db=12), "db is from"),
                                         (_item(wet=1), "takes"), (_item(part="mc"), "part is one of"),
                                         (_item(at=8.9, beats=16), "within mix bars"), (_item(db=[[5, 0], [3, 0]]), "in order")])
def test_an_effect_that_cannot_be_played_is_refused_in_words(songs, item, words):
    refused, _ = engine.sc.check(_score(fx=[item]), songs, RATE)
    assert refused and words in refused[0]


def test_the_dj_reads_the_effects_in_the_manual():
    assert "- test.cut: a test (db -60 to 0, -20, can move)" in engine.sc.manual() and "colour.width" in engine.sc.manual()
