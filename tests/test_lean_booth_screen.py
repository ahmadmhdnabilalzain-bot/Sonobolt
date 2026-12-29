"""The screen's data and its JavaScript state (DJAI-560): what is drawn must be what the engine plays."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from djai.lean.booth import engine, library
from djai.lean.booth import score as booth_score
from djai.lean.booth_screen import export
from djai.lean.booth.song import DeckSong

RATE = 44100
STATE_JS = export.WEB / "state.js"
FILE_NAMES = ("mix", "instrumental", "beat_bass", "drums", "bass", "vocals", "other")


def _song(no, bpm=120.0, bars=16):
    n = int(round(bars * 4 * 60 / bpm * RATE))
    x = np.full((n, 2), 0.25, np.float32)
    return DeckSong(no, bpm, 0, bars, {k: x for k in FILE_NAMES})


SONGS = {"a": _song("a"), "b": _song("b")}
SCORE = {
    "bars": 16,
    "tempo": [[1, 120], [9, 120], [13, 124]],
    "plays": [
        {"id": "a1", "song": "a", "from": 1, "at": 1, "bars": 8, "moves": {"level": [[5, 0], [9, -60]]}},
        {"id": "b1", "song": "b", "from": 3, "at": 5, "bars": 8, "loop": 2, "reverse": True,
         "moves": {"beat": [[5, -60], [9, -60], [9, 0]], "hp": [[5, 2000], [9, 20]]}},
        {"id": "a2", "song": "a", "from": 9, "at": 13, "bars": 4, "time": 2},
    ],
    "scratches": [{"at": 4, "song": "b", "part": "voice", "cue_bar": 2, "spec": {"beats": 4}}],
}
RECEIPT = {"refused": None, "version": "v", "scratches": [{"scratch": 1, "at": 4, "refused": None, "did": {
    "beats": 4, "moves": [{"at": 1, "beats": 0.5, "from_ms": 0, "to_ms": 100, "shape": "hand"}], "fader": [[1, 1.25]]}}]}


def _states(data: Path, times: list[float]) -> list[dict]:
    script = (f"import {{stateAt}} from {json.dumps(STATE_JS.as_uri())};"
              "import {readFileSync} from 'node:fs';"
              f"const d = JSON.parse(readFileSync({json.dumps(str(data))}));"
              f"console.log(JSON.stringify({json.dumps(times)}.map((t) => stateAt(d, t))));")
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, check=True,
                                     text=True).stdout)


def test_plays_go_to_decks_that_are_free():
    assert export.decks(SCORE["plays"]) == [0, 1, 0]
    five = [{"song": str(i), "at": 1, "bars": 4} for i in range(5)]
    assert export.decks(five) == [0, 1, 2, 3, 4]
    back_to_back = [{"song": "a", "at": 1, "bars": 4}, {"song": "b", "at": 5, "bars": 4}]
    assert export.decks(back_to_back) == [0, 1]


def test_data_holds_the_mix_clock_the_songs_and_the_scratch_in_seconds():
    d = export.data(SCORE, RECEIPT, SONGS)
    assert len(d["beats"]) == 16 * 4 + 1 and d["beats"][4] == 2.0
    assert d["decks"] == 4 and set(d["songs"]) == {"a", "b"}
    assert len(d["songs"]["a"]["peaks"]["voice"]) == 32 * export.PEAKS_PER_S
    s = d["scratches"][0]
    assert (s["start"], s["end"], s["cue"], s["name"]) == (6.0, 8.0, 2.0, "written moves")
    assert len(s["record"]) == len(s["fader"]) == pytest.approx(2 * export.CURVE_HZ, abs=1)
    assert s["record"][0] == 0 and max(s["record"]) == pytest.approx(100, abs=1)       # ms of source from the cue
    assert s["fader"][10] == 1 and s["fader"][100] == 0
    assert len(s["zoom"]["peaks"]) > 300


def test_a_named_pattern_has_the_records_movement_too():
    score = {**SCORE, "scratches": [{"at": 4, "song": "b", "part": "voice", "cue_bar": 2, "spec": {"pattern": "chirp", "beats": 4}}]}
    receipt = {"version": "v", "scratches": [{"scratch": 1, "did": {"pattern": "chirp", "beats": 4}}]}
    s = export.data(score, receipt, SONGS)["scratches"][0]
    assert s["name"] == "chirp" and max(s["record"]) - min(s["record"]) > 50 and {0, 1} == set(s["fader"])


def _old_folder(tmp_path, no, key_in_song=None, sheet_key=None):
    folder = tmp_path / no
    folder.mkdir()
    audio = np.full((RATE * 8, 2), 3000, np.int16)
    for name in FILE_NAMES:
        np.save(folder / f"{name}.npy", audio)
    record = {"no": no, "bpm": 120.0, "beat0": 0, "bars": 4, "scale": 1 / 32767, "sections": []}
    (folder / "song.json").write_text(json.dumps({**record, **({"key": key_in_song} if key_in_song else {})}))
    if sheet_key:
        (folder / "sheet.json").write_text(json.dumps({"no": no, "bpm": 120.0, "bars": 4, "key": sheet_key}))
    return folder


def test_the_song_list_reads_every_folder_old_ones_too_and_says_not_known(tmp_path):
    _old_folder(tmp_path, "01", key_in_song={"key": "A minor", "camelot": "8A", "confidence": 0.6})
    _old_folder(tmp_path, "02", sheet_key={"key": "E minor", "camelot": "9A", "confidence": 0.05})     # key only in the sheet
    _old_folder(tmp_path, "03")
    rows = library.rows(tmp_path)
    assert [(r["camelot"], r["key_weak"]) for r in rows] == [("8A", False), ("9A", True), (None, False)]
    assert rows[0]["seconds"] == 8.0 and rows[0]["title"] is None and rows[0]["drums"] is None and rows[0]["sections"] == []
    said = library.text(rows, library.playing({"tempo": [[1, 121]], "plays": [{"song": "01", "at": 1, "bars": 4}]}, rows))
    assert "02 | 120 BPM | E minor 9A~ | 0:08 | 4 bars" in said and "goes: key and tempo" in said
    assert "03 | 120 BPM | key not known" in said and "drums not known | grid not known | goes: tempo" in said


def test_the_level_is_measured_once_and_again_when_the_audio_changes(tmp_path, monkeypatch):
    folder = _old_folder(tmp_path, "01")
    first = library.rows(tmp_path)[0]["lufs"]
    kept = json.loads((folder / "level.json").read_text())
    (folder / "level.json").write_text(json.dumps({**kept, "lufs": -99.0}))
    assert library.rows(tmp_path)[0]["lufs"] == -99.0 != first
    np.save(folder / "mix.npy", np.full((RATE * 9, 2), 3000, np.int16))
    assert library.rows(tmp_path)[0]["lufs"] != -99.0


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_sorting_matching_and_the_line_being_sung():
    lib = (export.WEB / "list.js").as_uri()
    script = (f"import * as L from {json.dumps(lib)};"
              "const rows = [{no:'a', bpm:128, camelot:'9A'}, {no:'b', bpm:null, camelot:null}, {no:'c', bpm:90, camelot:'2B'}];"
              "const song = {beat0: 0, bpm: 120, sections: [{lines: [{at: 1, text: 'x'}, {at: 5, text: 'y'}]}]};"
              "console.log(JSON.stringify([L.sorted(rows,'bpm').map(r=>r.no), L.sorted(rows,'camelot',true).map(r=>r.no),"
              "L.keyGoes('8A','9A'), L.keyGoes('8A','8B'), L.keyGoes('8A','9B'), L.keyGoes('8A',null), L.shifted('8A',1),"
              "L.tempoGoes(128,64), L.tempoGoes(128,110), L.currentLine(song, 0.5), L.currentLine(song, 6).text, L.barOf(song, 4)]));")
    out = json.loads(subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, check=True,
                                    text=True).stdout)
    assert out == [["c", "a", "b"], ["a", "c", "b"], True, True, False, None, "3A", True, False, None, "y", 3]


def test_a_refused_score_has_no_screen():
    with pytest.raises(ValueError, match="refused"):
        export.data(SCORE, {"refused": {"reason": "x"}}, SONGS)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_screen_shows_the_places_the_engine_plays(tmp_path):
    data = tmp_path / "data.json"
    data.write_text(json.dumps(export.data(SCORE, RECEIPT, SONGS)))
    tempo = booth_score.tempo_map(SCORE, RATE)
    bars = [1.0, 4.0, 6.5, 8.0, 10.25, 14.0]
    times = [booth_score.frame(tempo, b) / RATE for b in bars]
    states = _states(data, times)
    for bar, state in zip(bars, states):
        assert state["bar"] == pytest.approx(bar, abs=1e-3)
    at = dict(zip(bars, states))
    song_s = lambda song_bar: (song_bar - 1) * 2.0      # both songs are 120 BPM from frame 0
    assert at[1.0]["decks"][0]["time"] == pytest.approx(song_s(1), abs=0.002)
    assert at[1.0]["decks"][1] is None
    # reversed two-bar loop from song bar 3: each pass starts at its end and runs back
    assert at[6.5]["decks"][1]["time"] == pytest.approx(song_s(3 + 0.5), abs=0.002)
    assert at[8.0]["decks"][1]["time"] == pytest.approx(song_s(3 + 1.0), abs=0.002)
    assert at[14.0]["decks"][0]["time"] == pytest.approx(song_s(9.5), abs=0.002)
    assert at[6.5]["decks"][0]["level"] == pytest.approx(-22.5, abs=0.01)
    assert at[6.5]["decks"][1]["parts"]["beat"] == -60 and at[10.25]["decks"][1]["parts"]["beat"] == 0
    assert at[6.5]["decks"][1]["parts"]["music"] == -60          # the beat takes the music with it
    assert at[6.5]["decks"][1]["hp"] == pytest.approx(2000 * (20 / 2000) ** (1.5 / 4), rel=1e-3)
    assert at[4.0]["scratch"]["deck"] == 0 or at[4.0]["scratch"]["deck"] == 1
    assert at[6.5]["scratch"] is None and _states(data, [6.05])[0]["scratch"]["open"]        # past the fader's 2 ms ramp
    assert at[1.0]["balance"] == -1


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_roll_loop_reverse_brake_and_spinback_are_where_the_engine_plays_them(tmp_path):
    """The song's samples say where they are in it, so the rendered audio tells the engine's place in the song."""
    n = 32 * 2 * RATE
    ramp = np.repeat((np.arange(n, dtype=np.float32) / n * 0.5)[:, None], 2, axis=1)
    song = DeckSong("r", 120.0, 0, 32, {k: ramp for k in FILE_NAMES})
    cases = {
        "roll": ({"roll": {"at": 3, "beats": 4, "slice": 1}}, [2.5, 3.1, 3.6, 4.5]),
        "loop": ({"loop": 2}, [2.5, 3.5, 6.25]),
        "reverse": ({"reverse": True}, [2.5, 5.25]),
        "brake": ({"brake": {"at": 5, "beats": 4}}, [4.5, 5.25, 5.5]),
        "spinback": ({"spinback": {"at": 5, "beats": 2}}, [4.5, 5.1, 5.3]),
        "slow spinback": ({"spinback": {"at": 5, "beats": 4, "speed": 2}}, [5.25, 5.6]),
        "spinup": ({"spinup": {"beats": 4}}, [1.25, 1.6, 2.5]),
    }
    for name, (extra, bars) in cases.items():
        score = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "p", "song": "r", "from": 9, "at": 1, "bars": 8, **extra}]}
        audio = engine.render(score, {"r": song}, limit=False).audio[:, 0]
        data = tmp_path / f"{name}.json"
        data.write_text(json.dumps(export.data(score, {"version": "v"}, {"r": song})))
        times = [(b - 1) * 2.0 for b in bars]
        for bar, t, state in zip(bars, times, _states(data, times)):
            heard = audio[int(round(t * RATE))] / 10 ** (song.trim_db / 20) * n / 0.5 / RATE
            assert state["decks"][0]["time"] == pytest.approx(heard, abs=0.02), (name, bar)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_deck_says_its_tempo_phase_and_next_move(tmp_path):
    data = tmp_path / "d.json"
    data.write_text(json.dumps(export.data(SCORE, RECEIPT, SONGS)))
    first, scratching = _states(data, [2.0, 6.1])
    deck = first["decks"][0]
    assert deck["tempo"] == pytest.approx(0) and deck["phase"] == pytest.approx(0, abs=1)
    assert deck["next"] == {"beats": 12, "what": "level"}
    assert scratching["scratch"]["stroke"] == "forward" and scratching["scratch"]["name"] == "written moves"
    assert -0.1 < scratching["scratch"]["drift"] < 0.0              # the hand is slower than the platter here


def test_move_shapes_and_gate_follow_the_score(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    score = {"bars": 8, "tempo": [[1, 120]], "plays": [{
        "id": "p", "song": "a", "from": 1, "at": 1, "bars": 8, "gate": {"at": 5, "beats": 4, "every": 1, "open": 0.5},
        "moves": {"level": [[1, -20, "slow"], [3, 0, "hold"], [5, -10]], "voice.hp": [[1, 500]]}}]}
    data = tmp_path / "d.json"
    data.write_text(json.dumps(export.data(score, {"version": "v"}, SONGS)))
    deck = [s["decks"][0] for s in _states(data, [2.0, 6.0, 8.1, 8.4])]
    assert deck[0]["level"] == pytest.approx(-15) and deck[1]["level"] == pytest.approx(0)
    assert not deck[2]["silent"] and deck[3]["silent"]
    assert deck[2]["effect"] == "gate" and deck[2]["phase"] is None and deck[0]["effect"] is None and deck[0]["phase"] == 0
    assert deck[0]["partFx"] == {"voice": ["hp"]}
    shut = [m for m in deck[0]["marks"] if m["kind"] == "gate"]
    assert len(shut) == 4 and shut[0]["from"] == pytest.approx(8.25) and shut[0]["to"] == pytest.approx(8.5)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_every_script_of_the_screen_parses():
    for script in sorted(export.WEB.glob("*.js")):
        done = subprocess.run(["node", "--input-type=module", "--check"], input=script.read_bytes(), capture_output=True)
        assert done.returncode == 0, (script.name, done.stderr.decode()[:300])


def test_sound_and_cue_marks_are_placed_in_the_song_and_dropped_on_another_grid(tmp_path):
    folder = _old_folder(tmp_path, "01")
    kept = {"no": "01", "grid": [120.0, 0, 4], "cues": [{"bar": 3, "what": "drop"}],
            "sounds": [{"kind": "word", "word": "نجمة", "part": "voice", "bar": 1.5, "beats": 0.5}]}
    (folder / "sounds.json").write_text(json.dumps(kept))
    marks = library.rows(tmp_path)[0]["marks"]
    assert [(m["name"], m["at"], m["length"], m["cue"]) for m in marks] == [("نجمة", 1.0, 0.25, False), ("drop", 4.0, 0.0, True)]
    (folder / "sounds.json").write_text(json.dumps({**kept, "grid": [121.0, 0, 4]}))
    assert library.rows(tmp_path)[0]["marks"] == []


def test_the_screens_list_measures_nothing_and_agrees_with_the_library(tmp_path, monkeypatch):
    folder = _old_folder(tmp_path, "01", key_in_song={"key": "A minor", "camelot": "8A", "confidence": 0.6})
    (folder / "notes.json").write_text(json.dumps({"title": "Made Up", "artist": "Nobody"}))
    full = library.rows(tmp_path)[0]                        # measures and keeps, as before a set
    for name in ("measure", "heard"):
        monkeypatch.setattr(export.heard, name, lambda *a, **k: pytest.fail("measured"))
    row = export._rows(tmp_path)[0]
    for key in ("no", "title", "bpm", "key", "camelot", "key_weak", "seconds", "marks", "sections", "warnings"):
        assert row[key] == full[key], key
    assert row["artist"] == "Nobody" and row["energy"]
    assert len(row["wave"]) == export.ROW_PEAKS and max(row["wave"]) == 255
    fresh = _old_folder(tmp_path, "02")                     # never measured: not known, and still not measured
    assert [r["energy"] for r in export._rows(tmp_path)][1] is None and not (fresh / "heard.json").exists()


def test_peaks_are_the_same_read_as_whole_numbers():
    x = (np.random.default_rng(1).integers(-32768, 32767, (RATE + 137, 2))).astype(np.int16)
    song = DeckSong("p", 120.0, 0, 1, {"mix": x}, scale=1 / 32767)
    assert export.peaks(song, "mix") == export._peaks(x.astype(np.float32) / 32767, RATE // export.PEAKS_PER_S)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_effects_the_loaded_deck_the_crossfader_and_the_three_files(tmp_path):
    score = {"bars": 16, "tempo": [[1, 120]], "crossfader": {"a": "one", "b": "two", "points": [[1, 0], [5, 1]]}, "plays": [
        {"id": "one", "song": "a", "from": 1, "at": 1, "bars": 8, "colour": [{"kind": "flanger", "at": 2, "beats": 8, "amount": 0.7}],
         "fx": [{"kind": "colour.phaser", "at": 6, "beats": 4}], "moves": {"voice": [[3, 0], [3, -60]]}},
        {"id": "two", "song": "b", "from": 1, "at": 3, "bars": 8}]}
    data = tmp_path / "d.json"
    data.write_text(json.dumps(export.data(score, {"version": "v"}, SONGS)))
    state = (export.WEB / "state.js").as_uri()
    panels = (export.WEB / "panels.js").as_uri()
    words = (export.WEB / "list.js").as_uri()
    script = (f"import {{stateAt, loaded}} from {json.dumps(state)}; import {{threeFiles}} from {json.dumps(panels)};"
              f"import {{matches}} from {json.dumps(words)}; import {{readFileSync}} from 'node:fs';"
              f"const d = JSON.parse(readFileSync({json.dumps(str(data))}));"
              "const a = stateAt(d, 0.5), b = stateAt(d, 4.5), c = stateAt(d, 8.5);"
              "const row = {no:'07', title:'Glass Road', artist:'Nobody', camelot:'8A', key:null};"
              "console.log(JSON.stringify([a.decks[0].fx, b.decks[0].fx, loaded(d, 1, a.bar), [a.written.side, c.written.side],"
              "[b.decks[0].parts, a.decks[0].parts].map(threeFiles), matches(row, 'glass nob'), matches(row, 'glass 9a')]));")
    before, during, waiting, sides, files, yes, no = json.loads(subprocess.run(
        ["node", "--input-type=module", "-e", script], capture_output=True, check=True, text=True).stdout)
    assert [(f["name"], f["on"], f["amount"], f["beats"]) for f in before] == [("flanger", False, 0.7, 8), ("phaser", False, None, 4)]
    assert [(f["name"], f["on"]) for f in during] == [("flanger", True), ("phaser", False)]
    assert waiting["song"] == "b" and waiting["beats"] == 7
    assert sides[0] == 0 and sides[1] == 1 and files == ["instrumental", "full"] and yes and not no


def test_the_screen_reads_the_three_controls_and_a_scratch_of_each(tmp_path):
    n = 16 * 4 * RATE // 2
    mix, inst, bed = (np.full((n, 2), v, np.float32) for v in (0.8, 0.5, 0.2))
    song = DeckSong("t", 120.0, 0, 16, {"mix": mix, "instrumental": inst, "beat_bass": bed, "drums": bed, "bass": bed,
                                         "vocals": mix - inst, "other": inst - bed})
    assert max(export.peaks(song, "voice")) == round(0.3 * 255) and max(export.peaks(song, "music")) == round(0.3 * 255)
    assert max(export.peaks(song, "beat")) == round(0.2 * 255)
    for part, loud in (("music", 0.3), ("beat", 0.2), ("instrumental", 0.5)):
        score = {"bars": 8, "tempo": [[1, 120]], "plays": [{"id": "p", "song": "t", "from": 1, "at": 1, "bars": 8}],
                 "scratches": [{"at": 3, "song": "t", "part": part, "cue_bar": 2, "spec": {"pattern": "baby", "beats": 4}}]}
        receipt = {"version": "v", "scratches": [{"scratch": 1, "did": {"pattern": "baby", "beats": 4}}]}
        d = export.data(score, receipt, {"t": song})
        assert d["scratches"][0]["zoom"]["peaks"][300] == round(loud * 255) and set(d["songs"]["t"]["peaks"]) == {"beat", "voice", "music"}


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_bar_is_shown_as_the_grid_check_found_it_and_never_as_more(tmp_path):
    check = {"bars": 16, "off": [{"bar": 3, "off_ms": 40}], "disputed": [4], "not_judged": [5], "mended_rounds": 1}
    said = export._bar_check(check)
    assert said == {"off": [3], "disputed": [4], "notJudged": [5], "bars": 16} and export._bar_check(None) is None
    waves, panels = (export.WEB / "waves.js").as_uri(), (export.WEB / "panels.js").as_uri()
    script = (f"import {{barState}} from {json.dumps(waves)}; import {{gridSays}} from {json.dumps(panels)};"
              f"const c = {json.dumps(said)};"
              "console.log(JSON.stringify([[1,3,4,5,17].map((b) => barState(c, b)), barState(null, 1), gridSays({barCheck: c}),"
              "gridSays({barCheck: null})]));")
    bars, none, with_check, without = json.loads(subprocess.run(["node", "--input-type=module", "-e", script],
                                                                capture_output=True, check=True, text=True).stdout)
    assert bars == ["ok", "off", "disputed", "notJudged", "unchecked"] and none == "unchecked"
    assert with_check == {"text": "GRID 1 off, 1 disputed, 1 not judged of 16", "ok": False}
    assert without == {"text": "GRID not checked", "ok": False}
