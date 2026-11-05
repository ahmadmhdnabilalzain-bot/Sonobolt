"""Per-job rights attestation (ledger DJAI-106): both ticks are required, one evidence
record per job is written once and outlives the audio. The audio engine is mocked."""
from __future__ import annotations

import hashlib
import json
import re

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import app as web_app, retention, statements  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, wait_for  # noqa: E402

BASE = {"preset": "dj", "hours": "1", "name": "Ahmad Test", "email": "a@example.com"}
TICKS = {"rights": "1", "age": "1", "terms": "1"}
NOW = 1_800_000_000.0          # 2027-01-15T08:00:00Z


class Clock:
    t = NOW

    def __call__(self):
        return self.t


def make(tmp_path):
    engine, clock = FakeEngine(), Clock()
    app = web_app.create_app(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0), engine, clock=clock)
    return TestClient(app), app.state.manager, engine, clock


def order(client, ticks=TICKS, files=THREE):
    return client.post("/api/jobs", data={**BASE, **ticks},
                       files=[("files", (n, d, "audio/mpeg")) for n, d in files])


def everything_under(path):
    return [p for p in path.rglob("*") if p.is_file()] if path.exists() else []


@pytest.mark.parametrize("ticks, word", [
    ({"age": "1"}, "own"),
    ({"rights": "1"}, "18"),
    ({"rights": "", "age": "1"}, "own"),
    ({"rights": "1", "age": ""}, "18"),
    ({"rights": "1", "age": "0"}, "18"),
    ({}, "own"),
], ids=["no-rights", "no-age", "blank-rights", "blank-age", "false-age", "neither"])
def test_missing_tick_is_400_and_nothing_is_stored_or_processed(tmp_path, ticks, word):
    client, mgr, engine, _ = make(tmp_path)
    with client:
        r = order(client, ticks)
        assert r.status_code == 400 and word in r.json()["detail"]
        assert everything_under(mgr.jobs_dir) == [] and list(mgr.jobs_dir.iterdir()) == []
        assert everything_under(mgr.data / "invoices") == []
        assert engine.separated == [] and mgr.queue_full() is False and mgr._jobs == {}


def test_evidence_record_holds_the_agreed_fields_and_true_fingerprints(tmp_path):
    client, mgr, _, _ = make(tmp_path)
    files = [*THREE, ("again.mp3", THREE[0][1])]          # a duplicate upload is still an uploaded file
    with client:
        r = order(client, files=files)
        assert r.status_code == 201
        jid = r.json()["id"]
        rec = json.loads((mgr.job_dir(jid) / retention.ATTESTATION_FILE).read_text(encoding="utf-8"))
        assert rec == {
            "job_id": jid,
            "time_utc": "2027-01-15T08:00:00Z",
            "customer": {"name": "Ahmad Test", "email": "a@example.com"},
            "ip_hash": retention.ip_hash("testclient", mgr.data),
            "terms_version": statements.TERMS_VERSION,
            "statements": {"rights": statements.RIGHTS_STATEMENT, "age": statements.AGE_STATEMENT,
                           "terms": statements.TERMS_STATEMENT,
                           "delivery": statements.delivery_statement(24)},
            "files_sha256": [hashlib.sha256(d).hexdigest() for _, d in files],
        }
        assert rec["ip_hash"] not in client.get(f"/api/jobs/{jid}").text          # stored, never served


def test_evidence_survives_expiry_unchanged_and_the_audio_goes(tmp_path):
    client, mgr, _, clock = make(tmp_path)
    with client:
        jid = order(client).json()["id"]
        jd = mgr.job_dir(jid)
        before = (jd / retention.ATTESTATION_FILE).read_bytes()
        assert wait_for(client, jid, lambda j: j["status"] not in ("queued", "running"))["status"] == "done"
        assert (jd / "out" / "mix.mp3").is_file() and not (jd / "uploads").exists()

        clock.t += 49 * 3600
        assert mgr.cleanup_expired() == [jid]

        assert (jd / retention.ATTESTATION_FILE).read_bytes() == before
        assert json.loads(before)["files_sha256"]
        assert not (jd / "uploads").exists() and not (jd / "songs").exists() and not (jd / "work").exists()
        assert not list(jd.rglob("*.mp3")) and not list(jd.rglob("*.wav"))
        kept = json.loads((jd / "job.json").read_text(encoding="utf-8"))
        assert all("sha256" not in s for s in kept["songs"])          # the scrub of job.json stays
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 410


def test_evidence_is_written_once_and_never_overwritten(tmp_path):
    retention.write_attestation(tmp_path, {"first": True})
    first = (tmp_path / retention.ATTESTATION_FILE).read_bytes()
    with pytest.raises(FileExistsError):
        retention.write_attestation(tmp_path, {"second": True})
    assert (tmp_path / retention.ATTESTATION_FILE).read_bytes() == first


def test_job_is_not_started_when_the_evidence_cannot_be_written(tmp_path, monkeypatch):
    client, mgr, engine, _ = make(tmp_path)

    def refuse(*_a):
        raise OSError("disk full")

    monkeypatch.setattr(retention, "write_attestation", refuse)
    with client, pytest.raises(OSError):
        order(client)
    assert mgr._jobs == {} and engine.separated == []


def test_page_ticks_start_unticked_and_show_the_recorded_wording(tmp_path):
    client, _, _, _ = make(tmp_path)
    with client:
        page = client.get("/").text
        cfg = client.get("/api/config").json()
    for box, statement in (("rights", statements.RIGHTS_STATEMENT), ("age", statements.AGE_STATEMENT)):
        tag = re.search(rf'<input type="checkbox" id="{box}"[^>]*>', page).group(0)
        assert "checked" not in tag and statement in page
        assert f'$("{box}").checked' in page and f'fd.append("{box}", "1")' in page
    assert cfg["rights_statement"] == statements.RIGHTS_STATEMENT and cfg["age_statement"] == statements.AGE_STATEMENT
