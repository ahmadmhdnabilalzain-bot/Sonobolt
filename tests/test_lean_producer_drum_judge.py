"""The drums of a beat beside those of a measured human remix (DJAI-683): the measures themselves, on made signals."""
import numpy as np
import pytest

from djai.lean.producer import drum_judge as J

RATE = 44100


def sine(hz, level=0.5, seconds=2.0):
    x = level * np.sin(2 * np.pi * hz * np.arange(int(seconds * RATE)) / RATE)
    return np.stack((x, x), 1)


def test_a_part_is_measured_against_the_whole_passage():
    part, mix = sine(1008, 0.25), sine(1008, 0.25) + sine(63, 0.25)
    got = J.measure(part, mix, RATE)
    assert got["level_db"] == pytest.approx(-3.0, abs=0.1) and got["peak_over_rms_db"] == pytest.approx(3.0, abs=0.1)
    thirds = dict(zip(J.CENTRES, got["thirds_db"]))
    assert thirds[1008] == pytest.approx(-3.0, abs=0.2) and thirds[63] < -60
    assert max(got["side_db"].values()) < -60


def test_side_is_what_the_two_channels_do_not_share():
    wide = sine(3000)
    wide[:, 1] = -wide[:, 1]
    assert J.measure(wide, wide, RATE)["side_db"]["2k_8k"] > 60


def test_the_report_says_how_far_each_band_is_from_the_reference():
    ref = J.reference("drop")
    assert ref["level_db"] == -4.0 and len(ref["thirds_db"]) == len(J.CENTRES)
    said = J.report(ref, ref)
    assert "nobody has heard" in said.lower() and "0 of 26" in said


def test_out_writes_the_beat_it_measured(tmp_path, monkeypatch):
    """The whole command with a stand-in song and renderer: ``--out`` must leave the beat as a file."""
    import types

    import soundfile as sf

    from djai.lean.producer import material, render

    def played(score, song, bars=None):
        tracks = {t["name"]: sine(1008, 0.1, 1.0).astype(np.float32) for t in score["tracks"]}
        return types.SimpleNamespace(rate=RATE, mix=sum(tracks.values()), tracks=tracks)

    monkeypatch.setattr(material, "load", lambda folder: types.SimpleNamespace(tunes={"hook": None}))
    monkeypatch.setattr(render, "render", played)
    assert J.main([str(tmp_path), "--style", "house", "--out", str(tmp_path / "out")]) == 0
    wav, rate = sf.read(tmp_path / "out" / "beat_house.wav")
    assert rate == RATE and wav.shape == (RATE, 2)
