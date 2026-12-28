"""The rehearsal (DJAI-573, 574): a join played alone and read beat by beat. Synthetic songs: these show the readings are of
what is written, not how a join sounds."""
from __future__ import annotations

import json
import os

import numpy as np
import pytest

pytest.importorskip("scipy")

from djai.lean.booth import rehearse  # noqa: E402
from djai.lean.booth.song import load as deck_song_load  # noqa: E402
from booth_three import three  # noqa: E402

RATE = 44100
BEAT = RATE // 2
BAR = 4 * BEAT


_WHEEL = {0: "8A", 6: "2A"}


def _folder(root, no, late_ms=0.0, bars=16, up=0, sung=None):
    """Kick on every beat (``late_ms`` late), a bass, a voice and a chord; words.json with one word a bar."""
    root.mkdir(parents=True)
    n = bars * BAR + RATE
    t = np.arange(n) / RATE
    hit = np.arange(int(0.2 * RATE)) / RATE
    drums = np.zeros(n)
    for k in range(bars * 4):
        i = k * BEAT + int(late_ms * RATE / 1000)
        drums[i:i + len(hit)] += 0.6 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.05)
    parts = {"drums": drums, "bass": 0.15 * np.sin(2 * np.pi * 55 * t), "vocals": 0.1 * np.sin(2 * np.pi * 440 * 2 ** (up / 12) * t) * (1.0 if sung is None else
                                                                                         np.isin((t // 2).astype(int), sung)),
             "other": 0.05 * sum(np.sin(2 * np.pi * hz * 2 ** (up / 12) * t) for hz in (220, 262, 330))}
    parts["mix"] = sum(parts.values())
    parts |= three(parts)
    for name, x in parts.items():
        np.save(root / f"{name}.npy", np.stack((x, x), 1).astype(np.float32))
    (root / "song.json").write_text(json.dumps({"no": no, "bpm": 120.0, "beat0": 0, "bars": bars,       # a folder has its key
                                                "key": {"camelot": _WHEEL[up % 12]}}))
    (root / "words.json").write_text(json.dumps([{"start": 2.0 * k + 0.5, "end": 2.0 * k + 0.9, "word": f"w{k}", "p": 1}
                                                 for k in range(bars)]))


def _cpu() -> float:
    t = os.times()
    return t.user + t.system + t.children_user + t.children_system


@pytest.fixture(scope="module")
def songs(tmp_path_factory):
    root = tmp_path_factory.mktemp("rehearse")
    _folder(root / "01", "01")
    _folder(root / "02", "02", late_ms=20)
    return root


def _score(**second):
    """Song 02 comes in over song 01 in mix bars 5 to 8."""
    return {"bars": 12, "tempo": [[1, 120]], "plays": [
        {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 8},
        {"id": "b", "song": "02", "from": 1, "at": 5, "bars": 8, **second}]}


def test_it_reads_the_join_beat_by_beat(songs, tmp_path):
    r = rehearse.rehearse(_score(), songs, 4, 10, cache=tmp_path)
    assert r["bars"] == [4, 10] and len(r["beats"]) == 24
    rows = {(x["bar"], x["beat"]): x for x in r["beats"]}
    assert list(rows[4, 1]["levels"]) == ["a"] and set(rows[6, 2]["levels"]) == {"a", "b"} and list(rows[9, 1]["levels"]) == ["b"]
    assert rows[6, 2]["kicks_apart_ms"] == pytest.approx(20, abs=3)
    assert rows[6, 2]["two_basses"] and rows[6, 2]["two_voices"] and not rows[4, 1]["two_basses"]
    assert r["key_apart"] == 0 and r["energy"]["in"] > r["energy"]["before"]
    assert [w for _, w in r["words"]["b"]] == ["w0", "w1", "w2", "w3", "w4"] and r["words"]["b"][0][0] == pytest.approx(5.25)
    failed = {f["name"] for f in r["findings"] if f["judged"] and not f["passed"]}
    assert {"two_basses", "two_voices"} <= failed
    assert "measurements, not hearing" in r["text"] and "HEARD: nobody" in r["text"] and r["heard"] is None


def test_what_the_score_takes_out_is_gone_from_the_reading(songs):
    r = rehearse.rehearse(_score(moves={"low": [[5, -60]], "voice": [[5, -60]]}), songs, 5, 9)
    assert not any(x["two_basses"] or x["two_voices"] for x in r["beats"])
    assert all(x["levels"]["b"]["bass"] < -45 for x in r["beats"])


def test_two_to_four_ways_of_a_join_are_one_table_and_one_join_is_quick(songs, tmp_path):
    ways = {"both": _score(), "bass out": _score(moves={"low": [[5, -60]]})}
    rehearse.rehearse(ways["both"], songs, 5, 9, cache=tmp_path)          # the join itself: its four bars
    started = _cpu()
    rehearse.rehearse(ways["both"], songs, 5, 9, cache=tmp_path)
    assert _cpu() - started < 10                  # processor time, its stretch programs included: a busy machine only waits
    out = rehearse.compare(ways, songs, 5, 9, cache=tmp_path)
    table = out["text"].splitlines()
    assert table[2].startswith("both | ") and "| 16 | 16 |" in table[2] and "| 0 | 16 |" in table[3]
    assert "2 to 4" in rehearse.compare({"one": _score()}, songs, 5, 9)["text"]


def test_bars_outside_the_mix_and_a_bad_score_are_refused_in_words(songs):
    assert "inside the mix" in rehearse.rehearse(_score(), songs, 9, 20)["text"]
    assert "NOT PLAYED" in rehearse.rehearse(_score(key=9), songs, 5, 9)["text"]


def test_a_rehearsal_with_loop_brake_and_fades_together_plays(songs):
    r = rehearse.rehearse(_score(loop=1, fade_in_ms=2000, brake={"at": 11, "beats": 4}), songs, 5, 13)
    assert len(r["beats"]) == 32


def test_a_play_that_ducks_under_another_can_be_rehearsed_and_checked(songs, tmp_path):
    from djai.lean.booth import run

    score = {"bars": 6, "tempo": [[1, 120]], "plays": [
        {"id": "a", "song": "01", "from": 1, "at": 1, "bars": 6},
        {"id": "b", "song": "02", "from": 1, "at": 1, "bars": 6, "moves": {"beat": [[1, -60]]},
         "duck": {"under": "a", "of": "kick", "depth_db": 9}}]}
    assert "refused" not in rehearse.rehearse(score, songs, 2, 4)
    assert run.run(score, songs, tmp_path / "out") in (0, 2)      # played and checked, whatever the checks say


def test_quiet_kicks_off_the_beat_are_still_compared_and_the_join_is_summed_up(tmp_path):
    for no, late in (("01", 0.0), ("02", 20.0)):
        _folder(tmp_path / no, no)
        n = 16 * BAR + RATE
        hit = np.arange(int(0.2 * RATE)) / RATE
        drums = np.zeros(n)
        for bar in range(16):
            for eighth in (0, 3, 6):                                     # 3 + 3 + 2, 30 dB down
                i = bar * BAR + eighth * BEAT // 2 + int(late * RATE / 1000)
                drums[i:i + len(hit)] += 0.02 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.05)
        np.save(tmp_path / no / "drums.npy", np.stack((drums, drums), 1).astype(np.float32))
    r = rehearse.rehearse(_score(), tmp_path, 5, 9)
    assert sum(x["kicks_apart_ms"] is not None for x in r["beats"]) >= 10
    assert "median +20 ms" in r["kicks_join"] and "drift +0 ms" in r["kicks_join"] and "nudge b by -20 ms" in r["kicks_join"]
    assert any("song by itself" in line and "grid of" in r["text"] for line in r["grid"])


def test_a_deck_without_kicks_is_named(songs, tmp_path):
    r = rehearse.rehearse(_score(moves={"beat": [[5, -60]]}), songs, 5, 9)
    assert r["kicks_join"] == "kicks in the join: not enough kicks in b"


def test_the_cut_of_the_window_is_no_click_and_before_and_after_are_read(songs):
    r = rehearse.rehearse(_score(), songs, 5, 9)
    assert not [f for f in r["findings"] if f["name"] == "click" and not f["passed"] and f["bar"] in (5, 8)]
    assert r["energy"]["before"] is not None and r["energy"]["after"] is not None


def test_a_pick_up_is_a_hit_of_its_own_and_stays_out_of_the_gap(tmp_path):
    for no in ("01", "02"):
        _folder(tmp_path / no, no, late_ms=20.0 if no == "02" else 0.0)
    drums = np.load(tmp_path / "02" / "drums.npy")
    hit = np.arange(int(0.2 * RATE)) / RATE
    for bar in range(16):                                   # an extra kick a sixteenth before beat 3
        i = bar * BAR + 2 * BEAT - BEAT // 4
        drums[i:i + len(hit)] += (0.6 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.03))[:, None].astype(np.float32)
    np.save(tmp_path / "02" / "drums.npy", drums)
    r = rehearse.rehearse(_score(), tmp_path, 5, 9)
    assert "median +20 ms, worst +2" in r["kicks_join"] and "drift +0 ms" in r["kicks_join"], r["kicks_join"]
    assert any("b has a hit of its own" in w for row in r["beats"] for w in row["own_hits"])
    assert all(abs(row["kicks_apart_ms"]) < 30 for row in r["beats"] if row["kicks_apart_ms"] is not None)


@pytest.mark.parametrize("gaps, words", [([1, 2, 0, -1, 1, 2], "no nudge needed"), ([0, 2, 10, 14, 30, 34], "grid drifts"),
                                         ([-30, 30, -30, 30, -30, 30, -30, 30], "jumps about"), ([5], "nothing to measure")])
def test_the_gap_says_what_to_do(gaps, words):
    from djai.lean.booth import kicks

    assert words in kicks.summary(gaps, ("a", "b"))


def test_the_last_line_names_what_is_wrong_worst_first_and_never_says_passed_then(songs, tmp_path):
    for no, more in (("01", {}), ("02", {"late_ms": 34.0, "up": 6})):
        _folder(tmp_path / no, no, **more)
    r = rehearse.rehearse(_score(), tmp_path, 5, 9)
    last = r["text"].splitlines()[-1]
    assert last.startswith("VERDICT, do not sign") and "passed" not in last
    assert [p["what"] for p in r["problems"]][:3] == ["voices", "kicks", "key"], r["problems"]
    assert "two voices sing over each other on 16 beats" in last and "b's kicks sit +34 ms" in last and "keys 6 steps" in last


def test_a_meant_clash_is_named_as_meant(songs):
    score = {**_score(moves={"low": [[5, -60]]}), "meant": [{"what": "voices", "why": "call and answer"}]}
    r = rehearse.rehearse(score, songs, 5, 9)
    voices = next(p for p in r["problems"] if p["what"] == "voices")
    assert voices["meant"] == "call and answer" and "(meant: call and answer)" in r["text"].splitlines()[-1]
    assert "meant" in rehearse.rehearse({**_score(), "meant": [{"what": "drums"}]}, songs, 5, 9)["text"]


def test_a_silent_deck_is_compared_with_no_more(tmp_path):
    for no, more in (("01", {}), ("02", {"late_ms": 40.0})):
        _folder(tmp_path / no, no, **more)
    score = _score()
    score["plays"][0]["moves"] = {"level": [[7, 0], [7, -60]]}                       # a is gone from bar 7 on
    r = rehearse.rehearse(score, tmp_path, 5, 9)
    assert not any(row["own_hits"] for row in r["beats"] if row["bar"] >= 7)
    assert "hit of its own" not in r["text"].split("kicks in the join")[0]


def test_the_best_repair_holds_the_voice_out_and_nudges_the_kicks(tmp_path):
    for no, more in (("01", {}), ("02", {"late_ms": 30.0})):
        _folder(tmp_path / no, no, **more)
    score = _score(moves={"low": [[5, -60]]})
    r = rehearse.rehearse(score, tmp_path, 5, 9, repair=True, cache=tmp_path / "cache")
    fix = r["repair"]
    assert any("voice out" in c for c in fix["changes"]) and any("nudge_ms -30" in c for c in fix["changes"]), fix
    assert not any("voices" in s or "kicks" in s for s in fix["left"])
    after = rehearse.rehearse(fix["score"], tmp_path, 5, 9)
    assert not {p["what"] for p in after["problems"]} & {"voices", "kicks"}
    assert "BEST REPAIR found" in r["text"] and r["text"].splitlines()[-1].startswith("VERDICT")


def test_a_loud_drop_after_the_window_does_not_hide_the_quiet_kicks_inside_it(tmp_path):
    for no, late in (("01", 0.0), ("02", 20.0)):
        _folder(tmp_path / no, no, late_ms=late)
    drums = np.load(tmp_path / "02" / "drums.npy")
    drums[:4 * BAR] *= 0.1          # 20 dB quieter until the drop after the window (at 40 dB it is leakage, not a kick)
    np.save(tmp_path / "02" / "drums.npy", drums)
    r = rehearse.rehearse(_score(), tmp_path, 5, 9)
    assert "median +20 ms" in r["kicks_join"], r["kicks_join"]


def test_kicks_that_cannot_be_read_under_two_drum_parts_are_said_in_the_verdict(tmp_path):
    for no in ("01", "02"):
        _folder(tmp_path / no, no)
    t = np.arange(16 * BAR + RATE) / RATE
    drone = (0.05 * np.sin(2 * np.pi * 4000 * t)).astype(np.float32)            # drums up, and no kick in them
    np.save(tmp_path / "02" / "drums.npy", np.stack((drone, drone), 1))
    r = rehearse.rehearse(_score(), tmp_path, 5, 9)
    assert "kicks not judged" in r["text"].splitlines()[-1], r["text"].splitlines()[-1]


def test_the_songs_sections_are_read_with_how_sure_each_is_and_unsure_never_reads_as_fact(tmp_path):
    for no in ("01", "02"):
        _folder(tmp_path / no, no)
    plain = rehearse.rehearse(_score(), tmp_path, 5, 9)
    assert "sections of" not in plain["text"]                             # no file: as before
    made = [{"label": "verse", "number": 1, "start_bar": 0, "end_bar": 2, "start_s": 0.0, "end_s": 4.0, "certainty": "likely"},
            {"label": "chorus", "number": 1, "start_bar": 2, "end_bar": 8, "start_s": 4.0, "end_s": 16.0, "certainty": "unsure"}]
    (tmp_path / "02" / "structure.json").write_text(json.dumps({"version": 2, "sections": made, "warnings": []}))
    r = rehearse.rehearse(_score(), tmp_path, 5, 9)
    assert "sections of b: verse (likely) from mix bar 5; chorus? (unsure) from mix bar 7" in r["text"]
    from djai.lean.booth import sections

    assert sections.listed(tmp_path / "02")[1]["certainty"] == "unsure"
    assert sections.named(sections.listed(tmp_path / "02")[1]) == "chorus? (unsure)"
    assert "chorus 1: bars 3-8, unsure" in sections.text(tmp_path / "02")


def test_the_analysis_grids_doubts_stand_beside_the_song_when_the_folder_holds_them(tmp_path):
    for no in ("01", "02"):
        _folder(tmp_path / no, no)
    (tmp_path / "02" / "analysis_v2.json").write_text(json.dumps({"grid_marks": {"not_sure": ["beat 1 may be beat 3."],
                                                                                 "live_tempo": True}}))
    text = rehearse.rehearse(_score(), tmp_path, 5, 9)["text"]
    assert "b: analysis grid: not sure: beat 1 may be beat 3.; played at a live tempo" in text and "a: analysis grid" not in text


def _drifting(root, total_ms):
    """Song 02's kicks fall behind steadily, from 0 to ``total_ms`` late over the join (mix bars 5 to 9 are its 1 to 5)."""
    for no in ("01", "02"):
        _folder(root / no, no)
    n = 16 * BAR + RATE
    hit = np.arange(int(0.2 * RATE)) / RATE
    drums = np.zeros(n)
    for k in range(16 * 4):
        i = k * BEAT + int(total_ms * min(k / 15, 1.0) * RATE / 1000)
        drums[i:i + len(hit)] += (0.6 * np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.05))[: max(n - i, 0)]
    np.save(root / "02" / "drums.npy", np.stack((drums, drums), 1).astype(np.float32))


def test_the_repair_rides_the_pitch_to_hold_drifting_kicks_and_says_before_and_after(tmp_path):
    _drifting(tmp_path, 32.0)
    quiet = _score(moves={"low": [[5, -60]], "voice": [[5, -60]]})
    r = rehearse.rehearse(quiet, tmp_path, 5, 9, repair=True, cache=tmp_path / "cache")
    fix = r["repair"]
    assert any(c.startswith("ride b's pitch") for c in fix["changes"]), fix["changes"]
    assert abs(fix["kicks_before"]["drift"]) > 15 and abs(fix["kicks_after"]["drift"]) < 6
    assert abs(fix["kicks_after"]["worst"]) < 10
    assert "kicks before: median" in r["text"] and "after: median" in r["text"]
    ride = next(p for p in fix["score"]["plays"] if p["id"] == "b")["ride"]
    assert ride[-1][1] == pytest.approx(0, abs=0.1) or ride[-1][0] == 13                 # home after the join, or as far as it can


def test_no_ride_is_offered_where_the_pairs_do_not_agree_or_would_need_too_much(tmp_path):
    jumpy = [(5 + k / 4, 30.0 if k % 2 else -30.0) for k in range(12)]
    steep = [(5 + k / 4, 12.0 * k) for k in range(8)]
    few = [(5 + k / 4, 2.0 * k) for k in range(5)]
    play = _score()["plays"][1]
    assert all(rehearse.ride_for(_score(), play, pairs) is None for pairs in (jumpy, steep, few))
    assert rehearse.ride_for(_score(), play, [(5 + k / 2, 3.0 * k) for k in range(8)]) is not None


@pytest.mark.parametrize("ride, words", [([[5, 0], [6, 40]], "more than 0.5 %"), ([[5, 0], [4, 1]], "after the one before"),
                                         ([[1, 0]], "outside this play"), ([[5, 500]], "at most 100")])
def test_a_ride_a_hand_could_not_make_is_refused_in_words(songs, ride, words):
    assert words in rehearse.rehearse(_score(ride=ride), songs, 5, 9)["text"]


def test_the_repair_says_why_it_offers_no_ride(tmp_path):
    jumpy = [(5 + k / 4, 30.0 if k % 2 else -30.0) for k in range(12)]
    steep = [(5 + k / 4, 12.0 * k) for k in range(8)]
    play = _score()["plays"][1]
    why = [rehearse._ride_from(_score(), play, pairs)[1] for pairs in (jumpy, steep, jumpy[:4])]
    assert "12 pairs" in why[0] and "%) within 8 ms" in why[0] and "70 % on the line" in why[0]
    assert "at most 5 ms a second" in why[1] and why[2] == "4 kick pairs, a ride needs 6"
    _drifting(tmp_path, 32.0)
    r = rehearse.rehearse(_score(moves={"beat": [[5, 0]]}, ride=[[5, 0], [6, 0]]), tmp_path, 5, 9, repair=True,
                          cache=tmp_path / "cache")
    assert "no ride: the play already has a ride" in r["text"]


def test_the_column_heads_say_drums_bass_voice_melody_in_the_order_the_numbers_come(tmp_path):
    for no in ("01", "02"):
        _folder(tmp_path / no, no)
    silent = np.zeros((16 * BAR + RATE, 2), np.float32)
    for part in ("drums", "bass", "other", "instrumental", "beat_bass"):    # song 01: the voice alone
        np.save(tmp_path / "01" / f"{part}.npy", silent)
    r = rehearse.rehearse(_score(), tmp_path, 3, 5)
    head = next(line for line in r["text"].splitlines() if line.startswith("bar.beat"))
    row = next(line for line in r["text"].splitlines() if line.startswith("3.1 |"))
    letters = head.split("|")[2].split()[1:5]
    values = row.split("|")[2].split()
    assert letters == ["D", "B", "V", "M"] and [x != "." for x in values] == [False, False, True, False]
    from djai.lean.booth import sheet

    measured = sheet.measure(deck_song_load(tmp_path / "01"))
    lines = sheet.text(measured).splitlines()
    assert lines[2].startswith("bar | D B V M |") and lines[3].split("|")[1].split()[2] != "0"
    assert [lines[3].split("|")[1].split()[k] for k in (0, 1, 3)] == ["0", "0", "0"]


def test_a_voice_that_is_switched_off_says_no_words(songs):
    r = rehearse.rehearse(_score(moves={"voice": [[7, 0], [7, -60]]}), songs, 5, 9)
    assert [w for _, w in r["words"]["b"]] == ["w0", "w1"] and len(r["words"]["a"]) == 4
    r = rehearse.rehearse(_score(moves={"voice": [[5, -60]]}), songs, 5, 9)
    assert r["words"]["b"] == [] and "words of b" not in r["text"]


def test_a_dead_button_is_refused_by_the_score_check(songs):
    def said(**more):
        return rehearse.rehearse({**_score(), **more}, songs, 5, 9)["text"]

    def scratched(**spec):
        return said(scratches=[{"at": 6, "song": "01", "part": "voice", "cue_bar": 2, "spec": {"beats": 4, **spec}}])

    text = said(xfade=0, drums=[])
    assert "NOT PLAYED" in text and "'drums', 'xfade'" in text
    assert "no pattern 'moonwalk'" in scratched(pattern="moonwalk") and "chirp" in scratched(pattern="moonwalk")
    moves = [{"at": 1, "beats": 1, "from_ms": 0, "to_ms": 200}]
    assert "fader 1 must be [open, close]" in scratched(moves=moves, fader=[[1, 2, 1, 1]])
    assert "NOT PLAYED" not in scratched(pattern="chirp") and "NOT PLAYED" not in scratched(moves=moves, fader=[[1, 2]])


def test_scratches_and_shots_are_in_the_beat_table_and_judged(songs):
    score = {**_score(moves={"voice": [[5, -60]]}),
             "shots": [{"song": "02", "part": "voice", "from": 2, "beats": 4, "at": [2, 6]}],
             "scratches": [{"at": 7, "song": "01", "part": "voice", "cue_bar": 2, "spec": {"beats": 4, "pattern": "chirp"}}]}
    r = rehearse.rehearse(score, songs, 5, 9)
    rows = {(x["bar"], x["beat"]): x for x in r["beats"]}
    assert "shot 1" in rows[6, 2]["thrown"] and not rows[5, 1]["thrown"] and "scratch 1" in rows[7, 2]["thrown"]
    assert rows[6, 2]["two_voices"]                          # a sung shot over a singing deck
    assert "thrown in dB" in r["text"] and "shot 1 at mix bar 6 (song 02 voice): loudest beat" in r["text"]
    assert "scratch 1 at mix bar 7" in r["text"]
    score["scratches"][0]["spec"] = {"beats": 4, "fader": [[1, 2]],
                                   "moves": [{"at": 1, "beats": 1, "from_ms": 0, "to_ms": 200}, {"at": 2, "beats": 1, "from_ms": 600, "to_ms": 0}]}
    r = rehearse.rehearse(score, songs, 7, 9)
    last = r["text"].splitlines()[-1]
    assert "scratch 1: refused" in last and last.startswith("VERDICT, do not sign")


def _bayati(tonic: int) -> dict:
    """A mode record as ``mode.of`` gives it: seven notes of bayati, the same share each."""
    notes = [(tonic + c) % 1200 for c in (0, 150, 300, 500, 700, 800, 1000)]
    circle = [0.0] * 120
    for c in notes:
        circle[c // 10] = 1000 / 7
    return {"kind": "quarter-tone mode", "tonic": tonic, "tonic_sure": True, "tuning_cents": 0, "notes": sorted(notes), "circle": circle,
            "clear": 0.9, "share": 0.14}


def _with_modes(monkeypatch, one: dict, two: dict):
    monkeypatch.setattr(rehearse.mode, "kept", lambda folder: {"01": one, "02": two}[folder.name])


def test_a_song_off_the_wheel_gets_no_key_and_no_steps_and_its_notes_are_compared(songs, monkeypatch):
    _with_modes(monkeypatch, _bayati(200), _bayati(200))
    r = rehearse.rehearse(_score(), songs, 5, 9)
    assert r["key_apart"] is None and r["key_apart_short"] is None and not any(r["keys"].values())
    line = next(x for x in r["text"].splitlines() if x.startswith("keys of the songs"))
    assert line.count("quarter-tone mode, tonic D, wheel does not apply") == 2 and "their notes go together (fit 1.00)" in line
    assert "step" not in line and "8A" not in r["text"] and "key" not in {p["what"] for p in r["problems"]}


def test_notes_that_clash_are_a_fault_and_the_repair_offers_only_the_move_that_betters_them(songs, monkeypatch):
    _with_modes(monkeypatch, _bayati(200), _bayati(300))                      # Eb over D
    score = _score()
    r = rehearse.rehearse(score, songs, 5, 9)
    assert "their notes clash" in next(p["say"] for p in r["problems"] if p["what"] == "key")
    offered = [w for w, _ in rehearse._ways(score, r, 5, 9) if '"key"' in w]
    assert offered[0] == 'play b with "key": -1', offered
    assert "tonic D," in rehearse.rehearse(_score(key=-1), songs, 5, 9)["keys_said"]["b"]


def test_no_key_move_is_offered_where_none_makes_the_notes_fit_better(songs, monkeypatch):
    fifty_out = _bayati(200)
    fifty_out["circle"] = fifty_out["circle"][-5:] + fifty_out["circle"][:-5]                  # a quarter tone up: no semitone move helps
    whole = {**_bayati(200), "kind": "major or minor", "circle": [1000 / 12 if k % 10 == 0 else 0.0 for k in range(120)]}
    _with_modes(monkeypatch, whole, fifty_out)
    score = _score()
    r = rehearse.rehearse(score, songs, 5, 9)
    assert "key" in {p["what"] for p in r["problems"]}, r["text"]
    assert not [w for w, _ in rehearse._ways(score, r, 5, 9) if '"key"' in w]


def test_a_juggle_is_excused_on_its_own_bars_and_from_nothing_else(songs):
    def failed(*meant):
        score = {**_score(**{"from": 1.125}, moves={"low": [[5, -60]]}), "meant": list(meant)}
        score["plays"][0]["bars"] = 4                                  # b alone, an eighth off its place
        r = rehearse.rehearse(score, songs, 5, 13)
        assert "refused" not in r, r["text"]
        return {f["name"] for f in r["findings"] if f["judged"] and not f["passed"] and not f["advisory"]}

    assert "bar_phase" in failed()
    assert "bar_phase" not in failed({"what": "juggle", "from": 5, "to": 13, "why": "an eighth late on purpose"})
    assert "bar_phase" in failed({"what": "juggle", "from": 5, "to": 7, "why": "two bars of it"})
    r = rehearse.rehearse({**_score(), "meant": [{"what": "juggle", "why": "x"}]}, songs, 5, 9)
    assert "juggle needs both" in r["text"]


def test_what_few_bars_cannot_judge_does_not_say_do_not_sign(songs):
    r = rehearse.rehearse(_score(moves={"low": [[5, -60]], "voice": [[5, -60]]}), songs, 5, 6)
    open_ = [p for p in r["problems"] if not p["judged"]]
    last = r["text"].splitlines()[-1]
    assert open_ and all("could not be judged" in p["say"] or "not judged" in p["say"] for p in open_)
    assert not [p for p in r["problems"] if p["judged"] and p["what"] != "kicks"], r["problems"]
    only = rehearse._verdict(open_)
    assert "do not sign" not in only and "not a pass" in only and "passed" not in only and last


def test_every_bar_in_words_is_a_bar_of_the_whole_mix(songs):
    score = _score(moves={"level": [[9, 0], [9, -20]]})
    score["plays"][0]["moves"] = {"level": [[9, 0], [9, -20]]}
    r = rehearse.rehearse(score, songs, 7, 11)
    jump = next(f for f in r["findings"] if f["name"] == "level_jump")
    assert not jump["passed"] and "from bar 8 to bar 9" in jump["why"] and jump["bar"] == 9, jump


def test_a_click_is_named_with_the_play_that_makes_it(tmp_path):
    for no in ("01", "02"):
        _folder(tmp_path / no, no)
    loud = np.load(tmp_path / "02" / "other.npy")
    loud[:] = 0.3 * np.cos(2 * np.pi * 50 * np.arange(len(loud)) / RATE)[:, None]       # cut at its crest: a step
    loud[:RATE] = 0.3
    for name in ("other", "instrumental"):                                # the music of song 02, and no beat under it
        np.save(tmp_path / "02" / f"{name}.npy", loud.astype(np.float32))
    for name in ("drums", "bass", "beat_bass"):
        np.save(tmp_path / "02" / f"{name}.npy", np.zeros_like(loud, np.float32))
    r = rehearse.rehearse(_score(fade_in_ms=1, moves={"voice": [[5, -60]]}),
                          tmp_path, 4, 7)
    click = next(f for f in r["findings"] if f["name"] == "click")
    assert not click["passed"] and "of play b (song 02)" in click["why"], click


def test_two_decks_taking_turns_inside_a_beat_are_not_two_basses_at_once(songs):
    turns = lambda first: [[5 + k / 16, 0 if (k + first) % 2 else -60, "hold"] for k in range(64)]    # noqa: E731
    score = _score(moves={"beat": turns(0)})
    score["plays"][0]["moves"] = {"beat": turns(1)}
    r = rehearse.rehearse(score, songs, 5, 7)
    assert not any(row["two_basses"] for row in r["beats"]), r["text"]
    assert all(row["two_basses"] for row in rehearse.rehearse(_score(), songs, 5, 7)["beats"])


def _ticks(path, late_ms, level, bars=range(16), add=False):
    """Kicks of ``level`` on every beat of those bars in a song folder's drums, instead of its own or with them."""
    drums = np.load(path / "drums.npy").astype(np.float64)
    hit = np.arange(int(0.2 * RATE)) / RATE
    wave = (np.sin(2 * np.pi * 55 * hit) * np.exp(-hit / 0.05))[:, None]
    for bar in bars:
        i = bar * BAR
        if not add:
            drums[i:i + BAR] = 0.0
        for beat in range(4):
            j = i + beat * BEAT + int(late_ms * RATE / 1000)
            drums[j:j + len(hit)] += level * wave
    np.save(path / "drums.npy", drums.astype(np.float32))


def test_leakage_in_a_drum_part_with_no_kick_is_no_kick(tmp_path):
    for no in ("01", "02"):
        _folder(tmp_path / no, no)
    _ticks(tmp_path / "02", 30.0, 0.6 * 10 ** (-40 / 20), bars=range(8))     # 40 dB under its own kicks: not nothing, leak
    r = rehearse.rehearse(_score(), tmp_path, 5, 9)
    assert not r["decided"] and r["kick_gap"] is None, r["text"]
    flam = next(f for f in r["findings"] if f["name"] == "flam")
    assert not flam["judged"], flam
    r = rehearse.rehearse(_score(), tmp_path, 11, 13)                         # where the song has its kicks they still count
    assert all(x["kicks_apart_ms"] is None for x in r["beats"])               # (only song 02 plays here)


def test_a_quiet_kick_that_is_one_still_counts_and_the_pairs_are_named(tmp_path):
    for no in ("01", "02"):
        _folder(tmp_path / no, no)
    _ticks(tmp_path / "02", 30.0, 0.6 * 10 ** (-18 / 20), bars=range(8))     # a soft passage of a song with loud kicks
    r = rehearse.rehearse(_score(), tmp_path, 5, 9)
    assert r["kick_gap"]["median"] == pytest.approx(30, abs=4), r["text"]
    assert len(r["decided"]) >= 12 and "(a " in r["decided"][0] and "b -17 dB)" in " ".join(r["decided"]), r["decided"]
    assert "pairs that decided" in r["text"]
    flam = next(f for f in r["findings"] if f["name"] == "flam")
    assert flam["judged"] and not flam["passed"] and "+30 ms (a " in flam["why"] and "b -1" in flam["why"], flam


def test_a_join_tried_again_does_not_read_the_songs_drum_patterns_again(songs, tmp_path, monkeypatch):
    from djai.lean.booth import check_score

    check_score._PATTERNS.clear()
    read, real = [], check_score._read_pattern
    monkeypatch.setattr(check_score, "_read_pattern", lambda *a: read.append(a[1:]) or real(*a))
    one = rehearse.rehearse(_score(), songs, 5, 9, cache=tmp_path)
    assert len(read) == 4                                                   # kick and snare of two decks
    two = rehearse.rehearse(_score(), songs, 5, 9, cache=tmp_path)
    assert len(read) == 4 and two["text"] == one["text"]


def test_a_crossfader_line_is_checked_rehearsed_and_told_of(songs):
    from djai.lean.booth import score as booth_score

    line = {"a": "a", "b": "b", "points": [[5, 0], [6, 1]]}
    r = rehearse.rehearse({**_score(), "crossfader": [line]}, songs, 5, 9)
    rows = {(x["bar"], x["beat"]): x for x in r["beats"]}
    assert rows[5, 2]["levels"]["b"]["drums"] < -45 < rows[5, 2]["levels"]["a"]["drums"], r["text"]
    assert rows[7, 2]["levels"]["a"]["drums"] < -45 < rows[7, 2]["levels"]["b"]["drums"] and not rows[7, 2]["two_basses"]
    thrown = {"at": 6, "song": "01", "part": "voice", "cue_bar": 2, "spec": {"beats": 4, "pattern": "chirp"}}
    assert "refused" not in rehearse.rehearse({**_score(), "crossfader": line, "scratches": [thrown]}, songs, 5, 9)
    text = rehearse.rehearse({**_score(), "crossfader": [{**line, "b": "c"}]}, songs, 5, 9)["text"]
    assert "NOT PLAYED" in text and "two different plays" in text
    assert '"crossfader"' in booth_score.manual()


def test_the_dj_is_told_that_small_kick_gaps_are_uncertain_for_now(songs):
    text = rehearse.rehearse(_score(), songs, 5, 9)["text"]
    assert "kick gaps under about 25 ms are uncertain for now" in text


def test_a_song_that_lands_late_on_purpose_is_read_against_its_landing(songs):
    def failed(meant, **second):
        score = {**_score(**second), "meant": meant}
        score["plays"][0]["bars"] = 4                                   # b alone from its late landing on
        score["plays"][1].update(at=5.625, bars=7)
        r = rehearse.rehearse(score, songs, 5, 9)
        assert "refused" not in r, r["text"]
        return {f["name"] for f in r["findings"] if f["judged"] and not f["passed"] and not f["advisory"]}

    late = [{"what": "late_entry", "from": 5, "to": 6, "why": "after the spin-back"}]
    assert "bar_phase" in failed([]) and "bar_phase" not in failed(late)
    assert "bar_phase" in failed(late, **{"from": 1.125})                 # an eighth off where it lands is still a slip
    r = rehearse.rehearse({**_score(), "meant": [{"what": "late_entry", "why": "x"}]}, songs, 5, 9)
    assert "needs both" in r["text"]
