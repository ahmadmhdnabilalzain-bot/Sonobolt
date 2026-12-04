"""DAW core (djai.lean.daw): placement, fades, automation, devices, chunking, limiter."""
import numpy as np
import pytest

from djai.lean import levels
from djai.lean.daw import (DJEQ3, Arrangement, AudioClip, Compressor, Fade, Filter, Lane,
                           Position, Reverb, SampleClip, TempoDelay, TempoMap, render)
from djai.lean.daw import engineer as eng
from djai.lean.daw.automation import KILL_DB
from djai.lean.daw.clips import fade_curve

RATE = 44100


def tone(f, secs=1.0, amp=0.5):
    t = np.arange(int(RATE * secs)) / RATE
    x = amp * np.sin(2 * np.pi * f * t)
    return np.stack([x, x], 1)


def rms_db(x):
    return 10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-20)


# ---- timeline ----------------------------------------------------------------

def test_tempo_map_positions_frames_roundtrip():
    tm = TempoMap.constant(120, 16)
    assert tm.frame(Position(2, 1)) == 9 * 22050
    assert tm.frame(Position(0, 0, 480)) == 11025            # half a beat in ticks
    ramp = TempoMap.from_bar_bpms([120, 120, 100, 100])
    assert ramp.bar_frame(2) == 2 * 88200
    assert ramp.bar_frame(3) == 2 * 88200 + int(round(4 * 0.6 * RATE))
    assert abs(ramp.bpm_at(Position(2, 2)) - 100) < 1e-6
    p = ramp.position(ramp.frame(Position(2, 3, 240)))
    assert (p.bar, p.beat) == (2, 3) and abs(p.tick - 240) < 0.1
    assert tm.frame(Position(20)) == 20 * 88200               # extrapolated past the map


def test_tempo_map_variable_bars_from_a_rebarred_grid():
    """DJAI-064: a re-barred grid has a 5-beat bar at a phase shift (and a 3-beat
    one later); positions, frames and bar starts follow its real downbeats."""
    from djai.lean.grid import Grid

    beats = 0.25 + np.arange(64) * 0.5                          # 120 BPM, beat j at 0.25 + j/2 s
    downs = [1, 5, 9, 14, 18, 22, 25, 29, 33, 37]               # bar 2: 5 beats, bar 5: 3 beats
    g = Grid(beats=beats, bar_beat_index=1, beats_per_bar=4, bpm=120.0, regular=False, drift_s=0.0,
             duration=33.0, downbeat_index=downs)
    tm = TempoMap.from_grid(g.to_json())
    assert not tm.regular and tm.bar_beat_count(2) == 5 and tm.bar_beat_count(5) == 3
    assert tm.bar_beat_count(1) == 4 and tm.bar_beat_count(12) == 4         # outside: regular
    for k, j in enumerate(downs):
        assert tm.frame(Position(k)) == int(round(beats[j] * RATE)), k
    assert tm.frame(Position(2, 4)) == int(round(beats[13] * RATE))          # 5th beat of the long bar
    assert tm.frame(Position(3, 1, 480)) == int(round((beats[15] + 0.25) * RATE))
    assert tm.frame(Position(2.5)) == int(round(beats[9] * RATE + 1.25 * RATE))  # half of a 5-beat bar
    assert list(tm.bar_frames(1, 4)) == [int(round(beats[j] * RATE)) for j in downs[1:5]]
    for pos in (Position(2, 4), Position(5, 2, 100), Position(7, 0), Position(11, 3)):
        p = tm.position(tm.frame(pos))
        assert (p.bar, p.beat) == (pos.bar, pos.beat) and abs(p.tick - pos.tick) < 0.5, pos
    assert tm.frame(Position(10)) == int(round((beats[37] + 0.5 * 4) * RATE))  # extrapolated bar 10
    assert tm.n_bars == len(downs) - 1 + (64 - 1 - 37) // 4
    p = tm.position(int(round((beats[0] - 0.0) * RATE)))                    # pickup beat before bar 0
    assert p.bar == -1 and p.beat == 3
    reg = TempoMap.from_grid({**g.to_json(), "downbeat_index": None})       # old records: regular bars
    assert reg.regular and reg.frame(Position(3)) == int(round(beats[13] * RATE))


def test_tempo_map_from_bars_with_beat_counts_and_clip_on_a_long_bar():
    tm = TempoMap.from_bars([0.0, 2.0, 4.5, 6.5], bar_beat_counts=[4, 5, 4])
    assert tm.bar_beat_count(1) == 5 and tm.frame(Position(1, 4)) == int(round(4.0 * RATE))
    assert tm.frame(Position(2)) == int(round(4.5 * RATE))
    assert TempoMap.from_bars([0.0, 2.0, 4.0]).regular
    src = np.random.default_rng(0).normal(size=(int(7 * RATE), 2)).astype(np.float32) * 0.1
    clip = AudioClip.from_bars(src, [0, int(2 * RATE), int(4.5 * RATE), int(6.5 * RATE)], 0, 3,
                               Position(0), tm)
    assert not getattr(clip, "warped", False) and clip._length == int(round(6.5 * RATE))  # copied, no warp


# ---- clips -------------------------------------------------------------------

def _arr(tm, bars=4):
    arr = Arrangement(tm, length=Position(bars))
    arr.master.limiter = None
    return arr


def test_clip_placement_is_sample_accurate():
    tm = TempoMap.constant(120, 8)
    src = np.zeros((RATE, 2), np.float32)
    src[100] = 1.0
    arr = _arr(tm)
    arr.track("t").add(AudioClip(src, Position(2, 1), src_start=40))
    y = render(arr, envelopes=False).audio
    hit = np.flatnonzero(np.abs(y[:, 0]) > 0)
    assert hit.tolist() == [tm.frame(Position(2, 1)) + 60]
    assert y[hit[0], 0] == 1.0


def test_from_bars_copies_or_warps_to_exact_timeline_bars():
    src_tm = TempoMap.constant(120, 8)
    src = tone(220, 9.0).astype(np.float32)
    sbf = src_tm.bar_frames(0, 4)
    same = AudioClip.from_bars(src, sbf, 1, 3, Position(2), TempoMap.constant(120, 8))
    assert not getattr(same, "warped", False) and same.src_start == sbf[1]
    tm = TempoMap.constant(122, 8)                      # 1.7 %: libsoxr varispeed path
    clip = AudioClip.from_bars(src, sbf, 1, 3, Position(2), tm).bind(tm)
    assert clip.warped and clip.t0 == tm.bar_frame(2) and clip.t1 == tm.bar_frame(4)
    buf = np.zeros((clip.n, 2))
    clip.render_into(buf, clip.t0)
    assert abs(rms_db(buf[1000:-1000]) - rms_db(src[1000:5000])) < 0.5
    clip.release()
    assert clip.source._data is None


def test_sample_clip_end_anchor_ends_before_event():
    tm = TempoMap.constant(120, 8)
    pcm = np.ones((1000, 2), np.float32)
    c = SampleClip(pcm, Position(1), anchor="end").bind(tm)
    assert c.t1 == tm.bar_frame(1) and c.t0 == tm.bar_frame(1) - 1000


def test_fades_exact_and_equal_power_crossfade():
    tm = TempoMap.constant(120, 8)
    ones = np.ones((RATE, 2), np.float32)
    arr = _arr(tm, 1)
    arr.track("t").add(AudioClip(ones, 0, length=8000, fade_in=Fade(1000, shape="linear"),
                                 fade_out=Fade(500, shape="linear")))
    y = render(arr, envelopes=False).audio[:, 0]
    assert np.allclose(y[:1000], np.arange(1000) / 1000, atol=1e-7)
    assert y[1000] == 1.0 and y[7499] == 1.0
    assert np.allclose(y[7500:8000], (499 - np.arange(500)) / 500, atol=1e-7)
    assert y[7999] == 0.0 and y[8000] == 0.0
    # equal power: fade-out of A + fade-in of B keeps power constant
    u = np.linspace(0, 1, 101)
    assert np.allclose(fade_curve(u, "equal_power") ** 2 + fade_curve(1 - u, "equal_power") ** 2, 1)
    # beat-length fades resolve through the tempo map
    c = AudioClip(ones, Position(1), length=RATE // 2, fade_in=Fade(beats=0.25)).bind(tm)
    assert c.nin == 5512 or c.nin == 5513


# ---- automation --------------------------------------------------------------

def test_automation_interpolation_curves():
    lin = Lane([(0, 0.0), (100, 10.0)])
    assert lin.value_at(50) == 5.0 and lin.value_at(-5) == 0.0 and lin.value_at(500) == 10.0
    ex = Lane([(0, 100.0, "exp"), (100, 10000.0)])
    assert abs(ex.value_at(50) - 1000.0) < 1e-6
    s = Lane([(0, 0.0, "scurve"), (100, 1.0)])
    v = s.values(0, 101)
    assert abs(v[50] - 0.5) < 1e-12 and v[1] - v[0] < 0.001 and v[100] - v[99] < 0.001
    h = Lane([(0, 1.0, "hold"), (100, 2.0)])
    assert h.value_at(99) == 1.0 and h.value_at(100) == 2.0
    jump = Lane([(0, 0.0), (50, 1.0), (50, -1.0), (100, -1.0)])
    assert jump.value_at(49) < 1 and jump.value_at(50) == -1.0
    tm = TempoMap.constant(120, 8)
    pl = Lane([(Position(1), -12.0, "scurve"), (Position(2), 0.0)]).bind(tm)
    assert pl.value_at(tm.bar_frame(1)) == -12.0 and pl.value_at(tm.bar_frame(2)) == 0.0
    assert abs(pl.value_at(tm.frame(Position(1.5))) + 6.0) < 1e-9


# ---- devices -----------------------------------------------------------------

def _run(dev, x, chunk=None, tm=None):
    dev.bind(tm or TempoMap.constant(120, 64), RATE)
    chunk = chunk or len(x)
    return np.concatenate([dev.process(x[a:a + chunk], a) for a in range(0, len(x), chunk)])


def test_djeq_kill_attenuates_60hz_and_is_flat_at_unity():
    x = tone(60, 2.0)
    y = _run(DJEQ3(low=KILL_DB), x)
    assert rms_db(x[RATE:]) - rms_db(y[RATE:]) >= 30.0
    for f in (50, 150, 1000, 2500, 8000):
        xf = tone(f, 1.0)
        yf = _run(DJEQ3(), xf)
        assert abs(rms_db(yf[RATE // 2:]) - rms_db(xf[RATE // 2:])) < 0.1, f
    # mid/high kills leave the bass
    y = _run(DJEQ3(mid=KILL_DB, high=KILL_DB), x)
    assert abs(rms_db(y[RATE:]) - rms_db(x[RATE:])) < 0.5


def test_djeq_minimum_phase_mode_kills_and_is_flat():
    eq = DJEQ3(low=KILL_DB, phase="minimum")
    assert eq.latency == 0
    x = tone(60, 2.0)
    assert rms_db(x[RATE:]) - rms_db(_run(eq, x)[RATE:]) >= 30.0
    xf = tone(1000, 1.0)
    assert abs(rms_db(_run(DJEQ3(phase="minimum"), xf)[RATE // 2:]) - rms_db(xf[RATE // 2:])) < 0.1


def test_linear_phase_djeq_is_transparent_at_unity():
    rng = np.random.default_rng(1)
    x = rng.standard_normal((RATE, 2)) * 0.3
    eq = DJEQ3()
    y = _run(eq, x, chunk=5000)
    L = eq.latency
    assert L == 1023 and np.abs(y[L:] - x[:-L]).max() < 1e-12


def test_pdc_aligns_latent_and_direct_paths_and_automation():
    tm = TempoMap.constant(120, 8)
    imp = np.zeros((RATE, 2), np.float32)
    imp[0] = 1.0
    arr = _arr(tm, 3)
    f1 = tm.bar_frame(1)
    # fader closes exactly at bar 2 on the latent path (evaluated at timeline time)
    a = arr.track("eq", inserts=[DJEQ3(mid=-0.0)], fader=Lane([(tm.bar_frame(2), 0.0, "hold"),
                                                               (tm.bar_frame(2), KILL_DB)]),
                  sends={"echo": 0.0})
    a.add(AudioClip(imp, Position(1)))
    a.add(AudioClip(imp, tm.bar_frame(2) - 1))       # last frame before the cut: kept
    a.add(AudioClip(imp, tm.bar_frame(2)))           # on the cut: silent
    arr.track("dry").add(AudioClip(imp, Position(1)))
    arr.bus("echo", inserts=[TempoDelay(1.0, 0.0, hp_hz=None)])
    res = render(arr, chunk=7000, envelopes=False)
    assert arr.latency == 1023
    y = res.audio[:, 0]
    hits = np.flatnonzero(np.abs(y) > 1e-6).tolist()
    assert hits == [f1, f1 + 22050, tm.bar_frame(2) - 1, tm.bar_frame(2) - 1 + 22050]
    assert abs(y[f1] - 2.0) < 1e-6 and abs(y[f1 + 22050] - 1.0) < 1e-6


def test_filter_sweep_lowpass_and_bell():
    x = tone(2000, 1.0)
    y = _run(Filter("lp", cutoff=200.0, slope=24), x)
    assert rms_db(x[RATE // 2:]) - rms_db(y[RATE // 2:]) > 40
    y = _run(Filter("bell", cutoff=300.0, q=0.8, gain_db=-4.0), tone(300, 1.0))
    assert abs(rms_db(y[RATE // 2:]) - rms_db(tone(300, 1.0)[RATE // 2:]) + 4.0) < 0.1


def test_tempo_delay_is_tempo_synced():
    x = np.zeros((RATE * 2, 2))
    x[1000] = 1.0
    y = _run(TempoDelay(0.5, feedback=0.5, hp_hz=None, lp_hz=None), x, chunk=3000)
    hits = np.flatnonzero(np.abs(y[:, 0]) > 1e-9)
    assert hits[:3].tolist() == [1000 + 11025, 1000 + 22050, 1000 + 33075]
    assert np.allclose(y[hits[:3], 0], [1.0, 0.5, 0.25])
    y = _run(TempoDelay(1.0, feedback=0.0, hp_hz=None, lp_hz=None), x,
             tm=TempoMap.constant(100, 64))
    assert np.flatnonzero(np.abs(y[:, 0]) > 1e-9).tolist() == [1000 + 26460]


def test_master_limiter_holds_minus_three_dbtp():
    tm = TempoMap.constant(120, 8)
    arr = Arrangement(tm, length=Position(2))
    loud = tone(997, 4.0, amp=0.99).astype(np.float32)
    arr.track("t", fader=6.0).add(AudioClip(loud, 0))
    res = render(arr)
    assert res.limiter["max_gain_reduction_db"] > 3
    assert levels.true_peak_db(res.audio) <= -3.0 + 0.01


def test_compressor_reduces_loud_part():
    x = np.concatenate([tone(440, 1.0, 0.05), tone(440, 1.0, 0.9)])
    y = _run(Compressor(-20, 4, attack_ms=5, release_ms=100), x)
    assert abs(rms_db(y[RATE // 2:RATE]) - rms_db(x[RATE // 2:RATE])) < 0.2
    assert rms_db(x[3 * RATE // 2:]) - rms_db(y[3 * RATE // 2:]) > 8


# ---- render: chunk boundaries ----------------------------------------------

def _scene():
    tm = TempoMap.from_bar_bpms([120, 122, 124, 124])          # tempo ramp
    rng = np.random.default_rng(3)
    src = (rng.standard_normal((RATE * 12, 2)) * 0.2).astype(np.float32)
    arr = Arrangement(tm, length=Position(4), tail_s=0.5)
    swap = eng.bass_swap(tm, 0, 4)
    a = arr.track("a", inserts=[DJEQ3(low=swap.outgoing_low), eng.lowmid_filter(
        eng.lowmid_cut(tm, 1, 3))], fader=swap.outgoing_fader)
    a.add(AudioClip(src, 0, length=tm.bar_frame(4), fade_in=Fade(beats=1)))
    echo = eng.echo_out(tm, 4)
    a.send("echo", echo.send)
    sw = eng.filter_sweep(tm, 2, mode="hp")
    b = arr.track("b", inserts=[DJEQ3(low=swap.incoming_low), sw.device()], sends={"verb": -12})
    b.add(AudioClip(src, Position(0, 2), src_start=12345, length=RATE * 6,
                    fade_out=Fade(beats=2, shape="scurve")))
    arr.bus("echo", inserts=eng.echo_bus_devices(), fader=echo.return_level)
    arr.bus("verb", inserts=[Reverb(0.7)])
    arr.master.inserts = [Compressor(-18, 2.5)]
    return arr


@pytest.mark.slow
def test_chunked_render_matches_single_chunk():
    whole = render(_scene(), chunk=1 << 22)
    assert whole.chunks == 1
    parts = {}
    for chunk in (4096, 1000):
        part = parts[chunk] = render(_scene(), chunk=chunk)
        assert part.chunks > 10
        assert np.abs(part.audio - whole.audio).max() < 1e-5, chunk
        for k in whole.envelopes:
            assert np.allclose(part.envelopes[k]["full_db"], whole.envelopes[k]["full_db"], atol=1e-3)
    assert np.array_equal(render(_scene(), chunk=4096).audio, parts[4096].audio)  # deterministic


# ---- engineer rules -------------------------------------------------------------

def test_bass_swap_follows_djai055():
    tm = TempoMap.constant(120, 32)
    s = eng.bass_swap(tm, 16)
    bar = lambda k: tm.bar_frame(16 + k - 1)                  # 1-based overlap bar
    assert s.incoming_low.bind(tm).value_at(bar(1)) == -12.0
    assert s.incoming_low.value_at(bar(5) - 1) == -12.0
    assert s.incoming_low.value_at(bar(7)) == 0.0
    assert s.outgoing_low.bind(tm).value_at(bar(4)) == 0.0
    assert s.outgoing_low.value_at(bar(7)) <= KILL_DB
    assert s.outgoing_fader.bind(tm).value_at(bar(8) - 1) == 0.0
    assert s.outgoing_fader.value_at(bar(9)) <= KILL_DB


def test_effects_end_on_the_bar_line():
    tm = TempoMap.constant(120, 32)
    with pytest.raises(ValueError):
        eng.fx_window(tm, 8, 2.0)
    a, e = eng.fx_window(tm, 8, 0.5)
    assert e == tm.bar_frame(8) and a == tm.frame(Position(7.5))
    eo = eng.echo_out(tm, 8)
    assert eo.return_level.bind(tm).value_at(e) <= KILL_DB
    assert eo.return_level.value_at(e - tm.bar_frame(1) // 2) == 0.0
    assert eo.send.bind(tm).value_at(e) <= KILL_DB
    sw = eng.filter_sweep(tm, 8)
    assert sw.wet.bind(tm).value_at(e) == 0.0 and sw.wet.value_at(e - 1000) == 1.0
