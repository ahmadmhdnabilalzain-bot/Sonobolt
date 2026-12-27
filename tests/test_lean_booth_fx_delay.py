"""The delay family (DJAI-576): each effect does what its name says, measured on test sounds."""
import numpy as np
import pytest

from djai.lean.booth import fx_delay, fx_registry
from djai.lean.daw.timeline import TempoMap

RATE = 44100
BEAT = RATE // 2                     # 120 BPM
TEMPO = TempoMap(np.arange(200) * 0.5, 4, RATE)


def _run(kind, x, start=0, stop=None, chunk=None, **settings):
    fx = fx_delay.Delay(kind, start, len(x) if stop is None else stop, **settings).bind(TEMPO, RATE)
    step = chunk or len(x)
    return np.concatenate([fx.process(x[a:a + step], a) for a in range(0, len(x), step)])


def _stereo(mono):
    return np.repeat(np.asarray(mono, float)[:, None], 2, axis=1)


def _burst(seconds=4.0, at=1000, length=2000, hz=1000.0):
    x = np.zeros(int(seconds * RATE))
    x[at:at + length] = 0.5 * np.sin(2 * np.pi * hz * np.arange(length) / RATE) * np.hanning(length)
    return _stereo(x)


def _wet(kind, x, **kw):
    return (_run(kind, x, **kw) - x)[:, 0]


def _rms(x, a, n=2000):
    return float(np.sqrt(np.mean(x[a:a + n] ** 2)))


def _peak_hz(x, a, n=8192):
    spec = np.abs(np.fft.rfft(x[a:a + n] * np.hanning(n), 1 << 18))
    return float(np.argmax(spec)) * RATE / (1 << 18)


@pytest.mark.parametrize("kind", fx_delay.KINDS)
def test_nothing_before_the_start_and_any_chunking_gives_the_same(kind):
    x = _stereo(np.random.default_rng(1).standard_normal(2 * RATE) * 0.1)
    whole = _run(kind, x, start=20000, stop=60000)
    assert np.array_equal(whole[:20000], x[:20000])
    assert np.allclose(_run(kind, x, start=20000, stop=60000, chunk=997), whole, atol=1e-9)
    assert np.isfinite(whole).all() and np.abs(whole).max() < 3


def test_dub_repeats_on_the_beat_and_gets_darker():
    x = _stereo(np.zeros(4 * RATE))
    x[1000:1400] = np.random.default_rng(2).standard_normal((400, 1)) * 0.3
    wet = _wet("dub", x, beats=1, feedback=0.8, level=0, high_hz=3000, drive=0)
    assert _rms(wet, BEAT + 1000, 600) > 0.01 and _rms(wet, BEAT // 2, 600) < 1e-6

    def centre(a):
        spec = np.abs(np.fft.rfft(wet[a:a + 4096]))
        return float((spec * np.arange(len(spec))).sum() / spec.sum())

    assert centre(3 * BEAT + 1000) < 0.85 * centre(BEAT + 1000)


def test_tape_bends_the_pitch_down_as_the_delay_grows():
    t = np.arange(8 * RATE) / RATE
    x = _stereo(0.3 * np.sin(2 * np.pi * 440 * t))
    wet = _wet("tape", x, beats=0.5, to_beats=2, feedback=0.0, level=0, drive=0)
    assert _peak_hz(wet, 3 * RATE) < 440 * 0.95          # the read head falls behind: lower
    held = _wet("tape", x, beats=0.5, to_beats=0.5, feedback=0.0, level=0, drive=0)
    assert _peak_hz(held, 3 * RATE) == pytest.approx(440, abs=2)


def test_reverse_gives_the_slice_back_backwards_right_after_it():
    x = _stereo(np.zeros(3 * RATE))
    ramp = np.linspace(0.05, 0.4, BEAT // 2)
    x[BEAT // 4:BEAT // 4 + len(ramp)] = ramp[:, None]
    wet = _wet("reverse", x, beats=1, feedback=0.0, level=0)
    back = wet[BEAT:2 * BEAT]
    assert np.allclose(back[300:-300], x[:BEAT, 0][::-1][300:-300], atol=1e-9)
    assert np.abs(wet[:BEAT]).max() == 0


def test_pitch_echo_climbs_by_its_semitones_at_every_repeat():
    x = _burst(length=BEAT // 2, hz=500)
    wet = _wet("pitch", x, beats=1, semitones=4, feedback=0.9, level=0)
    first, second = (_peak_hz(wet, k * BEAT + 2000) for k in (1, 2))
    assert first == pytest.approx(500 * 2 ** (4 / 12), rel=0.03)
    assert second == pytest.approx(500 * 2 ** (8 / 12), rel=0.04)


def test_rising_echo_lasts_longer_than_a_plain_one_and_loses_its_low_end():
    x = _burst(seconds=8, hz=200, length=4000)
    rising = _wet("rising", x, beats=1, feedback=0.4, level=0, low_hz=40, stop=6 * RATE)
    assert _rms(rising, BEAT + 1000, 4000) > 0.01
    assert _rms(rising, 6 * BEAT + 1000, 4000) < _rms(rising, BEAT + 1000, 4000)        # 200 Hz is filtered away
    high = _burst(seconds=8, hz=6000, length=4000)
    kept = _wet("rising", high, beats=1, feedback=0.4, level=0, stop=7 * RATE)
    plain = _wet("dub", high, beats=1, feedback=0.4, level=0, high_hz=16000, drive=0, stop=7 * RATE)
    assert _rms(kept, 8 * BEAT + 1000, 4000) > 4 * _rms(plain, 8 * BEAT + 1000, 4000)


@pytest.mark.parametrize("kind,given,words", [
    ("flutter", {}, "delay is one of"), ("dub", {"semitones": 3}, "not semitones"), ("pitch", {"semitones": 30}, "from -12 to 12"),
    ("tape", {"beats": 0}, "beats is from"), ("reverse", {"feedback": True}, "feedback is from")])
def test_what_cannot_be_played_is_refused_in_words(kind, given, words):
    with pytest.raises(ValueError, match=words):
        fx_delay.Delay(kind, 0, 100, **given)


def test_a_setting_may_move_and_the_registry_reads_a_score():
    def frame_of(bar):
        return int(round((bar - 1) * 4 * BEAT))

    item = {"kind": "delay.dub", "at": 2, "beats": 4, "time": 1, "feedback": 0.8, "level": [[2, -30], [4, 0]], "high_hz": 16000, "drive": 0}
    assert fx_registry.check(item, 1, 9) == []
    x = _burst(seconds=10, at=frame_of(2), length=4000)
    fx = fx_registry.make(item, frame_of).bind(TEMPO, RATE)
    wet = (fx.process(x, 0) - x)[:, 0]
    early, late = _rms(wet, frame_of(2) + BEAT, 4000), _rms(wet, frame_of(2) + 3 * BEAT, 4000)
    assert late > 1.2 * early                            # +7.5 dB of the move beats two repeats at 0.8
    assert _rms(wet, frame_of(3) + BEAT, 4000) > 0.001          # the fifth repeat, after the four beats of the span
    assert fx_registry.tail_beats(item) == pytest.approx(1 * (np.log(0.01) / np.log(0.8) + 1))


@pytest.mark.parametrize("item,words", [
    ({"kind": "delay.flutter", "at": 1, "beats": 4}, "effect kinds are"), ({"kind": "delay.dub", "at": 1}, "missing or wrong"),
    ({"kind": "delay.dub", "at": 8, "beats": 16}, "outside mix bars"),
    ({"kind": "delay.dub", "at": 1, "beats": 4, "time": [[2, 1], [1, 2]]}, "as a move")])
def test_the_registry_says_what_cannot_be_played(item, words):
    assert words in fx_registry.check(item, 1, 9)[0]


def test_full_feedback_stays_bounded_and_the_manual_names_every_kind():
    x = _stereo(0.9 * np.sin(2 * np.pi * 440 * np.arange(8 * RATE) / RATE))
    assert np.abs(_run("dub", x, beats=0.0625, feedback=0.95, level=0, drive=0, low_hz=40, high_hz=16000)).max() < 3
    said = fx_registry.manual()
    assert all(k in said for k in fx_registry.kinds()) and "time 0.0625 to 4" in said
