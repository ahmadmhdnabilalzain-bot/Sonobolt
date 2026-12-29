"""The censor: a marked or listed word sounds by no way of playing it (SONOBOLT-VS-PRO: auto censor), on made-up songs."""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pytest
import soundfile

from djai.lean.booth import censor, engine, notes, rehearse, run
from djai.lean.booth.song import load

RATE, BAR = 44100, 2.0                            # 120 BPM


def _folder(root, no="01"):
    """A song whose voice is a tone: mix = instrumental + voice, the instrumental = beat and bass (no music)."""
    folder = root / no
    folder.mkdir(parents=True)
    t = np.arange(int(16 * BAR * RATE)) / RATE
    voice = 0.2 * np.sin(2 * np.pi * 1000 * t)
    bed = 0.1 * np.sin(2 * np.pi * 80 * t)
    for name, x in {"mix": bed + voice, "instrumental": bed, "beat_bass": bed, "drums": bed, "bass": bed, "vocals": voice,
                    "other": 0 * bed}.items():
        np.save(folder / f"{name}.npy", np.repeat((x * 32767).astype(np.int16)[:, None], 2, 1))
    (folder / "song.json").write_text(json.dumps({"no": no, "bpm": 120.0, "beat0": 0, "bars": 16, "scale": 1 / 32767,
                                                  "trim_db": 0.0}))
    return folder


def _score(**play):
    return {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8, **play}]}


def _voice(audio, bar, beats=1.0):
    x = audio[int((bar - 1) * BAR * RATE):int(((bar - 1) * BAR + beats * 0.5) * RATE)].mean(1)
    t = np.arange(len(x)) / RATE
    return 2 * abs(np.mean(x * np.exp(-2j * np.pi * 1000 * t)))


def _songs(tmp_path):
    return {"01": load(tmp_path / "01")}


def _render(tmp_path, score):
    return engine.render(score, _songs(tmp_path), limit=False).audio


def _marked(tmp_path):
    notes.add_censor(_folder(tmp_path), 3.5, 1, "word")            # bar 3, third beat, one beat


def test_a_marked_word_is_muted_where_it_is_played_and_only_there(tmp_path):
    _marked(tmp_path)
    audio = _render(tmp_path, _score())
    assert _voice(audio, 3.5) < 0.002 and _voice(audio, 3.0) > 0.1 and _voice(audio, 3.75) > 0.1 and _voice(audio, 5.5) > 0.1
    assert censor.said(_score(), _songs(tmp_path)) == ['censor: "word" of song 01 (bar 3.50) is muted where play a takes it']
    bed = audio[int(2.5 * BAR * RATE):int(2.7 * BAR * RATE)]
    assert np.abs(bed).max() > 0.05                                # the music goes on under it


@pytest.mark.parametrize("play, marked, clear", [
    ({"from": 3, "at": 2, "bars": 6}, 2.5, 4.5),                    # the play starts inside the song, later in the mix
    ({"loop": 4}, 7.5, 6.5),                             # the second pass of the loop too
    ({"roll": {"at": 3.5, "beats": 4, "slice": 1}}, 4.25, 5.5),      # the roll repeats the marked beat
    ({"reverse": True}, 6.25, 5.25),                     # backwards: song bar b sounds at mix bar 10 - b
    ({"key": 2}, 3.5, 5.5)])                             # parted and moved in key
def test_no_way_of_playing_it_sounds_it(tmp_path, play, marked, clear):
    _marked(tmp_path)
    audio = _render(tmp_path, _score(**play))
    pitch = 1000 * 2 ** (play.get("key", 0) / 12)
    if "key" in play:
        def level(bar):
            x = audio[int((bar - 1) * BAR * RATE):int((bar - 0.9) * BAR * RATE)].mean(1)
            return 2 * abs(np.mean(x * np.hanning(len(x)) * np.exp(-2j * np.pi * pitch * np.arange(len(x)) / RATE))) * 2
        assert level(marked) < 0.005 and level(clear) > 0.08
    else:
        assert _voice(audio, marked, 0.5) < 0.004 and _voice(audio, clear, 0.5) > 0.1


@pytest.mark.parametrize("part", ["voice", "mix"])
def test_a_shot_of_it_is_muted(tmp_path, part):
    _marked(tmp_path)
    score = {"bars": 4, "tempo": [[1, 120]], "plays": [],
             "shots": [{"song": "01", "part": part, "from": 3.5, "beats": 1, "at": [2]},
                       {"song": "01", "part": part, "from": 2, "beats": 1, "at": [3]}]}
    audio = _render(tmp_path, score)
    assert _voice(audio, 2.02, 0.8) < 0.002 and _voice(audio, 3.02, 0.8) > 0.05
    assert any("shot 1" in line for line in censor.said(score, _songs(tmp_path)))


def test_a_scratch_of_it_is_muted(tmp_path):
    _marked(tmp_path)
    spec = {"beats": 1, "moves": [{"at": 1, "beats": 1, "from_ms": 0, "to_ms": 300, "shape": "motor"}], "fader": [[1, 2]]}
    score = {"bars": 4, "tempo": [[1, 120]], "plays": [],
             "scratches": [{"at": 2, "song": "01", "part": "voice", "cue_bar": 3.5, "spec": spec, "level": 0}]}
    marked = np.abs(_render(tmp_path, score)[int(BAR * RATE):int(1.25 * BAR * RATE)]).max()
    score["scratches"][0]["cue_bar"] = 2.0
    clear = np.abs(_render(tmp_path, score)[int(BAR * RATE):int(1.25 * BAR * RATE)]).max()
    assert clear > 0.05 and marked < 0.01 * clear


def test_a_word_on_the_owners_list_is_found_in_the_heard_words_and_muted(tmp_path):
    folder = _folder(tmp_path)                                      # 120 BPM: a bar is 2 s
    (folder / "words.json").write_text(json.dumps([{"start": 5.0, "end": 5.5, "word": " Bádword,", "p": 0.9},
                                                   {"start": 9.0, "end": 9.5, "word": "fine", "p": 0.9}]))
    assert censor.said(_score(), _songs(tmp_path)) == []            # no list: nothing is judged
    (tmp_path / censor.WORDS).write_text("badword\n\n", encoding="utf-8")
    audio = _render(tmp_path, _score())
    assert _voice(audio, 3.5, 0.9) < 0.002 and _voice(audio, 5.5) > 0.1


def test_guarding_twice_changes_nothing_and_unmarked_songs_are_as_they_were(tmp_path):
    _folder(tmp_path)
    songs = _songs(tmp_path)
    assert censor.guard(songs)["01"] is songs["01"]
    notes.add_censor(tmp_path / "01", 3.5, 1, "word")
    once = censor.guard(songs)
    assert once["01"].muted and censor.guard(once)["01"] is once["01"] and once["01"].trim_db == songs["01"].trim_db


def test_a_stretch_or_a_bank_of_a_censored_recording_is_refused(tmp_path):
    folder = _folder(tmp_path)
    recording = tmp_path / "recording.wav"
    recording.write_bytes(b"made up")
    (folder / "source.json").write_text(json.dumps({"sha256": hashlib.sha256(b"made up").hexdigest()}))
    censor.refuse_source(tmp_path, recording)                       # nothing marked: allowed
    notes.add_censor(folder, 3.5, 1, "word")
    with pytest.raises(ValueError, match="censored"):
        censor.refuse_source(tmp_path, recording)


def test_the_run_and_the_rehearsal_censor_and_say_so(tmp_path):
    _marked(tmp_path)
    status = run.run(_score(), tmp_path, tmp_path / "out")
    receipt = json.loads((tmp_path / "out" / "receipt.json").read_text())
    assert status != run.REFUSED and any(line.startswith("censor:") for line in receipt["differs"])
    mix, rate = soundfile.read(tmp_path / "out" / "mix.wav")
    assert rate == RATE and _voice(mix, 3.5) < 0.002 and _voice(mix, 3.0) > 0.05
    heard = rehearse.rehearse(_score(), tmp_path, 2, 6, repair=False)
    assert "censor:" in heard["text"]
