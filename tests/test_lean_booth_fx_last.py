"""The last effect features (DJAI-576): tap and beat delay, reverb pre-delay and size, short rolls, retro stretch, flanger,
banded dirt, flutter and tape. Test signals only: nothing here says how any of it sounds."""
import numpy as np
import pytest

from djai.lean.booth import engine, fx_delay, fx_registry, fx_reverb
from djai.lean.daw.automation import Lane
from djai.lean.daw.timeline import TempoMap
from test_lean_booth_controls import BAR, _burst, _score, _tones

RATE = 44100
BEAT = RATE // 2                    # 120 BPM
TEMPO = TempoMap(np.arange(200) * 0.5, 4, RATE)
START, STOP = 2 * BEAT, 6 * BEAT


def _fx(kind, at_beat=2, beats=4, **set_):
    def at_frame(bar):
        return int(round((bar - 1) * 4 * BEAT))

    def lane_of(points, hz):
        return Lane([(at_frame(p[0]), *p[1:]) for p in points])

    return fx_registry.make({"kind": kind, "at": 1 + at_beat / 4, "beats": beats, **set_}, at_frame, lane_of)


def _run(device, x, chunk=None):
    fx = device.bind(TEMPO, RATE)
    step = chunk or len(x)
    return np.concatenate([fx.process(x[a:a + step], a) for a in range(0, len(x), step)])


def _stereo(mono):
    return np.repeat(np.asarray(mono, float)[:, None], 2, axis=1)


def _noise(beats=12, gain=0.1, seed=3):
    return _stereo(np.random.default_rng(seed).standard_normal(beats * BEAT) * gain)


def _sine(hz, beats=12, gain=0.3):
    return _stereo(gain * np.sin(2 * np.pi * hz * np.arange(beats * BEAT) / RATE))


def _click(at, beats=16):
    x = np.zeros((beats * BEAT, 2))
    x[at:at + 100] = np.hanning(100)[:, None] * 0.8
    return x


def _rms(x, a, b):
    return float(np.sqrt(np.mean(x[int(a):int(b)] ** 2)))


def _band(x, lo, hi, a, b):
    part = x[int(a):int(b), 0]
    hz = np.fft.rfftfreq(len(part), 1 / RATE)
    power = np.abs(np.fft.rfft(part * np.hanning(len(part)))) ** 2
    return float(power[(hz >= lo) & (hz < hi)].sum())


def _peak_hz(x, a, b):
    part = x[int(a):int(b), 0]
    spec = np.abs(np.fft.rfft(part * np.hanning(len(part)), 1 << 18))
    return float(np.argmax(spec)) * RATE / (1 << 18)


CASES = {
    "taps": ("delay.taps", {}),
    "beat": ("delay.beat", {"time": [[1.5, 0.5, "hold"], [2, 0.25]]}),
    "predelay": ("reverb.hall", {"predelay": 80}),
    "size": ("reverb.plate", {"size": [[1.5, 0.3], [2.5, 1.8]]}),
    "roll": ("slice.roll", {"size": 1 / 128}),
    "retro": ("slice.retro", {}),
    "flanger": ("mod.flanger", {"step": 0.5, "every": 4}),
    "hard_low": ("dist.hard", {"band": 1}),
    "fuzz_high": ("dist.fuzz", {"band": 3}),
    "lofi": ("dist.lofi", {"flutter": 1, "tape": 1}),
}


@pytest.mark.parametrize("case", CASES)
def test_unchanged_outside_its_span_and_the_same_in_any_chunks(case):
    kind, settings = CASES[case]
    x = _noise(48)
    device = _fx(kind, **settings)
    whole = _run(device, x)
    assert np.array_equal(whole[:START], x[:START]) and np.isfinite(whole).all() and np.abs(whole).max() < 3
    for chunk in (997, 64, 30011):
        assert np.allclose(_run(_fx(kind, **settings), x, chunk=chunk), whole, atol=1e-6), chunk
    assert not np.allclose(whole[START:STOP], x[START:STOP], atol=0.005)
    if not kind.startswith(("delay.", "reverb.")):
        assert np.array_equal(whole[STOP:], x[STOP:])
    else:                                        # it rings, then is gone
        ringing = _fx(kind, **settings)          # silent is said of the last chunk, so play it in chunks
        _run(ringing, x, chunk=4000)
        assert ringing.tail_silent() and np.abs(whole - x)[-BEAT:].max() < 1e-4


def _echoes(wet):
    on = np.flatnonzero(np.abs(wet) > 0.01)
    starts = on[np.r_[True, np.diff(on) > 500]]
    return starts, [float(np.abs(wet[a:a + 200]).max()) for a in starts]


@pytest.mark.parametrize("settings,beats", [({"pattern": 2}, (0.75, 1.5)), ({}, (0.25, 0.5, 0.75, 1.0)),
                                            ({"pattern": 0, "tap1": 1.5, "tap2": 0.5, "tap4": 1.25}, (0.5, 1.25, 1.5))])
def test_taps_echo_at_the_written_places_each_softer(settings, beats):
    x = _click(START + 1000)
    wet = (_run(_fx("delay.taps", feedback=0, level=0, fall=6, **settings), x) - x)[:, 0]
    starts, peaks = _echoes(wet)
    assert (starts - (START + 1000)) / BEAT == pytest.approx(beats, abs=0.01)
    assert 20 * np.log10(np.array(peaks) / peaks[0]) == pytest.approx(-6 * np.arange(len(beats)), abs=0.1)


def test_taps_send_the_last_one_round_again_and_ring_for_it():
    x = _click(START + 1000)
    wet = (_run(_fx("delay.taps", pattern=2, feedback=0.5, level=0, fall=0), x) - x)[:, 0]
    starts, _ = _echoes(wet)
    assert (starts[:4] - (START + 1000)) / BEAT == pytest.approx((0.75, 1.5, 2.25, 3.0), abs=0.01)
    assert fx_registry.tail_beats({"kind": "delay.taps", "pattern": 6, "feedback": 0.5}) == pytest.approx(
        4 * (np.log(0.01) / np.log(0.5) + 1))


def test_beat_delay_switches_time_on_a_note_length_without_bending_or_clicking():
    x = _sine(200)
    device = fx_delay.Delay("beat", START, 10 * BEAT, feedback=0.0, level=0,
                            time=Lane([(0, 1.04, "hold"), (5 * BEAT, 0.48)]))
    wet = (_run(device, x) - x)[:, 0]
    d_old, d_new = BEAT, BEAT // 2          # 1.04 is taken as 1, 0.48 as 1/2
    before, after = slice(4 * BEAT, 4 * BEAT + 2000), slice(7 * BEAT, 7 * BEAT + 2000)
    assert np.allclose(wet[before], x[before.start - d_old:before.stop - d_old, 0], atol=1e-6)
    assert np.allclose(wet[after], x[after.start - d_new:after.stop - d_new, 0], atol=1e-6)
    change = slice(5 * BEAT - 500, 5 * BEAT + 2000)
    assert np.abs(np.diff(wet[change])).max() <= 1.2 * np.abs(np.diff(x[:, 0])).max()


def test_predelay_holds_the_room_back_by_its_milliseconds():
    x = _click(START + 1000)

    def first(ms):
        wet = (_run(_fx("reverb.plate", predelay=ms, level=0, low_hz=20, high_hz=18000), x) - x)[:, 0]
        return int(np.flatnonzero(np.abs(wet) > 1e-4)[0])

    assert first(150) - first(0) == pytest.approx(0.15 * RATE, abs=30)


def test_size_scales_how_long_the_room_rings_and_may_move():
    args = {"level": 0, "low_hz": 20, "high_hz": 18000, "decay": 1.0}

    def fall(at, **more):
        x = _click(at)
        wet = (_run(_fx("reverb.hall", at_beat=0, beats=12, **args, **more), x) - x)[:, 0]
        early, late = (_rms(wet, at + int(s * RATE), at + int((s + 0.1) * RATE)) for s in (0.05, 0.35))
        return 20 * np.log10(early / late)          # dB in 0.3 s: 18 / size for a 1 s room

    assert fall(1000, size=0.5) == pytest.approx(36, abs=6) and fall(1000, size=2) == pytest.approx(9, abs=4)
    moving = {"size": [[1, 0.5, "hold"], [2, 2]]}
    assert fall(1000, **moving) == pytest.approx(36, abs=6) and fall(5 * BEAT, **moving) == pytest.approx(9, abs=4)
    assert fx_reverb.PARAMS["size"].default == 1
    assert fx_registry.tail_beats({"kind": "reverb.hall", "decay": 2, "size": 2, "predelay": 500}) == pytest.approx(13.5)


@pytest.mark.parametrize("denominator", (64, 128))
def test_a_very_short_roll_repeats_its_slice_without_clicks(denominator):
    x = _sine(100)
    out = _run(_fx("slice.roll", size=1 / denominator), x)
    n = BEAT / denominator
    a = START + np.round(np.arange(40, 140) * n).astype(int)
    first = x[START + int(n * 0.3):START + int(n * 0.7), 0]
    for start in a[::17]:
        assert np.allclose(out[start + int(n * 0.3):start + int(n * 0.7), 0], first, atol=0.01)
    assert np.abs(np.diff(out[START - 300:STOP + 300, 0])).max() < 0.3 / (n / 4) * 1.5


def test_retro_goes_at_half_speed_keeps_the_pitch_and_is_back_on_time():
    x = _noise()
    grain = BEAT // 8
    out = _run(_fx("slice.retro"), x)
    for k in range(32):          # output grain k is deck grain k // 2
        a, src = (START + round(i * BEAT / 8) for i in (k, k // 2))
        assert np.allclose(out[a + 300:a + grain - 300], x[src + 300:src + grain - 300]), k
    assert np.array_equal(out[STOP:], x[STOP:])
    tone = _run(_fx("slice.retro", grain=0.25), _sine(1000))
    assert _peak_hz(tone, START + 500, START + BEAT // 4 - 500) == pytest.approx(1000, rel=0.02)
    third = _run(_fx("slice.retro", repeats=3), x)
    a, src = START + 8 * BEAT // 8, START + round(2 * BEAT / 8)          # grain 8 is deck grain 2
    assert np.allclose(third[a + 300:a + grain - 300], x[src + 300:src + grain - 300])


def _delay_heard(out, x, a, n=2048):
    """The flanger's delay in frames near ``a``, from the noise it was given: out = half x + half x late."""
    late = 2 * out[a:a + n, 0] - x[a:a + n, 0]
    lags = range(0, 260)
    return max(lags, key=lambda d: float(np.dot(late, x[a - d:a - d + n, 0])))


def test_flanger_sweeps_steps_on_the_beat_and_freezes():
    x = _noise(24)

    def path(**settings):
        out = _run(_fx("mod.flanger", at_beat=2, beats=16, every=8, **settings), x)
        return [_delay_heard(out, x, START + int((k + f) * BEAT), 512) for k in range(8) for f in (0.2, 0.7)]

    smooth, stepped = path(), path(step=1)
    assert len(set(smooth)) > 10 and max(smooth) == pytest.approx(0.005 * RATE, abs=10)
    assert stepped[0::2] == pytest.approx(stepped[1::2], abs=1) and len(set(stepped)) >= 4       # still within a beat
    held = path(freeze=[[1, 0, "hold"], [2, 1]])          # frozen from the render's beat 4, the span's beat 2
    assert held[4:] == pytest.approx([held[4]] * 12, abs=1) and held[0] != held[4]
    assert held[4] == pytest.approx(smooth[4], abs=25)


@pytest.mark.parametrize("kind", ("dist.hard", "dist.fuzz"))
@pytest.mark.parametrize("band,hz", [(1, (80, 700, 6000)), (2, (700, 80, 6000)), (3, (6000, 80, 700))])
def test_the_dirt_takes_its_band_and_leaves_the_rest(kind, band, hz):
    x = sum(_sine(f, gain=0.15) for f in hz)
    a, b = START + BEAT, STOP - 500

    def harmonics(f, out):          # what a bent tone at f throws up, over the tone
        return sum(_band(out, k * f - 8, k * f + 8, a, b) for k in (2, 3) if k * f < RATE / 2) / _band(out, f - 8, f + 8, a, b)

    out = _run(_fx(kind, band=band, drive=1.0), x)
    assert harmonics(hz[0], out) > 0.02
    for clean in hz[1:]:
        assert _band(out, clean - 8, clean + 8, a, b) == pytest.approx(_band(x, clean - 8, clean + 8, a, b), rel=0.15)
    assert _rms(out, a, b) == pytest.approx(_rms(x, a, b), rel=0.12)


def test_flutter_wavers_fast_and_tape_bends_softly():
    plain = {"rate_hz": 22050, "bits": 16, "wow": 0, "hiss": -60}
    x = _sine(1000)
    a, b = START + BEAT, STOP - 500

    def sides(**more):          # 9 Hz to either side of the tone
        out = _run(_fx("dist.lofi", **plain, **more), x)
        return (_band(out, 988, 994, a, b) + _band(out, 1006, 1012, a, b)) / _band(out, 997, 1003, a, b)

    assert sides(flutter=1) > 20 * sides()
    low = _sine(200)

    def third(**more):
        out = _run(_fx("dist.lofi", **plain, **more), low)
        return _band(out, 590, 610, a, b) / _band(out, 190, 210, a, b), _rms(out, a, b)

    (bent, loud), (straight, was) = third(tape=1), third()
    assert bent > 20 * straight and bent < 0.1 and loud == pytest.approx(was, rel=0.1)


NEW = ["delay.taps", "delay.beat", "slice.retro", "mod.flanger"]


@pytest.mark.parametrize("kind", NEW)
def test_a_score_plays_each_new_kind_on_a_play_and_on_a_scratch(kind):
    songs = {"01": _tones(), "03": _burst()}
    assert kind in fx_registry.effects() and f"- {kind}:" in fx_registry.manual()

    def render(score):
        refused, _ = engine.sc.check(score, songs, RATE)
        assert not refused, refused
        return engine.render(score, songs, limit=False).audio

    item = {"kind": kind, "at": 3, "beats": 4}
    plain, out = render(_score()), render(_score(fx=[item]))
    assert np.abs(out[:2 * BAR - 2000] - plain[:2 * BAR - 2000]).max() < 1e-6
    assert np.abs((out - plain)[2 * BAR:3 * BAR]).max() > 0.005
    score = _score()
    score["scratches"] = [{"at": 3, "song": "01", "part": "voice", "cue_bar": 1, "spec": {"pattern": "chirp", "beats": 4}}]
    bare = render(score)
    score["scratches"][0]["fx"] = [item]
    assert np.abs((render(score) - bare)[2 * BAR:3 * BAR]).max() > 0.002
