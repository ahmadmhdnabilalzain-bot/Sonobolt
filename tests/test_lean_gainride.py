"""Master gain ride (owner rule 9 Nov 2026): gradual dip before a peak, no brickwall, MP3 stays under -3 dBTP."""
import shutil

import numpy as np
import pytest
from scipy.ndimage import uniform_filter1d

from djai.lean import gainride as gr
from djai.lean import levels
from djai.lean.mix.buffer import stream_master_limit

RATE = 44100
CEIL = -3.0
TARGET = CEIL - gr.SAFETY_DB


def bed(secs, db=-10.0, seed=1):
    """Noise-like programme (brown noise + a 55 Hz pulse train), sample peak ``db`` dBFS, stereo float32."""
    rng = np.random.default_rng(seed)
    n = int(secs * RATE)
    x = np.cumsum(rng.standard_normal(n))                  # brown-ish: bass heavy, like a mix
    x -= uniform_filter1d(x, 2000)
    x /= float(np.abs(x).max())
    t = np.arange(n) / RATE
    x = 0.5 * x + 0.5 * np.sin(2 * np.pi * 55 * t) * (np.sin(2 * np.pi * 2 * t) > 0)
    x *= 10 ** (db / 20) / float(np.abs(x).max())
    return np.stack([x, x * 0.9], axis=1).astype(np.float32)


def put_peak(pcm, at_s, db, dur_s=0.05):
    """Scale a short stretch so the sample peak there reads ``db`` dBFS (a loud hit in the mix)."""
    a, b = int(at_s * RATE), int((at_s + dur_s) * RATE)
    pcm[a:b] *= 10 ** (db / 20) / float(np.abs(pcm[a:b]).max())
    return pcm


def ride(pcm):
    peaks, ms = gr.measure(pcm)
    return peaks, gr.plan_envelope(peaks, ms, RATE, TARGET)


def t_of(h):
    return h * gr.HOP / RATE


def master_ride(pcm):
    """The master stage's ride on ``pcm`` in place: plan, apply. Returns the report row."""
    env, row = gr.plan_ride(pcm, RATE, CEIL)
    gr.apply_envelope(pcm, env)
    return row


def test_quiet_mix_is_untouched_bit_for_bit():
    pcm = bed(30, -16)
    ref = pcm.copy()
    rep = master_ride(pcm)
    assert np.array_equal(pcm, ref) and rep["n_rides"] == 0 and rep["max_gain_reduction_db"] == 0


def test_short_peak_gets_a_ten_second_cosine_ride_and_recovers():
    pcm = put_peak(bed(60), 30.0, -1.0)
    peaks, env = ride(pcm)
    need = levels._db(float(peaks.max())) - TARGET
    on = np.nonzero(env > 0.02)[0]
    start, end = t_of(on[0]), t_of(on[-1])
    assert 30.0 - 10.3 < start < 30.0 - 8.5          # starts about 10 s before the peak
    assert 30.0 + 8.5 < end < 30.0 + 10.4            # and is back up about 10 s after
    k = int(np.argmax(env))
    assert abs(t_of(k) - 30.0) < 0.3                 # deepest at the peak
    assert env[k] == pytest.approx(need, abs=0.05) and env[k] <= need + 0.02      # needed dB, nothing more
    # total reduction minimal: a raised cosine over 10 s each side is ~ 10 dB.s per dB of need
    assert env.sum() * gr.HOP / RATE <= 10.6 * need
    assert env[0] == 0 and env[-1] == 0


def test_envelope_is_smooth_no_step_over_limit():
    pcm = put_peak(put_peak(bed(90), 30.0, -0.5), 31.0, -1.5)
    _, env = ride(pcm)
    per_10ms = np.abs(np.diff(env)) * (0.010 * RATE / gr.HOP)
    assert env.max() > 2.0 and per_10ms.max() < 0.02          # dB per 10 ms
    # and the gain actually applied is as smooth
    g = pcm.copy()
    gr.apply_envelope(g, env)
    ratio = 20 * np.log10(np.maximum(np.abs(g[:, 0]), 1e-9) / np.maximum(np.abs(pcm[:, 0]), 1e-9))
    sel = np.abs(pcm[:, 0]) > 1e-3
    step = np.abs(np.diff(ratio[sel][::441]))                 # roughly per 10 ms
    assert step.max() < 0.05


def test_overlapping_rides_merge_without_extra_depth():
    pcm = put_peak(put_peak(bed(80), 30.0, -1.0), 36.0, -1.2)
    peaks, env = ride(pcm)
    rides = gr.rides_from_envelope(env, RATE)
    assert len(rides) == 1
    need = levels._db(float(peaks.max())) - TARGET
    assert rides[0]["reduction_db"] <= need + 0.02             # the deepest dip, not the sum


def test_gain_at_is_the_gain_the_ride_applies():
    pcm = put_peak(bed(60), 30.0, -1.0)
    ref = pcm.copy()
    env, _ = gr.plan_ride(pcm, RATE, CEIL)
    gr.apply_envelope(pcm, env)
    for frame in (0, int(25 * RATE), int(29.9 * RATE), int(30 * RATE), int(36 * RATE)):
        a, b = frame, frame + 2000
        applied = float(np.abs(pcm[a:b]).max() / np.abs(ref[a:b]).max())
        assert gr.gain_at(env, frame + 1000) == pytest.approx(applied, abs=0.01)


def test_long_peak_is_held_through():
    pcm = bed(80)
    pcm[int(40 * RATE):int(44 * RATE)] *= 1.6                  # a 4 s section 4 dB hotter
    pcm *= 10 ** ((-1.5 - levels.true_peak_db(pcm)) / 20)
    _, env = ride(pcm)
    peaks, _ = gr.measure(pcm)
    # every hop's peak, after the ride, is under the ride target
    after = 20 * np.log10(np.maximum(peaks, 1e-9)) - env
    assert after.max() <= TARGET + 0.01


def test_quiet_lead_in_shortens_the_ramp():
    pcm = bed(60, -14)
    pcm[int(20 * RATE):int(30 * RATE)] *= 0.05                  # a 10 s breakdown (-26 dB)
    put_peak(pcm, 30.0, -1.0)                                   # then the drop
    _, env = ride(pcm)
    on = np.nonzero(env > 0.02)[0]
    assert t_of(on[0]) > 30.0 - 3.0                              # not 10 s: the breakdown keeps its level
    assert env[int(25 * RATE / gr.HOP)] == 0


def test_ramp_is_cut_at_the_file_edges():
    pcm = put_peak(bed(40), 3.0, -1.0)
    _, env = ride(pcm)
    assert env[0] > 0 or env[1] > 0                              # only 3 s of lead-in exist
    assert np.abs(np.diff(env)).max() * (0.010 * RATE / gr.HOP) < 0.05


@pytest.mark.slow
def test_ride_then_clamp_holds_ceiling_and_clamp_touches_nothing():
    pcm = bed(120, seed=3)
    for at, db in ((20, -0.8), (21.5, -1.5), (70, -0.2), (95, -2.0)):
        put_peak(pcm, at, db, 0.08)
    rep = master_ride(pcm)
    clamp = stream_master_limit(pcm, RATE, CEIL)
    assert clamp["frames_clamped"] == 0 and clamp["fraction_limited"] == 0
    assert levels.true_peak_db(pcm) <= CEIL
    assert rep["n_rides"] == 3 and rep["max_gain_reduction_db"] >= 2.5


def test_encoder_correction_rides_only_where_the_decoded_file_is_over():
    clean = bed(40)
    env, _ = gr.plan_encoder_correction(clean, RATE, CEIL)
    assert not env.any()
    over = put_peak(bed(40), 20.0, -2.5)
    env, peak = gr.plan_encoder_correction(over, RATE, CEIL)
    assert peak > CEIL and env.max() == pytest.approx(peak - CEIL + gr.SAFETY_DB, abs=0.05)
    assert env[0] == 0 and env[-1] == 0


@pytest.mark.slow
@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_mp3_320_round_trip_stays_under_ceiling_without_a_whole_file_trim(tmp_path):
    from djai.lean.audio_io import decode_to_wav, save_wav
    from djai.lean.mix.buffer import open_wav_frames
    from djai.lean.mix.render import encode_within_ceiling
    pcm = bed(90, seed=5)
    for at, db in ((15, -0.5), (45, -1.0), (70, -2.0)):
        put_peak(pcm, at, db, 0.08)
        put_peak(pcm, at + 8, -3.3, 0.08)                      # peaks the encoder can push over the ceiling
    master_ride(pcm)
    assert stream_master_limit(pcm, RATE, CEIL)["frames_clamped"] == 0
    wav, mp3 = tmp_path / "m.wav", tmp_path / "m.mp3"
    save_wav(wav, pcm, RATE)
    row = encode_within_ceiling(wav, mp3, RATE, CEIL)
    decode_to_wav(mp3, tmp_path / "d.wav")
    assert levels.true_peak_db(open_wav_frames(tmp_path / "d.wav")) <= CEIL
    assert levels.true_peak_db(open_wav_frames(wav)) <= CEIL
    assert row["max_gain_reduction_db"] < 1.0                   # a local touch-up, not a second ride of the mix


def test_persistent_overshoot_is_flagged_and_the_file_is_never_scaled(tmp_path, monkeypatch):
    """An encoder that overshoots in a way no gain ride can fix (it pins a spot at -1.9 dBFS): after the local
    corrections the row says ``ceiling_exceeded`` (the critic fails the mix on it), and the WAV far from the spot
    is bit for bit what it was: nothing scales the whole file."""
    import importlib
    import shutil

    import soundfile as sf
    from djai.lean.audio_io import save_wav
    render_module = importlib.import_module("djai.lean.mix.render")     # `djai.lean.mix.render` is also a function

    def pinned_spot_encoder(src, dst, bitrate="320k"):
        x, _rate = sf.read(src, dtype="float32")
        x[RATE:RATE + 2000] = 0.8
        sf.write(dst, x, RATE, subtype="FLOAT", format="WAV")

    pcm = bed(30)
    wav, mp3 = tmp_path / "m.wav", tmp_path / "m.mp3"
    save_wav(wav, pcm, RATE)
    monkeypatch.setattr(render_module, "encode_mp3", pinned_spot_encoder)
    monkeypatch.setattr(render_module, "decode_to_wav", lambda src, dst: shutil.copyfile(src, dst))
    row = render_module.encode_within_ceiling(wav, mp3, RATE, CEIL)
    assert row["ceiling_exceeded"] and row["corrections"] == render_module.ENCODER_PASSES
    assert row["mp3_true_peak_dbtp"] > CEIL
    after, _rate = sf.read(wav, dtype="float32")
    assert np.array_equal(after[-RATE:], pcm[-RATE:])
