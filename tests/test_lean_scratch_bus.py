"""The scratch bus chain (``scratch_bus``): its deterministic parts against the owner's numbers."""
import numpy as np
import pytest
from scipy.signal import freqz, sosfreqz

from djai.lean import scratch_bus as B
from djai.lean import scratch_ttm as S

SR = B.SR
DEF = B.BusSettings()


def db(x):
    return 20 * np.log10(x)


def test_high_pass_corner_and_slope():
    w, h = sosfreqz(B.hpf_sos(DEF), worN=1 << 16, fs=SR)
    mag = db(np.abs(h) + 1e-20)
    corner = w[np.argmax(mag > -3.0)]
    assert corner == pytest.approx(150.0, rel=0.10)          # v2: 150 Hz (v1: 200)
    at37 = mag[np.argmin(np.abs(w - 37.5))]
    assert at37 < -40.0                       # two octaves under: 24 dB/oct or steeper
    assert abs(mag[np.argmin(np.abs(w - 1000.0))]) < 0.1


def test_presence_dip_depth_and_width():
    b, a = B.dip_ba(DEF)
    f = np.array([1000.0, 2500.0, 3200.0, 4000.0, 10000.0])
    _, h = freqz(b, a, worN=f, fs=SR)
    g = db(np.abs(h))
    assert g[2] == pytest.approx(-2.5, abs=0.05)
    assert -2.3 < g[1] < -0.8 and -2.3 < g[3] < -0.8
    assert g[0] > -0.6 and g[4] > -0.6


def test_vocal_ducking_amount():
    n = SR * 2
    x = 0.1 * np.sin(2 * np.pi * 1000 * np.arange(n) / SR)
    vocal = np.zeros(n)
    vocal[SR // 2:] = 0.2 * np.sin(2 * np.pi * 300 * np.arange(n - SR // 2) / SR)
    s = B.settings(saturation_on=False, ny_on=False, crackle_on=False, limiter_on=False, hpf_on=False, dip_on=False,
                   reverb_on=False)
    plain = B.process(x, 96, s).scratch[:, 0]
    duck = B.process(x, 96, s, vocal=vocal).scratch[:, 0]
    i = int(1.5 * SR)
    ratio = np.sqrt(np.mean(duck[i:i + 4410] ** 2) / np.mean(plain[i:i + 4410] ** 2))
    assert db(ratio) == pytest.approx(-2.5, abs=0.1)
    assert np.allclose(duck[:int(0.4 * SR)], plain[:int(0.4 * SR)])


def test_spotlight_ducks_the_music_while_the_fader_is_open():
    n = SR * 2
    gate = np.zeros(n)
    gate[SR // 2:SR] = 1.0
    out = B.process(np.zeros(n), 96, B.settings(duck_mode="spotlight", crackle_on=False), gate=gate)
    g = db(out.music_gain)
    assert g[int(0.45 * SR)] == pytest.approx(0.0, abs=1e-6)
    assert g[int(0.5 * SR) + int(0.025 * SR)] == pytest.approx(-2.5, abs=0.05)     # 5 attack time constants
    assert g[int(0.95 * SR)] == pytest.approx(-2.5, abs=0.01)
    assert g[SR + int(0.4 * SR)] == pytest.approx(0.0, abs=0.05)                  # 80 ms release, 5 constants
    assert -2.5 < g[SR + int(0.08 * SR)] < -0.5


def test_haas_delays_the_right_side():
    x = np.random.default_rng(0).standard_normal(SR)
    y = B.haas(x, 14.0, 0.0)
    d = int(round(0.014 * SR))
    assert np.array_equal(y[:, 0], x)
    assert np.allclose(y[d:, 1], x[:-d]) and not y[:d, 1].any()
    assert np.allclose(B.haas(x, 14.0, -6.0)[d:, 1], x[:-d] * 10 ** (-6 / 20))


def test_limiter_ceiling_and_transparency():
    rng = np.random.default_rng(1)
    loud = rng.standard_normal((SR, 2)) * 0.5
    y = B.limit(loud, -1.0)
    assert np.abs(y).max() <= 10 ** (-1 / 20) + 1e-12
    quiet = loud * 0.1
    assert np.array_equal(B.limit(quiet, -1.0), quiet)


def test_parallel_compression_keeps_the_dry_transients():
    t = np.arange(SR) / SR
    x = np.sin(2 * np.pi * 800 * t) * np.exp(-((t % 0.25) / 0.03)) * 0.5
    y = B.compress_parallel(x, DEF)
    assert np.abs(y).max() >= np.abs(x).max() * 0.99
    wet = (y - x) / 10 ** (DEF.ny_blend_db / 20)
    assert np.sqrt(np.mean(wet ** 2)) == pytest.approx(np.sqrt(np.mean(x ** 2)), rel=1e-6)


def test_v2_defaults():
    assert not DEF.crackle_on and DEF.reverb_send == pytest.approx(0.07) and DEF.hpf_hz == 150.0


def test_parallel_compression_gain_has_no_corners():
    t = np.arange(SR) / SR
    x = np.sin(2 * np.pi * 700 * t) * (t % 0.25 < 0.12) * 0.5
    rough = np.abs(np.diff(B.ny_gain(x, DEF, smooth=False), 2)).max()
    smooth = np.abs(np.diff(B.ny_gain(x, DEF), 2)).max()
    assert smooth < 0.1 * rough


def test_crackle_bed_level():
    c = B.crackle(SR * 3, -45.0)
    assert c.shape == (SR * 3, 2)
    assert db(np.sqrt(np.mean(c ** 2))) == pytest.approx(-45.0, abs=0.05)
    assert not np.array_equal(c[:, 0], c[:, 1])


def test_delay_throw_repeats_on_the_beat_and_only_from_its_window():
    n = SR * 4
    x = np.zeros(n)
    burst = np.sin(2 * np.pi * 1000 * np.arange(441) / SR) * np.hanning(441)
    x[4410:4851] = burst
    x[SR * 2:SR * 2 + 441] = burst                               # outside the window: never sent
    s = B.settings(throw_level_db=0.0)
    y = B.delay_throw(x, [(0.09, 0.12)], 96.0, s)[:, 0]
    beat = int(round(60 / 96 * SR))
    peaks = [np.abs(y[4410 + k * beat - 200:4410 + k * beat + 1200]).max() for k in (1, 2, 3)]
    assert peaks[1] / peaks[0] == pytest.approx(0.35, rel=0.1)
    assert peaks[2] / peaks[1] == pytest.approx(0.35, rel=0.1)
    assert np.abs(y[:4410 + beat - 400]).max() < 1e-9
    assert np.abs(y[SR * 2 + beat - 200:SR * 2 + beat + 1200]).max() < peaks[2] * 0.5   # only the first burst's tail
    assert B.note_seconds("1/8.", 96.0) == pytest.approx(0.75 * 60 / 96)


def test_room_is_a_send_and_energy_normalised():
    ir = B.room_ir()
    assert np.sum(ir ** 2) / 2 == pytest.approx(1.0)
    x = np.random.default_rng(2).standard_normal(SR)
    wet = B.room(x, 0.10, ir=ir)
    assert wet.shape == (SR, 2)
    assert db(np.sqrt(np.mean(wet ** 2)) / np.sqrt(np.mean(x ** 2))) == pytest.approx(-20.0, abs=1.5)


def test_onsets_stay_on_the_grid_through_the_bus():
    x = 0.5 * np.sin(2 * np.pi * 1000 * np.arange(SR * 2) / SR)
    r = S.render(S.transform(16), 96.0, x)
    out = B.process(r.audio, 96.0, B.settings(crackle_on=False, reverb_on=False))
    left = out.scratch[:, 0]
    for t in r.onsets:
        i0 = max(int((t - 0.005) * SR), 0)
        seg = np.abs(left[i0:int((t + 0.012) * SR)])
        assert abs((i0 + int(np.argmax(seg > 0.3 * seg.max()))) / SR - t) <= 0.001


def test_default_chain_runs_and_stays_under_the_ceiling():
    r = S.render(S.flare(32, clicks=2), 96.0, S.synth_ahh())
    out = B.process(r.audio * 4.0, 96.0, gain_db=6.0, gate=r.gate)
    assert out.scratch.shape == (len(r.audio), 2)
    assert np.abs(out.scratch).max() <= 10 ** (-1 / 20) + 1e-9
    assert np.isfinite(out.reverb).all() and not out.throw.any()
    assert B.crush(np.array([0.123456]), 4, 1)[0] == pytest.approx(0.125)
    with pytest.raises(ValueError):
        B.process(r.audio, 96.0, B.settings(duck_mode="loud"))
