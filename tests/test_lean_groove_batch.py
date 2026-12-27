"""tools/stemtrain/jobs/groove_batch.py (job groove-batch, DJAI-518). A fake separator and a fake build child; no weights,
no network, no real audio."""
import hashlib
import json
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "stemtrain" / "jobs"))
import groove_batch as G  # noqa: E402

RATE = 44100


def make_inputs(folder: Path, orders=(1, 2)) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for order in orders:
        name = f"{order:02d}-abc.wav"
        sf.write(str(folder / name), np.full((RATE, 2), 0.01 * order, np.float32), RATE)
        files.append({"order": order, "filename": f"Secret Artist - Secret Title {order}.wav",
                      "sha256": hashlib.sha256((folder / name).read_bytes()).hexdigest(), "asset": {"name": name}})
    (folder / G.INDEX).write_text(json.dumps({"files": files}))
    return folder


class Separator:
    def __init__(self):
        self.calls = 0

    def __call__(self, src, out, settings):
        self.calls += 1
        Path(out).mkdir(parents=True, exist_ok=True)
        rng = np.random.default_rng(self.calls)
        parts = {k: (rng.standard_normal((RATE, 2)) * 0.05).astype(np.float32) for k in ("drums", "vocals", "bass")}
        parts["melody"] = (rng.standard_normal((RATE, 2)) * 0.05).astype(np.float32) + parts["bass"]
        paths = {}
        for k, v in {**parts, "mix": parts["drums"] + parts["vocals"] + parts["melody"]}.items():
            paths[k] = Path(out) / f"{k}.wav"
            sf.write(str(paths[k]), v, RATE, subtype="FLOAT")
        return {**paths, "rate": RATE, "seconds": 1.0}


def child(args, log, timeout, env, status="ok_with_issues", code=0):
    """In place of the build process: writes what ``build_song`` would."""
    song, stems, out = map(Path, args[-3:])
    assert sorted(p.name for p in stems.iterdir()) == ["bass.flac", "drums.flac", "melody.flac", "vocals.flac"]
    assert song.name.startswith("Secret Artist")          # the build sees the original file name
    log.write_text(f"built {song.name}\n")
    mp3 = out / f"{song.stem}.mp3"
    mp3.write_bytes(b"ID3")
    checks = [{"name": "grid_drift", "passed": False, "judged": True, "why": "Secret words"},
              {"name": "clicks", "passed": True, "judged": True},
              {"name": "intro_end", "passed": True, "judged": False},
              {"name": "note", "passed": False, "advisory": True}]
    rep = {"status": status, "checks": checks, "output": {"path": str(mp3)}, "intro_bars": 8, "warnings": []}
    if status == "refused":
        rep = {"status": "refused", "reason": "error in load", "warnings": []}
    (out / f"{song.stem}_qa.json").write_text(json.dumps(rep))
    return code


def run(tmp_path, **kw):
    kw.setdefault("separate", Separator())
    kw.setdefault("child", child)
    kw.setdefault("ram_gb", 32.0)
    kw.setdefault("cpus", 8)
    return G.run(tmp_path / "in", tmp_path / "out", tmp_path / "work", **kw)


def batch(tmp_path) -> dict:
    return json.loads((tmp_path / "out" / "batch.json").read_text())


def test_each_song_gets_an_mp3_a_report_and_a_stems_zip_named_by_number_only(tmp_path, capsys):
    make_inputs(tmp_path / "in")
    assert run(tmp_path) == 0
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [
        "01-intro.mp3", "01-qa.json", "01-stems.zip", "02-intro.mp3", "02-qa.json", "02-stems.zip", "batch.json"]
    b = batch(tmp_path)
    assert b["done"] == [1, 2] and b["remaining"] == [] and b["failed"] == [] and b["builds_in_parallel"] == 2
    row = b["per_song"][0]
    assert row["failed_checks"] == ["grid_drift", "intro_end"] and row["stems_from"] == "separated" and not row["words_missing"]
    with zipfile.ZipFile(tmp_path / "out" / "01-stems.zip") as z:          # the stems-batch layout
        assert sorted(Path(n).name for n in z.namelist()) == ["bass.flac", "drums.flac", "melody.flac", "vocals.flac"]
        assert {n.split("/")[0] for n in z.namelist()} == {"01-secret-artist-secret-title-1"}
    # the workflow log and batch.json (printed into it) are public
    public = capsys.readouterr().out + (tmp_path / "out" / "batch.json").read_text()
    assert "secret" not in public.lower()


def test_a_finished_song_is_skipped_and_existing_stems_are_not_separated_again(tmp_path):
    make_inputs(tmp_path / "in")
    first = Separator()
    run(tmp_path, separate=first)
    (tmp_path / "out" / "02-intro.mp3").unlink()
    again = Separator()
    assert run(tmp_path, separate=again) == 0
    b = batch(tmp_path)
    assert again.calls == 0 and b["skipped_existing"] == [1] and b["done"] == [2]
    assert b["per_song"][1]["stems_from"] == "this run"
    # stems of an earlier run uploaded to the inputs (stems-batch names its zips after the title)
    (tmp_path / "out" / "02-stems.zip").rename(tmp_path / "in" / "02-some-title.zip")
    (tmp_path / "out" / "02-intro.mp3").unlink()
    assert run(tmp_path, separate=again) == 0
    assert again.calls == 0 and batch(tmp_path)["per_song"][1]["stems_from"] == "inputs"
    assert (tmp_path / "out" / "02-stems.zip").is_file()


def test_no_time_left_leaves_songs_remaining(tmp_path):
    make_inputs(tmp_path / "in")
    sep = Separator()
    assert run(tmp_path, separate=sep, deadline=time.time() + 5) == 0
    assert sep.calls == 0 and batch(tmp_path)["remaining"] == [1, 2]


def test_a_build_stopped_by_the_deadline_keeps_its_stems_and_stays_remaining(tmp_path):
    make_inputs(tmp_path / "in", (1,))
    assert run(tmp_path, child=lambda *a: None) == 0
    assert batch(tmp_path)["remaining"] == [1] and (tmp_path / "out" / "01-stems.zip").is_file()
    assert not (tmp_path / "out" / "01-intro.mp3").exists()


@pytest.mark.parametrize("how,status", [({"code": -9}, "failed"), ({"status": "refused"}, "refused")])
def test_a_failed_or_refused_build_is_reported_and_the_others_still_run(tmp_path, how, status):
    make_inputs(tmp_path / "in")

    def one_bad(args, log, timeout, env):
        return child(args, log, timeout, env, **(how if "Title 1" in args[-3] else {}))
    assert run(tmp_path, child=one_bad) == 1
    b = batch(tmp_path)
    assert b["done"] == [2] and [f["order"] for f in b["failed"]] == [1] and b["per_song"][0]["status"] == status
    assert (tmp_path / "out" / "01-build.log").is_file() and not (tmp_path / "out" / "01-intro.mp3").exists()


def test_a_song_whose_file_differs_from_the_index_fails_without_stopping_the_batch(tmp_path, capsys):
    in_dir = make_inputs(tmp_path / "in")
    (in_dir / "01-abc.wav").write_bytes(b"changed")
    assert run(tmp_path) == 1
    b = batch(tmp_path)
    assert b["done"] == [2] and b["failed"] == [{"order": 1, "stage": "inputs", "error": "SystemExit"}]
    assert "secret" not in capsys.readouterr().out.lower()


def test_run_child_kills_the_whole_group_at_the_timeout(tmp_path):
    code = ("import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']);"
            "print('up', flush=True); time.sleep(60)")
    t = time.time()
    assert G.run_child([sys.executable, "-c", code], tmp_path / "log", 3, None) is None
    assert time.time() - t < 30
    assert G.run_child([sys.executable, "-c", "raise SystemExit(3)"], tmp_path / "log", 30, None) == 3


def test_builds_in_parallel_follows_ram_and_cpus():
    assert G.builds_in_parallel(16, 8) == 1 and G.builds_in_parallel(32, 9) == 3 and G.builds_in_parallel(125, 9) == 3
    assert G.builds_in_parallel(50, 32) == 5 and G.builds_in_parallel(6, 2) == 1


def test_the_pods_limits_come_from_its_cgroup():
    meminfo = {"/proc/meminfo": "MemTotal:       131000000 kB"}
    assert G.ram_limit_gb({**meminfo, "/sys/fs/cgroup/memory.max": "50000000000"}.get) == pytest.approx(50.0)
    for unlimited in ({"/sys/fs/cgroup/memory.max": "max"}, {"/sys/fs/cgroup/memory/memory.limit_in_bytes": str(1 << 62)}):
        assert G.ram_limit_gb(lambda p: {**meminfo, **unlimited}.get(p, "")) == pytest.approx(131000000 * 1024 / 1e9)
    assert G.cpu_limit(lambda p: "200000 100000" if p == "/sys/fs/cgroup/cpu.max" else "") == min(2, G.cpu_limit(lambda p: ""))


def test_words_missing_is_read_from_the_builds_warnings():
    assert G.words_missing({"warnings": ["no words for the section map: IncompleteSnapshotError"]})
    assert not G.words_missing({"warnings": ["Warning: something else"]})


def test_rehearsal_song_is_synthetic_and_listed_in_an_index(tmp_path):
    in_dir, stems = G.rehearsal_song(tmp_path)
    got = G.LR.pick(in_dir, ((1, "batch", ""),), G.INDEX)
    assert got[0]["path"].is_file() and G.LR.batch_songs(in_dir, "all", G.INDEX) == ((1, "batch", ""),)
    assert sorted(p.stem for p in stems.iterdir()) == ["bass", "drums", "melody", "vocals"]
