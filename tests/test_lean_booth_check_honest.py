"""Checks that found nothing to measure are not passes, trading voices are caught, and keys far apart are named (DJAI-574).
Synthetic parts: these show what each reading counts, not how a join sounds."""
from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import check  # noqa: E402

RATE = 44100
BEAT = RATE // 2
BAR = 4 * BEAT
N = 8 * BAR
T = np.arange(N) / RATE


@pytest.fixture(autouse=True)
def _no_true_peak(monkeypatch):
    """The true-peak reading takes half a minute on steady tones, where every cycle is a peak; it is not what is tested."""
    monkeypatch.setattr(check, "CHECKS", tuple(c for c in check.CHECKS if c is not check.check_true_peak))


def _tone(hz, on=1.0, level=0.1):
    return (level * np.sin(2 * np.pi * hz * T) * on).astype(np.float32)


def _kicks(at_ms=0.0, every=BEAT):
    hit = np.arange(int(0.2 * RATE)) / RATE
    x = np.zeros(N, np.float32)
    for i in range(int(at_ms * RATE / 1000), N - len(hit), every):
        x[i:i + len(hit)] += (0.6 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.05)).astype(np.float32)
    return x


def _run(a: dict, b: dict, meant=(), keys=("8A", "8A"), modes=(None, None), moves=(0.0, 0.0)):
    silent = np.zeros(N, np.float32)
    parts = {f"{n}.{p}": np.asarray(d.get(p, silent), np.float32) for n, d in (("a", a), ("b", b))
             for p in ("drums", "bass", "vocals", "other")}
    mix = sum(parts.values()) * 0.5
    plan = {"bars": [k * BAR for k in range(9)], "bpm": [120] * 8, "joins": [{"from_bar": 1, "to_bar": 9}],
            "decks": [{"song": "01", "channel": "a", "from_bar": 1, "to_bar": 9, "keys": [(1, keys[0])]},
                      {"song": "02", "channel": "b", "from_bar": 1, "to_bar": 9, "keys": [(1, keys[1])]}], "meant": list(meant)}
    for deck, its, move in zip(plan["decks"], modes, moves):
        deck |= {"mode": its, "key_move": move}
    return {c.name: c for c in check.check_mix(mix, RATE, plan, parts)}


def _gate(period_beats, first=0, share=0.5):
    """On for ``share`` of every ``period_beats``, from beat ``first``."""
    place = ((T * 2 - first) % period_beats) / period_beats
    return (place < share).astype(float)


def test_two_singers_trading_words_are_two_voices_and_a_line_answered_by_a_line_is_not():
    trading = _run({"vocals": _tone(440, _gate(1))}, {"vocals": _tone(660, _gate(1, first=0.5))})
    assert not trading["two_voices"].passed and trading["two_voices"].value > 5
    answered = _run({"vocals": _tone(440, _gate(8))}, {"vocals": _tone(660, _gate(8, first=4))})
    assert answered["two_voices"].passed and answered["two_voices"].judged


def test_drums_up_with_nothing_to_compare_is_not_judged_and_silent_drums_pass():
    apart = _run({"drums": _kicks(every=4 * BEAT)}, {"drums": _kicks(at_ms=1000, every=4 * BEAT)})
    assert not apart["flam"].judged and not apart["flam"].passed
    one = _run({"drums": _kicks()}, {})
    assert one["flam"].judged and one["flam"].passed
    together = _run({"drums": _kicks()}, {"drums": _kicks(at_ms=34)})
    assert together["flam"].judged and not together["flam"].passed


def _chord(up):
    return sum(_tone(hz * 2 ** (up / 12), level=0.05) for hz in (220, 262, 330))


def test_keys_far_apart_under_both_melodies_fail_and_close_or_alone_pass():
    far = _run({"other": _chord(0)}, {"other": _chord(6)}, keys=("8A", "2A"))["key_distance"]
    assert far.judged and not far.passed and far.value == 6 and "8A and 2A" in far.why
    assert _run({"other": _chord(0)}, {"other": _chord(0)})["key_distance"].passed
    noted = _run({"other": _chord(0)}, {"other": _chord(6)})["key_distance"]                   # the songs say 0, the bars far
    assert noted.judged and noted.passed and "short readings are often wrong" in noted.why
    assert _run({"other": _chord(0)}, {"drums": _kicks()})["key_distance"].passed


def _bayati(tonic: int) -> dict:
    circle = [0.0] * 120
    for c in (0, 150, 300, 500, 700, 800, 1000):
        circle[(tonic + c) % 1200 // 10] = 1000 / 7
    return {"kind": "quarter-tone mode", "circle": circle}


def test_a_song_that_is_not_in_major_or_minor_is_judged_by_its_notes_and_never_by_steps():
    both = {"a": {"other": _chord(0)}, "b": {"other": _chord(6)}, "keys": (None, "2A")}
    same = _run(**both, modes=(_bayati(200), _bayati(200)))["key_distance"]
    assert same.judged and same.passed and "go together" in same.why and "steps" not in same.why
    apart = _run(**both, modes=(_bayati(200), _bayati(300)))["key_distance"]
    assert apart.judged and not apart.passed and "clash" in apart.why and "steps" not in apart.why
    assert _run(**both, modes=(_bayati(200), _bayati(300)), moves=(0.0, -1.0))["key_distance"].passed
    loose = _run(**both, modes=(_bayati(200), {"kind": "not sure", "why": "too loose"}))["key_distance"]
    assert not loose.judged and "no sure key" in loose.why


def test_a_meant_clash_is_a_note_and_not_a_fault():
    found = _run({"vocals": _tone(440)}, {"vocals": _tone(660)}, meant=[{"what": "voices", "why": "a duet"}])
    c = found["two_voices"]
    assert c.advisory and not c.passed and "Meant: a duet" in c.why


def test_flam_reads_kicks_as_the_rehearsal_does_quiet_and_off_the_beat():
    quiet = _run({"drums": _kicks()}, {"drums": _kicks(at_ms=34) * 0.02})["flam"]
    assert quiet.judged and not quiet.passed


def test_a_deck_with_drums_and_too_few_kicks_and_a_plan_with_no_deck_are_not_judged():
    drone = _tone(4000, level=0.2)
    parts = {"drums": drone}
    found = _run(parts, parts)
    assert not found["bar_phase"].judged
    none = {c.name: c for c in check.check_mix(drone, RATE, {"bars": [k * BAR for k in range(9)], "decks": []})}
    assert not none["word_cut"].judged
