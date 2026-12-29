"""Lyric search, songs alike, moods and the same recording under two numbers (SONOBOLT-VS-PRO), on made-up songs."""
from __future__ import annotations

import json

import numpy as np
import pytest

from djai.lean import genre
from djai.lean.booth import duplicates, intake, likeness, lyricsearch, notes, workshop

RATE, SECONDS = 44100, 60


def _music(seed, low, high):
    """A made tune: notes of a quarter second, pitched between ``low`` and ``high`` Hz, with a hiss hit on each."""
    rng = np.random.default_rng(seed)
    n = RATE // 4
    t = np.arange(n) / RATE
    out = [0.3 * np.sin(2 * np.pi * rng.uniform(low, high) * t) * rng.uniform(0.2, 1)
           + 0.1 * rng.standard_normal(n) * np.exp(-t / 0.02) for _ in range(SECONDS * 4)]
    return np.concatenate(out)


def _folder(root, no, x, bpm=120.0, words=()):
    folder = root / no
    folder.mkdir(parents=True)
    stereo = np.repeat((np.clip(x, -1, 1) * 32767).astype(np.int16)[:, None], 2, 1)
    for name in ("mix", "instrumental", "beat_bass", "drums", "bass", "vocals", "other"):
        np.save(folder / f"{name}.npy", stereo)
    (folder / "song.json").write_text(json.dumps({"no": no, "bpm": bpm, "beat0": 0, "bars": int(len(x) / RATE / 60 * bpm / 4),
                                                  "scale": 1 / 32767}))
    if words:
        (folder / "words.json").write_text(json.dumps([{"word": w, "start": 2.0 + k, "end": 2.5 + k}
                                                       for k, w in enumerate(words)], ensure_ascii=False), encoding="utf-8")
    return folder


def test_a_copy_that_is_not_the_same_file_is_found_and_others_are_not(tmp_path):
    a = _music(1, 100, 900)
    _folder(tmp_path, "01", a)
    copy = a[3 * RATE:-5 * RATE] * 0.5 + 0.002 * np.random.default_rng(9).standard_normal(len(a) - 8 * RATE)
    _folder(tmp_path, "02", copy)
    _folder(tmp_path, "03", _music(2, 100, 900))
    found = duplicates.pairs(tmp_path)
    assert [(x, y) for x, y, _ in found] == [("01", "02")] and found[0][2] > 0.9
    assert duplicates.pairs(tmp_path, only="03") == []


def test_intake_says_when_a_new_song_is_one_it_has(tmp_path):
    songs, a = tmp_path / "songs", _music(1, 100, 900)
    _folder(songs, "01", a)
    (tmp_path / "inbox" / "02" / "stems").mkdir(parents=True)
    (tmp_path / "inbox" / "02" / "other-file.wav").write_bytes(b"not the same bytes")

    def make(recording, stems, out, no, *, sections):
        return _folder(out, no, a * 0.7)

    said = intake.intake(tmp_path / "inbox", songs, make=make)
    assert said[0] == "02: made" and said[1].startswith("02: the same recording as song 01")


def test_a_word_or_a_phrase_is_found_where_it_is_sung(tmp_path):
    _folder(tmp_path, "01", _music(1, 100, 900), words=["Oh", "my", "Lovely", "night", "أنتِ", "يا"])
    _folder(tmp_path, "02", _music(2, 100, 900), words=["nothing", "here"])
    assert [(h["song"], h["bar"]) for h in lyricsearch.found(tmp_path, "love")] == [("01", 3.0)]
    assert lyricsearch.found(tmp_path, "my lovely")[0]["line"].startswith("Oh my Lovely")
    assert lyricsearch.found(tmp_path, "انت")[0]["song"] == "01"
    assert lyricsearch.found(tmp_path, "lovely my") == [] and "not heard" in lyricsearch.text(tmp_path, "zzz")
    assert "song 01 bar 3.00" in workshop.make([{"find": "lovely"}], tmp_path)
    with pytest.raises(ValueError):
        lyricsearch.found(tmp_path, " ?")


def test_songs_alike_without_the_tagger_and_moods_as_they_were_noted(tmp_path, monkeypatch):
    monkeypatch.setattr(genre, "tagger_available", lambda: False)
    for no, args in {"01": (1, 100, 400), "02": (2, 100, 400), "03": (3, 2000, 6000), "04": (4, 2000, 6000)}.items():
        _folder(tmp_path, no, _music(*args))
    said = likeness.like(tmp_path, "01")
    assert "measured spectrum" in said and said.split(": ")[1].startswith("02 (")
    notes.set_fields(tmp_path / "03", labels=["Sad"])
    mood = likeness.mood(tmp_path, "sad")
    assert 'labelled "sad": 03' in mood and "not installed" in mood
    assert "LIKE SONG 03" in workshop.make([{"like": "03"}], tmp_path) and "MOOD" in workshop.make([{"mood": "happy"}], tmp_path)


def test_with_the_tagger_the_vectors_and_the_moods_are_its(tmp_path, monkeypatch):
    for no, seed in (("01", 1), ("02", 2), ("03", 3)):
        _folder(tmp_path, no, _music(seed, 100, 900))
    heard = {"01": ([1.0, 0.0], 0.1), "02": ([0.0, 1.0], 0.2), "03": ([0.9, 0.1], 0.8)}
    monkeypatch.setattr(genre, "tagger_available", lambda: True)
    monkeypatch.setattr(likeness, "_tagged", lambda folder: {"vector": heard[folder.name][0],
                                                             "moods": {"sad": heard[folder.name][1]}})
    assert likeness.like(tmp_path, "01").split(": ")[1].startswith("03 (")
    assert "strongest first: 03 (0.80), 02 (0.20)" in likeness.mood(tmp_path, "sad")
