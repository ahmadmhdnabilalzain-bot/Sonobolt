"""The pickup reading (tools/grid/pickup.py): a moved count apart from a singer who starts beside the beat."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/grid"))
import pickup  # noqa: E402 - beside the other grid tools

ON = (0.8, 0.05, 0.1, 0.05)
HALF = (0.1, 0.05, 0.8, 0.05)
FLAT = (0.3, 0.25, 0.25, 0.2)


def starts(*phases):
    return [4 * k + p for k, p in enumerate(phases)]


def parts(bass, chords, drum, n=100):
    return {"bass": (n, bass), "chords": (n, chords), "low drum": (n, drum)}


def test_few_places_say_nothing():
    assert pickup.verdict(starts(0.5, 0.5, 0.5), parts(HALF, HALF, HALF))[0] == "not known"


def test_starts_spread_over_the_beat_are_the_singers_way():
    assert pickup.verdict(starts(0.0, 0.25, 0.5, 0.75, 0.0, 0.25, 0.5, 0.75, 0.5), parts(HALF, HALF, HALF))[0] == "singer"


def test_starts_on_the_beat_are_on():
    assert pickup.verdict(starts(*[0.05, 0.95] * 5), parts(ON, ON, ON))[0] == "on"


def test_half_a_beat_beside_while_chords_and_bass_keep_our_beat_is_the_singer():
    assert pickup.verdict(starts(*[0.5] * 10), parts(ON, ON, HALF))[0] == "singer"


def test_half_a_beat_beside_with_two_parts_there_too_is_a_moved_count():
    assert pickup.verdict(starts(*[0.48] * 10), parts(HALF, HALF, FLAT))[0] == "moved"
    assert pickup.verdict(starts(*[0.52] * 10), parts(FLAT, HALF, HALF))[0] == "moved"


def test_a_sixteenth_is_an_offset_of_its_own():
    late = (0.1, 0.8, 0.05, 0.05)
    assert pickup.verdict(starts(*[0.25] * 10), parts(late, late, late))[0] == "moved"


def test_one_part_alone_beside_the_beat_decides_nothing():
    assert pickup.verdict(starts(*[0.5] * 10), parts(HALF, FLAT, FLAT))[0] == "not known"


def test_a_part_with_too_few_events_is_not_counted():
    few = {"bass": (10, HALF), "chords": (100, HALF), "low drum": (10, HALF)}
    assert pickup.verdict(starts(*[0.5] * 10), few)[0] == "not known"
