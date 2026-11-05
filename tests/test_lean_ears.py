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
          deck_tracks=False, pickup=False):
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
    if pickup:                      # a carried pickup word in the fill window before the join
        L = int(0.5 * BEAT * RATE)
        tt = np.arange(L) / RATE
        jp = int((JOIN - ENTER_B) * BAR * RATE)
        B_voc[jp - L:jp] += 0.5 * np.minimum(1, tt / 0.02) * np.sin(2 * np.pi * 246.9 * tt)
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


ALL_CRITICS = ("beats", "phrase", "clashes", "loudness", "fxcheck", "introcheck", "phrasestart", "bridgecheck",
               "reference")


def _crash(*a, **k):
    raise RuntimeError("critic blew up")


@pytest.mark.parametrize("crashed, failed", [
    (("clashes",), ["clash"]),
    (("reference",), ["producer"]),      # advisory findings, but its silence still proves nothing
    (ALL_CRITICS, ["beats", "bridge", "clash", "fx", "intro", "levels", "phrase", "phrase_start", "producer"]),
], ids=["one", "advisory", "all"])
def test_a_crashed_critic_can_never_pass(tmp_path, monkeypatch, crashed, failed):
    """Without the fix, all critics crashing means no findings, 10/10 and ``pass``."""
    from djai.lean.ears import report as report_mod
    out = build(tmp_path / "mix")
    for name in ALL_CRITICS:              # every critic quiet, so only the crash can cost the pass
        monkeypatch.setattr(getattr(report_mod, name), "critique", _crash if name in crashed else (lambda *a, **k: []))
    rep = critique(out)
    assert rep["verdict"] != "pass"
    assert rep["critics_failed"] == failed
    assert all("critic blew up" in rep["errors"][f] for f in failed)
    md = (out / "critique.md").read_text()
    assert "INCOMPLETE REVIEW" in md and "Ship it" not in md
    assert json.loads((out / "critique.json").read_text())["critics_failed"] == failed


def test_quiet_critics_still_pass(tmp_path, monkeypatch):
    """The guard above is the only thing that stops a pass: no crash, same mix, it passes."""
    from djai.lean.ears import report as report_mod
    for name in ALL_CRITICS:
        monkeypatch.setattr(getattr(report_mod, name), "critique", lambda *a, **k: [])
    rep = critique(build(tmp_path / "mix"))
    assert rep["verdict"] == "pass" and rep["critics_failed"] == []
    assert "INCOMPLETE REVIEW" not in (tmp_path / "mix" / "critique.md").read_text()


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
    high = [(f["code"], f["severity"], f["title"]) for f in clean["findings"] if f["effective_severity"] >= 0.5]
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


# --------------------------------------------------------------------------- bounded memory (DJAI-064)
def _measures_reference(audio, rate, decks):
    """The whole-array versions the streaming pass replaces."""
    import pyloudnorm
    from djai.lean.ears.common import SR, attack_env, power_env, resample, short_term_lufs, to_mono
    mono, stereo = resample(to_mono(audio), rate, SR), resample(audio, rate, SR)
    ref = {"mono": mono, "full": attack_env(mono, SR), "hf": attack_env(mono, SR, lo=2000.0, hi=9000.0),
           "low": attack_env(mono, SR, lo=30.0, hi=200.0, smooth_s=0.005),
           "dead": power_env(mono, SR, 0.4, 0.1), "st": short_term_lufs(stereo, SR),
           "integ": pyloudnorm.Meter(SR).integrated_loudness(stereo)}
    ref["songs"] = [pyloudnorm.Meter(SR).integrated_loudness(stereo[int(a * SR):int(b * SR)])
                    if len(stereo[int(a * SR):int(b * SR)]) > 3 * SR else None
                    for a, b in (d["solo_s"] for d in decks)]
    return ref


@pytest.mark.parametrize("rate", [44100, 48000])
def test_streamed_measures_equal_whole_array(tmp_path, monkeypatch, rate):
    """Every whole-mix measure from the streaming pass (small chunks, so many chunk
    boundaries) equals the in-memory computation it replaced."""
    from djai.lean.ears import stream
    from djai.lean.ears.common import SR, MixContext, band, db
    monkeypatch.setattr(stream, "CHUNK", 40_000)
    monkeypatch.setattr(stream, "NATIVE_CHUNK", 30_000)
    rng = np.random.default_rng(3)
    n = int(26.3 * rate)
    t = np.arange(n) / rate
    x = (0.3 * np.sin(2 * np.pi * 110 * t) * (1 + np.sin(2 * np.pi * 0.2 * t))
         + 0.05 * rng.standard_normal(n)) * (t % 2.0 > 0.01)
    x[int(9 * rate):int(10.5 * rate)] = 0.0                     # a hole
    audio = np.stack([x, 0.7 * np.roll(x, 50)], 1).astype(np.float32)
    out = tmp_path / "m"
    out.mkdir()
    sf.write(str(out / "mix.wav"), audio, rate, subtype="FLOAT")
    rep = {"events": [{"deck": "A", "event": "enter", "output_s": 0.0, "global_bar": 0, "first_prepared_bar": 0},
                      {"deck": "A", "event": "exit_after_chorus2", "output_s": 16.0, "overlap_start_s": 12.0},
                      {"deck": "B", "event": "enter", "output_s": 12.0, "global_bar": 6, "first_prepared_bar": 0}],
           "tempo_per_global_bar": [120.0] * 14, "tracks": [{"name": "A", "bpm": 120.0}, {"name": "B", "bpm": 120.0}]}
    (out / "mix_report.json").write_text(json.dumps(rep))
    ctx = MixContext(out)
    gm = ctx.measures()
    ref = _measures_reference(audio, rate, ctx.timeline.decks)
    assert np.array_equal(ctx.mono[0:len(ctx.mono)], ref["mono"])
    assert np.array_equal(ctx.mono[123_457:200_001], ref["mono"][123_457:200_001])
    for k in ("full", "hf", "low"):
        assert gm.attack[k].shape == ref[k].shape and np.allclose(gm.attack[k], ref[k], atol=1e-6)
    assert np.allclose(db(gm.dead_air_power), db(ref["dead"]), atol=1e-6)
    assert np.array_equal(gm.st_times, ref["st"][0]) and np.allclose(gm.st_lufs, ref["st"][1], atol=1e-6)
    assert gm.integrated_lufs == pytest.approx(ref["integ"], abs=1e-9)
    assert all((a is None and b is None) or a == pytest.approx(b, abs=1e-9)
               for a, b in zip(gm.song_lufs, ref["songs"]))
    hp = band(audio.mean(axis=1), rate, 4000.0, None, order=2)
    blk = int(0.005 * rate)
    m = len(hp) // blk
    assert np.array_equal(ctx.hp4k.block_max(blk), np.abs(hp[:m * blk]).reshape(m, blk).max(axis=1))
    for c in (10, 70_000, len(hp) - 5):
        assert np.allclose(ctx.hp4k[max(0, c - 132):c + 132], hp[max(0, c - 132):c + 132], atol=1e-12)
    from djai.lean.levels import true_peak_db
    assert stream.true_peak_db(ctx.audio) == true_peak_db(audio)


def test_deck_rows_and_vocal_overlap_match_in_memory(tmp_path):
    from djai.lean.ears import stream
    from djai.lean.mix import vocal_overlap
    rng = np.random.default_rng(5)
    arr = (rng.standard_normal((3, 50_000)) * np.linspace(0, 1, 50_000)).astype(np.float32)
    np.save(tmp_path / "v.npy", arr)
    r = stream.NpyRows(tmp_path / "v.npy")
    assert r.shape == arr.shape and np.array_equal(r[1, 1234:40_000], arr[1, 1234:40_000])
    assert np.array_equal(r[2, 49_990:60_000], arr[2, 49_990:])
    win = int(0.05 * RATE)
    for ra, rb in ((arr[0], arr[1]), (arr[0][:100], arr[1])):
        va, vb = arr[0, 10_000:30_000], arr[1, 10_000:30_000]
        want = vocal_overlap([va, vb], RATE, refs=[ra, rb])
        dbs = [stream.window_db(lambda a, b, x=x: x[a:b], len(x), win) for x in (ra, rb)]
        assert stream.vocal_overlap([va, vb], RATE, ref_dbs=dbs) == want


LONG_RATE = 22050


def build_long(out, minutes=20.0, n_decks=5, overlap_bars=16):
    """A long synthetic render written bar-chunk by bar-chunk (never whole in memory):
    ``n_decks`` looped songs with ``overlap_bars``-bar crossfades, 16-bit mono WAV."""
    out.mkdir(parents=True, exist_ok=True)
    n_bars = int(minutes * 60 / BAR)
    span = n_bars // n_decks
    bar_n = int(BAR * LONG_RATE)
    loops = []
    for k in range(n_decks):
        t = np.arange(bar_n) / LONG_RATE
        rng = np.random.default_rng(k)
        x = np.zeros(bar_n)
        for b in range(4):
            i = int(b * BEAT * LONG_RATE)
            d = t[:bar_n - i]
            x[i:] += np.sin(2 * np.pi * (50 + 60 * np.exp(-d / 0.02)) * d) * np.exp(-d / 0.12)
            j = i + int(BEAT / 2 * LONG_RATE)
            x[j:j + 800] += 0.2 * rng.standard_normal(min(800, bar_n - j)) * np.exp(-np.arange(min(800, bar_n - j)) / 150)
        x += 0.2 * np.sin(2 * np.pi * (55 + 5 * k) * t)
        loops.append(0.4 * x)
    enters = [0] + [k * span - overlap_bars for k in range(1, n_decks)]
    exits = [(k + 1) * span for k in range(n_decks - 1)] + [n_bars]

    def gain(k, g):                    # per-bar fader: in over the overlap, out over its last 4 bars
        a = np.clip((g - enters[k] + 1) / overlap_bars, 0, 1) if k else np.ones_like(g, float)
        b = np.clip((exits[k] - g) / 4.0, 0, 1) if k < n_decks - 1 else np.ones_like(g, float)
        return a * b * (g >= enters[k]) * (g < exits[k])

    with sf.SoundFile(str(out / "mix.wav"), "w", LONG_RATE, 1, subtype="PCM_16") as f:
        for g0 in range(0, n_bars, 32):
            g = np.arange(g0, min(n_bars, g0 + 32))
            chunk = np.zeros(len(g) * bar_n)
            for k in range(n_decks):
                gk = gain(k, g)
                if gk.any():
                    chunk += np.repeat(gk, bar_n) * np.tile(loops[k], len(g))
            f.write(chunk.astype(np.float32))
    env, starts = {}, []
    w = int(0.05 * LONG_RATE)
    for k in range(n_decks):
        g = np.arange(enters[k], exits[k])
        per_bar = 10 * np.log10(np.mean(loops[k][:bar_n // w * w].reshape(-1, w) ** 2, axis=1) + 1e-12)
        lvl = np.repeat(20 * np.log10(np.maximum(gain(k, g), 1e-6)), len(per_bar)) + np.tile(per_bar, len(g))
        env[f"deck{k}_full_db"] = lvl.astype(np.float32)
        env[f"deck{k}_low_db"] = (lvl - 1.0).astype(np.float32)
        starts.append(enters[k] * BAR)
    np.savez(out / "deck_envelopes.npz", **env, starts=np.array(starts))
    ev = []
    for k in range(n_decks):
        ev.append({"deck": f"S{k}", "event": "enter", "output_s": enters[k] * BAR, "global_bar": enters[k],
                   "first_prepared_bar": 0})
        if k < n_decks - 1:
            ev.append({"deck": f"S{k}", "event": "exit_after_chorus2", "output_s": exits[k] * BAR,
                       "overlap_start_s": enters[k + 1] * BAR})
    report = {"duration_s": n_bars * BAR, "events": ev, "tempo_per_global_bar": [BPM] * n_bars,
              "master": {"ceiling_dbtp": -1.0}, "tracks": [{"name": f"S{k}", "bpm": BPM} for k in range(n_decks)]}
    (out / "mix_report.json").write_text(json.dumps(report))
    return out


_RSS_PROBE = """
import json, resource, sys
import librosa, pyloudnorm, scipy.ndimage  # noqa: F401 -- the critics' lazy imports, so the
import djai.lean.mix, djai.lean.fills, djai.lean.energy  # noqa: F401 baseline includes them
from djai.lean.ears import critique
base = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
rep = critique(sys.argv[1], write=False)
peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
print(json.dumps({"growth_mb": (peak - base) / 1024, "errors": list(rep["errors"]),
                  "duration_s": rep["duration_s"], "seams": len(rep["seams"]),
                  "integrated": rep["measures"]["master"]["integrated_lufs"]}))
"""


def test_twenty_minute_mix_memory_bounded(tmp_path):
    """DJAI-064: the critics stream. A 20-minute mix is reviewed in a fresh process
    whose peak resident set grows by well under what loading it would take (the
    pre-streaming critics grew by ~2 GB on this mix; now ~0.2 GB, of which ~15 MB
    scales with length: the 1 ms envelopes)."""
    import os
    import subprocess
    import sys
    from pathlib import Path

    import djai
    out = build_long(tmp_path / "long", minutes=20.0)
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(
        [str(Path(djai.__file__).resolve().parents[1]), os.environ.get("PYTHONPATH", "")]))
    r = subprocess.run([sys.executable, "-c", _RSS_PROBE, str(out)], capture_output=True, text=True,
                       env=env, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    res = json.loads(r.stdout.strip().splitlines()[-1])
    assert not res["errors"], res
    assert res["duration_s"] == pytest.approx(1200.0, abs=1.0) and res["seams"] == 4
    assert res["integrated"] is not None
    # whole-file loading needs > 500 MB here (float32 stereo mix + 22.05 kHz copies + float64 work)
    assert res["growth_mb"] < 350, res


# --------------------------------------------------------------------------- intro / fx fixes
def test_loop_seam_measured_at_exact_bar_frames():
    """Identical loop content scores the same jump at every bar line (exact-frame
    30 ms windows), whatever the bar length vs any fixed analysis grid; a real level
    step at the restart still stands out."""
    from djai.lean.ears.introcheck import seam_jumps
    rate, bar_s = 44100, 1.8731                  # bar not a multiple of 10 ms
    rng = np.random.default_rng(2)
    n_bar = bar_s * rate
    phrase = np.zeros(int(round(4 * n_bar)))
    for b in range(16):                           # a kick every beat, plus hats
        i = int(round(b * n_bar / 4))
        phrase[i:i + 3000] += np.exp(-np.arange(min(3000, len(phrase) - i)) / 400) * np.sin(
            2 * np.pi * 60 * np.arange(min(3000, len(phrase) - i)) / rate)
    phrase += 0.02 * rng.standard_normal(len(phrase))
    x = np.tile(phrase, 3)
    # the tile is only sample-exact if 4 bars are an integer number of frames: use them
    bar_exact = len(phrase) / 4 / rate
    j = seam_jumps(x, rate, bar_exact)
    assert abs(j[4] - j[1]) < 0.5 and abs(j[4] - float(np.median([j[i] for i in (1, 2, 3, 5, 6, 7)]))) < 1.0
    y = x.copy()
    y[len(phrase):2 * len(phrase)] *= 4.0         # second loop copy 12 dB up
    jy = seam_jumps(y, rate, bar_exact)
    assert jy[4] - float(np.median([jy[i] for i in (1, 2, 3, 5, 6, 7)])) > 6.0


@pytest.mark.parametrize("policy,risk,flagged", [(None, -6.0, 0.5), ("full", -6.0, 0.5),
                                                 ("drums_bass", -6.0, None), ("other_down", -18.0, None),
                                                 ("other_down", -6.0, 0.2)])
def test_intro_bleed_respects_bed_policy(tmp_path, policy, risk, flagged):
    from djai.lean.ears import introcheck
    from djai.lean.ears.common import MixContext
    out = build(tmp_path / "p")
    rep = json.loads((out / "mix_report.json").read_text())
    dm = {"vocal_rel_db": risk, **({"bed_policy": policy} if policy else {})}
    rep["tracks"][1]["donor_metrics"] = dm
    (out / "mix_report.json").write_text(json.dumps(rep))
    f = [x for x in introcheck.critique(MixContext(out)) if x.code == "intro_vocal_bleed"]
    if flagged is None:
        assert not f
    else:
        assert f and f[0].severity == flagged


def test_pickup_word_in_fill_window_is_not_a_dominant_fx(tmp_path):
    """A carried pickup word sits in the fill window (not in the reference bars): the
    estimate would call it a +20 dB 'fill'; with the vocal stem it is recognised."""
    out = build(tmp_path / "v", pickup=True)
    rep = critique(out, write=False)
    fx = [m for m in rep["measures"]["fx"] if abs(m["end_s"] - JOIN * BAR) < 0.05]
    assert fx and fx[0]["vocal_in_window"] and fx[0]["vocal_in_window"][0]["deck"] == "B"
    assert fx[0]["fullband_db"] > 0          # what the estimate alone hears: "dominant"
    assert not codes(rep) & {"fx_dominant", "fx_tail_spill"}
    # without stems the join's carried pickup (pickup_frames) is used instead
    (out / "vocal_tracks.npy").unlink()
    r = json.loads((out / "mix_report.json").read_text())
    r["tracks"][1]["djedit"]["joins"][1]["pickup_frames"] = int(0.5 * BEAT * RATE)
    (out / "mix_report.json").write_text(json.dumps(r))
    rep2 = critique(out, write=False)
    fx2 = [m for m in rep2["measures"]["fx"] if abs(m["end_s"] - JOIN * BAR) < 0.05]
    assert fx2[0]["vocal_in_window"][0]["source"] == "djedit join pickup_frames"
    assert "fx_dominant" not in codes(rep2)


# --------------------------------------------------------------------------- K-weighting, confidence
def test_short_term_loudness_is_k_weighted_along_time():
    """A steady stereo sine reads its BS.1770 loudness (pyloudnorm) on the short-term
    curve at low, mid and high frequency (the shelf/high-pass act along time)."""
    import pyloudnorm
    from djai.lean.ears.common import SR, short_term_lufs
    t = np.arange(12 * SR) / SR
    for f in (60.0, 1000.0, 8000.0):
        x = 0.1 * np.sin(2 * np.pi * f * t)
        s = np.stack([x, x], 1)
        _, st = short_term_lufs(s, SR)
        assert float(np.median(st)) == pytest.approx(pyloudnorm.Meter(SR).integrated_loudness(s), abs=0.05)


def test_confidence_weighs_score_and_plan():
    from djai.lean.ears import score_of
    from djai.lean.ears.common import CONFIDENCE, Finding
    f = Finding("phrase", "downbeat_displaced", 10.0, 0.5, "t", "n", fix={"action": "shift_cue_beats", "deck": "A"},
                where={"deck": "A", "join_index": 1}).to_dict()
    assert f["confidence"] == CONFIDENCE["downbeat_displaced"] == 0.4 and f["effective_severity"] == 0.2
    sure = {**f, "confidence": 1.0}
    assert score_of([f]) > score_of([sure])
    rep = {"findings": [f, {**f, "code": "seam_level_step", "confidence": 0.9, "severity": 0.4,
                            "fix": {"action": "adjust_trim", "deck": "B"}, "where": {"seam": 0}}]}
    acts = plan(rep, min_severity=0.1)
    assert [a["code"] for a in acts] == ["seam_level_step"] and acts[0]["confidence"] == 0.9
    assert plan(rep, min_severity=0.1, min_confidence=0.0)[1]["code"] == "downbeat_displaced"


def test_report_exposes_confidence(clean):
    for f in clean["findings"]:
        assert 0.0 <= f["confidence"] <= 1.0
        assert f["effective_severity"] == pytest.approx(f["severity"] * f["confidence"], abs=1e-3)
    assert clean["worst_severity"] == pytest.approx(max((f["effective_severity"] for f in clean["findings"]),
                                                        default=0.0), abs=1e-3)


# --------------------------------------------------------------------------- phrase_start, calibration
def _song_dir(root, name, sections, lines):
    """A track analysis dir: 120 BPM grid from 0 s, structure sections, ASR words."""
    d = root / name
    d.mkdir(parents=True)
    (d / "analysis.json").write_text(json.dumps({"grid": {"bars": [i * BAR for i in range(60)]}}))
    (d / "structure.json").write_text(json.dumps({"sections": sections}))
    (d / "lyrics_ref.json").write_text(json.dumps({"found": False}))
    words = []
    for t0, text in lines:
        for i, w in enumerate(text.split()):
            words.append({"start": t0 + 0.3 * i, "end": t0 + 0.3 * i + 0.28, "word": w, "p": 0.95})
    (d / "asr_mvsep.json").write_text(json.dumps({"words": words}))
    return d


@pytest.mark.parametrize("cue_bar,flagged", [(4, False), (5, True)])
def test_phrase_start_entry_on_first_line(tmp_path, cue_bar, flagged):
    from djai.lean.ears import phrasestart
    from djai.lean.ears.common import MixContext
    out = build(tmp_path / "m")
    rep = json.loads((out / "mix_report.json").read_text())
    rep["tracks"][1] = {"name": "B", "bpm": BPM, "cue_bar": cue_bar}       # old style: 8-bar intro, song from cue
    (out / "mix_report.json").write_text(json.dumps(rep))
    verse = ["walking down the empty street", "lights are fading into grey", "nobody knows my name tonight",
             "keep on moving all the way"]
    _song_dir(tmp_path / "work", "B",
              [{"label": "intro", "index": 0, "start_bar": 0, "end_bar": 4},
               {"label": "verse", "index": 0, "start_bar": 4, "end_bar": 8}],
              [(4 * BAR + i * BAR, t) for i, t in enumerate(verse)])
    f = [x for x in phrasestart.critique(MixContext(out, [tmp_path / "work"])) if x.code == "enters_mid_section"]
    if not flagged:
        assert not f
    else:
        assert f and f[0].evidence["line"] == 2 and f[0].evidence["section"] == "verse 1"
        assert f[0].time_s == pytest.approx(HANDOVER * BAR, abs=0.05) and f[0].severity >= 0.7
        assert f[0].fix["src_bar"] == 4


def test_phrase_start_outgoing_next_section_in_overlap(tmp_path):
    from djai.lean.ears import phrasestart
    from djai.lean.ears.common import MixContext
    out = build(tmp_path / "m")
    rep = json.loads((out / "mix_report.json").read_text())
    rep["tracks"][0]["cue_bar"] = 0          # deck A: song bar = prepared bar - 8
    (out / "mix_report.json").write_text(json.dumps(rep))
    # A's chorus 2 starts at song bar 12 = prepared 20 = output 40 s, 4 bars before the handover (48 s)
    _song_dir(tmp_path / "work", "A",
              [{"label": "verse", "index": 0, "start_bar": 0, "end_bar": 12},
               {"label": "chorus", "index": 1, "start_bar": 12, "end_bar": 20}],
              [(2.0, "first verse line here now"), (12 * BAR, "here comes the big chorus"),
               (13 * BAR, "singing it loud for everyone")])
    f = [x for x in phrasestart.critique(MixContext(out, [tmp_path / "work"]))
         if x.code == "outgoing_into_next_section"]
    assert f and f[0].evidence["section"] == "chorus 2"
    assert f[0].evidence["bars_before_handover"] == pytest.approx(4.0, abs=0.1) and f[0].severity >= 0.8


def test_calibration_check_counts_caught_and_blocking():
    from djai.lean.ears.calibration import check, load
    cal = load()
    assert "set28c" in cal["sets"] and len(cal["sets"]["set28c"]["complaints"]) == 5
    rep = {"findings": [
        {"code": "energy_drop", "severity": 0.8, "confidence": 0.8, "title": "t", "where": {"out": "25", "in": "15"}},
        {"code": "energy_drop", "severity": 0.8, "confidence": 0.8, "title": "t", "where": {"out": "01", "in": "25"}},
        {"code": "incoming_buried", "severity": 0.4, "confidence": 1.0, "title": "t", "where": {"seam": 3}},
        {"code": "enters_mid_section", "severity": 0.7, "confidence": 0.7, "title": "t", "where": {"deck": "x"}}]}
    r = check(rep, "set28c", cal)
    by = {x["id"]: x for x in r["results"]}
    assert by["vibe_drop_zina"]["caught"] and by["vibe_drop_zina"]["blocking"]
    assert by["incoming_hard_to_hear"]["caught"] and not by["incoming_hard_to_hear"]["blocking"]
    assert not by["entry_not_first_phrase"]["caught"]          # needs 2
    assert set(r["missed"]) == {"transition_too_long", "entry_not_first_phrase", "fills_inaudible"}


def test_deck_span_files_read_like_full_matrix(tmp_path):
    """Long renders write per-deck span files (deck_spans.json) instead of the
    full-length matrices; the ears read them as the same (decks x frames) rows."""
    from djai.lean.ears import stream
    rng = np.random.default_rng(9)
    full = np.zeros((2, 30_000), np.float32)
    spans = []
    for k, (off, n) in enumerate(((0, 18_000), (12_000, 18_000))):
        x = rng.standard_normal(n).astype(np.float32)
        full[k, off:off + n] = x
        (tmp_path / "deck_signals").mkdir(exist_ok=True)
        np.save(tmp_path / f"deck_signals/{k}_vocal.npy", x)
        spans.append({"index": k, "name": str(k), "offset_frames": off, "frames": n,
                      "vocal": f"deck_signals/{k}_vocal.npy", "track": f"deck_signals/{k}_vocal.npy"})
    (tmp_path / "deck_spans.json").write_text(json.dumps({"rate": RATE, "frames": 30_000, "dtype": "float32",
                                                         "decks": spans}))
    r = stream.open_deck_signals(tmp_path, "vocal_tracks.npy", "vocal")
    assert isinstance(r, stream.SpanRows) and r.shape == (2, 30_000)
    for k, a, b in ((0, 100, 20_000), (1, 5_000, 13_000), (1, 29_000, 31_000)):
        assert np.array_equal(r[k, a:b], full[k, a:b])


def test_calibrated_to_set28c_feedback():
    """set28c calibration (DJ: incoming hard to hear, fills inaudible must block): buried
    from 8 dB under, fill-SNR confidence 0.8 when the reference bars agree; the recorded
    check has every complaint blocking."""
    from djai.lean.ears import loudness
    from djai.lean.ears.calibration import load
    from djai.lean.ears.common import Finding
    assert loudness.BURIED_DB == 8.0
    assert Finding("fx", "fx_inaudible", 1.0, 0.8, "t", "n").confidence == 0.8
    lc = load()["sets"]["set28c"]["last_check"]
    assert all(r["caught"] and r["blocking"] for r in lc["results"].values())


def test_half_time_deck_native_bars_map_to_two_output_bars():
    """Half/double-time blend: a slow deck's native bar plays as 2 output bars
    (tempo_frame), so its joins land at 2x the native bar count from its start."""
    rep = json.loads(build_report_only())
    for e in rep["events"]:
        if e["deck"] == "B" and e["event"] == "enter":
            e["first_prepared_bar"] = 8                        # re-barred = native bar 4
    rep["tracks"][1]["tempo_frame"] = {"intro_bars_per_native_bar": 2, "body_bars_per_native_bar": 2}
    tl = Timeline(rep, N_BARS * BAR)
    d = tl.decks[1]
    assert d["bars_per_native_bar"] == (2, 2) and d["first_native_prepared_bar"] == 4.0
    # native bar 8 (intro end) = output bar 16 + 16 - 8 = 24 -> 48 s; native 16 -> output bar 40
    assert tl.prepared_bar_time(1, 8) == pytest.approx(24 * BAR)
    assert tl.prepared_bar_time(1, 16) == pytest.approx(40 * BAR)
    assert tl.native_bar_at(1, 40 * BAR) == pytest.approx(16.0)
    rep["events"][2]["bars_per_native_bar"] = [2, 1]           # explicit event field wins
    tl2 = Timeline(rep, N_BARS * BAR)
    assert tl2.prepared_bar_time(1, 10) == pytest.approx((16 + 18 - 8) * BAR)


def test_tempo_critic_judges_dj_ratio_not_song_tempo():
    from djai.lean.ears.beats import _tempo_plan
    rep = json.loads(build_report_only())
    tempo = [BPM] * N_BARS
    tempo[5:] = [BPM * 1.07] * (N_BARS - 5)                 # the song's own tempo change at bar 5
    rep["tempo_per_global_bar"] = tempo
    rep["tempo_ratio_per_global_bar"] = [1.0] * N_BARS
    codes_ = [f.code for f in _tempo_plan(Timeline(rep, N_BARS * BAR))]
    assert codes_ == ["song_tempo_change"]
    rep["tempo_ratio_per_global_bar"] = [1.0] * 30 + [1.05] * (N_BARS - 30)
    fs = _tempo_plan(Timeline(rep, N_BARS * BAR))           # ratio wobble, heard tempo steady: inaudible
    assert not any(f.code == "tempo_step" for f in fs)
    rep["tempo_per_global_bar"] = tempo[:30] + [t * 1.05 for t in tempo[30:]]   # a DJ pitch jump: heard too
    fs = _tempo_plan(Timeline(rep, N_BARS * BAR))
    assert any(f.code == "tempo_step" and f.evidence["bar"] == 30 for f in fs)
    rep["tempo_per_global_bar"] = tempo
    del rep["tempo_ratio_per_global_bar"]                   # old report: solo steps are the song's
    assert [f.code for f in _tempo_plan(Timeline(rep, N_BARS * BAR))] == ["song_tempo_change"]



def test_score_is_length_aware():
    """Per-transition / per-song sub-scores: a long set of small notes does not
    collapse to 0, one bad transition still costs points; the verdict stays on
    blocking findings."""
    from djai.lean.ears.report import score_of, sub_scores
    n = 30
    rep = {"events": [], "tracks": [], "tempo_per_global_bar": [120.0] * (n * 40)}
    for k in range(n):
        rep["events"].append({"deck": f"S{k}", "event": "enter", "output_s": k * 64.0, "global_bar": k * 32})
        if k < n - 1:
            rep["events"].append({"deck": f"S{k}", "event": "exit_after_chorus2", "output_s": (k + 1) * 64.0 + 16,
                                  "overlap_start_s": (k + 1) * 64.0})
    tl = Timeline(rep, n * 64.0 + 64)
    small = [{"code": "fx_barely_audible", "severity": 0.3, "confidence": 0.8, "where": {"seam": i}}
             for i in range(n - 1) for _ in range(5)]
    assert score_of(small) < 1.0                            # the old product collapses
    a = sub_scores(small, tl)["overall"]
    assert a > 8.0
    bad = small + [{"code": "flam", "severity": 1.0, "confidence": 1.0, "where": {"seam": 3}}] * 3
    b = sub_scores(bad, tl)
    assert b["overall"] < a and b["worst"][0]["item"] == "transition S3 -> S4"


def test_overlap_over_chorus_follows_second_half_rule(tmp_path):
    from djai.lean.ears import phrasestart
    from djai.lean.ears.common import MixContext
    out = build(tmp_path / "m")
    rep = json.loads((out / "mix_report.json").read_text())
    rep["tracks"][0]["cue_bar"] = 0              # A: song bar = prepared bar - 8; overlap = song bars 8..16
    (out / "mix_report.json").write_text(json.dumps(rep))
    res = {}
    for name, c0 in (("ok", 0), ("early", 4)):  # 16-bar chorus from song bar 0 (rule) / 4 (overlap too early)
        w = tmp_path / f"w_{name}"
        _song_dir(w, "A", [{"label": "verse", "index": 0, "start_bar": 0, "end_bar": c0},
                           {"label": "chorus", "index": 0, "start_bar": c0, "end_bar": c0 + 16}],
                  [(b * BAR + 0.2, f"chorus line number {b} sung loud") for b in (9, 11, 13)])
        f = [x for x in phrasestart.critique(MixContext(out, [w])) if x.code == "overlap_over_chorus"]
        res[name] = f
    assert not res["ok"]
    assert res["early"] and res["early"][0].evidence["planned_from_bar"] == 12.0


# --------------------------------------------------------------------------- phrase_start: DJ-edit entries
PRE = ["there is a side to you", "that i never knew at all"]
CHO = ["but i set fire to the rain", "watched it pour as i touched", "well it burned while i cried",
       "heard it screaming out your name"]
VER = ["when i lay with you tonight", "i could stay there close my eyes", "feel you here forever more",
       "you and me together now"]
SECS_PC = [{"label": "intro", "index": 0, "start_bar": 0, "end_bar": 4},
           {"label": "prechorus", "index": 0, "start_bar": 4, "end_bar": 8},
           {"label": "chorus", "index": 0, "start_bar": 8, "end_bar": 16},
           {"label": "verse", "index": 0, "start_bar": 16, "end_bar": 24},
           {"label": "prechorus", "index": 1, "start_bar": 24, "end_bar": 28},
           {"label": "chorus", "index": 1, "start_bar": 28, "end_bar": 36},
           {"label": "outro", "index": 0, "start_bar": 36, "end_bar": 40}]


def _pc_lines(shift_first=0.0):
    """prechorus (2 lines) + chorus (4 lines, one per 2 bars) twice, a verse between."""
    ls = []
    for p0, c0 in ((4, 8), (24, 28)):
        ls += [((p0 + 2 * i) * BAR + 0.2, t) for i, t in enumerate(PRE)]
        ls += [((c0 + 2 * i) * BAR + (shift_first if i == 0 else 0.2), t) for i, t in enumerate(CHO)]
    ls += [((16 + 2 * i) * BAR + 1.5, t) for i, t in enumerate(VER)]
    return sorted(ls)


def _djedit_B(out, chorus_s0, body_s0=16, pickup_s=None, copy_bars=8):
    """Deck B's DJ-edit plan: 8-bar intro, chorus copy from song bar ``chorus_s0``, body."""
    rep = json.loads((out / "mix_report.json").read_text())
    segs = rep["tracks"][1]["djedit"]["plan"]["segments"]
    segs[1].update(src_start_bar=chorus_s0, src_end_bar=chorus_s0 + copy_bars, out_end_bar=8 + copy_bars,
                   **({"pickup_s": pickup_s} if pickup_s is not None else {}))
    segs[2].update(src_start_bar=body_s0, out_start_bar=8 + copy_bars)
    (out / "mix_report.json").write_text(json.dumps(rep))


def _ps(out, work, code):
    from djai.lean.ears import phrasestart
    from djai.lean.ears.common import MixContext
    ctx = MixContext(out, [work])
    return [x for x in phrasestart.critique(ctx) if x.code == code], ctx


@pytest.mark.parametrize("s0,flagged", [(8, False), (10, True)])
def test_chorus_entry_after_prechorus_is_not_mid_chorus(tmp_path, s0, flagged):
    """The repetition pattern spans prechorus + chorus, so the chorus's first line is
    pattern line 3: entering there is NOT mid-chorus (the skipped line is in the prechorus
    section); entering on chorus line 2 is."""
    out = build(tmp_path / "m")
    _djedit_B(out, s0)
    _song_dir(tmp_path / "w", "B", SECS_PC, _pc_lines())
    f, ctx = _ps(out, tmp_path / "w", "enters_mid_section")
    f = [x for x in f if x.where.get("join") == "intro->chorus_copy"]
    first = next(m for m in ctx.phrase_measures if m["kind"] == "intro->chorus_copy")["first_line"]
    if not flagged:
        assert first["text"] == CHO[0] and first["line"] == 1 and (first["chorus_line"] or 0) >= 2
        assert not f
    else:
        assert f and f[0].evidence["text"] == CHO[1] and f[0].evidence["line"] == 2


@pytest.mark.parametrize("pickup_s,flagged", [(0.5, False), (None, True)])
def test_segment_pickup_used_when_join_pickup_is_zero(tmp_path, pickup_s, flagged):
    """The chorus's first word starts 0.4 s before its bar; the join says pickup_frames 0
    but the DJ-edit segment carries pickup_s 0.5: the line is heard from its start."""
    out = build(tmp_path / "m")
    _djedit_B(out, 8, pickup_s=pickup_s)
    _song_dir(tmp_path / "w", "B", SECS_PC, _pc_lines(shift_first=-0.4))
    f, _ = _ps(out, tmp_path / "w", "enters_mid_section")
    f = [x for x in f if x.where.get("join") == "intro->chorus_copy"]
    assert bool(f) == flagged


@pytest.mark.parametrize("first_word_s,flagged", [(8 * BAR + 0.05, False), (None, True)])
def test_section_first_word_beats_early_whisper_onset(tmp_path, first_word_s, flagged):
    """Whisper puts the chorus's first line 0.9 s before the bar (a breath); the structure's
    first_word_s says it starts on the one: the copy from the bar is not mid-chorus."""
    out = build(tmp_path / "m")
    _djedit_B(out, 8, pickup_s=0.0)
    secs = [dict(s) for s in SECS_PC]
    secs[2]["first_word_s"] = first_word_s
    _song_dir(tmp_path / "w", "B", secs, _pc_lines(shift_first=-0.9))
    f, _ = _ps(out, tmp_path / "w", "enters_mid_section")
    f = [x for x in f if x.where.get("join") == "intro->chorus_copy"]
    assert bool(f) == flagged
    g, _ = _ps(out, tmp_path / "w", "chorus_copy_incomplete")
    assert bool(g) == flagged


@pytest.mark.parametrize("overrun_s,flagged", [(0.44, False), (0.9, True)])
def test_chorus_copy_held_last_word_within_a_beat(tmp_path, overrun_s, flagged):
    """The chorus's last word is held past the copy's end bar: <= ~1 beat is the copy's
    tail (fine), a longer overrun means the last line is cut."""
    out = build(tmp_path / "m")
    _djedit_B(out, 8)
    d = _song_dir(tmp_path / "w", "B", SECS_PC, _pc_lines())
    asr = json.loads((d / "asr_mvsep.json").read_text())
    last = max((w for w in asr["words"] if w["start"] < 16 * BAR), key=lambda w: w["start"])
    last["end"] = 16 * BAR + overrun_s
    (d / "asr_mvsep.json").write_text(json.dumps(asr))
    f, _ = _ps(out, tmp_path / "w", "chorus_copy_incomplete")
    assert bool(f) == flagged
    if flagged:
        assert f[0].evidence["missing_end"] == [CHO[-1]]


# --------------------------------------------------------------------------- what the effect adds
class _FrameStub:
    """The two ways ``fxcheck._estimate`` can read the mix, rounding as ``MixContext.seg`` does."""

    def __init__(self, mono):
        self.mono = mono

    def seg(self, t0, t1, mono=True):
        return self.mono[int(max(0, t0) * 22050):int(t1 * 22050)]


def test_fx_reference_bars_survive_one_frame_rounding():
    """Windows one bar apart round to lengths one frame apart: both reference bars must still
    count. The second is 6 dB over the first, so a dropped one reads as 0 dB of disagreement."""
    from djai.lean.ears import fxcheck
    rng = np.random.default_rng(1)
    win, bar = 0.25, 1.87503
    readings = []
    for end in 10.0 + 0.00317 * np.arange(40):
        x = 0.01 * rng.standard_normal(22050 * 12)
        for k, g in ((1, 0.1), (2, 0.2)):
            a = int((end - k * bar - win - 0.01) * 22050)
            x[a:a + int((win + 0.02) * 22050)] *= g / 0.01
        est = fxcheck._estimate(_FrameStub(x), end, win, bar)
        assert est is not None                       # (all references dropped: the fill went unmeasured)
        readings.append(est["ref_disagreement_db"])
    assert min(readings) > 3.0


def _burst(seconds, tau, seed=5, gain=1.0):
    """Band noise (1.5-4 kHz, the fixture's fill band) decaying with ``tau``: a crash or a ring."""
    from scipy.signal import butter, sosfilt
    n = int(seconds * RATE)
    x = sosfilt(butter(4, [1500, 4000], "bandpass", fs=RATE, output="sos"), np.random.default_rng(seed).standard_normal(n))
    return gain * x / np.sqrt(np.mean(x[:4410] ** 2)) * np.exp(-np.arange(n) / RATE / tau)


def _add_audio(out, at_bar, sig, *, deck=None):
    """Add ``sig`` to the mix at a global bar, and to a deck's track when ``deck`` is given."""
    x, _ = sf.read(str(out / "mix.wav"), dtype="float32", always_2d=True)
    a = int(at_bar * BAR * RATE)
    x[a:a + len(sig)] += sig[:, None].astype(np.float32)
    sf.write(str(out / "mix.wav"), x, RATE, subtype="FLOAT")
    if deck is not None:
        d = np.load(out / "deck_tracks.npy")
        d[deck, a:a + len(sig)] += sig.astype(np.float32)
        np.save(out / "deck_tracks.npy", d)


def _add_riser(out):
    """A riser summed into the mix after the decks, one bar long, ending on the handover."""
    n = int(BAR * RATE)
    _add_audio(out, HANDOVER - 1, 0.06 * _burst(BAR, 1e3, seed=9) * np.linspace(0, 1, n))
    r = json.loads((out / "mix_report.json").read_text())
    r["events"].append({"deck": "A", "event": "echo_out_and_riser", "riser": "whoosh_air",
                        "output_s": (HANDOVER - 1) * BAR, "bar_s": BAR})
    (out / "mix_report.json").write_text(json.dumps(r))


def _song_source(out, tmp, *crash):
    """The song alone for the block after the join: its deck track, in ``stems/aligned``."""
    src = np.load(out / "deck_tracks.npy")[1, int(JOIN * BAR * RATE):].copy()
    for sig in crash:
        src[:len(sig)] += sig.astype(np.float32)
    root = tmp / "work" / "B" / "stems" / "aligned"
    root.mkdir(parents=True)
    sf.write(str(root / "all.wav"), src, RATE, subtype="FLOAT")
    r = json.loads((out / "mix_report.json").read_text())
    r["tracks"][1]["djedit"]["plan"]["segments"][2].update(
        src_start_s=0.0, src_end_s=(N_BARS - JOIN) * BAR, src_start_bar=0, src_end_bar=N_BARS - JOIN)
    (out / "mix_report.json").write_text(json.dumps(r))
    return tmp / "work"


def _spills(out, work=None):
    from djai.lean.ears import fxcheck
    from djai.lean.ears.common import MixContext
    ctx = MixContext(out, [work] if work else None)
    return [f for f in fxcheck.critique(ctx) if f.code == "fx_tail_spill"], ctx.fx_measures


CRASH = dict(seconds=1.0, tau=0.3, seed=21, gain=0.25)


def test_song_downbeat_under_a_riser_is_not_tail_spill(tmp_path):
    """The song's own crash on the one: 10+ dB over the next bar, and the riser ended on time."""
    out = build(tmp_path / "s", deck_tracks=True)
    _add_riser(out)
    _add_audio(out, HANDOVER, _burst(**CRASH), deck=1)
    found, ms = _spills(out)
    m = next(x for x in ms if "riser" in x["kind"])
    assert m["post_downbeat_excess_db"] > 6.0 and m["spill_method"] == "mix minus decks"
    assert abs(m["effect_added_db"]) < 0.5
    assert not [f for f in found if "riser" in f.where["fx"]]


def test_riser_ringing_past_the_one_is_caught(tmp_path):
    out = build(tmp_path / "s", deck_tracks=True)
    _add_riser(out)
    _add_audio(out, HANDOVER, _burst(1.0, 0.3, seed=9, gain=0.1))      # in the mix, in no deck
    found, _ = _spills(out)
    f = next(f for f in found if "riser" in f.where["fx"])
    assert f.evidence["method"] == "mix minus decks" and f.evidence["added_db"] > 6.0
    assert f.severity * f.confidence >= 0.2


def test_song_downbeat_after_a_fill_is_not_tail_spill(tmp_path):
    """A fill is written into its deck, so the song's stems say what the song does there."""
    out = build(tmp_path / "s", deck_tracks=True)
    crash = _burst(**CRASH)
    work = _song_source(out, tmp_path, crash)
    _add_audio(out, JOIN, crash, deck=1)
    found, ms = _spills(out, work)
    m = next(x for x in ms if abs(x["end_s"] - JOIN * BAR) < 0.05)
    assert m["post_downbeat_excess_db"] > 6.0 and m["spill_method"] == "deck vs the song's stems"
    assert not found


def test_fill_ringing_past_the_one_is_caught(tmp_path):
    """The same ring in the deck, where the mix minus decks can't see it; the stems don't have it."""
    out = build(tmp_path / "s", deck_tracks=True)
    work = _song_source(out, tmp_path)
    _add_audio(out, JOIN, _burst(1.0, 0.3, seed=21, gain=0.1), deck=1)
    found, _ = _spills(out, work)
    assert [f.evidence["method"] for f in found] == ["deck vs the song's stems"]
    assert found[0].severity * found[0].confidence >= 0.2


def test_song_source_reads_the_played_bar(tmp_path):
    """A half-time deck's next output bar is half a native bar in the source (a bar at 4 s)."""
    from types import SimpleNamespace

    from djai.lean.ears import fxcheck
    root = tmp_path / "S" / "stems" / "aligned"
    root.mkdir(parents=True)
    other = 0.001 * _burst(10.0, 1e3, seed=1)
    other[:RATE // 4] = 0.1 * _burst(0.25, 1e3, seed=2)      # the downbeat, 40 dB over what follows
    other[2 * RATE:2 * RATE + RATE // 4] = other[:RATE // 4]  # half a native bar later it is louder...
    other[4 * RATE:4 * RATE + RATE // 4] = other[:RATE // 4]  # ... and one native bar later the same
    other[2 * RATE:2 * RATE + RATE // 4] *= 0.01
    sf.write(str(root / "other.wav"), other.astype(np.float32), RATE, subtype="FLOAT")
    ctx = SimpleNamespace(track_dirs=lambda name: [tmp_path / "S"],
                          timeline=SimpleNamespace(native_bar_scale=lambda k, bar: 2))
    loc = {"deck": "S", "deck_index": 0, "segment": {"src_start_s": 0.0, "src_end_s": 40.0, "src_start_bar": 0,
                                                     "src_end_bar": 10, "out_start_bar": 8}}
    assert fxcheck._source_excess(ctx, loc, 1500.0, 4000.0) == pytest.approx(40.0, abs=3.0)


def test_without_stems_a_downbeat_the_song_repeats_is_not_tail_spill(tmp_path):
    out = build(tmp_path / "s")
    for bar in (JOIN, JOIN + 4):
        _add_audio(out, bar, _burst(**CRASH))
    found, ms = _spills(out)
    assert next(x for x in ms if abs(x["end_s"] - JOIN * BAR) < 0.05)["post_downbeat_excess_db"] > 6.0
    assert not found


def test_without_stems_a_ring_over_all_the_songs_downbeats_is_caught_at_lower_confidence(tmp_path):
    out = build(tmp_path / "s")
    _add_audio(out, JOIN, _burst(1.0, 0.3, seed=21, gain=0.25))
    found, _ = _spills(out)
    assert [f.evidence["method"] for f in found] == ["song's loudest other downbeat"]
    assert found[0].confidence == 0.6


# --------------------------------------------------------------------------- monotony
def _cue_ctx(kinds):
    from types import SimpleNamespace
    names = [f"s{k}" for k in range(len(kinds))]
    return SimpleNamespace(notes=[], report={
        "events": [{"deck": n, "event": "enter", "output_s": 60.0 * k} for k, n in enumerate(names)],
        "tracks": [{"name": n, "djedit": {"joins": [{"kind": "intro->chorus_copy", "fill": {"kind": kind}},
                                                    {"kind": "chorus_copy->body", "fill": {"kind": "snare_roll"}}]}}
                   for n, kind in zip(names, kinds)]})


def test_monotony_counts_cue_fills():
    from djai.lean.ears import fxcheck
    f = fxcheck._monotony(_cue_ctx(["clap_roll+sweep", "clap_roll", "clap_roll+sweep", "clap_roll", "snare_roll"]))
    assert {x.evidence["effect"] for x in f} == {"cue fill"}
    run = next(x for x in f if "joins_in_a_row" in x.evidence)
    assert run.evidence["joins_in_a_row"] == 4 and run.time_s == 60.0     # the sweep is on the same roll
    assert any(x.evidence.get("share") == 0.8 and x.severity > 0.2 for x in f)


def test_varied_cue_fills_are_not_monotony_and_chorus_joins_do_not_count():
    from djai.lean.ears import fxcheck
    ctx = _cue_ctx(["clap_roll", "snare_roll", "tom_fill", "perc_fill"])
    assert fxcheck._monotony(ctx) == []
    assert "4 cues, 4 effect types" in ctx.notes[0]


# --------------------------------------------------------------------------- bridges
BR_A, BR_BARS, BR_B, BR_EXIT, BR_ENTRY = 16, 8, 16, 120.0, 150.0


def build_bridge_render(out, *, off_bar=None, riff_db=-2.0, kit_db=0.0, drop_db=0.0, silent_bar=None):
    """Song A, an 8-bar drive bridge (the planner's beat frames, the module's own kit), song B.
    ``off_bar``: that bridge bar's kit plays 8 % fast; ``drop_db``: B is that much off the bridge."""
    from djai.lean import bridge as BR
    bpb, spec = 4, BR.STYLES["drive"]
    voices = {v: BR._voice(v, "house", k, None, RATE) for k, v in enumerate(sorted(set(spec["head"]) | set(spec["ramp"]) | set(spec["tail"])))}
    gen = np.random.default_rng(3)
    tail_len = int(round(60.0 * bpb / BR_ENTRY * RATE))
    beats = BR._beat_frames(BR_EXIT, 1, 5, [tail_len, tail_len], BR_ENTRY, bpb, RATE)
    a_beats = np.round(np.arange(BR_A * bpb + 1) * 60.0 / BR_EXIT * RATE).astype(int)
    b_beats = np.round(np.arange(BR_B * bpb + 1) * 60.0 / BR_ENTRY * RATE).astype(int)
    a_len, br_len, b_len = int(a_beats[-1]), int(beats[-1]), int(b_beats[-1])
    t = np.arange(a_len + br_len + b_len) / RATE
    chord = sum(np.sin(2 * np.pi * f * t) for f in (220.0, 277.2, 329.6, 440.0))[:, None] * np.ones((1, 2))

    def part(bar_beats, n, sections, chord_at, r_db=-2.0):
        x = np.zeros((n, 2))
        for k, sec in enumerate(sections):
            bb = bar_beats[k * bpb:(k + 1) * bpb + 1].astype(float)
            if off_bar == k and sections is br_sections:
                bb = bb[0] + (bb - bb[0]) / 1.08
            BR._drums(x, sec, bb, voices, gen, bpb)
        y = x * 10 ** (kit_db / 20) if sections is br_sections else x
        if chord_at is not None:
            y[chord_at:] += BR._level_to(chord[:n - chord_at], x[chord_at:], r_db)
        return y
    br_sections = [spec["head"]] + [spec["ramp"]] * 5 + [spec["tail"]] * 2
    a = part(a_beats, a_len, [spec["head"]] * BR_A, 0)
    br = part(beats, br_len, br_sections, int(beats[6 * bpb]), riff_db)
    b = part(b_beats, b_len, [spec["head"]] * BR_B, 0) * 10 ** (drop_db / 20)
    if silent_bar is not None:
        br[beats[silent_bar * bpb]:beats[(silent_bar + 1) * bpb]] = 0.0
    mix = np.concatenate((a, br, b))
    mix *= 0.7 / np.abs(mix).max()
    scale = 0.7 / max(np.abs(np.concatenate((a, br, b))).max(), 1e-9)
    out.mkdir(parents=True, exist_ok=True)
    sf.write(str(out / "mix.wav"), mix.astype(np.float32), RATE, subtype="FLOAT")
    tracks = np.zeros((2, len(mix)), np.float32)
    tracks[0, :a_len] = a.mean(axis=1) * scale
    tracks[1, a_len + br_len:] = b.mean(axis=1) * scale
    np.save(out / "deck_tracks.npy", tracks)
    cut, hand = a_len / RATE, (a_len + br_len) / RATE
    plan_tempo = [round(60.0 * bpb * RATE / float(L), 3) for L in np.diff(beats[::bpb])]
    a_tempo = [BR_EXIT] * BR_A
    a_tempo[10] = BR_EXIT * 1.02                 # the song's own tempo change stays reported
    bounds = np.concatenate((a_beats[::bpb], a_len + beats[::bpb][1:], a_len + br_len + b_beats[::bpb][1:])) / RATE
    report = {
        "duration_s": len(mix) / RATE,
        "events": [
            {"deck": "A", "event": "enter", "output_s": 0.0, "global_bar": 0, "first_prepared_bar": 0},
            {"deck": "A", "event": "bridge", "output_s": cut, "to": "B"},
            {"deck": "A", "event": "exit_after_chorus2", "output_s": hand, "overlap_start_s": cut, "transition": "bridge"},
            {"deck": "B", "event": "enter", "output_s": hand, "global_bar": BR_A + BR_BARS, "first_prepared_bar": 4}],
        "master": {"ceiling_dbtp": -3.0, "limiter": {"max_gain_reduction_db": 0.4, "fraction_limited": 0.01}},
        "tempo_per_global_bar": a_tempo + plan_tempo + [BR_ENTRY] * BR_B,
        "tempo_ratio_per_global_bar": [1.0] * (BR_A + BR_BARS + BR_B),
        "bar_bounds_s": [float(x) for x in bounds],
        "bridges": [{"from": "A", "to": "B", "transition": "bridge", "cut_s": cut, "handover_s": hand,
                     "exit_bpm": BR_EXIT, "entry_bpm": BR_ENTRY, "bars": BR_BARS, "tempo": plan_tempo,
                     "bridge": {"style": "drive", "bars": BR_BARS, "sections": {"head": 1, "ramp": 5, "tail": 2},
                                "riff": {"outgoing": False, "low_end": False}}}],
        "tracks": [{"name": "A", "bpm": BR_EXIT}, {"name": "B", "bpm": BR_ENTRY}],
    }
    (out / "mix_report.json").write_text(json.dumps(report))
    return out


def _bridge_codes(out):
    from djai.lean.ears import bridgecheck
    from djai.lean.ears.common import MixContext
    ctx = MixContext(out)
    return bridgecheck.critique(ctx), ctx.bridge_measures[0]


def test_clean_bridge_is_judged_as_a_bridge(tmp_path):
    """Its ramp is no 'song's own tempo change', its seam no overlap, its bars no dead air;
    a real tempo change in a song is still reported."""
    rep = critique(build_bridge_render(tmp_path / "b"), write=False)
    assert not {k: v for k, v in rep["errors"].items() if not k.endswith("_trace")}
    assert rep["seams"][0]["overlap_bars"] == 0 and rep["seams"][0]["bridge_bars"] == BR_BARS
    changes = [f["evidence"]["bar"] for f in rep["findings"] if f["code"] == "song_tempo_change"]
    assert changes and all(b <= 11 for b in changes)
    assert not codes(rep) & {"dead_air", "level_hole", "flam", "tempo_change_in_overlap", "bridge_tempo_off",
                             "bridge_balance", "bridge_drop_level"}
    bars = rep["measures"]["bridge"][0]["bars"]
    assert len(bars) == BR_BARS
    assert all(b["measured_bpm"] is None or abs(b["off_pct"]) < 1.0 for b in bars)
    assert sum(b["measured_bpm"] is not None for b in bars) >= BR_BARS - 1


def test_generated_kit_is_reported_as_foreign(tmp_path):
    out = build_bridge_render(tmp_path / "b")
    rep = json.loads((out / "mix_report.json").read_text())
    rep["bridges"][0]["bridge"]["kit"] = "library"
    (out / "mix_report.json").write_text(json.dumps(rep))
    f, _ = _bridge_codes(out)
    assert [x.code for x in f if x.code == "bridge_foreign_kit"] == ["bridge_foreign_kit"]


def test_bridge_bar_off_the_plan_is_caught(tmp_path):
    f, m = _bridge_codes(build_bridge_render(tmp_path / "b", off_bar=3))
    bad = [x for x in f if x.code == "bridge_tempo_off"]
    assert bad and bad[0].evidence["worst_bar"]["bar"] == BR_A + 3
    assert bad[0].evidence["worst_bar"]["off_pct"] == pytest.approx(8.0, abs=2.0)


@pytest.mark.parametrize("kw,title", [({"riff_db": -14.0}, "Riff missing"), ({"kit_db": -34.0}, "Kit missing")])
def test_bridge_balance_says_when_riff_or_kit_is_gone(tmp_path, kw, title):
    f, _ = _bridge_codes(build_bridge_render(tmp_path / "b", **kw))
    assert any(x.code == "bridge_balance" and title in x.title for x in f)


@pytest.mark.parametrize("drop_db,word", [(-8.0, "deflates"), (12.0, "jumps out")])
def test_bridge_level_across_the_drop(tmp_path, drop_db, word):
    f, m = _bridge_codes(build_bridge_render(tmp_path / "b", drop_db=drop_db))
    assert any(x.code == "bridge_drop_level" and word in x.title for x in f)
    assert np.sign(m["drop_step_lu"]) == np.sign(drop_db)


def test_silence_inside_a_bridge_is_still_dead_air(tmp_path):
    rep = critique(build_bridge_render(tmp_path / "b", silent_bar=3), write=False)
    assert "dead_air" in codes(rep)


# --------------------------------------------------------------------------- DJ complaints, on the detector
# The set28c render behind calibration.json is lost: these keep its complaints caught where
# nothing else fires the real detector (fills inaudible, entries and "next chorus already in"
# are above; only the synthetic defect is established, not the thresholds on real music).
def _complaint(code):
    return {"version": 1, "report_min": 0.2, "block_min": 0.5, "sets": {"s": {"complaints": [
        {"id": code, "text": code, "codes": [code], "min_count": 1}]}}}


def _caught(findings, code):
    from djai.lean.ears.calibration import check
    return check({"findings": [f.to_dict() for f in findings]}, "s", _complaint(code))["results"][0]["caught"]


def test_complaint_next_song_kills_the_vibe_is_caught(tmp_path, monkeypatch):
    from djai.lean import energy
    from djai.lean.ears import loudness
    from djai.lean.ears.common import MixContext
    out = build(tmp_path / "m")
    for name, e in (("A", 0.8), ("B", 0.4)):
        (tmp_path / "w" / name).mkdir(parents=True)
        (tmp_path / "w" / name / "energy.json").write_text(json.dumps({"features": {"energy": e}}))
    monkeypatch.setattr(energy, "score_features", lambda f: {"energy": f["energy"]})
    assert _caught(loudness._energy_flow(MixContext(out, [tmp_path / "w"]), None), "energy_drop")


def test_complaint_incoming_hard_to_hear_is_caught(tmp_path):
    from djai.lean.ears import loudness
    from djai.lean.ears.common import MixContext
    out = build(tmp_path / "m")
    z = dict(np.load(out / "deck_envelopes.npz"))
    z["deck1_full_db"] = z["deck1_full_db"] - 20.0
    np.savez(out / "deck_envelopes.npz", **z)
    assert _caught(loudness.critique(MixContext(out)), "incoming_buried")


def test_complaint_next_song_already_sings_in_the_overlap_is_caught(tmp_path):
    from djai.lean.ears import phrasestart
    from djai.lean.ears.common import MixContext
    out = build(tmp_path / "m")
    rep = json.loads((out / "mix_report.json").read_text())
    rep["tracks"][1] = {"name": "B", "bpm": BPM, "cue_bar": 8}      # plain deck: song bar = prepared bar
    rep["events"][1]["output_s"] = (HANDOVER + 4) * BAR             # the overlap outlasts B's 8-bar intro
    (out / "mix_report.json").write_text(json.dumps(rep))
    _song_dir(tmp_path / "work", "B",
              [{"label": "verse", "index": 0, "start_bar": 8, "end_bar": 28}],
              [(9 * BAR, "singing far too early here"), (10 * BAR, "under the song still going"),
               (14 * BAR, "the verse goes on from here")])
    assert _caught(phrasestart.critique(MixContext(out, [tmp_path / "work"])), "incoming_vocal_in_overlap")
