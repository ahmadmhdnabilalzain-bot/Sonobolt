"""The finished-file gate on synthetic loops: a clean file passes, each injected fault fails its own check."""

import json
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.signal import butter, sosfiltfilt

from djai.lean import audio_io, file_check as fc, groove_build, groove_loop

RATE = 44100
BPM = 120
BEAT = RATE * 60 // BPM
BARS = 24


def _tone(freq, seconds, decay):
    t = np.arange(int(seconds * RATE)) / RATE
    attack = np.minimum(1.0, t / 0.002)
    return np.sin(2 * np.pi * freq * t) * np.exp(-t / decay) * attack


@pytest.fixture(scope="module")
def loop():
    """24 bars: kick on every beat, clap on 2 and 4, offbeat hat, a bass note per bar; a pad joins at bar 9 and 17."""
    rng = np.random.default_rng(1)
    noise = rng.standard_normal(int(0.08 * RATE))
    noise *= np.minimum(1.0, np.arange(len(noise)) / (0.003 * RATE))      # a drum hit, not a digital edge
    ramp = np.minimum(1.0, np.arange(int(0.04 * RATE)) / (0.003 * RATE))
    hat = np.diff(noise, prepend=0.0)[: len(ramp)] * ramp * np.exp(-np.arange(len(ramp)) / (0.008 * RATE))
    clap = noise * np.exp(-np.arange(len(noise)) / (0.02 * RATE))
    x = np.zeros(BARS * 4 * BEAT)

    def put(at, sound, gain):
        x[at : at + len(sound)] += gain * sound[: len(x) - at]

    for k in range(BARS * 4):
        put(k * BEAT, _tone(55, 0.25, 0.08), 0.4)
        put(k * BEAT + BEAT // 2, hat, 0.05)
        if k % 2:
            put(k * BEAT, clap, 0.08)
    for bar in range(BARS):
        put(
            bar * 4 * BEAT,
            _tone((65, 82, 73, 98)[bar % 4], 1.9, 3.0)
            * np.minimum(1.0, np.linspace(95, 0, int(1.9 * RATE))),
            0.08,
        )
    for start, freqs in ((8, (440, 660)), (16, (1500, 2100))):
        t = np.arange(8 * 4 * BEAT) / RATE
        pad = sum(np.sin(2 * np.pi * f * t) for f in freqs) * np.minimum(1.0, t / 0.01)
        put(start * 4 * BEAT, pad, 0.035)
    return np.repeat((0.8 * x / np.abs(x).max())[:, None], 2, axis=1).astype(np.float32)


def _by_name(audio, **kw):
    return {c.name: c for c in fc.check(audio, **kw)}


def _tempo(audio):
    mono = audio.mean(axis=1)[::2].astype(float)  # the analysis rate
    return fc.check_tempo(mono, None)


def test_clean_loop_passes_every_check(loop):
    result = fc.summary(fc.check(loop))
    assert result["passed"], result["why"]
    json.dumps(result)


def test_measured_tempo(loop):
    check, found = _tempo(loop)
    assert check.passed and found == pytest.approx(BPM, abs=0.01)


@pytest.mark.parametrize("ms", [40, -40])
def test_slipped_beat_is_found_and_placed(loop, ms):
    k, d = len(loop) // 2, int(abs(ms) * RATE / 1000)
    moved = np.concatenate((loop[:k], loop[k - d :] if ms > 0 else loop[k + d :]))
    check, _ = _tempo(moved)
    assert not check.passed
    assert abs(check.at_s - k / RATE) < 10
    assert ("later" if ms > 0 else "earlier") in check.why or (
        "late" if ms > 0 else "early"
    ) in check.why


def test_half_beat_insert(loop):
    k = 48 * BEAT
    assert not _tempo(np.concatenate((loop[:k], loop[k - BEAT // 2 :])))[0].passed


def _resample(x, at):
    return np.stack(
        [np.interp(at, np.arange(len(x)), x[:, c]) for c in range(2)], axis=1
    ).astype(np.float32)


def test_slow_drift(loop):
    length = len(loop)
    t = np.arange(int(length / 1.0015), dtype=float)
    assert not _tempo(_resample(loop, t + 0.003 * t * t / (2 * length)))[0].passed


def test_tempo_step_and_wrong_tempo(loop):
    k = len(loop) // 2
    faster = _resample(
        loop[k:], np.arange(int((len(loop) - k) / (120.5 / 120))) * (120.5 / 120)
    )
    assert not _tempo(np.concatenate((loop[:k], faster)))[0].passed
    off = _resample(loop, np.arange(int(len(loop) / 1.002)) * 1.002)
    check, found = _tempo(off)
    assert (
        not check.passed
        and found == pytest.approx(120.24, abs=0.03)
        and "BPM" in check.why
    )


def test_no_beat_is_not_verified():
    noise = (
        np.random.default_rng(2).standard_normal((RATE * 30, 2)).astype(np.float32)
        * 0.1
    )
    checks = fc.check(noise)
    assert not {c.name: c for c in checks}["one_tempo"].judged
    result = fc.summary(checks)
    assert not result["passed"] and "one_tempo" in result["not_judged"] and "one_tempo" not in result["failed"]


def test_quiet_intro_and_quiet_bass(loop):
    x = loop.copy()
    x[: 8 * 4 * BEAT] *= 10 ** (-6 / 20)
    found = _by_name(x)
    assert not found["intro_level"].passed and not found["intro_bass"].passed
    assert found["intro_level"].value == pytest.approx(-6, abs=1.5)
    assert "under the fullest 8 bars" in found["intro_level"].why


def test_intro_level_with_its_verse_may_be_under_a_loud_chorus_but_not_without_end(loop):
    """INTROS-V3 acceptance 2: intros 5.9 and 6.2 dB under the fullest part, level with their verse, were approved by ear."""
    x = loop.copy() * 0.35
    x[16 * 4 * BEAT:] *= 10 ** (6 / 20)
    check = _by_name(x)["intro_level"]
    assert check.passed and check.value < -4
    x[16 * 4 * BEAT:] *= 10 ** (3 / 20)
    check = _by_name(x)["intro_level"]
    assert not check.passed and check.value < -fc.FULL_FLOOR_DB
    assert "fullest 8 bars" in check.why and "after the switch" in check.why


def test_quiet_entry_is_judged_on_the_fullest_part(loop):
    x = loop.copy() * 0.4
    x[8 * 4 * BEAT:16 * 4 * BEAT] *= 10 ** (-9 / 20)               # the song enters 9 dB down, then comes up
    found = _by_name(x)
    assert found["intro_level"].passed and "too quietly" in found["intro_level"].why
    assert found["intro_bass"].passed


def test_muted_beat_and_gap(loop):
    x = loop.copy()
    x[9 * BEAT : 10 * BEAT] = 0.0
    check = _by_name(x)["intro_gaps"]
    assert not check.passed and check.bar == 3


def test_stop_in_last_bar_is_allowed(loop):
    x = loop.copy()
    x[30 * BEAT : 32 * BEAT] = 0.0
    assert _by_name(x)["intro_gaps"].passed


def test_click_at_a_loop_seam(loop):
    x = loop.copy()
    x[16 * BEAT + BEAT // 4] += 0.5
    check = _by_name(x)["clicks"]
    assert not check.passed and check.bar == 5


@pytest.mark.parametrize("bar", [4, 8])
def test_hard_cut_at_a_loop_seam_or_the_switch(loop, bar):
    k = bar * 4 * BEAT
    t = np.arange(len(loop)) / RATE
    x = loop + (0.2 * np.sin(2 * np.pi * 330 * t))[:, None].astype(np.float32)        # something sustained to cut
    assert _by_name(x)["clicks"].passed
    cut = np.concatenate((x[:k], x[k + 317:]))
    check = _by_name(cut)["clicks"]
    assert not check.passed and check.bar == bar + 1


def test_abrupt_start(loop):
    x = loop.copy()
    x[:2] = 0.5
    check = _by_name(x)["clicks"]
    assert not check.passed and check.bar == 1


@pytest.mark.parametrize("late_ms, passes", [(10, True), (30, False), (55, False), (150, False)])
def test_first_beat_position(loop, late_ms, passes):
    late = np.concatenate((np.zeros((int(late_ms / 1000 * RATE), 2), np.float32), loop))
    assert _by_name(late)["beat_one"].passed == passes


@pytest.mark.parametrize("beats", [1, 2, 3])
def test_song_off_the_bar_after_the_switch(loop, beats):
    k = 32 * BEAT                                                  # the intro stays; the song part moves
    moved = np.concatenate((loop[:k], loop[k + beats * BEAT:]))
    check = _by_name(moved)["switch_on_bar"]
    assert not check.passed and check.value == (-beats) % 4


def test_early_pickups_do_not_move_the_bar(loop):
    x = loop.copy()
    rng = np.random.default_rng(3)
    for bar in (12, 16, 20):                                       # a noisy fill over the last beat before a section
        x[(bar * 4 - 1) * BEAT:bar * 4 * BEAT] += rng.standard_normal((BEAT, 1)) * np.linspace(0, 0.1, BEAT)[:, None]
    assert _by_name(x)["switch_on_bar"].passed


def test_peak_and_mono(loop):
    assert not _by_name(loop * 1.3)["true_peak"].passed
    wide = loop.copy()
    wide[:, 1] *= -1.0
    assert not _by_name(wide)["mono_bass"].passed
    assert _by_name(wide, source=wide)["mono_bass"].passed          # the song was released like that
    assert not _by_name(wide, source=wide.mean(axis=1))["mono_bass"].passed      # a mono source cannot tell


def test_chord_cycle_out_of_step(loop):
    k = 8 * 4 * BEAT
    assert _by_name(loop)["intro_phrase"].passed
    for bars in (1, 2, 3):                                         # the fixture's bass is a four-chord cycle
        check = _by_name(np.concatenate((loop[:k], loop[k + bars * 4 * BEAT:])))["intro_phrase"]
        assert check.judged and not check.passed and "out of step" in check.why


def test_an_intro_on_other_chords_than_the_song_is_not_called_out_of_step():
    rng = np.random.default_rng(5)
    chroma = np.zeros((40, 2, 24))
    chroma[:8, :, 12:] = np.eye(12)[rng.integers(0, 6, (8, 2))]                  # six notes the song's bass never plays
    chroma[8:, :, 12:] = np.eye(12)[6 + np.arange(32) % 4][:, None]
    assert fc.phrase_scores(chroma, 8).max() < fc.PHRASE_FIT
    in_step = chroma.copy()
    in_step[:8] = chroma[8:16]
    assert fc.phrase_scores(in_step, 8).max() > 2 * fc.PHRASE_FIT


def test_one_chord_is_not_judged():
    t = np.arange(24 * 4 * BEAT) / RATE
    x = np.repeat((0.3 * np.sin(2 * np.pi * 65 * t) * (0.5 + 0.5 * (t % 0.5 < 0.2)))[:, None], 2, axis=1)
    assert not _by_name(x.astype(np.float32))["intro_phrase"].judged


@pytest.mark.parametrize("bar", [4, 8])
def test_cut_note_is_a_warning(loop, bar):
    k = bar * 4 * BEAT
    x = loop.copy()
    note = 0.15 * np.sin(2 * np.pi * 587 * np.arange(RATE) / RATE) * np.minimum(1.0, np.arange(RATE) / 900)
    x[k - RATE:k] += note[:, None].astype(np.float32)
    check = _by_name(x)["intro_crop"]
    assert check.passed and check.why.startswith("Warning") and check.bar == bar + 1
    assert not _by_name(loop)["intro_crop"].why.startswith("Warning")


def test_reads_an_mp3(loop, tmp_path):
    audio_io.save_wav(tmp_path / "a.wav", loop, RATE)
    audio_io.encode_mp3(tmp_path / "a.wav", tmp_path / "a.mp3")
    result = fc.summary(fc.check(tmp_path / "a.mp3"))
    assert result["passed"], result["why"]


def test_empty_file_fails_with_a_reason():
    checks = fc.check(np.zeros((RATE, 2), np.float32))
    assert not fc.summary(checks)["passed"] and checks[0].why


def test_a_break_the_song_itself_has_is_not_a_click(loop):
    x = loop.copy()
    x[16 * BEAT + BEAT // 4 :] *= 1.0
    x[16 * BEAT + BEAT // 4] += 0.5
    assert not fc.check_clicks(x, RATE, BPM, 8).passed
    assert fc.check_clicks(x, RATE, BPM, 8, source=0.7 * x).passed  # the song has it too, at any gain
    assert not fc.check_clicks(x, RATE, BPM, 8, source=loop).passed  # the song is clean there: ours


@pytest.mark.parametrize("bpm", [118, 124, 128])
def test_click_beside_the_switch_at_any_tempo(bpm):
    beat = RATE * 60 / bpm                                         # noise bed: nothing here depends on the loop
    x = np.random.default_rng(4).standard_normal((int(48 * beat), 2)).astype(np.float32) * 0.01
    x[int(32.25 * beat)] += 0.5
    check = fc.check_clicks(x, RATE, bpm, 8)
    assert not check.passed and check.bar == 9


def _hits(times, seconds):
    """A kick at each of ``times`` (s), with a clap on every second one."""
    x = np.random.default_rng(5).standard_normal(int(seconds * RATE)) * 0.003
    clap = np.random.default_rng(6).standard_normal(int(0.08 * RATE)) * np.exp(-np.arange(int(0.08 * RATE)) / (0.02 * RATE))
    for i, t in enumerate(times):
        a = int(round(t * RATE))
        for sound, gain in ((_tone(55, 0.25, 0.08), 0.5), (clap, 0.1 * (i % 2))):
            part = sound[: max(0, len(x) - a)]
            x[a : a + len(part)] += gain * part
    return np.repeat(x[:, None], 2, axis=1).astype(np.float32)


def _times(*parts):
    """Beat times of ``(beats, bpm)`` parts played one after the other, and the total length."""
    steps = np.concatenate([np.full(n, 60.0 / bpm) for n, bpm in parts])
    return np.concatenate(([0.0], np.cumsum(steps)[:-1])), float(steps.sum())


@pytest.mark.parametrize("other", [108, 132, 144])
def test_a_stretch_at_another_tempo_is_found(other):
    check, _ = fc.check_tempo(_hits(*_times((128, 120), (128, other), (128, 120))).mean(axis=1)[::2].astype(float), 120)
    assert not check.passed and check.judged
    assert abs(check.at_s - 64) < 20                               # the stretch starts at 1:04


def test_a_grid_that_is_not_the_songs_is_found():
    times, seconds = _times((192, 120))
    assert fc.check_tempo(_hits(times, seconds).mean(axis=1)[::2].astype(float), 120)[0].passed
    check, _ = fc.check_tempo(_hits(times, seconds).mean(axis=1)[::2].astype(float), 180)
    assert not check.passed and "every 4" in check.why


def test_three_four_is_not_passed_as_four_four():
    bars = np.arange(64) * 1.5                                     # 120 BPM, three beats to the bar
    x = _hits(bars, 96)
    hats = _hits((bars[:, None] + [0.5, 1.0]).ravel(), 96)
    x += 0.3 * np.diff(hats, axis=0, prepend=0.0).astype(np.float32)
    assert not fc.check_tempo(x.mean(axis=1)[::2].astype(float), 120)[0].passed


def test_a_drumless_dotted_riff_is_not_another_tempo():
    times, seconds = _times((192, 120))
    x = _hits(times[(times < 32) | (times >= 64)], seconds)
    for t in np.arange(32, 64, 0.75):
        a = int(t * RATE)
        x[a : a + int(0.4 * RATE)] += 0.2 * _tone(330, 0.4, 0.2)[:, None].astype(np.float32)
    assert fc.check_tempo(x.mean(axis=1)[::2].astype(float), 120)[0].passed


def test_true_peak_of_a_clipped_master():
    t = np.arange(20 * RATE) / RATE
    x = np.clip(5.0 * np.sin(2 * np.pi * 50 * t), -0.5, 0.5)         # most samples share the top level
    n = np.arange(-16, 16)
    for at in range(RATE, len(x) - RATE, RATE):                    # signs that push the wave far over it between samples
        x[at - 16 : at + 16] = 0.5 * np.sign(np.sinc(n + 0.5))
    x = np.repeat(x[:, None], 2, axis=1).astype(np.float32)
    assert fc.true_peak_dbtp(x)[0] > 0 and not fc.check_peak(x, RATE, 0.0).passed


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_samples_that_are_not_numbers_fail_with_a_reason(loop, bad):
    x = loop.copy()
    x[5 * RATE, 1] = bad
    checks = fc.check(x)
    assert [c.name for c in checks if not c.passed] == ["audio"] and checks[0].at_s == pytest.approx(5)
    assert "nan" not in json.dumps(fc.summary(checks)).lower()


def _switch_song(chords):
    """24 bars at 120 BPM: a kick on 1 and between the beats, a snare on 3 (drums that colour the harmony unevenly),
    under ``chords``: ``(first beat, frequencies)``, each held until the next."""
    beats = np.sort(np.concatenate([np.arange(24) * 4 + k for k in (0, 1.75, 2.5)]))
    x = np.random.default_rng(9).standard_normal(BARS * 4 * BEAT) * 0.002
    snare = np.random.default_rng(10).standard_normal(int(0.1 * RATE)) * np.exp(-np.arange(int(0.1 * RATE)) / (0.025 * RATE))
    for at, sound, gain in [(b, _tone(55, 0.25, 0.08), 0.5) for b in beats] + [(4 * b + 2, snare, 0.15) for b in range(24)]:
        a = int(at * BEAT)
        x[a : a + len(sound)] += gain * sound[: len(x) - a]
    for (at, notes), end in zip(chords, [c[0] for c in chords[1:]] + [BARS * 4]):
        t = np.arange(int(max(at, 0) * BEAT), int(end * BEAT)) / RATE
        x[int(max(at, 0) * BEAT) : int(end * BEAT)] += 0.05 * sum(np.sin(2 * np.pi * f * t) for f in notes)
    return x[::2]                                                  # the analysis rate


CHORDS = ((220, 262, 330), (175, 220, 262), (131, 196, 330), (196, 247, 294))


def test_a_chord_that_never_changes_does_not_judge_the_switch():
    check = fc.check_switch(_switch_song([(0, CHORDS[0])]), 120, 8)
    assert not check.judged and not check.passed


@pytest.mark.parametrize("off", [0, 1, 2])
def test_moving_chords_still_judge_the_switch(off):
    check = fc.check_switch(_switch_song([(4 * b + off - 4 * (b == 0), CHORDS[b % 4]) for b in range(24)]), 120, 8)
    assert check.judged and check.passed == (off == 0) and check.value == off


def test_a_chord_loop_of_one_bar_still_judges_the_switch():
    check = fc.check_switch(_switch_song([(2 * k, CHORDS[k % 2]) for k in range(48)]), 120, 8)
    assert check.judged


# ---- each limit on its own: a file just past it, whose other checks do not cover for it


def test_wander_out_and_back_is_drift(loop):
    x = np.concatenate((loop, loop))
    t = np.arange(len(x), dtype=float)                             # twice 45 ms late and back on time: no jump, no trend
    check, _ = _tempo(_resample(x, t - 0.045 * RATE * np.sin(2 * np.pi * t / len(x)) ** 2))
    assert not check.passed and check.limit == fc.DRIFT_LIMIT_MS and check.value > fc.DRIFT_LIMIT_MS


def test_beat_in_a_small_part_of_the_file_is_not_verified(loop):
    x = np.random.default_rng(8).standard_normal((len(loop) * 3, 2)).astype(np.float32) * 0.02
    x[: 12 * 4 * BEAT] += loop[: 12 * 4 * BEAT]
    check, _ = _tempo(x)
    assert not check.passed and not check.judged


@pytest.mark.parametrize("bar", [1, 6])
def test_one_louder_bar_is_not_steady(loop, bar):
    x = loop * 0.5
    x[(bar - 1) * 4 * BEAT : bar * 4 * BEAT] *= 10 ** (3 / 20)
    check = _by_name(x)["intro_steady"]
    assert not check.passed and check.bar == bar and check.value == pytest.approx(3, abs=0.2)


def test_a_verse_that_drops_the_songs_bass_does_not_make_the_intros_bass_wrong(loop):
    x = loop * 0.4
    low = sosfiltfilt(butter(4, 200, "lowpass", fs=RATE, output="sos"), x, axis=0)
    a, b = 8 * 4 * BEAT, 16 * 4 * BEAT
    x[a:b] -= 0.8 * low[a:b]                                       # verse 1 without most of its bass
    check = _by_name(x)["intro_bass"]
    assert check.passed and "fullest" in check.why
    x[:a] += 1.0 * low[:a]                                         # ... and an intro with more than the song ever has
    assert not _by_name(x)["intro_bass"].passed


def test_intro_louder_than_the_song(loop):
    x = loop * 0.5
    x[: 8 * 4 * BEAT] *= 10 ** (5 / 20)
    found = _by_name(x)
    assert not found["intro_level"].passed and found["intro_level"].value > 3
    assert not found["intro_bass"].passed and found["intro_bass"].value > 3


def test_intro_far_under_the_part_right_after_it(loop):
    x = loop.copy()
    x[: 8 * 4 * BEAT] *= 10 ** (-3 / 20)                           # inside 4 dB of the fullest, not 3 dB of the entry
    check = _by_name(x)["intro_level"]
    assert not check.passed and -4 < check.value < -3


def test_hits_between_the_beats_are_not_beat_one():
    times, seconds = _times((96, 120))
    x = _hits(times[:-1] + 0.25, seconds)
    x[: int(0.05 * RATE)] += 0.3 * _tone(200, 0.05, 0.02)[:, None].astype(np.float32)       # a sound at the very start
    check = _by_name(x)["beat_one"]
    assert not check.passed and "ms into each beat" in check.why


def test_short_cut_out_inside_a_beat(loop):
    x = loop + 0.05 * np.sin(2 * np.pi * 220 * np.arange(len(loop)) / RATE)[:, None].astype(np.float32)
    x[int(9.4 * BEAT) : int(9.8 * BEAT)] = 0.0                     # 200 ms after the hit: the beat's level hardly moves
    check = _by_name(x)["intro_gaps"]
    assert not check.passed and "cuts out" in check.why and check.bar == 3


def test_beat_that_nearly_drops_out(loop):
    x = loop.copy()
    x[9 * BEAT : 10 * BEAT] *= 10 ** (-20 / 20)                    # not silent
    check = _by_name(x)["intro_gaps"]
    assert not check.passed and "drops out" in check.why and check.bar == 3


def test_missing_drums_under_a_held_note():
    times, seconds = _times((96, 120))
    x = _hits(np.delete(times, 9), seconds)
    x += 0.06 * np.sin(2 * np.pi * 220 * np.arange(len(x)) / RATE)[:, None].astype(np.float32)
    check = _by_name(x)["intro_gaps"]
    assert not check.passed and "miss a beat" in check.why and check.bar == 3


def test_bass_mostly_out_of_phase(loop):
    x = loop.copy()
    x[:, 1] *= -0.4                                                # the mono sum keeps some bass, 8 dB down
    check = _by_name(x)["mono_bass"]
    assert not check.passed and check.value > -20


def test_peak_just_over_the_ceiling(loop):
    peak = 10 ** (fc.true_peak_dbtp(loop)[0] / 20)
    assert not _by_name(loop * (10 ** (-0.5 / 20) / peak))["true_peak"].passed
    assert _by_name(loop * (10 ** (-1.1 / 20) / peak))["true_peak"].passed


def test_an_unjudged_check_alone_stops_a_pass():
    good, unknown = fc.Check("a", True, 0.0, 1.0, "fine"), fc.Check("b", True, None, 1.0, "no evidence", judged=False)
    assert fc.summary([good])["passed"]
    result = fc.summary([good, unknown])
    assert not result["passed"] and result["not_judged"] == ["b"] and not result["failed"]
    assert not fc.summary([])["passed"]


def test_nothing_after_the_intro_is_not_judged(loop):
    found = _by_name(loop[: 8 * 4 * BEAT])
    assert not found["intro_level"].judged and not found["switch_on_bar"].judged
    assert not found["switch_on_bar"].passed
    assert not fc.summary(list(found.values()))["passed"]


# ---- faults an independent review slipped past the gate


def _offbeat(gain, freq=55, decay=0.08, clap=True, bass_attack=0.002):
    """96 beats at 120 BPM: a kick (level 0.5) on every beat, a bass of level ``0.5 * gain`` between the beats, an
    off-beat hat, and optionally a clap on beats 2 and 4."""
    rng = np.random.default_rng(12)
    noise = rng.standard_normal(int(0.08 * RATE)) * np.exp(-np.arange(int(0.08 * RATE)) / (0.02 * RATE))
    hat = np.diff(rng.standard_normal(int(0.03 * RATE)), prepend=0.0) * np.exp(-np.arange(int(0.03 * RATE)) / (0.006 * RATE))
    bass = _tone(freq, 0.22, decay)
    bass *= np.minimum(1.0, np.arange(len(bass)) / (bass_attack * RATE))
    x = np.zeros(96 * BEAT)
    for k in range(96):
        for at, sound, level in ((0, _tone(55, 0.22, 0.08), 0.5), (BEAT // 2, bass, 0.5 * gain),
                                 (BEAT // 2, hat, 0.03), (0, noise, 0.2 * (clap and k % 2))):
            a = k * BEAT + at
            part = sound[: len(x) - a]
            x[a : a + len(part)] += level * part
    return np.repeat(x[:, None], 2, axis=1).astype(np.float32)


def _start(audio):
    return fc.check_start(audio.mean(axis=1)[::2].astype(float), 120)


@pytest.mark.parametrize("clap", [True, False])
@pytest.mark.parametrize("gain, freq, decay", [(0.15, 55, 0.08), (0.5, 55, 0.08), (0.8, 82, 0.2), (1.0, 55, 0.08),
                                               (1.0, 110, 0.3), (1.3, 65, 0.15), (1.8, 55, 0.2)])
def test_off_beat_bass_is_not_a_fault_and_half_a_beat_off_never_passes(gain, freq, decay, clap):
    x = _offbeat(gain, freq, decay, clap)
    good, shifted = _start(x), _start(x[BEAT // 2 :])
    assert good.passed or not good.judged, good.why
    assert not shifted.passed, shifted.why
    if clap:                                                       # the backbeat settles it
        assert good.passed and (not shifted.passed)
    elif not good.judged:
        assert "cannot be told" in good.why


def test_a_three_three_two_drum_is_on_the_start_and_half_a_beat_late_is_not():
    kick, x = _tone(55, 0.22, 0.08), np.zeros(96 * BEAT)
    for pair in range(48):
        for sixteenth in (0, 3, 6):
            a = pair * 2 * BEAT + sixteenth * BEAT // 4
            part = kick[: len(x) - a]
            x[a : a + len(part)] += 0.5 * part
    x = np.repeat(x[:, None], 2, axis=1).astype(np.float32)
    assert _start(x).passed
    late = _start(x[BEAT // 2 :])
    assert not late.passed, late.why


def test_a_three_three_two_drum_under_a_busy_bass_is_read_in_the_mid_band():
    drum, bass, x = _tone(320, 0.12, 0.03), _tone(60, 0.2, 0.08), np.zeros(96 * BEAT)
    for pair in range(48):
        for sixteenth, sound in [(0, drum), (3, drum), (6, drum), (1, bass), (2, bass), (4, bass), (6, bass)]:
            a = pair * 2 * BEAT + sixteenth * BEAT // 4
            part = sound[: len(x) - a]
            x[a : a + len(part)] += 0.4 * part
    x = np.repeat(x[:, None], 2, axis=1).astype(np.float32)
    assert _start(x).passed
    assert not _start(x[BEAT // 2 :]).passed


def _saidi(bars, note):
    """Low drum on 1, 2-and and 3, a click on 1-and and 4, over a held bass ``note(bar)``."""
    drum, clap = _tone(90, 0.12, 0.03), _tone(900, 0.06, 0.01)
    x = np.zeros((bars + 1) * 4 * BEAT)
    for bar in range(bars):
        for eighth, sound in [(0, 0.4 * drum), (3, drum), (4, 0.4 * drum), (1, clap), (6, clap)]:
            a = bar * 4 * BEAT + eighth * BEAT // 2
            x[a : a + len(sound)] += 0.5 * sound
        t = np.arange(4 * BEAT) / RATE
        x[bar * 4 * BEAT : (bar + 1) * 4 * BEAT] += 0.1 * np.sin(2 * np.pi * note(bar) * t)
    return np.repeat(x[:, None], 2, axis=1).astype(np.float32)


def test_the_bass_notes_place_a_beat_the_drums_leave_open():
    changing = _saidi(40, lambda bar: (110.0, 146.8, 98.0, 130.8)[bar % 4])
    assert _start(changing).passed
    assert not fc.check_start(changing.mean(axis=1)[::2].astype(float), BPM, bass=False).passed      # the drums alone do not tell
    assert not _start(changing[BEAT // 2 :]).passed
    assert not _start(_saidi(40, lambda bar: 110.0)).passed                # one held note says nothing
    assert not _start(changing[: 16 * 4 * BEAT]).passed                    # nor do sixteen bars


def _counted(low_beats, bars=8):
    """Hats on every beat; a low drum half a beat after the beats ``low_beats`` of each bar."""
    x = np.zeros((bars * 4 + 1) * BEAT)
    for beat in range(bars * 4):
        hits = [(beat * BEAT, _tone(6000, 0.05, 0.02) * 0.3)]
        if beat % 4 in low_beats:
            hits.append((beat * BEAT + BEAT // 2, _tone(60, 0.2, 0.08)))
        for at, hit in hits:
            x[at : at + len(hit)] += hit
    return np.repeat(x[:, None], 2, axis=1).astype(np.float32)


def test_hats_that_count_the_beats_place_a_low_drum_after_every_other_beat():
    song = _counted((1, 3))
    assert _start(song).passed
    assert not _start(song[BEAT // 2 :]).judged or not _start(song[BEAT // 2 :]).passed
    assert not _start(_counted((0, 1, 2, 3))).passed      # at every beat it is a kick half a beat off
    assert not fc.tops_count_the_beats(np.zeros((2, fc.BEAT_BINS)), np.zeros((2, fc.BEAT_BINS)))


def test_half_a_beat_off_fails_the_whole_file(loop):
    result = fc.summary(fc.check(loop[BEAT // 2 :]))
    assert "beat_one" in result["failed"]


def _stepped(loop, ms):
    k, d = 32 * BEAT, int(abs(ms) * RATE / 1000)
    rest = np.concatenate((np.zeros((d, 2), np.float32), loop[k:])) if ms > 0 else loop[k + d :]
    return np.concatenate((loop[:k], rest))


@pytest.mark.parametrize("ms", [14, -14, 8])
def test_step_at_the_switch(loop, ms):
    check = _by_name(_stepped(loop, ms))["switch_timing"]
    assert check.judged and not check.passed and check.value == pytest.approx(abs(ms), abs=2)
    assert _by_name(loop)["switch_timing"].passed


def test_switch_timing_without_a_shared_drum_is_not_judged(loop):
    x = loop.copy()
    x[32 * BEAT :] = (0.2 * np.sin(2 * np.pi * 220 * np.arange(len(x) - 32 * BEAT) / RATE))[:, None]
    check = _by_name(x)["switch_timing"]
    assert not check.judged and not check.passed


def test_peak_limit_is_the_spec_limit(loop):
    peak = 10 ** (fc.true_peak_dbtp(loop)[0] / 20)
    assert not _by_name(loop * (10 ** (-0.85 / 20) / peak))["true_peak"].passed


def test_silent_bar_later_in_the_song(loop):
    x = loop.copy()
    x[48 * BEAT : 52 * BEAT] = 0.0
    alone = _by_name(x)["song_gaps"]
    assert not alone.judged and not alone.passed and alone.bar == 13 and "source" in alone.why
    check = _by_name(x, source=loop)["song_gaps"]
    assert check.judged and not check.passed and check.bar == 13
    own = _by_name(x, source=0.7 * x)["song_gaps"]                  # the song's own break
    assert own.judged and own.passed
    assert _by_name(loop)["song_gaps"].passed and _by_name(loop, source=loop)["song_gaps"].passed


def test_muted_beat_later_is_found_against_the_source(loop):
    x = loop.copy()
    x[50 * BEAT : 51 * BEAT] *= 0.05
    check = _by_name(x, source=loop)["song_gaps"]
    assert not check.passed and check.bar == 13


def test_click_later_in_the_song(loop):
    x = loop.copy()
    x[50 * BEAT + BEAT // 4] += 0.5
    alone = _by_name(x)["clicks"]
    assert not alone.judged and not alone.passed and alone.bar == 13 and "source" in alone.why
    check = _by_name(x, source=loop)["clicks"]
    assert check.judged and not check.passed and check.bar == 13
    assert _by_name(x, source=0.7 * x)["clicks"].passed


def test_quiet_entry_cannot_hide_a_loud_intro(loop):
    x = loop.copy() * 0.3
    x[8 * 4 * BEAT : 16 * 4 * BEAT] *= 10 ** (-9 / 20)
    x[: 8 * 4 * BEAT] *= 10 ** (8 / 20)                            # 8 dB over the fullest part
    found = _by_name(x)
    assert not found["intro_level"].passed and found["intro_level"].value > 3


def test_intro_must_not_end_louder_than_the_first_bars_of_the_song(loop):
    x = loop * 0.7
    x[: 8 * 4 * BEAT] *= 10 ** (2.5 / 20)
    check = _by_name(x)["intro_end"]
    assert check.judged and not check.passed and check.value > 1
    assert _by_name(loop)["intro_end"].passed
    assert _by_name(x, source=0.8 * x)["intro_end"].passed          # the song does the same step itself
    assert not _by_name(x, source=loop)["intro_end"].passed
    other = np.random.default_rng(13).standard_normal((len(x), 2)).astype(np.float32) * 0.1
    check = _by_name(x, source=other)["intro_end"]
    assert not check.judged and not check.passed                    # a source without the entry excuses nothing


def test_long_dead_ending(loop):
    dead = np.concatenate((loop, np.zeros((4 * RATE, 2), np.float32)))
    check = _by_name(dead)["ending"]
    assert not check.passed and check.value == pytest.approx(4, abs=0.2)
    assert not _by_name(dead, source=loop)["ending"].passed
    assert _by_name(np.concatenate((loop, np.zeros((2 * RATE, 2), np.float32))))["ending"].passed
    faded = loop.copy()
    faded[-8 * RATE :] *= (10 ** (np.linspace(0, -120, 8 * RATE) / 20))[:, None].astype(np.float32)
    assert not _by_name(faded)["ending"].passed                     # without the source nothing shows it is the song's
    assert _by_name(faded, source=faded)["ending"].passed
    assert not _by_name(dead, source=dead)["ending"].passed         # the same dead air, but no fade


@pytest.mark.parametrize("offset", [0, 1])
def test_a_break_of_the_song_is_its_own_even_half_an_analysis_sample_away(loop, offset):
    rng = np.random.default_rng(5)
    song = loop + np.repeat(rng.normal(0, 0.12, len(loop))[:, None], 2, axis=1).astype(np.float32)     # full-range sound
    song[14 * 4 * BEAT:14 * 4 * BEAT + BEAT] *= 0.01
    source = np.concatenate([np.zeros((RATE * 3 + offset, 2), np.float32), song])
    assert _by_name(song, source=source)["song_gaps"].passed
    ours = song.copy()
    ours[18 * 4 * BEAT:18 * 4 * BEAT + BEAT] *= 0.01
    assert not _by_name(ours, source=source)["song_gaps"].passed


def test_loudness_is_a_note_and_never_fails_the_file(loop):
    quiet = loop * 0.1
    check = _by_name(quiet)["loudness"]
    assert check.advisory and not check.passed and check.value < -20
    result = fc.summary(fc.check(quiet))
    assert result["passed"] and "loudness" not in result["failed"] and check.why in result["notes"]
    assert _by_name(quiet, loudness_capped=True)["loudness"].passed


def test_capped_excuses_only_a_quieter_file(loop):
    loud = loop * (10 ** ((-8.0 - _by_name(loop)["loudness"].value) / 20))
    assert not _by_name(loud, loudness_capped=True)["loudness"].passed


def test_beat_one_is_not_guessed_when_a_fill_drowns_the_clap():
    """Song 21: kicks on and between the beats, claps on 2 and 4, and a low drum fill between the beats as loud as them."""
    rng, beats, n = np.random.default_rng(3), 48, int(0.06 * RATE)
    fade, t = np.exp(-np.arange(n) / (0.012 * RATE)), np.arange(n) / RATE
    x = np.zeros(((beats + 1) * BEAT, 2), np.float32)

    def hit(beat, sound):
        a = int(beat * BEAT)
        x[a : a + n] += sound[:, None].astype(np.float32)

    kick, tom = np.sin(2 * np.pi * 60 * t) * fade, np.sin(2 * np.pi * 500 * t) * fade
    clap = rng.normal(0, 0.25, n) * fade
    for b in range(beats):
        hit(b, 0.5 * kick)
        hit(b + 0.5, 0.45 * kick)
        if b % 2:
            hit(b, clap)
    clean = fc.check_start(x.mean(axis=1)[::2].astype(float), BPM)
    assert clean.passed
    for b in range(1, beats, 2):
        hit(b + 0.5, 0.35 * tom)
    filled = fc.check_start(x.mean(axis=1)[::2].astype(float), BPM)
    assert not filled.judged and filled.value is None


def _offbeat_song(beats=160, clap_from=0, late_intro=0, shift=0.0):
    """Kick between the lines (slots 0, 1, 3, 5 of the bar), clap on 2 and 4, a bass note a bar on beat 1.
    ``late_intro``: that many first beats have their kick half a beat late; ``shift``: the whole file starts later."""
    rng, n = np.random.default_rng(7), int(0.06 * RATE)
    fade, t = np.exp(-np.arange(n) / (0.012 * RATE)), np.arange(n) / RATE
    x = np.zeros((int((beats + 1) * BEAT), 2), np.float32)
    kick, clap = np.sin(2 * np.pi * 60 * t) * fade, rng.normal(0, 0.25, n) * fade

    def hit(beat, sound):
        a = int(beat * BEAT)
        x[a : a + len(sound)] += sound[: len(x) - a, None].astype(np.float32)

    hit(0, 0.1 * rng.normal(0, 1, 200))                                   # something sounds at the very start
    for bar in range(beats // 4):
        first = 4 * bar
        for place in ((0.5, 1.5, 2.5, 3.5) if first < late_intro else (0, 0.5, 1.5, 2.5)):
            hit(first + place, 0.5 * kick)
        for place in (1, 3):
            if first >= clap_from:
                hit(first + place, clap)
        note = np.arange(4 * BEAT) / RATE
        x[first * BEAT : (first + 4) * BEAT] += (0.1 * np.sin(2 * np.pi * (110.0, 146.8, 98.0, 130.8)[bar % 4] * note))[:, None]
    return x[int(shift * BEAT) :]


def test_offbeat_kicks_with_claps_and_bass_on_the_lines_pass():
    assert _start(_offbeat_song()).passed


def test_the_same_song_half_a_beat_late_fails():
    check = _start(_offbeat_song(shift=0.5))
    assert check.judged and not check.passed


def test_an_intro_whose_kick_is_half_late_does_not_fail_a_song_that_is_on():
    check = _start(_offbeat_song(late_intro=32))
    assert check.passed or not check.judged, check.why


def test_a_clap_that_enters_after_the_first_32_beats_still_counts():
    check, votes = fc.start_votes(_offbeat_song(clap_from=32).mean(axis=1)[::2].astype(float), BPM)
    assert votes["backbeat"] == "on", check.why


@pytest.mark.parametrize("low, back, harmony, verdict", [
    ("on", None, None, True), (None, None, "on", True), (None, None, None, None),
    (None, "on", None, None),                           # the backbeat alone never passes
    ("half", None, None, False), (None, "half", None, False), (None, None, "half", False),
    ("half", "half", None, False), (None, "half", "half", False),
    ("half", "on", None, None), ("on", "half", None, None),
    ("half", None, "on", None), (None, "half", "on", True), ("on", "on", "half", None),
])
def test_the_start_rule(low, back, harmony, verdict):
    assert fc.start_rule({"low": low, "backbeat": back, "harmony": harmony}) is verdict


@pytest.mark.parametrize("back, opening, verdict", [
    ("on", "on", True), (None, "on", True), ("half", "on", None), (None, "half", False), ("on", "half", None),
])
def test_the_first_bars_clap_still_decides_for_a_low_drum_on_both_sides(back, opening, verdict):
    assert fc.start_rule({"low": None, "backbeat": back, "harmony": None}, opening=opening) is verdict


def test_a_drum_pattern_outweighs_a_clap_unless_the_bass_denies_it():
    votes = {"low": "on", "backbeat": "half", "harmony": None}
    assert fc.start_rule(votes, pattern=True) is True
    assert fc.start_rule({**votes, "harmony": "half"}, pattern=True) is None


@pytest.mark.parametrize("passed, judged, votes, holds, warned", [
    (True, True, {"low": "on"}, True, False),
    (False, False, {"low": None, "backbeat": "on"}, True, True), (False, False, {"low": "on", "harmony": "half"}, True, True),
    (False, False, {"low": None, "backbeat": None}, False, False),          # nothing says anything: rejected, as before
    (False, False, {"low": "half", "backbeat": "on"}, False, False),
    (False, True, {"low": "half"}, False, False), (False, True, {}, False, False),
])
def test_a_loop_not_judged_needs_a_kind_that_says_on_and_no_low_drum_that_says_half(monkeypatch, passed, judged, votes,
                                                                                   holds, warned):
    check = fc.Check("beat_one", passed, None, 20.0, "who said what", 0.0, 1, judged)
    monkeypatch.setattr(fc, "start_votes", lambda mono, bpm, bass=True: (check, votes))
    got, warning = fc.start_holds(np.zeros(8), BPM)
    assert got is holds and bool(warning) is warned


@pytest.mark.parametrize("holds, warning", [(True, "beat 1 of the loop is not judged: x"), (True, None), (False, None)])
def test_both_loop_callers_follow_start_holds_and_keep_its_warning(monkeypatch, holds, warning):
    monkeypatch.setattr(fc, "start_holds", lambda x, bpm, bass=True: (holds, warning))
    monkeypatch.setattr(fc, "check_phrase", lambda x, bpm, bars: fc.Check("intro_phrase", True, 0.0, 0.0, ""))
    monkeypatch.setattr(groove_build, "_module", lambda name: fc)
    audio = np.zeros((RATE, 2), np.float32)
    song = SimpleNamespace(mix=np.zeros((4 * RATE, 2), np.float32), rate=RATE, bpm=BPM, at=lambda bar: bar * 100)
    groove = SimpleNamespace(audio=audio, entry_bar=1, n_bars=8, report={})
    assert groove_build._file_passes(song, groove) is holds
    assert groove.report.get("start_warning") == warning
    candidate = {}
    phrases = SimpleNamespace(render=lambda c, melody: (audio, {}), song=song)
    assert groove_loop._lands_on_one(phrases, candidate) is holds
    assert candidate.get("start_warning") == warning


def test_a_backbeat_that_few_blocks_speak_for_is_silent():
    """A kick on every beat tells odd from even nowhere; a clap on 2 and 4 in only 2 of 10 blocks does not speak."""
    rng, n = np.random.default_rng(9), int(0.06 * RATE)
    fade, t = np.exp(-np.arange(n) / (0.012 * RATE)), np.arange(n) / RATE
    kick, clap = np.sin(2 * np.pi * 60 * t) * fade, rng.normal(0, 0.25, n) * fade
    for clap_from, said in ((256, None), (0, "on")):
        x = np.zeros(321 * BEAT)
        for beat in range(320):
            x[beat * BEAT : beat * BEAT + n] += 0.5 * kick
            if beat % 2 and beat >= clap_from:
                x[beat * BEAT : beat * BEAT + n] += clap
        assert fc.start_votes(x[::2], BPM)[1]["backbeat"] == said
