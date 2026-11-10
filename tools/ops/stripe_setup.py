#!/usr/bin/env python3
"""Stripe webhook setup, run by .github/workflows/stripe-setup.yml so no session ever holds a Stripe key.

The workflow alone holds STRIPE_SETUP_KEY (GitHub environment `azure-production`). This file never prints a key or a
signing secret, nor a raw Stripe answer or error message (a Stripe error message can quote part of the key): only key
prefix classes, endpoint ids, URLs, statuses and event names. Standard library only.

Modes
  check (default)        key mode, the webhook endpoints, whether one for the app's URL has exactly the app's events,
                         the runtime key's class (if DJAI_STRIPE_SECRET_KEY reaches the job), and whether the Container
                         App holds the secret `stripe-webhook-secret` (names only, when Azure is logged in).
  create-webhook         needs --confirm create-webhook and a working Azure login. Idempotent: a correct endpoint is
                         left alone; an endpoint for the URL with other events (or disabled) is updated; else a new one
                         is created, its signing secret goes straight into the Container App and the active revisions
                         restart. If Azure refuses the secret, the new endpoint is deleted again.
  roll-webhook-secret    needs --confirm roll-webhook-secret and Azure. Stripe returns an endpoint's secret only when it
                         is created, and its API has no call to roll it (the Dashboard's "Roll secret" button has no API
                         twin), so: create a new endpoint, put its secret into Azure, restart, then delete the old
                         endpoint(s) for the URL. Create-first means no moment without an endpoint; events the old one
                         sends meanwhile fail signature checks and Stripe retries them until it is deleted.

Exit codes: 0 done (or nothing to do), 1 failed, 2 refused (input or precondition).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from types import SimpleNamespace

# Read from the app (tests/test_ops_stripe_setup.py checks them against src/djai/lean/web/payments.py and its route).
REQUIRED_EVENTS = ("checkout.session.expired", "payment_intent.amount_capturable_updated", "payment_intent.canceled")
WEBHOOK_PATH = "/api/stripe/webhook"
DEFAULT_URL = "https://app.sonobolt.com" + WEBHOOK_PATH
# infra/modules/apps.bicep: secret `stripe-webhook-secret` -> env DJAI_STRIPE_WEBHOOK_SECRET in the web container.
AZ_APP, AZ_GROUP, AZ_SECRET = "sonobolt-web", "sonobolt-uae", "stripe-webhook-secret"
API = "https://api.stripe.com"
KEY_CLASSES = ("sk_live", "rk_live", "sk_test", "rk_test")
CONFIRM = {"create-webhook": "create-webhook", "roll-webhook-secret": "roll-webhook-secret"}

try:        # pure module (stdlib only); the workflow sets PYTHONPATH=src
    from djai.lean.web import payments as _payments
    API_VERSION = _payments.API_VERSION
except Exception:        # noqa: BLE001 - the tool still works without the app's code
    _payments = None
    API_VERSION = None


class StripeError(Exception):
    """A refused or failed Stripe call. Keeps status, error type and code only, never Stripe's message."""

    def __init__(self, status: int, kind: str = "", code: str = ""):
        super().__init__(f"stripe {status} {kind} {code}".strip())
        self.status, self.kind, self.code = status, kind, code


def key_class(key: str | None) -> str:
    """`sk_live`, `rk_live`, `sk_test`, `rk_test`, `absent` or `unrecognised`. Never more of the key than that."""
    if not key:
        return "absent"
    for c in KEY_CLASSES:
        if key.startswith(c + "_"):
            return c
    return "unrecognised"


def runtime_key_report(key: str | None) -> dict:
    """What production would say about DJAI_STRIPE_SECRET_KEY, by payments.key_problems where importable."""
    cls = key_class(key)
    if cls == "absent":
        return {"present": False, "class": cls, "production_accepts": None, "problems": [], "rule": None}
    if _payments is not None:
        # a placeholder webhook secret, so only the key's own problems are listed
        settings = SimpleNamespace(stripe_secret_key=key, stripe_webhook_secret="whsec_placeholder", production=True)
        problems = [p for p in _payments.key_problems(settings) if "WEBHOOK" not in p]
        rule = "payments.key_problems"
    else:
        problems = [] if cls in ("sk_live", "rk_live") else ["not a live key (sk_live_ or rk_live_)"]
        rule = "prefix rule (payments.key_problems not importable)"
    return {"present": True, "class": cls, "production_accepts": not problems, "problems": problems, "rule": rule}


def form(params: dict, prefix: str = "") -> list[tuple[str, str]]:
    """Stripe's form encoding: {"a": ["x", "y"]} -> a[0]=x&a[1]=y; nested dicts as a[b]=c."""
    out = []
    for k, v in params.items():
        name = f"{prefix}[{k}]" if prefix else str(k)
        if isinstance(v, dict):
            out += form(v, name)
        elif isinstance(v, (list, tuple)):
            out += form({str(i): x for i, x in enumerate(v)}, name)
        elif v is not None:
            out.append((name, str(v).lower() if isinstance(v, bool) else str(v)))
    return out


class Stripe:
    """The few calls this tool makes. `opener` is urllib.request.urlopen; tests pass a fake."""

    def __init__(self, key: str, opener=None):
        self._key = key
        self._open = opener or urllib.request.urlopen

    def call(self, method: str, path: str, params: dict | None = None) -> dict:
        data, url = None, API + path
        if params and method == "GET":
            url += "?" + urllib.parse.urlencode(form(params))
        elif params:
            data = urllib.parse.urlencode(form(params)).encode()
        headers = {"Authorization": f"Bearer {self._key}", "User-Agent": "sonobolt-stripe-setup"}
        if API_VERSION:
            headers["Stripe-Version"] = API_VERSION
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self._open(req, timeout=60) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                err = (json.loads(e.read() or b"{}").get("error") or {})
            except ValueError:
                err = {}
            raise StripeError(e.code, str(err.get("type", ""))[:60], str(err.get("code", ""))[:60]) from None
        except urllib.error.URLError as e:
            raise StripeError(0, "unreachable", type(e.reason).__name__) from None

    def endpoints(self) -> list[dict]:
        out, after = [], None
        while True:
            page = self.call("GET", "/v1/webhook_endpoints", {"limit": 100, "starting_after": after})
            out += page.get("data") or []
            if not page.get("has_more") or not out:
                return out
            after = out[-1]["id"]

    def create(self, url: str) -> dict:
        p = {"url": url, "enabled_events": list(REQUIRED_EVENTS), "description": "Sonobolt app (tools/ops/stripe_setup.py)",
             "metadata": {"app": "sonobolt"}}
        if API_VERSION:
            p["api_version"] = API_VERSION          # event payloads in the version the app is written against
        return self.call("POST", "/v1/webhook_endpoints", p)

    def update_events(self, eid: str) -> dict:
        return self.call("POST", f"/v1/webhook_endpoints/{eid}", {"enabled_events": list(REQUIRED_EVENTS), "disabled": False})

    def delete(self, eid: str) -> dict:
        return self.call("DELETE", f"/v1/webhook_endpoints/{eid}")


class Azure:
    """`az` against the Container App. The signing secret goes to `az` on stdin (`name=@-`, which az reads as a file
    argument), so it is never on a command line or in a log. Requires a prior `azure/login`."""

    def __init__(self, app=AZ_APP, group=AZ_GROUP, run=subprocess.run):
        self.app, self.group, self._run = app, group, run

    def _az(self, *args, stdin=None):
        return self._run(["az", "containerapp", *args, "-n", self.app, "-g", self.group, "--only-show-errors"],
                         input=stdin, capture_output=True, text=True, timeout=300)

    def secret_names(self) -> set[str] | None:
        """The Container App's secret names (never values), or None when Azure cannot be read."""
        try:
            r = self._az("secret", "list", "--query", "[].name", "-o", "tsv")
        except (OSError, subprocess.TimeoutExpired):
            return None
        return {x.strip() for x in r.stdout.splitlines() if x.strip()} if r.returncode == 0 else None

    def set_secret(self, value: str) -> bool:
        try:
            r = self._az("secret", "set", "--secrets", f"{AZ_SECRET}=@-", "-o", "none", stdin=value)
        except (OSError, subprocess.TimeoutExpired):
            return False
        if r.returncode != 0:
            print(f"az containerapp secret set failed (exit {r.returncode}): {scrub(r.stderr, value)[:300]}")
        return r.returncode == 0

    def restart(self) -> list[str]:
        """Restart every active revision so it reads the new secret. Returns the restarted revision names."""
        r = self._az("revision", "list", "--query", "[?properties.active].name", "-o", "tsv")
        if r.returncode != 0:
            raise RuntimeError(f"az containerapp revision list failed (exit {r.returncode})")
        done = []
        for name in (x.strip() for x in r.stdout.splitlines() if x.strip()):
            q = self._az("revision", "restart", "--revision", name, "-o", "none")
            if q.returncode != 0:
                raise RuntimeError(f"az containerapp revision restart {name} failed (exit {q.returncode})")
            done.append(name)
        return done


def scrub(text: str, secret: str) -> str:
    return (text or "").replace(secret, "***") if secret else (text or "")


def mask(value: str) -> None:
    """Register a value with the Actions runner's masker before anything else can print it. The runner consumes this
    command line itself and does not show it; outside Actions nothing is printed."""
    if value and os.environ.get("GITHUB_ACTIONS") == "true":
        sys.stdout.flush()
        print(f"::add-mask::{value}", flush=True)


def describe(ep: dict, url: str) -> dict:
    events = sorted(ep.get("enabled_events") or [])
    return {"id": ep.get("id"), "url": ep.get("url"), "status": ep.get("status"), "enabled_events": events,
            "api_version": ep.get("api_version"), "livemode": ep.get("livemode"),
            "for_target_url": ep.get("url") == url, "events_exact": events == sorted(REQUIRED_EVENTS),
            "correct": ep.get("url") == url and events == sorted(REQUIRED_EVENTS) and ep.get("status") == "enabled"}


def survey(stripe: Stripe, url: str) -> tuple[list[dict], list[dict], str]:
    """All endpoints, those for the URL, and a verdict."""
    eps = [describe(e, url) for e in stripe.endpoints()]
    mine = [e for e in eps if e["for_target_url"]]
    if not mine:
        verdict = "no endpoint for the URL"
    elif len(mine) > 1:
        verdict = "several endpoints for the URL"
    elif mine[0]["correct"]:
        verdict = "correct endpoint exists"
    else:
        verdict = "endpoint for the URL has other events or is disabled"
    return eps, mine, verdict


def next_step(verdict: str, azure_secret: bool | None) -> str:
    if verdict == "no endpoint for the URL":
        return "run mode create-webhook"
    if verdict == "several endpoints for the URL":
        return "run mode roll-webhook-secret: it keeps one new endpoint and deletes the others"
    if verdict.startswith("endpoint for the URL has other"):
        return "run mode create-webhook (it updates the events; the signing secret is unchanged)"
    if azure_secret is False:
        return ("the Container App has no stripe-webhook-secret and Stripe will not show this endpoint's secret again: "
                "run mode roll-webhook-secret")
    if azure_secret is None:
        return "Azure was not read: cannot tell whether the Container App holds stripe-webhook-secret"
    return ("nothing to do. Not checked: that the secret in Azure belongs to this endpoint (send a test event from the "
            "Stripe Dashboard and look for a 2xx)")


class Run:
    def __init__(self, mode, url, out_dir, stripe, azure, azure_ready, setup_key, runtime_key):
        self.mode, self.url, self.out = mode, url, Path(out_dir)
        self.stripe, self.azure, self.azure_ready = stripe, azure, azure_ready
        self.report = {"mode": mode, "target_url": url, "required_events": list(REQUIRED_EVENTS),
                       "api_version_app": API_VERSION, "setup_key_class": key_class(setup_key),
                       "runtime_key": runtime_key_report(runtime_key), "actions": []}

    def act(self, what: str) -> None:
        print(what, flush=True)
        self.report["actions"].append(what)

    def azure_secret(self) -> bool | None:
        if not self.azure_ready:
            return None
        names = self.azure.secret_names()
        return None if names is None else AZ_SECRET in names

    def finish(self, rc: int) -> int:
        r = self.report
        r["exit"] = rc
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "report.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
        rows = [("Mode", r["mode"]), ("Setup key", r["setup_key_class"]),
                ("Runtime key (DJAI_STRIPE_SECRET_KEY)", r["runtime_key"]["class"] +
                 ("" if r["runtime_key"]["production_accepts"] is None else
                  f"; production accepts: {'yes' if r['runtime_key']['production_accepts'] else 'no'}")),
                ("Target URL", r["target_url"]), ("Required events", ", ".join(r["required_events"])),
                ("Verdict", r.get("verdict", "")), ("Azure holds stripe-webhook-secret",
                                                     {True: "yes", False: "no", None: "not read"}[r.get("azure_secret")]),
                ("Actions", "; ".join(r["actions"]) or "none"), ("Next", r.get("next", "")), ("Exit", str(rc))]
        md = ["## Stripe setup", "", "| | |", "|---|---|"] + [f"| {k} | {str(v).replace('|', '/')} |" for k, v in rows]
        if r.get("endpoints"):
            md += ["", "| Endpoint | URL | Status | Events | API version |", "|---|---|---|---|---|"]
            md += [f"| {e['id']} | {e['url']} | {e['status']} | {', '.join(e['enabled_events'])} | {e['api_version']} |"
                   for e in r["endpoints"]]
        text = "\n".join(md) + "\n"
        print(text)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
                f.write(text)
        return rc

    def refuse(self, why: str) -> int:
        self.report["refused"] = why
        print("REFUSED:", why)
        return self.finish(2)

    def main(self, confirm: str) -> int:
        r = self.report
        if r["setup_key_class"] in ("absent", "unrecognised"):
            return self.refuse("STRIPE_SETUP_KEY is missing or not a Stripe secret/restricted key (owner step)")
        setup_live = r["setup_key_class"].endswith("live")
        rk = r["runtime_key"]
        if rk["present"] and rk["class"] in KEY_CLASSES and rk["class"].endswith("live") != setup_live:
            r["warning"] = ("the setup key and the runtime key are in different modes: an endpoint is made in the setup "
                            "key's mode and the app ignores events of the other mode")
            print("WARNING:", r["warning"])
        if not setup_live:
            print("NOTE: test-mode setup key; the endpoint is a test-mode one, and production refuses test runtime keys")
        if self.mode != "check":
            if confirm != CONFIRM[self.mode]:
                return self.refuse(f"mode {self.mode} needs confirm = {CONFIRM[self.mode]}")
            if not self.azure_ready or self.azure.secret_names() is None:
                return self.refuse("Azure is not logged in or the Container App cannot be read: a new signing secret "
                                   "would have nowhere to go")
        try:
            eps, mine, verdict = survey(self.stripe, self.url)
        except StripeError as e:
            r["stripe_error"] = str(e)
            print("Stripe refused the listing:", e)
            return self.finish(1)
        r.update(endpoints=eps, verdict=verdict)
        print(f"{len(eps)} webhook endpoint(s); for {self.url}: {len(mine)}; verdict: {verdict}")
        try:
            rc = getattr(self, "do_" + self.mode.replace("-", "_"))(mine, verdict)
        except StripeError as e:
            r["stripe_error"] = str(e)
            print("Stripe refused:", e)
            rc = 1
        r["azure_secret"] = self.azure_secret()
        r.setdefault("next", next_step(r.get("verdict", verdict), r["azure_secret"]))
        return self.finish(rc)

    def do_check(self, mine, verdict) -> int:
        return 0

    def do_create_webhook(self, mine, verdict) -> int:
        if len(mine) > 1:
            self.report["next"] = next_step(verdict, None)
            return self.refuse_inline("several endpoints for the URL; create-webhook will not pick one")
        if mine and mine[0]["correct"]:
            self.act(f"nothing changed: {mine[0]['id']} already has exactly the events")
            return 0
        if mine:
            self.stripe.update_events(mine[0]["id"])
            self.act(f"updated {mine[0]['id']}: events set to the required three and enabled")
            self.report["verdict"] = "correct endpoint exists"
            return 0
        return self.create_and_store(delete_after=[])

    def do_roll_webhook_secret(self, mine, verdict) -> int:
        return self.create_and_store(delete_after=[e["id"] for e in mine])

    def refuse_inline(self, why) -> int:
        self.report["refused"] = why
        print("REFUSED:", why)
        return 2

    def create_and_store(self, delete_after: list[str]) -> int:
        """Create an endpoint, move its secret into Azure, restart, then delete the old ones. The secret lives only in
        this function's locals and az's stdin."""
        ep = self.stripe.create(self.url)
        secret = ep.pop("secret", None) or ""
        mask(secret)
        eid = ep.get("id")
        self.act(f"created {eid}")
        if not secret.startswith("whsec_"):
            self.stripe.delete(eid)
            self.act(f"deleted {eid} again: Stripe returned no signing secret")
            return 1
        stored = self.azure.set_secret(secret)
        secret = None          # noqa: F841 - drop the only reference
        if not stored:
            self.stripe.delete(eid)
            self.act(f"Azure refused the secret, so {eid} was deleted again; nothing else changed")
            return 1
        self.act(f"stored the signing secret in {AZ_APP} as {AZ_SECRET}")
        try:
            self.act("restarted revision(s): " + (", ".join(self.azure.restart()) or "none active"))
        except RuntimeError as e:
            self.act(f"restart failed ({e}); the secret is stored: restart the revision by hand")
            self.report["verdict"] = "correct endpoint exists"
            return 1
        for old in delete_after:
            self.stripe.delete(old)
            self.act(f"deleted the old endpoint {old}")
        self.report["verdict"] = "correct endpoint exists"
        return 0


def main(argv=None, stripe=None, azure=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", nargs="?", default="check", choices=("check", "create-webhook", "roll-webhook-secret"))
    ap.add_argument("--confirm", default="")
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--azure", default="false", help="'true' when azure/login succeeded in this job")
    ap.add_argument("--out", default="stripe-setup-out")
    a = ap.parse_args(argv)
    setup_key = os.environ.get("STRIPE_SETUP_KEY", "")          # Actions masks both already: they are secrets
    runtime_key = os.environ.get("DJAI_STRIPE_SECRET_KEY", "")
    if not a.url.startswith("https://") or not a.url.endswith(WEBHOOK_PATH):
        print(f"REFUSED: the URL must be https and end with {WEBHOOK_PATH}")
        return 2
    run = Run(a.mode, a.url, a.out, stripe or Stripe(setup_key), azure or Azure(), a.azure.lower() == "true",
              setup_key, runtime_key)
    return run.main(a.confirm)


if __name__ == "__main__":
    sys.exit(main())
