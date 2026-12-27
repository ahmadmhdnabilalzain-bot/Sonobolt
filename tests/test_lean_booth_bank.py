"""Sample banks and the drum machine as song folders (DJAI-576): the booth plays them as it plays songs."""
import json

import numpy as np
import pytest
import soundfile as sf

from djai.lean.booth import bank, drummachine, engine, library, sections
from djai.lean.booth import song as deck_song

RATE = 44100
BAR = 2 * RATE          # 120 BPM


def _render(tmp_path, score, *names):
    songs = {n: deck_song.load(tmp_path / n) for n in names}
    return engine.render(score, songs, limit=False).audio[:, 0], songs


def test_every_sound_of_a_bank_starts_on_its_bar_and_is_named(tmp_path):
    ramp = 0.3 * np.sin(2 * np.pi * 300 * np.arange(int(2.5 * RATE)) / RATE)
    sf.write(tmp_path / "long.wav", ramp, RATE)
    sf.write(tmp_path / "نجمة.wav", ramp[:4000], RATE)
    bank.main([str(tmp_path / "songs"), "s1", str(tmp_path / "long.wav"), str(tmp_path / "نجمة.wav")])
    found = sections.read(tmp_path / "songs" / "s1")["sections"]
    assert [(s["start_bar"], s["end_bar"]) for s in found] == [(0, 2), (2, 3)]        # 2.5 s takes two bars
    assert "3.1 | نجمة" in sections.text(tmp_path / "songs" / "s1")
    row = library.rows(tmp_path / "songs")[0]
    assert row["title"] == "sample bank s1: long, نجمة" and row["camelot"] is None


def test_the_made_sounds_can_be_scratched_and_hit(tmp_path):
    bank.bank(tmp_path, "s1", bank.made_sounds())
    score = {"bars": 4, "tempo": [[1, 120]], "plays": [],
             "shots": [{"song": "s1", "part": "voice", "from": 1, "beats": 1, "at": [1.0]}],
             "scratches": [{"at": 3, "song": "s1", "part": "voice", "cue_bar": 1, "spec": {"pattern": "chirp", "beats": 4}}]}
    audio, _ = _render(tmp_path, score, "s1")
    assert np.abs(audio[:RATE // 4]).max() > 0.05 and np.abs(audio[2 * BAR:3 * BAR]).max() > 0.05
    assert np.abs(audio[BAR:2 * BAR - 100]).max() < 1e-4


def test_the_drums_fall_on_their_steps_and_swing_moves_the_second_of_a_pair(tmp_path):
    only = {"kick": "x.......x......."}
    x = drummachine.render(only, 120, 2)[:, 0]
    assert len(x) == 2 * BAR
    for step in (0, 8, 16, 24):
        at = step * BAR // 16
        assert np.abs(x[at:at + 2000]).max() > 0.3 and (at == 0 or np.abs(x[at - 500:at]).max() < 1e-9)
    swung = drummachine.render({"hat": ".x.............."}, 120, 1, swing=0.66)[:, 0]
    first = np.flatnonzero(np.abs(swung) > 0.01)[0]
    assert first == pytest.approx(BAR / 16 * 1.32, abs=60)


def test_a_drum_folder_plays_in_time_under_a_mix(tmp_path):
    drummachine.make(tmp_path, "d1", 120, "house", bars=4)
    score = {"bars": 4, "tempo": [[1, 120]], "plays": [{"id": "d", "song": "d1", "from": 1, "at": 1, "bars": 4}]}
    audio, songs = _render(tmp_path, score, "d1")
    source = songs["d1"].read("drums", 0, len(audio))[:, 0]
    assert songs["d1"].trim_db == 0 and np.allclose(audio[1000:BAR], source[1000:BAR], atol=2e-3)
    rms = 10 * np.log10(np.mean(audio[np.abs(audio) > 0.02 * np.abs(audio).max()] ** 2))
    assert -24 < rms < -17 and np.abs(audio).max() <= 10 ** (-3 / 20) + 1e-3          # as a song's drums, not a whole song
    assert json.loads((tmp_path / "d1" / "sheet.json").read_text())["steps"]["drums"][0] > 0


@pytest.mark.parametrize("call,words", [
    (lambda p: drummachine.make(p, "d", 120, "polka"), "style is one of"),
    (lambda p: drummachine.render({"kick": "x..."}, 120, 1), "16 steps"),
    (lambda p: drummachine.render({"gong": "x" * 16}, 120, 1), "lanes of"),
    (lambda p: bank.bank(p, "s", []), "at least one"),
])
def test_what_cannot_be_made_is_refused_in_words(tmp_path, call, words):
    with pytest.raises(ValueError, match=words):
        call(tmp_path)


def test_a_songs_folder_is_never_written_over(tmp_path):
    folder = tmp_path / "07"
    folder.mkdir()
    (folder / "song.json").write_text("{}")
    with pytest.raises(ValueError, match="song's folder"):
        drummachine.make(tmp_path, "07", 120, "house")


def test_every_made_sound_of_a_bank_hits_at_about_the_same_level(tmp_path):
    bank.bank(tmp_path, "s1", bank.made_sounds())
    x = deck_song.load(tmp_path / "s1")
    audio = x.read("voice" if "voice" in x.audio else "vocals", 0, len(x.audio["mix"]))[:, 0]
    bars = [audio[k * BAR:(k + 1) * BAR] for k in range(5)]
    levels = [10 * np.log10(np.mean(b[np.abs(b) > 0.02 * np.abs(b).max()] ** 2)) for b in bars]
    assert x.trim_db == 0 and max(levels) - min(levels) < 4 and np.abs(audio).max() <= 10 ** (-3 / 20) + 1e-3
