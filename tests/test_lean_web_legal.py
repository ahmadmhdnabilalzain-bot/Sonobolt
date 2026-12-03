"""The legal launch fixes in the web app (docs/legal/CODE-CHANGES.md B1-B12 app half, C items). Engine mocked."""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean import lyrics_ref  # noqa: E402
from djai.lean.web import compliance, invoices, mail, retention  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import ORDER, THREE, FakeEngine, wait_for  # noqa: E402


@pytest.fixture(autouse=True)
def _many_orders_from_one_account(monkeypatch):
    """These tests place many orders from one account to test addresses and countries; the per-account caps are
    tested in test_lean_web_accounts.py."""
    from djai.lean.web.routes import orders as orders_route
    monkeypatch.setattr(orders_route, "ACCOUNT_ACTIVE_JOBS", 1000)
    monkeypatch.setattr(orders_route, "ACCOUNT_DAILY_ORDERS", 1000)
from test_lean_web_flow import ADMIN, Clock, emails, finished, link_path, make, order  # noqa: E402

STATIC = Path(__file__).resolve().parents[1] / "src" / "djai" / "lean" / "web" / "static" / "site"          # the site's own pages, built from site-v3


def wait_until(pred, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.02)
    return False


# ---------------------------------------------------------------- B2 invoice

def test_invoice_names_the_seller_in_both_languages_without_tax(tmp_path):
    with make(tmp_path) as client:
        jid, job = finished(client)
        assert job["status"] == "done"
        page = client.get(f"/api/jobs/{jid}/invoice.html").text
        inv = client.app.state.manager.invoices.get(jid)
    for words in ("Quotesdone Technologies (كوتس دن للتكنولوجيا)", "Sonobolt, a service of Quotesdone Technologies",
                  "Sole Establishment", "مؤسسة فردية", "E Trader (Professional) licence no. 1633275 (Dubai DET)",
                  "register no. 2883503", "رخصة تاجر (مهنية) رقم 1633275",
                  "Botanica, Jumeirah Village Circle (JVC), Dubai, United Arab Emirates", "قرية جميرا الدائرية",
                  "+971 56 791 8605", "support@sonobolt.com",
                  "Invoice", "فاتورة", "AED", "Date delivered", "تاريخ التسليم", "Date of issue"):
        assert words in page, words
    assert "Tax Invoice" not in page and "VAT" not in page and "US$" not in page and "DJAI Mix" not in page
    assert inv["delivered_at"] == inv["finalized_at"] and inv["seller"] == invoices.SELLER
    assert inv["seller_details"]["licence"].startswith("E Trader")


def _letterhead_states(tmp_path):
    """One invoice per state the page shows: quoted unpaid, quoted held on the card, final paid, final capped with
    the customer named (the admin view), void, and a clean request."""
    from djai.lean.web import pricing
    store = invoices.InvoiceStore(tmp_path / "inv", clock=lambda: 1794300000.0)
    customer = {"name": "Layla Haddad", "email": "layla@example.ae"}

    def new(jid, preset="dj", clean=False):
        store.create(jid, customer=customer, quote={**pricing.quote(preset, 2), "clean": clean})
        return jid

    held = new("b" * 32)
    store.set_payment(held, {"status": "authorized", "session": "cs_1", "intent": "pi_1"})
    paid = new("c" * 32)
    store.finalize(paid, 107 * 60)
    store.delivered(paid, 1794303600.0)
    store.set_payment(paid, {"status": "captured", "intent": "pi_2", "captured_amount": "176.55"})
    capped = new("d" * 32)
    store.finalize(capped, 3 * 3600)
    void = new("e" * 32, preset="full")
    store.void(void, "the mix could not be made")
    states = {name: {k: v for k, v in store.get(jid).items() if k != "customer"}
              for name, jid in (("quoted", new("a" * 32)), ("held", held), ("paid", paid), ("void", void),
                                ("clean", new("f" * 32, clean=True)))}
    states["named"] = store.get(capped)
    return states


def test_invoice_is_a_sonobolt_letterhead_in_every_state(tmp_path):
    """Owner, 10 Nov 2026: the customer's invoice is a Sonobolt document (logo, letterhead, formal footer), not a
    QuotesDone one; the seller is still named (Cabinet Resolution 66/2023 Art 6(1)), and it is never a tax invoice."""
    logo = STATIC / invoices.LOGO.removeprefix("/")
    assert logo.is_file() and "Sonobolt" in logo.read_text(encoding="utf-8")          # built by site-v3 --app
    for name, inv in _letterhead_states(tmp_path).items():
        page = invoices.render_html(inv)
        assert page.count(f'src="{invoices.LOGO}"') == 1 and 'alt="Sonobolt"' in page, name
        assert '<header class="band">' in page and "<h1>Invoice" in page and "فاتورة</span></h1>" in page, name
        assert f'<dd class="big">{inv["number"]}</dd>' in page and "Date of issue" in page, name
        assert "<h2>From" in page and "<h2>Billed to" in page and 'id="status"' in page, name
        footer = page.split('<footer class="legal">', 1)[1].split("</footer>", 1)[0]
        for words in (invoices.FOOTER_LINE, invoices.FOOTER_LINE_AR, "Sole Establishment", "مؤسسة فردية",
                      "licence no. 1633275", "register no. 2883503", "رخصة تاجر (مهنية) رقم 1633275", "رقم السجل 2883503",
                      "Botanica, Jumeirah Village Circle (JVC)", "قرية جميرا الدائرية", "+971 56 791 8605",
                      "support@sonobolt.com"):
            assert words in footer, (name, words)
        assert "Tax Invoice" not in page and "tax invoice" not in page.lower() and "VAT" not in page, name
        assert "@page { size: A4" in page and "@media print" in page and "max-width: 520px" in page, name
        assert "<script" not in page and page.count("onclick=") == 1 and 'onclick="window.print()"' in page, name
    states = _letterhead_states(tmp_path / "again")
    assert 'class="status paid"' in invoices.render_html(states["paid"])
    assert 'class="status void"' in invoices.render_html(states["void"])
    assert "Layla Haddad" in invoices.render_html(states["named"])
    assert "not shown on this link" in invoices.render_html(states["held"])
    assert "clean processing is a later feature" in invoices.render_html(states["clean"])


def test_invoice_letterhead_assets_are_served_under_the_page_policy(tmp_path):
    """The logo and fonts come from the app itself (img-src and font-src 'self'); the one handler keeps its hash."""
    with make(tmp_path) as client:
        jid, _ = finished(client)
        page = client.get(f"/api/jobs/{jid}/invoice.html")
        csp = page.headers["content-security-policy"]
        assert "img-src 'self'" in csp and "font-src 'self'" in csp
        urls = re.findall(r'(?:src="|url\()(/assets/[^")]+)', page.text)
        assert invoices.LOGO in urls and len(urls) == 3
        for url in urls:
            assert client.get(url).status_code == 200, url


def test_invoice_carries_the_owners_address_once_given(tmp_path):
    with make(tmp_path, operator_address="Office 1, Building 2, Street 3, Dubai",
              operator_address_ar="مكتب 1، مبنى 2، شارع 3، دبي") as client:
        jid, _ = finished(client)
        page = client.get(f"/api/jobs/{jid}/invoice.html").text
        assert "Office 1, Building 2, Street 3, Dubai" in page and "مكتب 1، مبنى 2، شارع 3، دبي" in page
        assert client.get("/api/config").json()["operator"]["address"].startswith("Office 1")


# ---------------------------------------------------------------- B1 / C16 / C6 email

def test_reply_to_is_always_support_and_mail_will_not_start_without_it(tmp_path, monkeypatch):
    msg = mail.compose("to@example.test", first_name="", summary="", total="", invoice_url="", link="https://x",
                       hours=24, expires_at=0)
    assert msg["Reply-To"] == "support@sonobolt.com"
    monkeypatch.setenv("DJAI_MAIL_REPLY_TO", "")
    assert not mail.configured(Settings(data_dir=tmp_path, mail_dryrun=tmp_path / "m.jsonl"))
    with pytest.raises(RuntimeError, match="REPLY_TO"):
        mail.compose("to@example.test", first_name="", summary="", total="", invoice_url="", link="https://x",
                     hours=24, expires_at=0)


def test_withdrawal_is_confirmed_by_email_in_both_languages(tmp_path):
    gate = threading.Event()
    with make(tmp_path, FakeEngine(gate=gate)) as client:
        jid = order(client, *THREE).json()["id"]
        r = client.post(f"/api/jobs/{jid}/withdraw")
        assert r.status_code == 200 and r.json()["withdrawn"] is True
        gate.set()
        assert wait_until(lambda: any("withdrawn" in m["subject"] for m in emails(tmp_path)))
    [m] = [m for m in emails(tmp_path) if "withdrawn" in m["subject"]]
    assert m["subject"] == "Your order is withdrawn · تم سحب طلبك" and m["reply_to"] == "support@sonobolt.com"
    for words in ("You withdrew from order DJAI-", "refunded within 14 days", "لقد انسحبت من الطلب", "خلال 14 يوماً"):
        assert words in m["text"], words


# ---------------------------------------------------------------- C12 ready and withdrawal never diverge

def test_withdrawal_ends_exactly_when_the_page_shows_ready(tmp_path, monkeypatch):
    def no_mail(*_a):
        raise OSError("mail server down")
    monkeypatch.setattr(mail, "transport", no_mail)          # the email is still pending
    with make(tmp_path) as client:
        jid, job = finished(client)
        assert job["status"] == "done" and (job.get("delivery") or {}).get("state") == "pending"
        assert client.get(f"/api/jobs/{jid}").json()["state"] == "ready"
        r = client.post(f"/api/jobs/{jid}/withdraw")
        assert r.status_code == 409 and "ready" in r.json()["detail"]


# ---------------------------------------------------------------- B8 takedown and block list

def test_takedown_deletes_the_mix_ends_the_link_and_blocks_the_files(tmp_path):
    with make(tmp_path) as client:
        manager = client.app.state.manager
        jid, _ = finished(client)
        path = link_path(emails(tmp_path)[0])
        assert client.get(path).status_code == 200
        r = client.post(f"/api/admin/jobs/{jid}/takedown", json={"notice": "N-1", "note": "upheld"}, headers=ADMIN)
        assert r.status_code == 200 and r.json()["takedown"]["notice"] == "N-1"
        assert client.get(path).status_code == 404
        assert client.get(f"/api/jobs/{jid}").json()["expired"] is True
        assert not list((manager.job_dir(jid)).rglob("*.mp3"))
        blocks = client.get("/api/admin/blocks", headers=ADMIN).json()["blocks"]
        assert len(blocks) == 3 and {b["job_id"] for b in blocks} == {jid} and blocks[0]["notice"] == "N-1"
        again = order(client, *THREE)
        assert again.status_code == 451 and "copyright notice" in again.json()["detail"]
        assert len(manager._jobs) == 1
        for b in blocks:
            assert client.post(f"/api/admin/blocks/{b['id']}/remove", json={"note": "counter-notice"},
                               headers=ADMIN).status_code == 200
        assert order(client, *THREE).status_code == 201


def test_takedown_of_a_queued_job_stops_it_and_can_name_one_file(tmp_path):
    gate = threading.Event()
    with make(tmp_path, FakeEngine(gate=gate)) as client:
        first = order(client, *THREE).json()["id"]
        second = order(client, *THREE[:2], ("other.mp3", THREE[2][1] + b"x")).json()["id"]
        rec = json.loads((client.app.state.manager.job_dir(second) / retention.ATTESTATION_FILE).read_text("utf-8"))
        one = rec["files_sha256"][0]
        assert client.post(f"/api/admin/jobs/{second}/takedown", json={"files": ["0" * 64]},
                           headers=ADMIN).status_code == 409
        r = client.post(f"/api/admin/jobs/{second}/takedown", json={"notice": "N-2", "files": [one]}, headers=ADMIN)
        assert r.status_code == 200 and r.json()["status"] == "failed"
        gate.set()
        wait_for(client, first, lambda j: j["status"] in ("done", "failed"))
        blocks = client.get("/api/admin/blocks", headers=ADMIN).json()["blocks"]
        assert [b["sha256"] for b in blocks] == [one]
        assert client.get(f"/api/jobs/{second}/invoice").json()["status"] == "void"


def test_takedown_needs_the_admin_token(tmp_path):
    with make(tmp_path) as client:
        jid, _ = finished(client)
        assert client.post(f"/api/admin/jobs/{jid}/takedown", json={}).status_code == 403


# ---------------------------------------------------------------- C5 only the kind of error stays

def test_after_the_purge_only_the_kind_of_error_stays(tmp_path):
    clock = Clock()
    with make(tmp_path, clock=clock) as client:
        manager = client.app.state.manager
        jid, _ = finished(client)
        job = manager._jobs[jid]
        job["songs"][0].update(status="refused", error="analysis failed (KeyError: 'Secret Title.mp3')")
        job["songs"][1].update(error="renderer: could not open “Private Song”")
        job["error"], job["error_type"] = "Engine said: C:/Users/x/Private Song.mp3", "the mix could not be made"
        clock.t += 49 * 3600
        assert manager.cleanup_expired() == [jid]
        kept = json.loads((manager.job_dir(jid) / "job.json").read_text(encoding="utf-8"))
    assert [s.get("error") for s in kept["songs"][:2]] == ["analysis failed", "renderer"]
    assert kept["error"] == "the mix could not be made" and "Private" not in json.dumps(kept)


# ---------------------------------------------------------------- B5 region setting

def test_uae_residence_tick_by_default_and_dubai_behind_the_switch(tmp_path):
    """B5: the owner chose the whole UAE (8 Nov 2026); Dubai only is one setting away. The address check stays
    at country level in both, as an IP address cannot tell the emirates apart."""
    from djai.lean.web import statements
    with make(tmp_path) as client:
        cfg = client.get("/api/config").json()
        assert cfg["statements"]["dj"]["residence"]["en"] == ("I live in the United Arab Emirates and I am there now, "
                                                         "and I am not named on a sanctions list.")
    with make(tmp_path / "dubai", service_area="AE-DU") as client:
        cfg = client.get("/api/config").json()
        assert cfg["statements"]["dj"]["residence"]["en"].startswith("I live in the Emirate of Dubai")
        assert "إمارة دبي" in cfg["statements"]["dj"]["residence"]["ar"]
        dubai_hash = statements.sha256(statements.shown(24, "AE-DU"))
        assert cfg["statements_sha256"]["dj"] == dubai_hash != ORDER["statements_sha256"]
        files = [("files", (n, d, "audio/mpeg")) for n, d in THREE]
        assert client.post("/api/jobs", data={**ORDER}, files=files).status_code == 409
        r = client.post("/api/jobs", data={**ORDER, "statements_sha256": dubai_hash},
                        headers={"CF-IPCountry": "AE"}, files=files)
        assert r.status_code == 201, r.text
    with pytest.raises(ValueError):
        Settings(data_dir=tmp_path, service_area="abu dhabi")


# ---------------------------------------------------------------- B10 the owner's values

def test_production_refuses_to_start_until_the_owner_fills_his_values(tmp_path, monkeypatch):
    monkeypatch.setenv("DJAI_PRODUCTION", "1")
    with pytest.raises(RuntimeError) as err:
        create_app(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0), FakeEngine())
    for name in ("DJAI_HOSTING_PROVIDER", "DJAI_SERVER_COUNTRY", "DJAI_EMAIL_PROVIDER", "DJAI_EMAIL_PROVIDER_COUNTRY",
                 "DJAI_SMTP_HOST", "DJAI_BEHIND_CLOUDFLARE=1 or DJAI_GEOIP_DB", "DJAI_ADMIN_TOKEN",
                 "DJAI_TRUST_PROXY=1", "https://", "DJAI_STRIPE_SECRET_KEY", "DJAI_STRIPE_WEBHOOK_SECRET", "DJAI_CLAMD", "DJAI_ALERT_EMAIL"):
        assert name in str(err.value), name
    assert not (tmp_path / "data" / "worker.lock").exists()


def test_production_starts_with_every_value_and_fills_the_privacy_page(tmp_path, monkeypatch):
    values = {"DJAI_PRODUCTION": "1", "DJAI_BEHIND_CLOUDFLARE": "1", "DJAI_HOSTING_PROVIDER": "Host Co",
              "DJAI_SERVER_COUNTRY": "Hostland", "DJAI_EMAIL_PROVIDER": "Mail Co", "DJAI_EMAIL_PROVIDER_COUNTRY": "Mailland",
              "DJAI_SMTP_HOST": "smtp.example.test", "DJAI_MAIL_FROM": "m@example.test",
              "DJAI_TRUST_PROXY": "1", "DJAI_STRIPE_SECRET_KEY": "sk_live_" + "x" * 20,
              "DJAI_STRIPE_WEBHOOK_SECRET": "whsec_" + "x" * 20, "DJAI_CLAMD": "127.0.0.1:3310",
              "DJAI_ALERT_EMAIL": "ops@example.test"}
    for k, v in values.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("DJAI_MAIL_DRYRUN", raising=False)
    monkeypatch.setenv("TMPDIR", str(tmp_path / "data" / "tmp"))          # CI sets it elsewhere; production refuses that
    legal = tmp_path / "legal"
    legal.mkdir()
    (legal / "PRIVACY.md").write_text("# Privacy\n\n| [HOSTING PROVIDER] | [SERVER COUNTRY] | [EMAIL PROVIDER] "
                                      "| [EMAIL PROVIDER COUNTRY] |\n", encoding="utf-8")
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, public_url="https://mix.example.test",
                        legal_dir=legal, admin_token="t" * 32)
    with TestClient(create_app(settings, FakeEngine())) as client:
        page = client.get("/privacy").text
    assert "Host Co" in page and "Hostland" in page and "Mail Co" in page and "Mailland" in page
    assert 'class="draft"' not in page


def test_arabic_document_is_served_right_to_left_when_it_exists(tmp_path):
    (tmp_path / "TERMS.md").write_text("# Terms\n\nEnglish.\n", encoding="utf-8")
    html, _ = compliance.legal_page(tmp_path, "terms", lang="ar")
    assert "English." in html and 'lang="en"' in html          # no Arabic file yet: the English
    (tmp_path / "TERMS.ar.md").write_text("# الشروط\n\nنص عربي.\n", encoding="utf-8")
    html, status = compliance.legal_page(tmp_path, "terms", lang="ar")
    assert status == 200 and "نص عربي." in html and 'lang="ar" dir="rtl"' in html


# ---------------------------------------------------------------- B3 B11 C4 C9 C3

def test_order_page_has_no_analytics_and_the_footer_identity_and_complaints_line():
    for name in ("create", "ar/create"):
        page = (STATIC / name / "index.html").read_text(encoding="utf-8")
        assert "posthog" not in page.lower() and "<script src" not in page
        assert 'class="ft-id"' in page and "licence no. 1633275" in page and "within 14 days" in page and "خلال 14 يوماً" in page          # B3, in both languages
        assert "DJAI" not in re.sub(r"<script>.*?</script>", "", page, flags=re.S)          # C4: the brand is Sonobolt
        assert 'id="email2"' not in page
    copy = (STATIC.parents[5] / "site-v3" / "src" / "app" / "copy.mjs").read_text(encoding="utf-8")
    assert "Your download link goes only to the email of your account." in copy          # A1 (was C15)


def test_config_reports_analytics_off_and_the_operator(tmp_path):
    with make(tmp_path) as client:
        cfg = client.get("/api/config").json()
    assert cfg["analytics"] is False and cfg["operator"]["phone"] == "+971 56 791 8605"


def test_download_names_say_sonobolt_and_logs_say_aed(tmp_path):
    with make(tmp_path) as client:
        jid, job = finished(client)
        r = client.get(f"/api/jobs/{jid}/mix.mp3?download=1")
        assert f'sonobolt-mix-{jid[:8]}.mp3' in r.headers["content-disposition"]
        assert client.get(link_path(emails(tmp_path)[0])).headers["content-disposition"].count("sonobolt-mix-") == 1
        log = client.get(f"/api/admin/jobs/{jid}", headers=ADMIN).json()["log"]
    assert any("AED" in line for line in log) and not any("US$" in line for line in log)


def test_lyrics_lookup_names_the_app_and_a_contact():
    assert "Sonobolt" in lyrics_ref.USER_AGENT and "support@sonobolt.com" in lyrics_ref.USER_AGENT


# ---------------------------------------------------------------- review fixes

CF_EDGE = {"X-Forwarded-For": "173.245.48.10"}          # inside Cloudflare's published ranges
FILES = [("files", (n, d, "audio/mpeg")) for n, d in THREE]


def test_a_typed_cf_ipcountry_from_outside_cloudflare_is_not_believed(tmp_path, monkeypatch):
    """Review blocker 1: the header counts only from Cloudflare's own addresses."""
    with make(tmp_path, behind_cloudflare=True, trust_proxy=True) as client:
        spoof = {"CF-IPCountry": "AE", "X-Forwarded-For": "203.0.113.9"}
        r = client.post("/api/jobs", data={**ORDER}, headers=spoof, files=FILES)
        assert r.status_code == 201          # development: allowed, and recorded as unverified
        jid = r.json()["id"]
        rec = json.loads((client.app.state.manager.job_dir(jid) / retention.ATTESTATION_FILE).read_text("utf-8"))
        assert rec["location"]["source"] == "unverified" and rec["location"]["ip_country"] is None
        r = client.post("/api/jobs", data={**ORDER}, headers={"CF-IPCountry": "AE", **CF_EDGE},
                        files=FILES)
        assert r.status_code == 201
        rec = json.loads((client.app.state.manager.job_dir(r.json()["id"]) / retention.ATTESTATION_FILE)
                         .read_text("utf-8"))
        assert rec["location"]["source"] == "cloudflare" and rec["location"]["ip_country"] == "AE"
        client.app.state.settings.production = True          # production: an unknown country is refused
        r = client.post("/api/jobs", data={**ORDER}, headers=spoof, files=FILES)
        assert r.status_code == 403 and "could not confirm" in r.json()["detail"]


def test_local_geoip_table_decides_without_cloudflare(tmp_path):
    table = tmp_path / "country.csv"
    table.write_text("1.0.0.0,1.0.0.255,AU\n5.30.0.0,5.31.255.255,AE\n2001:8f8::,2001:8f8:ffff:ffff:ffff:ffff:ffff:ffff,AE\n",
                     encoding="utf-8")
    with make(tmp_path, geoip_db=str(table), trust_proxy=True) as client:
        r = client.post("/api/jobs", data={**ORDER}, headers={"X-Forwarded-For": "5.30.1.2",
                                                                        "CF-IPCountry": "GB"}, files=FILES)
        assert r.status_code == 201, r.text
        rec = json.loads((client.app.state.manager.job_dir(r.json()["id"]) / retention.ATTESTATION_FILE)
                         .read_text("utf-8"))
        assert rec["location"]["source"] == "geoip" and rec["location"]["ip_country"] == "AE"
        for outside in ("1.0.0.7", "8.8.8.8", "2001:4860::1"):
            r = client.post("/api/jobs", data={**ORDER}, headers={"X-Forwarded-For": outside},
                            files=FILES)
            assert r.status_code == 403, outside
        assert client.post("/api/jobs", data={**ORDER}, headers={"X-Forwarded-For": "2001:8f8::5"},
                           files=FILES).status_code == 201


def test_no_new_link_is_sent_for_a_mix_taken_down(tmp_path, monkeypatch):
    """Review blocker 2: a takedown while the email is still owed must not send "Your mix is ready" later."""
    real = mail.transport

    def down(*_a):
        raise OSError("mail server down")
    monkeypatch.setattr(mail, "transport", down)
    clock = Clock()
    with make(tmp_path, clock=clock) as client:
        manager = client.app.state.manager
        jid, job = finished(client)
        assert job["delivery"]["state"] == "pending"
        assert client.post(f"/api/admin/jobs/{jid}/takedown", json={"notice": "N-3"}, headers=ADMIN).status_code == 200
        monkeypatch.setattr(mail, "transport", real)
        clock.t += 7 * 3600
        mail.process_queue(manager, clock.t)
        assert not mail.attempt(manager, manager._jobs[jid])
        assert manager._jobs[jid]["delivery"]["state"] == "cancelled"
        assert not manager.invoices.get(jid).get("delivered_at")
    assert not [m for m in emails(tmp_path) if m["subject"].startswith("Your mix is ready")]


@pytest.mark.parametrize("n,words", [(1, "أغنية واحدة"), (2, "أغنيتان"), (3, "3 أغانٍ"), (10, "10 أغانٍ"),
                                     (11, "11 أغنية"), (99, "99 أغنية"), (100, "100 أغنية"), (103, "103 أغانٍ")])
def test_arabic_song_counts_agree_with_the_number(n, words):
    assert mail.songs_ar(n) == words


def test_lyrics_lookup_is_on_by_default_and_off_with_the_switch(tmp_path, monkeypatch):
    """DJAI-339: the reference lookup is allowed in production (title, artist, duration only); DJAI_LYRICS_REF=off
    forbids it and the analysis falls back to the transcribed words."""
    asked = []
    monkeypatch.setattr(lyrics_ref, "search_lrclib", lambda *a, **k: asked.append((a, k)) or [])
    monkeypatch.setattr(lyrics_ref, "track_meta", lambda d: {"title": "Song", "artist": "A", "duration": 200})
    monkeypatch.delenv("DJAI_LYRICS_REF", raising=False)
    monkeypatch.setenv("DJAI_PRODUCTION", "1")
    lyrics_ref.fetch_reference(tmp_path)
    assert len(asked) == 1 and asked[0][0] == ("Song", "A", 200)            # nothing but title, artist, duration
    monkeypatch.setenv("DJAI_LYRICS_REF", "off")
    assert lyrics_ref.fetch_reference(tmp_path, refresh=True) is None and len(asked) == 1
    monkeypatch.setenv("DJAI_LYRICS_REF", "on")
    lyrics_ref.fetch_reference(tmp_path, refresh=True)
    assert len(asked) == 2


def test_trade_name_in_arabic_is_the_licence_text():
    assert invoices.SELLER == "Quotesdone Technologies (كوتس دن للتكنولوجيا)"


def test_licence_wording_is_the_same_in_the_app_and_in_terms_1_1():
    """The invoice, the footer (/api/config) and the emails carry the licence as Terms 1.1 does, in both languages."""
    en = "E Trader (Professional) licence no. 1633275 (Dubai DET)"
    ar = "رخصة تاجر (مهنية) رقم 1633275 (دائرة الاقتصاد والسياحة في دبي)"
    legal = Path(__file__).resolve().parents[1] / "docs" / "legal"
    assert en in (legal / "TERMS.md").read_text(encoding="utf-8")
    assert ar in (legal / "TERMS.ar.md").read_text(encoding="utf-8")
    op = invoices.OPERATOR
    # the licence phrase itself equals Terms 1.1; the invoice then adds the register number, which Terms 1.1 lacks
    assert op["licence"].split("; register no.")[0] == en and op["licence_ar"].split("، رقم السجل")[0] == ar
    assert op["licence"].endswith("register no. 2883503") and op["licence_ar"].endswith("رقم السجل 2883503")
    assert "إلكتروني (مهنية)" not in op["licence_ar"] and "issued by" not in op["licence"]
    for text, phrase in zip(mail.identity(op), (en, ar)):
        assert phrase in text


def test_songs_are_gone_before_the_job_reads_ready_or_the_link_is_sent(tmp_path, monkeypatch):
    """Terms 9.1: the songs go as soon as the mix is ready. Seen at the email, the moment of delivery."""
    seen = []
    real = mail.transport

    def look(settings, msg):
        jd = next((tmp_path / "data" / "jobs").iterdir())
        seen.append((jd / "uploads").exists() or (jd / "songs").exists())
        real(settings, msg)
    monkeypatch.setattr(mail, "transport", look)
    with make(tmp_path) as client:
        finished(client)
    assert seen == [False]


# ---------------------------------------------------------------- the visitor's own address behind Cloudflare

def stored_hash(client, response):
    mgr = client.app.state.manager
    return json.loads((mgr.job_dir(response.json()["id"]) / retention.ATTESTATION_FILE).read_text("utf-8"))["ip_hash"]


def test_cf_connecting_ip_is_the_client_address_only_from_a_cloudflare_peer(tmp_path):
    """The IP hash of the order record is the visitor's, not Cloudflare's, and a typed header is never believed."""
    with make(tmp_path, behind_cloudflare=True, trust_proxy=True) as client:
        data = client.app.state.manager.data
        post = lambda headers: client.post("/api/jobs", data={**ORDER}, headers=headers, files=FILES)
        via_cf = post({"CF-Connecting-IP": "5.30.1.2", **CF_EDGE})
        assert via_cf.status_code == 201 and stored_hash(client, via_cf) == retention.ip_hash("5.30.1.2", data)
        v6 = post({"CF-Connecting-IP": "2001:8f8::5", **CF_EDGE})
        assert stored_hash(client, v6) == retention.ip_hash("2001:8f8::5", data)
        # spoofed: the peer is not Cloudflare (a typed header, or a direct hit on the origin)
        spoof = post({"CF-Connecting-IP": "5.30.1.2", "X-Forwarded-For": "203.0.113.9"})
        assert stored_hash(client, spoof) == retention.ip_hash("203.0.113.9", data)
        # a Cloudflare peer with a missing or malformed header keeps the connecting address
        for header in ({}, {"CF-Connecting-IP": "not-an-address"}, {"CF-Connecting-IP": "5.30.1.2, 8.8.8.8"}):
            r = post({**header, **CF_EDGE})
            assert stored_hash(client, r) == retention.ip_hash("173.245.48.10", data), header


def test_cf_connecting_ip_is_ignored_unless_behind_cloudflare_is_on(tmp_path):
    with make(tmp_path, behind_cloudflare=False, trust_proxy=True) as client:
        r = client.post("/api/jobs", data={**ORDER}, files=FILES,
                        headers={"CF-Connecting-IP": "5.30.1.2", **CF_EDGE})
        assert r.status_code == 201
        assert stored_hash(client, r) == retention.ip_hash("173.245.48.10", client.app.state.manager.data)


def test_rate_limit_counts_the_real_client_behind_cloudflare_and_not_a_typed_header(tmp_path):
    with make(tmp_path, behind_cloudflare=True, trust_proxy=True, jobs_per_hour=1) as client:
        post = lambda headers: client.post("/api/jobs", data={**ORDER}, headers=headers, files=FILES)
        assert post({"CF-Connecting-IP": "5.30.1.2", **CF_EDGE}).status_code == 201
        assert post({"CF-Connecting-IP": "5.30.1.2", **CF_EDGE}).status_code == 429          # the same visitor
        assert post({"CF-Connecting-IP": "5.30.1.3", **CF_EDGE}).status_code == 201          # another one, same edge
        for typed in ("9.9.9.1", "9.9.9.2"):          # not from Cloudflare: the header cannot make a fresh client
            r = post({"CF-Connecting-IP": typed, "X-Forwarded-For": "203.0.113.9"})
            assert r.status_code == (201 if typed == "9.9.9.1" else 429)
