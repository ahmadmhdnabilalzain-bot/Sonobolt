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
from test_lean_web import CREATE_JS, THREE, FakeEngine, sign_in, wait_for  # noqa: E402

from djai.lean.web.statements import sha256 as _sha, shown as _shown  # noqa: E402
SHOWN = _sha(_shown(24))
BASE = {"preset": "dj", "hours": "1", "name": "Ahmad Test", "email": "a@example.com"}
TICKS = {"rights": "1", "age": "1", "terms": "1", "residence": "1", "statements_sha256": SHOWN}
NOW = 1_800_000_000.0          # 2027-01-15T08:00:00Z


class Clock:
    t = NOW

    def __call__(self):
        return self.t


def make(tmp_path, **kw):
    engine, clock = FakeEngine(), Clock()
    app = web_app.create_app(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, **kw), engine, clock=clock)
    client = TestClient(app)
    sign_in(client, name="Ahmad Test", email="a@example.com")
    return client, app.state.manager, engine, clock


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
            "account_id": client.app.state.accounts.by_email("a@example.com")["id"], "service": "dj",
            "ip_hash": retention.ip_hash("testclient", mgr.data),
            "terms_version": statements.TERMS_VERSION,
            "statements": statements.shown(24),
            "statements_sha256": SHOWN,
            "location": {"ip_country": None, "source": "unverified", "residence_confirmed": True,
                         "service_area": "AE"},
            "files_sha256": [hashlib.sha256(d).hexdigest() for _, d in files],
        }
        assert rec["ip_hash"] not in client.get(f"/api/jobs/{jid}").text          # stored, never served


def test_evidence_survives_expiry_unchanged_and_the_audio_goes(tmp_path):
    client, mgr, _, clock = make(tmp_path)
    with client:
        jid = order(client).json()["id"]
        jd = mgr.job_dir(jid)
        before = (jd / retention.ATTESTATION_FILE).read_bytes()
        j = wait_for(client, jid, lambda j: j["status"] not in ("queued", "running"))
        assert j["status"] == "done" and j["songs_deleted_at"]          # set in the same step as "done"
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
    with client:
        r = order(client)
    assert r.status_code == 500 and "disk full" not in r.text          # a plain error, with the security headers
    assert mgr._jobs == {} and engine.separated == []


def test_page_ticks_start_unticked_and_render_the_recorded_wording(tmp_path):
    """B6: one source. The page holds no copy of the wording; it renders the ticks from /api/config and sends
    back the hash of what it rendered, which the evidence record keeps with the words."""
    client, _, _, _ = make(tmp_path)
    with client:
        page = CREATE_JS.read_text(encoding="utf-8")          # the page script's source
        cfg = client.get("/api/config").json()
    tick = re.search(r'<input type="checkbox" data-t="\$\{k\}">', page)          # the one template of all four ticks
    assert tick and "checked" not in tick.group(0)
    assert "['rights', 'age', 'residence', 'terms'].forEach((k) => fd.append(k, '1'))" in page
    for box in ("rights", "age", "terms", "residence"):
        assert statements.shown(24)[box]["en"] not in page          # rendered from config only
    assert "fd.append('statements_sha256', S.cfg.statements_sha256[S.preset])" in page
    assert cfg["statements"]["dj"] == statements.shown(24) and cfg["statements_sha256"]["dj"] == SHOWN
    assert "for the Full songs service" in cfg["statements"]["full"]["rights"]["en"]
    assert "for the DJ mix service" in cfg["statements"]["dj"]["rights"]["en"]
    assert "خدمة «أغانٍ كاملة»" in cfg["statements"]["full"]["rights"]["ar"]
    assert "2026-11-05" not in page


def test_order_with_the_hash_of_other_wording_is_refused(tmp_path):
    client, mgr, _, _ = make(tmp_path)
    with client:
        r = order(client, {**TICKS, "statements_sha256": "0" * 64})
        assert r.status_code == 409 and "reload" in r.json()["detail"]
        assert mgr._jobs == {} and list(mgr.jobs_dir.iterdir()) == []


@pytest.mark.parametrize("ticks", [{k: v for k, v in TICKS.items() if k != "residence"}, {**TICKS, "residence": ""}],
                         ids=["absent", "blank"])
def test_residence_tick_is_required(tmp_path, ticks):
    client, mgr, _, _ = make(tmp_path)
    with client:
        r = order(client, ticks)
        assert r.status_code == 400 and "United Arab Emirates" in r.json()["detail"] and mgr._jobs == {}


@pytest.mark.parametrize("country", ["GB", "US", "XX", "T1", "sa"])
def test_order_from_outside_the_uae_is_refused(tmp_path, country):
    client, mgr, _, _ = make(tmp_path, behind_cloudflare=True, trust_proxy=True)
    with client:
        r = client.post("/api/jobs", data={**BASE, **TICKS}, headers={"CF-IPCountry": country, "X-Forwarded-For": "173.245.48.10"},
                        files=[("files", (n, d, "audio/mpeg")) for n, d in THREE])
        assert r.status_code == 403 and "United Arab Emirates" in r.json()["detail"]
        assert mgr._jobs == {} and list(mgr.jobs_dir.iterdir()) == []


def test_order_from_the_uae_records_the_country(tmp_path):
    client, mgr, _, _ = make(tmp_path, behind_cloudflare=True, trust_proxy=True)
    with client:
        r = client.post("/api/jobs", data={**BASE, **TICKS}, headers={"CF-IPCountry": "AE", "X-Forwarded-For": "173.245.48.10"},
                        files=[("files", (n, d, "audio/mpeg")) for n, d in THREE])
        assert r.status_code == 201
        jid = r.json()["id"]
        rec = json.loads((mgr.job_dir(jid) / retention.ATTESTATION_FILE).read_text(encoding="utf-8"))
        assert rec["location"] == {"ip_country": "AE", "source": "cloudflare", "residence_confirmed": True,
                                   "service_area": "AE"}
        assert rec["statements"]["residence"]["en"] == statements.RESIDENCE_STATEMENT
        assert mgr._jobs[jid]["order"]["location"]["ip_country"] == "AE"


def test_every_statement_has_its_arabic_and_the_version_is_in_both():
    for key, both in statements.shown(24).items():
        assert both["en"] and any("؀" <= c <= "ۿ" for c in both["ar"]), key
    assert statements.TERMS_VERSION in statements.TERMS_STATEMENT_AR
    assert "Sonobolt" in statements.RIGHTS_STATEMENT_AR and "6.6" in statements.RIGHTS_STATEMENT_AR
    assert "9.1" in statements.RIGHTS_STATEMENT_AR and "24" in statements.delivery_statement_ar(24)
