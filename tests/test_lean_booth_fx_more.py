"""The slice, pitch, modulation, distortion and macro families: each does what its name says, measured, and plays from a
score. Test signals only: nothing here says how any of it sounds."""
import time

import numpy as np
import pytest

from djai.lean.booth import engine, fx_registry
from djai.lean.daw.automation import Lane
from test_lean_booth_controls import BAR, _burst, _score, _tones

RATE = 44100
BEAT = RATE // 2                    # 120 BPM
KINDS = ("slice.gate", "slice.stutter", "slice.roll", "slice.chop", "pitch.sweep", "pitch.halftime", "pitch.brake",
         "pitch.rollout", "mod.chorus", "mod.ring", "mod.barber", "dist.hard", "dist.fuzz", "dist.lofi", "macro.build",
         "macro.merge")
ADDS = {"macro.build", "macro.merge"}          # they make sound of their own


def _fx(kind, at_beat=2, beats=4, beat=BEAT, frame_of_beat=None, **set_):
    """The device of one item: ``at_beat`` beats into the render, at a steady ``beat`` frames or along ``frame_of_beat``."""
    where = frame_of_beat or (lambda b: b * beat)

    def at_frame(bar):
        return int(round(where((bar - 1) * 4)))

    def lane_of(points, hz):
        return Lane([(at_frame(p[0]), p[1]) for p in points])

    item = {"kind": kind, "at": 1 + at_beat / 4, "beats": beats, **set_}
    return fx_registry.make(item, at_frame, lane_of)


def _run(device, x, chunk=None):
    fx = device.bind(None, RATE)
    step = chunk or len(x)
    return np.concatenate([fx.process(x[a:a + step], a) for a in range(0, len(x), step)])


def _stereo(mono):
    return np.repeat(np.asarray(mono, float)[:, None], 2, axis=1)


def _noise(beats=8, gain=0.1, seed=3):
    return _stereo(np.random.default_rng(seed).standard_normal(beats * BEAT) * gain)


def _sine(hz, beats=8, gain=0.3):
    return _stereo(gain * np.sin(2 * np.pi * hz * np.arange(beats * BEAT) / RATE))


def _silence(beats=12):
    return np.zeros((beats * BEAT, 2))


def _rms(x, a, b):
    return float(np.sqrt(np.mean(x[int(a):int(b)] ** 2)))


def _db(x, a, b):
    return 20 * np.log10(_rms(x, a, b) + 1e-12)


def _spectrum(x, a, b):
    part = x[int(a):int(b), 0]
    return np.fft.rfftfreq(len(part), 1 / RATE), np.abs(np.fft.rfft(part * np.hanning(len(part)))) ** 2


def _band(x, lo, hi, a, b):
    hz, power = _spectrum(x, a, b)
    return float(power[(hz >= lo) & (hz < hi)].sum())


def _peak_hz(x, a, b):
    hz, power = _spectrum(x, a, b)
    return float(hz[np.argmax(power)])


START = 2 * BEAT


def test_every_kind_is_there_with_its_words():
    for kind in KINDS:
        assert fx_registry.effects()[kind].words and f"- {kind}:" in fx_registry.manual()


@pytest.mark.parametrize("kind", KINDS)
def test_unchanged_before_its_start_bounded_and_the_same_in_any_chunks(kind):
    x = _noise(12)
    whole = _run(_fx(kind), x)
    assert np.array_equal(whole[:START], x[:START]) and np.isfinite(whole).all() and np.abs(whole).max() < 2
    for chunk in (997, 64, 30011):
        assert np.allclose(_run(_fx(kind), x, chunk=chunk), whole, atol=1e-6), chunk
    assert np.array_equal(_run(_fx(kind), x), whole)              # the same every time
    assert not np.allclose(whole[START:6 * BEAT], x[START:6 * BEAT], atol=0.005)


@pytest.mark.parametrize("kind", KINDS)
def test_after_its_span_and_tail_the_deck_is_as_it_was_and_it_says_it_is_silent(kind):
    x = _noise(16)
    device = _fx(kind)
    out = _run(device, x, chunk=4000)
    end = (6 + (4 if kind == "macro.merge" else 0)) * BEAT
    assert np.array_equal(out[end:], x[end:]) and device.tail_silent()


@pytest.mark.parametrize("kind", KINDS)
def test_no_click_where_it_goes_on_or_off(kind):
    """A low tone steps very little from one frame to the next; going on and off must not add a jump."""
    x = _sine(100, 12)
    out = _run(_fx(kind, **({"level": -40} if kind in ADDS else {})), x)
    if kind in ADDS:
        out, x = out[:6 * BEAT], x[:6 * BEAT]          # the impact of a merge is meant to be sharp
    jump = np.abs(np.diff(out[:, 0]))
    usual = np.abs(np.diff(x[:, 0])).max()
    for edge in (START, 6 * BEAT):
        near = jump[edge - 300:edge + 300]
        inside = jump[START + 2000:6 * BEAT - 2000].max()
        assert near.max(initial=0) <= max(3 * usual, 1.2 * inside), (kind, edge)


def test_gate_opens_on_the_beat_for_its_share():
    x = _sine(1000)
    out = _run(_fx("slice.gate", every=1, open=0.25, soft=2), x)
    for k in range(4):
        a = START + k * BEAT
        assert _rms(out, a + 200, a + BEAT // 4 - 200) == pytest.approx(_rms(x, a, a + BEAT), rel=0.02)
        assert _rms(out, a + BEAT // 4 + 10, a + BEAT - 300) < 1e-6


def test_gate_follows_a_change_of_tempo():
    x = _noise(12)

    def frame_of_beat(b):
        return b * BEAT if b <= 4 else 4 * BEAT + (b - 4) * BEAT // 2

    out = _run(_fx("slice.gate", every=1, open=0.5, frame_of_beat=frame_of_beat), x)
    for b in (2, 3, 4, 5):
        a, z = frame_of_beat(b), frame_of_beat(b + 1)
        assert _rms(out, a + 300, a + (z - a) // 2 - 300) > 0.09 and _rms(out, a + (z - a) // 2 + 10, z - 300) < 1e-6


def test_stutter_repeats_the_start_of_each_step_and_the_slice_shrinks():
    x = _noise()
    out = _run(_fx("slice.stutter", every=1, size=0.5, to_size=0.125), x)
    half, eighth = BEAT // 2, BEAT // 8
    assert np.allclose(out[START + 200:START + half - 200], x[START + 200:START + half - 200])
    assert np.allclose(out[START + half + 200:START + BEAT - 200], x[START + 200:START + half - 200])
    last = START + 3 * BEAT
    for k in range(8):
        a = round(last + k * BEAT / 8)
        assert np.allclose(out[a + 300:a + eighth - 300], x[last + 300:last + eighth - 300]), k


def test_roll_holds_one_slice_to_the_end():
    x = _noise()
    out = _run(_fx("slice.roll", size=0.5), x)
    half = BEAT // 2
    for k in range(8):
        assert np.allclose(out[START + k * half + 300:START + (k + 1) * half - 300], x[START + 300:START + half - 300]), k


@pytest.mark.parametrize("pattern", (1, 2, 8))
def test_chop_plays_its_written_pattern(pattern):
    from djai.lean.booth.fx_slice import PATTERNS

    x = _noise()
    out = _run(_fx("slice.chop", pattern=pattern), x)
    step = BEAT / 4
    heard = "".join("x" if _rms(out, START + (k + 0.25) * step, START + (k + 0.75) * step) > 0.05 else "." for k in range(16))
    assert heard == PATTERNS[pattern - 1]


@pytest.mark.parametrize("semitones", (-12, -5, 3, 12))
def test_sweep_moves_the_pitch_by_its_semitones(semitones):
    out = _run(_fx("pitch.sweep", semitones=semitones), _sine(1000))
    assert _peak_hz(out, START + 4000, 6 * BEAT - 4000) == pytest.approx(1000 * 2 ** (semitones / 12), rel=0.03)


def test_sweep_follows_a_lane():
    out = _run(_fx("pitch.sweep", beats=8, at_beat=0, semitones=[[1, 0], [3, 12]]), _sine(1000))
    low, high = _peak_hz(out, 0.5 * BEAT, BEAT), _peak_hz(out, 7 * BEAT, 7.5 * BEAT)
    assert low == pytest.approx(1000 * 2 ** (0.75 / 8), rel=0.05) and high == pytest.approx(1000 * 2 ** (7.25 / 8), rel=0.05)


def test_halftime_is_an_octave_down_and_starts_again_every_step():
    out = _run(_fx("pitch.halftime", every=2), _sine(1000))
    assert _peak_hz(out, START + 1000, START + 2 * BEAT - 1000) == pytest.approx(500, rel=0.02)
    x = _noise()
    out = _run(_fx("pitch.halftime", every=2), x)
    for a in (START, START + 2 * BEAT):
        assert np.allclose(out[a + 400:a + 2000:2], x[a + 200:a + 1000])


def test_brake_slows_to_a_stop_and_stays_silent_until_the_span_ends():
    x = _sine(1000)
    out = _run(_fx("pitch.brake", over=0.75), x)
    pitches = [_peak_hz(out, START + u * 3 * BEAT, START + u * 3 * BEAT + 4000) for u in (0.02, 0.35, 0.7)]
    assert pitches == pytest.approx([1000 * (1 - u - 0.03) for u in (0.02, 0.35, 0.7)], rel=0.15)
    assert np.abs(out[5 * BEAT + 10:6 * BEAT - 300]).max() < 1e-6
    assert np.array_equal(out[6 * BEAT:], x[6 * BEAT:])


def test_rollout_repeats_with_growing_gaps_and_falling_level():
    x = _noise(16)
    out = _run(_fx("pitch.rollout", beats=8, size=0.5, grow=0.5, fall=4), x)
    loud = np.abs(out[START:START + 8 * BEAT, 0]) > 1e-4
    on = np.flatnonzero(np.convolve(loud, np.ones(200), "same") > 0)
    starts = on[np.r_[True, np.diff(on) > 500]]
    gaps = np.diff(starts) / BEAT
    assert gaps[:3] == pytest.approx([1.0, 1.5, 2.0], abs=0.02)          # size + k * grow
    levels = [_db(out, START + a + 1000, START + a + BEAT // 2 - 1000) for a in starts[:3]]
    assert np.diff(levels) == pytest.approx([-4, -4], abs=1.0)


def test_chorus_moves_around_a_steady_tone():
    x = _sine(1000, 16)
    out = _run(_fx("mod.chorus", beats=12, every=4), x)
    levels = np.array([_rms(out, a, a + 2000) for a in range(START, START + 11 * BEAT, 2000)])
    assert levels.max() > 1.5 * levels.min() and levels.max() <= _rms(x, 0, 20000) * 1.05


def test_ring_moves_a_tone_to_the_sum_and_the_difference():
    out = _run(_fx("mod.ring", hz=300), _sine(1000))
    a, b = START + 1000, 6 * BEAT - 1000
    sides = min(_band(out, 690, 710, a, b), _band(out, 1290, 1310, a, b))
    assert sides > 1000 * _band(out, 990, 1010, a, b)


@pytest.mark.parametrize("up", (1, 0))
def test_barber_sweeps_one_way(up):
    """Where the cuts are, on a scale of octaves, a quarter second apart: moved up (or down), and again later."""
    x = _noise(24)
    out = _run(_fx("mod.barber", beats=20, every=8, up=up), x)
    grid = 2.0 ** np.arange(np.log2(200), np.log2(6400), 1 / 48)

    def response(at):
        rows = []
        for y in (out, x):
            hz, power = _spectrum(y, at, at + RATE // 8)
            rows.append(np.array([power[(hz > f / 1.03) & (hz < f * 1.03)].mean() for f in grid]))
        r = 10 * np.log10(rows[0] / rows[1])
        return r - r.mean()

    for at in (START + BEAT, START + 9 * BEAT, START + 15 * BEAT):
        a, b = response(at), response(at + RATE // 2)          # 1/8 octave = 6 steps
        match = {s: float(np.mean(np.roll(a, s)[24:-24] * b[24:-24])) for s in range(-20, 21)}
        assert max(match, key=match.get) == pytest.approx(6 if up else -6, abs=2)


def _song_like(seconds=8):
    """A kick and bass pattern with noise on top, as loud and uneven as a song's deck."""
    t = np.arange(seconds * RATE) / RATE
    x = 0.45 * np.sin(2 * np.pi * 55 * t) * np.exp(-6 * (t % 0.5)) + 0.15 * np.sin(2 * np.pi * 220 * t)
    return _stereo(x + 0.05 * np.random.default_rng(5).standard_normal(len(t)))


@pytest.mark.parametrize("kind,settings", [
    *((k, {"drive": d}) for k in ("dist.hard", "dist.fuzz") for d in (0.0, 0.6, 1.0)),
    ("dist.lofi", {}), ("dist.lofi", {"rate_hz": 3000, "bits": 5, "wow": 1.0}), ("dist.lofi", {"rate_hz": 22050, "bits": 16})])
@pytest.mark.parametrize("signal,at_beat", [(_song_like(), 2), (_noise(16, 0.3), 2), (_song_like() * 0.08, 2), (_sine(300, 16), 0)])
def test_the_dirt_keeps_the_loudness_within_a_decibel(kind, settings, signal, at_beat):
    out = _run(_fx(kind, at_beat=at_beat, beats=12, **settings), signal)
    for a, b in ((at_beat, at_beat + 4), (at_beat + 4, at_beat + 12)):
        assert _db(out, a * BEAT + 500, b * BEAT - 500) == pytest.approx(_db(signal, a * BEAT + 500, b * BEAT - 500), abs=1.0)


def test_hard_clips_flat_and_fuzz_adds_even_harmonics():
    x = _sine(200)
    a, b = START + BEAT, 6 * BEAT - 500
    hard = _run(_fx("dist.hard", drive=1.0), x)
    assert np.abs(hard[a:b]).max() / _rms(hard, a, b) < 1.2 < np.abs(x).max() / _rms(x, a, b)
    assert _band(hard, 590, 610, a, b) > 0.02 * _band(hard, 190, 210, a, b)
    fuzz = _run(_fx("dist.fuzz"), x)
    assert _band(fuzz, 390, 410, a, b) > 0.01 * _band(fuzz, 190, 210, a, b) > 100 * _band(x, 390, 410, a, b)


def test_lofi_holds_samples_has_hiss_and_wows():
    x = _sine(1000, 12)
    a, b = START + BEAT, START + 3 * BEAT
    crushed = _run(_fx("dist.lofi", rate_hz=4000, wow=0, hiss=-60), x)
    assert _band(crushed, 2900, 3100, a, b) > 0.01 * _band(crushed, 900, 1100, a, b)         # the image of 1 kHz at 4 kHz
    quiet, loud = (_run(_fx("dist.lofi", bits=16, rate_hz=22050, wow=0, hiss=h), x) for h in (-60, -24))
    assert _band(loud, 5000, 9000, a, b) > 100 * _band(quiet, 5000, 9000, a, b)
    wowed = _run(_fx("dist.lofi", beats=8, rate_hz=22050, wow=1.0, hiss=-60, bits=16), x)
    pitches = [_peak_hz(wowed, START + k * BEAT, START + (k + 1) * BEAT) for k in range(8)]
    assert max(pitches) - min(pitches) > 6


def test_build_thins_the_deck_grows_a_riser_and_drops_to_nothing_for_a_beat():
    x = _sine(100, 16)
    out = _run(_fx("macro.build", beats=8, level=-40), x)
    low = [_band(out, 80, 120, START + k * BEAT, START + (k + 1) * BEAT) for k in (0, 3, 6)]
    assert low[0] > 10 * low[1] > 100 * low[2]
    riser = _run(_fx("macro.build", beats=8), _silence(16))
    levels = [_db(riser, START + k * BEAT, START + (k + 1) * BEAT) for k in (1, 3, 6)]
    assert levels[1] > levels[0] + 8 and levels[2] > levels[1] + 6 and levels[2] < -10
    assert np.abs(out[START + 7 * BEAT + 10:START + 8 * BEAT - 300]).max() < 1e-6
    assert np.abs(riser[START + 7 * BEAT + 10:]).max() < 1e-6


def test_merge_lands_an_impact_on_the_beat_and_rings_out():
    x = _silence(16)
    device = _fx("macro.merge", beats=4, tail=4)
    device.bind(None, RATE)
    stop = 6 * BEAT
    out = np.concatenate([device.process(x[a:a + 1000], a) for a in range(0, stop + BEAT, 1000)])
    assert not device.tail_silent()
    assert np.abs(out[stop - BEAT + 10:stop]).max() < 1e-6 and _db(out, stop + 50, stop + 2000) > -20
    out = _run(_fx("macro.merge", beats=4, tail=4), x)
    falls = [_db(out, stop + k * BEAT, stop + (k + 1) * BEAT) for k in range(4)]
    assert np.diff(falls) == pytest.approx([-15, -15, -15], abs=3) and np.abs(out[10 * BEAT:]).max() == 0
    assert fx_registry.tail_beats({"kind": "macro.merge", "tail": 6}) == 6


def test_what_it_holds_keeps_it_awake_when_the_deck_stops():
    x = np.concatenate((_noise(3), _silence(9)))
    device = _fx("slice.roll", beats=4, size=0.5)
    out = _run(device, x[:4 * BEAT])
    assert not device.tail_silent() and _rms(out, 3 * BEAT + 300, 4 * BEAT - 300) > 0.05


def test_each_costs_about_a_second_a_minute_or_less():
    beat = 60 * RATE // 64          # 64 beats are one minute
    x = _stereo(np.random.default_rng(1).standard_normal(64 * beat) * 0.1)
    cost = {}
    for kind in KINDS:
        device = _fx(kind, at_beat=0, beats=64, beat=beat)
        began = time.process_time()
        _run(device, x, chunk=1 << 18)
        cost[kind] = time.process_time() - began
    print({k: round(v, 2) for k, v in cost.items()})
    assert max(cost.values()) < 2.0, cost


@pytest.mark.parametrize("kind", KINDS)
def test_a_score_plays_every_kind_on_a_play_and_on_a_scratch(kind):
    songs = {"01": _tones(), "03": _burst()}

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


@pytest.mark.parametrize("kind", ["slice.roll", "slice.gate", "pitch.brake"])
def test_on_the_whole_mix_it_acts_on_its_beats_only(kind):
    songs = {"01": _tones(), "03": _burst()}

    def render(**more):
        return engine.render({**_score(), **more}, songs, limit=False).audio

    plain = render()
    out = render(master={"fx": [{"kind": kind, "at": 3, "beats": 4}]})
    assert np.abs((out - plain)[2 * BAR:3 * BAR]).max() > 0.002
    assert np.abs((out - plain)[:2 * BAR - 2000]).max() < 1e-6 and np.abs((out - plain)[3 * BAR + 2000:]).max() < 1e-6
