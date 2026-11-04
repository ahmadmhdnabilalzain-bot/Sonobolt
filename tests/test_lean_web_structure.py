"""Client jobs run the CLI analysis (upgrade --promote, structure) with a safe fallback,
and lyrics stay in data that retention deletes. The engine is ``FakeEngine``; no audio,
no network. ``LeanEngine`` adapter tests monkeypatch the analysis functions."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean import djedit  # noqa: E402
from djai.lean import structure as structure_mod  # noqa: E402
from djai.lean import upgrade as upgrade_mod  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import LeanEngine, Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, critic_report, post, song, wait_for  # noqa: E402

LYRIC = "secret sung line about the moon"
STRUCTURE = {"choruses": [{"start_bar": 16, "end_bar": 32}, {"start_bar": 48, "end_bar": 64}]}


class AnalysisEngine(FakeEngine):
    """FakeEngine with the two steps; ``fail`` = steps that raise (with lyrics in the message)."""

    def __init__(self, fail=(), **kw):
        super().__init__(**kw)
        self.fail, self.calls, self.played_records = set(fail), [], []
        self.during = []                     # job states seen while the steps run
        self.peek = lambda: None

    def _step(self, name, cache_dir):
        self.calls.append((name, Path(cache_dir).name))
        self.during.append(self.peek())
        if name in self.fail:
            raise RuntimeError(LYRIC)

    def upgrade(self, source, cache_dir):
        self._step("upgrade", cache_dir)
        return {**json.loads((Path(cache_dir) / "analysis.json").read_text()), "version": 2}

    def structure(self, cache_dir):
        self._step("structure", cache_dir)
        return STRUCTURE

    def played_minutes(self, record, work_dir=None):
        self.played_records.append(record)
        return super().played_minutes(record, work_dir=work_dir)


def run_job(tmp_path, engine, clock=None):
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0)
    app = create_app(settings, engine, **({"clock": clock} if clock else {}))
    return TestClient(app), app


def finish(client, files=THREE):
    r = post(client, files)
    assert r.status_code == 201, r.text
    jid = r.json()["id"]
    return jid, wait_for(client, jid, lambda j: j["status"] in ("done", "failed", "review"))


def test_structure_is_used_when_it_succeeds(tmp_path):
    eng = AnalysisEngine()
    client, _ = run_job(tmp_path, eng)
    with client:
        _, j = finish(client)
    assert j["status"] == "done" and j["result"]["analysis_fallbacks"] == []
    shas = [s["sha256"] for s in j["songs"]]
    assert eng.calls == [(step, sha) for sha in shas for step in ("upgrade", "structure")]
    assert all(s["choruses"] == 2 for s in j["songs"])
    assert all(r["version"] == 2 for r in eng.played_records)      # planning reads the promoted record


def test_structure_choruses_save_a_song_the_v1_analysis_found_none_in(tmp_path):
    files = [(n, song(120, tag=n, chorus=0)) for n in ("a.mp3", "b.mp3", "c.mp3")]
    client, _ = run_job(tmp_path, AnalysisEngine())
    with client:
        _, j = finish(client, files)
    assert j["status"] == "done" and all(s["status"] == "in_mix" for s in j["songs"])


@pytest.mark.parametrize("fail", [("upgrade",), ("structure",), ("upgrade", "structure")])
def test_failure_falls_back_and_is_recorded_without_its_message(tmp_path, fail):
    eng = AnalysisEngine(fail=fail)
    client, _ = run_job(tmp_path, eng)
    with client:
        jid, j = finish(client)
    assert j["status"] == "done"
    notes = j["result"]["analysis_fallbacks"]
    assert sorted({n["step"] for n in notes}) == sorted(fail) and len(notes) == 3 * len(fail)
    assert {n["error"] for n in notes} == {"RuntimeError"} and notes[0]["title"]
    assert all(s["choruses"] == 2 for s in j["songs"])             # chorus=2 in analysis and structure
    assert {step for step, _ in eng.calls} == {"upgrade", "structure"}   # one failing does not stop the other
    assert LYRIC not in json.dumps(j)
    assert LYRIC not in (tmp_path / "data" / "jobs" / jid / "job.json").read_text()
    assert any("using the basic analysis" in line for line in j["log"])


def test_song_without_any_chorus_is_still_refused_when_structure_failed(tmp_path):
    files = [("none.mp3", song(120, tag="none", chorus=0))] + THREE
    client, _ = run_job(tmp_path, AnalysisEngine(fail=("structure",)))
    with client:
        _, j = finish(client, files)
    assert j["status"] == "done"
    assert j["songs"][0]["status"] == "refused" and "no chorus" in j["songs"][0]["error"]


def test_engine_without_the_steps_behaves_as_before(tmp_path):
    client, _ = run_job(tmp_path, FakeEngine())
    with client:
        _, j = finish(client)
    assert j["status"] == "done" and j["result"]["analysis_fallbacks"] == []


def test_analysis_stage_stays_running_with_sensible_progress(tmp_path):
    eng = AnalysisEngine()
    client, app = run_job(tmp_path, eng)
    mgr = app.state.manager
    eng.peek = lambda: json.loads(json.dumps(mgr._jobs[mgr.current]["stages"]["analysis"]))
    with client:
        _, j = finish(client)
    assert all(d["state"] == "running" and "(sections)" in d["detail"] for d in eng.during)
    seen = [d["progress"] for d in eng.during]
    assert seen == sorted(seen) and 0 < seen[0] < 1 and seen[-1] < 1
    assert j["stages"]["analysis"]["state"] == "done" and j["stages"]["analysis"]["progress"] == 1.0
    assert j["stages"]["analysis"]["detail"] == ""


# ---------------------------------------------------------------- lyrics and retention

class LyricCriticEngine(AnalysisEngine):
    """Writes what the real engine writes when lyrics are available."""

    def __init__(self):
        super().__init__(critique=None)
        self.critique_result = critic_report(7.0, "revise", [("phrase_start", "enters_mid_section", 5.0, 0.7)])
        self.critique_result["findings"][0]["note"] = f"the first thing sung is ('{LYRIC}')"

    def structure(self, cache_dir):
        (Path(cache_dir) / "lyrics_ref.json").write_text(json.dumps({"found": True, "syncedLyrics": LYRIC}))
        return super().structure(cache_dir)

    def render(self, songs, work, out):
        rep = super().render(songs, work, out)
        rp = out / "mix_report.json"
        saved = json.loads(rp.read_text())
        saved["tracks"][0]["djedit"] = {"first_words": [{"block": "chorus", "first_word": LYRIC}]}
        rp.write_text(json.dumps(saved))
        (out / "round_0").mkdir()
        (out / "round_0" / "critique.json").write_text(LYRIC)
        return rep

    def critique(self, out, work_dirs):
        (Path(out) / "critique.json").write_text(LYRIC)
        (Path(out) / "critique.md").write_text(LYRIC)
        (Path(out) / "revise_log.json").write_text(LYRIC)
        return super().critique(out, work_dirs)


def _files_quoting(root: Path) -> list[Path]:
    return [p for p in root.rglob("*") if p.is_file() and LYRIC.encode() in p.read_bytes()]


def test_lyrics_stay_in_working_data_and_go_with_the_audio(tmp_path):
    now = [1_800_000_000.0]
    client, app = run_job(tmp_path, LyricCriticEngine(), clock=lambda: now[0])
    data = tmp_path / "data"
    with client:
        jid, j = finish(client)
        assert j["status"] == "done"
        jd = data / "jobs" / jid
        kept_for_good = _files_quoting(jd / "out") + _files_quoting(jd / "uploads")
        assert kept_for_good == [] and LYRIC not in (jd / "job.json").read_text()
        assert LYRIC not in json.dumps(app.state.manager._jobs[jid])
        assert LYRIC not in " ".join(j["log"])
        # the critic's reports wait for the human reviewer, next to the audio
        assert (jd / "work" / "critic" / "critique.md").read_text() == LYRIC
        assert (jd / "work" / "critic" / "round_0" / "critique.json").is_file()
        assert (jd / "out" / "mix_report.json").is_file()
        shas = [s["sha256"] for s in j["songs"]]
        assert all((data / "cache" / sha / "lyrics_ref.json").is_file() for sha in shas)

        now[0] += 49 * 3600
        assert app.state.manager.cleanup_expired() == [jid]
        assert _files_quoting(data) == []
        assert not any((data / "cache" / sha).exists() for sha in shas)


# ---------------------------------------------------------------- LeanEngine adapter

def _track(tmp_path, analysis=None) -> Path:
    d = tmp_path / "cache"
    d.mkdir()
    (d / "analysis.json").write_text(json.dumps(analysis or {"version": 1, "grid": {"bars": [0.0, 2.0]}}))
    return d


def _no_plan(monkeypatch):
    from djai.lean import cli
    monkeypatch.setattr(cli, "grid_of", lambda rec: SimpleNamespace(bars=[0.0, 2.0], bar_period=2.0))


def test_lean_engine_upgrade_promotes_and_returns_the_canonical_record(tmp_path, monkeypatch):
    d = _track(tmp_path)
    seen = []

    def promote(work_dir, record):
        seen.append(("promote", record))
        (Path(work_dir) / "analysis.json").write_text(json.dumps({"version": 2}))

    monkeypatch.setattr(upgrade_mod, "upgrade_analysis",
                        lambda w, mix_path=None: seen.append(("upgrade", mix_path)) or {"v2": True})
    monkeypatch.setattr(upgrade_mod, "promote_v2", promote)
    assert LeanEngine().upgrade(d / "source.mp3", d) == {"version": 2}
    assert seen == [("upgrade", d / "source.mp3"), ("promote", {"v2": True})]


def test_lean_engine_structure_runs_once_then_reuses_the_cached_record(tmp_path, monkeypatch):
    d = _track(tmp_path)
    runs = []
    good = {"sections": [], "choruses": [{"start_bar": 0, "end_bar": 1}], "verse1": None}

    def run_track(path):
        runs.append(path)
        (Path(path) / "structure.json").write_text(json.dumps(good))

    monkeypatch.setattr(structure_mod, "run_track", run_track)
    monkeypatch.setattr(djedit, "plan_edit", lambda st, rec, grid, words=None: None)
    _no_plan(monkeypatch)
    eng = LeanEngine()
    assert len(eng.structure(d)["choruses"]) == 1
    assert len(eng.structure(d)["choruses"]) == 1
    assert runs == [d]


@pytest.mark.parametrize("written", ['{"sections": [], "choruses": [], "verse1": null}', "{not json"],
                         ids=["no-chorus", "corrupt"])
def test_lean_engine_removes_a_structure_the_edit_cannot_use(tmp_path, monkeypatch, written):
    d = _track(tmp_path)
    monkeypatch.setattr(structure_mod, "run_track",
                        lambda path: (Path(path) / "structure.json").write_text(written))
    _no_plan(monkeypatch)
    with pytest.raises(ValueError):
        LeanEngine().structure(d)
    assert not (d / "structure.json").exists()                     # the render now derives its sections


def test_lean_engine_structure_failure_writes_nothing(tmp_path, monkeypatch):
    d = _track(tmp_path)

    def boom(path):
        raise RuntimeError("no stems")

    monkeypatch.setattr(structure_mod, "run_track", boom)
    with pytest.raises(RuntimeError):
        LeanEngine().structure(d)
    assert not (d / "structure.json").exists()
