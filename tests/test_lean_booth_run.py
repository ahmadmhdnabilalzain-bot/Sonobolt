"""The booth from a recording to a checked file: the song folder, the command, the receipt and what is handed back.

Synthetic songs: this shows the pieces fit and fail loudly, nothing about a mix's quality.
"""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("librosa")
sf = pytest.importorskip("soundfile")

from djai.lean import cli  # noqa: E402
from djai.lean.booth import deck, run, song as deck_song  # noqa: E402
from booth_three import three  # noqa: E402

RATE = 44100
BEAT = 0.5


def _record(folder, seed=0):
    """A 40 s recording at 120 BPM with its four stems: kick and hat, a bass, a voice in bars 3 to 4, a chord."""
    rng = np.random.default_rng(seed)
    n = int(40 * RATE)
    t = np.arange(n) / RATE
    hit = np.arange(int(0.2 * RATE)) / RATE
    drums = np.zeros(n)
    for k in range(int(40 / BEAT) - 1):
        i = int(round(k * BEAT * RATE))
        drums[i:i + len(hit)] += 0.6 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.05)
        j = i + int(BEAT / 2 * RATE)
        drums[j:j + 2000] += 0.1 * rng.standard_normal(2000) * np.exp(-np.arange(2000) / 300)
    voice = np.where((t >= 4) & (t < 8), 0.15 * np.sin(2 * np.pi * 440 * t), 0.0)
    stems = {"drums": drums, "bass": 0.15 * np.sin(2 * np.pi * 55 * t), "vocals": voice,
             "other": 0.05 * (np.sin(2 * np.pi * 220 * t) + np.sin(2 * np.pi * 277 * t) + np.sin(2 * np.pi * 330 * t))}
    folder.mkdir(parents=True)
    for name, x in stems.items():
        sf.write(folder / f"{name}.wav", np.stack((x, x), 1), RATE, subtype="FLOAT")
    mix = sum(stems.values())
    for name, x in three(stems).items():
        sf.write(folder / f"{name}.wav", np.stack((x, x), 1), RATE, subtype="FLOAT")
    sf.write(folder / "song.wav", np.stack((mix, mix), 1), RATE, subtype="FLOAT")
    return folder / "song.wav", folder


@pytest.fixture(scope="module")
def decks(tmp_path_factory):
    root = tmp_path_factory.mktemp("booth")
    beats = np.arange(0, 39.9, BEAT)
    for no in ("01", "02"):
        recording, stems = _record(root / "rec" / no, int(no))
        deck.make(recording, stems, root / "songs", no, beats=(beats, beats[::4]), sections=False)
    return root / "songs"


def test_a_song_folder_loads_with_its_grid_parts_key_and_sheet(decks):
    song = deck_song.load(decks / "01")
    record = json.loads((decks / "01" / "song.json").read_text())
    assert song.bpm == 120 and song.bars >= 16 and record["clipped_samples"] == 0
    assert song.audio["mix"].dtype == np.int16 and set(record["key"]) == {"key", "camelot", "confidence"}
    mix = song.read("mix", 0, 5 * RATE)
    parts = sum(song.read(p, 0, 5 * RATE) for p in ("drums", "bass", "vocals", "other"))
    assert np.abs(mix - parts).max() < 0.01 and np.abs(mix).max() > 0.1
    assert len(json.loads((decks / "01" / "sheet.json").read_text())["sung"]) == song.bars
    assert not any(p.suffix in (".wav", ".mp3") for p in (decks / "01").iterdir())


def test_missing_stems_are_refused_in_words(tmp_path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(ValueError, match="stems are needed"):
        deck.make(tmp_path / "x.wav", tmp_path / "empty", tmp_path / "out", "09")


SCORE = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8}]}


def _booth(decks, tmp_path, score):
    (tmp_path / "score.json").write_text(json.dumps(score))
    status = 0
    try:
        cli.main(["booth", str(tmp_path / "score.json"), "--songs", str(decks), "--out", str(tmp_path / "out")])
    except SystemExit as stop:
        status = stop.code
    out = tmp_path / "out"
    return status, json.loads((out / "receipt.json").read_text()), (out / "next_question.txt").read_text()


def test_the_command_writes_the_mix_the_receipt_and_the_next_question_and_its_status_follows_the_checks(decks, tmp_path):
    status, receipt, question = _booth(decks, tmp_path, SCORE)
    audio, rate = sf.read(tmp_path / "out" / "mix.wav")
    assert rate == RATE and len(audio) == 16 * RATE
    assert set(receipt) >= {"asked", "did", "differs", "refused", "measured", "version", "previous"}
    assert receipt["refused"] is None and receipt["measured"] and receipt["version"]
    bad = [c for c in receipt["measured"] if not c["advisory"] and not (c["judged"] and c["passed"])]
    assert status == (run.NEEDS_ATTENTION if bad else 0)
    for c in bad:
        assert c["name"] in question
    assert "SONG 01" in question and "bar | D B V M" in question
    assert "SCRATCH SOUNDS OF SONG 01" in question and "CUE POINTS" in question


def test_a_hole_in_the_mix_fails_the_run(decks, tmp_path):
    score = {**SCORE, "plays": [{**SCORE["plays"][0], "moves": {"level": [[1, 0], [4, 0], [4, -60], [5, -60], [5, 0]]}}]}
    status, receipt, question = _booth(decks, tmp_path, score)
    assert status == run.NEEDS_ATTENTION and "FAILED hole" in question


def test_a_second_run_remembers_the_version_before(decks, tmp_path):
    _, first, _ = _booth(decks, tmp_path, SCORE)
    louder = {**SCORE, "plays": [{**SCORE["plays"][0], "moves": {"voice": [[1, -6]]}}]}
    _, second, _ = _booth(decks, tmp_path, louder)
    assert second["previous"] == first["version"] != second["version"]


def test_a_score_that_cannot_be_played_is_refused_with_its_own_status(decks, tmp_path):
    status, receipt, question = _booth(decks, tmp_path, {**SCORE, "plays": [{**SCORE["plays"][0], "from": 40}]})
    assert status == run.REFUSED and "bars 1 to" in receipt["refused"]["reason"] and "refused" in question
    assert not (tmp_path / "out" / "mix.wav").exists()


def test_a_scratch_reports_in_the_question(decks, tmp_path):
    score = {**SCORE, "scratches": [{"at": 7, "song": "02", "part": "voice", "cue_bar": 3, "level": -6, "spec": {
        "beats": 2, "moves": [{"at": 1, "beats": 1, "from_ms": 0, "to_ms": 200, "shape": "hand"}], "fader": [[1, 2]]}}]}
    status, receipt, question = _booth(decks, tmp_path, score)
    assert receipt["scratches"][0]["refused"] is None and "SCRATCH 1 at mix bar 7" in question
    assert "record lead" in question and "SONG 02" in question


def test_after_a_run_the_whole_set_is_seen_at_a_glance(decks, tmp_path):
    score = {"bars": 12, "tempo": [[1, 120]], "plays": [
        {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8},
        {"id": "b", "song": "02", "from": 1, "at": 5, "bars": 8, "moves": {"level": [[5, -60], [7, -60], [7, 0]]}}]}
    assert run.run(score, decks, tmp_path) in (0, 2)
    seen = json.loads((tmp_path / "receipt.json").read_text())["glance"]
    assert [(s["bars"], sorted(s["songs"])) for s in seen["stretches"]] == [
        ([1, 6], ["01"]), ([7, 8], ["01", "02"]), ([9, 12], ["02"])]
    assert seen["heard"] == {"01": 8, "02": 6} and seen["minutes"] == 0.4
    text = (tmp_path / "next_question.txt").read_text()
    assert "YOUR SET AT A GLANCE" in text and "0:24 long, 12 bars" in text and "2 of 2 played" in text
    assert "7-8 | 0:12-0:16 | " in text


def test_preparing_a_song_runs_the_lyric_reader_and_keeps_approved_words(tmp_path, monkeypatch):
    """With sections on, ``make`` hands the finished folder to the reader with the words it heard (DJAI-572)."""
    from djai.lean import groove_build
    from djai.lean.structure import prepare

    heard = [{"start": 4.1, "end": 4.4, "word": "made", "p": 0.9}]
    monkeypatch.setattr(groove_build, "section_map", lambda song, *a: setattr(song, "words", heard))
    asked = []

    def reader(folder, recording, words):
        asked.append((folder.name, recording.name, words, (folder / "vocals.npy").is_file()))
        return ["lyrics reader: a note"]

    monkeypatch.setattr(prepare, "read_song", reader)
    beats = np.arange(0, 39.9, BEAT)
    recording, stems = _record(tmp_path / "rec", 3)
    folder = deck.make(recording, stems, tmp_path / "songs", "07", beats=(beats, beats[::4]))
    assert asked == [("07", "song.wav", heard, True)]
    assert "lyrics reader: a note" in json.loads((folder / "song.json").read_text())["warnings"]
    mine = {"approved": True, "words": [{"start": 4.0, "end": 4.2, "word": "mine", "p": 1}]}
    (folder / "words.json").write_text(json.dumps(mine))
    deck.make(recording, stems, tmp_path / "songs", "07", beats=(beats, beats[::4]))
    assert json.loads((folder / "words.json").read_text()) == mine
