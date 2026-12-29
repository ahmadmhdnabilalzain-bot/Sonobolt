"""What a button or pad of DJ hardware does, written in a score and measured on the render (docs/BOOTH-VS-HARDWARE.md).

The song here is noise, so no two places in it are alike: a render that matches a place of the song came from that place.
"""
import numpy as np
import pytest

from djai.lean.booth import engine
from djai.lean.booth.song import DeckSong
from booth_three import three  # noqa: E402

RATE = 44100
BAR = 2 * RATE                 # 120 BPM
BEAT = RATE // 2
EDGE = 400                     # the 4 ms cut in and out, and some


def _song(audio_of=None, bars=16, no="01"):
    rng = np.random.default_rng(5)
    n = bars * BAR + RATE
    parts = {k: (0.05 * rng.standard_normal(n)).astype(np.float32) for k in ("drums", "bass", "vocals", "other")}
    if audio_of is not None:
        parts = {k: (audio_of(n) if k == "drums" else np.zeros(n, np.float32)) for k in parts}
    audio = {k: np.stack((v, v), 1) for k, v in parts.items()}
    audio["mix"] = sum(audio.values())
    audio |= three(audio)
    return DeckSong(no, 120.0, 0, bars, audio)


@pytest.fixture(scope="module")
def song():
    return _song()


def _render(song, *plays, bars=8):
    score = {"bars": bars, "tempo": [[1, 120]],
             "plays": [{"id": chr(97 + k), "song": song.no, **p} for k, p in enumerate(plays)]}
    return engine.render(score, {song.no: song}, limit=False).audio


def _of_song(song, from_bar, bars):
    a = int(round(song.at(from_bar)))
    return song.read("mix", a, a + int(round(bars * BAR))) * 10 ** (song.trim_db / 20)


def _is(out, at_bar, want):
    a = int(round((at_bar - 1) * BAR))
    got = out[a + EDGE:a + len(want) - EDGE]
    return np.abs(got - want[EDGE:-EDGE]).max() < 2e-3


def test_play_starts_at_the_written_place_and_stops_there(song):
    out = _render(song, {"from": 5.25, "at": 2, "bars": 2})
    assert np.abs(out[:BAR - EDGE]).max() < 1e-4 and _is(out, 2, _of_song(song, 5.25, 2))
    assert np.abs(out[3 * BAR + EDGE:]).max() < 1e-4


def test_a_cue_held_for_a_beat_sounds_that_beat_and_stops(song):
    out = _render(song, {"from": 9, "at": 1, "bars": 0.25}, bars=2)
    assert _is(out, 1, _of_song(song, 9, 0.25)) and np.abs(out[BEAT + EDGE:]).max() < 1e-4


def test_a_beat_jump_is_the_next_play_one_beat_on(song):
    out = _render(song, {"from": 1, "at": 1, "bars": 1}, {"from": 2.25, "at": 2, "bars": 1})
    assert _is(out, 1, _of_song(song, 1, 1)) and _is(out, 2, _of_song(song, 2.25, 1))


def test_after_a_detour_the_song_is_where_it_would_have_been(song):
    """Slip: two bars, one bar somewhere else, then on at the bar the song would have reached."""
    out = _render(song, {"from": 1, "at": 1, "bars": 2}, {"from": 9, "at": 3, "bars": 1}, {"from": 4, "at": 4, "bars": 2})
    assert _is(out, 3, _of_song(song, 9, 1)) and _is(out, 4, _of_song(song, 4, 2))


def test_a_reversed_slice_between_two_forward_plays_is_the_censor_button(song):
    out = _render(song, {"from": 1, "at": 1, "bars": 1}, {"from": 2, "at": 2, "bars": 0.25, "reverse": True},
                  {"from": 2.25, "at": 2.25, "bars": 0.75})
    back = out[BAR + EDGE:BAR + BEAT - EDGE][::-1, 0]
    near = _of_song(song, 1.5, 1.5)[:, 0]                  # where the reversed record runs, whatever its exact place
    found = np.correlate(near, back, mode="valid")
    k = int(np.argmax(found))
    assert np.dot(near[k:k + len(back)], back) / (np.linalg.norm(near[k:k + len(back)]) * np.linalg.norm(back)) > 0.99
    assert _is(out, 2.25, _of_song(song, 2.25, 0.75))


def test_slices_play_in_the_order_written(song):
    order = [3, 0, 2, 1]
    plays = [{"from": 5 + k / 4, "at": 1 + n / 4, "bars": 0.25} for n, k in enumerate(order)]
    out = _render(song, *plays, bars=2)
    for n, k in enumerate(order):
        assert _is(out, 1 + n / 4, _of_song(song, 5 + k / 4, 0.25)), (n, k)


def test_a_stutter_is_the_same_beat_again(song):
    out = _render(song, *({"from": 3, "at": 1 + n / 4, "bars": 0.25} for n in range(4)), bars=2)
    for n in range(4):
        assert _is(out, 1 + n / 4, _of_song(song, 3, 0.25)), n


def test_two_decks_hold_the_same_song_at_the_same_place(song):
    out = _render(song, {"from": 3, "at": 1, "bars": 2}, {"from": 3, "at": 1, "bars": 2}, bars=2)
    assert _is(out, 1, 2 * _of_song(song, 3, 2))


@pytest.mark.parametrize("beats", [0.75, 0.5, 1.0])
def test_an_echo_repeats_at_the_written_share_of_a_beat(beats):
    def click(n):
        x = np.zeros(n, np.float32)
        x[BAR:BAR + 200] = 0.8 * np.sin(2 * np.pi * 1000 * np.arange(200) / RATE).astype(np.float32)
        return x

    song = _song(click, no="01")
    out = _render(song, {"from": 1, "at": 1, "bars": 8, "echo_beats": beats, "echo_feedback": 0.6,
                         "moves": {"echo": [[1, 0]]}})
    level = np.abs(out[:, 0])
    hit = BAR + int(np.argmax(level[BAR:BAR + 1000] > 0.3 * level[BAR:BAR + 1000].max()))
    for k in (1, 2, 3):
        a = hit + int(round(k * beats * BEAT)) - 1500
        seen = a + int(np.argmax(level[a:a + 3000] > 0.5 * level[a:a + 3000].max()))
        assert abs(seen - (hit + k * beats * BEAT)) < 0.01 * RATE, k
        between = level[hit + int((k - 0.5) * beats * BEAT) - 500:hit + int((k - 0.5) * beats * BEAT) + 500]
        assert between.max() < 0.2 * level[a:a + 3000].max(), k
