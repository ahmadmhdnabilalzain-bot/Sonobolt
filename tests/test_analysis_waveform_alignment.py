"""A kick's first drawn column sits on its beat line, to within one column, for the formats the pipeline decodes.

Synthetic kicks at exactly known times are written, encoded with FFmpeg, decoded with ``audio_io.load`` and exported
as the player gets them (column ``i`` drawn at ``i / cols_per_s``). "Drawn" means a peak of at least 16 of 255 (about
6 % of the lane height). It says nothing about how a real master's codec pre-echo looks."""
import shutil
import subprocess

import numpy as np
import pytest
import soundfile as sf

from djai.lean import audio_io
from djai.lean import waveform as W

RATE = audio_io.SAMPLE_RATE
VISIBLE = 16
NEEDS_FFMPEG = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
CODECS = {"flac": ("flac", []), "mp3": ("mp3", ["-c:a", "libmp3lame", "-b:a", "320k"]),
          "mp3_no_header": ("mp3", ["-c:a", "libmp3lame", "-b:a", "320k", "-write_xing", "0"]),
          "m4a": ("m4a", ["-c:a", "aac", "-b:a", "256k"])}
# libmp3lame at 44.1 kHz: 576 encoder + 529 decoder samples, kept in the decode when there is no gapless header
UNTRIMMED_DELAY_S = 1105 / 44100


def _kicks(rate: int, bpm: float, duration: float) -> tuple[np.ndarray, np.ndarray]:
    """(signal, beat times): a pitch-swept sine kick with a 0.5 ms attack on every beat."""
    t = np.arange(int(0.2 * rate)) / rate
    phase = 2 * np.pi * np.cumsum(45 + 120 * np.exp(-t / 0.02)) / rate
    kick = 0.8 * np.minimum(1, t / 0.0005) * np.exp(-t / 0.06) * np.sin(phase)
    kick[:int(0.002 * rate)] += 0.2 * np.random.default_rng(1).standard_normal(int(0.002 * rate))
    x = np.zeros(int(round(duration * rate)))
    at = np.round(np.arange(0.5, duration - 0.5, 60 / bpm) * rate).astype(int)
    for i in at:
        part = kick[:len(x) - i]
        x[i:i + len(part)] += part
    return x.astype(np.float32), at / rate


def _offsets(rec: dict, beats: np.ndarray) -> dict:
    """band -> (first drawn column - column of the beat) over all beats."""
    cps = rec["levels"]["detail"]["cols_per_s"]
    q = W.decode_level(rec, "detail")
    out = {}
    for i, band in enumerate(W.BANDS):
        found = []
        for t in beats:
            line = int(np.floor(t * cps))
            lit = np.flatnonzero(q[line - 12:line + 8, 2 * i + 1] >= VISIBLE)
            found.append(int(lit[0]) - 12 if len(lit) else 99)
        out[band] = found
    return out


def _assert_on_the_line(rec: dict, beats: np.ndarray) -> None:
    for band, found in _offsets(rec, beats).items():
        assert max(abs(v) for v in found) <= 1, (band, found)


@pytest.mark.parametrize("rate,bpm,duration", [(44100, 128.0, 8.0037), (48000, 90.0, 9.4567), (44100, 174.0, 7.111)])
def test_wav_kick_is_drawn_on_its_beat(tmp_path, rate, bpm, duration):
    if rate != RATE and shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not installed")
    x, beats = _kicks(rate, bpm, duration)
    path = tmp_path / "k.wav"
    sf.write(path, x, rate, subtype="FLOAT")
    y = audio_io.load(path).mean(axis=1)
    _assert_on_the_line(W.to_json(W.compute_waveform(y, RATE)), beats)


@NEEDS_FFMPEG
@pytest.mark.parametrize("codec", CODECS)
def test_encoded_kick_is_drawn_on_its_beat(tmp_path, codec):
    ext, args = CODECS[codec]
    x, beats = _kicks(RATE, 128.0, 8.0037)
    wav, out = tmp_path / "k.wav", tmp_path / f"k_{codec}.{ext}"
    sf.write(wav, x, RATE, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), *args, str(out)], check=True)
    y = audio_io.load(out).mean(axis=1)
    if codec == "mp3_no_header":
        beats = beats + UNTRIMMED_DELAY_S      # the delay stays in the decode, which is also what the grid sees
    if codec == "m4a":
        beats = beats[2:]     # the AAC encoder's start-up pre-echo is in the decoded samples of the first two kicks
    _assert_on_the_line(W.to_json(W.compute_waveform(y, RATE)), beats)


def test_no_drift_over_ten_minutes():
    x, beats = _kicks(22050, 127.3, 600.0123)
    rec = W.to_json(W.compute_waveform(x, 22050))
    _assert_on_the_line(rec, np.concatenate([beats[:8], beats[-8:]]))
    n, cps = rec["levels"]["detail"]["columns"], rec["levels"]["detail"]["cols_per_s"]
    assert abs(n / cps - len(x) / 22050) < 1e-3        # the last column is drawn where the file ends
