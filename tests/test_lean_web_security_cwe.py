"""Regression tests from the CWE review of 10 Nov 2026 (docs/SECURITY-CWE-REVIEW.md). Each failed before its fix.

* F1 (CWE-287/CWE-798): the fixed App Review code (``DJAI_REVIEW_CODE``) in production only inside a dated window.
* F2 (CWE-79, defence in depth): the doc pages' Content-Security-Policy comes from the template, not from the filled
  page, so a script that reached the page through a value would not be allowed by its own hash.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi import HTTPException  # noqa: E402

from djai.lean.web import accounts as acc  # noqa: E402
from djai.lean.web import compliance, context, security, sitepage  # noqa: E402
from djai.lean.web.app import refuse_unready_production  # noqa: E402
from test_lean_web_hardening import ready  # noqa: E402

NOW = 1_800_000_000.0          # 15 Jan 2027
DAY = 86400.0
REVIEW = "review@example.com"


def iso(t: float) -> str:
    return acc.iso(t)


@pytest.fixture
def review_env(monkeypatch):
    monkeypatch.setenv("DJAI_REVIEW_EMAIL", REVIEW)
    monkeypatch.setenv("DJAI_REVIEW_CODE", "246810")
    monkeypatch.delenv("DJAI_REVIEW_UNTIL", raising=False)
    return monkeypatch


# ---------------------------------------------------------------- F1: the production start
def test_production_refuses_a_review_code_without_a_closing_date(tmp_path, review_env):
    with pytest.raises(RuntimeError) as err:
        refuse_unready_production(ready(tmp_path, review_env))
    assert "DJAI_REVIEW_UNTIL" in str(err.value) and "246810" not in str(err.value)


def test_production_refuses_a_review_window_longer_than_30_days(tmp_path, review_env):
    import time
    review_env.setenv("DJAI_REVIEW_UNTIL", iso(time.time() + 40 * DAY))
    with pytest.raises(RuntimeError, match="at most 30 days ahead"):
        refuse_unready_production(ready(tmp_path, review_env))


def test_production_refuses_an_unreadable_closing_date_or_a_half_setup(tmp_path, review_env):
    review_env.setenv("DJAI_REVIEW_UNTIL", "next friday")
    with pytest.raises(RuntimeError, match="DJAI_REVIEW_UNTIL"):
        refuse_unready_production(ready(tmp_path, review_env))
    review_env.delenv("DJAI_REVIEW_EMAIL")
    with pytest.raises(RuntimeError, match="DJAI_REVIEW_EMAIL and a 6-digit DJAI_REVIEW_CODE"):
        refuse_unready_production(ready(tmp_path, review_env))


def test_production_starts_with_a_short_window_and_after_it_closed(tmp_path, review_env):
    import time
    review_env.setenv("DJAI_REVIEW_UNTIL", iso(time.time() + 7 * DAY))
    refuse_unready_production(ready(tmp_path, review_env))
    review_env.setenv("DJAI_REVIEW_UNTIL", iso(time.time() - DAY))          # forgotten after the review: still starts
    refuse_unready_production(ready(tmp_path, review_env))


def test_no_review_settings_change_nothing(tmp_path, monkeypatch):
    for k in ("DJAI_REVIEW_EMAIL", "DJAI_REVIEW_CODE", "DJAI_REVIEW_UNTIL"):
        monkeypatch.delenv(k, raising=False)
    refuse_unready_production(ready(tmp_path, monkeypatch))


# ---------------------------------------------------------------- F1: the code itself, at run time
class Clock:
    def __init__(self, t: float = NOW):
        self.t = t

    def __call__(self) -> float:
        return self.t


def accounts(tmp_path, production: bool, clock: Clock) -> acc.Accounts:
    settings = SimpleNamespace(production=production, trust_proxy=False, behind_cloudflare=False, geoip_db="")
    return acc.Accounts(tmp_path / "data", settings, clock, lambda doc, lang: "")


def guess(a: acc.Accounts, code: str) -> bool:
    try:
        a.check_code(REVIEW, code, "198.51.100.7", ("signin",), "browser-1")
        return True
    except HTTPException:
        return False


def test_in_production_the_fixed_code_works_only_inside_its_window(tmp_path, review_env):
    clock = Clock()
    a = accounts(tmp_path, True, clock)
    review_env.setenv("DJAI_REVIEW_UNTIL", iso(NOW + 3 * DAY))
    assert a.issue(REVIEW, "signin", "browser-1") is None          # fixed: nothing to mail
    assert guess(a, "246810")
    clock.t = NOW + 3 * DAY + 1          # the window closed while the app kept running
    mailed = a.issue(REVIEW, "signin", "browser-1")
    assert mailed and re.fullmatch(r"\d{6}", mailed)          # an ordinary code, sent to the inbox
    assert mailed == "246810" or not guess(a, "246810")


def test_in_production_the_fixed_code_is_ignored_without_a_window(tmp_path, review_env):
    a = accounts(tmp_path, True, Clock())
    mailed = a.issue(REVIEW, "signin", "browser-1")
    assert mailed is not None
    assert mailed == "246810" or not guess(a, "246810")


def test_in_production_a_window_over_30_days_is_ignored_at_run_time_too(tmp_path, review_env):
    review_env.setenv("DJAI_REVIEW_UNTIL", iso(NOW + 31 * DAY))
    assert accounts(tmp_path, True, Clock()).issue(REVIEW, "signin", "browser-1") is not None


def test_development_keeps_the_fixed_code_without_a_window(tmp_path, review_env):
    a = accounts(tmp_path, False, Clock())
    assert a.issue(REVIEW, "signin", "browser-1") is None and guess(a, "246810")


# ---------------------------------------------------------------- F2: doc pages' policy
def script_hashes(csp: str) -> set[str]:
    return set(re.findall(r"'sha256-[^']+'", csp))


def test_a_script_filled_into_a_doc_page_is_not_allowed_by_its_policy():
    injected = "alert(document.cookie)"
    html = compliance.page("Notice", f"<p>x</p><script>{injected}</script>")          # as if a value escaped wrongly
    csp = context.page(html).headers["Content-Security-Policy"]
    assert security._sha256_source(injected) not in csp
    template = (sitepage.SITE / "doc" / "index.html").read_text(encoding="utf-8")
    own = {security._sha256_source(s) for s in re.findall(r"<script>(.*?)</script>", template, flags=re.S)}
    assert own and script_hashes(csp) == own          # the menu script still runs


def test_legal_pages_keep_their_menu_script(tmp_path):
    (tmp_path / "TERMS.md").write_text("# Terms\n\nVersion 2026-11-05.\n", encoding="utf-8")
    body, status = compliance.legal_page(tmp_path, "terms")
    page = context.page(body, status)
    assert status == 200 and script_hashes(page.headers["Content-Security-Policy"])
    assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]


# ---------------------------------------------------------------- F3: the daily lock on code guessing (decision D3)
VICTIM = "victim@example.com"


def wrong(a: acc.Accounts, email: str, n: int, start: int = 0) -> list[int]:
    """``n`` wrong codes for ``email``, each from a new browser and address that asked for a code first."""
    out = []
    for i in range(start, start + n):
        a.issue(email, "signin", f"b{i}")
        try:
            a.check_code(email, "000000", f"198.51.{i}.7", ("signin",), f"b{i}")
            out.append(200)
        except HTTPException as exc:
            out.append(exc.status_code)
    return out


def test_the_lock_engages_at_the_tenth_wrong_code_in_24_hours(tmp_path):
    clock = Clock()
    a = accounts(tmp_path, True, clock)
    for i in range(acc.LOCK_WRONG - 1):          # spread over the day: still counted together
        assert wrong(a, VICTIM, 1, start=i) == [400]
        clock.t += 2 * 3600
    assert not a.locked(VICTIM)
    assert wrong(a, VICTIM, 1, start=50) == [400]          # the tenth
    assert a.locked(VICTIM)
    assert wrong(a, VICTIM, 3, start=60) == [429, 429, 429]


def test_wrong_codes_spread_over_more_than_24_hours_do_not_lock(tmp_path):
    clock = Clock()
    a = accounts(tmp_path, True, clock)
    for i in range(3 * acc.LOCK_WRONG):
        assert wrong(a, VICTIM, 1, start=i) == [400]
        clock.t += 3 * 3600          # 8 a day
    assert not a.locked(VICTIM)


def test_the_right_code_is_refused_during_the_lock(tmp_path):
    """From an unknown browser: a new device, or anyone who got hold of the code."""
    clock = Clock()
    a = accounts(tmp_path, True, clock)
    code = a.issue(VICTIM, "signin", "new-device")          # asked for before the attack
    wrong(a, VICTIM, acc.LOCK_WRONG)
    with pytest.raises(HTTPException) as err:
        a.check_code(VICTIM, code, "203.0.113.9", ("signin",), "new-device")
    assert err.value.status_code == 429 and err.value.detail == acc.LOCKED


def test_the_lock_ends_after_24_hours(tmp_path):
    clock = Clock()
    a = accounts(tmp_path, True, clock)
    wrong(a, VICTIM, acc.LOCK_WRONG)
    clock.t += acc.LOCK_S - 60
    assert a.locked(VICTIM)
    clock.t += 60
    assert not a.locked(VICTIM)
    code = a.issue(VICTIM, "signin", "owner")
    assert a.check_code(VICTIM, code, "203.0.113.9", ("signin",), "owner")[0] == "signin"


def test_other_emails_are_not_affected_by_the_lock(tmp_path):
    a = accounts(tmp_path, True, Clock())
    wrong(a, VICTIM, acc.LOCK_WRONG)
    other = "someone@example.com"
    code = a.issue(other, "signin", "their-browser")
    assert not a.locked(other)
    assert a.check_code(other, code, "198.51.100.1", ("signin",), "their-browser")[0] == "signin"


def test_the_account_deletion_code_is_neither_counted_nor_locked(tmp_path):
    a = accounts(tmp_path, True, Clock())
    wrong(a, VICTIM, acc.LOCK_WRONG)
    code = a.issue(VICTIM, "delete", "A-1")
    assert a.check_code(VICTIM, code, "203.0.113.9", ("delete",), "A-1", known=True)[0] == "delete"


def test_no_code_is_mailed_during_the_lock_and_the_answer_is_the_same(tmp_path, monkeypatch):
    """Through the routes: an email with an account and one without get the same 202 and nothing is mailed."""
    from fastapi.testclient import TestClient
    from types import SimpleNamespace as NS
    from djai.lean.web import mail
    from djai.lean.web.app import create_app
    from djai.lean.web.jobs import Settings
    from djai.lean.web.routes import auth as auth_routes
    from test_lean_web import FakeEngine

    class Now:
        def __init__(self, target, args=(), daemon=None):
            self.target, self.args = target, args

        def start(self):
            self.target(*self.args)
    monkeypatch.setattr(auth_routes, "threading", NS(Thread=Now))
    box = tmp_path / "mail.jsonl"
    monkeypatch.setenv("DJAI_MAIL_DRYRUN", str(box))
    clock = Clock()
    app = create_app(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, public_url="https://mix.example.test",
                              mail_dryrun=box), FakeEngine(), clock=clock)
    accounts_ = app.state.accounts
    accounts_._db["accounts"]["A-1"] = {"id": "A-1", "name": "V", "phone": "+971501234567", "email": VICTIM,
                                        "terms_version": "x"}
    answers = {}
    with TestClient(app, base_url="https://testserver") as client:
        client.get("/")
        client.headers["X-CSRF-Token"] = client.cookies.get(security.CSRF_COOKIE)
        for email in (VICTIM, "nobody@example.com"):
            wrong(accounts_, email, acc.LOCK_WRONG)
            r = client.post("/api/auth/signin", json={"email": email})
            answers[email] = (r.status_code, r.json())
    assert answers[VICTIM] == answers["nobody@example.com"] and answers[VICTIM][0] == 202
    assert not [m for m in mail.read_dryrun(box) if m["to"] == VICTIM]


def test_a_state_file_from_before_the_lock_still_loads(tmp_path):
    """An upgrade must not quarantine the sign-in state: version-1 files without the two new counters are sound."""
    import json
    a = accounts(tmp_path, True, Clock())
    code = a.issue(VICTIM, "signin", "b")
    path = tmp_path / "data" / "accounts" / acc.STATE_FILE
    old = json.loads(path.read_text(encoding="utf-8"))
    for k in acc.ADDED_WINDOWS:
        old.pop(k)
    path.write_text(json.dumps(old), encoding="utf-8")
    fresh = accounts(tmp_path, True, Clock())
    assert fresh.check_code(VICTIM, code, "198.51.100.1", ("signin",), "b")[0] == "signin"


# ---------------------------------------------------------------- F3: known browsers are exempt (decision D3 as amended)
def known_setup(tmp_path, clock):
    """An account whose browser ``home`` signed in (``remember_browser``, as the verify route does) at ``clock.t``."""
    a = accounts(tmp_path, True, clock)
    a._db["accounts"]["A-1"] = {"id": "A-1", "name": "V", "phone": "+971501234567", "email": VICTIM}
    a.remember_browser("A-1", None, "home")
    return a


def test_an_attacker_locks_the_email_but_the_known_browser_still_gets_and_uses_a_code(tmp_path):
    clock = Clock()
    a = known_setup(tmp_path, clock)
    clock.t += 30 * DAY
    assert wrong(a, VICTIM, acc.LOCK_WRONG + 3) == [400] * acc.LOCK_WRONG + [429] * 3          # unknown browsers
    assert a.locked(VICTIM) and a.known_browser(VICTIM, "home")
    http = SimpleNamespace(cookies={}, headers={}, client=SimpleNamespace(host="203.0.113.9"))
    _, code = a.start_signin(http, "home", VICTIM)
    assert code and re.fullmatch(r"\d{6}", code)          # mailed as usual
    assert a.check_code(VICTIM, code, "203.0.113.9", ("signin",), "home", known=True)[0] == "signin"
    _, none = a.start_signin(http, "stranger", VICTIM)
    assert none is None          # an unknown browser still gets the neutral answer and no code


def test_a_known_browser_is_neither_counted_nor_locked_but_keeps_its_hourly_cap(tmp_path):
    clock = Clock()
    a = known_setup(tmp_path, clock)
    out = []
    for _ in range(acc.WRONG_KNOWN_HOUR + 1):
        a.issue(VICTIM, "signin", "home")
        try:
            a.check_code(VICTIM, "000000", "203.0.113.9", ("signin",), "home", known=True)
        except HTTPException as exc:
            out.append(exc.status_code)
    assert out == [400] * acc.WRONG_KNOWN_HOUR + [429] and not a.locked(VICTIM)


def test_a_browser_last_signed_in_over_90_days_ago_is_unknown(tmp_path):
    clock = Clock()
    a = known_setup(tmp_path, clock)
    clock.t += acc.KNOWN_BROWSER_S + 60
    assert not a.known_browser(VICTIM, "home")
    wrong(a, VICTIM, acc.LOCK_WRONG)
    http = SimpleNamespace(cookies={}, headers={}, client=SimpleNamespace(host="203.0.113.9"))
    assert a.start_signin(http, "home", VICTIM)[1] is None          # locked out like any unknown browser


def test_a_browser_recorded_before_the_sign_in_time_was_kept_is_unknown(tmp_path):
    a = accounts(tmp_path, True, Clock())
    a._db["accounts"]["A-1"] = {"id": "A-1", "name": "V", "phone": "+971501234567", "email": VICTIM,
                                "browsers": [acc.sha("home")]}          # the old form: a bare hash, no date
    assert not a.known_browser(VICTIM, "home")
    a.remember_browser("A-1", "home", "home-2")
    assert a.known_browser(VICTIM, "home-2") and len(a._db["accounts"]["A-1"]["browsers"]) == 1
