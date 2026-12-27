"""The planted-fault set, on a made-up voice: every fault can be measured back and the report scores pairs."""
import numpy as np
import pytest

from tools.dj_ear import build, kinds, listen, planted, verify

VOICE = [np.concatenate((np.sin(2 * np.pi * (180 + 7 * i) * np.arange(planted.RATE) / planted.RATE),
                         np.zeros(int(planted.PAUSE_S * planted.RATE)))).astype(np.float32) for i in range(10)]


def test_the_set_has_every_cell_and_names_that_say_nothing():
    specs = planted.specs()
    assert len(specs) == 120 and sum(s.fault is None for s in specs) == 40
    assert {sum((s.fault, s.strength) == (f, k) for s in specs) for f in planted.FAULTS for k in planted.STRENGTHS} == {8}
    assert [s.name for s in specs] == [f"E{n:03d}" for n in range(1, 121)]


@pytest.mark.parametrize("strength", planted.STRENGTHS)
@pytest.mark.parametrize("fault", planted.FAULTS)
def test_each_fault_is_in_the_file_as_asked(fault, strength):
    spec = planted.Spec("T", 3, fault, strength, 120, 4)
    facts = verify.measure(spec, VOICE)
    assert facts["ok"], facts


def test_a_clean_file_is_its_own_twin():
    assert verify.measure(planted.Spec("T", 3, None, None, 120, 4), VOICE)["ok"]


def test_a_check_that_also_fails_on_the_twin_finds_nothing():
    rows = [{"name": "a", "fault": "off_beat", "strength": "clear", "fails": ["gaps", "loud"], "twin_fails": ["loud"],
             "measured": {"ok": True}},
            {"name": "b", "fault": "off_beat", "strength": "clear", "fails": ["loud"], "twin_fails": ["loud"],
             "measured": {"ok": True}},
            {"name": "c", "fault": None, "strength": None, "fails": ["loud"], "measured": {"ok": False}}]
    got = build.report(rows)
    assert got["cells"]["off_beat clear"] == {"files": 2, "found": 1, "missed": 1, "by": {"gaps": 1}}
    assert got["clean"]["false_alarms"] == 1 and got["not_verified"] == ["c"]


def test_the_pass_mark():
    rows = [{"name": f"f{i}", "fault": "cut_word", "fault_bar": 9} for i in range(10)]
    rows += [{"name": f"c{i}", "fault": None} for i in range(10)]
    answers = {f"f{i}": listen.read('{"fault":"cut_word","bar":10}') for i in range(7)}
    answers |= {f"c{i}": listen.read('{"fault":"clean","bar":0}') for i in range(9)}
    got = listen.mark(rows, answers)
    assert got["passed"] and got["named"] == 7 and got["false_alarms"] == 1
    assert not listen.mark(rows, answers | {"c0": listen.read("nonsense")})["passed"]


def test_listener_only_faults_change_what_they_say_and_are_marked_per_kind():
    t = np.arange(planted.RATE) / planted.RATE
    x = np.stack([np.sin(2 * np.pi * 330 * t) * 0.2 + np.sin(2 * np.pi * 1000 * t) * 0.2] * 2, axis=1)
    assert kinds.band_db(kinds.boost(x, (200, 500)), (200, 500)) - kinds.band_db(x, (200, 500)) > 1.0
    assert not np.allclose(kinds.robot(x), x, atol=0.05)
    bar = planted.RATE
    y = np.arange(2 * bar, dtype=float)[:, None] / (2 * bar)
    z = kinds.scramble(np.repeat(y, 2, axis=1), 0, bar)
    assert z[bar // 8, 0] == pytest.approx(y[bar // 2 + bar // 8, 0]) and np.array_equal(z[bar:, 0], y[bar:, 0])
    rows = [{"name": f"K{i}", "kind": "muddy", "faulty": i < 10} for i in range(20)]
    answers = {r["name"]: r["faulty"] for r in rows}
    assert kinds.mark(rows, answers)["muddy"]["passed"]
    assert not kinds.mark(rows, {r["name"]: True for r in rows})["muddy"]["passed"]
    assert kinds.read('x {"answer":"Yes"}') is True and kinds.read("maybe") is None
