"""Launch hardening from the production audit (docs/PRODUCTION-READINESS.md): request size limits, admin lockout,
the production start check, /health, and the deploy files. Engine mocked."""
from __future__ import annotations

import json
import logging
import os
import re
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import guards, health  # noqa: E402
from djai.lean.web.app import ADMIN_TOKEN_MIN, create_app, refuse_unready_production  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import FakeEngine  # noqa: E402
from test_lean_web_flow import Clock  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "t0ken-" + "x" * 30
ADMIN = {"X-Admin-Token": TOKEN}


@pytest.fixture
def env(tmp_path):
    clock = Clock()
    settings = Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, admin_token=TOKEN, trust_proxy=True)
    app = create_app(settings, FakeEngine(), clock=clock)
    with TestClient(app) as client:
        client.clock = clock
        yield client


def from_ip(ip, **headers):
    return {"X-Forwarded-For": ip, **headers}


# ---------------------------------------------------------------- 1. request size

def test_twenty_megabyte_parse_body_is_refused_fast(env):
    """The audit's 20 MB ``titles`` POST cost 14 s of CPU and 221 MB of heap; it is refused before it is read."""
    body = json.dumps({"text": "start calm", "titles": ["x" * 1000] * 20_000})
    assert len(body) > 20_000_000
    t0 = time.perf_counter()
    r = env.post("/api/parse", content=body, headers={"Content-Type": "application/json"})
    assert r.status_code == 413
    assert time.perf_counter() - t0 < 3.0


def test_every_json_route_refuses_a_body_over_64_kb_and_takes_a_normal_one(env):
    big = json.dumps({"preset": "dj", "hours": 1, "song_minutes": [3.0] * 20_000})
    assert len(big) > guards.JSON_BODY_MAX
    for path in ("/api/quote", "/api/parse", "/api/jobs/0123456789abcdef0123456789abcdef/withdraw", "/copyright"):
        assert env.post(path, content=big).status_code == 413, path
    ok = env.post("/api/parse", json={"text": "start calm, end high energy", "titles": ["01 Alpha.mp3", "02 Beta.mp3"]})
    assert ok.status_code == 200
    assert env.post("/api/quote", json={"preset": "dj", "hours": 1}).status_code == 200


def test_a_body_without_a_length_is_refused_on_the_json_routes(env):
    r = env.post("/api/parse", content=(b'{"text": ""}' for _ in range(1)), headers={"Content-Type": "application/json"})
    assert r.status_code == 411


def test_parse_fields_have_length_limits(env):
    assert env.post("/api/parse", json={"titles": ["x" * 513]}).status_code == 422
    assert env.post("/api/parse", json={"titles": ["a.mp3"] * 501}).status_code == 422
    assert env.post("/api/parse", json={"text": "x" * 10_001}).status_code == 422
    assert env.post("/api/parse", json={"titles": ["a.mp3"] * 250}).status_code == 200      # a full 250-song order


# ---------------------------------------------------------------- 4. admin brute force

def test_three_hundred_wrong_admin_tokens_lock_the_address_after_five(env):
    codes = [env.get("/api/admin/reviews", headers={"X-Admin-Token": f"guess-{i}"}).status_code for i in range(300)]
    assert codes[:5] == [403] * 5 and set(codes[5:]) == {429}
    r = env.get("/api/admin/reviews", headers=ADMIN)          # the right token is refused while locked
    assert r.status_code == 429 and 890 <= int(r.headers["Retry-After"]) <= 901


def test_lockout_ends_after_fifteen_minutes(env):
    for i in range(5):
        env.get("/api/admin/reviews", headers={"X-Admin-Token": f"guess-{i}"})
    assert env.get("/api/admin/reviews", headers=ADMIN).status_code == 429
    env.clock.t += 14 * 60
    assert env.get("/api/admin/reviews", headers=ADMIN).status_code == 429
    env.clock.t += 2 * 60
    assert env.get("/api/admin/reviews", headers=ADMIN).status_code == 200


def test_a_good_token_clears_the_count_and_other_addresses_are_not_locked(env):
    bad = {"X-Admin-Token": "nope"}
    for _ in range(4):
        env.get("/api/admin/reviews", headers=from_ip("203.0.113.5", **bad))
    assert env.get("/api/admin/reviews", headers=from_ip("203.0.113.5", **ADMIN)).status_code == 200
    for _ in range(4):
        env.get("/api/admin/reviews", headers=from_ip("203.0.113.5", **bad))
    assert env.get("/api/admin/reviews", headers=from_ip("203.0.113.5", **ADMIN)).status_code == 200
    for _ in range(5):
        env.get("/api/admin/reviews", headers=from_ip("203.0.113.9", **bad))
    assert env.get("/api/admin/reviews", headers=from_ip("203.0.113.9", **ADMIN)).status_code == 429
    assert env.get("/api/admin/reviews", headers=from_ip("203.0.113.5", **ADMIN)).status_code == 200


def test_the_lockout_is_logged_without_the_address_or_the_guess(env, caplog):
    with caplog.at_level(logging.INFO, logger="djai.jobs"):
        for i in range(6):
            env.get("/api/admin/reviews", headers=from_ip("203.0.113.77", **{"X-Admin-Token": f"secret-guess-{i}"}))
    lines = [json.loads(r.getMessage()) for r in caplog.records if "admin_lockout" in r.getMessage()]
    assert len(lines) == 1 and lines[0]["failures"] == 5 and lines[0]["minutes"] == 15
    assert "203.0.113.77" not in caplog.text and "secret-guess" not in caplog.text


def test_admin_routes_stay_shut_without_a_token(tmp_path):
    with TestClient(create_app(Settings(data_dir=tmp_path / "d", cleanup_interval_s=0), FakeEngine())) as c:
        assert {c.get("/api/admin/reviews", headers=ADMIN).status_code for _ in range(8)} == {404}


def test_token_compare():
    assert guards.tokens_equal("abc", "abc") and not guards.tokens_equal("abc", "abcd") and not guards.tokens_equal("", "x")


# ---------------------------------------------------------------- 5. production start

def ready(tmp_path, monkeypatch, **over):
    for k, v in {"DJAI_SMTP_HOST": "smtp.example.test", "DJAI_MAIL_FROM": "m@example.test"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("DJAI_MAIL_DRYRUN", raising=False)
    values = dict(data_dir=tmp_path, production=True, behind_cloudflare=True, hosting_provider="H", server_country="C",
                  email_provider="E", email_provider_country="C", public_url="https://mix.example.test",
                  admin_token="a" * ADMIN_TOKEN_MIN, trust_proxy=True)
    return Settings(**{**values, **over})


def test_a_fully_configured_production_start_is_accepted(tmp_path, monkeypatch):
    refuse_unready_production(ready(tmp_path, monkeypatch))


@pytest.mark.parametrize("over, needle", [
    ({"admin_token": ""}, "DJAI_ADMIN_TOKEN"),
    ({"admin_token": "a" * (ADMIN_TOKEN_MIN - 1)}, "DJAI_ADMIN_TOKEN"),
    ({"trust_proxy": False}, "DJAI_TRUST_PROXY=1"),
    ({"public_url": "http://mix.example.test"}, "DJAI_PUBLIC_URL starting with https://"),
])
def test_production_refuses_a_weak_or_missing_setting(tmp_path, monkeypatch, over, needle):
    with pytest.raises(RuntimeError) as err:
        refuse_unready_production(ready(tmp_path, monkeypatch, **over))
    assert needle in str(err.value)


def test_the_refusal_does_not_print_the_token(tmp_path, monkeypatch):
    with pytest.raises(RuntimeError) as err:
        refuse_unready_production(ready(tmp_path, monkeypatch, admin_token="short-secret", trust_proxy=False))
    assert "short-secret" not in str(err.value)


# ---------------------------------------------------------------- 3. /health

def test_health_reports_readiness_without_secrets(env):
    r = env.get("/health")
    body = r.json()
    assert set(body["checks"]) == {"worker", "data_dir_writable", "ffmpeg", "queue"}
    assert body["checks"]["worker"] and body["checks"]["data_dir_writable"] and body["checks"]["queue"]
    assert r.status_code == (200 if body["checks"]["ffmpeg"] else 503)          # a runner without ffmpeg says so
    assert env.get("/api/health").status_code == r.status_code
    assert TOKEN not in r.text and "smtp" not in r.text.lower()
    assert not (env.app.state.manager.data / f".health-{os.getpid()}").exists()


def test_health_is_503_without_ffmpeg(env, monkeypatch):
    monkeypatch.setattr(health.shutil, "which", lambda name: None)
    r = env.get("/health")
    assert r.status_code == 503 and r.json()["checks"]["ffmpeg"] is False and r.json()["ok"] is False


def test_health_is_503_when_the_data_dir_cannot_be_written(env, monkeypatch):
    def refuse(self, data):
        raise OSError("read-only file system")
    monkeypatch.setattr(Path, "write_bytes", refuse)
    r = env.get("/health")
    assert r.status_code == 503 and r.json()["checks"]["data_dir_writable"] is False
    assert "read-only" not in r.text


def test_health_is_503_when_a_running_job_has_gone_silent(env):
    manager = env.app.state.manager
    manager.current, manager._beat = "a" * 32, time.monotonic() - manager.settings.job_stall_s - 1
    try:
        r = env.get("/health")
        assert r.status_code == 503 and r.json()["checks"]["queue"] is False
    finally:
        manager.current = None


# ---------------------------------------------------------------- 2. the deploy files

CADDY = (ROOT / "deploy" / "Caddyfile").read_text(encoding="utf-8")


def test_caddyfile_headers_limits_and_admin_allow_list():
    for needle in ("Strict-Transport-Security", "X-Content-Type-Options nosniff", "Referrer-Policy no-referrer",
                   "frame-ancestors 'none'", "max_size 64KB", "max_size 8100MiB", "/api/admin/*",
                   "DJAI_ADMIN_ALLOW_IPS", "trusted_proxies static", "client_ip_headers CF-Connecting-IP"):
        assert needle in CADDY, needle
    assert CADDY.count("max_size 8100MiB") == 1 and "path /api/jobs" in CADDY      # the big limit, upload path only
    assert not re.search(r"^\s*log\b", CADDY.split("\n}\n", 1)[1], re.M)           # no access log in the site block


def test_caddyfile_trusts_exactly_the_cloudflare_ranges_the_app_trusts():
    ranges = [ln.strip() for ln in (ROOT / "src/djai/lean/web/cloudflare_ips.txt").read_text().splitlines()
              if ln.strip() and not ln.startswith("#")]
    line = next(ln for ln in CADDY.splitlines() if "trusted_proxies static" in ln)
    assert line.split()[2:] == ranges


def test_csp_allows_what_the_order_page_uses_and_nothing_remote():
    csp = re.search(r'Content-Security-Policy\s+"([^"]+)"', CADDY).group(1)
    directives = {d.split()[0]: d.split()[1:] for d in csp.split(";") if d.strip()}
    page = (ROOT / "src/djai/lean/web/static/index.html").read_text(encoding="utf-8")
    assert "<script src=" not in page and "'unsafe-inline'" in directives["script-src"]      # inline script, no CDN
    assert "'unsafe-inline'" in directives["style-src"] and "blob:" in directives["media-src"]
    assert directives["default-src"] == ["'none'"] and directives["frame-ancestors"] == ["'none'"]
    assert not re.search(r"https?:", csp)


def test_dockerfile_installs_no_demucs_and_checks_health():
    text = (ROOT / "deploy" / "Dockerfile").read_text(encoding="utf-8")
    assert not re.search(r'^\s*"?demucs', text, re.M)
    assert "TORCH_INDEX=https://download.pytorch.org/whl/cpu" in text and "/health" in text
