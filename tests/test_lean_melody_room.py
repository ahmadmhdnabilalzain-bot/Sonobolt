"""Room for the outgoing song in an intro (DJAI-505)."""

import numpy as np

from djai.lean import melody_room as mr
from djai.lean.groove_types import Groove, Song

RATE, BPM, BARS = 44100, 120.0, 8


def _made(melody_level):
    n = int(BARS * 2 * RATE)
    t = np.arange(n) / RATE
    rng = np.random.default_rng(1)
    drums = rng.normal(0, 0.3, n) * np.exp(-(t % 0.5) / 0.03)
    bass = 0.1 * np.sin(2 * np.pi * 80 * t)
    melody = melody_level * sum(np.sin(2 * np.pi * f * t) for f in mr.BANDS_HZ)
    layers = {k: np.stack((x, x), 1).astype(np.float32) for k, x in
              {"drums": drums, "bass": bass, "other": melody}.items()}
    audio = sum(layers.values())
    groove = Groove(audio=audio, n_bars=BARS, entry_bar=0, source="stems", window_bar=0, window_bars=8, layers=layers)
    return groove, Song(mix=audio, stems={}, bpm=BPM, beat0=0, bars=BARS, rate=RATE)


def test_a_full_melody_is_thinned_but_never_removed_and_nothing_else_changes():
    groove, song = _made(0.05)
    out, report = mr.make_room(groove, song)
    assert mr.between_hits(groove.audio, RATE)[0] > mr.MIDDLE_ROOM_DB
    assert report["after_db"] < report["middle_db"] - 1
    assert all(-mr.MAX_CUT_DB <= g <= 0 for g in report["cuts_db"].values())
    assert out.layers["drums"] is groove.layers["drums"] and out.layers["bass"] is groove.layers["bass"]
    assert np.allclose(sum(out.layers.values()), out.audio, atol=1e-4)


def test_the_full_melody_is_back_at_the_switch():
    groove, song = _made(0.05)
    out, _ = mr.make_room(groove, song)
    assert np.abs(out.audio[-200:] - groove.audio[-200:]).max() < 1e-3


def test_an_intro_that_leaves_room_is_left_alone():
    groove, song = _made(0.0005)
    out, report = mr.make_room(groove, song)
    assert out is groove and report["cuts_db"] is None


def test_an_intro_without_a_melody_layer_is_left_alone():
    groove, song = _made(0.05)
    del groove.layers["other"]
    assert mr.make_room(groove, song)[0] is groove


def test_the_equaliser_only_moves_its_own_band():
    t = np.arange(RATE) / RATE
    gains = np.zeros(len(mr.BANDS_HZ))
    gains[6] = -9.0                                             # 1 kHz
    for hz, wanted in ((1000, -9.0), (100, 0.0), (8000, 0.0)):
        x = np.stack([np.sin(2 * np.pi * hz * t)] * 2, 1)
        y = mr.equalise(x, RATE, gains)
        mid = slice(RATE // 4, 3 * RATE // 4)
        assert abs(20 * np.log10(y[mid].std() / x[mid].std()) - wanted) < 0.3
