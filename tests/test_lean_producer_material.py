"""The producer's song material (DJAI-683): what he knows about the song, on a made song folder with known notes."""
from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from djai.lean.booth.song import DeckSong
from djai.lean.producer import material, score, tunes

RATE, BPM, BARS, BEAT0 = 44100, 120.0, 8, 2205
BEAT = int(RATE * 60 / BPM)


def tone(midi: float, seconds: float, level: float = 0.3, harmonics=(1.0, 0.5, 0.25)) -> np.ndarray:
    t = np.arange(int(round(seconds * RATE))) / RATE
    hz = 440.0 * 2 ** ((midi - 69) / 12)
    x = sum(a * np.sin(2 * np.pi * hz * (k + 1) * t) for k, a in enumerate(harmonics))
    edge = np.minimum(1.0, np.minimum(t, t[::-1]) / 0.01)
    return (level * x * edge).astype(np.float32)


def track(notes, bars: int = BARS) -> np.ndarray:
    """``notes``: (beat from 0, beats, midi[, level])."""
    out = np.zeros(BEAT0 + bars * 4 * BEAT + RATE // 2, np.float32)
    for at, beats, midi, *level in notes:
        x = tone(midi, beats * 60 / BPM * 0.96, *level)
        a = BEAT0 + int(round(at * BEAT))
        out[a:a + len(x)] += x[:len(out) - a]
    return out


def write_folder(folder, voice, melody, bass, drums, sections=None, words=None, no: str = "7"):
    folder.mkdir(parents=True, exist_ok=True)
    stereo = {k: np.stack([v, v], 1) for k, v in (("voice", voice), ("melody", melody), ("bass", bass), ("drums", drums))}
    parts = {"drums": stereo["drums"], "bass": stereo["bass"], "vocals": stereo["voice"], "other": stereo["melody"],
             "beat_bass": stereo["drums"] + stereo["bass"]}
    parts["instrumental"] = parts["beat_bass"] + stereo["melody"]
    parts["mix"] = parts["instrumental"] + stereo["voice"]
    for name, x in parts.items():
        np.save(folder / f"{name}.npy", np.clip(np.rint(x / (1.5 / 32767)), -32767, 32767).astype(np.int16))
    (folder / "song.json").write_text(json.dumps({"no": no, "bpm": BPM, "beat0": BEAT0, "bars": BARS, "scale": 1.5 / 32767,
                                                  "sections": sections or []}))
    if words is not None:
        (folder / "words.json").write_text(json.dumps(words))
    return folder


def clicks(bars: int = BARS) -> np.ndarray:
    out = np.zeros(BEAT0 + bars * 4 * BEAT + RATE // 2, np.float32)
    rng = np.random.default_rng(1)
    hit = (rng.standard_normal(600) * np.exp(-np.arange(600) / 100) * 0.2).astype(np.float32)
    for k in range(bars * 4):
        out[BEAT0 + k * BEAT:BEAT0 + k * BEAT + 600] += hit
    return out


@pytest.fixture(scope="module")
def song_folder(tmp_path_factory):
    # two bars of C, two of A minor, twice; the voice sings in bars 1-2 and 5-6 and rests in between
    chord = {0: (48, 52, 55), 1: (45, 48, 52)}
    melody = [(bar * 4, 8, n + 12, 0.08) for bar, which in ((0, 0), (2, 1), (4, 0), (6, 1)) for n in chord[which]]
    bass = [(bar * 4 + k, 1, chord[which][0] - 12, 0.25) for bar, which in ((0, 0), (2, 1), (4, 0), (6, 1)) for k in range(8)]
    line = [(0, 1, 67), (1, 1, 69), (2, 2, 72), (4, 1, 71), (5, 1, 69), (6, 2, 67)]
    voice = [(b + at, n, m) for b in (0, 16) for at, n, m in line]
    words = [{"start": (BEAT0 + b * BEAT) / RATE + 0.01, "end": (BEAT0 + b * BEAT) / RATE + 0.3, "word": w}
             for b, w in ((0, "one"), (1, "two"), (2, "three"), (16, "one"), (17, "two"), (18, "three"))]
    return write_folder(tmp_path_factory.mktemp("store") / "7", track(voice), track(melody), track(bass), clicks(),
                        sections=[{"label": "verse", "start_bar": 0, "end_bar": 4}, {"label": "chorus", "start_bar": 4, "end_bar": 8}],
                        words=words)


@pytest.fixture(scope="module")
def loaded(song_folder):
    return material.load(song_folder)


def test_facts_are_what_the_score_check_takes(loaded):
    facts = loaded.facts()
    assert facts["bars"] == BARS
    assert list(facts["parts"]) == ["voice", "music", "melody", "drums", "bass"]
    made = {"bpm": 124, "bars": 16, "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
            "tracks": [{"name": "v", "part": "voice", "play": [{"take": [1, 9], "at": 1}]}]}
    assert score.check(made, facts) == []


@pytest.mark.parametrize("stretch", [0.5, 1, 2])
def test_a_take_lasts_exactly_its_bars_at_the_remix_tempo(loaded, stretch):
    x = loaded.take("voice", 1, 3, 128.0, stretch=stretch)
    assert x.shape == (int(round(2 * stretch * 4 * 60 / 128 * RATE)), 2) and x.dtype == np.float32


def test_a_take_of_the_voice_is_the_voice(loaded):
    x = loaded.take("voice", 1, 2, BPM)                      # at the song's own tempo nothing is moved
    said = np.stack([track([(0, 1, 67), (1, 1, 69), (2, 2, 72)])] * 2, 1)[BEAT0:BEAT0 + len(x)]
    assert np.abs(x - said).mean() < 0.005


def test_a_part_the_song_has_not_is_refused(loaded):
    with pytest.raises(ValueError, match="lead"):
        loaded.take("lead", 1, 2, BPM)


def test_key_and_chords_are_read_from_the_parts(loaded):
    assert loaded.key in ("C major", "A minor")
    at = {bar: name for bar, name in loaded.chords}
    assert at[1] == "C" and at[3] == "Am"


def test_sections_and_words_stand_on_song_bars(loaded):
    assert [(s["kind"], s["from"], s["to"]) for s in loaded.sections] == [("verse", 1, 5), ("chorus", 5, 9)]
    assert loaded.words[0]["word"] == "one" and 1 <= loaded.words[0]["from"] < 1.1
    assert loaded.words[3]["from"] == pytest.approx(5.0, abs=0.1)


def test_text_tells_him_the_song_without_a_title(loaded, song_folder):
    (song_folder / "notes.json").write_text(json.dumps({"title": "SECRET TITLE", "artist": "SECRET ARTIST"}))
    said = material.load(song_folder).text()
    assert "SECRET" not in said
    for part in ("120 BPM", "8 bars", "chorus 5-9", "THE VOICE", "bars 1.00-3.00", "bars 5.00-7.00", "rests", "one two three"):
        assert part in said, part


def test_long_singing_is_cut_at_its_widest_breaths(loaded):
    # ten bars' worth of syllables with short breaths, a wider one every two bars, in an 8 bar song
    voice = track([(k, 0.8 if k % 8 == 7 else 0.95, 62 + k % 5) for k in range(24)])
    song = DeckSong("9", BPM, BEAT0, BARS, {"vocals": np.stack([voice, voice], 1)})
    phrases = material._phrases(song)
    assert all(b - a <= 4.05 for a, b in phrases) and len(phrases) == 2                       # cut at the wider breath, bar 5
    assert phrases[1][0] == pytest.approx(5.0, abs=0.05)


def test_a_phrase_without_pitch_is_said(loaded):
    song = replace(loaded, phrases=[[1.0, 3.0], [5.0, 7.0]], pitched="x" * 32 + "." * 96, words=[])
    rows = [r for r in song.text().splitlines() if r.startswith("  bars ")]
    assert "no pitch" in rows[-1] and "no pitch" not in rows[0]


def test_a_maqam_is_named_and_new_parts_get_a_key_on_its_tonic():
    saba = [900, 1050, 0, 100, 400, 500, 700]                    # on A: half-flat second, minor third, low fourth
    circle = np.zeros(120)
    circle[[n // 10 for n in saba]] = 1000 / len(saba)
    found = {"kind": "quarter-tone mode", "tonic": 900, "tonic_sure": True, "notes": sorted(saba), "circle": circle.tolist(),
             "tuning_cents": 0}
    assert material._key_of_mode(found, "C major") == "A minor"
    assert material._maqam(found)["name"] == "saba"
    rast = {**found, "tonic": 0, "notes": [0, 200, 350, 500, 700, 900, 1050]}
    assert material._key_of_mode(rast, "F major") == "C major"


def test_the_instruments_sure_figure_is_the_hook_and_the_sung_line_keeps_its_own_name():
    sung = {"hook": material.tunes.Tune({"bars": 4, "notes": [], "where": [1], "part": "voice"}), "hook_raw": "raw"}
    figure = {"state": "sure", "bars": 2, "where": [9, 11, 13, 15], "take": [11, 13], "alike": 0.9, "agree": 0.8, "part": "melody",
              "notes": [[1, 1, 2, "G4", 0.9]], "raw": [[1, 1, 2, "G4+12", 0.9]]}
    out = material._with_figure(sung, figure)
    assert out["hook"].part == out["riff"].part == "melody" and out["hook"].from_ == 11 and out["hook"].sure == 0.72
    assert out["sung"].part == "voice" and out["sung_raw"] == "raw" and out["hook_raw"].notes[0][3] == "G4+12"
    unsure = material._with_figure(sung, {**figure, "state": "unsure"})
    assert unsure["hook"].part == "voice" and unsure["riff"].part == "melody" and unsure["sung"] == unsure["hook"]
    alone = material._with_figure(sung, None)                   # a score that asks for the singer's line finds it on every song
    assert alone["sung"] == alone["hook"] and alone["sung_raw"] == "raw" and "riff" not in alone


def test_the_text_holds_the_instrument_hook_the_loops_and_the_lyric_map(loaded):
    said = loaded.text()
    for part in ("THE SONG'S HOOK", "LOOPS OF THE SINGER", "LYRIC MAP", "1 bar:", "told apart by words"):
        assert part in said, part
    assert loaded.kept([(1, 9)])["lines"] == 1.0 and loaded.kept([])["lines"] == 0.0


def test_the_facts_of_the_song_reach_the_producer(loaded):
    facts = loaded.facts()
    assert {"peak", "dips"} <= set(facts) and facts["peak"]["from"] >= 1
    assert loaded.choice["first"] and loaded.choice["second"] and loaded.choice["why"]
    assert len(loaded.bass["bars"]) == BARS and loaded.bass["bars"][0]["cells"][0] == "C2"
    said = loaded.text()
    for part in ("FACTS OF THE SONG", "grid:", "beat line:", "emotional peak:", "bass line: read at", "build on, in this order"):
        assert part in said, part


def test_material_stands_on_the_corrected_grid(tmp_path):
    t = np.arange(int(0.18 * RATE)) / RATE
    kick = (0.7 * np.exp(-22 * t) * np.sin(2 * np.pi * (45 * t + 1.6 * (1 - np.exp(-40 * t))))).astype(np.float32)
    drums = np.zeros(BEAT0 + BARS * 4 * BEAT + RATE // 2, np.float32)
    for k in range(BARS * 4):
        a = BEAT0 + k * BEAT + int(0.009 * RATE)
        drums[a:a + len(kick)] += kick
    folder = write_folder(tmp_path / "6", np.zeros_like(drums), np.zeros_like(drums), np.zeros_like(drums), drums, no="6")
    song, grid = material.song_of(folder)
    assert grid["applied"] and (song.beat0 - BEAT0) / RATE * 1000 == pytest.approx(9, abs=2.5)


def test_words_that_were_never_read_say_not_read_never_an_empty_list(loaded, tmp_path):
    bare = replace(loaded, folder=tmp_path, words=[])                         # a folder with no transcription in it
    assert "no transcription" in bare.not_read["words"]
    assert bare.words_between(1, 9).startswith("words: not read (no transcription") and "[" not in bare.words_between(1, 9)
    assert "words: not read (no transcription" in bare.text()
    assert "not read" not in loaded.words_between(1, 9) and '"one"' in loaded.words_between(1, 9) and "words" not in loaded.not_read


def test_a_transcription_that_heard_nothing_under_a_singing_voice_is_not_read_either(loaded):
    deaf = replace(loaded, words=[])                                          # its folder does hold a transcription
    assert "heard none" in deaf.not_read["words"] and "not read" in deaf.words_between(1, 9)
    nobody = replace(loaded, words=[], phrases=[])
    assert "words" not in nobody.not_read and "nobody sings" in nobody.words_between(1, 9)
    assert loaded.words_between(3, 4) == "words: none sung in these bars"


def test_a_sung_line_that_could_not_be_read_is_said(loaded):
    mute = replace(loaded, tunes={k: v for k, v in loaded.tunes.items() if not k.startswith("sung")})
    assert "sung" in mute.not_read and "sung: not read" in mute.text() and "sung: not read" not in loaded.text()


def test_a_grid_that_was_left_alone_says_not_corrected_and_a_large_shift_asks_for_a_look(loaded):
    left = replace(loaded, grid={"applied": False, "why": "the hits scatter by 30 ms", "hits": 183, "by": "drums", "shift_ms": -22.7})
    row = next(r for r in left.text().splitlines() if "grid" in r)
    assert "grid not corrected" in row and "scatter" in row and "by hand" in row
    small = replace(loaded, grid={"applied": True, "shift_ms": 8.1, "hits": 175, "by": "kicks", "spread_ms": 7.6})
    assert "by hand" not in next(r for r in small.text().splitlines() if "grid" in r)


def test_every_take_the_material_offers_says_what_old_drums_it_holds(loaded, monkeypatch):
    assert loaded.take_drums("voice", 1, 3)["state"] == "ok" and loaded.clean_take("voice", 1, 3) == (1, 3)
    assert "old drums" not in loaded.text()                      # made tones over made clicks: nothing leaked
    dirty = {"state": "fault", "share": 0.07, "quiet_share": None, "under_db": -12.0, "hits_per_bar": 3.5}
    monkeypatch.setattr(material.take_clean, "take_drums", lambda m, part, a, b, highpass=None: dirty)
    dirtied = replace(loaded)                                    # a fresh one: what was measured is kept per material
    said = dirtied.text().splitlines()
    loops = [r for r in said if r.startswith("    from ")]
    assert loops and all("OLD DRUMS 7% (3.5 hits a bar): do not take" in r for r in loops)
    assert dirtied.clean_take("voice", 1, 3) is None


def test_a_take_that_is_clean_only_without_its_lows_says_so(loaded, monkeypatch):
    dirty = {"state": "fault", "share": 0.07, "quiet_share": None, "under_db": -12.0, "hits_per_bar": 3.5}
    monkeypatch.setattr(material.take_clean, "take_drums",
                        lambda m, part, a, b, highpass=None: dict(dirty, state="ok") if highpass else dirty)
    assert "clean with {\"kind\": \"eq\", \"highpass\": 250}" in replace(loaded).text()


def test_a_reading_of_old_drums_is_kept_in_the_song_folder_and_made_anew_when_a_part_changes(song_folder, tmp_path, monkeypatch):
    from djai.lean.producer import checks, take_clean

    folder = Path(shutil.copytree(song_folder, tmp_path / "7"))
    (folder / take_clean.KEPT).unlink(missing_ok=True)
    asked = []
    real = checks.old_heard
    monkeypatch.setattr(checks, "old_heard", lambda *a, **k: asked.append(1) or real(*a, **k))
    first = material.load(folder).take_drums("voice", 1, 3)
    assert asked and (folder / take_clean.KEPT).is_file() and not list(folder.glob("*.part"))
    other = material.load(folder)                                            # another stage of the same run
    del asked[:]
    at = time.perf_counter()
    again = other.take_drums("voice", 1, 3)
    assert time.perf_counter() - at < 2 and not asked and json.dumps(again) == json.dumps(first)
    os.utime(folder / "vocals.npy", ns=(1, 1))                               # a part written again
    material.load(folder).take_drums("voice", 1, 3)
    assert asked


def test_the_two_hooks_are_shown_side_by_side_and_said_to_differ(loaded):
    lyrics = {"by": "words", "lines": [{"text": "a", "places": [[3, 4]]}, {"text": "b", "places": [[5, 6], [7, 8], [13, 14]]}]}
    melody = tunes.Tune({"bars": 2, "from": 1, "where": [1, 3], "notes": [], "sure": 0.8, "basis": "", "part": "voice"})
    song = replace(loaded, lyrics=lyrics, tunes={"sung": melody})
    got = song.hooks
    assert got["words"] == {"line": 2, "times": 3, "places": [[5, 6], [7, 8], [13, 14]]}
    assert got["melody"] == {"bars": 2, "where": [1, 3]} and got["same"] is False
    row = next(r for r in song.text().splitlines() if "two hooks" in r)
    assert "L2 (sung 3 times) at bars 5-6, 7-8, 13-14" in row and "bars 1, 3 (2 bars long)" in row and "DIFFERENT places" in row
    near = replace(song, tunes={"sung": tunes.Tune({**melody, "where": [1, 7]})})
    assert near.hooks["same"] is True and "the same places" in near.text()
    sung_once = replace(song, lyrics={"by": "words", "lines": [{"text": "a", "places": [[3, 4]]}]}, tunes={})
    assert sung_once.hooks == {"words": None, "melody": None, "same": None, "sound": None} and "two hooks" not in sung_once.text()


def test_hook_means_one_thing_for_what_is_chopped_and_one_for_what_an_instrument_plays(loaded):
    lyrics = {"by": "words", "lines": [{"text": "b", "places": [[5, 6.5], [13, 14.2]]}]}
    melody = tunes.Tune({"bars": 2, "from": 1, "where": [1, 3], "notes": [], "sure": 0.8, "basis": "", "part": "voice"})
    song = replace(loaded, lyrics=lyrics, tunes={"sung": melody})
    assert song.hook_places("chop") == [(5, 6.5), (13, 14.2)]                   # the most sung line: what people sing along to
    assert song.hook_places("instrument") == [(1, 3), (3, 5)]                   # the strongest melody
    no_words = replace(song, lyrics={"by": "sound", "lines": []})
    assert no_words.hook_places("chop") == [(1, 3), (3, 5)]                     # no line repeats: chops from the melody too
    assert replace(no_words, tunes={}).hook_places("chop") == []
    with pytest.raises(ValueError):
        song.hook_places("drums")


def test_a_chord_read_once_and_foreign_to_the_key_is_unsure_and_its_neighbour_is_offered_instead():
    read = [[1, "Gm"], [9, "Cm"], [9.5, "Dbm"], [10, "Gm"], [11, "D"], [11.5, "Gm"], [13, "Cm"]]
    chords, doubtful = material.sure_chords(read, "G minor", 16)
    assert chords == [[1, "Gm"], [9, "Cm"], [10, "Gm"], [11, "D"], [11.5, "Gm"], [13, "Cm"]]           # the D of G minor stays
    assert doubtful == [{"at": 9.5, "read": "Dbm", "taken": "Cm"}]
    borrowed = material.sure_chords([[1, "Gm"], [3, "G"], [3.5, "Cm"]], "G minor", 8)                   # the neighbour nearest to it
    assert borrowed == ([[1, "Gm"], [3.5, "Cm"]], [{"at": 3, "read": "G", "taken": "Gm"}])
    assert material.sure_chords([[1, "F#"], [1.5, "C"]], "C major", 4) == ([[1, "C"]], [{"at": 1, "read": "F#", "taken": "C"}])


def test_a_chord_that_comes_back_or_lasts_is_left_as_read():
    again = [[1, "Gm"], [5, "Dbm"], [5.5, "Gm"], [9, "Dbm"], [9.5, "Gm"]]        # a borrowed chord normally returns
    held = [[1, "Gm"], [9, "Dbm"], [11, "Gm"]]                                   # two bars: someone plays it
    in_key = [[1, "Gm"], [3, "Bb"], [3.5, "Gm"]]
    for read in (again, held, in_key):
        assert material.sure_chords(read, "G minor", 16) == (read, [])


def test_a_foreign_chord_read_where_the_instruments_have_all_but_stopped_is_unsure_however_long():
    read = [[31.5, "Gm"], [33.5, "Dbm"], [36, "F7"]]
    chords, doubtful = material.sure_chords(read, "G minor", 40, quiet=lambda a, b: (a, b) == (33.5, 36))
    assert chords == [[31.5, "Gm"], [36, "F7"]] and doubtful == [{"at": 33.5, "read": "Dbm", "taken": "Gm"}]


def test_the_producer_is_told_which_chord_was_not_trusted(loaded):
    doubting = replace(loaded, doubtful=[{"at": 3.5, "read": "Dbm", "taken": "C"}])
    assert "bar 3.5 read as Dbm, taken as C" in doubting.text() and "unsure" not in loaded.text().split("CHORDS")[1].split("\n\n")[0]


def test_the_notes_of_a_looped_piece_are_read_from_the_voice_on_the_takes_grid(loaded):
    got = loaded.loop_notes((1, 2))                           # bar 1 of the made song: G, A, and a held C
    assert got["take"] == [1, 2] and got["state"] == "sure"
    assert [n[:4] for n in got["notes"]] == [[1, 1, 4, "G4"], [1, 5, 4, "A4"], [1, 9, 8, "C5"]]
    assert loaded.loop_notes({"take": [3, 4], "at": 9})["notes"] == "not sure"                  # nobody sings there


def test_a_hook_the_words_cannot_see_is_found_by_its_sound(loaded):
    lyrics = {"by": "words", "lines": [{"text": "b", "places": [[1, 2], [3, 4]]}]}
    melody = tunes.Tune({"bars": 2, "from": 1, "where": [1], "notes": [], "sure": 0.5, "basis": "", "part": "voice"})
    base = replace(loaded, lyrics=lyrics, tunes={"sung": melody}, pitched="x" * 128, words=[{"from": 1.0, "to": 1.2, "word": "b"}],
                   returning={"bars": 2, "where": [3, 5, 7, 9], "heard": [3, 5, 7, 9]})
    assert base.hooks["sound"] == {"bars": 2, "where": [3, 5, 7, 9]}
    leak = {"bars": 2, "where": [3, 5, 7, 9], "heard": [3, 5, 7]}                 # three returns witnessed: it may be a leak
    assert replace(base, returning=leak).hooks["sound"] is None and replace(base, returning=leak).hook_places("chop") == [(1, 2), (3, 4)]
    assert base.hook_places("chop") == [(3, 5), (5, 7), (7, 9), (9, 11)] == base.hook_places("instrument")   # the melody is sung once
    assert "its words were not read" in base.text()
    heard = replace(base, words=[{"from": w + k / 4, "to": w + k / 4 + 0.1, "word": "b"} for w in (3, 5, 7, 9) for k in range(4)])
    assert heard.hooks["sound"] is None and heard.hook_places("chop") == [(1, 2), (3, 4)]        # words read: the most sung line
    often = [3, 5, 7, 9, 11, 13]                                                  # three times as often as the line: it wins
    read_too = [{"from": w + k / 4, "to": w + k / 4 + 0.1, "word": "b"} for w in often for k in range(4)]
    many = replace(base, words=read_too, returning={"bars": 2, "where": often, "heard": often})
    assert many.hooks["sound"] == {"bars": 2, "where": often} and "  sung most: bars 3, 5" in many.text()
    assert replace(base, returning={"bars": 2, "where": [3, 5], "heard": [3, 5]}).hooks["sound"] is None           # it does not return enough
    assert replace(base, lyrics={"by": "words", "lines": []}).hooks["sound"] is None             # no most sung line to beat


def test_the_passage_that_returns_most_is_counted_by_its_pitches():
    one = [60.0, None, 62.0, 64.0] * 4
    other = [float(67 + (k % 5)) for k in range(16)]
    sung = one * 2 + other * 2 + one * 2 + [None] * 32 + one * 2                   # bars 1, 2, 5, 6, 9, 10 sing the same
    assert tunes.most_sung(sung) == {"bars": 2, "where": [1, 5, 9]}
    assert tunes.most_sung([None] * 64) is None


def test_a_return_is_witnessed_as_sung_where_it_is_voiced_and_about_as_loud_as_the_singing():
    full, half = [60.0] * 32, ([60.0] * 8 + [None] * 8) * 2                         # two bars all voiced, and half voiced
    sung = full + half + full + full + full * 3                                    # bars 1, 3, 5, 7, then more singing
    level = [-20.0] * 64 + [-33.0] * 32 + [-31.0] * 32 + [-20.0] * 96                             # bar 5 is 13 dB under the middle, bar 7 11
    assert tunes.witnessed({"bars": 2, "where": [1, 3, 5, 7]}, sung, level) == [1, 7]
    assert tunes.witnessed({"bars": 2, "where": [1]}, [None] * 32, [-90.0] * 32) == []


def test_where_the_songs_instruments_stand_alone_is_read_from_the_levels():
    bars = 64
    sung = [not (k < 4 or 44 <= k < 52 or 20 <= k < 26) for k in range(bars)]
    voice = [-20.0 if s else -117.0 for s in sung]
    melody = [-30.0 if 20 <= k < 26 else -18.0 if 44 <= k < 52 else -20.0 for k in range(bars)]   # 21-27 is a quiet gap
    music = [-15.0 if 8 <= k < 12 else -40.0 for k in range(bars)]
    got = material.alone_stretches(sung, voice, {"melody": melody, "music": music})
    assert got == [[45, 53, "melody"]]                                          # not the quiet gap, not the intro
    end = [k < 60 for k in range(bars)]                                         # nothing else but the last four bars: they count
    assert material.alone_stretches(end, [-20.0 if s else -117.0 for s in end], {"melody": [-20.0] * bars}) == [[61, 65, "melody"]]
    assert material.alone_stretches(sung, [-45.0] * 40 + [-45.0] * 24, {"melody": melody}) == []   # his voice is there: no stretch


def test_the_places_a_recording_can_lead_are_the_figures_and_the_instrumental_passages(loaded):
    figure = tunes.Tune({"bars": 2, "from": 1, "where": [1, 9], "notes": [], "sure": 0.9, "basis": "", "part": "melody"})
    m = replace(loaded, tunes={"riff": figure}, alone=[[45, 53, "melody"]])
    assert m.hook_places("record") == [(1, 3, "melody"), (9, 11, "melody"), (45, 53, "melody")]
    assert "the song's instruments alone: bars 45-53, melody part" in m.text()
    sung = tunes.Tune({**figure, "part": "voice"})
    assert replace(m, tunes={"riff": sung}, alone=[]).hook_places("record") == [] and isinstance(loaded.alone, list)
    low = tunes.Tune({**figure, "part": "bass"})                      # a bass line is no place for a recording to lead
    assert replace(m, tunes={"riff": low}, alone=[]).hook_places("record") == []
