"""The plain facts the DJ is told (``booth.facts``) held against the engine, so that the two cannot drift apart."""
from __future__ import annotations

import pytest

pytest.importorskip("scipy")
pytest.importorskip("pyloudnorm")

from djai.lean import fx as transition_sounds  # noqa: E402
from djai.lean import scratch as S  # noqa: E402
from djai.lean.booth import dj, facts, fx_delay, fx_registry, fx_slice, score, turntable  # noqa: E402

from dj_drill.core import Heard, base, play, with_play  # noqa: E402
from dj_drill.songs import RATE, songs  # noqa: E402

EFFECTS = fx_registry.effects()


@pytest.fixture(scope="module")
def made():
    return songs()


def refused(answer, made) -> str:
    return "; ".join(score.check(score.own_tempo(answer), made, RATE)[0])


def test_the_facts_are_in_what_he_is_told():
    brief = dj.system()
    assert facts.manual(EFFECTS, score.KINDS, score.MEANT) in brief and facts.scratches() in brief


@pytest.mark.parametrize("kind", sorted(EFFECTS))
def test_every_setting_of_every_effect_has_a_meaning(kind):
    for name in EFFECTS[kind].params:
        assert facts.meaning(kind, name)


def test_no_meaning_is_left_for_a_setting_that_is_gone():
    real = {n for e in EFFECTS.values() for n in e.params} | {f"{k}.{n}" for k, e in EFFECTS.items() for n in e.params}
    real |= {f"{k.split('.')[0]}.{n}" for k, e in EFFECTS.items() for n in e.params}
    assert not set(facts.SETTINGS) - real


def test_every_numbered_rhythm_and_variant_is_listed():
    text = facts.manual(EFFECTS, score.KINDS, score.MEANT)
    assert all(p in text for p in fx_slice.PATTERNS)
    assert EFFECTS["slice.chop"].params["pattern"].high == len(fx_slice.PATTERNS)
    assert EFFECTS["delay.taps"].params["pattern"].high == len(fx_delay.TAPS)
    for kind in score.KINDS:
        family = [p for p in transition_sounds.PRESETS if p.family == kind]
        row = next(line for line in facts.variants(score.KINDS).splitlines() if line.startswith(f"- {kind}:"))
        assert family and row.count(";") == len(family) - 1


@pytest.mark.parametrize("name", list(S.TECHNIQUES))
def test_the_beats_told_for_a_scratch_are_the_beats_the_turntable_plays(name):
    told = facts.pattern_beats(name)
    alone = turntable._pattern({"pattern": name, "beats": 1}, 120.0, RATE, [])[1]["parts"]
    assert S.TECHNIQUES[name].steps == 4 or [p["technique"] for p in alone if p["repeats"]] == ["release"]
    for beats in (2, 3, 4, 5, 7, 8):
        try:
            turntable._pattern({"pattern": name, "beats": beats}, 120.0, RATE, [])
            plays = True
        except turntable.Refused:
            plays = False
        assert plays == (beats in told), (name, beats, told)


def test_every_scratch_is_told_with_its_figure():
    text = facts.scratches()
    for name in S.TECHNIQUES:
        assert f"- {name} ({S.TECHNIQUES[name].steps / 4:g}): {facts.scratch_figure(name)}" in text
    for name in S.PHRASES:
        assert f"- {name} (" in text


def test_an_effect_on_a_play_lies_inside_it(made):
    play_ends_at_17 = base(plays=[{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 16,
                                   "fx": [{"kind": "slice.roll", "at": 17, "beats": 4}]}])
    assert "within mix bars" in refused(play_ends_at_17, made)


def test_a_tail_is_cut_at_the_end_of_the_mix(made):
    one = {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8, "echo_beats": 0.75, "echo_feedback": 0.8,
           "moves": {"echo": [[8, -60], [8, 0]]}}
    short, long = Heard(base(bars=8, plays=[one]), made), Heard(base(bars=12, plays=[one]), made)
    assert len(short.mono) <= short.frame(9) and long.db(9, 10) > -60


def test_stops_makes_no_silence(made):
    assert Heard(base(stops=[[5, 6]]), made).db(5, 6) == pytest.approx(Heard(base(), made).db(5, 6), abs=0.01)


def test_time_2_needs_wide_unless_the_speed_still_fits(made):
    halved = with_play("a", time=2)
    assert refused(halved, made)
    play(halved, "a")["wide"] = True
    assert not refused(halved, made)


def test_the_master_takes_fx(made):
    assert not refused(base(master={"fx": [{"kind": "slice.roll", "at": 9, "beats": 4}]}), made)


def test_the_reverb_comes_back_6_db_down_and_eq_splits_where_told():
    import inspect

    from djai.lean.booth import engine
    from djai.lean.daw.devices import DJEQ3

    assert "fader=-6.0" in inspect.getsource(engine._sends)
    split = inspect.signature(DJEQ3).parameters
    assert (split["low_hz"].default, split["high_hz"].default) == (150.0, 2500.0)


def test_the_master_order_told_is_the_order_built():
    import inspect

    from djai.lean.booth import engine

    body = inspect.getsource(engine._master)
    marks = ['"colour"', '"fx"', "Compressor(", "DJEQ3(", 'Filter(c', '"echo" in moves', '"reverb" in moves', "master.fader"]
    assert [body.index(m) for m in marks] == sorted(body.index(m) for m in marks)
