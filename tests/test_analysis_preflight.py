"""Source preflight on synthetic files in tmp_path; attack-latency bias measured on synthetic attacks."""
from __future__ import annotations

import shutil

import numpy as np
import pytest
import soundfile as sf
from timing_synth import SR, kick_train, noise_burst, place

from djai.lean.analysis import attack as A
from djai.lean.analysis import audit, preflight as PF

needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg missing")


def _music(sec, amp=0.2, fade=0.5):
    t = np.arange(int(sec * SR)) / SR
    x = amp * np.sin(2 * np.pi * 220 * t) * (1 + 0.3 * np.sin(2 * np.pi * 2 * t))
    n = int(fade * SR)
    if n:
        x[-n:] *= np.linspace(1, 0, n)
    return x


def _write(tmp_path, name, data, rate=SR):
    p = tmp_path / name
    sf.write(str(p), data, rate, subtype="FLOAT")
    return p


def test_threshold_is_shared_with_the_audit():
    assert PF.FLOOR_DBFS == audit.FLOOR_DBFS == -70.0


@needs_ffmpeg
def test_mono_dual_mono_anti_phase_and_silent_channel(tmp_path):
    m = _music(6)
    r = PF.preflight(_write(tmp_path, "mono.wav", m))
    assert r["mono_source"] and not r["dual_mono"] and not r["truncated"]
    r = PF.preflight(_write(tmp_path, "dual.wav", np.stack([m, m], axis=1)))
    assert r["dual_mono"] and not r["mono_source"] and not r["anti_phase"]
    r = PF.preflight(_write(tmp_path, "anti.wav", np.stack([m, -m], axis=1)))
    assert r["anti_phase"] and not r["dual_mono"]
    r = PF.preflight(_write(tmp_path, "silentch.wav", np.stack([m, np.zeros_like(m)], axis=1)))
    assert r["silent_channel"] and not r["dual_mono"]
    other = _music(6, amp=0.1)
    r = PF.preflight(_write(tmp_path, "st.wav", np.stack([m, other * np.roll(np.sign(other), 7)], axis=1)))
    assert not (r["dual_mono"] or r["anti_phase"] or r["silent_channel"] or r["mono_source"])


@needs_ffmpeg
def test_edge_silence_and_abrupt_end(tmp_path):
    body = _music(6)
    z = np.zeros(SR)
    r = PF.preflight(_write(tmp_path, "edges.wav", np.concatenate([z, body, z])))
    assert r["edge_silence"] and r["lead_s"] == pytest.approx(1.0, abs=0.1) and r["tail_s"] == pytest.approx(1.0, abs=0.1)
    assert not r["abrupt_end"]
    cut = _music(6, fade=0.0)
    assert PF.preflight(_write(tmp_path, "cut.wav", cut))["abrupt_end"]
    assert not PF.preflight(_write(tmp_path, "faded.wav", body))["abrupt_end"]


@needs_ffmpeg
def test_truncated_decode_is_flagged_by_short_duration_and_by_ffmpeg_errors(tmp_path):
    p = _write(tmp_path, "full.wav", _music(8))
    assert not PF.preflight(p)["truncated"]
    data = p.read_bytes()
    cut = tmp_path / "cut.wav"
    cut.write_bytes(data[:len(data) // 2])                    # header still promises 8 s
    r = PF.preflight(cut)
    assert r["truncated"] and (r["short_decode"] or r["ffmpeg_errors"])
    assert all("cut.wav" not in e and str(tmp_path) not in e for e in r["ffmpeg_errors"])
    junk = tmp_path / "junk.wav"
    junk.write_bytes(b"not audio at all" * 10)
    with pytest.raises(RuntimeError):
        PF.preflight(junk)


# ------------------------------------------------------------------------------------ attack latency bias
def test_attack_latency_bias_is_measured_and_not_consistent_so_not_corrected():
    """Measured on synthetic hits with known onset and several rise times (grid 4 ms early so the search finds it).
    Result: the error runs from about -1.3 ms (noise hit, 0.5 ms rise) to +2.5 ms (55 Hz kick, 10 ms rise): it grows
    with rise time (a slower ramp reaches 10 % later) and changes sign with the sound, so there is no single
    constant to subtract. The placement is therefore left uncorrected, with the measured range as the bound."""
    errs = {}
    for rise in (0.5, 1.0, 2.0, 3.0, 6.0, 10.0):
        x, ons = kick_train(attack_ms=rise)
        errs[("kick", rise)] = float(np.nanmedian(A.attack_times(x, SR, ons - 0.004) - ons)) * 1000
        y = np.zeros(SR * 20)
        ramp = np.minimum(np.arange(int(0.1 * SR)) / SR / (rise * 1e-3), 1)
        for o in ons:
            place(y, noise_burst(gain=0.5, decay_s=0.02, n_s=0.1) * ramp, o)
        errs[("noise", rise)] = float(np.nanmedian(A.attack_times(y, SR, ons - 0.004) - ons)) * 1000
    v = np.array(list(errs.values()))
    assert v.min() > -2.0 and v.max() < 3.0                       # bounded
    assert v.min() < 0 < v.max()                                  # sign changes: not a consistent bias
    assert errs[("kick", 10.0)] > errs[("kick", 0.5)] + 1.5       # and it depends on the rise time
