"""The final run: who takes which song, when it may start, when it stops, and what it leaves behind. Nothing is fetched and nobody is asked."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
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
