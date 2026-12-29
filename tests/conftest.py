import shutil
import sys

import pytest


@pytest.fixture(autouse=True)
def _web_mail_goes_to_a_file(request, tmp_path, monkeypatch):
    """The web app holds a mix until its email is sent, and tests must never reach a real mail server."""
    if request.module.__name__.startswith("test_lean_web"):
        monkeypatch.setenv("DJAI_MAIL_DRYRUN", str(tmp_path / "mail.jsonl"))
        monkeypatch.delenv("DJAI_SMTP_HOST", raising=False)
        monkeypatch.setenv("DJAI_ALERT_INTERVAL_S", "0")          # no background loop: a test calls alerts.tick and notices.tick itself
        monkeypatch.setenv("DJAI_ALERT_EMAIL", "")          # no operator alert in a test's mail file unless it asks (test_lean_web_alerts.py)
        monkeypatch.delenv("DJAI_CLAMD", raising=False)          # no scanner unless a test starts its own (test_lean_web_avscan.py)


@pytest.fixture(autouse=True)
def _web_disk_guard_sees_a_large_disk(request, monkeypatch):
    """A one-hour test order needs about 14 GB by the guard's sum, more than a CI runner has free. The guard
    still runs: tests of it set a higher floor or their own free space."""
    if request.module.__name__.startswith("test_lean_web"):
        real = shutil.disk_usage
        monkeypatch.setattr(shutil, "disk_usage", lambda p: real(p)._replace(free=10 ** 15))


@pytest.fixture(autouse=True)
def _no_audio_leaves_the_machine(monkeypatch):
    """The listening stage is on by default in development: a test that forgets its fake ear must not send audio or spend
    credit. Tests of the switch itself set or delete the variable (test_lean_ear_audit.py)."""
    monkeypatch.setenv("DJAI_EAR_AUDIT", "0")


@pytest.fixture(autouse=True)
def _no_switch_of_the_command_line_stays_on(monkeypatch):
    """``cli.main`` keeps its switches in the module. In the product each command is its own process; in a test run the next
    test on the same worker would get them, so which test failed hung on the order (27 December 2026)."""
    start = {"DECIDE": False, "REVIEW": False, "OWNER_HEARD": False, "HEAR_REBUILDS": False, "SECTIONS": "auto", "CAPS": {}}
    if cli := sys.modules.get("djai.lean.cli"):
        for name, value in start.items():
            monkeypatch.setattr(cli, name, value)
    return start
