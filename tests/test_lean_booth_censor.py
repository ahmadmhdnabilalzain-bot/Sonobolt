"""Censor marks stored on a song are applied by themselves (SONOBOLT-VS-PRO: auto censor), on made-up songs."""
from __future__ import annotations

import json

import numpy as np
import pytest

from djai.lean.booth import censor, engine, notes, run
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


def _played(tmp_path, **play):
    score, said = censor.apply(_score(**play), tmp_path)
    return engine.render(score, {"01": load(tmp_path / "01")}, limit=False).audio, said, score


def test_a_marked_word_is_muted_where_it_is_played_and_only_there(tmp_path):
    notes.add_censor(_folder(tmp_path), 3.5, 1, "word")            # bar 3, third beat, one beat
    audio, said, _ = _played(tmp_path)
    assert _voice(audio, 3.5) < 0.002 and _voice(audio, 3.0) > 0.1 and _voice(audio, 3.75) > 0.1 and _voice(audio, 5.5) > 0.1
    assert said == ['censor: "word" of song 01 is muted in play a at mix bar 3.50']
    bed = audio[int(2.5 * BAR * RATE):int(2.7 * BAR * RATE)]
    assert np.abs(bed).max() > 0.05                                # the music goes on under it


@pytest.mark.parametrize("play, marked, clear", [
    ({"from": 3, "at": 2}, 2.5, 4.5),                    # the play starts inside the song, later in the mix
    ({"loop": 4}, 7.5, 6.5),                             # the second pass of the loop too
    ({"time": 2}, 6.0, 4.0),                             # half speed: song bar 3.5 sounds at mix bar 6
    ({"roll": {"at": 3.5, "beats": 4, "slice": 1}}, 4.25, 5.5)])      # the roll repeats the marked beat
def test_loops_rolls_and_half_time_are_followed(tmp_path, play, marked, clear):
    notes.add_censor(_folder(tmp_path), 3.5, 1, "word")
    score, _ = censor.apply(_score(**play), tmp_path)
    voice = score["plays"][0]["moves"]["voice"]
    assert censor._at(voice, marked) == -60 and censor._at(voice, clear) == 0


def test_the_djs_own_voice_move_is_kept_around_the_mute(tmp_path):
    notes.add_censor(_folder(tmp_path), 3, 2, "word")
    score, _ = censor.apply(_score(moves={"voice": [[1, -12], [5, 0]], "level": [[1, 0]]}), tmp_path)
    voice = score["plays"][0]["moves"]["voice"]
    assert censor._at(voice, 3.2) == -60 and censor._at(voice, 2.0) == pytest.approx(-9) and censor._at(voice, 5) == 0
    assert score["plays"][0]["moves"]["level"] == [[1, 0]]


def test_nothing_marked_is_nothing_changed_and_what_is_not_muted_is_said(tmp_path):
    folder = _folder(tmp_path)
    plain = _score()
    assert censor.apply(plain, tmp_path) == (plain, [])
    notes.add_censor(folder, 3, 1, "word")
    score = {**_score(reverse=True), "shots": [{"song": "01", "part": "voice", "from": 3, "beats": 1, "at": [2]}]}
    out, said = censor.apply(score, tmp_path)
    assert "moves" not in out["plays"][0] and len(said) == 2 and "NOT muted" in said[1] and "backwards" in said[0]
    assert censor.apply({"plays": "nonsense"}, tmp_path)[1] == []


def test_the_run_censors_and_says_so(tmp_path):
    notes.add_censor(_folder(tmp_path / "songs"), 3.5, 1, "word")
    run.run(_score(), tmp_path / "songs", tmp_path / "out")
    receipt = json.loads((tmp_path / "out" / "receipt.json").read_text())
    assert receipt["refused"] is None and receipt["differs"][0].startswith("censor:")
    assert [p[0] for p in receipt["did"]["plays"][0]["moves"]["voice"]][1] == pytest.approx(3.48)


def test_a_word_on_the_owners_list_is_found_in_the_heard_words_and_muted(tmp_path):
    folder = _folder(tmp_path)                                      # 120 BPM: a bar is 2 s
    (folder / "words.json").write_text(json.dumps([{"start": 5.0, "end": 5.5, "word": " Bádword,", "p": 0.9},
                                                   {"start": 9.0, "end": 9.5, "word": "fine", "p": 0.9}]))
    assert censor.apply(_score(), tmp_path)[1] == []                # no list: nothing is judged
    (tmp_path / censor.WORDS).write_text("badword\n\n", encoding="utf-8")
    audio, said, _ = _played(tmp_path)
    assert _voice(audio, 3.5, 0.9) < 0.002 and _voice(audio, 5.5) > 0.1
    assert said == ['censor: "Bádword," of song 01 is muted in play a at mix bar 3.50']
