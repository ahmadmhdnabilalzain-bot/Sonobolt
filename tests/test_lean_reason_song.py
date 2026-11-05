"""Scenarios for ``reason.song``: synthetic saved files go in, facts and how sure we are come out.

They establish the logic only, not that any reading of a real song is right. All words are invented.
"""
from __future__ import annotations

import dataclasses
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from djai.lean.reason import Fact, trust, understand
from djai.lean.reason.song import CHORD_ROOT, CHORUS_ASR, CHORUS_REFERENCE, GENRE, HOOK, KEY, KEY_SONGWIDE, LINE_START

SRC = Path(__file__).resolve().parents[1] / "src"
NAME = "07"
BARS = [float(2 * i) for i in range(9)]     # 8 full bars and the partial one the grid ends on
SUNG = [("lantern,", 4.0), ("zephyr", 4.4), ("amberly", 4.8), ("marble", 5.2), ("quillon", 5.6), ("harbor.", 7.5),
        ("copper", 9.0), ("sails", 9.4), ("velvety", 9.8), ("tidewater", 10.2), ("embers", 10.6), ("willow", 11.0)]


def analysis() -> dict:
    return {"version": 2,
            "stems": {"model": "synthetic", "paths": {"vocals": "tracks/07/stems/vocals.wav"}},
            "grid": {"bpm": 120.0, "beats_per_bar": 4, "bars": BARS, "bar_confidence": [0.8] * 9, "regular": True,
                     "drift_s": 0.01, "method": "constant_fit"},
            "lyrics": {"language": "en"},
            "bars": {"mix_db": [-20.0, -20.0, -12.0, -12.0, -12.0, -12.0, -18.0, -18.0],
                     "vocal_active": [0, 0, 1, 1, 1, 1, 0, 0]},
            "key": {"key": "F minor", "camelot": "4A", "confidence": 0.02, "method": "Krumhansl"},
            "phrases": [{"label": "Chorus", "start_bar": 0}, {"label": "Verse", "start_bar": 6}],
            "qa": {"flags": [{"code": "beat1_low_margin", "severity": "warn"}]}}


def section(label, start, end, first_word_s=None, score=0.9):
    return {"label": label, "start_bar": start, "end_bar": end, "first_word_s": first_word_s, "confidence": score,
            "qa": {"first_word": "beat1", "repeat_consistent": True}}


def structure(source="asr_only") -> dict:
    return {"bars_version": 2, "source": source, "method": "lyrics+phrase_lattice",
            "sections": [section("intro", 0, 2), section("chorus", 2, 6, 4.0), section("outro", 6, 9)],
            "qa": {"status": "ok", "confidence": 0.8, "phrase": {"lattice": {"unit": 4, "bars": [0, 4, 8], "shifts": []}}}}


def features() -> dict:
    return {"nbars": 8, "db": {"mix": [-20.0, -20.0, -12.0, -12.0, -12.0, -12.0, -18.0, -18.0],
                               "drums": [-70.0, -30.0, -20.0, -20.0, -20.0, -20.0, -30.0, -30.0],
                               "bass": [-70.0, -70.0, -25.0, -25.0, -25.0, -25.0, -70.0, -70.0],
                               "other": [-25.0] * 8, "vocals": [-70.0, -70.0, -20.0, -20.0, -20.0, -20.0, -70.0, -70.0]}}


def music() -> dict:
    best = {"start_bar": 2, "end_bar": 6, "hook_score": 61.5, "similar_passages": [[6, 8]], "lyric_repeat": 0.5}
    return {"chords": {"per_bar": ["Fm", "Fm", "Db", "Eb", "Fm", "Db", "Eb", "N", "N"],
                       "segments": [{"confidence": 0.2}, {"confidence": 0.4}]},
            "key": {"key": "Ab major", "camelot": "4B", "margin": 0.01, "relative_margin": 0.3, "key_changes": 0},
            "hook": {"best": best}}


def genre_cache() -> dict:
    steps = {band: [1.0 if i % 4 == 0 else 0.1 for i in range(16)] for band in ("low", "mid", "high")}
    return {NAME: {"features": {"bars": 8, "presence": 0.9, "bpm": 120.0, "hat_per_beat_p90": 2.0, "steps": steps,
                                "language": "en"}, "tags": {"Music": 0.8, "Pop music": 0.3}}}


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def track(tmp_path) -> Path:
    t = tmp_path / "tracks" / NAME
    write(t / "analysis.json", analysis())
    write(t / "structure.json", structure())
    write(t / "structure_features.json", features())
    write(t / "asr.json", {"words": [{"word": w, "start": s, "end": s + 0.3, "p": 0.9} for w, s in SUNG]})
    write(tmp_path / "out" / f"music_{NAME}.json", music())
    write(tmp_path / "out" / "gen_ear" / "genre_cache.json", genre_cache())
    return t


FILES = {"analysis": lambda t: t / "analysis.json",
         "structure": lambda t: t / "structure.json",
         "features": lambda t: t / "structure_features.json",
         "asr": lambda t: t / "asr.json",
         "music": lambda t: t.parent.parent / "out" / f"music_{NAME}.json",
         "genre": lambda t: t.parent.parent / "out" / "gen_ear" / "genre_cache.json"}
LOST_WITHOUT = {"analysis": {"tempo", "meter", "bars", "sections", "lines", "chords", "energy", "drums", "bass", "melody", "vocal"},
                "structure": {"sections"},
                "features": {"drums", "bass", "melody"},
                "asr": {"lines"},
                "music": {"hook", "chords"},
                "genre": {"genre"}}
UNSUPPORTED_TODAY = {"clean_drums", "clean_bass", "clean_melody", "clean_vocals"}


def test_every_saved_fact_reaches_the_song(track):
    song = understand(track)
    assert song.track == NAME
    assert song.tempo.value == 120.0 and song.meter.value == 4
    assert song.bars.value == tuple(BARS)
    assert [(s.start_bar, s.end_bar, s.label.value) for s in song.sections.value] == [
        (0, 2, "intro"), (2, 6, "chorus"), (6, 9, "outro")]
    assert song.phrase_starts.value == (0, 4, 8)
    assert (song.hook.value.start_bar, song.hook.value.end_bar, song.hook.value.score) == (2, 6, 61.5)
    assert song.hook.value.similar_passages == ((6, 8),)
    assert song.key.value.name == "Ab major" and song.key.value.margin == 0.01
    assert song.chords.value[2] == "Db"
    assert isinstance(song.genre.value.family, str)
    assert set(song.missing()) == UNSUPPORTED_TODAY


def test_vocal_lines_have_bars_and_their_first_and_last_words(track):
    lines = understand(track).lines.value
    assert lines[0].first_word == "lantern" and lines[0].start_bar == 2
    assert lines[-1].last_word == "willow" and lines[-1].end_bar == 5
    assert all(ln.start_bar <= ln.end_bar for ln in lines)


def test_per_bar_facts_have_one_entry_per_downbeat_and_none_for_the_unsaved_last(track):
    song = understand(track)
    for fact in (song.energy, song.drums, song.bass, song.melody, song.vocal, song.chords):
        assert len(fact.value) == len(BARS)
    for fact in (song.energy, song.drums, song.bass, song.melody, song.vocal):
        assert fact.value[-1] is None


def test_presence_says_which_bars_a_part_plays_in(track):
    song = understand(track)
    assert song.drums.value[:3] == (False, True, True)     # -70 dB is absent, -30 dB against a -12 dB mix plays
    assert song.bass.value[:3] == (False, False, True)
    assert song.melody.value[0] is True
    assert song.vocal.value[:3] == (False, False, True)


@pytest.mark.parametrize("name, expected", [("chords", CHORD_ROOT), ("key", KEY), ("hook", HOOK), ("genre", GENRE),
                                            ("lines", LINE_START)])
def test_validated_figures_are_used_and_labelled_global(track, name, expected):
    fact = getattr(understand(track), name)
    assert fact.confidence == expected
    assert "global" in fact.method


@pytest.mark.parametrize("name", ["tempo", "meter", "bars", "sections", "phrase_starts", "energy", "drums", "bass", "melody", "vocal"])
def test_nothing_validated_means_no_confidence_and_says_so(track, name):
    fact = getattr(understand(track), name)
    assert fact.value is not None and fact.confidence is None and fact.method


def test_heuristic_scores_are_visible_but_never_become_confidence(track):
    song = understand(track)
    assert song.key.confidence == KEY and song.key.value.margin == 0.01    # tiny margin: readable, changes no figure
    assert song.hook.value.score == 61.5 and song.hook.confidence == HOOK
    intro = song.sections.value[0].label
    assert intro.confidence is None and "0.9" in intro.method
    assert "0.8" in song.sections.method


@pytest.mark.parametrize("lost", FILES)
def test_a_missing_file_is_explicit_and_costs_only_its_facts(track, lost):
    FILES[lost](track).unlink()
    song = understand(track)
    assert set(song.missing()) == LOST_WITHOUT[lost] | UNSUPPORTED_TODAY
    for name in LOST_WITHOUT[lost]:
        fact = getattr(song, name)
        assert fact.confidence is None and fact.method


@pytest.mark.parametrize("lost", FILES)
def test_a_damaged_file_is_a_missing_file(track, lost):
    FILES[lost](track).write_text("{not json", encoding="utf-8")
    song = understand(track)
    assert set(song.missing()) == LOST_WITHOUT[lost] | UNSUPPORTED_TODAY
    assert any("unreadable" in getattr(song, name).method for name in LOST_WITHOUT[lost])


def test_an_empty_directory_gives_a_song_of_explicit_gaps(tmp_path):
    song = understand(tmp_path / "tracks" / "99")
    assert len(song.missing()) == len(dataclasses.fields(song)) - 1
    assert all(trust(getattr(song, n), 0.0) is False for n in song.missing())
    assert all(getattr(song, n).method for n in song.missing())


def test_saved_json_of_the_wrong_shape_is_explicit_too(track):
    write(track / "analysis.json", {"version": 2, "grid": {"bpm": "fast"}})
    song = understand(track)
    assert song.tempo.value is None and "unusable" in song.tempo.method
    assert song.bars.value is None


def test_analysis_built_on_another_grid_is_not_read_as_this_song(track):
    write(track.parent.parent / "out" / f"music_{NAME}.json", {**music(), "chords": {"per_bar": ["C"] * 40}})
    write(track / "structure.json", {**structure(), "bars_version": 1})
    song = understand(track)
    assert song.chords.value is None and "another grid" in song.chords.method
    assert song.sections.value is None and "grid version" in song.sections.method


def test_chorus_label_from_repeated_lines_carries_its_measured_figure(track):
    chorus = understand(track).sections.value[1].label
    assert chorus.value == "chorus" and chorus.confidence == CHORUS_ASR and "global" in chorus.method


def test_chorus_label_from_reference_lyrics_is_surer(track):
    write(track / "structure.json", structure("lrclib+asr"))
    chorus = understand(track).sections.value[1].label
    assert chorus.value == "chorus" and chorus.confidence == CHORUS_REFERENCE


def test_change_points_keep_their_bars_but_assert_no_label(track):
    write(track / "structure.json", structure("fallback_analysis"))
    sections = understand(track).sections.value
    assert (sections[1].start_bar, sections[1].end_bar) == (2, 6)
    assert all(s.label.value is None and s.label.confidence is None for s in sections)
    assert "not asserted" in sections[1].label.method


def test_chorus_with_no_sung_word_is_not_asserted(track):
    st = structure()
    st["sections"][1]["first_word_s"] = None
    write(track / "structure.json", st)
    assert understand(track).sections.value[1].label.value is None


def test_no_music_analysis_falls_back_to_the_songwide_key_with_lower_trust(track):
    FILES["music"](track).unlink()
    key = understand(track).key
    assert key.value.name == "F minor" and key.confidence == KEY_SONGWIDE and "never saved" in key.method
    assert not trust(key, 0.5)


def test_trust_turns_a_decision_off_when_the_reading_is_weak(track):
    song = understand(track)
    assert trust(song.key, 0.7) and not trust(song.key, 0.8)
    assert not trust(song.genre, 0.5)
    assert not trust(song.tempo, 0.0)                       # unmeasured is not trusted, whatever the floor
    assert trust(Fact("x", 0.5, "m"), 0.5)
    assert not trust(Fact(None, None, "why"), 0.0)


def test_stem_check_is_read_per_stem_and_bass_is_explicitly_unsupported(track):
    a = analysis()
    a["stems"]["check"] = {"verdict": "revise", "score": 7.2, "findings": [
        {"code": "vocals_in_drums", "severity": 0.6}, {"code": "chopped_hits", "severity": 0.2},
        {"code": "gating", "severity": 0.3, "title": "vocals stem gated on and off"}]}
    write(track / "analysis.json", a)
    song = understand(track)
    assert song.clean_drums.value.clean is False
    assert song.clean_drums.value.findings == ("vocals_in_drums", "chopped_hits")
    assert song.clean_drums.value.worst_severity == 0.6
    assert song.clean_melody.value.clean is True
    assert song.clean_vocals.value.findings == ("gating",)
    assert song.clean_drums.confidence is None
    assert song.clean_bass.value is None and "bass" in song.clean_bass.method


def test_a_failed_stem_check_is_not_read_as_clean(track):
    a = analysis()
    a["stems"]["check"] = {"verdict": "error", "error": "ValueError: short"}
    write(track / "analysis.json", a)
    fact = understand(track).clean_vocals
    assert fact.value is None and "failed" in fact.method


def test_no_sung_words_is_an_empty_list_and_not_a_guess(track):
    write(track / "asr.json", {"words": []})
    lines = understand(track).lines
    assert lines.value == () and lines.confidence is None and "no words" in lines.method


def test_song_is_frozen_and_hashable(track):
    song = understand(track)
    with pytest.raises(dataclasses.FrozenInstanceError):
        song.tempo = None
    with pytest.raises(dataclasses.FrozenInstanceError):
        song.key.confidence = 1.0
    assert isinstance(hash(song), int)


def test_words_never_show_in_a_printed_song(track):
    printed = repr(understand(track))
    assert not any(word.strip(",.") in printed for word, _ in SUNG)


def test_no_audio_file_is_opened(track):
    """A hook on every file open in a fresh process, with stem files lying there to be read."""
    stems = track / "stems"
    stems.mkdir()
    (stems / "vocals.wav").write_bytes(b"RIFF")
    code = f"""
import sys
def guard(event, args):
    if event == "open" and str(args[0]).lower().endswith((".wav", ".mp3", ".flac", ".npy", ".npz")):
        raise AssertionError(f"opened audio: {{args[0]}}")
sys.addaudithook(guard)
from djai.lean.reason import understand
song = understand({str(track)!r})
assert song.genre.value is not None and song.lines.value
try:
    open({str(stems / "vocals.wav")!r}, "rb")
except AssertionError:
    print("guard works")
"""
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [str(SRC), os.environ.get("PYTHONPATH")])),
           "PYTHONUTF8": "1"}
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=120)
    assert done.returncode == 0, done.stderr
    assert "guard works" in done.stdout
