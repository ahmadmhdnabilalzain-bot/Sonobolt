"""Scenarios for the harmony gate: facts in, a decision and its reason out.

These establish the logic, not the limits: no listener has rated the clash scale, and the floors come from solo guitar.
"""
from __future__ import annotations

import numpy as np
import pytest

from djai.lean.music import chords as ch
from djai.lean.music import from_audio
from djai.lean.music.track import SR
from djai.lean.reason import harmony as h

GOOD = h.Reading(chord_confidence=0.6, change_agreement=0.9, tonal_fit=0.95, key_margin=0.3, harmonic_share=1.0)


def audio(beats: int = 16, states: int | None = None, camelot: str | None = None) -> h.Passage:
    n = np.full(beats, 0 if states is None else states)
    return h.Passage(n, np.ones((12, beats)) / 12, np.zeros((2049, beats)), np.zeros(beats), np.arange(beats) // 4, camelot)


def good(**changes) -> h.HarmonyPassage:
    fields = {**GOOD.__dict__, **changes}
    return h.HarmonyPassage(audio(), h.Reading(**fields))


@pytest.fixture
def clash_by_shift(monkeypatch):
    """Replace the measured clash with stated numbers, and record which shifts were asked for."""
    asked = []

    def install(numbers: dict, beats: int = 16, **extra):
        def fake(a, b, b_semitones=0):
            asked.append(b_semitones)
            return {"clash": numbers[b_semitones], "rub": numbers[b_semitones], "beats_compared": beats, **extra}
        monkeypatch.setattr(h, "clash", fake)
        return asked
    return install


class TestClashView:
    def test_good_readings_on_both_sides_are_trusted(self, clash_by_shift):
        clash_by_shift({0: 55.0})
        view = h.clash_view(good(), good())
        assert (view.value, view.trusted, view.rubs) == (55.0, True, True)

    @pytest.mark.parametrize("weak, named", [
        ({"chord_confidence": 0.1}, "chord confidence"),
        ({"change_agreement": 0.3}, "chord changes on the bar"),
        ({"tonal_fit": 0.4}, "chords fitting the key"),
        ({"key_margin": 0.01}, "key margin"),
        ({"harmonic_share": 0.2}, "harmonic bars"),
    ])
    @pytest.mark.parametrize("side", ["A", "B"])
    def test_one_weak_signal_on_either_side_takes_trust_away_and_is_named(self, clash_by_shift, weak, named, side):
        clash_by_shift({0: 80.0})
        a, b = (good(**weak), good()) if side == "A" else (good(), good(**weak))
        view = h.clash_view(a, b)
        assert view.value == 80.0                     # still reported
        assert not view.trusted and not view.rubs     # but can't push anything, however high it reads
        assert f"{side}: {named}" in view.why

    def test_signal_exactly_on_its_floor_passes(self, clash_by_shift):
        clash_by_shift({0: 50.0})
        edge = h.Reading(h.MIN_CHORD_CONFIDENCE, h.MIN_CHANGE_AGREEMENT, h.MIN_TONAL_FIT, h.MIN_KEY_MARGIN, h.MIN_HARMONIC_SHARE)
        assert h.clash_view(h.HarmonyPassage(audio(), edge), good()).trusted

    def test_too_few_beats_together_is_not_trusted(self, clash_by_shift):
        clash_by_shift({0: 70.0}, beats=h.MIN_BEATS_COMPARED - 1)
        view = h.clash_view(good(), good())
        assert not view.trusted and "beats sound together" in view.why

    def test_trusted_low_clash_does_not_rub(self, clash_by_shift):
        clash_by_shift({0: h.PITCH_MIN_CLASH - 0.1})
        view = h.clash_view(good(), good())
        assert view.trusted and not view.rubs


class TestKeyDistanceNeverBlocks:
    def test_far_keys_with_low_measured_clash_do_not_rub(self):
        a = h.HarmonyPassage(audio(camelot="1A"), GOOD)
        b = h.HarmonyPassage(audio(camelot="7B"), GOOD)     # the far side of the wheel, same notes sounding
        view = h.clash_view(a, b)
        assert view.trusted and not view.rubs
        assert "key distance 7 not used" in view.why
        assert h.shift_decision(a, b)[0] == 0

    def test_key_with_nothing_measured_is_not_a_reading(self):
        view = h.clash_view(h.HarmonyPassage(None, GOOD), h.HarmonyPassage(None, GOOD))
        assert (view.value, view.trusted, view.rubs) == (None, False, False)
        assert "key distance alone never blocks" in view.why

    def test_empty_passage_is_not_a_reading(self):
        view = h.clash_view(h.HarmonyPassage(audio(beats=0), GOOD), good())
        assert view.value is None and not view.trusted


class TestShiftDecision:
    def test_takes_the_semitone_that_clearly_lowers_a_trusted_clash(self, clash_by_shift):
        clash_by_shift({0: 60.0, -1: 58.0, 1: 30.0})
        semitones, why = h.shift_decision(good(), good())
        assert semitones == 1
        assert "falls to 30.0" in why and "provisional" in why

    def test_can_go_down(self, clash_by_shift):
        clash_by_shift({0: 60.0, -1: 30.0, 1: 58.0})
        assert h.shift_decision(good(), good())[0] == -1

    def test_exactly_on_both_limits_shifts(self, clash_by_shift):
        clash_by_shift({0: h.PITCH_MIN_CLASH, -1: h.PITCH_MIN_CLASH - h.PITCH_MIN_DROP, 1: 39.0})
        assert h.shift_decision(good(), good())[0] == -1

    def test_small_drop_is_refused(self, clash_by_shift):
        clash_by_shift({0: 60.0, -1: 50.0, 1: 55.0})
        semitones, why = h.shift_decision(good(), good())
        assert semitones == 0 and "lowers clash" in why

    def test_join_that_does_not_rub_is_left_alone_and_nothing_more_is_measured(self, clash_by_shift):
        asked = clash_by_shift({0: 30.0, -1: 0.0, 1: 0.0})
        semitones, why = h.shift_decision(good(), good())
        assert semitones == 0 and "under 40" in why
        assert asked == [0]

    def test_untrusted_clash_never_shifts_however_big_the_gain(self, clash_by_shift):
        asked = clash_by_shift({0: 95.0, -1: 0.0, 1: 0.0})
        semitones, why = h.shift_decision(good(key_margin=0.0), good())
        assert semitones == 0 and "not trusted" in why
        assert asked == [0]

    def test_never_asks_for_more_than_one_semitone(self, clash_by_shift):
        asked = clash_by_shift({0: 90.0, -1: 50.0, 1: 50.0})
        h.shift_decision(good(), good())
        assert max(abs(s) for s in asked) == 1


def song_result(chords: list[tuple[str, float]], key=("C major", 0, "major"), margin=0.3) -> dict:
    """One 2 s bar per entry: chord name and its confidence."""
    return {"chords": {"segments": [{"start_s": 2.0 * i, "end_s": 2.0 * (i + 1), "bar": i, "beats": 4, "chord": c, "confidence": f}
                                    for i, (c, f) in enumerate(chords)],
                       "per_bar": [c for c, _ in chords]},
            "key": {"key": key[0], "tonic_pc": key[1], "mode": key[2], "margin": margin}}


class TestReading:
    BARS = np.arange(8) * 2.0

    def test_confidence_and_harmonic_share_belong_to_the_passage(self):
        song = song_result([("C", 0.9), ("F", 0.9), ("G", 0.1), ("N", 0.1)] * 2)
        strong = h.reading(song, self.BARS, 0, 2)
        weak = h.reading(song, self.BARS, 2, 4)
        assert strong.chord_confidence == pytest.approx(0.9) and strong.harmonic_share == 1.0
        assert weak.chord_confidence == pytest.approx(0.1) and weak.harmonic_share == 0.5

    def test_key_signals_belong_to_the_song(self):
        in_key = song_result([("C", 0.5), ("G", 0.5), ("F", 0.5), ("Am", 0.5)])
        out = song_result([("F#", 0.5), ("Db", 0.5), ("Bbm", 0.5), ("Ab", 0.5)], margin=0.02)
        assert h.reading(in_key, self.BARS, 0, 2).tonal_fit == 1.0
        low = h.reading(out, self.BARS, 0, 2)
        assert low.tonal_fit == 0.0 and low.key_margin == 0.02
        assert len(low.doubts()) == 2

    def test_chord_changes_off_the_bar_line_count_against(self):
        song = song_result([("C", 0.5), ("G", 0.5), ("F", 0.5)])
        song["chords"]["segments"][1]["start_s"] = 3.0        # mid-bar
        assert h.reading(song, np.arange(3) * 2.0, 0, 2).change_agreement == 0.5

    def test_a_song_on_one_chord_has_no_disagreement(self):
        assert h.reading(song_result([("C", 0.5)]), np.array([0.0]), 0, 1).change_agreement == 1.0


def tone_chord(name: str, seconds: float) -> np.ndarray:
    root = ch.ROOTS.index(name)
    t = np.arange(int(seconds * SR)) / SR
    return sum(np.sin(2 * np.pi * 440.0 * 2 ** ((48 + root + iv - 69) / 12) * t * k) / k for iv in (0, 4, 7) for k in (1, 2, 3))


def real_passage(name: str, reading_: h.Reading = GOOD) -> h.HarmonyPassage:
    """Real synthesis through the real measure: one chord for 8 beats at 120 BPM."""
    y = tone_chord(name, 4.0)
    return h.HarmonyPassage(from_audio(y, y, y, np.arange(8) * 0.5, 4), reading_)


class TestMeasuredThroughMusicClash:
    def test_a_semitone_apart_is_pulled_back_by_the_shift(self):
        semitones, why = h.shift_decision(real_passage("C"), real_passage("Db"))
        assert semitones == -1, why

    def test_the_same_chord_is_left_alone(self):
        assert h.shift_decision(real_passage("C"), real_passage("C"))[0] == 0

    def test_a_weak_reading_stops_the_same_shift(self):
        weak = h.Reading(0.05, 0.9, 0.95, 0.3, 1.0)
        assert h.shift_decision(real_passage("C"), real_passage("Db", weak))[0] == 0
