"""tools/ops/stripe_setup.py with a fake Stripe HTTP layer and a fake `az`. No network, no keys.

The rule under test above all: neither key nor the webhook signing secret ever reaches stdout, stderr, the step
summary or the report artifact. Run: python -m pytest tests/test_ops_stripe_setup.py
"""
import io
import json
import re
import sys
import urllib.error
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools" / "ops"))
import stripe_setup as S  # noqa: E402

SETUP_KEY = "rk_live_SETUPKEYdoNotPrint0123456789"
RUNTIME_KEY = "rk_live_RUNTIMEKEYdoNotPrint987654"
WHSEC = "whsec_SIGNINGSECRETdoNotPrint_abcdef"
AZ_REAL = "whsec_AZUREREALVALUEdoNotPrint_123456"
AZ_PLACEHOLDER = "whsec_placeholder_stripe_setup_has_not_run_0123456789abcdef"
URL = S.DEFAULT_URL


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeStripe:
    """urlopen stand-in holding webhook endpoints in memory, Stripe-shaped."""

    def __init__(self, endpoints=(), fail=None):
        self.eps = {e["id"]: dict(e) for e in endpoints}
        self.calls, self.n, self.fail = [], 0, fail or {}

    def __call__(self, req, timeout=None):
        method, url = req.get_method(), req.full_url
        path = urllib.parse.urlparse(url).path
        body = urllib.parse.parse_qs(req.data.decode()) if req.data else {}
        assert req.get_header("Authorization") == f"Bearer {SETUP_KEY}"
        self.calls.append((method, path, body))
        if (method, path) in self.fail:
            code, msg = self.fail[(method, path)]
            err = json.dumps({"error": {"type": "invalid_request_error", "code": "x", "message": msg}}).encode()
            raise urllib.error.HTTPError(url, code, "err", {}, io.BytesIO(err))
        keys = sorted((k for k in body if k.startswith("enabled_events[")), key=lambda k: int(re.search(r"\d+", k).group()))
        events = [body[k][0] for k in keys]
        if method == "GET" and path == "/v1/webhook_endpoints":
            return Resp(json.dumps({"data": list(self.eps.values()), "has_more": False}).encode())
        if method == "POST" and path == "/v1/webhook_endpoints":
            self.n += 1
            ep = {"id": f"we_new{self.n}", "url": body["url"][0], "status": "enabled", "enabled_events": events,
                  "api_version": body.get("api_version", [None])[0], "livemode": True}
            self.eps[ep["id"]] = ep
            return Resp(json.dumps({**ep, "secret": WHSEC}).encode())
        if method == "POST" and path.startswith("/v1/webhook_endpoints/"):
            ep = self.eps[path.rsplit("/", 1)[1]]
            ep["enabled_events"] = events
            if body.get("disabled") == ["false"]:
                ep["status"] = "enabled"
            return Resp(json.dumps(ep).encode())
        if method == "DELETE":
            self.eps.pop(path.rsplit("/", 1)[1])
            return Resp(json.dumps({"deleted": True}).encode())
        raise AssertionError((method, path))


class FakeAz:
    """subprocess.run stand-in for `az containerapp ...`."""

    def __init__(self, secrets=("stripe-secret-key",), set_ok=True, readable=True, restart_ok=True, value=AZ_REAL):
        self.secrets, self.set_ok, self.readable, self.restart_ok = set(secrets), set_ok, readable, restart_ok
        self.value = value          # what `secret show` returns for stripe-webhook-secret
        self.calls, self.stored = [], None

    def __call__(self, args, input=None, **kw):
        self.calls.append((args, input))
        assert all(WHSEC not in a for a in args), "the secret must never be on a command line"
        out, rc = "", 0
        if args[2:4] == ["secret", "list"]:
            out, rc = "\n".join(sorted(self.secrets)), 0 if self.readable else 1
        elif args[2:4] == ["secret", "show"]:
            assert "--secret-name" in args and "value" in args
            out = self.value + "\n"
        elif args[2:4] == ["secret", "set"]:
            assert f"{S.AZ_SECRET}=@-" in args
            rc = 0 if self.set_ok else 1
            if self.set_ok:
                self.secrets.add(S.AZ_SECRET)
                self.stored = input
        elif args[2:4] == ["revision", "list"]:
            out = "sonobolt-web--rev1\n"
        elif args[2:4] == ["revision", "restart"]:
            rc = 0 if self.restart_ok else 1
        return type("R", (), {"returncode": rc, "stdout": out, "stderr": "boom" if rc else ""})()


def endpoint(eid="we_old", url=URL, events=S.REQUIRED_EVENTS, status="enabled"):
    return {"id": eid, "url": url, "status": status, "enabled_events": list(events), "api_version": "2026-09-30.endive",
            "livemode": True}


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("STRIPE_SETUP_KEY", SETUP_KEY)
    monkeypatch.delenv("DJAI_STRIPE_SECRET_KEY", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    return tmp_path


def run(env, mode="check", confirm="", fake=None, az=None, azure="true"):
    fake = fake if fake is not None else FakeStripe()
    az = az if az is not None else FakeAz()
    rc = S.main([mode, "--confirm", confirm, "--azure", azure, "--out", str(env / "out")],
                stripe=S.Stripe(SETUP_KEY, opener=fake), azure=S.Azure(run=az))
    report = json.loads((env / "out" / "report.json").read_text())
    return rc, report, fake, az


def assert_nothing_secret(env, capsys, allow_mask=False):
    out = capsys.readouterr()
    text = out.out + out.err
    files = (env / "summary.md").read_text() + (env / "out" / "report.json").read_text()
    for s in (SETUP_KEY, RUNTIME_KEY, WHSEC, AZ_REAL, AZ_PLACEHOLDER):
        assert s not in files
        lines = [ln for ln in text.splitlines() if s in ln]
        if allow_mask and s == WHSEC:
            assert all(ln == f"::add-mask::{WHSEC}" for ln in lines) and len(lines) <= 1
        elif allow_mask and s in (AZ_REAL, AZ_PLACEHOLDER):
            assert all(ln == f"::add-mask::{s}" for ln in lines)
        else:
            assert not lines, s


# ------------------------------------------------------------------ the app's own names
def test_required_events_and_path_are_the_apps():
    src = (ROOT / "src/djai/lean/web/payments.py").read_text()
    handled = set(re.findall(r'kind == "([a-z_.]+)"', src))
    assert handled == set(S.REQUIRED_EVENTS)
    assert f'"{S.WEBHOOK_PATH}"' in (ROOT / "src/djai/lean/web/routes/payments.py").read_text()
    bicep = (ROOT / "infra/modules/apps.bicep").read_text()
    assert f"name: '{S.AZ_SECRET}'" in bicep and f"'DJAI_STRIPE_WEBHOOK_SECRET', secretRef: '{S.AZ_SECRET}'" in bicep
    assert S.API_VERSION == "2026-09-30.endive"          # imported from payments (PYTHONPATH=src)


def test_key_classes_never_more_than_the_prefix():
    assert [S.key_class(k) for k in ("sk_live_x", "rk_live_x", "sk_test_x", "rk_test_x", "", None, "pk_live_x")] == [
        "sk_live", "rk_live", "sk_test", "rk_test", "absent", "absent", "unrecognised"]
    assert S.runtime_key_report("rk_live_abc")["production_accepts"] is True
    bad = S.runtime_key_report("sk_test_abc")
    assert bad["production_accepts"] is False and bad["rule"] == "payments.key_problems" and "live" in bad["problems"][0]
    assert S.runtime_key_report("")["present"] is False


def test_form_encoding_lists():
    assert S.form({"enabled_events": ["a", "b"], "disabled": False, "x": None, "m": {"app": "s"}}) == [
        ("enabled_events[0]", "a"), ("enabled_events[1]", "b"), ("disabled", "false"), ("m[app]", "s")]


# ------------------------------------------------------------------ check
def test_check_without_endpoints(env, capsys, monkeypatch):
    monkeypatch.setenv("DJAI_STRIPE_SECRET_KEY", RUNTIME_KEY)
    rc, rep, fake, az = run(env)
    assert rc == 0 and rep["verdict"] == "no endpoint for the URL" and "create-webhook" in rep["next"]
    assert rep["setup_key_class"] == "rk_live" and rep["runtime_key"]["class"] == "rk_live"
    assert rep["runtime_key"]["production_accepts"] is True
    assert [c[0] for c in fake.calls] == ["GET"]          # check only reads
    assert all(c[0][2:4] == ["secret", "list"] for c in az.calls)
    assert_nothing_secret(env, capsys)


def test_check_correct_endpoint_and_secret_in_azure(env, capsys):
    rc, rep, fake, az = run(env, fake=FakeStripe([endpoint(), endpoint("we_other", url="https://x.example/hook")]),
                            az=FakeAz(secrets=("stripe-webhook-secret",)))
    assert rc == 0 and rep["verdict"] == "correct endpoint exists" and rep["azure_secret"] is True
    assert rep["next"].startswith("nothing to do")
    assert [e["for_target_url"] for e in rep["endpoints"]] == [True, False]
    assert "| we_old | https://app.sonobolt.com/api/stripe/webhook | enabled |" in (env / "summary.md").read_text()
    assert_nothing_secret(env, capsys)


def test_check_correct_endpoint_but_no_secret_in_azure_says_roll(env, capsys):
    rc, rep, *_ = run(env, fake=FakeStripe([endpoint()]))
    assert rep["azure_secret"] is False and rep["azure_secret_state"] == "absent" and "create-webhook" in rep["next"]


def test_check_placeholder_in_azure_says_create_webhook(env, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    rc, rep, fake, az = run(env, fake=FakeStripe([endpoint()]),
                            az=FakeAz(secrets=("stripe-webhook-secret",), value=AZ_PLACEHOLDER))
    assert rc == 0 and rep["azure_secret_state"] == "placeholder" and rep["azure_secret"] is False
    assert "placeholder" in rep["next"] and "run mode create-webhook" in rep["next"]
    assert "placeholder in Azure" in (env / "summary.md").read_text()
    assert [c[0] for c in fake.calls] == ["GET"]
    assert len([c for c in az.calls if c[0][2:4] == ["secret", "show"]]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert [ln for ln in lines if AZ_PLACEHOLDER in ln] == [f"::add-mask::{AZ_PLACEHOLDER}"]    # masked, never shown


def test_check_wrong_events_and_test_runtime_key(env, capsys, monkeypatch):
    monkeypatch.setenv("DJAI_STRIPE_SECRET_KEY", "sk_test_" + "z" * 20)
    rc, rep, *_ = run(env, fake=FakeStripe([endpoint(events=S.REQUIRED_EVENTS[:2] + ("charge.refunded",))]), azure="false")
    assert rc == 0 and rep["verdict"].startswith("endpoint for the URL has other events")
    assert rep["runtime_key"]["production_accepts"] is False and "warning" in rep          # live setup, test runtime
    assert rep["azure_secret"] is None
    assert "sk_test_zzz" not in capsys.readouterr().out


def test_check_refuses_without_setup_key(env, capsys, monkeypatch):
    monkeypatch.delenv("STRIPE_SETUP_KEY")
    rc, rep, fake, _ = run(env)
    assert rc == 2 and "STRIPE_SETUP_KEY" in rep["refused"] and fake.calls == []


def test_stripe_error_message_is_never_printed(env, capsys):
    fake = FakeStripe(fail={("GET", "/v1/webhook_endpoints"): (401, f"Invalid API Key provided: {SETUP_KEY}")})
    rc, rep, *_ = run(env, fake=fake)
    assert rc == 1 and rep["stripe_error"] == "stripe 401 invalid_request_error x"
    assert_nothing_secret(env, capsys)


# ------------------------------------------------------------------ create-webhook
def test_create_needs_confirm_and_azure(env, capsys):
    rc, rep, fake, _ = run(env, "create-webhook", confirm="yes")
    assert rc == 2 and "confirm" in rep["refused"] and fake.calls == []
    rc, rep, fake, _ = run(env, "create-webhook", confirm="create-webhook", azure="false")
    assert rc == 2 and "Azure" in rep["refused"] and fake.calls == []
    rc, rep, fake, _ = run(env, "create-webhook", confirm="create-webhook", az=FakeAz(readable=False))
    assert rc == 2 and fake.calls == []


def test_create_new_endpoint_stores_secret_in_azure_and_restarts(env, capsys):
    rc, rep, fake, az = run(env, "create-webhook", confirm="create-webhook")
    assert rc == 0 and rep["verdict"] == "correct endpoint exists" and rep["azure_secret"] is True
    assert az.stored == WHSEC                                     # handed over on stdin only
    post = [c for c in fake.calls if c[0] == "POST"][0][2]
    assert post["url"] == [URL] and post["api_version"] == ["2026-09-30.endive"]
    assert sorted(v[0] for k, v in post.items() if k.startswith("enabled_events")) == sorted(S.REQUIRED_EVENTS)
    assert [c[0][2:4] for c in az.calls if c[0][2] == "revision"] == [["revision", "list"], ["revision", "restart"]]
    assert list(fake.eps) == ["we_new1"]
    assert_nothing_secret(env, capsys)


def test_create_in_actions_masks_first_and_prints_nothing_else(env, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    rc, *_ = run(env, "create-webhook", confirm="create-webhook")
    assert rc == 0
    assert_nothing_secret(env, capsys, allow_mask=True)


def test_create_is_idempotent(env, capsys):
    rc, rep, fake, az = run(env, "create-webhook", confirm="create-webhook", fake=FakeStripe([endpoint()]),
                            az=FakeAz(secrets=("stripe-webhook-secret",)))
    assert rc == 0 and [c[0] for c in fake.calls] == ["GET"] and az.stored is None
    assert "nothing changed" in rep["actions"][0]


def test_create_with_correct_endpoint_but_placeholder_secret_rolls(env, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    az = FakeAz(secrets=("stripe-webhook-secret",), value=AZ_PLACEHOLDER)
    rc, rep, fake, az = run(env, "create-webhook", confirm="create-webhook", fake=FakeStripe([endpoint()]), az=az)
    assert rc == 0 and az.stored == WHSEC and list(fake.eps) == ["we_new1"]
    assert [c[0] for c in fake.calls] == ["GET", "POST", "DELETE"]          # new endpoint first, old one last
    assert "rolling we_old" in rep["actions"][0] and rep["azure_secret_state"] == "real"
    assert any(c[0][2:4] == ["revision", "restart"] for c in az.calls)
    assert_nothing_secret(env, capsys, allow_mask=True)


def test_create_with_correct_endpoint_and_absent_secret_rolls(env, capsys):
    rc, rep, fake, az = run(env, "create-webhook", confirm="create-webhook", fake=FakeStripe([endpoint()]))
    assert rc == 0 and az.stored == WHSEC and list(fake.eps) == ["we_new1"]
    assert_nothing_secret(env, capsys)


def test_create_with_real_secret_and_correct_endpoint_changes_nothing(env, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    rc, rep, fake, az = run(env, "create-webhook", confirm="create-webhook", fake=FakeStripe([endpoint()]),
                            az=FakeAz(secrets=("stripe-webhook-secret",)))
    assert rc == 0 and [c[0] for c in fake.calls] == ["GET"] and az.stored is None
    assert "nothing changed" in rep["actions"][0] and rep["azure_secret_state"] == "real"
    assert_nothing_secret(env, capsys, allow_mask=True)


def test_create_updates_wrong_events_and_disabled(env, capsys):
    fake = FakeStripe([endpoint(events=("payment_intent.canceled",), status="disabled")])
    rc, rep, fake, az = run(env, "create-webhook", confirm="create-webhook", fake=fake,
                            az=FakeAz(secrets=("stripe-webhook-secret",)))
    assert rc == 0 and az.stored is None
    ep = fake.eps["we_old"]
    assert sorted(ep["enabled_events"]) == sorted(S.REQUIRED_EVENTS) and ep["status"] == "enabled"
    assert rep["next"].startswith("nothing to do")


def test_create_rolls_back_when_azure_refuses(env, capsys):
    rc, rep, fake, az = run(env, "create-webhook", confirm="create-webhook", az=FakeAz(set_ok=False))
    assert rc == 1 and fake.eps == {} and az.stored is None
    assert [c[0] for c in fake.calls] == ["GET", "POST", "DELETE"]
    assert_nothing_secret(env, capsys)


def test_create_refuses_several_endpoints(env, capsys):
    rc, rep, fake, _ = run(env, "create-webhook", confirm="create-webhook",
                           fake=FakeStripe([endpoint("we_a"), endpoint("we_b")]))
    assert rc == 2 and [c[0] for c in fake.calls] == ["GET"] and "roll-webhook-secret" in rep["next"]


def test_restart_failure_is_reported(env, capsys):
    rc, rep, fake, az = run(env, "create-webhook", confirm="create-webhook", az=FakeAz(restart_ok=False))
    assert rc == 1 and az.stored == WHSEC and "restart failed" in rep["actions"][-1]
    assert_nothing_secret(env, capsys)


# ------------------------------------------------------------------ roll-webhook-secret
def test_roll_creates_stores_restarts_then_deletes_old(env, capsys):
    fake = FakeStripe([endpoint("we_a"), endpoint("we_b", events=("payment_intent.canceled",))])
    rc, rep, fake, az = run(env, "roll-webhook-secret", confirm="roll-webhook-secret", fake=fake)
    assert rc == 0 and list(fake.eps) == ["we_new1"] and az.stored == WHSEC
    order = [c[0] for c in fake.calls]
    assert order == ["GET", "POST", "DELETE", "DELETE"]
    assert any(c[0][2:4] == ["revision", "restart"] for c in az.calls)
    assert_nothing_secret(env, capsys)


def test_another_apps_endpoint_on_the_same_account_is_never_touched(env, capsys):
    """The Stripe account also serves another business: an endpoint at any other URL is left exactly as it is."""
    other = endpoint("we_other", url="https://other-app.example.com/stripe_webhook", events=("checkout.session.completed",))
    for mode, confirm in (("create-webhook", "create-webhook"), ("roll-webhook-secret", "roll-webhook-secret")):
        fake = FakeStripe([other, endpoint("we_a")])
        rc, rep, fake, az = run(env, mode, confirm=confirm, fake=fake, az=FakeAz(value=AZ_PLACEHOLDER))
        assert rc == 0 and fake.eps["we_other"] == other
        assert all(c[1] != "/v1/webhook_endpoints/we_other" for c in fake.calls)
    capsys.readouterr()


def test_roll_keeps_old_endpoint_when_azure_refuses(env, capsys):
    rc, rep, fake, az = run(env, "roll-webhook-secret", confirm="roll-webhook-secret",
                            fake=FakeStripe([endpoint("we_a")]), az=FakeAz(set_ok=False))
    assert rc == 1 and list(fake.eps) == ["we_a"]
    assert_nothing_secret(env, capsys)


def test_roll_needs_its_own_confirm(env, capsys):
    rc, rep, fake, _ = run(env, "roll-webhook-secret", confirm="create-webhook")
    assert rc == 2 and fake.calls == []


def test_bad_url_refused(env):
    assert S.main(["check", "--url", "http://app.sonobolt.com/api/stripe/webhook", "--out", str(env / "o")]) == 2
