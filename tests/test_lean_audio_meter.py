"""FFmpeg meters in audio_io: a meter that fails must never read as a quiet file."""

import numpy as np
import pytest
import soundfile as sf

from djai.lean import audio_io


def _tone(path, peak):
    t = np.arange(44100 * 3) / 44100
    sf.write(path, np.stack([peak * np.sin(2 * np.pi * 220 * t)] * 2, 1), 44100, subtype="FLOAT")
    return path


def test_peak_and_loudness_of_a_known_tone(tmp_path):
    path = _tone(tmp_path / "a.wav", 0.5)
    assert audio_io.true_peak_dbtp(path) == pytest.approx(-6.0, abs=0.2)
    assert audio_io.integrated_lufs(path) == pytest.approx(-6.0 - 0.7, abs=1.0)


@pytest.mark.parametrize("meter", [audio_io.true_peak_dbtp, audio_io.integrated_lufs])
def test_a_failed_meter_raises_instead_of_passing(tmp_path, meter):
    broken = tmp_path / "b.wav"
    broken.write_bytes(b"not audio")
    with pytest.raises(RuntimeError):
        meter(broken)


def test_the_filter_option_works_on_old_ffmpeg(monkeypatch, tmp_path):
    seen = []
    real = audio_io.subprocess.run
    monkeypatch.setattr(audio_io.subprocess, "run", lambda cmd, **k: (seen.append(" ".join(cmd)), real(cmd, **k))[1])
    audio_io.true_peak_dbtp(_tone(tmp_path / "a.wav", 0.5))
    assert "framelog=quiet" not in seen[0]
