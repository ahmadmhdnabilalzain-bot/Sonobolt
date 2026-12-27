"""The booth's independent check: a clean synthetic mix passes every check, and each planted fault is caught."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import check  # noqa: E402

RATE, BEAT = 44100, 22050                           # 120 BPM
BAR, BARS = 4 * BEAT, 24
N = BARS * BAR
JOIN = (9, 13)                                      # deck 2 enters at bar 9, deck 1 leaves at bar 13


def _t(n):
    return np.arange(n) / RATE


def _drums(shift_ms=0.0):
    out, t = np.zeros(N), _t(int(0.12 * RATE))
    hit = 0.5 * np.sin(2 * np.pi * 70 * t) * np.exp(-t * 35) * np.minimum(t / 0.002, 1)
    for at in range(0, N - BAR // 2, BEAT):
        a = at + int(shift_ms / 1000 * RATE)
        out[a:a + len(t)] += hit
    return out


def _tone(hz, level):
    return level * np.sin(2 * np.pi * hz * _t(N))


def _window(x, from_bar, to_bar):
    """``x`` only between the two bar lines, faded over 10 ms."""
    out, a, b = np.zeros(N), (from_bar - 1) * BAR, (to_bar - 1) * BAR
    out[a:b] = x[a:b]
    n = int(0.01 * RATE)
    ramp = np.linspace(0, 1, n)
    if a:
        out[a:a + n] *= ramp
    if b < N:
        out[b - n:b] *= ramp[::-1]
    return out


def _mix(**faults):
    """Two decks. Clean: the basses hand over at bar 11, one voice at a time, the same chord, both on the grid."""
    drums1 = _window(_drums(), 1, JOIN[1])
    drums2 = _window(_drums(faults.get("flam_ms", 0.0)), JOIN[0], BARS + 1)
    bass1 = _window(_tone(55, 0.2), 1, faults.get("bass1_to", 11))
    bass2 = _window(_tone(55, 0.2), faults.get("bass2_from", 11), BARS + 1)
    voice1 = _window(_tone(400, 0.1), 2, faults.get("voice1_to", 8))
    voice2 = _window(_tone(500, 0.1), faults.get("voice2_from", 15), 22)
    chord = lambda root: sum(_tone(root * 2 ** (s / 12), 0.04) for s in (0, 4, 7))
    other1 = _window(chord(220.0), 1, JOIN[1])
    other2 = _window(chord(220.0 * 2 ** (faults.get("semitones", 0) / 12)), JOIN[0], BARS + 1)
    # the two decks' drums are the same kick, so the sum is halved where both play to keep one song's level
    both = np.ones(N)
    both[(JOIN[0] - 1) * BAR:(JOIN[1] - 1) * BAR] = 0.5
    channels = {"1.drums": drums1, "2.drums": drums2, "1.bass": bass1, "2.bass": bass2, "1.vocals": voice1,
                "2.vocals": voice2, "1.other": other1 * both, "2.other": other2 * both}
    mix = sum(channels.values()) - (1 - both) * (drums1 + drums2) * 1.0
    plan = {"bars": [k * BAR for k in range(BARS + 1)], "bpm": [120] * BARS,
            "decks": [{"song": "01", "from_bar": 1, "to_bar": JOIN[1]}, {"song": "02", "from_bar": JOIN[0], "to_bar": BARS + 1}],
            "joins": [{"from_bar": JOIN[0], "to_bar": JOIN[1]}]}
    return np.repeat(mix[:, None], 2, axis=1).astype(np.float32), plan, {k: v.astype(np.float32) for k, v in channels.items()}


def _run(mix, plan, channels):
    return {c.name: c for c in check.check_mix(mix, RATE, plan, channels)}


def _one(name, mix, plan, channels):
    """Only the check a fault is planted for: the clean control runs them all."""
    return getattr(check, f"check_{name}")(check._Mix(mix, RATE, plan, channels))


def test_the_clean_mix_passes_every_check():
    found = _run(*_mix())
    assert [c.name for c in found.values() if not (c.passed and c.judged)] == []
    assert len(found) == len(check.CHECKS)


@pytest.mark.parametrize("faults, name", [
    ({"flam_ms": 30.0}, "flam"),
    ({"bass2_from": 9, "bass1_to": 13}, "two_basses"),
    ({"voice1_to": 13, "voice2_from": 9}, "two_voices"),
    ({"semitones": 1}, "key_clash"),
    ({"voice1_to": 13}, "word_cut")])
def test_a_planted_fault_of_the_decks_is_caught(faults, name):
    got = _one(name, *_mix(**faults))
    assert got.judged and not got.passed and got.bar is not None


def test_hits_off_the_grid_are_caught():
    mix, plan, channels = _mix()
    plan["bars"] = [b + int(0.03 * RATE) for b in plan["bars"]]
    assert not _one("grid", mix, plan, channels).passed


@pytest.mark.parametrize("name, spoil", [
    ("hole", lambda x: x.__setitem__(slice(4 * BAR, 4 * BAR + BEAT), 0)),
    ("level_jump", lambda x: x.__setitem__(slice(16 * BAR, 17 * BAR), x[16 * BAR:17 * BAR] * 0.3)),
    ("song_level", lambda x: x.__setitem__(slice(12 * BAR, N), x[12 * BAR:] * 0.55)),
    ("click", lambda x: x.__setitem__(12 * BAR + 5, 0.9)),
    ("true_peak", lambda x: x.__setitem__(slice(3 * BAR + 100, 3 * BAR + 104), 1.0))])
def test_a_planted_fault_of_the_finished_audio_is_caught(name, spoil):
    mix, plan, channels = _mix()
    spoil(mix)
    got = _one(name, mix, plan, channels)
    assert got.judged and not got.passed


def test_without_channels_the_overlap_checks_are_not_judged_and_never_a_pass():
    mix, plan, _ = _mix()
    found = _run(mix, plan, None)
    for name in ("flam", "two_basses", "two_voices", "key_clash", "word_cut"):
        assert not found[name].judged and not found[name].passed
    assert found["true_peak"].judged and found["hole"].judged


def test_a_bad_plan_is_refused():
    mix, plan, channels = _mix()
    with pytest.raises(ValueError):
        check.check_mix(mix, RATE, {**plan, "bars": [0]}, channels)
    with pytest.raises(ValueError):
        check.check_mix(mix, RATE, plan, {"1.bass": channels["1.bass"][:100]})


def test_a_booth_score_is_checked_with_a_channel_a_deck(tmp_path):
    from test_lean_booth import _song

    from djai.lean.booth import check_score, engine

    songs = {"01": _song(bars=24), "02": _song("02", 126.0, bars=24, tone=440.0)}
    score = {"bars": 24, "tempo": [[1, 122]], "plays": [
        {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 16,
         "moves": {"bass": [[11, 0], [11, -60]], "voice": [[9, 0], [9, -60]]}},
        {"id": "b", "song": "02", "from": 1, "at": 9, "bars": 16,
         "moves": {"bass": [[9, -60], [11, -60], [11, 0]], "voice": [[9, -60], [13, -60], [13, 0]]}}]}
    rendered = engine.render(score, songs, cache=tmp_path)
    plan, channels = check_score.plan_of(score, rendered)
    assert sorted(channels) == ["1", "2"] and plan["joins"] == [{"from_bar": 9, "to_bar": 17}]
    found = check_score.check_score(score, songs, rendered, cache=tmp_path)
    assert [c.name for c in found if not (c.passed and c.judged)] == []
    third = {"id": "c", "song": "01", "from": 1, "at": 26, "bars": 4}
    assert check_score.plan_of({**score, "plays": [*score["plays"], third]}, rendered)[0]["decks"][2]["channel"] == "1"
