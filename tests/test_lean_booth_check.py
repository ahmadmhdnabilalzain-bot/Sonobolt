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


def _window(x, from_bar, to_bar, out_s=0.01):
    """``x`` only between the two bar lines, faded in over 10 ms and out over ``out_s``."""
    out, a, b = np.zeros(N), (from_bar - 1) * BAR, (to_bar - 1) * BAR
    out[a:b] = x[a:b]
    n = int(0.01 * RATE)
    ramp = np.linspace(0, 1, n)
    if a:
        out[a:a + n] *= ramp
    if b < N:
        m = int(out_s * RATE)
        out[b - m:b] *= np.linspace(1, 0, m)
    return out


def _mix(**faults):
    """Two decks. Clean: the basses hand over at bar 11, one voice at a time, the same chord, both on the grid."""
    drums1 = _window(_drums(), 1, JOIN[1])
    drums2 = _window(_drums(faults.get("flam_ms", 0.0)), JOIN[0], BARS + 1)
    bass1 = _window(_tone(55, 0.2), 1, faults.get("bass1_to", 11))
    bass2 = _window(_tone(55, 0.2), faults.get("bass2_from", 11), BARS + 1)
    out_s = faults.get("voice_out_s", 0.4)                       # a sung note dies away; 0.01 is a cut
    voice1 = _window(_tone(400, 0.1), 2, faults.get("voice1_to", 8), out_s)
    voice2 = _window(_tone(500, 0.1), faults.get("voice2_from", 15), 22, out_s)
    chord = lambda root: sum(_tone(root * 2 ** (s / 12), 0.04) for s in (0, 4, 7))
    other1 = _window(chord(220.0), 1, JOIN[1])
    other2 = _window(chord(220.0 * 2 ** (faults.get("semitones", 0) / 12)), JOIN[0], BARS + 1)
    # the two decks' drums are the same kick, so the sum is halved where both play to keep one song's level
    both = np.ones(N)
    both[(JOIN[0] - 1) * BAR:(JOIN[1] - 1) * BAR] = 0.5
    channels = {"1.drums": drums1, "2.drums": drums2, "1.bass": bass1, "2.bass": bass2, "1.vocals": voice1,
                "2.vocals": voice2, "1.other": other1 * both, "2.other": other2 * both}
    mix = sum(channels.values()) - (1 - both) * (drums1 + drums2) * 1.0
    pattern = [1 if k % 4 == 0 else 0 for k in range(16)]                      # a kick on every beat of the song's bar
    plan = {"bars": [k * BAR for k in range(BARS + 1)], "bpm": [120] * BARS,
            "decks": [{"song": "01", "from_bar": 1, "to_bar": JOIN[1], "pattern": pattern},
                      {"song": "02", "from_bar": JOIN[0], "to_bar": BARS + 1, "pattern": pattern}],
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
    ({"voice_out_s": 0.01}, "word_cut")])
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



def test_a_whole_sixteenth_slip_passes_the_grid_and_not_the_bar_phase():
    mix, plan, channels = _mix(flam_ms=125.0)                                 # deck 2 one sixteenth late at 120 BPM
    assert _one("grid", mix, plan, channels).passed
    got = _one("bar_phase", mix, plan, channels)
    assert got.judged and not got.passed and got.value == 1.0


def test_a_declared_stop_is_excused_and_a_long_one_is_not():
    mix, plan, channels = _mix()
    mix[4 * BAR:4 * BAR + BEAT] = 0
    for name in ("hole", "level_jump"):
        assert _one(name, mix, {**plan, "stops": [[5, 5.25]]}, channels).passed
    mix[4 * BAR:8 * BAR] = 0
    assert not _one("level_jump", mix, {**plan, "stops": [[5, 9]]}, channels).passed


def test_a_mix_may_open_on_a_drum_hit_and_not_mid_wave():
    mix, plan, channels = _mix()
    assert _one("click", mix, plan, channels).passed
    mix[:2] = 0.9
    assert not _one("click", mix, plan, channels).passed


def test_a_silent_drum_channel_has_no_kicks_to_flam():
    mix, plan, channels = _mix()
    channels["2.drums"] = (1e-7 * np.random.default_rng(1).standard_normal(N)).astype(np.float32)
    got = _one("flam", mix, plan, channels)
    assert got.passed and got.value == 0


def test_two_basses_that_take_turns_are_two_basses():
    mix, plan, channels = _mix(bass2_from=9, bass1_to=13)
    beat = (np.arange(N) // BEAT) % 2
    channels["1.bass"] = channels["1.bass"] * (beat == 0)
    channels["2.bass"] = channels["2.bass"] * (beat == 1)
    got = _one("two_basses", mix, plan, channels)
    assert not got.passed and got.value > BAR / RATE


def test_a_voice_stopped_anywhere_is_cut_unless_its_song_stops_there_or_it_is_chopped():
    mix, plan, channels = _mix()
    at = int(4.3 * BAR)                                          # in the middle of deck 1, no exit near
    channels["1.vocals"][at:at + BAR] = 0
    assert _one("word_cut", mix, plan, channels).at_s == pytest.approx(at / RATE, abs=0.02)
    own = {"1": channels["1.vocals"], "2": channels["2.vocals"]}          # the song's voice does the same
    assert _one("word_cut", mix, {**plan, "own_voice": own}, channels).passed
    assert _one("word_cut", mix, {**plan, "cuts_on_purpose": [[5, 6.5]]}, channels).passed
    assert _one("word_cut", mix, {**plan, "chops": [[5, 6.5]]}, channels).passed


def test_a_place_where_the_score_cuts_a_word_counts_only_if_the_voice_sounds():
    mix, plan, channels = _mix()
    for place, passed in ((4 * BAR, False), (9 * BAR, True)):    # deck 1 sings at bar 5 and not at bar 10
        assert _one("word_cut", mix, {**plan, "cut_words": [["1", place]]}, channels).passed is passed


def test_silence_after_the_last_bar_line_is_not_part_of_the_mix():
    mix, plan, channels = _mix()
    tail = np.zeros((BAR, 2), np.float32)
    mix = np.concatenate((mix, tail))
    channels = {k: np.concatenate((v, tail[:, 0])) for k, v in channels.items()}
    for name in ("hole", "level_jump"):
        assert _one(name, mix, plan, channels).passed


def test_the_last_tenth_of_a_second_of_a_note_is_cut_only_against_the_songs_own_voice():
    mix, plan, channels = _mix()
    own = {"1": channels["1.vocals"].copy(), "2": channels["2.vocals"]}
    note = int(4 * BAR)
    decay = np.ones(N, np.float32)                                    # a word that dies away over its last 0.3 s
    decay[note - int(0.3 * RATE):note] = np.linspace(1, 0.08, int(0.3 * RATE))
    decay[note:note + BAR] = 0
    own["1"] *= decay
    short = decay.copy()
    short[note - int(0.1 * RATE):note] = 0                            # the deck loses the last 100 ms
    channels["1.vocals"] = channels["1.vocals"] * short
    assert _one("word_cut", mix, {**plan, "own_voice": own}, channels).passed is False
    channels["1.vocals"] = own["1"]
    assert _one("word_cut", mix, {**plan, "own_voice": own}, channels).passed


@pytest.mark.parametrize("gain_db, fade_s, passed", [(-12, 0.005, True), (-60, 0.005, False), (-60, 1.5, True)])
def test_against_the_songs_voice_a_level_move_and_a_slow_fade_are_not_cuts(gain_db, fade_s, passed):
    mix, plan, channels = _mix()
    own = {"1": channels["1.vocals"].copy(), "2": channels["2.vocals"]}
    at, n = int(4.3 * BAR), int(fade_s * RATE)
    gain = np.ones(N, np.float32)
    gain[at:at + n] = 10 ** (np.linspace(0, gain_db, n) / 20)
    gain[at + n:at + n + BAR] = 10 ** (gain_db / 20)
    channels["1.vocals"] = channels["1.vocals"] * gain
    assert _one("word_cut", mix, {**plan, "own_voice": own}, channels).passed is passed
