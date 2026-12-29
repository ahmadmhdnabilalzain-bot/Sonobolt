"""A customer's build and the DJ's deck read the splitter's played files the same way (DJAI-538)."""
from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from djai.lean import SAMPLE_RATE as R
from djai.lean import bar_mend, groove_build, played_cuts


def folder(tmp_path):
    t = np.arange(R * 4) / R
    tone = (0.2 * np.sin(2 * np.pi * 110 * t))[:, None].repeat(2, axis=1).astype(np.float32)
    stems = tmp_path / "split"
    (stems / "measuring").mkdir(parents=True)
    for name in ("drums", "bass", "vocals", "melody"):
        sf.write(stems / f"{name}.wav", tone / 4, R, subtype="FLOAT")
        sf.write(stems / "measuring" / f"{name}.wav", tone / 4, R, subtype="FLOAT")
    for name in played_cuts.NAMES:
        sf.write(stems / f"{name}.wav", tone * 3 / 4, R, subtype="FLOAT")
    sf.write(tmp_path / "song.wav", tone, R, subtype="FLOAT")
    return tmp_path / "song.wav", stems


def test_the_cuts_are_found_beside_the_measuring_folder_too(tmp_path):
    _, stems = folder(tmp_path)
    mix = np.zeros((R * 4, 2), np.float32)
    assert set(played_cuts.read(stems / "measuring", mix, mix)) == set(played_cuts.NAMES)
    (stems / "beat_bass.wav").unlink()
    assert played_cuts.read(stems, mix, mix) is None


def test_the_customers_build_hands_the_cuts_to_the_grid(tmp_path, monkeypatch):
    song, stems = folder(tmp_path)
    given = {}

    def remake_mended(mix, read, times, downs, rate, **kwargs):
        given.update(kwargs)
        raise ValueError("stopped here")

    monkeypatch.setattr(bar_mend, "remake_mended", remake_mended)
    beats = np.arange(0, 4, 0.5)
    groove_build.build_song(song, stems, tmp_path / "out", beats=(beats, beats[::4]), sections=False, listen=False)
    assert set(given.get("extra") or {}) == set(played_cuts.NAMES)


def test_the_inputs_of_a_build_are_told_by_their_digests(tmp_path):
    song, stems = folder(tmp_path)
    whole = played_cuts.digests(song, stems)
    assert {"recording", "instrumental.wav", "beat_bass.wav", "drums.wav"} <= set(whole) and len(whole["recording"]) == 16
    (stems / "beat_bass.wav").unlink()
    assert "beat_bass.wav" not in played_cuts.digests(song, stems)


@pytest.mark.parametrize("spoil, why", [
    (lambda s: (s / "beat_bass.wav").unlink(), "beat_bass not among the stems"),
    (lambda s: (s / "instrumental.wav").unlink(), "instrumental not among the stems"),
    (lambda s: sf.write(s / "drums.wav", np.zeros((0, 2), np.float32), R), "drums is empty"),
    (lambda s: sf.write(s / "bass.wav", np.zeros((R, 2), np.float32), R), "bass is 1.0 s long, the song 4.0 s")])
def test_a_build_with_a_missing_empty_or_short_file_stops_and_says_why(tmp_path, spoil, why):
    song, stems = folder(tmp_path)
    spoil(stems)
    beats = np.arange(0, 4, 0.5)
    rep = groove_build.build_song(song, stems, tmp_path / "out", beats=(beats, beats[::4]), sections=False, listen=False)
    assert rep["reason"] == f"incomplete_stems: {why}" and not list((tmp_path / "out").glob("*.mp3"))


def test_a_caller_with_four_parts_says_so_and_is_told_the_grid_is_not_final(tmp_path, monkeypatch):
    song, stems = folder(tmp_path)
    for name in played_cuts.NAMES:
        (stems / f"{name}.wav").unlink()
    monkeypatch.setattr(bar_mend, "remake_mended", lambda *a, **k: (_ for _ in ()).throw(ValueError("stopped here")))
    beats = np.arange(0, 4, 0.5)
    rep = groove_build.build_song(song, stems, tmp_path / "out", beats=(beats, beats[::4]), sections=False, listen=False,
                                  four_parts=True)
    assert "built without the played files: grid not final" in rep["warnings"]
