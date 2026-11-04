"""Synthetic checks of the producer's ears (djai.lean.ears).

A two-deck render is synthesised in the exact layout ``mix.render`` writes
(mix.wav, mix_report.json, deck_envelopes.npz, vocal_tracks.npy): deck A
plays bars 0-24, deck B enters at bar 16 with an 8-bar intro under A's last
8 bars, hands over at bar 24 (48 s) and has a DJ-edit join with a fill at
bar 32 (64 s). One defect is injected per case -- a 30 ms flam, two
basslines, a click at the join, a loudness step at the handover, an
inaudible fill -- and the matching critic must report it; the clean render
must have no finding of severity >= 0.5.

These establish that each detector fires on the defect it is built for and
stays quiet on a clean synthetic mix; they say nothing about thresholds on
real music (no listening test).
"""
import json

import numpy as np
import pytest
import soundfile as sf

from djai.lean.ears import critique, plan
from djai.lean.ears.common import Timeline

RATE = 44100
BPM = 120.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
N_BARS = 40
ENTER_B, HANDOVER, JOIN = 16, 24, 32          # global bars


def _hit(kind, rng_seed, n):
    rng = np.random.default_rng(rng_seed)
    t = np.arange(n) / RATE
    if kind == "kick":
        x = np.sin(2 * np.pi * (50 + 60 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.12)
        x[:40] += rng.standard_normal(40) * 0.3 * np.exp(-np.arange(40) / 8)
        return x
    if kind == "hat":
        from scipy.signal import butter, sosfilt
        x = sosfilt(butter(4, 6000, "high", fs=RATE, output="sos"), rng.standard_normal(n))
        return x * np.exp(-t / 0.012)
    if kind == "snare":
        from scipy.signal import butter, sosfilt
        x = sosfilt(butter(2, [1000, 6000], "bandpass", fs=RATE, output="sos"), rng.standard_normal(n))
        return (x + 0.3 * np.sin(2 * np.pi * 190 * t)) * np.exp(-t / 0.06)
    raise ValueError(kind)


def _drums(n_bars, offset_s=0.0, seed=0, hat_gain=0.25):
    n = int(n_bars * BAR * RATE)
    y = np.zeros(n)
    kick, hat, snare = _hit("kick", seed, 8000), _hit("hat", seed + 1, 2000), _hit("snare", seed + 2, 8000)
    for b in range(n_bars * 4):
        for x, t, g in ((kick, b * BEAT, 1.0 if b % 4 == 0 else 0.7),
                        (hat, b * BEAT + BEAT / 2, hat_gain), (hat, b * BEAT, hat_gain * 0.6)):
            i = int(round((t + offset_s) * RATE))
            if 0 <= i < n:
                m = min(len(x), n - i)
                y[i:i + m] += g * x[:m]
        if b % 4 in (1, 3):
            i = int(round((b * BEAT + offset_s) * RATE))
            if 0 <= i < n:
                m = min(len(snare), n - i)
                y[i:i + m] += 0.5 * snare[:m]
    return y


def _bass(n_bars, root_hz):
    t = np.arange(int(n_bars * BAR * RATE)) / RATE
    env = np.minimum(1.0, (t % BEAT) / 0.01) * np.exp(-(t % BEAT) / 0.4)
    return 0.35 * np.sin(2 * np.pi * root_hz * t) * env


def _pad(n_bars, freqs, gain=0.05):
    t = np.arange(int(n_bars * BAR * RATE)) / RATE
    return gain * sum(np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t) for f in freqs)


def _bed(n_bars, seed, gain=0.03):
    """Dense 300 Hz - 8 kHz noise bed (shakers/synths), identical every bar."""
    from scipy.signal import butter, sosfilt
    rng = np.random.default_rng(seed)
    one = sosfilt(butter(2, [300, 8000], "bandpass", fs=RATE, output="sos"),
                  rng.standard_normal(int(BAR * RATE) + 4096))[4096:]
    return gain * np.tile(one, n_bars)


def _vocal(n_bars, f0, start_bar=0, end_bar=None):
    n = int(n_bars * BAR * RATE)
    v = np.zeros(n)
    t = np.arange(int(0.6 * RATE)) / RATE
    env = np.minimum(1, t / 0.03) * np.minimum(1, (0.6 - t) / 0.15)
    syl = 0.12 * env * (np.sin(2 * np.pi * f0 * t) + 0.5 * np.sin(4 * np.pi * f0 * t))
    for b in range(start_bar, end_bar if end_bar is not None else n_bars):
        for k in (0.5, 2.5):                     # syllables well inside the bar
            i = int((b * BAR + k * BEAT) * RATE)
            v[i:i + len(syl)] += syl[:max(0, min(len(syl), n - i))]
    return v


def _lowpass(x, hz=150.0):
    from scipy.signal import butter, sosfiltfilt
    return sosfiltfilt(butter(4, hz, "low", fs=RATE, output="sos"), x)


def _env_db(x, which):
    if which == "low_db":
        x = _lowpass(x)
    w = int(0.05 * RATE)
    k = len(x) // w
    return (10 * np.log10(np.mean(x[:k * w].reshape(k, w) ** 2, axis=1) + 1e-12)).astype(np.float32)


def build(tmp, *, flam_ms=0.0, double_bass=False, click=False, step_db=0.0, fill_db=-6.0,
          deck_tracks=False):
    """Write a synthetic render to ``tmp``; returns the out dir."""
    n_total = int(N_BARS * BAR * RATE)
    a0, a1 = 0, int(HANDOVER * BAR * RATE)
    b0 = int(ENTER_B * BAR * RATE)
    # deck A: full song, bars 0..24 (fade inside its last bar)
    nA = HANDOVER
    A_dr, A_bass = _drums(nA, seed=0), _bass(nA, 55.0)
    A_pad, A_voc = _pad(nA, [261.6, 329.6, 392.0]), _vocal(nA, 220.0, 0, nA - 1)
    idx = np.arange(a1 - a0) / RATE
    bar_of = idx / BAR
    a_bass_gain = np.ones_like(idx)
    if not double_bass:                               # DJAI-055 knob: out over bars 5-6
        x = np.clip((bar_of - (ENTER_B + 4)) / 2, 0, 1)
        a_bass_gain = np.cos(0.5 * np.pi * x)
    fade = np.ones_like(idx)
    last = bar_of >= HANDOVER - 1
    fade[last] = 0.5 + 0.5 * np.cos(np.pi * (bar_of[last] - (HANDOVER - 1)))
    A_inst = A_dr + A_bass + A_pad + _bed(nA, 3)
    A_low = _lowpass(A_inst)
    A = (A_low * a_bass_gain + (A_inst - A_low) + A_voc) * fade
    A_vocal_out = A_voc * fade
    # deck B: intro (bars 16..24, drums + bass, knob) then body with pad + vocal
    nB = N_BARS - ENTER_B
    B_dr = _drums(nB, offset_s=flam_ms / 1000.0, seed=10, hat_gain=0.22)
    B_bass = _bass(nB, 49.0)
    B_pad = _pad(nB, [392.0, 493.9, 587.3])
    B_voc = _vocal(nB, 246.9, 8, nB)
    tb = np.arange(len(B_dr)) / RATE / BAR       # B-local bars
    knob_db = -12.0 * (1 - np.clip((tb - 4) / 2, 0, 1))
    b_bass_gain = 10 ** (knob_db / 20) if not double_bass else np.ones_like(tb)
    body = (tb >= 8).astype(float)
    B_inst = B_dr + B_bass + B_pad * body + _bed(nB, 13)
    B_low = _lowpass(B_inst)
    B = B_low * b_bass_gain + (B_inst - B_low) + B_voc * body
    B_vocal_out = B_voc * body
    if step_db:
        g = np.where(tb >= 8, 10 ** (step_db / 20), 1.0)
        B, B_vocal_out = B * g, B_vocal_out * g
    # the fill: 16th-note band-noise roll in the last half beat before the join
    jf = int((JOIN - ENTER_B) * BAR * RATE)
    fl = int(0.5 * BEAT * RATE)
    from scipy.signal import butter, sosfilt
    rng = np.random.default_rng(7)
    roll = sosfilt(butter(4, [1500, 4000], "bandpass", fs=RATE, output="sos"), rng.standard_normal(fl))
    roll *= np.exp(-((np.arange(fl) % (fl // 4)) / RATE) / 0.02)
    music_rms = np.sqrt(np.mean(B[jf - fl:jf] ** 2))
    roll *= 10 ** (fill_db / 20) * music_rms / (np.sqrt(np.mean(roll ** 2)) + 1e-12)
    roll[-int(0.003 * RATE):] *= np.linspace(1, 0, int(0.003 * RATE))
    B[jf - fl:jf] += roll
    mix = np.zeros(n_total)
    mix[a0:a1] += A
    mix[b0:b0 + len(B)] += B[:n_total - b0]
    scale = 0.7 / np.abs(mix).max()
    mix *= scale
    if click:                          # a splice pop at the join, as loud as the music's peaks
        c = b0 + jf
        mix[c:c + 2] += np.array([0.35, -0.35])
    out = tmp
    out.mkdir(parents=True, exist_ok=True)
    sf.write(str(out / "mix.wav"), np.stack([mix, mix], 1).astype(np.float32), RATE, subtype="FLOAT")
    env = {}
    for k, (x, o) in enumerate(((A * scale, a0), (B * scale, b0))):
        env[f"deck{k}_low_db"] = _env_db(x, "low_db")
        env[f"deck{k}_full_db"] = _env_db(x, "full_db")
    np.savez(out / "deck_envelopes.npz", **env, starts=np.array([0.0, b0 / RATE]))
    voc = np.zeros((2, n_total), np.float32)
    voc[0, a0:a1] = A_vocal_out * scale
    voc[1, b0:] = (B_vocal_out * scale)[:n_total - b0]
    np.save(out / "vocal_tracks.npy", voc)
    if deck_tracks:
        dt = np.zeros((2, n_total), np.float32)
        dt[0, a0:a1] = A * scale
        dt[1, b0:] = (B * scale)[:n_total - b0]
        np.save(out / "deck_tracks.npy", dt)
    prep_join_frame = jf
    report = {
        "duration_s": n_total / RATE,
        "events": [
            {"deck": "A", "event": "enter", "output_s": 0.0, "global_bar": 0, "first_prepared_bar": 0},
            {"deck": "A", "event": "exit_after_chorus2", "output_s": HANDOVER * BAR,
             "overlap_start_s": ENTER_B * BAR},
            {"deck": "B", "event": "enter", "output_s": ENTER_B * BAR, "global_bar": ENTER_B,
             "first_prepared_bar": 0}],
        "master": {"ceiling_dbtp": -3.0, "mp3_true_peak_dbtp": -3.1,
                   "limiter": {"max_gain_reduction_db": 0.4, "fraction_limited": 0.01,
                               "input_true_peak_dbtp": -2.6}},
        "tempo_per_global_bar": [BPM] * N_BARS,
        "tracks": [
            {"name": "A", "bpm": BPM},
            {"name": "B", "bpm": BPM, "djedit": {
                "plan": {"segments": [
                    {"kind": "intro", "out_start_bar": 0, "out_end_bar": 8, "out_start_s": 0.0,
                     "out_end_s": 8 * BAR},
                    {"kind": "chorus_copy", "out_start_bar": 8, "out_end_bar": 16,
                     "out_start_s": 8 * BAR, "out_end_s": 16 * BAR},
                    {"kind": "body", "out_start_bar": 16, "out_end_bar": nB,
                     "out_start_s": 16 * BAR, "out_end_s": nB * BAR}]},
                "joins": [
                    {"kind": "intro->chorus_copy", "out_s": 8 * BAR, "pickup_frames": 0},
                    {"kind": "chorus_copy->body", "out_s": 16 * BAR, "pickup_frames": 0,
                     "fill": {"kind": "snare_roll", "start_frame": prep_join_frame - fl,
                              "end_frame": prep_join_frame, "length_beats": 0.5}}],
                "first_words": []}}],
    }
    (out / "mix_report.json").write_text(json.dumps(report))
    return out


def codes(rep, min_sev=0.0):
    return {f["code"] for f in rep["findings"] if f["severity"] >= min_sev}


@pytest.fixture(scope="module")
def clean(tmp_path_factory):
    return critique(build(tmp_path_factory.mktemp("clean")))


def test_timeline_rebuilt_from_events():
    rep = json.loads((build_report_only()))
    tl = Timeline(rep, N_BARS * BAR)
    assert tl.bar_time(ENTER_B) == pytest.approx(ENTER_B * BAR)
    assert tl.seams[0]["overlap_bars"] == 8 and tl.seams[0]["handover_s"] == pytest.approx(HANDOVER * BAR)
    kinds = {j["kind"]: j for j in tl.joins}
    assert kinds["intro->chorus_copy"]["handover"] and kinds["intro->chorus_copy"]["time_s"] == pytest.approx(48.0)
    assert kinds["chorus_copy->body"]["time_s"] == pytest.approx(JOIN * BAR)


def build_report_only():
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as d:
        out = build(Path(d) / "r")
        return (out / "mix_report.json").read_text()


def test_clean_mix_has_no_high_severity_findings(clean):
    high = [(f["code"], f["severity"], f["title"]) for f in clean["findings"] if f["severity"] >= 0.5]
    assert not high, high
    assert not clean["errors"]
    assert clean["score"] >= 7.0
    assert (clean["seams"][0]["beat_alignment"]["flam_ms"]) < 10


def test_flam_30ms_detected_mix_only(tmp_path):
    rep = critique(build(tmp_path / "m", flam_ms=30.0))
    f = [x for x in rep["findings"] if x["code"] == "flam"]
    assert f, rep["findings"]
    assert f[0]["evidence"]["incoming_phase_ms"] - f[0]["evidence"]["outgoing_phase_ms"] == pytest.approx(30, abs=4)
    assert f[0]["severity"] >= 0.4 and f[0]["fix"]["value_ms"] == pytest.approx(-30, abs=4)


def test_flam_30ms_detected_with_deck_tracks(tmp_path):
    rep = critique(build(tmp_path / "d", flam_ms=30.0, deck_tracks=True))
    f = [x for x in rep["findings"] if x["code"] == "flam"]
    assert f and f[0]["evidence"]["median_lag_ms"] == pytest.approx(30, abs=3)


def test_double_bass_detected(tmp_path, clean):
    rep = critique(build(tmp_path / "b", double_bass=True))
    f = [x for x in rep["findings"] if x["code"] == "double_bass"]
    assert f and f[0]["evidence"]["double_bass_bars"] > 4 and f[0]["severity"] >= 0.5
    assert "double_bass" not in codes(clean)
    assert clean["seams"][0]["measures"]["double_bass_bars"] <= 1.25


def test_click_at_join_detected(tmp_path, clean):
    rep = critique(build(tmp_path / "c", click=True))
    f = [x for x in rep["findings"] if x["code"] in ("click_at_join", "click")]
    assert f and abs(f[0]["time_s"] - JOIN * BAR) < 0.02 and f[0]["severity"] >= 0.4
    assert not codes(clean) & {"click_at_join", "click"}


def test_loudness_step_at_handover_detected(tmp_path):
    rep = critique(build(tmp_path / "s", step_db=-6.0))
    f = [x for x in rep["findings"] if x["code"] == "seam_level_step"]
    assert f and f[0]["evidence"]["step_lu"] < -3.0
    assert f[0]["fix"]["action"] == "adjust_trim" and f[0]["fix"]["delta_db"] > 3.0
    assert any(a["code"] == "seam_level_step" for a in plan(rep, max_actions=10))


def test_inaudible_fill_detected(tmp_path, clean):
    rep = critique(build(tmp_path / "f", fill_db=-30.0))
    f = [x for x in rep["findings"] if x["code"] == "fx_inaudible"]
    assert f and abs(f[0]["fix"]["end_s"] - JOIN * BAR) < 0.05
    assert f[0]["fix"]["action"] == "raise_fill_level" and f[0]["fix"]["delta_db"] > 5
    fx = [m for m in clean["measures"]["fx"] if abs(m["end_s"] - JOIN * BAR) < 0.05]
    assert fx and fx[0]["region_snr_db"] >= 5.0
    assert not codes(clean) & {"fx_inaudible", "fx_dominant"}


def test_outputs_written(tmp_path):
    out = build(tmp_path / "w", step_db=-6.0)
    critique(out)
    rep = json.loads((out / "critique.json").read_text())
    md = (out / "critique.md").read_text()
    assert rep["verdict"] in ("pass", "revise", "reject") and "Producer review" in md
    for f in rep["findings"]:
        assert {"critic", "code", "severity", "note", "evidence", "fix"} <= set(f)
