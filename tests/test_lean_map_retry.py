"""The next map is built where the finished file breaks a grid limit (DJAI-538, 662)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from djai.lean import groove_build, intro_state, map_retry
from djai.lean.song_check import engine, sheet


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


# --------------------------------------------------------------------------- a build that keeps its song at tempo (song_check.engine.Builder)
GRID = {"chosen": {"song_drift": (9, 4.5), "grid_drift": (30, 12)}, "smooth": {"song_drift": (6, 4.5)}, "line": {}}


def keeping(results, made, stop_at: str | None = None):
    """A build as ``groove_build`` does it with ``remade``: the song at its tempo is read there when kept, else made on the map asked for and kept, with its
    section map beside it. Here the kept song is the map's name, and so is the output file. ``made`` gets ``(map, actions)`` of every build."""
    @map_retry.on_grid_faults
    def build_song(song_path, stems_dir, out_dir, *, grid_map=None, remade=None, listen=True, review=False, decide=False, mend=True, replay=None,
                   intro=None, **_):
        out_dir, keep = Path(out_dir), Path(remade) if remade else None
        if keep is not None and (keep / "song.json").is_file():
            name = json.loads((keep / "song.json").read_text())["map"]
        else:
            name = grid_map() if callable(grid_map) else "chosen"
            if isinstance(grid_map, list):
                grid_map.extend((n, lambda n=n: n) for n in results if n != "chosen")
            if keep is not None:
                shutil.rmtree(keep, ignore_errors=True)
                (keep / "map").mkdir(parents=True)
                (keep / "map" / "sections.json").write_text(name)
                (keep / "song.json").write_text(json.dumps({"map": name}))
        made.append((name, tuple((replay or {}).get("actions", ()))))
        if name == stop_at:
            raise KeyboardInterrupt
        out_dir.mkdir(parents=True, exist_ok=True)
        work = out_dir / f"{Path(song_path).stem}_work"
        intro_state.note(work, {"source": str(song_path), "stems": str(stems_dir), "beats": [[len(name)], [len(name)]]})
        (out_dir / "song.mp3").write_text(name)
        checks = [{"name": k, "passed": v <= lim, "judged": True, "advisory": False, "value": v, "limit": lim} for k, (v, lim) in results[name].items()]
        rep = {"checks": checks, "output": {"path": str(out_dir / "song.mp3")}}
        (out_dir / f"{Path(song_path).stem}_qa.json").write_text(json.dumps(rep))
        return rep
    return build_song


def kept_map(folder):
    return (folder / "song.json").is_file() and json.loads((folder / "song.json").read_text())["map"], (folder / "map" / "sections.json").read_text()


def left(folder):
    """Kept songs anywhere under ``folder``."""
    return sorted(p.parent.relative_to(folder).as_posix() for p in folder.rglob("song.json"))


def test_a_first_build_with_an_empty_remade_tries_the_other_maps_and_keeps_the_winners_song(tmp_path):
    made = []
    rep = keeping(GRID, made)("a.wav", "stems", tmp_path / "out", remade=tmp_path / "remade")
    assert [m for m, _ in made] == ["chosen", "smooth", "line"] and (tmp_path / "out/song.mp3").read_text() == "line"
    assert kept_map(tmp_path / "remade") == ("line", "line") and left(tmp_path) == ["remade"]
    assert [t["map"] for t in json.loads((tmp_path / "out/a_qa.json").read_text())["maps_tried"]] == ["chosen", "smooth", "line"]
    assert rep["output"]["path"] == str(tmp_path / "out/song.mp3")


def test_where_the_first_map_stays_the_least_broken_its_song_is_the_one_kept(tmp_path):
    made = []
    keeping({"chosen": {"song_drift": (5, 4.5)}, "smooth": {"song_drift": (9, 4.5)}}, made)("a.wav", "stems", tmp_path / "out", remade=tmp_path / "remade")
    assert len(made) == 2 and kept_map(tmp_path / "remade") == ("chosen", "chosen") and left(tmp_path) == ["remade"]
    assert (tmp_path / "out/song.mp3").read_text() == "chosen" and "maps_tried" in json.loads((tmp_path / "out/a_qa.json").read_text())


def test_a_clean_song_is_built_once_and_kept(tmp_path):
    made = []
    keeping({"chosen": {"song_drift": (2, 4.5)}, "line": {}}, made)("a.wav", "stems", tmp_path / "out", remade=tmp_path / "remade")
    assert made == [("chosen", ())] and kept_map(tmp_path / "remade")[0] == "chosen" and left(tmp_path) == ["remade"]


def test_a_build_from_a_kept_song_or_a_replay_tries_no_other_map(tmp_path):
    made = []
    build = keeping(GRID, made)
    build("a.wav", "stems", tmp_path / "out", remade=tmp_path / "remade")
    made.clear()
    build("a.wav", "stems", tmp_path / "again", remade=tmp_path / "remade")                                   # own opening: a kept song, no replay
    build("a.wav", "stems", tmp_path / "repair", remade=tmp_path / "remade", replay={"actions": ["declick"]})
    assert made == [("line", ()), ("line", ("declick",))]
    made.clear()
    build("a.wav", "stems", tmp_path / "gone", remade=tmp_path / "nothing", replay={"actions": ["declick"]})
    assert made == [("chosen", ("declick",))]


def test_a_loser_is_dropped_before_the_next_map_is_built(tmp_path):
    seen, made = [], []
    inner = keeping(GRID, made)

    def spy(name):
        seen.append(len(list(tmp_path.rglob("song.json"))))
        return name
    build = map_retry.on_grid_faults(lambda song, stems, out, **kw: inner.__wrapped__(
        song, stems, out, **{**kw, **({"grid_map": (lambda make=kw["grid_map"]: spy(make()))} if callable(kw.get("grid_map")) else {})}))
    build("a.wav", "stems", tmp_path / "out", remade=tmp_path / "remade")
    assert seen == [1, 2]          # before "smooth": the first build's; before "line": the first's and the better "smooth"


def test_a_run_stopped_between_the_maps_goes_on_with_all_of_them(tmp_path):
    made = []
    with pytest.raises(KeyboardInterrupt):
        keeping(GRID, made, stop_at="line")("a.wav", "stems", tmp_path / "out", remade=tmp_path / "remade")
    assert not (tmp_path / "out/a_qa.json").exists() and not (tmp_path / "remade/song.json").exists()          # nothing says the first map is the answer
    made.clear()
    keeping(GRID, made)("a.wav", "stems", tmp_path / "out", remade=tmp_path / "remade")
    assert [m for m, _ in made] == ["chosen", "smooth", "line"] and kept_map(tmp_path / "remade")[0] == "line" and left(tmp_path) == ["remade"]


def test_the_builders_repairs_start_from_the_winners_song_and_beats(tmp_path, monkeypatch):
    """``final_run`` and the DJ's round build only through ``engine.Builder``, which always keeps the song."""
    made = []
    monkeypatch.setattr(groove_build, "build_song", keeping(GRID, made))
    builder = engine.Builder(tmp_path / "a.wav", tmp_path / "stems", tmp_path / "round")
    first = builder.build([])
    assert Path(first["output"]["path"]).read_text() == "line" and builder.beats == [[4], [4]] and "maps_tried" in first
    made.clear()
    assert Path(builder.build(["declick"])["output"]["path"]).read_text() == "line" and made == [("line", ("declick",))]
    assert Path(builder.own_opening([])["output"]["path"]).read_text() == "line" and made[-1] == ("line", ()) and len(made) == 2
    again = engine.Builder(tmp_path / "a.wav", tmp_path / "stems", tmp_path / "round")                       # a run that waited for an answer
    assert Path(again.build([])["output"]["path"]).read_text() == "line" and len(made) == 2 and again.beats == [[4], [4]]


def test_a_builder_stopped_between_the_maps_does_not_take_the_first_build_for_the_answer(tmp_path, monkeypatch):
    made = []
    monkeypatch.setattr(groove_build, "build_song", keeping(GRID, made, stop_at="smooth"))
    with pytest.raises(KeyboardInterrupt):
        engine.Builder(tmp_path / "a.wav", tmp_path / "stems", tmp_path / "round").build([])
    monkeypatch.setattr(groove_build, "build_song", keeping(GRID, made))
    assert Path(engine.Builder(tmp_path / "a.wav", tmp_path / "stems", tmp_path / "round").build([])["output"]["path"]).read_text() == "line"


def test_a_stop_while_the_winner_is_moved_into_place_leaves_no_report_to_be_taken_for_the_answer(tmp_path, monkeypatch):
    def stop(*_):
        raise KeyboardInterrupt
    monkeypatch.setattr(map_retry.shutil, "move", stop)
    with pytest.raises(KeyboardInterrupt):
        keeping(GRID, [])("a.wav", "stems", tmp_path / "out", remade=tmp_path / "remade")
    assert not (tmp_path / "out/a_qa.json").exists() and not (tmp_path / "remade/song.json").exists()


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


@pytest.mark.parametrize("state, value, told", [("fault", 26.4, 26.4), ("ok", 23.8, None), ("unsure", 24.0, None), ("not measured", None, "unread")])
def test_a_tried_map_is_measured_by_the_sheets_own_plain_grid(tmp_path, monkeypatch, state, value, told):
    """The sheet refuses a file a straight grid does not fit (114: 26.4 ms of 25): the retry must see the same."""
    from djai.lean.song_check import sheet as sheets

    path = tmp_path / "x.mp3"
    path.write_bytes(b"")
    monkeypatch.setattr(sheets, "_elsewhere", lambda report, p, until_s=None: [sheets.Line("as drawn", "plain_grid", state, "", "", value, 25.0)])
    rep = {"output": {"path": str(path)}, "bpm": 148.0, "beat1_s": 0.0, "checks": []}
    found = [f for f in map_retry.faults(rep) if f["name"] == "plain_grid"]
    assert [f["value"] for f in found] == ([] if told is None else [None] if told == "unread" else [told])
    assert all(f["limit"] == 25.0 for f in found)


@pytest.mark.parametrize("candidate, kept", [("unsure", "trimmed"), ("not measured", "chosen")])
def test_a_sure_fault_of_the_straight_grid_ranks_behind_an_unsure_line_but_not_behind_none(tmp_path, monkeypatch, candidate, kept):
    """An unsure line was read and found no damage; a line that was not measured was not read, and stays behind a fault."""
    from djai.lean.song_check import sheet as sheets

    said = {"chosen": ("fault", 30.5), "trimmed": (candidate, None)}
    monkeypatch.setattr(sheets, "_elsewhere", lambda report, p, until_s=None: [
        sheets.Line("as drawn", "plain_grid", said[Path(p).read_text()][0], "", "", said[Path(p).read_text()][1], 25.0)])

    def build(make, folder):
        name = "chosen" if make is None else make()
        (folder / "song.mp3").write_text(name)
        checks = [{"name": "song_drift", "passed": True, "judged": False, "value": None, "limit": 4.5}]
        return {"output": {"path": str(folder / "song.mp3")}, "bpm": 140.0, "beat1_s": 0.0, "checks": checks}

    map_retry.best(build, [("trimmed", lambda: "trimmed")], tmp_path)
    assert (tmp_path / "song.mp3").read_text() == kept


def graded(results):
    """A build whose checks are ``results[name]``: ``{check: value}``, None for one that could not be read."""
    limit = {"one_tempo": 15, "grid_drift": 12, "song_drift": 4.5, "switch_timing": 12, "bars_off": 0}

    def build(make, folder):
        name = "chosen" if make is None else make()
        (folder / "song.mp3").write_text(name)
        checks = [{"name": k, "passed": v is not None and v <= limit[k], "judged": v is not None, "value": v, "limit": limit[k]}
                  for k, v in results[name].items()]
        return {"checks": checks, "output": {"path": str(folder / "song.mp3")}}

    return build, [(n, lambda n=n: n) for n in results if n != "chosen"]


LINE = {"song_drift": 6.0, "switch_timing": None, "grid_drift": None}                                # one sure fault, two unread
SMOOTH = {"one_tempo": 28.9, "grid_drift": 16, "song_drift": 4.8, "bars_off": 3, "switch_timing": None}    # four sure faults, one unread


@pytest.mark.parametrize("first, second", [(LINE, SMOOTH), (SMOOTH, LINE)])
def test_a_check_not_passed_counts_once_read_or_not(tmp_path, first, second):
    """Store song 145: a map with one sure fault and two unread checks lost to one with four sure faults and one unread."""
    build, others = graded({"chosen": first, "other": second})
    map_retry.best(build, others, tmp_path)
    assert (tmp_path / "song.mp3").read_text() == ("chosen" if first is LINE else "other")


@pytest.mark.parametrize("unread", [("grid_drift",), ("grid_drift", "song_drift", "switch_timing")])
def test_a_map_of_which_nothing_can_be_read_never_beats_one_small_fault(tmp_path, unread):
    build, others = graded({"chosen": {"song_drift": 4.6}, "blind": dict.fromkeys(unread)})
    map_retry.best(build, others, tmp_path)
    assert (tmp_path / "song.mp3").read_text() == "chosen"


def test_between_maps_with_as_many_open_checks_the_one_that_was_read_wins(tmp_path):
    """Store song 103: one sure fault and four unread checks against five unread ones."""
    unread = dict.fromkeys(("one_tempo", "switch_timing", "grid_drift", "song_drift"))
    build, others = graded({"chosen": {**unread, "bars_off": 2},
                            "blind": dict.fromkeys(("one_tempo", "switch_timing", "grid_drift", "song_drift", "bars_off"))})
    map_retry.best(build, others, tmp_path)
    assert (tmp_path / "song.mp3").read_text() == "chosen"
