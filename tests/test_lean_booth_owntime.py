"""A stretch with its own, drifting timing comes out of the booth with that timing."""
import numpy as np
import pytest
import soundfile as sf

from djai.lean.booth import engine, owntime
from djai.lean.booth import song as deck_song

RATE = 44100
CLICKS = [0.50, 1.00, 1.52, 2.07, 2.66, 3.31, 4.02, 4.80]        # seconds: a player slowing down


def _recording(tmp_path):
    x = np.zeros(8 * RATE)
    burst = 0.5 * np.sin(2 * np.pi * 200 * np.arange(1000) / RATE) * np.hanning(1000)
    for t in CLICKS:
        x[int(t * RATE):int(t * RATE) + 1000] = burst
    (tmp_path / "stems").mkdir()
    for name, part in (("drums", x), ("bass", 0 * x), ("vocals", 0 * x), ("other", 0 * x), ("instrumental", x), ("beat_bass", x)):
        sf.write(tmp_path / "stems" / f"{name}.wav", part, RATE)
    sf.write(tmp_path / "rec.wav", x, RATE)
    return tmp_path / "rec.wav", tmp_path / "stems"


def _onsets(x):
    loud = np.flatnonzero(np.abs(x) > 0.05)
    return loud[np.r_[True, np.diff(loud) > 5000]] if len(loud) else loud


def test_the_players_timing_survives_the_booth(tmp_path):
    folder = owntime.own_timing(*_recording(tmp_path), 0.25, 5.25, tmp_path, "intro", bpm=100.0)
    song = deck_song.load(folder)
    assert song.bars == 3 and (folder / "made.json").is_file()                # 5 s at 100 BPM: 2.1 bars, rounded up
    score = {"tempo": [[1, 100]], "bars": 4, "plays": [{"id": "A", "song": "intro", "from": 1, "at": 2, "bars": 3}]}
    audio = engine.render(score, {"intro": song}, limit=False).audio.mean(axis=1)
    found = _onsets(audio) / RATE - 2.4                                       # bar 2 starts 2.4 s in
    assert len(found) == len(CLICKS)
    assert np.abs(np.diff(found) - np.diff(CLICKS)).max() < 0.002            # every gap as the player left it
    assert abs(found[0] - (CLICKS[0] - 0.25)) < 0.005


def test_wrong_stretches_are_refused(tmp_path):
    rec, stems = _recording(tmp_path)
    owntime.own_timing(rec, stems, 0, 2, tmp_path, "a", bpm=100)
    for args in ((0, 2, "a"), (3, 2, "b"), (0, 20, "c")):
        with pytest.raises(ValueError):
            owntime.own_timing(rec, stems, args[0], args[1], tmp_path, args[2], bpm=100)
