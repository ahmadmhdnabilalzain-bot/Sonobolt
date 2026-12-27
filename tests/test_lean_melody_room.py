"""Room for the outgoing song in an intro (DJAI-505)."""

import numpy as np
import pytest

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


def test_the_default_is_the_owners_strength_and_nothing_else():
    """The audio of a default build is pinned to the formula of DJAI-505 and 506, sample for sample (DJAI-533)."""
    groove, song = _made(0.05)
    melody = groove.layers["other"]
    cuts = np.zeros(len(mr.BANDS_HZ))
    for _ in range(mr.STEPS):
        over = mr.between_hits(groove.audio + (mr.equalise(melody, RATE, cuts) - melody), RATE)[1] - np.array(mr.ROOM_DB)
        cuts = np.clip(cuts - 0.8 * over, -9.0, 0.0)
    back = np.ones(len(melody))
    bar = int(round(song.bar))
    back[-bar:] = 0.5 * (1 + np.cos(np.linspace(0.0, np.pi, bar)))
    change = ((mr.equalise(melody, RATE, cuts * 0.6) - melody) * back[:, None]).astype(np.float32)
    out, _ = mr.make_room(groove, song)
    assert np.array_equal(out.audio, groove.audio + change) and np.array_equal(out.layers["other"], melody + change)


def test_one_song_can_be_thinned_more_or_less_and_never_past_the_cap():
    groove, song = _made(0.05)
    usual = mr.make_room(groove, song)[1]
    less, more = (mr.make_room(groove, song, amount=a)[1] for a in (0.3, mr.MAX_AMOUNT))
    assert more["after_db"] < usual["after_db"] < less["after_db"]
    assert more["melody_db"] < usual["melody_db"] < less["melody_db"] < 0
    assert all(-mr.MAX_CUT_DB <= g <= 0 for g in more["cuts_db"].values())
    assert usual["more"] is True and usual["over_db"]
    out, report = mr.make_room(groove, song, amount=0.0)
    assert out is groove and report["cuts_db"] is None and report["after_db"] == report["middle_db"]


def test_single_bands_can_be_set_by_name():
    groove, song = _made(0.05)
    usual = mr.make_room(groove, song)[1]["cuts_db"]
    out, report = mr.make_room(groove, song, bands={1000: -9.0})
    assert report["cuts_db"] == {**usual, "1000": -9.0}
    assert np.abs(out.audio[-200:] - groove.audio[-200:]).max() < 1e-3       # full again by the entry
    alone = mr.make_room(groove, song, amount=0.0, bands={"1000": -4.0})[1]["cuts_db"]
    assert alone["1000"] == -4.0 and sum(v < 0 for v in alone.values()) == 1


def test_an_intro_under_the_references_is_thinned_only_when_asked_by_name():
    groove, song = _made(0.0005)
    out, report = mr.make_room(groove, song)
    assert out is groove and report["after_db"] == report["middle_db"] <= mr.MIDDLE_ROOM_DB
    out, report = mr.make_room(groove, song, bands={1000: -3.0})
    assert out is not groove and report["cuts_db"]["1000"] == -3.0


@pytest.mark.parametrize("asked", [{"amount": -0.1}, {"amount": 2.0}, {"bands": {1000: -12.0}}, {"bands": {1000: 2.0}},
                                   {"bands": {999: -3.0}}])
def test_no_cut_outside_the_cap(asked):
    groove, song = _made(0.05)
    with pytest.raises(ValueError):
        mr.make_room(groove, song, **asked)


def test_the_equaliser_only_moves_its_own_band():
    t = np.arange(RATE) / RATE
    gains = np.zeros(len(mr.BANDS_HZ))
    gains[6] = -9.0                                             # 1 kHz
    for hz, wanted in ((1000, -9.0), (100, 0.0), (8000, 0.0)):
        x = np.stack([np.sin(2 * np.pi * hz * t)] * 2, 1)
        y = mr.equalise(x, RATE, gains)
        mid = slice(RATE // 4, 3 * RATE // 4)
        assert abs(20 * np.log10(y[mid].std() / x[mid].std()) - wanted) < 0.3
