"""The site's own pages as the app serves them (routes/public.py, static/site/): each page's CSP allows exactly its own
inline scripts, the marketing address is filled in from DJAI_SITE_URL, assets cannot escape their folder, and the older
order page forwards Stripe's return (``/#job=…``) to the new Create page."""
from __future__ import annotations

import base64
import hashlib
import re

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web.app import create_app  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import FakeEngine  # noqa: E402

PAGES = [f"/{lang}{name}{slash}" for lang in ("", "ar/") for name in ("create", "sign-in", "sign-up", "my-mixes") for slash in ("", "/")]


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0), FakeEngine())) as c:
        yield c


@pytest.mark.parametrize("path", PAGES)
def test_each_page_is_served_with_a_csp_that_allows_only_its_own_scripts(client, path):
    r = client.get(path)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    scripts = re.findall(r"<script>(.*?)</script>", r.text, flags=re.S)
    assert len(scripts) == 2 and not re.search(r"<script[^>]+src", r.text)
    hashes = {"'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'" for s in scripts}
    csp = r.headers["content-security-policy"]
    assert set(re.findall(r"'sha256-[^']+'", csp)) == hashes and "unsafe-inline'" not in csp.split("style-src")[0]
    assert "connect-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert "{{SITE_URL}}" not in r.text


def test_the_marketing_address_comes_from_the_setting_and_a_bad_one_is_ignored(client, monkeypatch):
    monkeypatch.setenv("DJAI_SITE_URL", "http://localhost:4320/")
    assert 'href="http://localhost:4320/pricing/"' in client.get("/sign-up/").text
    assert '<meta name="site-url" content="http://localhost:4320">' in client.get("/create/").text
    monkeypatch.setenv("DJAI_SITE_URL", 'https://x.example"><script>')
    assert 'href="https://sonobolt.com/pricing/"' in client.get("/sign-up/").text


def test_assets_are_served_from_their_folder_only(client):
    assert client.get("/assets/fonts/host-grotesk.woff2").headers["content-type"] == "font/woff2"
    assert client.get("/assets/favicon.svg").status_code == 200
    assert client.get("/assets/..%2f..%2fapp.py").status_code == 404
    assert client.get("/assets/../index.html").status_code == 404


def test_the_pages_set_the_csrf_cookie_the_page_script_reads(client):
    client.get("/sign-up/")
    assert client.cookies.get("__Host-sb_csrf")


def test_the_older_order_page_forwards_a_stripe_return_to_create(client):
    page = client.get("/").text
    assert "location.replace" in page and "/create/" in page and "job=" in page
