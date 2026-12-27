"""The booth's upgrades from the comparison with another DJ program (DJAI-560): one test a change, each fails without it.

Synthetic songs: these show what is written is played, not how any of it sounds.
"""
from __future__ import annotations


import numpy as np
import pytest

pytest.importorskip("librosa")
sf = pytest.importorskip("soundfile")

from djai.lean.booth import engine, run  # noqa: E402
from test_lean_booth_controls import (MS, RATE, _burst, _kick, _noise, _render, _score,  # noqa: E402
                                      _tones)


@pytest.fixture(scope="module")
def songs():
    return {"01": _tones(), "02": _noise(), "03": _burst(), "kick": _kick()}


def _lag(got, want, reach=600):
    """Frames ``got`` is late against ``want`` (negative: early), by the best match."""
    a, b = got - got.mean(), want - want.mean()
    scores = [float(a[reach:-reach] @ np.roll(b, k)[reach:-reach]) for k in range(-reach, reach + 1)]
    return int(np.argmax(scores)) - reach


# --------------------------------------------------------------------------- 1: reverse on its place
@pytest.mark.parametrize("bpm", [120, 126])
def test_a_reversed_pass_sounds_where_it_is_written_not_early(songs, bpm):
    score = _score("02", bars=2, tempo=((1, bpm),), **{"from": 3, "reverse": True})
    out = _render(score, songs)[:, 0]
    song = songs["02"]
    backwards = song.read("mix", int(song.at(3)), int(song.at(5)))[::-1, 0]
    if bpm != 120:          # the drums run faster as on a record, so the whole pass is the same frames, resampled
        backwards = np.interp(np.linspace(0, len(backwards) - 1, len(out)), np.arange(len(backwards)), backwards)
    n = min(len(out), len(backwards)) - int(20 * MS)
    assert abs(_lag(out[int(10 * MS):n], backwards[int(10 * MS):n])) <= 3, _lag(out[int(10 * MS):n], backwards[int(10 * MS):n])


# --------------------------------------------------------------------------- 2: MP3 320 and 24-bit WAV
def test_the_run_writes_a_24_bit_wav_and_a_320_mp3_whose_peak_stays_under_the_ceiling(tmp_path):
    rng = np.random.default_rng(5)
    loud = np.clip(rng.standard_normal((4 * RATE, 2)) * 0.6, -0.89, 0.89).astype(np.float32)     # the worst case for MP3
    check = run.write_audio(loud, RATE, tmp_path)
    info = sf.info(str(tmp_path / "mix.wav"))
    assert info.subtype == "PCM_24" and info.frames == len(loud)
    seconds = sf.info(str(tmp_path / "mix.mp3")).duration
    assert (tmp_path / "mix.mp3").stat().st_size * 8 / seconds == pytest.approx(320_000, rel=0.05)
    assert check.passed and check.value <= engine.CEILING_DBTP and "turned down" in check.why
    assert not list(tmp_path.glob("mp3_*"))
