"""Business rules of the web app (ledger DJAI-064, DJAI-067): pricing, presets,
song-count estimates, rights acceptance, 24 h retention with cleanup, invoices
billed by the delivered mix length, the hidden "Clean mix" option, and the
"Full songs" deck adapter. The audio engine is mocked (``FakeEngine`` from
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
from djai.lean.web.fullsongs import full_song_deck, song_end_cut_bar
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine, sign_in, corrupt, song, detail, wait_for  # noqa: E402

H = 3600.0


class Clock:
    def __init__(self, t=1_800_000_000.0):          # 2027-01-15
        self.t = t

    def __call__(self):
        return self.t


class FullEngine(FakeEngine):
    def __init__(self):
        super().__init__()
        self.full_rendered = []

    def render_full_songs(self, songs, work, out):
        self.full_rendered.append([p.stem for p in songs])
        return self.render(songs, work, out)


class LengthEngine(FakeEngine):
    """FakeEngine whose mix lasts exactly ``duration_s`` (to test billing by delivered length)."""

    def __init__(self, duration_s):
        super().__init__()
        self.duration_s = duration_s

    def render(self, songs, work, out):
        rep = super().render(songs, work, out)
        rep["duration_s"] = float(self.duration_s)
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
    data = {"preset": "dj", "hours": "1", "rights": "1", "age": "1", "terms": "1", "residence": "1", "statements_sha256": SHOWN, "name": "Ahmad Test", "email": "a@example.com",
            "request": ""}
    data.update({k: v for k, v in fields.items() if v is not None})
    if "statements_sha256" not in fields and data["preset"] in ("dj", "full"):          # the tick names the Service
        data["statements_sha256"] = _sha(_shown(24, "AE", data["preset"]))
    for k in [k for k, v in fields.items() if v is None]:
        data.pop(k, None)
    return client.post("/api/jobs", data=data,
                       files=[("files", (n, d, "audio/mpeg")) for n, d in files])


# ---------------------------------------------------------------- pricing

def test_price_one_hour_dj_is_the_owners_99():          # 8 Nov 2026
    q = pricing.quote("dj", 1)
    assert q["total_amount"] == "99.00" and q["minutes"] == 60 and q["currency"] == "AED"
    assert [line["amount"] for line in q["lines"]] == ["99.00"]


def test_price_three_and_a_half_hours_clean_dj_is_416_50(clean_on):
    q = pricing.quote("dj", 3.5, clean=True)
    assert q["total_amount"] == "416.50"
    assert [(line["code"], line["amount"]) for line in q["lines"]] == [("mix_dj", "346.50"), ("clean", "70.00")]
    assert q["lines"][0]["unit_price"] == "99.00" and q["lines"][1]["unit_price"] == "20.00"
    assert q["length"] == "3 h 30 min"


def test_price_pro_rata_to_the_minute():
    assert pricing.quote("dj", 61 / 60)["total_amount"] == "100.65"        # 61 min × 99/60
    assert pricing.quote("dj", 0.5)["total_amount"] == "49.50"
    assert pricing.quote("full", 4)["total_amount"] == "396.00"
    assert pricing.billed_minutes(3.999) == 240                         # nearest minute


def test_full_songs_has_no_clean_option(clean_on):
    assert pricing.PRESETS["full"]["clean_allowed"] is False
    with pytest.raises(pricing.PricingError, match="only offered for the DJ mix"):
        pricing.quote("full", 2, clean=True)
    with pytest.raises(pricing.PricingError):
        pricing.quote("radio", 1)
    with pytest.raises(pricing.PricingError):
        pricing.quote("dj", 9)                                           # > 8 h


def test_quote_endpoint_and_config(tmp_path):
    client, _ = make(tmp_path, max_minutes=480)          # a host measured to render 8 hours
    with client:
        r = client.post("/api/quote", json={"preset": "dj", "hours": 3.5, "uploaded": 10}).json()
        assert r["quote"]["total_amount"] == "346.50"
        assert "upload ≈86 more songs" in r["estimate"]["message"]
        assert client.post("/api/quote", json={"preset": "dj", "hours": "abc"}).status_code == 400
        c = client.get("/api/config").json()
        assert [p["id"] for p in c["presets"]] == ["dj", "full"]
        assert c["pricing"]["mix_per_hour"] == "99.00"
        assert c["retention_hours"] == 24 and "only copy" in c["delivery_statement"] and "licen" in c["rights_statement"]


# ---------------------------------------------------------------- clean mix hidden (DJAI-067)

def test_clean_is_hidden_and_refused_while_flag_is_off(tmp_path):
    assert pricing.CLEAN_AVAILABLE is False
    with pytest.raises(pricing.PricingError, match="(?i)clean mixes are coming soon"):
        pricing.quote("dj", 1, clean=True)
    client, _ = make(tmp_path)
    with client:
        for preset in ("dj", "full"):
            r = client.post("/api/quote", json={"preset": preset, "hours": 2, "clean": True})
            assert r.status_code == 400 and "clean mixes are coming soon" in r.json()["detail"].lower()
            r = order(client, preset=preset, clean="1")
            assert r.status_code == 400 and "clean mixes are coming soon" in r.json()["detail"].lower()
        assert list((tmp_path / "data" / "jobs").iterdir()) == []
        assert not (tmp_path / "data" / "invoices").exists()
        c = client.get("/api/config").json()
        assert c["clean_available"] is False and "clean_per_hour" not in c["pricing"]
        assert all(p["clean_allowed"] is False for p in c["presets"])
        page = client.get("/").text                                     # question hidden by default
        assert re.search(r'id="cleanBox" class="hidden"', page) and "clean_available" in page
        r = order(client, clean="")                                     # "no" is still fine
        assert r.status_code == 201, r.text
        assert detail(client, r.json()["id"])["clean"]["requested"] is False
        assert [line["code"] for line in r.json()["quote"]["lines"]] == ["mix_dj"]


def test_flipping_clean_flag_restores_pricing(tmp_path, clean_on):
    assert pricing.quote("dj", 3.5, clean=True)["total_amount"] == "416.50"
    client, _ = make(tmp_path, LengthEngine(90 * 60), max_minutes=480)
    with client:
        c = client.get("/api/config").json()
        assert c["clean_available"] is True and c["pricing"]["clean_per_hour"] == "20.00"
        assert [p["clean_allowed"] for p in c["presets"]] == [True, False]
        r = client.post("/api/quote", json={"preset": "dj", "hours": 3.5, "clean": True}).json()
        assert r["quote"]["total_amount"] == "416.50"
        assert client.post("/api/quote", json={"preset": "full", "hours": 2, "clean": True}).status_code == 400
        r = order(client, hours="2", clean="1")
        assert r.status_code == 201, r.text
        jid = r.json()["id"]
        assert r.json()["invoice"]["total_amount"] == "238.00"                # quote: 198 + 40
        wait_for(client, jid, lambda j: j["status"] == "done")
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["clean"] is True and inv["unit_prices"]["clean_per_hour"] == "20.00"
        assert [(line["code"], line["amount"]) for line in inv["lines"]] == [("mix_dj", "148.50"),
                                                                                 ("clean", "30.00")]
        assert inv["total_amount"] == "178.50" and inv["quoted_total"] == "238.00"   # 1 h 30 min delivered
        assert "clean processing is a later feature" in client.get(f"/api/jobs/{jid}/invoice.html").text
        assert detail(client, jid)["result"]["clean"] == "requested"


def test_order_with_clean_full_songs_is_refused(tmp_path, clean_on):
    client, _ = make(tmp_path)
    with client:
        r = order(client, preset="full", clean="1")
        assert r.status_code == 400 and "only offered for the DJ mix" in r.json()["detail"]
        assert order(client, preset="karaoke").status_code == 400
        assert order(client, hours="", minutes=None).status_code == 400        # no length at all
        assert list((tmp_path / "data" / "jobs").iterdir()) == []


# ---------------------------------------------------------------- song-count estimates

def test_estimate_dj_before_analysis_uses_2_2_minutes_per_song():
    e = pricing.estimate_songs("dj", 180, 10)
    assert e["needed"] == 82 and e["more"] == 72 and not e["enough"]
    assert "upload ≈72 more songs" in e["message"] and "2.2 min" in e["message"]
    ok = pricing.estimate_songs("dj", 60, 30)
    assert ok["enough"] and ok["more"] == 0 and "enough" in ok["message"]


def test_estimate_full_songs_uses_durations():
    e = pricing.estimate_songs("full", 60, 3, [4.0, 4.0, 4.0])
    assert e["covered_minutes"] == 12 and e["more"] == 12 and "upload ≈12 more songs" in e["message"]
    assert pricing.estimate_songs("full", 60, 3)["per_song_minutes"] == 3.5            # no durations yet
    assert pricing.estimate_songs("full", 10, 3, [4.0, 4.0, 4.0])["enough"]


def test_order_reports_estimate_and_job_reports_shortfall_after_analysis(tmp_path):
    client, _ = make(tmp_path)
    with client:
        r = order(client, hours="1")
        assert r.status_code == 201, r.text
        assert "upload ≈25 more songs" in r.json()["estimate"]["message"]          # 60/2.2 → 28 needed, 3 given
        jid = r.json()["id"]
        j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done", j["error"]
        est = j["estimate_after_analysis"]                       # FakeEngine: 3.0 played min per song
        assert est["covered_minutes"] == 9.0 and est["more"] == 17
        assert "Upload ≈" in j["result"]["note"] and "more songs" in j["result"]["note"]


# ---------------------------------------------------------------- rights, customer

def test_rights_checkbox_is_required_and_acceptance_is_stored(tmp_path):
    client, _ = make(tmp_path)
    with client:
        for bad in (None, "", "0", "false"):
            r = order(client, rights=bad)
            assert r.status_code == 400 and "own these songs" in r.json()["detail"]
        assert list((tmp_path / "data" / "jobs").iterdir()) == []
        r = order(client, rights="on")
        assert r.status_code == 201
        jid = r.json()["id"]
        rights = detail(client, jid)["order"]["rights"]
        assert rights["accepted"] is True and rights["accepted_at"] == 1_800_000_000.0
        assert "ip_hash" not in rights                              # never served
        stored = json.loads((tmp_path / "data" / "jobs" / jid / "job.json").read_text())["order"]["rights"]
        assert re.fullmatch(r"[0-9a-f]{64}", stored["ip_hash"])
        assert "testclient" not in json.dumps(stored)               # the raw address is not kept
        assert stored["statement_version"] and "licen" in stored["statement"]


def test_name_and_email_come_from_the_account_not_the_form(tmp_path):
    client, app = make(tmp_path)
    with client:
        r = client.post("/api/jobs", data={"preset": "dj", "hours": "1", "rights": "1", "age": "1", "terms": "1",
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
    client, app = make(tmp_path, clock=clock)
    with client:
        r = order(client, files=[("a.mp3", corrupt("x")), ("b.mp3", corrupt("y"))])
        jid = r.json()["id"]
        j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed") and app.state.manager.current is None)
        assert j["status"] == "failed" and "usable songs" in j["error"]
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
    client, app = make(tmp_path, clock=clock, max_minutes=480)   # FakeEngine mix: 448 s ≈ 7 min
    mgr = app.state.manager
    with client:
        r = order(client, hours="3.5", name="<b>Ahmad</b> & Co", email="ahmad@example.ae")
        assert r.status_code == 201, r.text
        jid = r.json()["id"]
        assert r.json()["invoice"]["total_amount"] == "346.50" and r.json()["invoice"]["billing"] == "quoted"
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["number"] == "DJAI-2027-000001"
        assert inv["issued_at"] == clock.t and inv["issued_at_iso"] == "2027-01-15T08:00:00Z"
        assert "customer" not in inv
        assert mgr.invoices.get(jid)["customer"] == {"name": "<b>Ahmad</b> & Co", "email": "ahmad@example.ae"}
        assert inv["requested"] == {"hours": 3.5, "minutes": 210, "length": "3 h 30 min"}
        assert (inv["preset"], inv["preset_label"], inv["clean"]) == ("dj", "DJ mix", False)
        assert inv["unit_prices"] == {"mix_per_hour": "99.00"}
        assert inv["status"] == "unpaid" and inv["status_note"] == "unpaid (payment integration pending)"
        wait_for(client, jid, lambda j: j["status"] == "done")
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["billing"] == "final" and inv["delivered"]["minutes"] == 7
        assert inv["requested"]["length"] == "3 h 30 min" and inv["delivered"]["length"] == "7 min"
        assert inv["minutes"] == 7 and inv["quoted_total"] == "346.50"
        assert sum(Decimal(line["amount"]) for line in inv["lines"]) == Decimal(inv["total_amount"])
        assert inv["total_amount"] == "11.55" and inv["currency"] == "AED" and inv["job_id"] == jid
        assert inv["status"] == "unpaid" and inv["status_note"] == "unpaid (payment integration pending)"
        assert not any("vat" in line["code"].lower() or "vat" in line["description"].lower()
                       for line in inv["lines"])
        page = client.get(f"/api/jobs/{jid}/invoice.html")
        assert page.status_code == 200 and "text/html" in page.headers["content-type"]
        t = page.text
        assert "DJAI-2027-000001" in t and "AED 11.55" in t and "AED 346.50" in t
        assert "Requested length" in t and "3 h 30 min" in t and "Delivered length" in t and "7 min" in t
        assert "VAT" not in t and "Clean mix" not in t
        assert "Ahmad" not in t and "ahmad@example.ae" not in t                          # a bearer link
        named = invoices.render_html(mgr.invoices.get(jid))
        assert "&lt;b&gt;Ahmad&lt;/b&gt; &amp; Co" in named and "<b>Ahmad</b>" not in named  # escaped
        assert jid in t and "payment integration pending" in t
        job = detail(client, jid)
        assert job["clean"]["status"] == "not requested" and job["invoice"]["number"] == "DJAI-2027-000001"
        assert job["invoice"]["total_amount"] == "11.55" and job["invoice"]["delivered_length"] == "7 min"
        assert any("finalized for 7 min delivered" in line for line in job["log"])
        # numbers are sequential
        r2 = order(client, preset="full", hours="2")
        assert client.get(f"/api/jobs/{r2.json()['id']}/invoice").json()["number"] == "DJAI-2027-000002"
        assert client.get("/api/jobs/" + "0" * 32 + "/invoice").status_code == 404


def test_bill_delivered_pro_rata_and_capped_at_quote():
    q = pricing.quote("dj", 2)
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
    ((60 + 47) * 60, "176.55", False, "1 h 47 min"),
    (2 * 3600 + 25 * 60, "198.00", True, "2 h"),
])
def test_invoice_billed_for_delivered_length(tmp_path, delivered_s, total, capped, billed):
    client, _ = make(tmp_path, LengthEngine(delivered_s))
    with client:
        r = order(client, hours="2")
        assert r.status_code == 201, r.text
        jid = r.json()["id"]
        assert r.json()["quote"]["total_amount"] == "198.00" and r.json()["invoice"]["total_amount"] == "198.00"
        j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done", j["error"]
        inv = client.get(f"/api/jobs/{jid}/invoice").json()
        assert inv["total_amount"] == total and inv["quoted_total"] == "198.00"
        assert inv["requested"]["length"] == "2 h" and inv["length"] == billed
        assert inv["delivered"]["duration_s"] == delivered_s and inv["capped_at_quote"] is capped
        assert inv["status"] == "unpaid" and inv["status_note"] == "unpaid (payment integration pending)"
        assert [e["event"] for e in inv["history"]] == ["issued", "finalized"]
        assert j["invoice"]["total_amount"] == total and j["invoice"]["billing"] == "final"
        t = client.get(f"/api/jobs/{jid}/invoice.html").text
        assert f"AED {total}" in t and "Quoted for the requested length: AED 198.00" in t
    client2, app2 = make(tmp_path, LengthEngine(60))                   # restart: finalized once only
    with client2:
        again = app2.state.manager.invoices.finalize(jid, 60)
        assert again["total_amount"] == total and len(again["history"]) == 2


def test_void_invoice_is_not_finalized(tmp_path):
    client, app = make(tmp_path)
    with client:
        r = order(client, files=[("a.mp3", corrupt("x")), ("b.mp3", corrupt("y"))], hours="2")
        jid = r.json()["id"]
        j = wait_for(client, jid, lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "failed" and "usable songs" in j["error"]
        inv = app.state.manager.invoices.finalize(jid, 3600)
        assert inv["status"] == "void" and inv["delivered"] is None and inv["total_amount"] == "198.00"
        assert "nothing is owed" in inv["status_note"]
        assert "none — the mix could not be made" in client.get(f"/api/jobs/{jid}/invoice.html").text


# ---------------------------------------------------------------- Full songs preset

def test_full_songs_job_uses_full_renderer_and_accepts_songs_without_chorus(tmp_path):
    eng = FullEngine()
    client, _ = make(tmp_path, eng)
    files = THREE + [("No Chorus.mp3", song(121, dur=240, chorus=0, tag="nc"))]
    with client:
        r = order(client, files=files, preset="full", hours="0.25", song_minutes="3.33,3.33,3.33,4")
        assert r.status_code == 201, r.text
        assert r.json()["quote"]["total_amount"] == "24.75"
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "done", j["error"]
        assert eng.full_rendered and not [x for x in eng.rendered if x not in eng.full_rendered]
        assert "No Chorus" in {t["title"] for t in j["result"]["tracklist"]}
        assert j["result"]["preset"] == "full" and j["preset_label"] == "Full songs"


def test_full_songs_without_adapter_fails_with_clear_message(tmp_path):
    client, _ = make(tmp_path, FakeEngine())             # no render_full_songs
    with client:
        r = order(client, preset="full")
        j = wait_for(client, r.json()["id"], lambda j: j["status"] in ("done", "failed"))
        assert j["status"] == "failed" and "Full songs preset is not available" in j["error"]


def _fake_cli(n_source_bars=60, bar=100, silent_tail=0):
    """Stand-in for djai.lean.cli: build_deck builds a Deck the way cli.build_deck does
    for ``last=True`` (8 intro bars + every source bar from the cue + partial end)."""
    from djai.lean.mix import Deck
    calls = {}

    def analyze(path, work, mvsep_dir=None):
        return {"first_vocal_bar": 12, "chorus": {"occurrences": []}, "grid": {"bpm": 120.0}}

    def prepare_track(mix, stems, grid, cue, rate, donor_phase_bar=0):
        return {"mix": mix}, {"cue_bar_source": cue, "bed": None}

    def build_deck(path, work, *, last, rate=48000, save_prepared=None, outro=True, style="chorus",
                   overrides=None):
        calls["build"] = {"last": last, "outro": outro}
        rec = cli.analyze(path, work)
        cue = rec["first_vocal_bar"]
        calls["cue"] = cue
        _, tl = cli.prepare_track(None, None, None, cue, rate, donor_phase_bar=cue)
        n_bars = 8 + n_source_bars - cue
        mix = np.full((n_bars * bar + bar // 3, 2), 0.3, np.float32)        # partial last bar
        if silent_tail:
            mix[(n_bars - silent_tail) * bar:] = 0.0
        bars = [i * bar for i in range(n_bars + 1)] + [len(mix)]
        # sung from start to end: no clean own intro/outro, so the generated ones are used
        d = Deck(name=Path(path).stem, mix=mix, vocals=mix.copy(), bar_frames=bars, bpm=120.0,
                 beats_per_bar=4, info={"choruses": []})
        return d, rec

    def add_outro(deck, tl, end_src, rate):
        cut_bar = 8 + end_src - tl["cue_bar_source"]
        calls["outro"] = (end_src, cut_bar)
        b = deck.bar_frames
        deck.bar_frames = b[:cut_bar + 1] + [b[cut_bar] + bar * k for k in range(1, 9)]
        deck.exit_bar = cut_bar + 8
    cli = types.SimpleNamespace(analyze=analyze, prepare_track=prepare_track, build_deck=build_deck,
                                SAMPLE_RATE=48000)
    return cli, add_outro, calls


def test_full_song_deck_keeps_whole_song_and_adds_outro_at_its_end():
    from djai.lean.mix import plan
    cli, add_outro, calls = _fake_cli()
    orig = (cli.analyze, cli.prepare_track)
    d, rec = full_song_deck(Path("01.mp3"), Path("w"), last=False, cli_mod=cli, build_deck=cli.build_deck,
                            add_outro=add_outro, rate=48000)
    assert (cli.analyze, cli.prepare_track) == orig                     # patches restored
    assert calls["build"] == {"last": True, "outro": False}            # whole song kept
    assert calls["cue"] == 0 and rec["first_vocal_bar_original"] == 12  # song's own intro is played
    end_src, cut_bar = calls["outro"]
    assert cut_bar == 8 + 60 and end_src == 60                          # last complete source bar
    assert d.exit_bar == cut_bar + 8 and d.info["tempo_hold_bar"] == cut_bar
    assert d.info["exit"]["policy"] == "full_song_outro"
    last, _ = full_song_deck(Path("02.mp3"), Path("w"), last=True, cli_mod=cli, build_deck=cli.build_deck,
                             add_outro=add_outro, rate=48000)
    assert last.exit_bar is None and last.info["exit"]["policy"] == "full_song_to_end"
    last.bpm = 124.0
    p = plan([d, last], overlap=8)                                     # the engine's planner accepts it
    assert p["spans"][0] == (0, cut_bar + 8)
    assert p["starts"][1] == cut_bar                                   # next intro under the outro
    tempo = p["tempo"]
    assert np.all(tempo[:cut_bar - 16] == 120.0)                       # song body at its own tempo
    assert np.all(tempo[cut_bar:cut_bar + 8] == 122.0)                 # meet tempo only across the outro


def test_song_end_cut_bar_drops_trailing_silence():
    bar = 100
    mix = np.full((40 * bar + 30, 2), 0.3, np.float32)
    mix[36 * bar:] = 0.0                                                # 4 silent bars at the end
    bars = [i * bar for i in range(41)] + [len(mix)]
    assert song_end_cut_bar(bars, mix) == 36
    loud = np.full((40 * bar, 2), 0.3, np.float32)
    assert song_end_cut_bar([i * bar for i in range(41)], loud) == 40
