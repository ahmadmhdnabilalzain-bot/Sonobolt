"""The measures against the song itself, judged on synthetic songs their thresholds were not set on (DJAI-657)."""
from __future__ import annotations

import pytest

pytest.importorskip("librosa")

import intro_songs  # noqa: E402

from djai.lean import intro_checks, intro_trap  # noqa: E402
from djai.lean.groove_types import Edit  # noqa: E402

EXPECT = {"clean": None, "cut": ("bar_phase", 8), "late60": ("second_hit", 1), "late30": ("second_hit", 1),
          "jump6": ("level_step", 9), "jump3": ("level_step", 9), "melody3": ("foreign_tones", 5),
          "melody9": ("foreign_tones", 5)}


def _made(style, other, name: str) -> Edit:
    audio, beat0, entry = intro_songs.finished(style)
    edit = Edit(audio[:, None], style.bpm, beat0, entry, 8, intro_songs.RATE, {})
    if name.startswith("melody"):
        bar = 4 * int(round(60 * intro_songs.RATE / other.bpm))
        melody = intro_songs.parts(other)["music"][:4 * bar].astype("float32")
        return intro_trap.second_melody(edit, style.key, melody, other.bpm, other.key, float(name[6:]))
    return {"clean": lambda: edit, "cut": lambda: intro_trap.beat_cut(edit),
            "late60": lambda: intro_trap.late_beat(edit, 0.060), "late30": lambda: intro_trap.late_beat(edit, 0.030),
            "jump6": lambda: intro_trap.level_jump(edit, 6.0), "jump3": lambda: intro_trap.level_jump(edit, 3.0)}[name]()


@pytest.mark.parametrize("name", list(EXPECT))
@pytest.mark.parametrize("number", range(len(intro_songs.JUDGING)))
def test_a_made_fault_is_named_at_its_bar_and_a_clean_file_is_silent(number, name):
    songs = intro_songs.JUDGING
    assert not set(songs) & set(intro_songs.TUNING)
    edit = _made(songs[number], songs[(number + 1) % len(songs)], name)
    found = intro_checks.findings(edit.audio[:, 0], edit.rate, edit.bpm, 8, edit.beat0)
    assert [(f["check"], f["bar"]) for f in found] == ([] if EXPECT[name] is None else [EXPECT[name]]), found


def test_with_too_little_song_after_the_entry_nothing_is_claimed():
    audio, beat0, entry = intro_songs.finished(intro_songs.JUDGING[0])
    assert intro_checks.findings(audio[:entry + 1000], intro_songs.RATE, intro_songs.JUDGING[0].bpm, 8, beat0) == []
