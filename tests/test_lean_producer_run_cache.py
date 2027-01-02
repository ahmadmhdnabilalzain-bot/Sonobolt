"""Whole-song readings are made once a run for the same files of a song (the lead: a draft ran 40 minutes on them)."""
from types import SimpleNamespace

import numpy as np
import pytest

from djai.lean.producer import forms, style_rules, styles, voice_plan

RATE = 44100


def loaded(folder, reads: list):
    """The same song loaded again: a new object each time, the same files, its parts counting what is read of them."""
    t = np.arange(RATE * 8) / RATE
    x = np.stack([0.5 * np.sin(2 * np.pi * 110 * t)] * 2, 1).astype(np.float32)
    song = SimpleNamespace(audio={"bass": x, "drums": x, "mix": x}, rate=RATE, at=lambda bar: int((bar - 1) * 2 * RATE),
                           read=lambda part, a, b: (reads.append(part), x[a:b])[1])
    return SimpleNamespace(folder=folder, song=song, parts=["voice", "bass", "drums"], bpm=120.0, bars=4, cents=0, key="A minor",
                           words=[], phrases=[(1, 3)], lyrics={"lines": [{"places": [[1, 3]]}]}, tunes={}, loops=[], chords=[[1, "Am"]],
                           sections=[], mode=None)


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "song.json").write_text("{}")
    (tmp_path / "words.json").write_text("[]")
    return tmp_path


def test_the_bass_the_drums_and_the_top_are_read_once_a_run_for_the_same_files(folder):
    reads: list = []
    first, again = loaded(folder, reads), loaded(folder, reads)
    line = style_rules.bass_line(first)
    assert np.array_equal(style_rules.bass_line(again), line, equal_nan=True)
    line[:] = 0                                                      # what is handed out is the caller's own
    assert not np.array_equal(style_rules.bass_line(again), line, equal_nan=True)
    assert styles.song_facts(first) == styles.song_facts(again)
    assert sorted(reads) == ["bass", "drums", "mix"]
    (folder / "words.json").write_text('[{"word": "new"}]')            # another file, another reading
    style_rules.bass_line(loaded(folder, reads))
    assert reads.count("bass") == 2


def test_the_styles_that_suit_are_worked_out_once_a_run_and_answered_alike(folder, monkeypatch):
    rated, real = [], styles._rate
    monkeypatch.setattr(styles, "_rate", lambda *a: (rated.append(1), real(*a))[1])
    first = styles.suits(loaded(folder, []))
    once = len(rated)
    first["suits"][0]["reason"] = "mine"
    again = styles.suits(loaded(folder, []))
    assert once and len(rated) == once and again["suits"][0]["reason"] != "mine"
    assert again == styles.suits(loaded(folder, [])) and len(rated) == once
    styles.suits(loaded(folder, []), mood="party")                    # another wish, another answer
    assert len(rated) == 2 * once


def test_the_kept_lyrics_of_the_same_takes_are_counted_once_a_run(folder, monkeypatch):
    counted: list = []
    monkeypatch.setattr(voice_plan, "share", lambda song, ranges: (counted.append(1), 0.8)[1])
    assert forms.kept_share(loaded(folder, []), [[1, 3]]) == forms.kept_share(loaded(folder, []), [[1, 3]]) == 0.8
    forms.kept_share(loaded(folder, []), [[1, 2]])
    assert len(counted) == 2


def test_a_form_is_not_laid_again_when_the_song_is_loaded_again(folder, monkeypatch):
    laid, real = [], forms._lay
    monkeypatch.setattr(forms, "_lay", lambda *a: (laid.append(1), real(*a))[1])
    one, two = loaded(folder, []), loaded(folder, [])
    for material in (one, two):
        material.song = None
        material.kept = lambda ranges: {"lines": 1.0}
    forms.plan(forms.names()[0], one, measure=False)
    forms.plan(forms.names()[0], two, measure=False)
    assert len(laid) == 1


def test_the_studio_s_own_records_in_the_folder_do_not_make_the_song_another(folder):
    """The material keeps its readings of the takes in the song's folder (takes.json): every new one threw away the cache."""
    held = forms.run_cache(loaded(folder, []))
    held["read"] = 1
    for name in ("producer.json", "takes.json", "takes.json.123.part"):
        (folder / name).write_text("{}")
    assert forms.run_cache(loaded(folder, [])) is held
    (folder / "structure.json").write_text("{}")                       # the song's own file
    assert forms.run_cache(loaded(folder, [])) is not held
