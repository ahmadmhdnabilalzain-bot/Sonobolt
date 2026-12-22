"""The comparison with the reference intros, on synthetic audio whose levels are known."""

import json
from functools import partial

import numpy as np
import pytest
from scipy.signal import butter, sosfreqz

import test_lean_groove_build as build_tests
from djai.lean import groove_build, reference_match
from djai.lean.reference_match import MEASURE_RATE, REFERENCES, compare

stubs, song = build_tests.stubs, build_tests.song  # the stubbed groove build

RATE = 44100
BPM = 120.0
BAR_S = 2.0
TONES = (80.0, 1000.0, 8000.0)  # Hz; whole cycles per bar
AMPS = (0.2, 0.2, 0.05)


def _audio(gains_db, lead_s=0.0, rate=RATE):
    """One bar per row of ``gains_db``: the gain of each of ``TONES`` in that bar. Mono."""
    t = np.arange(int(BAR_S * rate)) / rate
    bars = [sum(a * 10 ** (g / 20) * np.sin(2 * np.pi * f * t) for f, a, g in zip(TONES, AMPS, row))
            for row in gains_db]
    return np.concatenate([np.zeros(int(lead_s * rate)), *bars])


def _expected_powers(gains_db, order, kind, cutoff):
    """What a band holds in each bar, from the filter's frequency response alone."""
    sos = butter(order, cutoff, kind, fs=MEASURE_RATE, output="sos")
    response = np.abs(sosfreqz(sos, worN=np.array(TONES), fs=MEASURE_RATE)[1]) ** 2
    amps = np.array(AMPS) * 10 ** (np.array(gains_db) / 20)
    return (amps**2 / 2 * response).sum(axis=1)


def _e(powers, a, c):
    return 10 * np.log10(powers[a:c].mean())


def _varied_song():
    """24 bars with a different level step for every measure: (low, mid, high) gain per bar."""
    intro = [(1, 0, -2)] * 3 + [(2, 1, -1)] + [(1, 0, -2)] * 2 + [(4, 3, 1), (2.5, 2, 0)]
    return intro + [(0, 1, 1)] * 8 + [(3, 4, 2)] * 8


def test_every_measure_has_the_value_the_filters_predict():
    gains = _varied_song()
    full = _expected_powers(gains, 2, "highpass", 60.0)
    low = _expected_powers(gains, 4, "lowpass", 120.0)
    high = _expected_powers(gains, 4, "highpass", 5000.0)
    bars = 10 * np.log10(full[:8])
    expected = {
        "intro_vs_next": _e(full, 0, 8) - _e(full, 8, 16),
        "intro_vs_fullest": _e(full, 0, 8) - max(_e(full, i, i + 8) for i in range(8, 17)),
        "uneven": np.abs(bars[:6] - np.median(bars[:6])).max(),
        "last_bar": bars[7] - np.median(bars[:6]),
        "low_vs_next": _e(low, 0, 8) - _e(low, 8, 16),
        "high_vs_next": _e(high, 0, 8) - _e(high, 8, 16),
        "low_share": _e(low, 0, 8) - _e(full, 0, 8),
        "high_share": _e(high, 0, 8) - _e(full, 0, 8),
    }

    result = compare(_audio(gains, lead_s=0.25), RATE, BPM, 0.25)

    assert set(result["measures"]) == set(expected) == set(REFERENCES)
    for name, value in expected.items():
        assert result["measures"][name]["value"] == pytest.approx(value, abs=0.2), name
    assert result["measured_at_hz"] == 22050


def test_the_fullest_window_is_looked_for_only_in_the_first_40_bars():
    gains = [(0, 0, 0)] * 40 + [(12, 12, 12)] * 8

    value = compare(_audio(gains), RATE, BPM, 0.0)["measures"]["intro_vs_fullest"]["value"]

    assert value == pytest.approx(0.0, abs=0.2)


@pytest.mark.parametrize("intro_db,inside", [(-6.0, False), (0.0, True)])
def test_an_intro_under_the_song_is_outside_and_an_even_one_inside(intro_db, inside):
    result = compare(_audio([(intro_db,) * 3] * 8 + [(0, 0, 0)] * 8), RATE, BPM, 0.0)

    row = result["measures"]["intro_vs_next"]
    assert row["value"] == pytest.approx(intro_db, abs=0.2)
    assert row["inside"] is inside
    assert ("intro_vs_next" in result["summary"]["outside"]) is not inside
    assert ("below" in row["why"]) is not inside
    assert result["summary"]["inside"] + len(result["summary"]["outside"]) == result["summary"]["measured"] == 8


def test_only_too_much_unevenness_counts():
    even = compare(_audio([(0, 0, 0)] * 16), RATE, BPM, 0.0)["measures"]["uneven"]

    assert even["value"] < REFERENCES["uneven"].low and even["inside"] is True


def test_stereo_is_read_as_the_mean_of_its_channels():
    mono = _audio(_varied_song())
    stereo = np.stack([mono * 1.5, mono * 0.5], axis=1)

    assert compare(stereo, RATE, BPM, 0.0) == compare(mono, RATE, BPM, 0.0)


def test_a_short_file_cannot_be_compared_with_what_follows():
    result = compare(_audio([(0, 0, 0)] * 12), RATE, BPM, 0.0)

    for name in ("intro_vs_next", "intro_vs_fullest", "low_vs_next", "high_vs_next"):
        row = result["measures"][name]
        assert (row["value"], row["inside"]) == (None, None)
        assert "cannot be measured: the file has 12 whole bars and 16 are needed" in row["why"]
    assert result["summary"]["measured"] == 4  # the intro's own shape is still there to read


@pytest.mark.parametrize(
    "audio,bpm,first_beat_s,reason",
    [
        (np.zeros((RATE * 40, 2)), BPM, 0.0, "silent"),
        (np.full(RATE * 40, np.nan), BPM, 0.0, "not numbers"),
        (np.zeros(0), BPM, 0.0, "no audio"),
        (np.ones(RATE), BPM, 0.0, "whole bars"),
        (np.ones(RATE), 0.0, 0.0, "not usable"),
        (np.ones(RATE), BPM, float("nan"), "not usable"),
    ],
)
def test_what_cannot_be_measured_says_why(audio, bpm, first_beat_s, reason):
    result = compare(audio, RATE, bpm, first_beat_s)

    assert result["summary"] == {"inside": 0, "measured": 0, "outside": [], "not_measured": list(REFERENCES)}
    for row in result["measures"].values():
        assert row["inside"] is None and reason in row["why"]
    json.dumps(result, allow_nan=False)


def test_the_table_shows_numbers_and_measures_and_no_names(tmp_path, capsys):
    result = compare(_audio([(-6, -6, -6)] * 8 + [(0, 0, 0)] * 8), RATE, BPM, 0.0)
    reports = {
        "07 - Some Artist - Some Title_qa.json": {"song": "07 - Some Artist - Some Title.wav",
                                                  "reference_match": result},
        "Untitled Tune_qa.json": {"song": "Untitled Tune.wav", "output": {"name": "12 - Intro.mp3"},
                                  "reference_match": {"error": "OSError: /x/Untitled Tune.mp3"}},
        "Refused Song_qa.json": {"song": "Refused Song.wav"},
    }
    for name, report in reports.items():
        (tmp_path / name).write_text(json.dumps(report), encoding="utf-8")
    (tmp_path / "33 - Broken Name_qa.json").write_text("{", encoding="utf-8")

    assert reference_match.main([str(tmp_path)]) == 0

    out = capsys.readouterr().out
    assert "intro_vs_next -6.00" in out and "12    -" in out and "comparison failed: OSError" in out
    assert "33    -       unreadable report" in out
    assert reference_match._number(tmp_path / "7 Rings_qa.json", {}) == "?"  # a digit of a title is not a number
    for word in ("Artist", "Title", "Tune", "Refused", "Broken", "Intro.mp3"):
        assert word not in out


# ---------------------------------------------------------------- in the build


def test_the_build_puts_the_comparison_in_the_report(stubs, song, tmp_path):
    rep = build_tests._run(song, tmp_path)

    assert set(rep["reference_match"]["measures"]) == set(REFERENCES)
    saved = json.loads((tmp_path / "out" / "09 - tune_qa.json").read_text(encoding="utf-8"))
    assert saved["reference_match"] == rep["reference_match"]


def _raise(*args, **kwargs):
    raise RuntimeError("broken comparison")


@pytest.mark.parametrize("failing", [[], ["intro_steady"]])
def test_a_broken_comparison_changes_nothing_else(stubs, song, tmp_path, monkeypatch, failing):
    stubs.failing = lambda shape, window: failing
    run = partial(build_tests._run, song)
    healthy = run(tmp_path / "healthy")
    monkeypatch.setattr(reference_match, "compare", _raise)

    broken = run(tmp_path / "broken")

    assert broken["reference_match"] == {"error": "RuntimeError: broken comparison"}
    for key in ("status", "reason", "checks", "warnings", "chosen"):
        assert broken[key] == healthy[key], key
    line = next(t for t in broken["trace"] if t["stage"] == "reference_match")
    assert line["decision"] == "not compared"
    assert groove_build.format_build(broken)
