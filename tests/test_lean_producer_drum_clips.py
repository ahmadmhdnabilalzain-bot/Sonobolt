"""The clips a listener judges the kits by (DJAI-683): one beat a style, and each against the reference both ways round, at
one loudness. A stand-in song and renderer: what is tested is what is written."""
import json
import types

import numpy as np
import pytest
import soundfile as sf

from djai.lean.producer import drum_clips as D
from djai.lean.producer import material, render

RATE = 44100


def _tone(level, seconds=4.0, hz=220):
    x = level * np.sin(2 * np.pi * hz * np.arange(int(seconds * RATE)) / RATE)
    return np.stack((x, x), 1).astype(np.float32)


def test_each_kit_is_set_against_the_reference_in_both_orders_at_one_loudness(tmp_path, monkeypatch):
    asked = []

    def played(score, song, bars=None):
        asked.append(score)
        return types.SimpleNamespace(rate=RATE, mix=None, tracks={"kick": _tone(0.5 if "club" in score["style"] else 0.05)})

    monkeypatch.setattr(material, "load", lambda folder: types.SimpleNamespace(key="G minor", chords=[]))
    monkeypatch.setattr(render, "render", played)
    sf.write(tmp_path / "ref.wav", _tone(0.9, 6.0), RATE)
    out = tmp_path / "clips"
    assert D.main([str(tmp_path), "--out", str(out), "--styles", "club,house", "--reference", str(tmp_path / "ref.wav")]) == 0

    listed = json.loads((out / "clips.json").read_text())
    assert [(p["first"], p["second"]) for p in listed["pairs"]] == [
        ("club.wav", "reference.wav"), ("reference.wav", "club.wav"), ("house.wav", "reference.wav"), ("reference.wav", "house.wav")]
    assert "own words" in listed["ask"] and "mark" in listed["ask"]
    loud = [np.sqrt(np.mean(sf.read(out / f)[0] ** 2)) for f in ("club.wav", "house.wav", "reference.wav")]
    assert max(loud) / min(loud) < 1.03
    assert len(sf.read(out / "reference.wav")[0]) == int(round(8 * 240 / 128 * RATE)) or len(sf.read(out / "reference.wav")[0]) == 6 * RATE

    names = [t["name"] for t in asked[0]["tracks"]]
    assert "bass" in names and "kick" in names
    kick = next(t for t in asked[0]["tracks"] if t["name"] == "kick")
    assert kick["values"]["tune"] == 58.27                                    # the song's key, as kick_choice tunes it


def test_without_a_reference_the_beats_are_written_and_the_list_says_what_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(material, "load", lambda folder: types.SimpleNamespace(key="A minor", chords=[]))
    monkeypatch.setattr(render, "render", lambda score, song, bars=None: types.SimpleNamespace(rate=RATE, mix=None, tracks={"kick": _tone(0.2)}))
    assert D.main([str(tmp_path), "--out", str(tmp_path / "c"), "--styles", "afro_house"]) == 0
    listed = json.loads((tmp_path / "c" / "clips.json").read_text())
    assert listed["pairs"] == [] and (tmp_path / "c" / "afro_house.wav").exists() and "--reference" in listed["missing"]


def test_the_clip_is_the_tracks_as_they_are_with_no_master_on_it(tmp_path, monkeypatch):
    """The listener judges the kit: the bus, the clipper and the limiter would take the snap off before anyone heard it."""
    def played(score, song, bars=None):
        tracks = {t["name"]: _tone(0.05 * (i + 1), 1.0, 100 * (i + 1)) for i, t in enumerate(score["tracks"])}
        return types.SimpleNamespace(rate=RATE, mix=_tone(0.9, 1.0, 5000), tracks=tracks)

    monkeypatch.setattr(material, "load", lambda folder: types.SimpleNamespace(key="A minor", chords=[]))
    monkeypatch.setattr(render, "render", played)
    assert D.main([str(tmp_path), "--out", str(tmp_path / "c"), "--styles", "club"]) == 0
    x = sf.read(tmp_path / "c" / "club.wav")[0][:, 0]
    spec = np.abs(np.fft.rfft(x))
    hz = np.fft.rfftfreq(len(x), 1 / RATE)
    assert spec[np.argmin(np.abs(hz - 5000))] < 0.01 * spec.max() and spec[np.argmin(np.abs(hz - 100))] > 0.1 * spec.max()


def test_the_bars_taken_from_the_reference_are_ones_without_a_break():
    beat = int(60 / 128 * RATE)
    x = np.zeros((beat * 4 * 12, 2), np.float32)
    t_ = np.arange(int(0.1 * RATE)) / RATE
    for i in range(48):
        if not 8 <= i < 20:                                   # bars 3 to 5 are a break
            x[i * beat: i * beat + len(t_)] += (0.8 * np.sin(2 * np.pi * 60 * t_))[:, None]
    assert D.steady(x, RATE, 128, 6) == pytest.approx(5 * 4 * beat, abs=50)
