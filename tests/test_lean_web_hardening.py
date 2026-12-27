"""Launch hardening from the production audit (docs/PRODUCTION-READINESS.md): request size limits, admin lockout,
the production start check, /health, and the deploy files. Engine mocked."""
from __future__ import annotations

import json
import logging
import re
import threading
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
    big = json.dumps({"song_seconds": [180.0] * 20_000})
    assert len(big) > guards.JSON_BODY_MAX
    for path in ("/api/quote", "/api/parse", "/api/jobs/0123456789abcdef0123456789abcdef/withdraw", "/copyright"):
        assert env.post(path, content=big).status_code == 413, path
    ok = env.post("/api/parse", json={"text": "start calm, end high energy", "titles": ["01 Alpha.mp3", "02 Beta.mp3"]})
    assert ok.status_code == 200
    assert env.post("/api/quote", json={"song_seconds": [180.0, 200.0]}).status_code == 200


def test_a_body_without_a_length_is_refused_on_the_json_routes(env):
    r = env.post("/api/parse", content=(b'{"text": ""}' for _ in range(1)), headers={"Content-Type": "application/json"})
    assert r.status_code == 411


def test_chunked_encoding_cannot_hide_behind_a_short_content_length(env):
    """Reproduced on live uvicorn: ``Content-Length: 5`` plus ``Transfer-Encoding: chunked`` let 170 KB through."""
    lie = {"Content-Length": "5", "Transfer-Encoding": "chunked", "Content-Type": "application/json"}
    for path in ("/api/parse", "/api/quote", "/copyright", "/api/jobs"):
        assert env.post(path, content=b"x" * 170_000, headers=lie).status_code == 411, path
    assert env.post("/api/jobs", content=b"x", headers={"Transfer-Encoding": "chunked"}).status_code == 411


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
    for k, v in {"DJAI_SMTP_HOST": "smtp.example.test", "DJAI_MAIL_FROM": "m@example.test",
                 "DJAI_CLAMD": "127.0.0.1:3310"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("DJAI_MAIL_DRYRUN", raising=False)
    values = dict(data_dir=tmp_path, production=True, behind_cloudflare=True, hosting_provider="H", server_country="C",
                  email_provider="E", email_provider_country="C", public_url="https://mix.example.test",
                  admin_token="a" * ADMIN_TOKEN_MIN, trust_proxy=True, alert_email="ops@example.test",
                  stripe_secret_key="sk_live_" + "x" * 20, stripe_webhook_secret="whsec_" + "x" * 20)
    return Settings(**{**values, **over})


def test_a_fully_configured_production_start_is_accepted(tmp_path, monkeypatch):
    refuse_unready_production(ready(tmp_path, monkeypatch))


def test_a_card_hold_must_outlast_the_longest_job_review_and_email_retries():
    """The 7 day check itself (production's 48 h and 24 h limits keep it true, so it is tested on its own)."""
    from djai.lean.web import payments
    assert payments.hold_window_problems(Settings(max_job_age_hours=24, mail_hold_hours=24, retention_hours=120)) == []          # exactly 7 days
    assert payments.hold_window_problems(Settings(max_job_age_hours=24, mail_hold_hours=24, retention_hours=121))
    assert payments.hold_window_problems(Settings(max_job_age_hours=96, mail_hold_hours=72, retention_hours=24))          # the old defaults: 192 h


@pytest.mark.parametrize("over, needle", [
    ({"admin_token": ""}, "DJAI_ADMIN_TOKEN"),
    ({"admin_token": "a" * (ADMIN_TOKEN_MIN - 1)}, "DJAI_ADMIN_TOKEN"),
    ({"trust_proxy": False}, "DJAI_TRUST_PROXY=1"),
    ({"public_url": "http://mix.example.test"}, "DJAI_PUBLIC_URL starting with https://"),
    ({"stripe_secret_key": ""}, "DJAI_STRIPE_SECRET_KEY"),
    ({"stripe_secret_key": "sk_test_" + "x" * 20}, "test key is refused in production"),
    ({"stripe_secret_key": "rk_test_" + "x" * 20}, "test key is refused in production"),
    ({"stripe_webhook_secret": ""}, "DJAI_STRIPE_WEBHOOK_SECRET"),
    ({"retention_hours": 150}, "must be at most 168"),          # 24 + 150
    ({"retention_hours": 145}, "must be at most 168"),          # 24 + 145: one hour over the card hold
    ({"mail_hold_hours": 25}, "of at most 48"),          # 24 + 25: a mix and its songs live 48 h at most
    ({"mail_hold_hours": 72}, "of at most 48"),          # the old default
    ({"retention_hours": 25}, "DJAI_RETENTION_HOURS of at most 24"),
    ({"max_job_age_hours": 25}, "DJAI_MAX_JOB_AGE_HOURS of at most 24"),          # the owner's rule: 24 hours
    ({"max_job_age_hours": 96}, "DJAI_MAX_JOB_AGE_HOURS of at most 24"),          # the old default
    ({"alert_email": ""}, "DJAI_ALERT_EMAIL"),
    ({"alert_email": "not-an-address"}, "DJAI_ALERT_EMAIL"),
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

def test_public_health_is_only_ok_or_not(env):
    r = env.get("/health")
    assert r.json() == ({"ok": True} if r.status_code == 200 else {"ok": False})          # 503 on a runner without ffmpeg
    assert env.get("/api/health").status_code == r.status_code
    assert TOKEN not in r.text


def test_admin_health_has_the_checks_and_needs_the_token(env):
    assert env.get("/api/admin/health").status_code == 403
    body = env.get("/api/admin/health", headers=ADMIN).json()
    assert set(body["checks"]) == {"worker", "data_dir_writable", "ffmpeg", "queue"}
    assert body["checks"]["worker"] and body["checks"]["data_dir_writable"] and body["checks"]["queue"]
    assert set(body) == {"ok", "running", "queued", "disk_ok", "mail_ok", "checks"}
    assert TOKEN not in json.dumps(body) and "smtp" not in json.dumps(body).lower()
    assert not list(env.app.state.manager.data.glob(".health-*"))


def test_health_is_503_without_ffmpeg(env, monkeypatch):
    monkeypatch.setattr(health.shutil, "which", lambda name: None)
    assert env.get("/health").status_code == 503
    body = env.get("/api/admin/health", headers=ADMIN).json()
    assert body["checks"]["ffmpeg"] is False and body["ok"] is False


def test_health_is_503_when_the_data_dir_cannot_be_written(env, monkeypatch):
    def refuse(*a, **k):
        raise OSError("read-only file system")
    monkeypatch.setattr(health.tempfile, "mkstemp", refuse)
    assert env.get("/health").status_code == 503
    r = env.get("/api/admin/health", headers=ADMIN)
    assert r.json()["checks"]["data_dir_writable"] is False and "read-only" not in r.text


def test_health_is_503_when_a_running_job_has_gone_silent(env):
    manager = env.app.state.manager
    manager.current, manager._beat = "a" * 32, time.monotonic() - manager.settings.job_stall_s - 1
    try:
        assert env.get("/health").status_code == 503
        assert env.get("/api/admin/health", headers=ADMIN).json()["checks"]["queue"] is False
    finally:
        manager.current = None


def test_concurrent_probes_do_not_fail_each_other(tmp_path):
    """The probe file was named per process: 8 threads gave 56% false 503s."""
    results = []

    def probe():
        results.extend(health.data_dir_writable(tmp_path) for _ in range(200))
    threads = [threading.Thread(target=probe) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(results) == 1600 and all(results) and not list(tmp_path.glob(".health-*"))


def test_the_disk_write_and_ffmpeg_lookup_are_cached(env, monkeypatch):
    asked = []
    real = health.shutil.which
    monkeypatch.setattr(health.shutil, "which", lambda name: asked.append(name) or real(name))
    probe = health.Readiness(env.app.state.manager, env.app.state.settings, cache_s=5.0)
    for _ in range(20):
        probe.check()
    assert asked == ["ffmpeg"]


# ---------------------------------------------------------------- 2. the deploy files

CADDY = (ROOT / "deploy" / "Caddyfile").read_text(encoding="utf-8")


def test_caddyfile_headers_limits_and_admin_allow_list():
    for needle in ("Strict-Transport-Security", "X-Content-Type-Options nosniff", "Referrer-Policy no-referrer",
                   "X-Frame-Options DENY", "max_size 64KiB", "max_size 8100MiB", "/api/admin/*",
                   "DJAI_ADMIN_ALLOW_IPS", "trusted_proxies static", "client_ip_headers CF-Connecting-IP"):
        assert needle in CADDY, needle
    assert CADDY.count("max_size 8100MiB") == 1 and "path /api/jobs" in CADDY      # the big limit, upload path only
    assert not re.search(r"^\s*log\b", CADDY.split("\n}\n", 1)[1], re.M)           # no access log in the site block


def test_caddy_answers_a_body_declared_over_64_kib_itself():
    """Proxied, the app's early 413 raced with ``max_size`` and a client could get a 502 (seen in CI, 23 Dec 2026)."""
    too_large = re.compile(re.search(r"@too_large header_regexp Content-Length (\S+)", CADDY).group(1))
    limit = 64 * 1024
    for size in (0, 9, 999, 9999, 59999, 64999, 65499, 65529, limit - 1, limit):
        assert not too_large.match(str(size)), size
    for size in (limit + 1, 65539, 65540, 65600, 66000, 69999, 70000, 99999, 100000, 8100 * 2 ** 20):
        assert too_large.match(str(size)), size
    assert CADDY.index("handle @upload") < CADDY.index("handle @too_large") < CADDY.index("max_size 64KiB")


def test_caddyfile_trusts_exactly_the_cloudflare_ranges_the_app_trusts():
    ranges = [ln.strip() for ln in (ROOT / "src/djai/lean/web/cloudflare_ips.txt").read_text().splitlines()
              if ln.strip() and not ln.startswith("#")]
    line = next(ln for ln in CADDY.splitlines() if "trusted_proxies static" in ln)
    assert line.split()[2:] == ranges


def test_caddy_sets_no_csp_because_the_app_owns_it():
    """Two policies with different script hashes would block the page: the app's is the only one."""
    directives = [ln for ln in CADDY.splitlines() if not ln.strip().startswith("#")]
    assert not any("Content-Security-Policy" in ln for ln in directives)


def test_caddy_error_log_drops_addresses_uri_and_headers():
    glob = CADDY.split("\n}\n", 1)[0]
    for field in ("request>uri", "request>headers", "request>remote_ip", "request>client_ip"):
        assert f"{field} delete" in glob, field


def test_dockerfile_base_image_is_pinned_by_patch_distro_and_digest():
    text = (ROOT / "deploy" / "Dockerfile").read_text(encoding="utf-8")
    assert re.search(r"^FROM python:3\.11\.\d+-slim-[a-z]+@sha256:[0-9a-f]{64}$", text, re.M)


def test_dockerfile_installs_no_demucs_and_checks_health():
    text = (ROOT / "deploy" / "Dockerfile").read_text(encoding="utf-8")
    assert not re.search(r'^\s*"?demucs', text, re.M)
    assert "TORCH_INDEX=https://download.pytorch.org/whl/cpu" in text and "/health" in text
