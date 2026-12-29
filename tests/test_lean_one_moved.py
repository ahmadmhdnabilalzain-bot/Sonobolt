"""The build moves its own count onto the 1 it hears, and holds the song where it cannot (beat 1)."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("librosa")

from djai.lean import count_place, groove_build  # noqa: E402
from djai.lean.groove_types import Song  # noqa: E402

RATE = 1000
BAR = 2 * RATE          # 120 BPM


def _chords(on: tuple[int, ...], n: int = 60) -> dict:
    part = {"n": n, "share": (1, 0, 0, 0), "beats": (on, (0,) * 4, (0,) * 4, (0,) * 4), "blocks": ()}
    return {"state": "on", "sixteenths": 0, "why": "w", "parts": {"chords": part, "chords without bass": part}}


def _reading(shift: int, known: bool = True) -> dict:
    return {"shift_beats": shift, "margin": 0.3 if known else 0.05, "known": known, "first_choices": {}}


def _song(reading: dict, place: dict | None = None) -> Song:
    stems = {"drums": np.zeros((BAR * 20, 2), np.float32)}
    return Song(np.zeros((BAR * 20, 2), np.float32), stems, 120.0, 0, 20, RATE,
                {"beat_one": reading, "count_place": place or _chords((20, 20, 20, 20)), "reasons": []})


@pytest.fixture
def heard(monkeypatch):
    """``beat_one`` reads what a script says after each move; no hit is off the lines."""
    said = SimpleNamespace(after=_reading(0), moves=[], downbeats=[], stems=[])

    def read(stems, rate, beat0, beat, bars, downbeats=None):
        said.stems.append(sorted(stems))
        said.downbeats.append(downbeats)
        a = said.after
        return SimpleNamespace(shift=a["shift_beats"], margin=a["margin"], known=a["known"], first_choices={})

    def counted(song, beats):
        said.moves.append(beats)
        return groove_build._module("song_repair").move_count(song, beats)

    real = groove_build._module
    fakes = {"beat_one": SimpleNamespace(read=read), "one_tempo": SimpleNamespace(grid_offset=lambda *a: 0.0)}
    monkeypatch.setattr(groove_build, "_module", lambda name: fakes.get(name) or real(name))
    monkeypatch.setattr(groove_build, "_counted_anew", counted)
    return said


@pytest.mark.parametrize("shift, move", [(1, 1), (2, 2), (3, -1)])
def test_a_sure_reading_elsewhere_moves_the_count_and_is_read_again_with_every_witness(heard, shift, move):
    song = _song(_reading(shift))
    made = groove_build._one_moved(song, {"stems": {"beat_bass": np.zeros((4, 2))}, "downbeats": [1.0]})
    assert heard.moves == [move] and made.beat0 == (move * BAR // 4) % BAR and made.mix is song.mix
    assert heard.stems == [["beat_bass", "drums"]] and heard.downbeats == [[1.0]]
    assert made.report["one_move"]["done"] and made.report["beat_one"] == _reading(0) | {"first_choices": {}}
    assert groove_build.one_unsettled(made.report) is None


@pytest.mark.parametrize("after", [_reading(2), _reading(0, known=False)])
def test_a_move_the_new_reading_does_not_confirm_is_taken_back_and_the_song_is_held(heard, after):
    heard.after = after
    song = _song(_reading(1))
    made = groove_build._one_moved(song, {})
    assert made.beat0 == song.beat0 and made.report["beat_one"] == _reading(1) and not made.report["one_move"]["done"]
    assert "the count stays" in groove_build.one_unsettled(made.report)


@pytest.mark.parametrize("song, held", [
    (_song(_reading(1, known=False)), "do not agree"),                       # the readers disagree
    (_song(_reading(2), _chords((8, 40, 8, 4))), "turn on beat 2"),          # sure, but the chords turn elsewhere
    (_song(_reading(1), _chords((40, 8, 8, 4))), "turn on beat 1")])         # sure, but the chords begin our bar
def test_disagreement_moves_nothing_and_holds(heard, song, held):
    made = groove_build._one_moved(song, {})
    assert heard.moves == [] and made.beat0 == 0 and held in groove_build.one_unsettled(made.report)


def test_on_our_bar_line_nothing_happens_and_nothing_is_held(heard):
    for reading in (_reading(0), _reading(0, known=False)):
        made = groove_build._one_moved(_song(reading), {})
        assert heard.moves == [] and "one_move" not in made.report and groove_build.one_unsettled(made.report) is None


def test_chords_that_turn_on_another_beat_hold_a_song_the_reading_passes():
    off = {"state": "off", "sixteenths": 8, "why": "the chords turn on beat 3 of our bar", "parts": {}}
    assert "beat 3" in groove_build.one_unsettled({"beat_one": _reading(0), "count_place": off})
    assert groove_build.one_unsettled({"beat_one": _reading(0), "count_place": {**off, "sixteenths": 1}}) is None


def test_chords_agree_or_do_not_contradict_and_only_a_clear_turn_counts():
    assert count_place.turns_against(_chords((20, 20, 20, 20)), 2) is None          # even: nothing against
    assert count_place.turns_against(_chords((30, 4, 30, 4)), 2) is None            # beats 1 and 3 alike
    assert count_place.turns_against(_chords((4, 4, 40, 4)), 2) is None             # they agree
    assert count_place.turns_against(_chords((4, 4, 40, 4)), 1)
    assert count_place.turns_against(_chords((2, 1, 4, 1), n=8), 1) is None         # too few changes to say
    assert count_place.turns_against({}, 1) is None
