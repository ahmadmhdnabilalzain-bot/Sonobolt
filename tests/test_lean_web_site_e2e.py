"""The site's own pages (site-v3, served from static/site/) in a real browser, against a real local server with the fake
engine: sign up with the emailed code (the mail dry-run file), order three songs, follow the job, see it in My mixes,
download it, sign out and in again. It also fails on any Content-Security-Policy violation, since the app's CSP lets
only each page's own inline script run. Skipped where Playwright is not installed (the lean-tests job); the site-tests
workflow installs it and runs this file.

SITE_E2E_SHOTS=<folder> saves 390 px screenshots of sign up, create and My mixes."""
from __future__ import annotations

import contextlib
import os
import re
import socket
import struct
import threading
import time
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
sync_api = pytest.importorskip("playwright.sync_api")
import uvicorn  # noqa: E402

from djai.lean.web import mail  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import THREE, FakeEngine  # noqa: E402


@contextlib.contextmanager
def serving(tmp_path, **kw):
    """The app on a local port, as uvicorn runs it; kw are Settings fields, gateway a fake Stripe."""
    gateway = kw.pop("gateway", None)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    app = create_app(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, **kw), FakeEngine(), gateway=gateway)
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.1)
    assert srv.started
    try:
        yield f"http://127.0.0.1:{port}", app
    finally:
        srv.should_exit = True
        thread.join(10)


@pytest.fixture
def server(tmp_path):
    with serving(tmp_path) as (base, _):
        yield base, tmp_path


def mails(tmp_path, to):
    path = tmp_path / "mail.jsonl"
    return [m for m in mail.read_dryrun(path) if m["to"] == to]


def next_code(tmp_path, to, before):
    """The code in the mail sent after ``before`` mails to ``to`` (mail goes out on a thread)."""
    for _ in range(100):
        got = mails(tmp_path, to)
        if len(got) > before:
            return re.search(r"Your code: (\d{6})", got[-1]["text"]).group(1)
        time.sleep(0.1)
    raise AssertionError("no code mail")


def wav(seconds: int, tag: str) -> bytes:
    """A silent mono WAV the browser can read the length of; the fake engine reads its ``DUR`` tag after the audio."""
    rate = 8000
    n = rate * seconds
    head = b"RIFF" + struct.pack("<I", 36 + n) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate, 1, 8)
    return head + b"data" + struct.pack("<I", n) + b"\x80" * n + f"BPM=120;DUR={seconds};EN=0.5;CH=2;{tag}".encode()


def launch(p):
    try:
        return p.chromium.launch()
    except Exception:          # noqa: BLE001 - a PC without the downloaded Chromium: the installed Edge does the same job
        return p.chromium.launch(channel=os.environ.get("SITE_E2E_CHANNEL", "msedge"))


def test_customer_signs_up_orders_sees_the_mix_and_downloads_it(server):
    base, tmp_path = server
    email = "layla@example.com"
    with zipfile.ZipFile(tmp_path / "two-songs.zip", "w") as z:          # a zip: its songs cannot be counted in the browser
        for name, data in THREE[:2]:
            z.writestr(name.replace(" ", "_"), data)
    wavs = []          # songs the browser can read the length of
    for i, secs in enumerate((100, 110, 120)):
        (tmp_path / f"song-{i}.wav").write_bytes(wav(secs, f"w{i}"))
        wavs.append(str(tmp_path / f"song-{i}.wav"))
    shots = Path(os.environ["SITE_E2E_SHOTS"]) if os.environ.get("SITE_E2E_SHOTS") else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []

    with sync_api.sync_playwright() as p:
        browser = launch(p)
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, accept_downloads=True)
        page = ctx.new_page()
        page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.on("close", lambda _: print("browser problems:", problems))
        expect = sync_api.expect

        # ---- sign up: fields, both documents opened, the box ticked, the emailed code
        page.goto(f"{base}/sign-up/")
        page.fill("#f-name", "Layla Haddad")
        page.fill("#f-phone", "+971501234567")
        page.fill("#f-email", email)
        page.fill("#f-dob", "1990-05-17")
        accept = page.locator("input[name=accept]")
        expect(accept).to_be_disabled()
        for doc in ("terms", "privacy"):
            with ctx.expect_page() as popup:
                page.click(f"[data-doc={doc}]")
            popup.value.close()
        expect(accept).to_be_enabled()
        accept.check()
        if shots:
            page.screenshot(path=str(shots / "sign-up-390.png"), full_page=True)
        page.click("form[data-form] button[type=submit]")
        expect(page.locator("[data-code-card]")).to_be_visible()
        page.fill("[name=code]", next_code(tmp_path, email, 0))
        page.click("[data-code-form] button[type=submit]")
        page.wait_for_url(f"{base}/create/")

        # ---- create: the length is not chosen; two readable songs give an estimate, a price and the hold
        expect(page.locator(".signin")).to_have_text("My mixes")
        expect(page.locator(".drop-b .btn")).to_have_text("Add songs or a .zip")
        page.set_input_files("[data-file]", wavs[:2])
        expect(page.locator(".row")).to_have_count(2)
        (tmp_path / "notes.txt").write_text("not a song")
        page.set_input_files("[data-file]", str(tmp_path / "notes.txt"))
        expect(page.locator("[data-note]")).to_contain_text("MP3, WAV, M4A or FLAC")          # a file we cannot use is said so, and not added
        expect(page.locator(".row")).to_have_count(2)
        expect(page.locator("[data-est-line]")).to_have_text("Your mix: about 4 min · AED 6.60")          # 46 s + 2 songs, at AED 99 an hour
        expect(page.locator("[data-est-hold]")).to_have_text("We hold exactly AED 6.60 on your card, charge only the exact length delivered, and release the rest.")          # the hold is the price shown
        expect(page.locator("[data-est-note]")).to_contain_text("most mixes land between")
        expect(page.locator("[data-est-note]")).to_contain_text("plays about 2 songs")          # how many the length plays, before paying
        expect(page.locator("[data-more]")).to_have_text("Add more songs")
        page.set_input_files("[data-file]", wavs[2])          # adding a song changes the estimate and the hold
        expect(page.locator(".row")).to_have_count(3)
        expect(page.locator("[data-est-line]")).to_have_text("Your mix: about 5 min · AED 8.25")
        expect(page.locator("[data-est-hold]")).to_contain_text("We hold exactly AED 8.25")
        page.click(".row-x >> nth=2")
        expect(page.locator(".row")).to_have_count(2)
        expect(page.locator("[data-est-line]")).to_have_text("Your mix: about 4 min · AED 6.60")
        page.set_input_files("[data-file]", str(tmp_path / "two-songs.zip"))          # a zip cannot be counted here: the server will
        expect(page.locator(".row")).to_have_count(3)
        expect(page.locator("[data-est-line]")).to_contain_text("The estimate appears after upload")
        expect(page.locator("[data-est-hold]")).to_be_hidden()
        expect(page.locator("[data-continue]")).to_be_disabled()          # the one choice is not made yet: clean or explicit, no default
        expect(page.locator("input[name=version]:checked")).to_have_count(0)
        expect(page.locator("input[name=style]")).to_have_count(0)          # no mix style to choose
        page.click("label.chip:has(input[name=version][value=explicit])")
        expect(page.locator("[data-continue]")).to_be_enabled()
        page.wait_for_timeout(400)
        if shots:
            page.screenshot(path=str(shots / "create-390.png"), full_page=True)
        page.click("[data-continue]")
        expect(page.locator("[data-order]")).to_be_visible()
        expect(page.locator("[data-order]")).to_contain_text("Shown after upload")          # the zip: the price is read from the songs when they arrive
        expect(page.locator("[data-order]")).to_contain_text("to the minute")
        page.click("[data-place]")          # nothing ticked: no order is sent
        expect(page.locator("[data-t-err=rights]")).not_to_be_empty()
        for k in ("rights", "age", "residence", "terms"):
            page.check(f"[data-t={k}]")
        page.click("[data-place]")
        expect(page.locator("[data-title]")).to_have_text("Your mix is ready.", timeout=60_000)
        job_id = re.search(r"job=([0-9a-f]{32})", page.url).group(1)

        # ---- download from the page, by the real link
        with page.expect_download() as dl:
            page.click("text=Download your mix")
        assert dl.value.suggested_filename == f"sonobolt-mix-{job_id[:8]}.mp3"
        page.reload()          # the order survives a reload: the hash is the job
        expect(page.locator("[data-title]")).to_have_text("Your mix is ready.")

        # ---- my mixes: the account's own job, with its link
        page.goto(f"{base}/my-mixes/")
        expect(page.locator(".mx-r")).to_have_count(1)
        expect(page.locator(".mx-st")).to_contain_text("Open until")
        expect(page.locator("[data-dl]")).to_have_attribute("href", f"/api/jobs/{job_id}/mix.mp3?download=1")
        if shots:
            page.screenshot(path=str(shots / "my-mixes-390.png"), full_page=True)

        # ---- sign out, then sign in again with a new code
        page.click("[data-signout]")
        expect(page.locator("[data-gate]")).to_be_visible()
        page.goto(f"{base}/sign-in/")
        page.fill("#f-email", email)
        page.click("form[data-form] button[type=submit]")
        expect(page.locator("[data-code-card]")).to_be_visible()
        page.fill("[name=code]", next_code(tmp_path, email, 1))
        page.click("[data-code-form] button[type=submit]")
        page.wait_for_url(f"{base}/my-mixes/")
        expect(page.locator(".mx-r")).to_have_count(1)

        # ---- Arabic: the same page, right to left, in Arabic
        page.goto(f"{base}/ar/my-mixes/")
        assert page.get_attribute("html", "dir") == "rtl"
        expect(page.locator("h1")).to_have_text("مكساتي")
        expect(page.locator(".mx-st")).to_contain_text("متاح حتى")

        # ---- the Arabic create page: the same estimate, in Arabic
        page.goto(f"{base}/ar/create/")
        page.set_input_files("[data-file]", wavs[:2])
        expect(page.locator("[data-est-line]")).to_have_text(re.compile(r"^مكسك: نحو .*AED 6\.60"))
        expect(page.locator("[data-est-hold]")).to_contain_text("نحجز")

        # one order only: the key made at the first click was kept for the whole attempt
        assert len(list((tmp_path / "data" / "jobs").glob("*/job.json"))) == 1

        # ---- the account page: details, then deletion with a fresh emailed code
        page.goto(f"{base}/account")
        expect(page.locator("[data-details]")).to_contain_text(email)
        before = len(mails(tmp_path, email))          # the sign-up, sign-in and download mails
        page.click("[data-delete-start]")
        page.fill("#f-dcode", next_code(tmp_path, email, before))
        page.click("[data-delete-form] button[type=submit]")
        expect(page.locator("[data-deleted]")).to_be_visible()
        page.goto(f"{base}/my-mixes/")
        expect(page.locator("[data-gate]")).to_be_visible()
        browser.close()

    assert not problems, problems


def test_with_stripe_on_the_order_goes_to_checkout_and_the_return_finds_the_job(tmp_path):
    """Payment is Stripe's own page (not run here: its address is answered by the test); what is checked is that the page
    sends the customer there once, comes back to the waiting order, and follows it to the download after the hold."""
    from test_lean_web_payments import KEY, WHSEC, FakeGateway, intent_event, send

    gw = FakeGateway()
    songs = []
    for i, secs in enumerate((100, 110, 120)):          # songs the browser can read: the page asks for a quote and sends its total
        f = tmp_path / f"song-{i}.wav"
        f.write_bytes(wav(secs, f"s{i}"))
        songs.append(str(f))
    email = "omar@example.com"
    with serving(tmp_path, stripe_secret_key=KEY, stripe_webhook_secret=WHSEC, gateway=gw) as (base, app):
        app.state.manager.payments.background = lambda fn, *a: fn(*a)
        app.state.accounts.finish("signup", {"name": "Omar", "phone": "+971501234567", "email": email,
                                             "privacy_version": "2026-11-08", "accepted_at": app.state.accounts.clock()}, email)
        with sync_api.sync_playwright() as p:
            browser = launch(p)
            page = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
            expect = sync_api.expect
            page.route("https://checkout.stripe.com/**", lambda route: route.fulfill(body="<title>Stripe</title>", content_type="text/html"))
            page.goto(f"{base}/sign-in/?next=/create/")
            page.fill("#f-email", email)
            page.click("form[data-form] button[type=submit]")
            page.fill("[name=code]", next_code(tmp_path, email, 0))
            page.click("[data-code-form] button[type=submit]")
            page.wait_for_url(f"{base}/create/")
            page.set_input_files("[data-file]", songs)
            expect(page.locator("[data-est-line]")).to_have_text("Your mix: about 5 min · AED 8.25")
            expect(page.locator("[data-est-hold]")).to_contain_text("We hold exactly AED 8.25")
            page.click("label.chip:has(input[name=version][value=explicit])")
            page.click("[data-continue]")
            expect(page.locator("[data-order]")).to_contain_text("never more than AED 8.25")
            expect(page.locator("[data-order]")).to_contain_text("Explicit")          # the choice is on the order summary
            for k in ("rights", "age", "residence", "terms"):
                page.check(f"[data-t={k}]")
            page.click("[data-place]")
            page.wait_for_url("https://checkout.stripe.com/**")
            (job_id,) = app.state.manager._jobs
            assert len(gw.names("create_checkout")) == 1
            (_, params, _), = gw.names("create_checkout")
            assert params["line_items"][0]["price_data"]["unit_amount"] == 825          # the hold is the 8.25 the page showed

            page.goto(f"{base}/#job={job_id}")          # Stripe's return address: the older page forwards it
            page.wait_for_url(f"{base}/create/#job={job_id}")
            expect(page.locator("[data-title]")).to_have_text("Waiting for your payment.")
            page.click("[data-pay]")          # back to the same checkout page, not a second order
            page.wait_for_url("https://checkout.stripe.com/**")

            gw.hold("pi_test_1", app.state.manager._jobs[job_id])
            assert send(app, intent_event("evt_1", job_id, "pi_test_1")).status_code == 200
            page.goto(f"{base}/create/#job={job_id}")
            expect(page.locator("[data-title]")).to_have_text("Your mix is ready.", timeout=60_000)
            expect(page.get_by_role("link", name="Download your mix")).to_be_visible()
            browser.close()
        assert len(app.state.manager._jobs) == 1 and len(gw.names("create_checkout")) == 1
