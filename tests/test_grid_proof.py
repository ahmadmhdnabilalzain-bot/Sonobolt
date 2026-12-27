"""tools/qa/grid_proof.py: the grid is judged on drum attacks, the tracker only speaks where there are none (synthetic)."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("grid_proof", Path(__file__).parents[1] / "tools/qa/grid_proof.py")
gp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gp)
BPM, PER, FIRST, BEATS = 105.0, 60 / 105, 0.01, 192
STRAIGHT = FIRST + np.arange(BEATS) * PER
DUR = FIRST + BEATS * PER


def heard(t, late=0.0):
    rng = np.random.default_rng(1)
    return np.round((t + late + rng.normal(0, .004, len(t))) / .02) * .02      # the tracker's 20 ms steps


def audio(kicks, hats):
    """Kicks and eighth-note hats with known starts."""
    x, rng = np.zeros(int((DUR + 1) * gp.SR)), np.random.default_rng(2)
    n = np.arange(int(gp.SR * 0.12)) / gp.SR
    for times, hit, level in ((kicks, np.sin(2 * np.pi * 55 * n) * np.exp(-n / 0.05), 1.0),
                              (hats, rng.standard_normal(len(n)) * np.exp(-n / 0.015), 0.4)):
        for t in times:
            a = int(round(t * gp.SR))
            x[a:a + len(n)] += level * hit
    return x


def run(at, tracker=None, drums=None):
    """Judge a song whose beats really are at ``at``; ``drums`` masks the beats that have hits."""
    keep = np.ones(len(at), bool) if drums is None else drums
    hats = np.sort(np.r_[at[keep], at[keep] + PER / 2])
    t = heard(at) if tracker is None else tracker
    return gp.judge(t, t[::4], gp.drum_attacks(audio(at[keep], hats)), BPM, FIRST, DUR)


def test_a_clean_file_is_ok():
    r = run(STRAIGHT)
    assert r["verdict"] == "GRID OK", r["why"]
    assert abs(r["drums"]["kinds"]["kick"]["all"][1]) < 5 and abs(r["drums"]["kinds"]["hat"]["all"][1]) < 5


@pytest.mark.parametrize("at", [
    STRAIGHT + np.linspace(0, .06, BEATS),                       # drifting
    STRAIGHT + .03,                                              # late by 30 ms
    STRAIGHT + PER / 2,                                          # half a beat off
    STRAIGHT + np.where(np.arange(BEATS) >= BEATS // 2, .04, 0),  # a jump in the middle
], ids=["drift", "late", "half-beat", "jump"])
def test_faults_in_the_drums_are_off(at):
    assert run(at)["verdict"] == "GRID OFF"


def test_a_tracker_that_is_late_does_not_fail_good_drums():
    r = run(STRAIGHT, tracker=heard(STRAIGHT, late=.03))
    assert r["verdict"] == "GRID OK" and 20 < r["late_ms"] < 40
    assert not r["tracker"]["ok"]                                # and it is still printed as it is
    assert "tracker differs" in r["why"][0]                      # ... and the OK says that it differs


def test_a_tracker_on_the_grid_does_not_excuse_late_drums():
    assert run(STRAIGHT + .03, tracker=heard(STRAIGHT))["verdict"] == "GRID OFF"


MIDDLE = ~((np.arange(BEATS) >= 64) & (np.arange(BEATS) < 128))


def test_a_drumless_middle_is_named_and_needs_the_tracker():
    good = run(STRAIGHT, drums=MIDDLE)
    assert good["verdict"] == "GRID OK", good["why"]
    (a, b), = good["drums"]["gaps"]
    assert abs(a - STRAIGHT[64]) < PER and abs(b - STRAIGHT[128]) < 2 * PER
    off = heard(STRAIGHT + np.where(MIDDLE, 0, .08))
    assert run(STRAIGHT, tracker=off, drums=MIDDLE)["verdict"] == "NOT PROVEN"
    late = heard(STRAIGHT, late=.03)                              # a constant lateness is measured where drums are
    assert run(STRAIGHT, tracker=late, drums=MIDDLE)["verdict"] == "GRID OK"


def test_hardly_any_drums_proves_nothing():
    assert run(STRAIGHT, drums=np.arange(BEATS) < 32)["verdict"] == "NOT PROVEN"


def test_one_band_off_and_the_other_on_is_never_a_pass():
    x = audio(STRAIGHT, np.sort(np.r_[STRAIGHT, STRAIGHT + PER / 2]) + .022)
    r = gp.judge(heard(STRAIGHT), heard(STRAIGHT[::4]), gp.drum_attacks(x), BPM, FIRST, DUR)
    assert r["verdict"] == "NOT PROVEN" and r["drums"]["split"] and not r["drums"]["off"]


def test_scattered_sounds_without_drums_are_not_drum_hits():
    at = np.random.default_rng(3).uniform(-.1, .1, BEATS)
    x = audio(STRAIGHT[MIDDLE], STRAIGHT[MIDDLE]) + audio([], STRAIGHT[~MIDDLE] + at[~MIDDLE])
    r = gp.judge(heard(STRAIGHT), heard(STRAIGHT[::4]), gp.drum_attacks(x), BPM, FIRST, DUR)
    assert r["verdict"] == "GRID OK" and len(r["gaps"]) == 1, r["why"]


def test_near_silence_has_nothing_to_prove():
    x = audio(STRAIGHT[:160], STRAIGHT[:160])
    args = heard(STRAIGHT[:160]), heard(STRAIGHT[:160:4]), gp.drum_attacks(x), BPM, FIRST, DUR
    assert gp.judge(*args)["verdict"] == "NOT PROVEN"
    r = gp.judge(*args, gp.quiet_in(x))
    assert r["verdict"] == "GRID OK" and r["silent"], r["why"]


def test_best_grid_takes_fractional_tempos():
    for bpm in (93.5, 105.0, 129.976):
        t = FIRST + np.arange(400) * 60 / bpm
        assert abs(gp.best_grid(heard(t))[0] - bpm) < .02


def test_a_bar_that_starts_elsewhere_is_named():
    m = gp.against_grid(STRAIGHT, np.r_[STRAIGHT[::4], STRAIGHT[42]], BPM, FIRST)
    assert m["ok"] and m["wrong_bars"] == [(11, 3)]


def test_a_check_that_was_not_judged_is_not_listed_as_failed():
    checks = [{"name": "a", "passed": True, "judged": True}, {"name": "b", "passed": False, "judged": True},
              {"name": "c", "passed": False, "judged": False}]
    assert gp.build_checks(checks) == "   failed build checks ['b'], not judged ['c']"

