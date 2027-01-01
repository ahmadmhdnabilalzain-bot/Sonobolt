"""The next map is built where the finished file breaks a grid limit (DJAI-538, 662)."""
from __future__ import annotations

from djai.lean import map_retry
from djai.lean.song_check import sheet


def builds(results):
    """A build whose checks are ``results[name]``: ``{check: (value, limit)}``; records what was built."""
    made = []

    def build(make, folder):
        name = "chosen" if make is None else make()
        made.append(name)
        (folder / "song.mp3").write_text(name)
        checks = [{"name": k, "passed": v <= lim, "value": v, "limit": lim} for k, (v, lim) in results[name].items()]
        return {"checks": checks, "output": {"path": str(folder / "song.mp3")}}

    others = [(n, lambda n=n: n) for n in results if n != "chosen"]
    return build, others, made


def test_a_clean_first_build_is_the_only_one(tmp_path):
    build, others, made = builds({"chosen": {"grid_drift": (2, 12)}, "smooth": {}})
    rep = map_retry.best(build, others, tmp_path)
    assert made == ["chosen"] and "maps_tried" not in rep


def test_the_first_clean_candidate_is_kept_and_its_files_are_the_output(tmp_path):
    build, others, made = builds({"chosen": {"grid_drift": (19.5, 12), "song_drift": (10.3, 4.5)},
                                  "followed": {"grid_drift": (3, 12)}, "line": {}})
    rep = map_retry.best(build, others, tmp_path)
    assert made == ["chosen", "followed"] and (tmp_path / "song.mp3").read_text() == "followed"
    assert rep["output"]["path"] == str(tmp_path / "song.mp3")
    assert [t["map"] for t in rep["maps_tried"]] == ["chosen", "followed"]


def test_where_none_is_clean_the_least_broken_is_kept_and_said(tmp_path):
    build, others, made = builds({"chosen": {"grid_drift": (30, 12), "song_drift": (9, 4.5)}, "smooth": {"song_drift": (5, 4.5)},
                                  "line": {"grid_drift": (40, 12)}})
    rep = map_retry.best(build, others, tmp_path)
    assert made == ["chosen", "smooth", "line"] and (tmp_path / "song.mp3").read_text() == "smooth"
    assert any("least broken" in w for w in rep["warnings"])


def test_bars_off_and_a_check_that_could_not_be_judged_are_faults():
    rep = {"checks": [{"name": "song_drift", "passed": True, "judged": False, "value": None, "limit": 4.5}],
           "one_tempo": {"bar_check": {"off": [{"bar": 3}]}}}
    assert [f["name"] for f in map_retry.faults(rep)] == ["song_drift", "bars_off"]


def test_the_customers_build_hands_the_grid_stage_a_list_and_the_next_build_its_candidate(tmp_path, monkeypatch):
    seen = []

    @map_retry.on_grid_faults
    def build_song(song_path, stems_dir, out_dir, *, grid_map=None, listen=True, mend=True, review=False, decide=False):
        seen.append((grid_map if not callable(grid_map) else grid_map(), listen))
        if isinstance(grid_map, list):
            grid_map.append(("smooth", lambda: "smooth"))
            return {"checks": [{"name": "grid_drift", "passed": False, "value": 20, "limit": 12}], "output": {}}
        out_dir.mkdir(exist_ok=True)
        return {"checks": [], "output": {"path": str(out_dir / "a.mp3")}}

    rep = build_song("a.wav", tmp_path, tmp_path)
    assert [made for made, _ in seen][1] == "smooth" and seen[1][1] is False and "maps_tried" in rep
    seen.clear()
    build_song("a.wav", tmp_path, tmp_path, mend=False)
    assert seen == [(None, True)]


def test_where_nothing_could_be_read_no_other_map_is_built(tmp_path):
    made = []

    def build(make, folder):
        made.append(make)
        return {"checks": [{"name": "grid_drift", "passed": False, "value": None, "limit": 12}], "output": {}}

    assert map_retry.best(build, [("smooth", lambda: None)], tmp_path)["checks"] and len(made) == 1


def test_bars_off_read_on_the_finished_file_is_a_fault_and_wins_over_the_grid_stages_reading():
    rep = {"checks": [{"name": "bars_off", "passed": False, "value": 2, "limit": 0}],
           "one_tempo": {"bar_check": {"off": [{"bar": 1}]}}}
    assert map_retry.faults(rep) == [{"name": "bars_off", "value": 2, "limit": 0}]
    rep["checks"][0].update(passed=True, value=0)
    assert map_retry.faults(rep) == []


def test_a_file_that_cannot_be_read_bar_by_bar_is_not_judged_never_zero(tmp_path):
    check = sheet.bars_off_check({"output": {"path": str(tmp_path / "none.mp3")}})
    assert check["value"] is None and check["judged"] is False and check["passed"] is False


def test_a_map_that_cannot_be_read_never_beats_one_that_reads_a_little_over(tmp_path):
    """On a real song the retry kept a map whose drums could not be timed at all: its missing value added no excess."""
    def build(make, folder):
        name = "chosen" if make is None else make()
        (folder / "song.mp3").write_text(name)
        drift = {"chosen": 14.2, "fitted": 5.16, "trimmed": None}[name]
        checks = [{"name": "grid_drift", "passed": False, "judged": False, "value": None, "limit": 12},
                  {"name": "song_drift", "passed": False, "judged": drift is not None, "value": drift, "limit": 4.5}]
        return {"checks": checks, "output": {"path": str(folder / "song.mp3")}}

    map_retry.best(build, [("fitted", lambda: "fitted"), ("trimmed", lambda: "trimmed")], tmp_path)
    assert (tmp_path / "song.mp3").read_text() == "fitted"
