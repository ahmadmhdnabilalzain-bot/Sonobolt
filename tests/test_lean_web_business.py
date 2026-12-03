"""Business rules of the web app (ledger DJAI-064, DJAI-067): pricing, the one service,
song-count estimates, rights acceptance, 24 h retention with cleanup, invoices
billed by the delivered mix length and the hidden "Clean mix" option. The audio engine is mocked (``FakeEngine`` from
test_lean_web.py); the clock is simulated."""
from __future__ import annotations

import json
import re
import types
from decimal import Decimal
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import invoices, pricing  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, sign_in, corrupt, song, detail, wait_for  # noqa: E402

H = 3600.0


class Clock:
    def __init__(self, t=1_800_000_000.0):          # 2027-01-15
        self.t = t

    def __call__(self):
        return self.t


class FailingEngine(FakeEngine):
    """FakeEngine whose renderer cannot make the mix: the job fails (nothing is owed)."""

    def render(self, songs, work, out):
        raise ValueError("the renderer cannot make this mix")


class LengthEngine(FakeEngine):
    """FakeEngine whose mix lasts exactly ``duration_s`` (to test billing by delivered length)."""

    def __init__(self, duration_s):
        super().__init__()
        self.duration_s = duration_s

    def render(self, songs, work, out):
        rep = super().render(songs, work, out)
        rep["duration_s"] = float(self.duration_s)
        last = [e for e in rep["events"] if e["event"] == "enter"][-1]          # the last track still leaves within 120 s
        rep["events"].append({"deck": last["deck"], "event": "exit_after_chorus2", "output_s": last["output_s"] + 118.0,
                              "overlap_start_s": last["output_s"] + 102.0})
        (out / "mix_report.json").write_text(json.dumps(rep))
        return rep


@pytest.fixture
def clean_on(monkeypatch):
    """Flip the DJAI-067 flag: the clean option (+US$10/h, DJ mix only) comes back."""
    monkeypatch.setattr(pricing, "CLEAN_AVAILABLE", True)


def make(tmp_path, engine=None, clock=None, **kw):
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, **kw)
    app = create_app(settings, engine or FakeEngine(), clock=clock or Clock())
    client = TestClient(app)
    sign_in(client, name="Ahmad Test", email="a@example.com")
    return client, app


from djai.lean.web.statements import sha256 as _sha, shown as _shown  # noqa: E402
SHOWN = _sha(_shown(24))
def order(client, files=THREE, **fields):
    if fields.get("name") or fields.get("email"):          # A1: whoever orders is the signed-in account
        sign_in(client, name=fields.pop("name", None) or "Ahmad Test", email=fields.pop("email", None) or "a@example.com")
    data = {"version": "explicit", "rights": "1", "age": "1", "terms": "1", "residence": "1", "statements_sha256": SHOWN, "name": "Ahmad Test", "email": "a@example.com",
            "request": ""}
    data.update({k: v for k, v in fields.items() if v is not None})
    for k in [k for k, v in fields.items() if v is None]:
        data.pop(k, None)
    return client.post("/api/jobs", data=data,
                       files=[("files", (n, d, "audio/mpeg")) for n, d in files])


# ---------------------------------------------------------------- pricing

def test_price_one_hour_dj_is_the_owners_99():          # 8 Nov 2026
    q = pricing.quote(1)
    assert q["total_amount"] == "99.00" and q["minutes"] == 60 and q["currency"] == "AED"
    assert [line["amount"] for line in q["lines"]] == ["99.00"]


def test_price_three_and_a_half_hours_clean_dj_is_416_50(clean_on):
    q = pricing.quote(3.5, clean=True)
    assert q["total_amount"] == "416.50"
    assert [(line["code"], line["amount"]) for line in q["lines"]] == [("mix_dj", "346.50"), ("clean", "70.00")]
    assert q["lines"][0]["unit_price"] == "99.00" and q["lines"][1]["unit_price"] == "20.00"
    assert q["length"] == "3 h 30 min"


def test_price_pro_rata_to_the_minute():
    assert pricing.quote(61 / 60)["total_amount"] == "100.65"        # 61 min × 99/60
    assert pricing.quote(0.5)["total_amount"] == "49.50"
    assert pricing.billed_minutes(3.999) == 240                         # nearest minute


def test_there_is_one_service_and_lengths_are_bounded():
    assert list(pricing.PRESETS) == ["dj"] and pricing.SERVICE["label"] == "DJ mix"
    with pytest.raises(pricing.PricingError):
        pricing.quote(9)                                           # > 8 h


def test_quote_endpoint_and_config(tmp_path):
    client, _ = make(tmp_path)
    with client:
        r = client.post("/api/quote", json={"song_seconds": [200.0] * 10}).json()
        assert r["estimate"]["length"] == "15 min" and r["quote"]["total_amount"] == "24.75"
        assert client.post("/api/quote", json={"song_seconds": "abc"}).status_code == 422
        c = client.get("/api/config").json()
        assert "presets" not in c and "preset" not in c         # one mix: nothing to choose (owner, 3 Dec 2026)
        assert c["pricing"]["mix_per_hour"] == "99.00"
        assert c["retention_hours"] == 24 and "only copy" in c["delivery_statement"] and "licen" in c["rights_statement"]


# ---------------------------------------------------------------- clean mix hidden (DJAI-067)

def test_clean_is_hidden_and_refused_while_flag_is_off(tmp_path):
    assert pricing.CLEAN_AVAILABLE is False
    with pytest.raises(pricing.PricingError, match="(?i)clean mixes are coming soon"):
        pricing.quote(1, clean=True)
    client, _ = make(tmp_path)
    with client:
        r = client.post("/api/quote", json={"song_seconds": [200.0] * 3, "clean": True})
        assert r.status_code == 400 and "clean mixes are coming soon" in r.json()["detail"].lower()
        r = order(client, clean="1")
        assert r.status_code == 400 and "clean mixes are coming soon" in r.json()["detail"].lower()
        assert list((tmp_path / "data" / "jobs").iterdir()) == []
        assert not (tmp_path / "data" / "invoices").exists()
        c = client.get("/api/config").json()
        assert c["clean_available"] is False and "clean_per_hour" not in c["pricing"]
        page = client.get("/create/").text                              # no question while the server hides the option
        assert 'name="clean"' not in page and "clean_available" not in page
        r = order(client, clean="")                                     # "no" is still fine
        assert r.status_code == 201, r.text
        assert detail(client, r.json()["id"])["clean"]["requested"] is False
        assert [line["code"] for line in r.json()["quote"]["lines"]] == ["mix_dj"]


def test_flipping_clean_flag_restores_pricing(tmp_path, clean_on):
    assert pricing.quote(3.5, clean=True)["total_amount"] == "416.50"
    client, _ = make(tmp_path, LengthEngine(4 * 60))
    with client:
        c = client.get("/api/config").json()
        assert c["clean_available"] is True and c["pricing"]["clean_per_hour"] == "20.00"
        r = client.post("/api/quote", json={"song_seconds": [200.0] * 50, "clean": True}).json()
        assert r["quote"]["total_amount"] == "142.80"          # 72 min: 118.80 + 24.00
        r = order(client, clean="1")
        assert r.status_code == 201, r.text
        jid = r.json()["id"]
        assert r.json()["invoice"]["total_amount"] == "9.92"                # quote: 5 min, 8.25 + 1.67
        wait_for(client, jid, lambda j: j["status"] == "done")
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["clean"] is True and inv["unit_prices"]["clean_per_hour"] == "20.00"
        assert [(line["code"], line["amount"]) for line in inv["lines"]] == [("mix_dj", "6.60"),
                                                                                 ("clean", "1.33")]
        assert inv["total_amount"] == "7.93" and inv["quoted_total"] == "9.92"   # 4 min delivered
        assert "clean processing is a later feature" in client.get(f"/api/jobs/{jid}/invoice.html").text
        assert detail(client, jid)["result"]["clean"] == "requested"


def test_name_and_email_come_from_the_account_not_the_form(tmp_path):
    client, app = make(tmp_path)
    with client:
        r = client.post("/api/jobs", data={"hours": "1", "version": "explicit", "rights": "1", "age": "1", "terms": "1",
                                           "residence": "1", "statements_sha256": SHOWN, "name": "Typed Name",
                                           "email": "typed@example.com"},
                        files=[("files", (n, d, "audio/mpeg")) for n, d in THREE])
        assert r.status_code == 201, r.text
        assert app.state.manager.invoices.get(r.json()["id"])["customer"] == {"name": "Ahmad Test",
                                                                              "email": "a@example.com"}


# ---------------------------------------------------------------- retention

def _done_job(client, clock, **fields):
    r = order(client, **fields)
    assert r.status_code == 201, r.text
    jid = r.json()["id"]
    manager = client.app.state.manager
    j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed") and manager.current is None)
    assert j["status"] == "done", j["error"]
    return jid, j


def test_download_valid_24_hours_then_410(tmp_path):
    clock = Clock()
    client, _ = make(tmp_path, clock=clock)
    with client:
        jid, j = _done_job(client, clock)
        assert j["expires_at"] == pytest.approx(clock.t + 24 * H)
        assert j["expired"] is False and j["retention_hours"] == 24
        url = j["result"]["download_url"]
        clock.t += 24 * H - 60
        assert client.get(url).status_code == 200
        clock.t += 60
        r = client.get(url)
        assert r.status_code == 410
        assert "24 hours" in r.json()["detail"] and "invoice is kept" in r.json()["detail"]
        page = client.get(url + "?download=1", headers={"Accept": "text/html"})
        assert page.status_code == 410 and "no longer available" in page.text and "invoice.html" in page.text
        assert detail(client, jid)["expired"] is True


def test_cleanup_deletes_audio_but_keeps_invoice_and_job(tmp_path):
    clock = Clock()
    client, app = make(tmp_path, clock=clock)
    mgr = app.state.manager
    data = tmp_path / "data"
    with client:
        jid, j = _done_job(client, clock)
        jd = data / "jobs" / jid
        assert (jd / "out" / "mix.mp3").is_file() and not (jd / "uploads").exists()
        clock.t += 23 * H
        assert mgr.cleanup_expired() == []                                # not yet
        clock.t += 1 * H
        assert mgr.cleanup_expired() == [jid]
        assert not (jd / "uploads").exists() and not (jd / "songs").exists() and not (jd / "work").exists()
        assert not list(jd.rglob("*.mp3")) and not list(jd.rglob("*.wav"))
        assert (jd / "job.json").is_file() and (jd / "out" / "set_plan.json").is_file()
        st = detail(client, jid)
        assert st["audio_deleted"] and st["expired"] and "result" not in st and "log" not in st
        assert any("audio deleted" in line for line in mgr._jobs[jid]["log"])
        assert client.get(f"/api/jobs/{jid}/mix.mp3").status_code == 410
        inv = client.get(f"/api/jobs/{jid}/invoice")
        assert inv.status_code == 200 and inv.json()["job_id"] == jid
        assert client.get(f"/api/jobs/{jid}/invoice.html").status_code == 200
        assert mgr.cleanup_expired() == []                                # idempotent


def test_failed_job_uploads_go_at_once_and_invoice_is_voided(tmp_path):
    clock = Clock()
    client, app = make(tmp_path, FailingEngine(), clock=clock)
    with client:
        r = order(client)          # the renderer fails: the job fails
        jid = r.json()["id"]
        j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed") and app.state.manager.current is None)
        assert j["status"] == "failed" and "Rendering failed" in j["error"]
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["status"] == "void" and "nothing is owed" in inv["status_note"]
        assert not (tmp_path / "data" / "jobs" / jid / "uploads").exists()
        clock.t += 24 * H
        assert app.state.manager.cleanup_expired() == [jid]
        assert client.get(f"/api/jobs/{jid}/invoice").status_code == 200


def test_restart_keeps_expiry_and_cleanup_runs_on_start(tmp_path):
    clock = Clock()
    client, _ = make(tmp_path, clock=clock)
    with client:
        jid, j = _done_job(client, clock)
    clock.t += 49 * H
    client2, app2 = make(tmp_path, clock=clock)
    with client2:
        assert client2.get(f"/api/jobs/{jid}/mix.mp3").status_code == 410
        assert app2.state.manager.cleanup_expired() == [jid]


# ---------------------------------------------------------------- invoices

def test_invoice_content(tmp_path):
    clock = Clock()
    client, app = make(tmp_path, clock=clock)                # FakeEngine mix: 386 s ≈ 6 min; 3 songs are quoted 5
    mgr = app.state.manager
    with client:
        r = order(client, name="<b>Ahmad</b> & Co", email="ahmad@example.ae")
        assert r.status_code == 201, r.text
        jid = r.json()["id"]
        assert r.json()["invoice"]["total_amount"] == "8.25" and r.json()["invoice"]["billing"] == "quoted"
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["number"] == "DJAI-2027-000001"
        assert inv["issued_at"] == clock.t and inv["issued_at_iso"] == "2027-01-15T08:00:00Z"
        assert "customer" not in inv
        assert mgr.invoices.get(jid)["customer"] == {"name": "<b>Ahmad</b> & Co", "email": "ahmad@example.ae"}
        assert inv["requested"] == {"hours": 0.0833, "minutes": 5, "length": "5 min"}
        assert (inv["preset"], inv["preset_label"], inv["clean"]) == ("dj", "DJ mix", False)
        assert inv["unit_prices"] == {"mix_per_hour": "99.00"}
        assert inv["status"] == "unpaid" and inv["status_note"] == "unpaid (payment integration pending)"
        wait_for(client, jid, lambda j: j["status"] == "done")
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["billing"] == "final" and inv["delivered"]["minutes"] == 6
        assert inv["requested"]["length"] == "5 min" and inv["delivered"]["length"] == "6 min"
        assert inv["minutes"] == 5 and inv["quoted_total"] == "8.25"          # 6 min delivered, billed at the 5 min quote
        assert sum(Decimal(line["amount"]) for line in inv["lines"]) == Decimal(inv["total_amount"])
        assert inv["total_amount"] == "8.25" and inv["currency"] == "AED" and inv["job_id"] == jid
        assert inv["status"] == "unpaid" and inv["status_note"] == "unpaid (payment integration pending)"
        assert not any("vat" in line["code"].lower() or "vat" in line["description"].lower()
                       for line in inv["lines"])
        page = client.get(f"/api/jobs/{jid}/invoice.html")
        assert page.status_code == 200 and "text/html" in page.headers["content-type"]
        t = page.text
        assert "DJAI-2027-000001" in t and "AED 8.25" in t
        assert "Requested length" in t and "5 min" in t and "Delivered length" in t and "6 min" in t
        assert "VAT" not in t and "Clean mix" not in t
        assert "Ahmad" not in t and "ahmad@example.ae" not in t                          # a bearer link
        named = invoices.render_html(mgr.invoices.get(jid))
        assert "&lt;b&gt;Ahmad&lt;/b&gt; &amp; Co" in named and "<b>Ahmad</b>" not in named  # escaped
        assert jid in t and "payment integration pending" in t
        job = detail(client, jid)
        assert job["clean"]["status"] == "not requested" and job["invoice"]["number"] == "DJAI-2027-000001"
        assert job["invoice"]["total_amount"] == "8.25" and job["invoice"]["delivered_length"] == "6 min"
        assert any("finalized for 6 min delivered" in line for line in job["log"])
        # numbers are sequential
        r2 = order(client)
        assert client.get(f"/api/jobs/{r2.json()['id']}/invoice").json()["number"] == "DJAI-2027-000002"
        assert client.get("/api/jobs/" + "0" * 32 + "/invoice").status_code == 404


def test_bill_delivered_pro_rata_and_capped_at_quote():
    q = pricing.quote(2)
    assert q["total_amount"] == "198.00"
    b = pricing.bill_delivered(q, (60 + 47) * 60)                      # 1 h 47 min delivered
    assert b["total_amount"] == "176.55" and b["billed_minutes"] == 107 and not b["capped"]
    assert b["delivered_length"] == "1 h 47 min" and b["quoted_total"] == "198.00"
    assert pricing.bill_delivered(q, 107 * 60 + 29)["billed_minutes"] == 107      # nearest minute
    assert pricing.bill_delivered(q, 107 * 60 + 30)["billed_minutes"] == 108
    long = pricing.bill_delivered(q, 3 * 3600)                         # longer than ordered
    assert long["total_amount"] == "198.00" and long["capped"] and long["billed_minutes"] == 120
    assert long["delivered_minutes"] == 180
    for secs in range(0, 4 * 3600, 37):                                # never more than the quote
        assert Decimal(pricing.bill_delivered(q, secs)["total_amount"]) <= Decimal(q["total_amount"])


@pytest.mark.parametrize("delivered_s,total,capped,billed", [
    (4 * 60, "6.60", False, "4 min"),
    (9 * 60, "8.25", True, "5 min"),
])
def test_invoice_billed_for_delivered_length(tmp_path, delivered_s, total, capped, billed):
    client, _ = make(tmp_path, LengthEngine(delivered_s))
    with client:
        r = order(client)          # three songs: estimated 5 min, quoted (the most to pay) up to 6
        assert r.status_code == 201, r.text
        jid = r.json()["id"]
        assert r.json()["quote"]["total_amount"] == "8.25" and r.json()["invoice"]["total_amount"] == "8.25"
        j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done", j["error"]
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["total_amount"] == total and inv["quoted_total"] == "8.25"
        assert inv["requested"]["length"] == "5 min" and inv["length"] == billed
        assert inv["delivered"]["duration_s"] == delivered_s and inv["capped_at_quote"] is capped
        assert inv["status"] == "unpaid" and inv["status_note"] == "unpaid (payment integration pending)"
        assert [e["event"] for e in inv["history"]] == ["issued", "finalized"]
        assert j["invoice"]["total_amount"] == total and j["invoice"]["billing"] == "final"
        t = client.get(f"/api/jobs/{jid}/invoice.html").text
        assert f"AED {total}" in t and "Quoted for the requested length: AED 8.25" in t
    client2, app2 = make(tmp_path, LengthEngine(60))                   # restart: finalized once only
    with client2:
        again = app2.state.manager.invoices.finalize(jid, 60)
        assert again["total_amount"] == total and len(again["history"]) == 2


def test_void_invoice_is_not_finalized(tmp_path):
    client, app = make(tmp_path, FailingEngine())
    with client:
        r = order(client)          # the renderer fails: the job fails
        jid = r.json()["id"]
        j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "failed" and "Rendering failed" in j["error"]
        inv = app.state.manager.invoices.finalize(jid, 3600)
        assert inv["status"] == "void" and inv["delivered"] is None and inv["total_amount"] == "8.25"          # 5 min
        assert "nothing is owed" in inv["status_note"]
        assert "none — the mix could not be made" in client.get(f"/api/jobs/{jid}/invoice.html").text
