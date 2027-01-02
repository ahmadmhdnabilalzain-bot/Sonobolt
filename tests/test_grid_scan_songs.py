"""The scan of many songs without building (tools/grid/scan_songs.py): what it reads off the parts, and that a stopped
run goes on where it was."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/grid"))
import scan_songs as scan  # noqa: E402 - beside the other grid tools

RATE = 1000


def bars(*levels_db):
    """One second per bar, noise at the given level."""
    rng = np.random.default_rng(1)
    mono = np.concatenate([rng.standard_normal(RATE) * 10 ** (db / 20) for db in levels_db])
    return mono, np.arange(len(levels_db) + 1) * float(RATE)


def test_the_bars_before_the_entry_that_are_silent_are_named():
    mono, edges = bars(-20, -20, -90, -90, -20, -20, -20)
    assert scan.opening(mono, edges, 6) == {"bars_before_entry": 6, "silent": [2, 3], "sounding": 4}


def test_a_quiet_opening_is_not_silence():
    mono, edges = bars(-40, -40, -20, -20)
    assert scan.opening(mono, edges, 4)["silent"] == []


def test_a_song_that_holds_its_tempo_to_the_end_has_no_loose_end():
    assert scan.loose_end({"length_s": 200.0, "stretches": [[96.0, 5, 195]]}) == {"leaves_s": None, "short_last_bars": None}


def test_a_recording_that_leaves_its_tempo_says_from_which_second():
    tempo = {"length_s": 200.0, "stretches": [[96.0, 5, 150], [80.0, 151, 195]]}
    assert scan.loose_end(tempo)["leaves_s"] == 150


def test_an_end_with_no_clear_pulse_is_left_too():
    assert scan.loose_end({"length_s": 200.0, "stretches": [[96.0, 5, 160]]})["leaves_s"] == 160


def test_a_passage_in_another_tempo_that_comes_back_is_not_a_loose_end():
    tempo = {"length_s": 300.0, "stretches": [[96.0, 5, 100], [70.0, 101, 130], [96.5, 131, 295]]}
    assert scan.loose_end(tempo) == {"leaves_s": None, "short_last_bars": None}


def test_the_same_pulse_counted_otherwise_is_the_same_tempo():
    assert scan.loose_end({"length_s": 300.0, "stretches": [[96.0, 5, 250], [128.0, 251, 295]]})["leaves_s"] is None


def test_a_last_stretch_under_sixteen_bars_is_told_in_bars():
    tempo = {"length_s": 300.0, "stretches": [[96.0, 5, 280], [70.0, 281, 295]]}
    assert scan.loose_end(tempo)["short_last_bars"] == pytest.approx((295 - 281 + 5) * 70 / 240, abs=0.1)


def test_no_pulse_at_all_is_not_known():
    assert scan.loose_end({"length_s": 100.0, "stretches": []}) == {"leaves_s": None, "short_last_bars": None}


def test_numbers_may_be_given_as_ranges_and_keep_their_order():
    assert scan.numbers("120,18,53-55") == [120, 18, 53, 54, 55]


def test_a_stopped_run_goes_on_with_the_songs_that_have_no_good_line(tmp_path):
    (tmp_path / "rows").mkdir()
    (tmp_path / "rows/5.jsonl").write_text(json.dumps({"n": 5, "bpm": 90}) + "\n")
    (tmp_path / "rows/6.jsonl").write_text(json.dumps({"n": 6, "error": "OSError"}) + "\n")
    (tmp_path / "rows/7.jsonl").write_text('{"n": 7, "bp')        # stopped while writing
    assert scan.to_do(tmp_path, [5, 6, 7, 8]) == [6, 7, 8]


def test_the_lines_are_gathered_one_per_song_in_number_order(tmp_path):
    (tmp_path / "rows").mkdir()
    for n in (10, 9):
        (tmp_path / f"rows/{n}.jsonl").write_text(json.dumps({"n": n}) + "\n")
    scan.gather(tmp_path)
    assert [json.loads(x)["n"] for x in (tmp_path / "scan.jsonl").read_text().splitlines()] == [9, 10]


OK = {"state": "ok", "value": 1.0, "limit": 15.0}


def reading(**said):
    return {"one_tempo": OK, "plain_grid": {"state": "ok", "value": 8.0, "bars_off": 0}, "song_drift": OK, "bars_off": 0, **said}


def test_the_retry_would_walk_the_maps_for_a_measured_fault():
    got = scan.faults_of(reading(song_drift={"state": "fault", "value": 9.5, "limit": 4.5}))
    assert got == [{"name": "song_drift", "value": 9.5, "limit": 4.5}] and scan.retries(got)


def test_not_known_alone_sends_nobody_to_another_map_but_counts_beside_a_fault():
    unread = {"state": "not known", "value": None, "limit": 4.5}
    assert not scan.retries(scan.faults_of(reading(song_drift=unread)))
    assert len(scan.faults_of(reading(song_drift=unread, bars_off=2))) == 2


def test_a_plain_grid_over_its_limit_is_a_fault():
    got = scan.faults_of(reading(plain_grid={"state": "fault", "value": 31.1, "bars_off": 1}))
    assert got == [{"name": "plain_grid", "value": 31.1, "limit": 25.0}]


def test_a_faulty_line_of_another_engine_is_read_again_and_a_clean_one_stands(tmp_path):
    (tmp_path / "rows").mkdir()
    bad = reading(one_tempo={"state": "fault", "value": 16.3, "limit": 15.0})
    rows = ((5, bad), (6, {**bad, "engine": scan.ENGINE}), (7, reading()), (8, {**bad, "engine": "4c9aba62", "maps_tried": []}))
    for n, row in rows:
        (tmp_path / f"rows/{n}.jsonl").write_text(json.dumps({"n": n, **row}) + "\n")
    assert scan.to_do(tmp_path, [5, 6, 7, 8]) == [5, 8]
