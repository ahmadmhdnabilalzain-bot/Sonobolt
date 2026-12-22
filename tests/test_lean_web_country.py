"""The site opens only to visitors from the allowed countries (DJAI-473, web/country_gate.py). Engine mocked."""
from __future__ import annotations

import json
import logging
import re

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import country_gate, geo  # noqa: E402
from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import FakeEngine  # noqa: E402

EDGE = "173.245.48.10"          # inside Cloudflare's published ranges
INSIDE = {"X-Forwarded-For": EDGE, "CF-IPCountry": "AE"}
OUTSIDE = {"X-Forwarded-For": EDGE, "CF-IPCountry": "GB"}
UNKNOWN = {"X-Forwarded-For": EDGE}
# one route of each type: page (both languages, redirect, legal), API, upload, download, static, admin, form post
ROUTES = [("GET", "/"), ("GET", "/create/"), ("GET", "/ar/create/"), ("GET", "/terms"), ("GET", "/api/config"),
          ("POST", "/api/quote"), ("POST", "/api/jobs"), ("GET", f"/api/jobs/{'a' * 32}/mix.mp3"),
          ("GET", "/download/some-token"), ("GET", "/assets/favicon.svg"),
          ("GET", "/assets/fonts/host-grotesk.woff2"), ("GET", "/api/admin/health"), ("POST", "/copyright"),
          ("OPTIONS", "/api/jobs"), ("HEAD", "/create/"), ("GET", "/no-such-page")]
EXEMPT = [("GET", "/health"), ("GET", "/api/health"), ("POST", "/api/stripe/webhook")]


def client_for(tmp_path, **kw) -> TestClient:
    values = dict(data_dir=tmp_path / "data", cleanup_interval_s=0, allowed_countries=("AE",),
                  behind_cloudflare=True, trust_proxy=True) | kw
    return TestClient(create_app(Settings(**values), FakeEngine()), follow_redirects=False)


def is_refusal(r) -> bool:
    return r.status_code == 403 and r.headers.get("cache-control", "").startswith("private, no-store") \
        and "default-src 'none'; style-src" in r.headers["content-security-policy"]


@pytest.mark.parametrize("method,path", ROUTES)
def test_every_kind_of_route_opens_inside_and_is_refused_outside(tmp_path, method, path):
    client = client_for(tmp_path)
    assert not is_refusal(client.request(method, path, headers=INSIDE))
    for headers in (OUTSIDE, UNKNOWN):
        assert is_refusal(client.request(method, path, headers=headers)), headers


def test_allowed_pages_are_served_as_before(tmp_path):
    client = client_for(tmp_path)
    for path in ("/create/", "/api/config", "/assets/favicon.svg", "/terms"):
        assert client.get(path, headers=INSIDE).status_code == 200, path


def test_every_registered_route_is_behind_the_gate(tmp_path):
    """A route added later is covered without anyone remembering to."""
    client = client_for(tmp_path)

    def walk(routes):
        for route in routes:
            if included := getattr(route, "original_router", None):
                yield from walk(included.routes)
            else:
                yield route

    routes = [(m, re.sub(r"\{[^}]+\}", "x", r.path)) for r in walk(client.app.routes) for m in r.methods]
    assert len(routes) > 40
    for method, path in routes:
        if path not in country_gate.EXEMPT_PATHS:
            assert is_refusal(client.request(method, path, headers=OUTSIDE)), (method, path)


@pytest.mark.parametrize("method,path", EXEMPT)
def test_payment_callback_and_health_stay_open_from_anywhere(tmp_path, method, path):
    client = client_for(tmp_path)
    for headers in (OUTSIDE, UNKNOWN, {}):
        r = client.request(method, path, headers=headers)
        assert r.status_code != 403, (path, headers)          # their own answer: 503 worker off, 404 payments off


def test_the_exempt_list_is_exactly_these(tmp_path):
    assert country_gate.EXEMPT_PATHS == {path for _method, path in EXEMPT}
    client = client_for(tmp_path)
    for path in ("/health/", "/healthz", "/api/health/x", "/api/stripe/webhook/", "/api/stripe"):
        assert is_refusal(client.get(path, headers=OUTSIDE)), path


def test_the_exemption_looks_at_the_routed_path_not_the_host_header(tmp_path):
    client = client_for(tmp_path)
    assert is_refusal(client.get("/api/config", headers={**OUTSIDE, "Host": "testserver/health?"}))


def test_a_country_header_from_an_untrusted_sender_is_ignored(tmp_path):
    client = client_for(tmp_path)          # the connecting address is not the trusted proxy's
    assert is_refusal(client.get("/api/config", headers={"X-Forwarded-For": "203.0.113.9", "CF-IPCountry": "AE"}))
    client = client_for(tmp_path / "direct", trust_proxy=False)          # no proxy trusted: a typed address too
    assert is_refusal(client.get("/api/config", headers=INSIDE))
    client = client_for(tmp_path / "plain", behind_cloudflare=False)
    assert is_refusal(client.get("/api/config", headers=INSIDE))


def test_the_local_country_table_decides_on_the_address_our_proxy_gives(tmp_path):
    table = tmp_path / "country.csv"
    table.write_text("1.0.0.0,1.0.0.255,AU\n5.30.0.0,5.31.255.255,AE\n", encoding="utf-8")
    geo._ranges.cache_clear()
    client = client_for(tmp_path, behind_cloudflare=False, geoip_db=str(table))
    assert client.get("/api/config", headers={"X-Forwarded-For": "5.30.1.2"}).status_code == 200
    for address in ("1.0.0.7", "8.8.8.8", "not-an-address"):
        assert is_refusal(client.get("/api/config", headers={"X-Forwarded-For": address, "CF-IPCountry": "AE"}))


def test_a_longer_country_list_reads_the_table_only_at_start(tmp_path):
    table = tmp_path / "country.csv"
    table.write_text("1.0.0.0,1.0.0.255,AU\n", encoding="utf-8")
    geo._ranges.cache_clear()
    countries = ("AE", "SA", "QA", "KW", "OM", "BH")
    client = client_for(tmp_path, behind_cloudflare=False, geoip_db=str(table), allowed_countries=countries)
    for _ in range(3):
        assert is_refusal(client.get("/api/config", headers={"X-Forwarded-For": "1.0.0.7"}))
    assert geo._ranges.cache_info().misses == len(countries)


def test_an_unreadable_table_refuses_and_says_why(tmp_path, caplog):
    caplog.set_level(logging.INFO)
    client = client_for(tmp_path, behind_cloudflare=False, geoip_db=str(tmp_path / "missing.csv"))
    assert is_refusal(client.get("/api/config", headers={"X-Forwarded-For": "5.30.1.2"}))
    assert '"reason": "lookup_failed"' in caplog.text


@pytest.mark.parametrize("headers,reason", [(OUTSIDE, "other_country"), (UNKNOWN, "unknown_country")])
def test_each_refusal_is_logged_with_its_reason_and_nothing_private(tmp_path, caplog, headers, reason):
    caplog.set_level(logging.INFO)
    client_for(tmp_path).get("/download/secret-token", headers=headers)
    lines = [json.loads(r.getMessage()) for r in caplog.records if '"country_blocked"' in r.getMessage()]
    assert [(x["reason"], x["method"]) for x in lines] == [(reason, "GET")]
    assert not {"secret-token", EDGE} & set(re.split(r'["/ ,]', json.dumps(lines)))


def test_a_refused_page_is_bilingual_and_needs_nothing_else_from_the_server(tmp_path):
    r = client_for(tmp_path).get("/create/", headers=OUTSIDE)
    assert r.headers["content-type"].startswith("text/html")
    assert "Available in the UAE only" in r.text and "متاح في الإمارات فقط" in r.text and 'dir="rtl"' in r.text
    assert "{{" not in r.text and "data:font/woff2;base64," in r.text
    assert not re.search(r"""(?:src|href)=["'](?!data:)|url\((?!data:)|<script|@import""", r.text)
    assert "set-cookie" not in r.headers and "strict-transport-security" in r.headers
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"


def test_an_api_caller_gets_json(tmp_path):
    r = client_for(tmp_path).get("/api/config", headers=OUTSIDE)
    assert r.json() == {"detail": country_gate.BLOCKED_DETAIL}
    assert "Available in the UAE only" in r.json()["detail"]


def test_unset_is_off(tmp_path, caplog):
    client = client_for(tmp_path, allowed_countries=())
    for headers in (OUTSIDE, UNKNOWN, {}):
        assert client.get("/api/config", headers=headers).status_code == 200
    assert "DJAI_ALLOWED_COUNTRIES" not in caplog.text          # development: no warning


def test_production_without_the_setting_warns_once_and_starts(tmp_path, monkeypatch, caplog):
    from djai.lean.web import app as web_app
    monkeypatch.setattr(web_app, "refuse_unready_production", lambda _settings: None)
    monkeypatch.setattr(web_app.payments, "key_problems", lambda _settings: [])          # nor payment keys
    create_app(Settings(data_dir=tmp_path / "data", production=True, allowed_countries=()), FakeEngine())
    warned = [r for r in caplog.records if "DJAI_ALLOWED_COUNTRIES" in r.getMessage()]
    assert [r.levelno for r in warned] == [logging.WARNING]


def test_the_setting_comes_from_the_environment(tmp_path, monkeypatch):
    monkeypatch.delenv("DJAI_ALLOWED_COUNTRIES", raising=False)
    assert Settings(data_dir=tmp_path).allowed_countries == ()
    monkeypatch.setenv("DJAI_ALLOWED_COUNTRIES", " ae ,")
    assert Settings(data_dir=tmp_path).allowed_countries == ("AE",)
    monkeypatch.setenv("DJAI_ALLOWED_COUNTRIES", "UAE")          # a typo would refuse everyone: stop at start
    with pytest.raises(ValueError, match="DJAI_ALLOWED_COUNTRIES"):
        Settings(data_dir=tmp_path)
