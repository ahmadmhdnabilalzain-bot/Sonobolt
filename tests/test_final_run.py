"""The final run: who takes which song, when it may start, when it stops, and what it leaves behind. Nothing is fetched and nobody is asked."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pytest

from djai.lean import intro_pack

HERE = Path(__file__).parents[1] / "tools/ops/final_run.py"
spec = importlib.util.spec_from_file_location("final_run_t", HERE)
F = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = F
spec.loader.exec_module(F)
COMMIT = "a" * 40


def test_ten_machines_cover_the_list_once():
    songs = F.numbers("1-3, 7,9-100 7")
    shares = [F.share(songs, f"{i}/10") for i in range(1, 11)]
    assert sorted(n for s in shares for n in s) == songs and {len(s) for s in shares} <= {9, 10}
    for wrong in ("0/3", "4/3", "x", "1"):
        with pytest.raises(ValueError):
            F.share(songs, wrong)
    for wrong in ("", "0-3", "5-2", "a"):
        with pytest.raises(ValueError):
            F.numbers(wrong)
    args = F.parser().parse_args(["list", "--songs", "1-20", "--share", "2/10", "--also", "123,12"])
    assert F.wanted(args) == [12, 123, 2]


def test_the_slow_songs_of_this_machine_are_built_first_after_the_machine_test():
    args = F.parser().parse_args(["list", "--songs", "1-9", "--also", "123", "--first", "7,3,200"])
    assert F.wanted(args) == [123, 7, 3, 1, 2, 4, 5, 6, 8, 9]              # 200 is not one of this machine's songs


def test_the_first_songs_are_built_in_the_order_they_are_written():
    args = F.parser().parse_args(["list", "--songs", "1-9", "--also", "5", "--first", "9,2-3,5,9, 1"])
    assert F.wanted(args) == [5, 9, 2, 3, 1, 4, 6, 7, 8]                   # each once; the machine test stays in front


def test_it_starts_only_on_the_untouched_engine():
    def git(head=COMMIT, dirty=""):
        return lambda *a: head if a[0] == "rev-parse" else dirty
    assert F.engine_commit("aaaaaaa", git(), {"DJAI_DJ_MODEL": "x", "HOME": "/"}) == COMMIT
    for more, why in ((("bbbbbbb", git(), {}), "not the commit"), (("aaa", git(), {}), "not the commit"), ((COMMIT, git(dirty=" M src/x.py"), {}), "changed or new"),
                      ((COMMIT, git(), {"DJAI_OWN_FILLS": "1"}), "DJAI_OWN_FILLS")):
        with pytest.raises(F.Refused, match=why):
            F.engine_commit(*more)


def test_a_folder_belongs_to_one_commit_and_lies_outside_the_repository(tmp_path):
    F.begun(tmp_path / "o", COMMIT)
    F.begun(tmp_path / "o", COMMIT)
    for commit, asked in (("b" * 40, True), (COMMIT, False)):
        with pytest.raises(F.Refused, match="another commit"):
            F.begun(tmp_path / "o", commit, asked)
    with pytest.raises(F.Refused, match="inside the repository"):
        F.begun(F.ROOT / "work", COMMIT)
    assert F.main(["run", str(tmp_path / "p"), "--songs", "1", "--commit", "0000000"]) == F.REFUSED


class FakeStore:
    def __init__(self):
        self.asked = []

    def original_name(self, number, work):
        return f"Private Title {number}.mp3"

    def fetch(self, number, work):
        self.asked.append(number)
        if number == 13:
            raise OSError("Private Title 13")
        (work / "parts").mkdir()
        return work / "x.mp3", work / "parts"


def _judged(kind=None):
    def judged(number, recording, parts, folder, ask, spent, cap, approved="", ears=None):
        file = folder / "Private Title.mp3"
        file.write_bytes(b"song %d" % number)
        (folder / "sheet-1.txt").write_text("numbers")
        said = (kind or {}).get(number, "approved")
        return {"song": f"{number:02d}", "outcome": said, "by": "DJ", "why": "fine", "file": str(file), "open": [], "usd": 0.0,
                "rounds": [{"actions": [], "sheet": {"faults": ["kicks"] if said == F.FAULTS else [], "open": [], "lines": []}, "answer": None, **({"no_answer": "X"} if said == "silent" else {})}],
                "verdict": {"decision": said, "by": "DJ", "counts": said == "approved", "mp3_sha256": hashlib.sha256(file.read_bytes()).hexdigest(), "beat_one": "settled", "way_out": {}},
                "report": {"song": f"{number:02d}.mp3", "bpm": 100.0, "output": {"path": str(file), "name": file.name, "tags": {"title": "t"}}}}
    return judged


def _go(out, songs, store=None, *, kind=None, room=lambda _: 50.0, approved=None, most=100.0, ask=object(), tests=()):
    lines, store = [], store or FakeStore()
    out.mkdir(exist_ok=True)
    try:
        F.go(songs, out, COMMIT, store, ask, lambda: 0.0, cap_usd=0.5, most_usd=most, least_free=6.0, approved=approved or {}, tools={}, tests=tests, room=room, judged=_judged(kind), say=lines.append)
    except F.Stop as stop:
        return lines, store, stop
    return lines, store, None


def test_what_a_run_leaves_and_that_it_goes_on(tmp_path):
    out = tmp_path / "o"
    lines, store, stop = _go(out, [5, 13, 101], kind={101: F.FAULTS})
    assert stop is None and store.asked == [5, 13, 101]
    assert sorted(p.name for p in (out / "finished").iterdir()) == ["05-intro.mp3", "05-qa.json", "05_checked.json"] and (out / "held/101-intro.mp3").is_file()
    assert not list((out / "work").iterdir()) and not list((out / "build").iterdir()) and (out / "sheets/05-sheet-1.txt").is_file()
    shown = "\n".join(lines) + "".join(p.read_text() for p in (out / "records").iterdir())
    assert "Private" not in shown and str(tmp_path) not in shown and "faults: kicks" in shown
    assert F.record_of(out, 13).outcome == F.ERROR and F.record_of(out, 5).sha256 == hashlib.sha256(b"song 5").hexdigest()
    assert _go(out, [5, 13, 101])[1].asked == [13]                                       # only what failed to be fetched is tried again
    [build] = intro_pack.read_builds(out / "finished")
    assert build.report["song"] == "Private Title 5.mp3" and build.mp3.name == "05-intro.mp3"
    assert intro_pack.approval(F.sha256(build.mp3), intro_pack.read_records(out / "finished")) is None


def test_it_stops_for_room_for_money_for_other_bytes_and_for_a_silent_dj(tmp_path):
    for more, code, asked in (({"room": lambda _: 5.0}, F.NO_ROOM, []), ({"most": 0.4}, F.STOPPED, []), ({"approved": {1: "8" * 64}, "tests": (1,)}, F.STOPPED, [1]),
                              ({"kind": {1: "silent", 2: "silent"}}, F.STOPPED, [1, 2])):
        out = tmp_path / str(len(list(tmp_path.iterdir())))
        _, store, stop = _go(out, [1, 2, 3], **more)
        assert stop.code == code and store.asked == asked
    good = hashlib.sha256(b"song 1").hexdigest()
    assert _go(tmp_path / "good", [1], approved=F.approvals([f"1={good}"]))[2] is None
    with pytest.raises(ValueError):
        F.approvals(["1=867a439f"])


def test_what_a_failed_try_cost_still_counts_when_the_song_is_tried_again(tmp_path):
    out, paid, tries = tmp_path / "o", [0.0], []
    out.mkdir()

    def judged(number, *a, **k):
        paid[0] += 0.4                                     # the DJ is paid, then the build of a repair fails
        tries.append(number)
        if len(tries) == 1:
            raise F.NotBuilt("not built: the build refused")
        return _judged()(number, *a, **k)

    def run(songs):
        paid[0] = 0.0                                      # every start is a new process
        F.go(songs, out, COMMIT, FakeStore(), object(), lambda: paid[0], cap_usd=0.5, most_usd=1.2, least_free=6.0, approved={}, tools={},
             room=lambda _: 50.0, judged=judged, say=lambda _: None)
    run([1])
    run([1])
    assert F.record_of(out, 1).usd == 0.8
    with pytest.raises(F.Stop, match="could pass"):        # 0.8 spent: the next song's 0.5 would pass 1.2
        run([1, 2])


def test_exactly_the_owners_bytes_are_finished_by_his_word_and_the_dj_is_not_asked(tmp_path, monkeypatch):
    from djai.lean.song_check import engine, sheet
    mp3 = tmp_path / "a title.mp3"
    mp3.write_bytes(b"the file")
    report = {"song": "a title.mp3", "output": {"path": str(mp3)}}

    class Builder:
        def __init__(self, *a):
            pass

        def build(self, actions):
            return report

        def close(self):
            pass
    monkeypatch.setattr(engine, "Builder", Builder)
    monkeypatch.setattr(sheet, "of_build", lambda *a, **k: sheet.Sheet("01", "", 100.0, 60, (sheet.Line("bass", "intro_bass", sheet.FAULT, "thin", "x"),), True))

    def ask(*_):
        raise AssertionError("he is not asked")
    said = F.judge(1, mp3, tmp_path, tmp_path, ask, lambda: 0.0, 0.5, F.sha256(mp3))
    assert (said["outcome"], said["by"], said["verdict"]["by"], said["verdict"]["counts"]) == ("approved", "owner", "owner", True) and said["rounds"][0]["sheet"]["faults"] == ["intro_bass"]
    F.put_away(1, said, "a title.mp3", tmp_path, F.sha256(mp3))
    records = intro_pack.read_records(tmp_path / "finished")
    assert intro_pack.approval(F.sha256(mp3), records) is None and records[F.sha256(mp3)] == [("approved", True, True)]
    assert F.judge(1, mp3, tmp_path, tmp_path, ask, lambda: 0.0, 0.5, "0" * 64)["outcome"] == F.FAULTS


def test_an_approved_song_that_comes_out_otherwise_is_held_and_the_run_goes_on(tmp_path):
    lines, store, stop = _go(tmp_path / "o", [1, 2], approved={1: "3" * 64})
    assert stop is None and store.asked == [1, 2] and "NOT the bytes the owner approved" in lines[0]
    assert (tmp_path / "o/held/01-intro.mp3").is_file() and [p.name for p in sorted((tmp_path / "o/finished").glob("*.mp3"))] == ["02-intro.mp3"]
    assert not F.record_of(tmp_path / "o", 1).counts and "other bytes here: 1" in F.table([tmp_path / "o"])[0]


def test_the_table_sees_two_engines_and_other_bytes(tmp_path):
    for name, sha, commit in (("a", "1" * 64, COMMIT), ("b", "2" * 64, "b" * 40)):
        (tmp_path / name).mkdir()
        F.note(tmp_path / name, F.Record(123, "approved", commit, sha))
    text, fits = F.table([tmp_path / "a", tmp_path / "b"])
    assert not fits and "NOT ONE ENGINE" in text and "other bytes on two machines: 123" in text
    assert F.table([tmp_path / "a"])[1]


def test_the_store_reads_every_page_and_takes_only_whole_files(tmp_path):
    body, calls = b"x" * 10, []

    def run(cmd, stdout=None, **_):
        path = cmd[-1]
        calls.append(path)
        if "/assets/" in path:
            stdout.write(body)
            return subprocess.CompletedProcess(cmd, 0)
        rows = [{"id": 7, "tag_name": F.PARTS, "name": "n"}] if "releases?" in path else [{"name": f"a{path[-1]}-{k}", "id": k} for k in range(100 if path.endswith("page=1") else 3)]
        return subprocess.CompletedProcess(cmd, 0, json.dumps(rows), "")
    store = F.Store("o/r", run)
    assert len(store._of(F.PARTS)) == 103
    fine = {"id": 1, "size": 10, "digest": "sha256:" + hashlib.sha256(body).hexdigest()}
    assert store._fetch(fine, tmp_path / "f").read_bytes() == body
    F.time.sleep, keep = (lambda _: None), F.time.sleep
    try:
        for bad in ({**fine, "size": 11}, {**fine, "digest": "sha256:" + "0" * 64}):
            with pytest.raises(OSError):
                store._fetch(bad, tmp_path / "g")
    finally:
        F.time.sleep = keep
    assert not (tmp_path / "g").exists() and not (tmp_path / "g.part").exists()


# ------------------------------------------------------------------ a long run on a machine of its own: what must not be lost
def test_a_file_held_now_is_not_left_among_the_finished(tmp_path):
    """A run stopped between the file and its record builds the song again; should it come out held, the file of the first try must go."""
    out = tmp_path / "o"
    _go(out, [5])
    (out / "records/05.json").unlink()
    _go(out, [5], kind={5: F.FAULTS})
    assert (out / "held/05-intro.mp3").is_file() and not list((out / "finished").glob("05*"))
    (out / "records/05.json").unlink()
    _go(out, [5])
    assert (out / "finished/05-intro.mp3").is_file() and not list((out / "held").glob("05*"))


def _dies(on, error=SystemExit):
    good = _judged()

    def judged(number, *a):
        if number == on:
            raise error("the process is gone")
        return good(number, *a)
    return judged


def _run(out, songs, judged):
    store, lines = FakeStore(), []
    out.mkdir(exist_ok=True)
    F.go(songs, out, COMMIT, store, object(), lambda: 0.0, cap_usd=0.5, most_usd=100.0, least_free=6.0, approved={}, tools={}, room=lambda _: 50.0, judged=judged, say=lines.append)
    return store, lines


def test_a_song_the_run_dies_on_twice_cannot_stall_the_machine(tmp_path):
    out = tmp_path / "o"
    for _ in range(2):
        with pytest.raises(SystemExit):
            _run(out, [7, 8], _dies(7))
    store, lines = _run(out, [7, 8], _dies(7))
    assert store.asked == [8] and F.record_of(out, 7).outcome == F.ERROR and F.record_of(out, 7).why == F.DIED and F.record_of(out, 8).outcome == "approved"
    assert F.DIED in lines[0] and _run(out, [7, 8], _dies(7))[0].asked == []
    (out / "trying/07").unlink()                                          # taken away by hand: it is tried again
    assert _run(out, [7], _judged())[0].asked == [7] and F.record_of(out, 7).outcome == "approved"


def test_a_stop_by_hand_is_not_counted_against_the_song(tmp_path):
    out = tmp_path / "o"
    for _ in range(3):
        with pytest.raises(KeyboardInterrupt):
            _run(out, [7], _dies(7, KeyboardInterrupt))
    assert _run(out, [7], _judged())[0].asked == [7] and not list((out / "trying").iterdir())


def test_why_a_song_failed_is_kept_and_names_nobody(tmp_path):
    class Store(FakeStore):
        def fetch(self, number, work):
            if number == 5:
                raise F.Missing("its parts are not in the private releases")
            return super().fetch(number, work)
    out = tmp_path / "o"
    _go(out, [5, 13], Store())
    assert F.record_of(out, 5).why == "its parts are not in the private releases" and F.record_of(out, 13).why == "OSError"
    assert "Private Title 13" in (out / "logs/13.txt").read_text() and "Traceback" in (out / "logs/13.txt").read_text()
    assert "Private" not in "".join(p.read_text() for p in (out / "records").iterdir())


def test_the_inputs_of_a_share_are_looked_for_before_the_run(tmp_path):
    class Store:
        def index(self, work):
            return {n: {"asset": {"name": f"{n}-a.mp3"}, "filename": f"Private {n}.mp3"} for n in (1, 2, 3)}

        def _of(self, release):
            return {f"{n}-a.mp3": {} for n in (1, 2)} if release == F.SONGS else {f"batch__{n:02d}-song.zip": {} for n in (1, 3)}
    found = F.inputs_missing([1, 2, 3, 4], Store(), tmp_path)
    assert found == ["song 2: its parts are not in the private releases", "song 3: the recording is not in the private releases", "song 4: not in the list of recordings"]


def test_a_machine_with_other_libraries_is_told(tmp_path):
    pins = tmp_path / "c.txt"
    pins.write_text("# pins\nnumpy==2.4.6\nsoxr==1.1.0   # note\nabsent-thing==1.0\nfree-one>=2\n")
    found = F.other_versions(pins, {"numpy": "2.4.6", "soxr": "1.2.0"}.get, ("numpy", "soxr", "absent-thing"))
    assert found == ["soxr is 1.2.0, the approved builds had 1.1.0", "absent-thing is not installed"]


def test_the_table_says_what_is_still_open_and_sees_other_tools(tmp_path):
    for name, n, outcome, tools in (("a", 1, "approved", {"ffmpeg": "6"}), ("b", 2, F.FAULTS, {"ffmpeg": "7"})):
        (tmp_path / name).mkdir()
        F.note(tmp_path / name, F.Record(n, outcome, COMMIT, "1" * 64, counts=outcome == "approved", tools=tools))
    text, fits = F.table([tmp_path / "a", tmp_path / "b"], [1, 2, 3])
    assert "finished 1 of 3 wanted" in text and "not finished: 2" in text and "not built yet: 3" in text
    assert "NOT ONE TOOLSET" in text and not fits
    args = F.parser().parse_args(["table", "x", "--songs", "1-3"])
    assert args.songs == "1-3"


def test_a_machine_packs_its_own_share(tmp_path, monkeypatch):
    class Store(FakeStore):
        def names_file(self, path):
            path.write_text(json.dumps({"files": [{"order": n, "filename": f"Private Title {n}.mp3"} for n in (5, 101, 110, 130)]}))
            return path
    out = tmp_path / "o"
    _go(out, [5, 110])
    monkeypatch.setattr(intro_pack, "check_file", lambda *a: None)
    said = F.pack_share(out, tmp_path / "share.zip", Store())
    with zipfile.ZipFile(tmp_path / "share.zip") as z:
        assert sorted(z.namelist()) == ["Private Title 110.mp3", "Private Title 130.mp3", "Private Title 5.mp3"]
    assert "Private" not in said and "in 3" in said and not list(out.glob("*.json"))
    with pytest.raises(F.Refused, match="inside the repository"):
        F.pack_share(out, F.ROOT / "share.zip", Store())


def test_a_song_starts_clean_of_what_a_stopped_try_left(tmp_path):
    """A kept half build would be read back in place of being made (``remade``): the file could then be another than a fresh machine's."""
    out = tmp_path / "o"
    (out / "build/05/remade").mkdir(parents=True)
    (out / "build/05/remade/song.json").write_text("left by a process that died")
    seen, good = [], _judged()

    def judged(number, recording, parts, folder, *a):
        seen.append(sorted(p.name for p in folder.iterdir()))
        return good(number, recording, parts, folder, *a)
    _run(out, [5], judged)
    assert seen == [[]]


def test_a_mark_cut_short_by_the_stop_still_counts_once(tmp_path):
    out = tmp_path / "o"
    (out / "trying").mkdir(parents=True)
    (out / "trying/05").write_text("")
    assert _run(out, [5], _judged())[0].asked == [5]


def test_a_shutdown_is_a_stop_and_not_counted_against_the_song(tmp_path):
    """A container that is taken away, or a command that reaches its time limit, sends SIGTERM: the song did nothing."""
    keep = signal.getsignal(signal.SIGTERM)
    try:
        F.stop_on_term()
        good = _judged()

        def shut_down(*a):
            os.kill(os.getpid(), signal.SIGTERM)
            time.sleep(5)
            return good(*a)
        out = tmp_path / "o"
        for _ in range(3):
            with pytest.raises(KeyboardInterrupt):
                _run(out, [7], shut_down)
        assert not list((out / "trying").iterdir()) and _run(out, [7], good)[0].asked == [7]
    finally:
        signal.signal(signal.SIGTERM, keep)


def test_a_machine_with_its_own_thread_count_still_builds_as_the_gate_does(monkeypatch):
    """``gate.py`` forces 2 threads, as the approved files were built: a value the machine already had must not stand."""
    monkeypatch.setenv("OMP_NUM_THREADS", "8")
    again = importlib.util.spec_from_file_location("final_run_env", HERE)
    module = importlib.util.module_from_spec(again)
    sys.modules[again.name] = module
    again.loader.exec_module(module)
    assert os.environ["OMP_NUM_THREADS"] == "2"


# ------------------------------------------------------------------ other bytes than approved: the record says where the builds part
def _report(**change):
    said = {"inputs": {"recording": "a1", "measuring/drums.flac": "d1"}, "bpm": 93.0, "entry_bar": 4, "intro_bars": 8, "beat_added": "under bars 4-13 (made)",
            "one_tempo": {"bpm": 93.0, "method": "bars", "title": "Private Title", "beat_one": {"shift_beats": 0}},
            "groove": {"segments": [[0, 4, "open"]], "beat_under": {"runs": [{"bars": [4, 13], "source": "made", "kicks_left_out": 2}]}},
            "trace": [{"stage": "song_map", "reason": "map verse 1; lyrics refused: Private words; words in 3 s"}],
            "finish": {"shape": "continuous", "level": {"intro_gain_db": 0.0, "file_gain_db": 0.53}, "bars_raised_db": {"bar 5": -0.42},
                       "loudness": {"after_lufs": -14.02}}, "output": {"tags": {"title": "Private Title"}}}
    for path, value in change.items():
        at = said
        *way, last = path.split("__")
        for k in way:
            at = at[k]
        at[last] = value
    return said


def test_the_steps_of_a_build_hold_numbers_and_no_name():
    steps = F.build_steps(_report(), {"ffmpeg": "6", "threads": "2"})
    assert list(steps) == ["inputs", "tools", "grid", "sections", "beat", "finish"] and "Private" not in json.dumps(steps)


def test_the_first_step_that_differs_is_named():
    approved = F.build_steps(_report(), {"ffmpeg": "6"})

    def differs(tools=None, **change):
        return F.first_difference(approved, F.build_steps(_report(**change), tools or {"ffmpeg": "6"}))
    assert differs(finish__level__file_gain_db=0.2) == "finish (level.file_gain_db)"
    assert differs(finish__level__file_gain_db=0.2, entry_bar=5).startswith("sections (")             # the earliest wins
    assert differs({"ffmpeg": "7"}, entry_bar=5) == "tools (ffmpeg)"
    assert differs(inputs={"recording": "a1", "measuring/drums.flac": "other"}).startswith("inputs (")
    assert differs(inputs={"recording": "a1", "drums": "d1"}) == "no step's readings: only the encoded bytes"   # another layout of the same files


def test_an_approved_song_with_other_bytes_says_where_it_parted(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "REFERENCES", tmp_path / "refs")
    (tmp_path / "refs").mkdir()
    (tmp_path / "refs/01.json").write_text(json.dumps({"sha256": "3" * 64, "commit": COMMIT, "steps": F.build_steps(_report(), {})}))
    good = _judged()

    def judged(*a):
        said = good(*a)
        said["report"] = {**_report(finish__level__file_gain_db=0.2), **said["report"]}
        return said
    store, lines = FakeStore(), []
    (tmp_path / "o").mkdir()
    F.go([1, 2], tmp_path / "o", COMMIT, store, object(), lambda: 0.0, cap_usd=0.5, most_usd=100.0, least_free=6.0, approved={1: "3" * 64, 2: "4" * 64}, tools={},
         room=lambda _: 50.0, judged=judged, say=lines.append)
    assert F.record_of(tmp_path / "o", 1).why == "NOT the bytes the owner approved: held; parted at finish (level.file_gain_db)"
    assert F.record_of(tmp_path / "o", 2).why == "NOT the bytes the owner approved: held; no reference of the approved build"
    assert "parted at finish" in F.table([tmp_path / "o"])[0]


def test_a_reference_is_only_taken_from_the_approved_bytes(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "REFERENCES", tmp_path / "refs")
    (tmp_path / "b").mkdir()
    (tmp_path / "b/x.mp3").write_bytes(b"the approved file")
    (tmp_path / "b/x_qa.json").write_text(json.dumps(_report(output__name="x.mp3")))
    with pytest.raises(F.Refused, match="not the approved bytes"):
        F.take_reference(1, tmp_path / "b", "0" * 64, COMMIT, {})
    path = F.take_reference(1, tmp_path / "b", hashlib.sha256(b"the approved file").hexdigest(), COMMIT, {"ffmpeg": "6"})
    assert path == tmp_path / "refs/01.json" and "Private" not in path.read_text() and json.loads(path.read_text())["steps"]["tools"] == {"ffmpeg": "6"}


def test_an_engine_without_a_repair_the_run_needs_is_refused():
    def git(has):
        def ran(*a):
            if a[0] == "rev-parse":
                return COMMIT
            if a[0] == "merge-base" and a[2] not in has:
                raise subprocess.CalledProcessError(1, "git")
            return ""
        return ran
    everything = set(F.NEEDED) | {"f" * 40}
    assert F.engine_commit("aaaaaaa", git(everything), {}, ("f" * 40,)) == COMMIT
    for name in F.NEEDED:
        with pytest.raises(F.Refused, match=name):
            F.engine_commit("aaaaaaa", git(everything - {name}), {})
    with pytest.raises(F.Refused, match="does not contain ffffffff"):
        F.engine_commit("aaaaaaa", git(set(F.NEEDED)), {}, ("f" * 40,))
    assert F.parser().parse_args(["run", "o", "--songs", "1", "--commit", COMMIT, "--contains", "abc1234"]).contains == ["abc1234"]


# ------------------------------------------------------------------ a build that is killed or fails half way (a build killed for memory once read as done)
def test_a_build_that_failed_inside_is_not_built_and_is_tried_again(tmp_path, monkeypatch):
    """``build_song`` never raises: out of memory, or a child program killed, comes back as status "refused", with whatever it had written."""
    from djai.lean.song_check import engine, sheet
    built = []

    class Builder:
        def __init__(self, source, parts, folder):
            self.folder, self.song = folder, None

        def build(self, actions):
            half = self.folder / "Private Title.mp3"
            half.write_bytes(b"half an in")
            built.append(1)
            return {"status": "refused", "reason": "error in render: MemoryError: /x/Private Title.wav", "output": {"path": str(half)}, "bpm": 100.0}

        def close(self):
            pass
    monkeypatch.setattr(engine, "Builder", Builder)
    monkeypatch.setattr(sheet, "of_build", lambda *a, **k: sheet.Sheet("07", "", 100.0, 60, (), True))
    out = tmp_path / "o"
    out.mkdir()
    for _ in range(2):
        F.go([7], out, COMMIT, FakeStore(), None, lambda: 0.0, cap_usd=0.5, most_usd=0.0, least_free=6.0, approved={}, tools={}, room=lambda _: 50.0, say=lambda _: None)
    record = F.record_of(out, 7)
    assert len(built) == 2                                                          # not "done": the next start builds it again
    assert record.outcome == F.ERROR and record.why == "not built: error in render (MemoryError)" and not record.counts
    assert not list(out.glob("finished/*")) and not list(out.glob("held/*"))
    assert "not built: 7 (error in render (MemoryError))" in F.table([out], [7])[0]


_KILLED = """
import hashlib, importlib.util, os, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("final_run_k", sys.argv[1])
F = importlib.util.module_from_spec(spec); sys.modules[spec.name] = F; spec.loader.exec_module(F)
out, when = Path(sys.argv[2]), sys.argv[3]
class Store:
    def original_name(self, number, work): return "t.mp3"
    def fetch(self, number, work):
        (work / "parts").mkdir()
        return work / "x.mp3", work / "parts"
def judged(number, recording, parts, folder, *a):
    file = folder / "a-intro.mp3"
    file.write_bytes(b"half an in")
    if when == "building":
        os._exit(137)                                       # the kernel takes the process in the middle of the build
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    return {"song": "07", "outcome": "approved", "by": "DJ", "why": "", "file": str(file), "open": [], "usd": 0.0, "rounds": [],
            "verdict": {"decision": "approved", "by": "DJ", "counts": True, "mp3_sha256": digest, "beat_one": "settled", "way_out": {}},
            "report": {"bpm": 100.0, "output": {"path": str(file), "name": file.name, "tags": {}}}}
if when == "put away":
    real = F.note                                           # the file is in finished and its record is not written yet
    F.note = lambda folder, record: real(folder, record) if record.why == F.DIED else os._exit(137)
F.go([7], out, "a" * 40, Store(), None, lambda: 0.0, cap_usd=0.5, most_usd=0.0, least_free=0.0, approved={}, tools={}, judged=judged, say=print)
"""


def _killed(out, when):
    out.mkdir(exist_ok=True)
    return subprocess.run([sys.executable, "-c", _KILLED, str(HERE), str(out), when], env={**os.environ, "PYTHONPATH": str(HERE.parents[2] / "src")},
                          capture_output=True, text=True, timeout=120, check=False).returncode


@pytest.mark.parametrize("when", ["building", "put away"])
def test_a_build_killed_half_way_is_never_finished_and_never_packed(tmp_path, monkeypatch, when):
    out = tmp_path / "o"
    assert _killed(out, when) == 137 and F.record_of(out, 7) is None
    monkeypatch.setattr(intro_pack, "pack", lambda *a, **k: pytest.fail("a file without its record went to the zip") if list(out.glob("finished/*.mp3")) else F.Refused)
    if list(out.glob("finished/*.mp3")):
        with pytest.raises(F.Refused, match="without its record: 7;"):
            F.pack_share(out, tmp_path / "z.zip", FakeStore())
    assert _killed(out, when) == 137 and _killed(out, when) == 0                    # two deaths, then it is passed over and named
    record = F.record_of(out, 7)
    assert record.outcome == F.ERROR and record.why == F.DIED and not record.counts
    assert not list(out.glob("finished/*")) and not list(out.glob("held/*"))
    assert f"not built: 7 ({F.DIED})" in F.table([out], [7])[0]


# ------------------------------------------------------------------ one build on a machine
def test_a_second_final_run_on_the_machine_is_refused(tmp_path, monkeypatch, capsys):
    started = []
    monkeypatch.setattr(F, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(F, "engine_commit", lambda *a, **k: COMMIT)
    monkeypatch.setattr(F, "Store", FakeStore)
    monkeypatch.setattr(F, "stop_on_term", lambda: None)
    monkeypatch.setattr(F, "go", lambda *a, **k: started.append(k))
    asked = ["run", str(tmp_path / "o"), "--songs", "1", "--commit", COMMIT, "--no-dj"]
    held = F.machine_lock()
    assert F.main(asked) == F.REFUSED and not started and "another final run works on this machine" in capsys.readouterr().out
    held.close()
    F.main(asked)
    assert started[0]["memory"] is F.free_memory_gb                                   # and the real run looks at the memory before each song


def test_no_song_is_started_without_the_memory_for_a_build(tmp_path):
    store, out = FakeStore(), tmp_path / "o"
    out.mkdir()
    with pytest.raises(F.Stop, match="5 GB of memory free") as stop:
        F.go([1], out, COMMIT, store, None, lambda: 0.0, cap_usd=0.5, most_usd=0.0, least_free=6.0, approved={}, tools={}, room=lambda _: 50.0, memory=lambda: 5.0, judged=_judged())
    assert stop.value.code == F.NO_ROOM and store.asked == [] and not list(out.glob("trying/*"))


def test_the_memory_free_is_what_the_containers_own_limit_leaves(tmp_path):
    proc, groups = tmp_path / "proc", tmp_path / "cgroup"
    (proc / "self").mkdir(parents=True)
    (proc / "meminfo").write_text("MemTotal: 16000000 kB\nMemAvailable: 12000000 kB\n")
    (proc / "self/status").write_text("VmRSS:\t 1000000 kB\n")
    (proc / "self/cgroup").write_text("4:memory:/a/b\n0::/\n")
    (groups / "memory/a/b").mkdir(parents=True)
    for name, text in (("memory.limit_in_bytes", "14000000000"), ("memory.usage_in_bytes", "13000000000"), ("memory.stat", "total_inactive_file 2000000000\n")):
        (groups / "memory/a/b" / name).write_text(text)
    assert F.free_memory_gb(proc, groups) == pytest.approx(3.0 + 1.024)                # the limit's rest, and what this run holds already
    (proc / "self/cgroup").write_text("0::/\n")
    assert F.free_memory_gb(proc, groups) == pytest.approx(12.288 + 1.024)            # no limit: the kernel's own word
