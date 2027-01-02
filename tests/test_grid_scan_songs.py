"""The scan of many songs without building (tools/grid/scan_songs.py): what it reads off the parts, and that a stopped
run goes on where it was."""
from __future__ import annotations

import json
import subprocess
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
    assert scan.numbers("120,18,53-55,54,120") == [120, 18, 53, 54, 55]


def test_a_stopped_run_goes_on_with_the_songs_that_have_no_good_line(tmp_path):
    (tmp_path / "rows").mkdir()
    (tmp_path / "rows/5.jsonl").write_text(json.dumps({"n": 5, "read_on": scan.ENGINE}) + "\n")
    (tmp_path / "rows/6.jsonl").write_text(json.dumps({"n": 6, "error": "OSError", "read_on": scan.ENGINE}) + "\n")
    (tmp_path / "rows/7.jsonl").write_text('{"n": 7, "bp')        # stopped while writing
    assert scan.to_do(tmp_path, [5, 6, 7, 8]) == [6, 7, 8]


def test_a_line_not_read_on_the_final_head_is_read_again_clean_or_not(tmp_path):
    (tmp_path / "rows").mkdir()
    for n, row in ((5, {"engine": scan.ENGINE}), (6, {"read_on": "4c9aba62"}), (7, {"read_on": scan.ENGINE})):
        (tmp_path / f"rows/{n}.jsonl").write_text(json.dumps({"n": n, **row}) + "\n")
    assert scan.to_do(tmp_path, [5, 6, 7]) == [5, 6]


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


def _engine_tree(root: Path, name: str) -> Path:
    (root / name / "djai/lean").mkdir(parents=True)
    (root / name / "djai/__init__.py").write_text("")
    (root / name / "djai/lean/__init__.py").write_text("")
    return root / name


def _child(code: str) -> subprocess.CompletedProcess:
    tool = Path(scan.__file__).parent
    return subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(tool)!r}); import scan_songs as s\n" + code],
                          capture_output=True, text=True, check=False)


def test_the_engine_stays_the_trees_when_a_tool_puts_another_first_on_the_path(tmp_path):
    tree, other = _engine_tree(tmp_path, "tree"), _engine_tree(tmp_path, "checkout")
    got = _child(f"s.engine_of({str(tree)!r}); sys.path.insert(0, {str(other)!r}); import djai.lean; print(djai.lean.__file__)")
    assert got.stdout.strip() == str(tree / "djai/lean/__init__.py"), got.stderr


def test_an_engine_loaded_from_elsewhere_is_refused(tmp_path):
    tree, other = _engine_tree(tmp_path, "tree"), _engine_tree(tmp_path, "checkout")
    got = _child(f"sys.path.insert(0, {str(other)!r}); import djai; s.engine_of({str(tree)!r})")
    assert got.returncode and "another engine" in got.stderr


def test_a_second_song_starts_only_where_both_fit():
    needs = {1: 9000, 2: 6000, 3: 4000}
    assert scan.next_song([1, 2, 3], needs.get, [], 13000) == 1                  # alone, whatever it needs
    assert scan.next_song([2, 3], needs.get, [1], 13000) == 3                    # the first that fits beside it
    assert scan.next_song([2], needs.get, [1], 13000) is None


def test_the_memory_limit_of_the_container_counts_not_the_machines(tmp_path):
    (tmp_path / "memory/box").mkdir(parents=True)
    (tmp_path / "memory/box/memory.limit_in_bytes").write_text(str(13000 * 2**20))
    assert scan.limit_mb("4:memory:/box\n0::/\n", tmp_path, total_mb=16000) == 13000
    assert scan.limit_mb("0::/\n", tmp_path, total_mb=16000) == 16000
    (tmp_path / "v2").mkdir()
    (tmp_path / "v2/memory.max").write_text(str(8000 * 2**20))
    assert scan.limit_mb("0::/v2\n", tmp_path, total_mb=16000) == 8000


def test_the_first_line_names_the_engine_and_the_wrong_one_stops_the_scan(tmp_path):
    loaded = tmp_path / "tree/src/djai/__init__.py"
    good = scan.ENGINE + "fb93ed8a"
    line = scan.engine_line(tmp_path / "tree", str(loaded), "abc12345", good)
    assert line == f"engine {loaded.parent} commit abc12345 src {scan.ENGINE}"
    for bad_file, bad_src in ((str(tmp_path / "checkout/src/djai/__init__.py"), good), (str(loaded), "0" * 40)):
        with pytest.raises(SystemExit, match="not the intended engine"):
            scan.engine_line(tmp_path / "tree", bad_file, "abc12345", bad_src)


def test_a_module_of_another_branch_reads_the_trees_engine(tmp_path):
    tree = _engine_tree(tmp_path, "tree")
    (tree / "djai/lean/one_tempo.py").write_text("NAME = 'the tree'\n")
    (tmp_path / "uneven.py").write_text("from .one_tempo import NAME\n")
    got = _child(f"s.engine_of({str(tree)!r}); print(s.beside('uneven', {str(tmp_path / 'uneven.py')!r}).NAME)")
    assert got.stdout.strip() == "the tree", got.stderr


def test_the_hourly_line_counts_causes_and_not_songs():
    bad = reading(plain_grid={"state": "fault", "value": 40.0, "bars_off": 1}, map_moves={"verdict": "fault"})
    unsaid = reading(song_drift={"state": "not known", "value": None, "limit": 4.5}, map_moves={"verdict": "ok"})
    rows = [{"n": 1, **reading()}, {"n": 2, **bad}, {"n": 3, **unsaid}, {"n": 4, "error": "OSError"},
            {"n": 5, **bad, "loose": {"leaves_s": 150, "short_last_bars": None}}]
    assert scan.tally(rows) == {"read": 4, "not_read": 1, "clean": 1, "no_good_map": 2, "cannot_say": 1,
                                "causes": {"plain_grid": 2, "map_moves": 2, "loose_end": 1}, "not_known": {"song_drift": 1}}


def test_what_the_first_map_read_is_kept_with_how_it_moves():
    got = scan.first_of({**reading(), "map": "mended", "runs": 7, "tempo_range": [90.0, 99.0], "max_speed_pct": 8.0, "entry_bar": 4})
    assert got["map"] == "mended" and got["runs"] == 7 and got["tempo_range"] == [90.0, 99.0] and got["max_speed_pct"] == 8.0
    assert set(scan.GRID_READINGS) <= set(got) and "entry_bar" not in got
