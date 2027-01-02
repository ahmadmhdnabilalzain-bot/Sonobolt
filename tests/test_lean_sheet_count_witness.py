"""A singer half a beat beside our beats is a fault of the count, unless the bass and the chords themselves fall on our beat
and beat 1 cannot be measured (DJAI-538, 662): then it is unsure, and never ok."""
from __future__ import annotations

import made_songs
import numpy as np
import pytest

from djai.lean import count_place
from djai.lean.song_check import sheet
from djai.lean.song_check.sheet import FAULT, MISSING, OK, UNSURE, Line

SAYS = "the singer sings beside the beat, or the count is half a beat off; bass and chords fall on our beat"


def _part(n, *share):
    return {"n": n, "share": list(share), "beats": [[0] * 4] * 4, "blocks": []}


def _place(state="on", **over):
    parts = {"bass": _part(300, .6, .1, .2, .1), "chords": _part(40, .7, .1, .1, .1), "chords without bass": _part(40, .5, .2, .2, .1)}
    parts.update(over)
    return {"state": state, "sixteenths": 0, "chooses": False, "why": "", "parts": parts}


def _lines(one=MISSING, sung=FAULT):
    return [Line("every bar", "lines_on_beat", sung, "25 % start on one of our beats", "the voice"),
            Line("the song", "beat_one", one, "as read", "the finished MP3")]


def _told(place, **kw):
    return {x.name: x for x in sheet._by_count(_lines(**kw), {"one_tempo": {"count_place": place}})}["lines_on_beat"]


def test_bass_and_chords_on_our_beat_make_the_singers_fault_unsure_and_say_why():
    line = _told(_place())
    assert line.state == UNSURE and SAYS in line.says


@pytest.mark.parametrize("place", [
    None,
    _place(state="split"),
    _place(state="off"),
    _place(bass=_part(300, .39, .01, .3, .3)),                          # the bass keeps to no place
    _place(**{"chords without bass": _part(40, .3, .1, .5, .1)}),        # read without the bass the chords lie elsewhere
    _place(chords=_part(5, .9, 0, .1, 0)),                              # too few changes to speak
])
def test_without_both_witnesses_the_fault_stays(place):
    assert _told(place).state == FAULT


def test_only_where_beat_one_is_not_measured_and_never_to_ok():
    assert _told(_place(), one=FAULT).state == FAULT
    assert _told(_place(), one=OK).state == FAULT            # that case is weighed elsewhere, by the drums
    assert _told(_place(), sung=UNSURE).state == UNSURE and _told(_place(), sung=OK).state == OK


def test_a_made_song_counted_half_a_beat_wrong_keeps_its_fault():
    song = made_songs.SONGS["w07"]
    parts = made_songs.make(song)
    t = np.arange(len(parts["mix"])) / made_songs.RATE                  # chords that hold two bars, as a pad plays them
    turn = np.floor(t / (480 / song.bpm)).astype(int) % 4
    pad = sum(0.05 * np.sin(2 * np.pi * np.array([hz * 2 ** (k / 12) for k in (0, 5, 3, 7)])[turn] * t) for hz in (220.0, 277.2, 329.6))
    parts["other"] = parts["other"] + pad[:, None].astype(np.float32)
    bar = 240 / song.bpm
    for late in (bar / 8, -bar / 8):                                    # half a beat, either way
        place = count_place.read(parts, made_songs.RATE, np.arange(1, 50) * bar + late).as_dict()
        assert not count_place.speaks_for_our_beat(place), place["why"]
        assert _told(place).state == FAULT
