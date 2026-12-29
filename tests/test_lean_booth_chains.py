"""Saved effect chains, an effect on the crossfader, chosen drop and rise samples, flanger feedback, phaser hold and the
shortest loop and roll (SONOBOLT-VS-PRO), on made sounds."""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.booth import chains, engine, run, score as sc, workshop
from test_lean_booth_controls import BAR, RATE, _noise, _tones
from test_lean_booth_fx_last import BEAT, START, STOP, _fx, _run, _noise as _hiss


def _songs():
    return {"01": _tones("01", bars=16), "02": _noise()}


def _score(**play):
    return {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8, **play}]}


def _render(score):
    return engine.render(score, _songs(), limit=False).audio


def test_a_chain_by_name_is_its_effects_in_order():
    named = chains.expand(_score(fx=[{"chain": "dub", "at": 3, "beats": 8}]), None)["plays"][0]["fx"]
    assert [(i["kind"], i["at"], i["beats"]) for i in named] == [("delay.dub", 3, 8), ("filter.sweep", 3, 8)]
    written = _score(fx=[{"kind": "delay.dub", "at": 3, "beats": 8}, {"kind": "filter.sweep", "at": 3, "beats": 8}])
    assert np.array_equal(_render(_score(fx=[{"chain": "dub", "at": 3, "beats": 8}])), _render(written))
    for name in chains.BUILT_IN:                                    # every built-in one can be played
        _render(_score(fx=[{"chain": name, "at": 3, "beats": 4}]))


def test_the_dj_saves_a_chain_and_plays_it(tmp_path):
    said = workshop.make([{"chain": "mine", "fx": [{"kind": "slice.gate", "every": 0.5}]}], tmp_path)
    assert "saved the chain mine" in said
    out = chains.expand(_score(fx=[{"chain": "mine", "at": 2, "beats": 4}]), tmp_path)
    assert out["plays"][0]["fx"] == [{"kind": "slice.gate", "every": 0.5, "at": 2, "beats": 4}]
    for bad in ([{"kind": "no.such"}], [{"kind": "slice.gate", "at": 3}], []):
        assert "saved" not in workshop.make([{"chain": "bad", "fx": bad}], tmp_path)
    with pytest.raises(ValueError, match="no effect chain"):
        chains.expand(_score(fx=[{"chain": "bad", "at": 2, "beats": 4}]), tmp_path)


def test_one_crossfader_move_rides_an_effect_on_the_play_it_leaves():
    score = _score()
    score["plays"].append({"id": "b", "song": "02", "from": 1, "at": 1, "bars": 8})
    score["crossfader"] = [{"a": "a", "b": "b", "points": [[3, 0], [5, 1]], "curve": "blend",
                            "fx": [{"kind": "filter.sweep"}]}]
    out = chains.expand(score, None)
    assert out["plays"][0]["fx"] == [{"kind": "filter.sweep", "amount": [[3.0, 0.0], [5.0, 1.0]], "at": 3.0, "beats": 8.0}]
    assert "fx" not in out["plays"][1] and "fx" not in out["crossfader"][0]
    assert not sc.check(out, _songs(), RATE)[0]
    plain = {**score, "crossfader": [{k: v for k, v in score["crossfader"][0].items() if k != "fx"}]}
    with_fx, without = _render(score), _render(plain)
    assert not np.allclose(with_fx[2 * BAR:4 * BAR], without[2 * BAR:4 * BAR], atol=0.01)
    assert np.allclose(with_fx[:BAR], without[:BAR], atol=1e-4)


def test_a_build_drops_into_the_chosen_sample_and_rises_on_it():
    hit = {"song": "02", "part": "mix", "from": 1, "beats": 1}
    score = _score(fx=[{"kind": "macro.build", "at": 3, "beats": 8, "drop": hit, "rise": {**hit, "up": 3}}])
    out = chains.expand(score, None)
    assert out["shots"][0]["at"] == [5.0] and "drop" not in out["plays"][0]["fx"][0]
    rise = out["shots"][1:]
    assert [len(s["at"]) for s in rise] == [4, 4, 8] and [s.get("key", 0) for s in rise] == [0, 2, 3]
    assert rise[0]["at"][0] == 3 and rise[-1]["at"][-1] < 5 and not sc.check(out, _songs(), RATE)[0]
    at_drop = slice(4 * BAR, 4 * BAR + RATE // 4)
    assert np.abs(_render(score)[at_drop] - _render(_score())[at_drop]).max() > 0.1


def test_a_drop_may_take_a_song_nothing_else_does(tmp_path):
    from test_lean_booth_censor import _folder
    _folder(tmp_path, "01"), _folder(tmp_path, "07")
    score = _score(fx=[{"kind": "macro.build", "at": 3, "beats": 8, "drop": {"song": "07", "part": "mix", "from": 1, "beats": 1}}])
    assert sorted(run.load_songs(score, tmp_path)) == ["01", "07"]
    assert run.run(score, tmp_path, tmp_path / "out") != run.REFUSED


def test_flanger_feedback_sharpens_the_sweep_and_holds_in_any_chunks():
    x = _hiss(48)
    plain, turned = (_run(_fx("mod.flanger", freeze=1, feedback=f), x) for f in (0.0, 0.8))
    def ripple(y):
        power = np.abs(np.fft.rfft(y[START:STOP, 0])) ** 2
        power = np.convolve(power, np.ones(20) / 20, "same")[200:4000]
        return np.percentile(power, 95) / np.percentile(power, 5)
    assert ripple(turned) > 1.6 * ripple(plain)
    assert np.array_equal(turned[:START], x[:START]) and np.array_equal(turned[STOP:], x[STOP:])
    for chunk in (997, 64):
        assert np.allclose(_run(_fx("mod.flanger", freeze=1, feedback=0.8), x, chunk=chunk), turned, atol=1e-6)


@pytest.mark.parametrize("kind", ["mod.barber", "mod.flanger"])
def test_the_phaser_and_the_flanger_can_be_held_and_pulsed(kind):
    tone = np.repeat((0.3 * np.sin(2 * np.pi * 800 * np.arange(12 * BEAT) / RATE))[:, None], 2, 1)

    def levels(**set_):                                             # dB, one reading every 46 ms
        y = _run(_fx(kind, every=2, **set_), tone)[START + BEAT // 4:STOP, 0]
        return np.array([20 * np.log10(np.sqrt(np.mean(y[i:i + 2048] ** 2))) for i in range(0, len(y) - 2048, 2048)])

    assert levels().std() > 1.0                                     # it sweeps
    assert levels(freeze=1).std() < 0.1                             # held
    stepped = np.abs(np.diff(levels(step=1.0)))
    assert stepped.max() > 1.0 and np.median(stepped) < 0.1          # it jumps and stands


def test_a_loop_of_a_64th_of_a_beat_and_a_roll_of_a_512th():
    songs = _songs()
    assert not sc.check(_score(loop=1 / 256, bars=1), songs, RATE)[0]
    assert "64th" in sc.check(_score(loop=1 / 300), songs, RATE)[0][0]
    out = _render(_score(loop=1 / 256, bars=1))
    assert np.abs(out[RATE // 2:RATE]).max() > 0.05
    x = _hiss(12)
    rolled = _run(_fx("slice.roll", size=1 / 512), x)[START + 2000:START + 6000, 0]
    period = int(round(BEAT / 512))
    assert np.corrcoef(rolled[:-period], rolled[period:])[0, 1] > 0.9
