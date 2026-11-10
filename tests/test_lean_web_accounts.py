"""Accounts (CODE-CHANGES A1-A9, owner's model DJAI-203): sign-up with name, phone, email, date of birth and an
emailed code; the Terms opened and ticked before the account exists; sessions; CSRF and security headers;
deletion; the 2-year IP rule. The audio engine is mocked (``FakeEngine``) and the clock is simulated."""
from __future__ import annotations

import json
import re
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import accounts as acc  # noqa: E402
from djai.lean.web import mail, security, statements  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import ORDER, THREE, FakeEngine, sign_in, wait_for  # noqa: E402

DAY = 86400.0
ME = {"name": "Layla Haddad", "phone": "050 123 4567", "email": "Layla@Example.com", "dob": "1990-05-17"}


class Clock:
    def __init__(self, t=1_800_000_000.0):          # 15 Jan 2027
        self.t = t

    def __call__(self):
        return self.t


class _MailNow:
    """Codes are mailed on a thread so every answer takes the same time; here at once, so a test reads the code
    it just asked for, never the one before."""
    def __init__(self, target, args=(), daemon=None):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


@pytest.fixture
def env(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from djai.lean.web.routes import auth as auth_routes
    monkeypatch.setattr(auth_routes, "threading", SimpleNamespace(Thread=_MailNow))
    clock = Clock()
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, public_url="https://mix.example.test")
    app = create_app(settings, FakeEngine(), clock=clock)
    with TestClient(app, base_url="https://testserver") as client:
        client.get("/")          # the page view gives the browser its CSRF cookie
        client.headers["X-CSRF-Token"] = client.cookies.get(security.CSRF_COOKIE)
        yield client, app, clock, tmp_path / "mail.jsonl"


def signed_in_with(app, token) -> bool:
    """What a browser holding only this session token sees."""
    fresh = TestClient(app, base_url="https://testserver", cookies={acc.SESSION_COOKIE: token})
    return fresh.get("/api/auth/me").json()["signed_in"]


def mails(path, to=None, wait=True):
    for _ in range(200):
        got = mail.read_dryrun(path)
        got = [m for m in got if to is None or m["to"] == to]
        if got or not wait:
            return got
        time.sleep(0.02)
    return []


def code_in(path, to):
    return re.search(r"Your code: (\d{6})", mails(path, to)[-1]["text"]).group(1)


def new_code(path, to, before):
    """The code of a mail sent after ``before`` mails to ``to`` (codes are mailed off the request)."""
    for _ in range(200):
        got = mails(path, to)
        if len(got) > before:
            return re.search(r"Your code: (\d{6})", got[-1]["text"]).group(1)
        time.sleep(0.02)
    raise AssertionError("no new code mail")


def open_docs(client, lang="en"):
    for doc in ("terms", "privacy"):
        r = client.get(f"/api/auth/open/{doc}?lang={lang}", follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == f"/{doc}" + ("?lang=ar" if lang == "ar" else "")


def signup(client, **over):
    body = {**ME, "accept": True, "statement_sha256": client.get("/api/auth/me").json()["statement_sha256"], **over}
    return client.post("/api/auth/signup", json=body)


def sign_up_fully(client, mail, **over):
    open_docs(client)
    assert signup(client, **over).status_code == 202
    email = over.get("email", ME["email"]).casefold()
    r = client.post("/api/auth/verify", json={"email": email, "code": code_in(mail, email)})
    assert r.status_code == 200, r.text
    return r


# ---------------------------------------------------------------- A1, A2: sign-up
def test_sign_up_records_the_acceptance_and_creates_the_account_only_after_the_code(env):
    client, app, clock, mail = env
    open_docs(client, "ar")
    assert signup(client).json()["sent"] is True
    assert app.state.accounts.by_email("layla@example.com") is None          # not before the code
    r = client.post("/api/auth/verify", json={"email": "layla@example.com", "code": code_in(mail, "layla@example.com")})
    me = r.json()
    assert me["signed_in"] and me["account"]["phone"] == "+971501234567" and me["account"]["phone_verified"] is False
    for name in (acc.SESSION_COOKIE, acc.BIND_COOKIE):          # __Host-: Secure, Path=/, no Domain
        cookie = next(h for h in r.headers.get_list("set-cookie") if h.startswith(name + "="))
        assert name.startswith("__Host-") and "Domain" not in cookie and "Path=/" in cookie
        assert all(flag in cookie for flag in ("HttpOnly", "Secure", "SameSite=lax"))
    [record] = app.state.accounts.signups.read()
    assert record["kind"] == "signup" and record["email"] == "layla@example.com" and record["dob"] == "1990-05-17"
    assert record["terms_version"] == statements.TERMS_VERSION and record["privacy_version"] == "2026-11-09"
    assert record["statement"]["terms"]["en"] == statements.TERMS_STATEMENT
    assert record["statement_sha256"] == statements.sha256(record["statement"])
    from djai.lean.web.routes.public import served_doc
    document = served_doc(app.state.settings, "terms", "ar")          # the document's own text, not the page around it
    assert "Sonobolt" in document and "<html" not in document
    assert record["documents"]["terms"]["sha256"] == acc.sha(document) and record["documents"]["terms"]["lang"] == "ar"
    assert record["terms_opened_at"] and record["accepted_at_utc"] and record["ip"] == "testclient"
    assert record["location"]["source"] == "unverified" and record["platform"] == "web"
    assert record["services"] == ["dj", "full"]
    assert "phone" not in record          # Privacy 2 lists no phone in the sign-up record


def test_the_tick_needs_both_documents_opened_and_ticked(env):
    client, app, _, mail = env
    assert signup(client).status_code == 400          # nothing opened
    client.get("/api/auth/open/terms", follow_redirects=False)
    assert "Privacy" in signup(client).json()["detail"]
    client.get("/api/auth/open/privacy", follow_redirects=False)
    assert signup(client, accept=False).status_code == 400          # no pre-ticked box
    assert signup(client, statement_sha256="old").status_code == 409
    assert not mails(mail, wait=False)


@pytest.mark.parametrize("dob, status", [("2009-01-16", 403), ("2009-01-15", 202), ("2030-01-01", 400), ("x", 400)])
def test_under_18_is_refused_and_the_date_is_kept_nowhere(env, dob, status):
    client, app, _, mail = env
    open_docs(client)
    r = signup(client, dob=dob)
    assert r.status_code == status
    if status != 202:
        assert not app.state.accounts._codes and not mails(mail, wait=False)
        assert dob not in (app.state.accounts.dir / "signups.jsonl").read_text() if (
            app.state.accounts.dir / "signups.jsonl").exists() else True


@pytest.mark.parametrize("raw, want", [("050 123 4567", "+971501234567"), ("+44 20 7946 0958", "+442079460958"),
                                       ("00971-50-123-4567", "+971501234567")])
def test_phone_is_stored_in_e164(raw, want):
    assert acc.e164(raw) == want


def test_a_bad_phone_is_refused():
    with pytest.raises(Exception):
        acc.e164("12")


# ---------------------------------------------------------------- one-time codes
def test_the_code_is_hashed_single_use_and_ends_after_5_tries_or_10_minutes(env):
    client, app, clock, mail = env
    open_docs(client)
    signup(client)
    email = "layla@example.com"
    code = code_in(mail, email)
    assert code not in json.dumps(app.state.accounts._codes, default=str)          # only an HMAC of it
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        clock.t += 20          # past each back-off (tested below)
        assert client.post("/api/auth/verify", json={"email": email, "code": wrong}).status_code == 400
    clock.t += 20
    assert client.post("/api/auth/verify", json={"email": email, "code": code}).status_code == 400          # gone

    client.cookies.delete(acc.SESSION_COOKIE)
    clock.t += 30          # past the back-off of the misses above
    signup(client)
    for _ in range(100):
        if code_in(mail, email) != code:
            break
        time.sleep(0.02)
    clock.t += acc.CODE_TTL_S
    assert client.post("/api/auth/verify", json={"email": email, "code": code_in(mail, email)}).status_code == 400

    signup(client)
    for _ in range(100):
        fresh = code_in(mail, email)
        if len(mails(mail, email)) == 3:
            break
        time.sleep(0.02)
    clock.t += 20          # past the back-off
    assert client.post("/api/auth/verify", json={"email": email, "code": fresh}).status_code == 200
    assert client.post("/api/auth/verify", json={"email": email, "code": fresh}).status_code == 400          # used


def test_answers_never_say_whether_an_email_has_an_account(env):
    client, app, _, mail = env
    sign_up_fully(client, mail)
    client.post("/api/auth/signout", json={})
    unknown = client.post("/api/auth/signin", json={"email": "nobody@example.com"})
    known = client.post("/api/auth/signin", json={"email": "layla@example.com"})
    assert unknown.status_code == known.status_code == 202 and unknown.json() == known.json()
    again = signup(client)          # an email with an account: the same answer, a sign-in code by email
    assert again.status_code == 202 and again.json() == known.json()
    time.sleep(0.3)
    assert not mails(mail, "nobody@example.com", wait=False)
    assert any("already has one" in m["text"] for m in mails(mail, "layla@example.com"))
    assert len(app.state.accounts._db["accounts"]) == 1


def test_code_sends_are_limited_per_email_and_per_ip(env):
    client, app, _, _ = env
    for _ in range(3):
        assert client.post("/api/auth/signin", json={"email": "x@example.com"}).status_code == 202
    assert client.post("/api/auth/signin", json={"email": "x@example.com"}).status_code == 429
    statuses = [client.post("/api/auth/signin", json={"email": f"p{i}@example.com"}).status_code for i in range(8)]
    assert statuses[-1] == 429          # 10 an hour from one address


def test_the_code_email_is_in_english_and_arabic(env):
    client, _, _, mail = env
    open_docs(client)
    signup(client)
    m = mails(mail, "layla@example.com")[-1]
    assert "أدخل هذا الرمز لتأكيد عنوان بريدك الإلكتروني" in m["text"] and 'dir="rtl"' in m["html"]
    assert m["reply_to"]


def test_review_account_gets_its_fixed_code_without_mail(env, monkeypatch):
    client, _, _, mail = env
    monkeypatch.setenv("DJAI_REVIEW_EMAIL", "review@example.com")
    monkeypatch.setenv("DJAI_REVIEW_CODE", "246810")
    open_docs(client)
    signup(client, email="review@example.com")
    r = client.post("/api/auth/verify", json={"email": "review@example.com", "code": "246810"})
    assert r.status_code == 200 and not mails(mail, "review@example.com", wait=False)


# ---------------------------------------------------------------- sessions (A6)
def test_sign_in_rotates_the_session_and_sign_out_ends_it_on_the_server(env):
    client, app, _, mail = env
    sign_up_fully(client, mail)
    first = client.cookies.get(acc.SESSION_COOKIE)
    client.post("/api/auth/signin", json={"email": "layla@example.com"})
    client.post("/api/auth/verify", json={"email": "layla@example.com", "code": code_in(mail, "layla@example.com")})
    second = client.cookies.get(acc.SESSION_COOKIE)
    assert first != second
    assert not signed_in_with(app, first) and signed_in_with(app, second)          # the old one ended
    assert client.post("/api/auth/signout", json={}).status_code == 200
    assert not signed_in_with(app, second)          # replayed after sign-out


def test_sessions_expire_when_idle_and_after_30_days(env):
    client, app, clock, mail = env
    sign_up_fully(client, mail)
    clock.t += acc.SESSION_IDLE_S - 60
    assert client.get("/api/auth/me").json()["signed_in"]
    clock.t += acc.SESSION_IDLE_S - 60          # used a minute before: still alive
    assert client.get("/api/auth/me").json()["signed_in"]
    clock.t += acc.SESSION_IDLE_S          # a week unused
    assert not client.get("/api/auth/me").json()["signed_in"]
    token = app.state.accounts.open_session(app.state.accounts.by_email("layla@example.com")["id"])
    for _ in range(5):
        clock.t += 5 * DAY
        assert signed_in_with(app, token)
    clock.t += 5 * DAY
    assert not signed_in_with(app, token)          # 30 days, however busy


# ---------------------------------------------------------------- CSRF, headers, redirects
def test_csrf_token_and_origin_are_required(env):
    client, app, _, mail = env
    token = client.headers.pop("X-CSRF-Token")
    assert client.post("/api/auth/signin", json={"email": "a@example.com"}).status_code == 403
    assert client.post("/api/auth/signin", json={"email": "a@example.com"},
                       headers={"X-CSRF-Token": "forged"}).status_code == 403
    for header in ({"Origin": "https://evil.example"}, {"Referer": "https://evil.example/page"}):
        assert client.post("/api/auth/signin", json={"email": "a@example.com"},
                           headers={"X-CSRF-Token": token, **header}).status_code == 403
    assert client.post("/api/auth/signin", json={"email": "a@example.com"},
                       headers={"X-CSRF-Token": token, "Origin": "https://testserver"}).status_code == 202
    client.headers["X-CSRF-Token"] = token
    sign_up_fully(client, mail)
    del client.headers["X-CSRF-Token"]
    r = client.post("/api/jobs", data={**ORDER}, files=[("files", (n, d, "audio/mpeg")) for n, d in THREE])
    assert r.status_code == 403          # a signed-in POST without the token
    assert client.post("/api/quote", json={"hours": 1}).status_code == 403          # any POST with the session


def test_security_headers_on_every_response(env):
    client, *_ = env
    for path in ("/", "/account", "/api/config", "/terms"):
        h = client.get(path).headers
        assert h["x-content-type-options"] == "nosniff" and h["referrer-policy"] == "strict-origin-when-cross-origin"
        assert "frame-ancestors 'none'" in h["content-security-policy"] and h["x-frame-options"] == "DENY"
        assert "geolocation=()" in h["permissions-policy"] and h["strict-transport-security"].startswith("max-age=")
    for path in ("/", "/account"):
        csp = client.get(path).headers["content-security-policy"]
        script = re.search(r"script-src ([^;]+)", csp).group(1)
        assert "'sha256-" in script and "unsafe-inline" not in script


def test_hsts_only_over_https(tmp_path):
    app = create_app(Settings(data_dir=tmp_path / "d", cleanup_interval_s=0), FakeEngine())
    assert "strict-transport-security" not in TestClient(app).get("/api/config").headers


@pytest.mark.parametrize("raw, want", [("/account", "/account"), ("/", "/"), ("https://evil.example", "/"),
                                       ("//evil.example", "/"), ("/\\evil.example", "/"), (None, "/"),
                                       ("javascript:alert(1)", "/")])
def test_after_sign_in_only_local_listed_paths(raw, want):
    assert security.safe_next(raw) == want


def test_verify_returns_a_safe_next(env):
    client, _, _, mail = env
    open_docs(client)
    signup(client)
    r = client.post("/api/auth/verify", json={"email": "layla@example.com", "code": code_in(mail, "layla@example.com"),
                                              "next": "https://evil.example/x"})
    assert r.json()["next"] == "/"


# ---------------------------------------------------------------- orders (A1, A3, A9)
def order(client):
    return client.post("/api/jobs", data={**ORDER},
                       files=[("files", (n, d, "audio/mpeg")) for n, d in THREE])


def test_orders_need_an_account_and_carry_its_details(env):
    client, app, _, mail = env
    assert order(client).status_code == 401
    sign_up_fully(client, mail)
    r = order(client)
    assert r.status_code == 201, r.text
    job_id = r.json()["id"]
    manager = app.state.manager
    account = app.state.accounts.by_email("layla@example.com")
    assert manager.invoices.get(job_id)["customer"] == {"name": "Layla Haddad", "email": "layla@example.com"}
    evidence = json.loads((manager.job_dir(job_id) / "attestation.json").read_text(encoding="utf-8"))
    assert evidence["account_id"] == account["id"] and evidence["service"] == "dj"
    [line] = app.state.accounts.orders.read()
    assert line["job_id"] == job_id and line["ip"] == "testclient" and line["location"]["ip_country"] is None
    assert [m["mixes"] for m in [client.get("/api/me/mixes").json()]][0][0]["id"] == job_id


def test_a_new_terms_version_blocks_orders_until_accepted(env):
    client, app, clock, mail = env
    sign_up_fully(client, mail)
    account_id = app.state.accounts.by_email("layla@example.com")["id"]
    app.state.accounts._db["accounts"][account_id]["terms_version"] = "2026-01-01"
    assert order(client).status_code == 428
    assert client.get("/api/auth/me").json()["terms_current"] is False
    shown = client.get("/api/auth/me").json()["statement_sha256"]
    clock.t += acc.OPENED_TTL_S          # the documents opened at sign-up no longer count
    assert client.post("/api/account/accept", json={"statement_sha256": shown}).status_code == 400          # not opened
    open_docs(client)
    assert client.post("/api/account/accept", json={"statement_sha256": shown}).json()["terms_current"] is True
    assert app.state.accounts.signups.read()[-1]["kind"] == "reaccept"
    assert order(client).status_code == 201


def test_signup_phone_matching_a_strike_is_flagged_for_review(env):
    client, app, clock, mail = env
    app.state.manager  # noqa: B018
    from djai.lean.web.compliance import Strikes
    Strikes(app.state.manager.data).add("old@example.com", clock(), job_id="x", phone="+971501234567")
    sign_up_fully(client, mail)
    assert "review" in app.state.accounts.signups.read()[0]


# ---------------------------------------------------------------- deletion (A5)
def test_deleting_the_account_removes_audio_details_and_every_session(env):
    client, app, clock, mail = env
    sign_up_fully(client, mail)
    other = app.state.accounts.open_session(app.state.accounts.by_email("layla@example.com")["id"])
    job_id = order(client).json()["id"]
    manager = app.state.manager
    wait_for(client, job_id, lambda j: j["status"] == "done")
    start = client.post("/api/account/delete/start")
    assert start.json()["waiting"] == 1 and start.json()["kept"]
    assert client.post("/api/account/delete", json={"code": "000000" if code_in(mail, "layla@example.com") != "000000"
                                                    else "111111"}).status_code == 400
    r = client.post("/api/account/delete", json={"code": code_in(mail, "layla@example.com")})
    assert r.status_code == 200 and r.json()["deleted"]
    assert app.state.accounts.by_email("layla@example.com") is None
    assert not app.state.accounts._db["sessions"]          # signed out everywhere
    assert not signed_in_with(app, other)
    job = manager._jobs[job_id]
    assert job["audio_deleted_at"] and "token_sha256" not in job["delivery"]
    assert not (manager.job_dir(job_id) / "out" / "mix.mp3").exists()
    assert app.state.accounts.signups.read()[-1]["kind"] == "closed"
    assert "Layla" not in (app.state.accounts.dir / "accounts.json").read_text(encoding="utf-8")


def test_deletion_cancels_an_unfinished_job(env):
    client, app, _, mail = env
    app.state.manager.stop()          # nothing runs: the job stays queued
    sign_up_fully(client, mail)
    job_id = order(client).json()["id"]
    assert client.post("/api/account/delete/start").json()["unfinished"] == 1
    client.post("/api/account/delete", json={"code": code_in(mail, "layla@example.com")})
    job = app.state.manager._jobs[job_id]
    assert job["status"] == "failed" and job["withdrawn_at"]
    assert app.state.manager.invoices.get(job_id)["status"] == "void"


def test_deletion_needs_a_session_and_a_fresh_code(env):
    client, *_ = env
    assert client.post("/api/account/delete/start").status_code == 401
    assert client.post("/api/account/delete", json={"code": "123456"}).status_code == 401


# ---------------------------------------------------------------- retention (Privacy 4)
def test_raw_ip_becomes_a_keyed_hash_after_2_years_and_records_go_6_years_after_closing(env):
    client, app, clock, mail = env
    sign_up_fully(client, mail)
    accounts = app.state.accounts
    accounts.sweep(clock.t + acc.RAW_IP_S - DAY)
    assert accounts.signups.read()[0]["ip"] == "testclient"
    accounts.sweep(clock.t + acc.RAW_IP_S)
    record = accounts.signups.read()[0]
    assert "ip" not in record and len(record["ip_hash"]) == 64 and record["location"]
    accounts.signups.append({"kind": "closed", "account_id": record["account_id"], "time": clock.t + DAY})
    accounts.sweep(clock.t + acc.RECORD_S)
    assert accounts.signups.read()
    accounts.sweep(clock.t + DAY + acc.RECORD_S)
    assert not accounts.signups.read()


def test_the_account_page_is_bilingual():
    """The sign-up screen carries the A8 line before the fields, in both languages, on the site's own pages."""
    from djai.lean.web.routes.public import SITE
    en = (SITE / "sign-up" / "index.html").read_text(encoding="utf-8")
    ar = (SITE / "ar" / "sign-up" / "index.html").read_text(encoding="utf-8")
    assert "We record your IP address and approximate location when you sign up and order" in en          # A8
    assert en.index("We record your IP address") < en.index('name="name"')
    assert "نسجّل عنوان IP" in ar and 'dir="rtl"' in ar and ar.index("نسجّل عنوان IP") < ar.index('name="name"')


def test_sign_in_helper_matches_the_real_flow(env):
    client, app, _, _ = env
    sign_in(client, name="Helper", email="helper@example.com")
    assert client.get("/api/auth/me").json()["account"]["email"] == "helper@example.com"


# ---------------------------------------------------------------- fairness and production gates
def test_one_account_cannot_fill_the_queue_or_the_day(env, monkeypatch):
    client, app, clock, mail = env
    from djai.lean.web.routes import orders as orders_route
    app.state.manager.stop()          # nothing runs: every order stays queued
    sign_up_fully(client, mail)
    assert order(client).status_code == 201 and order(client).status_code == 201
    third = order(client)
    assert third.status_code == 429 and "2 mixes" in third.json()["detail"]
    sign_in(client, name="Other", email="other@example.com")
    assert order(client).status_code == 201          # another account still gets a slot
    monkeypatch.setattr(orders_route, "ACCOUNT_ACTIVE_JOBS", 99)
    monkeypatch.setattr(orders_route, "ACCOUNT_DAILY_ORDERS", 2)
    assert order(client).status_code == 201
    assert "a day" in order(client).json()["detail"]
    clock.t += DAY + 1
    assert order(client).status_code == 201


def test_the_overall_limit_is_a_safety_net_that_alerts(caplog):
    from djai.lean.web.compliance import RateLimit
    limit = RateLimit(per_client=5, overall=3)
    assert all(limit.allow(f"10.0.0.{i}", 0.0) for i in range(3))
    with caplog.at_level("ERROR"):
        assert not limit.allow("10.0.0.9", 1.0) and not limit.allow("10.0.0.10", 2.0)
    assert sum("ALERT" in r.getMessage() for r in caplog.records) == 1          # once, not per request


def test_production_refuses_the_development_sign_in(tmp_path, monkeypatch):
    from djai.lean.web.app import refuse_unready_production
    monkeypatch.setenv("DJAI_DEV_AUTH", "1")
    with pytest.raises(RuntimeError, match="DJAI_DEV_AUTH"):
        refuse_unready_production(Settings(data_dir=tmp_path, production=True))


def test_distributed_guessing_locks_the_email_after_10_a_day(env, caplog):
    """Owner's decision D3 (docs/SECURITY-CWE-REVIEW.md): the daily lock trips before the hourly cap of 20."""
    _, app, clock, _ = env
    accounts = app.state.accounts
    statuses = []
    with caplog.at_level("ERROR"):
        for i in range(30):          # a new address and a new browser for every guess
            accounts.issue("victim@example.com", "signin", f"attacker-{i}")
            try:
                accounts.check_code("victim@example.com", "000000", f"198.51.{i}.7", ("signin",), f"attacker-{i}")
            except Exception as exc:          # noqa: BLE001
                statuses.append(exc.status_code)
    assert statuses.count(400) == acc.LOCK_WRONG and set(statuses[acc.LOCK_WRONG:]) == {429}
    assert sum("ALERT" in r.getMessage() for r in caplog.records) == 1
    clock.t += 3600          # an hour is not enough
    accounts.issue("victim@example.com", "signin", "attacker-99")
    with pytest.raises(Exception) as again:
        accounts.check_code("victim@example.com", "000000", "198.51.99.7", ("signin",), "attacker-99")
    assert again.value.status_code == 429


def test_the_owners_browser_still_signs_in_while_strangers_are_under_the_lock(env):
    """Below the daily lock, the owner's own browser has its own hourly allowance; at the lock (owner's decision D3)
    everyone waits 24 hours, the owner too, and then signs in as before."""
    client, app, clock, mail = env
    sign_up_fully(client, mail)          # this browser is now known to the account
    client.cookies.delete(acc.SESSION_COOKIE)          # its session ended (expired), its binding kept
    accounts = app.state.accounts
    for i in range(acc.LOCK_WRONG - 1):          # strangers just under the lock
        accounts.issue("layla@example.com", "signin", f"attacker-{i}")
        with pytest.raises(Exception):
            accounts.check_code("layla@example.com", "000000", f"198.51.{i}.7", ("signin",), f"attacker-{i}")
    assert client.post("/api/auth/signin", json={"email": "layla@example.com"}).status_code == 202
    r = client.post("/api/auth/verify", json={"email": "layla@example.com", "code": code_in(mail, "layla@example.com")})
    assert r.status_code == 200 and r.json()["signed_in"]
    client.cookies.delete(acc.SESSION_COOKIE)
    accounts.issue("layla@example.com", "signin", "attacker-x")
    with pytest.raises(Exception):          # the 10th wrong code: locked
        accounts.check_code("layla@example.com", "000000", "198.51.9.9", ("signin",), "attacker-x")
    before = len(mails(mail, "layla@example.com"))
    assert client.post("/api/auth/signin", json={"email": "layla@example.com"}).status_code == 202
    assert len(mails(mail, "layla@example.com", wait=False)) == before          # nothing mailed during the lock
    clock.t += acc.LOCK_S
    assert client.post("/api/auth/signin", json={"email": "layla@example.com"}).status_code == 202
    r = client.post("/api/auth/verify", json={"email": "layla@example.com",
                                              "code": new_code(mail, "layla@example.com", before)})
    assert r.status_code == 200 and r.json()["signed_in"]


def test_limit_state_stays_within_its_window(env):
    _, app, clock, _ = env
    accounts = app.state.accounts
    for i in range(3000):          # distinct emails and addresses
        accounts.wrong_per_email.try_add(f"u{i}@example.com", clock.t, 20)
        accounts.checks_per_ip.allow(f"10.{i // 250}.{i % 250}.1", clock.t)
    assert len(accounts.wrong_per_email._events) == 3000
    clock.t += 3601
    accounts.wrong_per_email.count("x@example.com", clock.t)
    accounts.checks_per_ip.allow("10.0.0.9", clock.t)
    assert not accounts.wrong_per_email._events and len(accounts.checks_per_ip._hits) == 1


def test_a_call_trims_only_its_own_key_between_sweeps(monkeypatch):
    w = acc.Window(3600)
    for i in range(5000):
        w.try_add(f"k{i}", 0.0, 20)
    trimmed = []
    real = acc.Window._trim
    monkeypatch.setattr(acc.Window, "_trim", lambda self, key, now: trimmed.append(key) or real(self, key, now))
    for t in range(1, 50):          # within the minute: no sweep
        w.try_add("hot", float(t), 20)
    assert set(trimmed) == {"hot"}          # the cost of a call does not grow with the 5000 other keys


def test_concurrent_guesses_cannot_pass_the_cap(env):
    import threading
    _, app, _, _ = env
    accounts, results = app.state.accounts, []
    for i in range(60):
        accounts.issue("victim@example.com", "signin", f"b{i}")

    def guess(i):
        try:
            accounts.check_code("victim@example.com", "000000", f"198.51.{i}.7", ("signin",), f"b{i}")
        except Exception as exc:          # noqa: BLE001
            results.append(exc.status_code)
    threads = [threading.Thread(target=guess, args=(i,)) for i in range(60)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count(400) == acc.LOCK_WRONG and results.count(429) == 60 - acc.LOCK_WRONG


def test_guesses_without_a_code_owed_do_not_count(env):
    _, app, _, _ = env
    accounts = app.state.accounts
    for i in range(100):          # random traffic: no code was asked for by these browsers
        with pytest.raises(Exception):
            accounts.check_code("victim@example.com", "000000", f"198.51.{i}.7", ("signin",), f"stranger-{i}")
    assert accounts.wrong_per_email.count("victim@example.com", accounts.clock()) == 0


def test_another_browser_cannot_replace_or_burn_a_pending_code(env):
    client, app, clock, mail = env
    sign_up_fully(client, mail)
    client.post("/api/auth/signout", json={})
    before = len(mails(mail, "layla@example.com"))
    client.post("/api/auth/signin", json={"email": "layla@example.com"})
    victim_code = new_code(mail, "layla@example.com", before)
    attacker = TestClient(app, base_url="https://testserver")
    attacker.get("/")
    attacker.headers["X-CSRF-Token"] = attacker.cookies.get(security.CSRF_COOKIE)
    assert attacker.post("/api/auth/signin", json={"email": "layla@example.com"}).status_code == 202
    for _ in range(5):          # its own code, burnt; the victim's is another browser's
        clock.t += 20          # one address here: past each back-off (a real attacker's address is its own)
        attacker.post("/api/auth/verify", json={"email": "layla@example.com", "code": "000000"})
    clock.t += 20
    assert attacker.post("/api/auth/verify", json={"email": "layla@example.com", "code": victim_code}).status_code == 400
    clock.t += 20
    r = client.post("/api/auth/verify", json={"email": "layla@example.com", "code": victim_code})
    assert r.status_code == 200 and r.json()["signed_in"]


def test_a_sign_up_from_one_browser_cannot_be_verified_from_another(env):
    client, app, _, mail = env
    attacker = TestClient(app, base_url="https://testserver")
    attacker.get("/")
    attacker.headers["X-CSRF-Token"] = attacker.cookies.get(security.CSRF_COOKIE)
    open_docs(attacker)
    assert signup(attacker, name="False Name").status_code == 202          # someone else's email, false details
    code = code_in(mail, "layla@example.com")
    r = client.post("/api/auth/verify", json={"email": "layla@example.com", "code": code})          # the real owner
    assert r.status_code == 400 and app.state.accounts.by_email("layla@example.com") is None
    sign_up_fully(client, mail)          # the owner's own sign-up makes the account, with the owner's record
    [record] = app.state.accounts.signups.read()
    assert record["name"] == ME["name"]


def test_the_delete_code_needs_a_session(env):
    client, app, _, mail = env
    sign_up_fully(client, mail)
    other = TestClient(app, base_url="https://testserver")
    other.get("/")
    other.headers["X-CSRF-Token"] = other.cookies.get(security.CSRF_COOKIE)
    assert other.post("/api/account/delete/start").status_code == 401
    assert other.post("/api/account/delete", json={"code": "123456"}).status_code == 401
    assert client.post("/api/account/delete/start").status_code == 200
    key = [k for k in app.state.accounts._codes if "|delete|" in k]
    assert key and key[0].endswith(acc.sha(app.state.accounts.by_email("layla@example.com")["id"]))


def test_an_email_with_a_list_separator_is_refused():
    with pytest.raises(Exception):
        acc.normal_email("x,y@evil.example")


def test_ipv6_clients_are_limited_by_their_64():
    assert acc.ip_key("2001:db8:1:2:aaaa::1") == acc.ip_key("2001:db8:1:2:bbbb::9") != acc.ip_key("2001:db8:1:3::1")
    assert acc.ip_key("192.0.2.7") == "192.0.2.7"


def test_invoice_page_has_the_headers_and_only_its_print_handler(env):
    client, app, _, mail = env
    sign_up_fully(client, mail)
    job_id = order(client).json()["id"]
    h = client.get(f"/api/jobs/{job_id}/invoice.html").headers
    assert "frame-ancestors 'none'" in h["content-security-policy"] and "'unsafe-hashes'" in h["content-security-policy"]
    assert "unsafe-inline" not in re.search(r"script-src ([^;]+)", h["content-security-policy"]).group(1)
    assert h["x-frame-options"] == "DENY"


def test_account_requests_must_be_small(env):
    client, *_ = env
    assert client.post("/api/auth/signin", json={"email": "a@example.com", "pad": "x" * 20000}).status_code == 413



# ---------------------------------------------------------------- review round 4
def test_the_binding_rotates_at_sign_in_and_is_forgotten_at_sign_out(env):
    client, app, _, mail = env
    open_docs(client)
    signup(client)
    planted = client.cookies.get(acc.BIND_COOKIE)          # the value the browser held before the code
    client.post("/api/auth/verify", json={"email": "layla@example.com", "code": code_in(mail, "layla@example.com")})
    rotated = client.cookies.get(acc.BIND_COOKIE)
    accounts = app.state.accounts
    assert rotated != planted
    assert not accounts.known_browser("layla@example.com", planted) and accounts.known_browser("layla@example.com",
                                                                                               rotated)
    client.post("/api/auth/signout", json={})
    assert not accounts.known_browser("layla@example.com", rotated) and acc.BIND_COOKIE not in client.cookies


def test_known_browsers_have_their_own_capped_allowance(env):
    _, app, _, _ = env
    accounts, codes = app.state.accounts, []
    for i in range(acc.WRONG_KNOWN_HOUR + 2):
        accounts.issue("v@example.com", "delete", "A-1")
        try:
            accounts.check_code("v@example.com", "000000", "203.0.113.5", ("delete",), "A-1", known=True)
        except Exception as exc:          # noqa: BLE001
            codes.append(exc.status_code)
    assert codes.count(400) == acc.WRONG_KNOWN_HOUR and codes[-1] == 429


def test_unknown_emails_count_and_lock_like_known_ones(env):
    client, app, clock, mail = env
    sign_up_fully(client, mail)
    client.post("/api/auth/signout", json={})
    answers = {}
    for email in ("layla@example.com", "nobody@example.com"):
        clock.t += 3601          # fresh hour: the same limits for both
        got = []
        app.state.accounts.settings.trust_proxy = True          # each browser on its own address
        for n in range(acc.INBOX_PER_HOUR):          # 5 browsers, 5 wrong tries each: 25 guesses at the cap of 20
            browser = TestClient(app, base_url="https://testserver", headers={"X-Forwarded-For": f"198.51.100.{n}"})
            browser.get("/")
            browser.headers["X-CSRF-Token"] = browser.cookies.get(security.CSRF_COOKIE)
            got.append(browser.post("/api/auth/signin", json={"email": email}).status_code)
            for _ in range(acc.CODE_TRIES):
                r = browser.post("/api/auth/verify", json={"email": email, "code": "000000"})
                got.append((r.status_code, r.json()["detail"]))
        answers[email] = got
    assert (429, acc.LOCKED) in answers["layla@example.com"]          # the daily lock, for both alike
    assert answers["layla@example.com"] == answers["nobody@example.com"]


def test_sign_in_takes_the_same_time_for_known_and_unknown_emails(tmp_path, monkeypatch):
    import statistics
    from djai.lean.web import compliance
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, public_url="https://mix.example.test")
    app = create_app(settings, FakeEngine())
    accounts = app.state.accounts
    accounts.sends_per_ip = accounts.sends_per_email = compliance.RateLimit(per_client=10 ** 9, overall=10 ** 9)
    from djai.lean.web import mail
    monkeypatch.setattr(mail, "transport", lambda settings, msg: msg.as_bytes())          # serialised, not written
    monkeypatch.setattr(acc, "INBOX_PER_HOUR", 10 ** 9)
    monkeypatch.setattr(acc, "INBOX_PER_DAY", 10 ** 9)
    with TestClient(app, base_url="https://testserver") as client:
        client.get("/")
        client.headers["X-CSRF-Token"] = client.cookies.get(security.CSRF_COOKIE)
        sign_in(client, name="Known", email="known@example.com")
        times = {"known@example.com": [], "unknown@example.com": []}
        for _ in range(200):
            for email in times:
                t0 = time.perf_counter()
                assert client.post("/api/auth/signin", json={"email": email}).status_code == 202
                times[email].append(time.perf_counter() - t0)
    gap = abs(statistics.median(times["known@example.com"]) - statistics.median(times["unknown@example.com"]))
    assert gap < 0.001, (f"{gap * 1000:.2f} ms", statistics.median(times["known@example.com"]),
                         statistics.median(times["unknown@example.com"]))


def test_an_unhandled_error_still_gets_the_security_headers(env, monkeypatch):
    client, app, _, _ = env
    from djai.lean.web.routes import public
    monkeypatch.setattr(public, "public_config", lambda ctx: 1 / 0)
    r = client.get("/api/config")
    assert r.status_code == 500 and r.headers["x-frame-options"] == "DENY" and "content-security-policy" in r.headers
    assert "ZeroDivision" not in r.text


def test_withdrawing_needs_the_account_that_ordered(env):
    client, app, _, mail = env
    app.state.manager.stop()
    sign_up_fully(client, mail)
    job_id = order(client).json()["id"]
    anyone = TestClient(app, base_url="https://testserver")          # holds only the job link
    assert anyone.post(f"/api/jobs/{job_id}/withdraw").status_code == 401
    sign_in(anyone, name="Other", email="other@example.com")
    assert anyone.post(f"/api/jobs/{job_id}/withdraw").status_code == 403
    assert anyone.get(f"/api/jobs/{job_id}").status_code == 200          # viewing stays a bearer link
    assert client.post(f"/api/jobs/{job_id}/withdraw").json()["withdrawn"] is True


def test_a_re_registered_email_does_not_see_the_deleted_accounts_jobs(env):
    client, app, _, mail = env
    app.state.manager.stop()
    sign_up_fully(client, mail)
    order(client)
    client.post("/api/account/delete/start")
    client.post("/api/account/delete", json={"code": code_in(mail, "layla@example.com")})
    sign_up_fully(client, mail)
    assert client.get("/api/me/mixes").json()["mixes"] == []
    assert order(client).status_code == 201          # the old jobs do not count against the new account


def test_an_account_deleted_during_the_upload_gets_no_job(env, monkeypatch):
    client, app, _, mail = env
    sign_up_fully(client, mail)
    from djai.lean.web.routes import orders as orders_route
    real = orders_route._store_uploads
    account = app.state.accounts.by_email("layla@example.com")

    async def store_then_delete(*a, **kw):
        out = await real(*a, **kw)
        app.state.accounts.delete(app.state.manager, account)
        return out
    monkeypatch.setattr(orders_route, "_store_uploads", store_then_delete)
    before = set(app.state.manager._jobs)
    assert order(client).status_code == 401 and set(app.state.manager._jobs) == before


def test_plain_http_origins_are_not_trusted_in_production():
    from types import SimpleNamespace
    request = SimpleNamespace(headers={"host": "app.example", "origin": "http://app.example"})
    prod = SimpleNamespace(production=True, public_url="", allowed_origins=[])
    dev = SimpleNamespace(production=False, public_url="", allowed_origins=[])
    assert security.foreign_origin(request, prod) and not security.foreign_origin(request, dev)


# ---------------------------------------------------------------- the deletion log (docs/legal/DELETION-PROOF.md)

def log_lines(app, **where):
    return [x for x in app.state.manager.deletions.read() if all(x.get(k) == v for k, v in where.items())]


def test_account_deletion_logs_the_mix_and_the_cancelled_link_as_account_deleted(env):
    client, app, clock, mail = env
    sign_up_fully(client, mail)
    job_id = order(client).json()["id"]
    wait_for(client, job_id, lambda j: j["status"] == "done")
    client.post("/api/account/delete/start")
    assert client.post("/api/account/delete", json={"code": code_in(mail, "layla@example.com")}).status_code == 200
    (mix,) = log_lines(app, job=job_id, kind="mix")
    assert mix["reason"] == "account_deleted" and len(mix["sha256"]) == 64
    (token,) = log_lines(app, job=job_id, op="token_cancelled")
    assert token["reason"] == "account_deleted"
    assert "token_sha256" not in app.state.manager._jobs[job_id]["delivery"]


def test_uploads_of_an_order_deleted_with_the_account_mid_upload_are_logged(env, monkeypatch):
    client, app, _, mail = env
    sign_up_fully(client, mail)
    from djai.lean.web.routes import orders as orders_route
    real = orders_route._store_uploads
    account = app.state.accounts.by_email("layla@example.com")

    async def store_then_delete(*a, **kw):
        out = await real(*a, **kw)
        app.state.accounts.delete(app.state.manager, account)
        return out
    monkeypatch.setattr(orders_route, "_store_uploads", store_then_delete)
    assert order(client).status_code == 401
    uploads = log_lines(app, kind="upload")
    assert len(uploads) == len(THREE) and {x["reason"] for x in uploads} == {"account_deleted"}
    assert all(len(x["sha256"]) == 64 and x["job"] for x in uploads)
    assert not any(app.state.manager.jobs_dir.iterdir())


def test_uploads_of_a_refused_or_blocked_order_are_logged(env):
    import hashlib
    from djai.lean.web import compliance
    client, app, _, mail = env
    sign_up_fully(client, mail)
    manager = app.state.manager
    same = client.post("/api/jobs", data={**ORDER},
                       files=[("files", (n, THREE[0][1], "audio/mpeg")) for n in ("a.mp3", "b.mp3")])
    assert same.status_code == 400 and "same song" in same.json()["detail"]
    refused = log_lines(app, kind="upload")
    assert len(refused) == 2 and {x["reason"] for x in refused} == {"order_refused"}
    assert {x["sha256"] for x in refused} == {hashlib.sha256(THREE[0][1]).hexdigest()}
    compliance.JsonLog(manager.data / "blocklist.jsonl").append(
        {"id": "B-1", "sha256": hashlib.sha256(THREE[1][1]).hexdigest(), "job_id": "x", "notice": "N-1"})
    assert order(client).status_code == 451
    blocked = log_lines(app, reason="blocked")
    assert len(blocked) == len(THREE) and {x["kind"] for x in blocked} == {"upload"}
    from djai.lean.web import deletion_log
    assert not any(manager.jobs_dir.iterdir()) and deletion_log.verify(manager.deletions.path)["ok"]


def test_the_recorded_hash_covers_the_document_text_only(tmp_path, monkeypatch):
    """What a customer accepted is proved by the hash of the document, so a change of the page around it (chrome, CSS) leaves
    it alone, and a change of the document's own words changes it."""
    from djai.lean.web import compliance
    from djai.lean.web.routes.public import served_doc
    legal = tmp_path / "legal"
    legal.mkdir()
    (legal / "TERMS.md").write_text("# Terms\n\nVersion 2026-11-09. Run by Acme.\n", encoding="utf-8")
    settings = Settings(data_dir=tmp_path / "data", legal_dir=legal)
    before = acc.sha(served_doc(settings, "terms", "en"))
    real = compliance.sitepage.read
    monkeypatch.setattr(compliance.sitepage, "read", lambda name: real(name).replace("</head>", "<style>body{background:red}</style></head>"))
    assert "background:red" in compliance.legal_page(legal, "terms")[0]          # the page changed
    assert acc.sha(served_doc(settings, "terms", "en")) == before          # the proof did not
    monkeypatch.undo()
    (legal / "TERMS.md").write_text("# Terms\n\nVersion 2026-11-09. Run by Acme and Beta.\n", encoding="utf-8")
    assert acc.sha(served_doc(settings, "terms", "en")) != before
