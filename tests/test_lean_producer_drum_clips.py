"""The clips a listener judges the kits by (DJAI-683): one beat a style, and each against the reference both ways round, at
one loudness. A stand-in song and renderer: what is tested is what is written."""
import json
import types

import numpy as np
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
        return types.SimpleNamespace(rate=RATE, mix=_tone(0.5 if "club" in score["style"] else 0.05), tracks={})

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
    monkeypatch.setattr(render, "render", lambda score, song, bars=None: types.SimpleNamespace(rate=RATE, mix=_tone(0.2), tracks={}))
    assert D.main([str(tmp_path), "--out", str(tmp_path / "c"), "--styles", "afro_house"]) == 0
    listed = json.loads((tmp_path / "c" / "clips.json").read_text())
    assert listed["pairs"] == [] and (tmp_path / "c" / "afro_house.wav").exists() and "--reference" in listed["missing"]
