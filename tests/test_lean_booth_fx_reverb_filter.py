"""The reverb and filter families (DJAI-576): each does what its name says, measured, and plays from a score."""
import numpy as np
import pytest

from djai.lean.booth import engine, fx_filter, fx_registry, fx_reverb
from test_lean_booth_controls import BAR, _burst, _score, _tones

RATE = 44100


def _stereo(mono):
    return np.repeat(np.asarray(mono, float)[:, None], 2, axis=1)


def _run(device, x, chunk=None):
    fx = device.bind(None, RATE)
    step = chunk or len(x)
    return np.concatenate([fx.process(x[a:a + step], a) for a in range(0, len(x), step)])


def _noise(seconds, seed=3, gain=0.1):
    return _stereo(np.random.default_rng(seed).standard_normal(int(seconds * RATE)) * gain)


def _band(x, lo, hi, a=0, b=None):
    part = x[a:b, 0]
    spec = np.abs(np.fft.rfft(part * np.hanning(len(part)))) ** 2
    hz = np.fft.rfftfreq(len(part), 1 / RATE)
    return float(spec[(hz >= lo) & (hz < hi)].sum())


def _click(seconds=6.0, at=1000):
    x = np.zeros(int(seconds * RATE))
    x[at:at + 200] = np.hanning(200) * 0.8
    return _stereo(x)


def _db(x, a, b):
    return 10 * np.log10(np.mean(x[a:b] ** 2) + 1e-20)


@pytest.mark.parametrize("make", [*(lambda k=k: fx_reverb.Reverb(k, 9000, 60000) for k in fx_reverb.KINDS),
                                  *(lambda k=k: fx_filter.Filter(k, 9000, 60000) for k in fx_filter.KINDS)])
def test_silent_before_its_start_and_the_same_in_any_chunks(make):
    x = _noise(2)
    whole = _run(make(), x)
    assert np.array_equal(whole[:9000], x[:9000]) and np.isfinite(whole).all() and np.abs(whole).max() < 4
    assert np.allclose(_run(make(), x, chunk=997), whole, atol=1e-6)


@pytest.mark.parametrize("kind", ("hall", "plate", "spring"))
def test_a_room_falls_at_its_decay_time(kind):
    x = _click()
    wet = (_run(fx_reverb.Reverb(kind, 0, len(x), decay=2.0, level=0, low_hz=20, high_hz=18000), x) - x)[:, 0]
    fall = _db(wet, int(0.2 * RATE), int(0.4 * RATE)) - _db(wet, int(1.2 * RATE), int(1.4 * RATE))
    assert fall == pytest.approx(30, abs=7)          # 60 dB in 2 s


def test_inverse_swells_gated_shuts_and_shimmer_adds_the_octave():
    x = _click()
    args = {"level": 0, "low_hz": 20, "high_hz": 18000}
    inverse = (_run(fx_reverb.Reverb("inverse", 0, len(x), decay=1.0, **args), x) - x)[:, 0]
    assert _db(inverse, int(0.8 * RATE), int(0.95 * RATE)) > _db(inverse, 2000, int(0.2 * RATE)) + 20
    gated = (_run(fx_reverb.Reverb("gated", 0, len(x), **args), x) - x)[:, 0]
    assert _db(gated, 2000, int(0.3 * RATE)) > -80 and _db(gated, int(0.5 * RATE), RATE) < -150
    tone = _stereo(0.3 * np.sin(2 * np.pi * 500 * np.arange(3 * RATE) / RATE))
    shimmer = _run(fx_reverb.Reverb("shimmer", 0, len(tone), **args), tone) - tone
    hall = _run(fx_reverb.Reverb("hall", 0, len(tone), **args), tone) - tone
    assert _band(shimmer, 950, 1050, RATE) > 20 * _band(hall, 950, 1050, RATE)


def test_the_drop_takes_the_dry_sound_away_and_its_tail_rings():
    tone = _stereo(0.3 * np.sin(2 * np.pi * 440 * np.arange(4 * RATE) / RATE))
    out = _run(fx_reverb.Reverb("drop", 0, 2 * RATE, level=-6, decay=2.0), tone)
    x = out - 0                                      # the dry sound is back after the span
    end = int(1.95 * RATE), 2 * RATE - 500
    dry_at_end = abs(np.dot(x[end[0]:end[1], 0], tone[end[0]:end[1], 0])) / np.dot(tone[end[0]:end[1], 0], tone[end[0]:end[1], 0])
    assert dry_at_end < 0.6 and _db((out - tone)[:, 0], int(2.2 * RATE), int(2.5 * RATE)) > -45


def test_sweep_notch_and_peak_sit_where_hz_says():
    x = _noise(2)
    for kind, check in (("sweep", lambda y: _band(y, 900, 1100) > 5 * _band(y, 4000, 4200)),
                        ("notch", lambda y: _band(y, 980, 1020) < 0.2 * _band(x, 980, 1020)),
                        ("peak", lambda y: _band(y, 950, 1050) > 8 * _band(x, 950, 1050))):
        assert check(_run(fx_filter.Filter(kind, 0, len(x), hz=1000, q=2), x)), kind


def test_formant_talks_drive_distorts_and_noise_is_added_at_its_level():
    x = _noise(2)
    ah = _run(fx_filter.Filter("formant", 0, len(x), vowel=0), x)
    oo = _run(fx_filter.Filter("formant", 0, len(x), vowel=1), x)
    assert _band(ah, 750, 1250) / _band(ah, 300, 400) > 4 * _band(oo, 750, 1250) / _band(oo, 300, 400)
    tone = _stereo(0.5 * np.sin(2 * np.pi * 200 * np.arange(RATE) / RATE))
    dirty = _run(fx_filter.Filter("drive", 0, RATE, hz=8000, q=0.7, drive=1.0), tone)
    assert _band(dirty, 580, 620) > 100 * _band(tone, 580, 620)
    silence = np.zeros((RATE, 2))
    wind = _run(fx_filter.Filter("noise", 0, RATE, level=-20, hz=2000, q=1), silence)
    louder = _run(fx_filter.Filter("noise", 0, RATE, level=-10, hz=2000, q=1), silence)
    assert _db(louder[:, 0], 1000, 40000) - _db(wind[:, 0], 1000, 40000) == pytest.approx(10, abs=0.5)


@pytest.mark.parametrize("kind", [f"reverb.{k}" for k in fx_reverb.KINDS] + [f"filter.{k}" for k in fx_filter.KINDS])
def test_a_score_plays_every_kind_on_a_play_and_on_a_scratch(kind):
    songs = {"01": _tones(), "03": _burst()}
    assert kind in fx_registry.effects() and kind in fx_registry.manual()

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


@pytest.mark.parametrize("drive,hz,q", [(0.0, 800, 2), (0.5, 800, 2), (1.0, 800, 2), (0.5, 3000, 8), (1.0, 300, 0.7)])
def test_drive_keeps_the_loudness_within_a_decibel(drive, hz, q):
    """A kick and bass pattern with noise on top, as loud and uneven as a song's deck."""
    t = np.arange(4 * RATE) / RATE
    beat = t % 0.5
    x = 0.45 * np.sin(2 * np.pi * 55 * t) * np.exp(-6 * beat) + 0.15 * np.sin(2 * np.pi * 220 * t)
    x = _stereo(x + 0.05 * np.random.default_rng(5).standard_normal(len(t)))
    out = _run(fx_filter.Filter("drive", 0, len(x), drive=drive, hz=hz, q=q), x)
    assert _db(out[:, 0], RATE, 4 * RATE - 1000) - _db(x[:, 0], RATE, 4 * RATE - 1000) == pytest.approx(0, abs=1.0)
    assert np.abs(np.diff(out[RATE:, 0])).max() < 2.5 * max(np.abs(np.diff(x[RATE:, 0])).max(), np.abs(out).max() * 0.2)


def test_drive_on_a_quiet_passage_does_not_lift_it():
    tone = _stereo(0.03 * np.sin(2 * np.pi * 400 * np.arange(2 * RATE) / RATE))
    out = _run(fx_filter.Filter("drive", 0, len(tone), drive=1.0), tone)
    assert _db(out[:, 0], RATE, 2 * RATE - 1000) - _db(tone[:, 0], RATE, 2 * RATE - 1000) == pytest.approx(0, abs=1.0)
