"""``one_tempo.jump_edits``: a half-beat jump the separated parts do not show is found in the mix and taken out."""
import numpy as np
import pytest
from scipy.signal import butter, resample_poly, sosfiltfilt

from djai.lean import file_check, one_tempo

R = 44100
BPM = 128.0
BEAT = 60.0 / BPM
N, BREAK = 320, 160          # beats, and where the recording gains half a beat


def hit(f0, decay, seconds=0.3):
    t = np.arange(int(seconds * R)) / R
    return (np.sin(2 * np.pi * f0 * t) * np.exp(-t / decay) * np.minimum(t / 0.002, 1)).astype(np.float32)


def song(extra: bool):
    """Four on the floor with hats and an off-beat bass; with ``extra`` half a beat of nothing goes in at ``BREAK``."""
    times = np.array([0.5 + (k + (0.5 if extra and k >= BREAK else 0.0)) * BEAT for k in range(N)])
    parts = {n: np.zeros(int((times[-1] + 2) * R), np.float32) for n in ("drums", "bass", "other")}
    hats = np.random.default_rng(0).normal(0, 1, 900).astype(np.float32) * np.linspace(0.25, 0, 900, dtype=np.float32)
    for k, at in enumerate(times):
        for name, sound, when, gain in (("drums", hit(55, 0.09), at, 0.8), ("drums", hats, at + BEAT / 2, 0.6),
                                        ("bass", hit([55, 65, 49, 73][(k // 8) % 4] * 2, 0.12), at + BEAT / 2, 0.25),
                                        ("other", hit(440 if k % 4 == 0 else 330, 0.06), at, 0.15)):
            a = int(when * R)
            parts[name][a:a + len(sound)] += gain * sound[: len(parts[name]) - a]
    return times, {n: np.stack([x, x], 1) for n, x in parts.items()}


def heard(mix):
    return file_check.check_tempo(resample_poly(mix.mean(axis=1).astype(float), 1, 2), BPM)[0]


def downbeats(times):
    return (times[::4] - 0.5) / BEAT


def test_a_half_beat_jump_is_taken_out_where_the_downbeats_leave_the_grid():
    times, parts = song(extra=True)
    mix = sum(parts.values())
    assert not heard(mix).passed
    edits = one_tempo.jump_edits(mix, R, BPM, 0.5, BEAT, downbeats(times))
    assert len(edits) == 1
    at, delta = edits[0]
    assert abs(at - BREAK) <= 8 and abs(delta) == 0.5
    mended = one_tempo.apply_edits(mix, edits, 0.5 * R, BEAT * R, R)
    assert heard(mended).passed
    after = downbeats(times)[downbeats(times) > at + 4] + delta          # the bars stay on the one
    assert np.all(np.abs((after + 2) % 4 - 2) < 0.1)


def test_a_steady_song_is_left_alone():
    times, parts = song(extra=False)
    assert one_tempo.jump_edits(sum(parts.values()), R, BPM, 0.5, BEAT, downbeats(times)) == []


def test_downbeats_that_do_not_move_give_no_edit():
    _, parts = song(extra=True)
    steady = np.arange(0, N, 4.0)                                        # no second witness for a jump
    assert one_tempo.jump_edits(sum(parts.values()), R, BPM, 0.5, BEAT, steady) == []


@pytest.mark.parametrize("bleed", [0.0, 0.6])
def test_the_remake_mends_the_jump_whatever_the_drum_part_holds(bleed):
    """A quieter drum part that bleeds the music must not decide whether the file comes out whole."""
    times, parts = song(extra=True)
    mix = sum(parts.values())
    given = {"drums": parts["drums"] * (1.0 - 0.6 * bleed) + bleed * (parts["bass"] + parts["other"]),
             "bass": parts["bass"] * (1.0 - bleed), "other": parts["other"] * (1.0 - bleed)}
    given["vocals"] = mix - sum(given.values())
    made = one_tempo.remake(mix, given, times, times[::4], R)
    assert heard(made.mix).passed, made.report["reasons"]
    assert not any("jumps" in r for r in made.report["reasons"])


def test_a_file_too_short_to_judge_is_left_alone():
    """``file_check.timing`` gives no jump figure at all here; that once stopped the whole remake."""
    t = np.arange(20 * R) / R
    mix = np.stack([np.zeros_like(t), np.zeros_like(t)], 1).astype(np.float32)
    assert one_tempo.jump_edits(mix, R, BPM, 0.0, BEAT, np.arange(0, 40, 4.0)) == []


@pytest.mark.parametrize("bleed", [0.0, 0.6])
def test_two_parts_leaning_together_find_the_jump(bleed):
    times, parts = song(extra=True)
    given = {"mix": sum(parts.values()), "drums": parts["drums"] * (1 - 0.6 * bleed) + bleed * parts["bass"],
             "bass": parts["bass"] * (1 - bleed), "other": parts["other"] * (1 - bleed)}
    edits = one_tempo.two_part_edits(given, R, 0.5, BEAT, downbeats(times))
    assert edits and abs(edits[0][0] - BREAK) <= 16 and abs(edits[0][1]) == 0.5
    assert heard(one_tempo.apply_edits(given["mix"], edits, 0.5 * R, BEAT * R, R)).passed


def test_two_parts_leave_a_steady_song_alone():
    times, parts = song(extra=False)
    given = dict(parts, mix=sum(parts.values()))
    assert one_tempo.two_part_edits(given, R, 0.5, BEAT, downbeats(times)) == []


def song_with_break():
    """The jump happens in a one-bar break: nothing sounds in the four beats before ``BREAK``."""
    times, parts = song(extra=True)
    a, b = int((0.5 + (BREAK - 4) * BEAT - 0.02) * R), int((0.5 + (BREAK + 0.5) * BEAT - 0.02) * R)
    for x in parts.values():
        x[a:b] = 0
    return times, parts


def beats_off(mix, first, last):
    """Kick onsets of beats ``first``..``last`` against the grid from beat 0, in beats."""
    low = sosfiltfilt(butter(4, 150, "low", fs=R, output="sos"), mix.mean(axis=1))
    worst = 0.0
    for k in range(first, last):
        a = int((0.5 + k * BEAT - 0.3 * BEAT) * R)
        w = np.abs(low[a : a + int(BEAT * R)])
        if w.max() > 0.2:
            at = (a + int(np.argmax(w > 0.3 * w.max()))) / R
            worst = max(worst, abs((at - 0.5) / BEAT - k))
    return worst


@pytest.mark.parametrize("rule", ["two_part_edits", "jump_edits"])
def test_the_cut_goes_into_the_break(rule):
    times, parts = song_with_break()
    mix = sum(parts.values())
    done = dict(parts, mix=mix)
    if rule == "jump_edits":
        edits = one_tempo.jump_edits(mix, R, BPM, 0.5, BEAT, downbeats(times))
    else:
        edits = one_tempo.two_part_edits(done, R, 0.5, BEAT, downbeats(times))
    assert len(edits) == 1
    at, delta = edits[0]
    assert BREAK - 4 <= at - 0.5 and at <= BREAK + 0.5, edits          # the half beat touched is silent
    mended = one_tempo.apply_edits(mix, edits, 0.5 * R, BEAT * R, R)
    assert beats_off(mended, 8, BREAK - 4) < 0.1
    after = beats_off(mended, BREAK + 4 + int(delta > 0), N - 4)
    assert min(after, abs(after - 1)) < 0.1


@pytest.mark.parametrize("rule", ["two_part_edits", "jump_edits"])
def test_without_a_break_the_cut_is_within_a_bar_of_the_jump(rule):
    times, parts = song(extra=True)
    mix = sum(parts.values())
    if rule == "jump_edits":
        edits = one_tempo.jump_edits(mix, R, BPM, 0.5, BEAT, downbeats(times))
    else:
        edits = one_tempo.two_part_edits(dict(parts, mix=mix), R, 0.5, BEAT, downbeats(times))
    assert len(edits) == 1 and abs(edits[0][0] - BREAK) <= 4, edits
