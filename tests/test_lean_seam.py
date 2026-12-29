"""Seam and loop faults of the intro: a hit ahead of its line is not cut off, a moved drum bar leaves no silence."""

import numpy as np

from djai.lean import beat_layer, groove_loop
from djai.lean.groove_types import STEMS, Song
from djai.lean.seam import early_hit

RATE, BPM = 44100, 120.0
BAR, BEAT = 88200, 22050


def _hit(amp: float = 0.6) -> np.ndarray:
    t = np.arange(int(0.12 * RATE)) / RATE
    return (amp * np.exp(-t * 30) * np.cos(2 * np.pi * 70 * t)).astype(np.float32)[:, None].repeat(2, axis=1)


def _song(early_s: float, bars: int = 12) -> Song:
    """A kick on every beat, the downbeat of bar 4 played ``early_s`` ahead of its line."""
    drums = np.zeros((bars * BAR, 2), np.float32)
    for k in range(4 * bars):
        at = k * BEAT - (int(early_s * RATE) if k == 16 else 0)
        piece = _hit()[: len(drums) - at]
        drums[at : at + len(piece)] += piece
    stems = {s: drums if s == "drums" else np.zeros_like(drums) for s in STEMS}
    return Song(drums.copy(), stems, BPM, 0, bars, RATE)


def test_a_downbeat_played_ahead_of_its_line_survives_a_loop_seam():
    song = _song(0.033)
    out = groove_loop.render_loop(song.mix, song, 4, 4, 8)
    ahead = int(0.033 * RATE)
    assert abs(early_hit(song.stems["drums"], RATE, song.at(4)) - ahead) < 50
    np.testing.assert_allclose(out[4 * BAR - ahead : 4 * BAR], song.mix[song.at(4) - ahead : song.at(4)], atol=1e-6)


def test_a_hit_on_the_line_leaves_the_cut_where_it_was():
    song = _song(0.0)
    assert early_hit(song.stems["drums"], RATE, song.at(4)) == 0


def test_borrowed_bars_moved_in_time_leave_no_silence_and_move_their_hits():
    drums = np.random.default_rng(1).normal(0, 0.1, (8 * BAR, 2)).astype(np.float32)
    stems = {s: drums if s == "drums" else np.zeros_like(drums) for s in STEMS}
    song = Song(drums.copy(), stems, BPM, 0, 8, RATE)
    shift, n = int(0.033 * RATE), int(beat_layer.JOIN_S * RATE)
    for move in (shift, -shift):
        layer = beat_layer._borrow(song, [4], [2], move)
        np.testing.assert_allclose(layer[n:-n], drums[song.at(2) - move : song.at(3) - move - n], atol=1e-6)
