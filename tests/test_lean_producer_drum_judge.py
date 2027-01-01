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


def beat_of(kick=0.8, clap=0.08, mid=0.0, bpm=128, bars=2):
    """A low thump on every beat, a burst at 2 kHz on two and four, and a held tone at 200 Hz."""
    beat = int(60 / bpm * RATE)
    x = np.zeros(beat * 4 * bars)
    t_ = np.arange(int(0.08 * RATE)) / RATE
    soft = np.minimum(1.0, np.minimum(t_, t_[::-1]) / 0.012)          # faded in and out: no click of its own above 1 kHz
    for i in range(4 * bars):
        x[i * beat: i * beat + len(t_)] += kick * soft * np.sin(2 * np.pi * 60 * t_)
        if i % 2:
            x[i * beat: i * beat + len(t_)] += clap * soft * np.sin(2 * np.pi * 2000 * t_)
    x += mid * np.sin(2 * np.pi * 200 * np.arange(len(x)) / RATE)
    return np.stack((x, x), 1)


def test_the_backbeat_is_weighed_against_the_kicks_low_peak():
    assert J.backbeat(beat_of(kick=0.8, clap=0.08), RATE, 128) == pytest.approx(-20, abs=1.5)
    assert J.backbeat(beat_of(kick=0.4, clap=0.4), RATE, 128) == pytest.approx(0, abs=1.5)


def test_body_is_the_share_between_125_and_315_hz():
    assert J.body_db(beat_of(mid=0.0), RATE) < -20
    assert J.body_db(beat_of(kick=0.0, clap=0.0, mid=0.3), RATE) == pytest.approx(0, abs=0.5)


def test_the_printed_numbers_name_all_three():
    ref = J.reference("drop")
    said = J.numbers(beat_of(), RATE, 128)
    assert "peak over average" in said and "125 to 315 Hz" in said and "backbeat against kick" in said and ref["level_db"] == -4.0
    assert "315 to 630 Hz" in said and "6.3 to 8 kHz" in said


def test_the_beats_score_clips_and_limits_nothing_of_its_own():
    """The devices builder measured the drum bus clip of 3 dB taking 3 dB of attack from kick and clap: depth is set by
    the mix's own rules, not written into a beat."""
    said = J.beat("club")
    devices = [d for bus in said["buses"].values() for d in bus["strip"]] + [d for t in said["tracks"] for d in t.get("strip") or []]
    assert not [d for d in devices if d["kind"] in ("clip", "limiter", "limit")]
