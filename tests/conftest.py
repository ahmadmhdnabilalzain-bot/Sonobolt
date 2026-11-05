import pytest


@pytest.fixture(autouse=True)
def _web_mail_goes_to_a_file(request, tmp_path, monkeypatch):
    """The web app holds a mix until its email is sent, and tests must never reach a real mail server."""
    if request.module.__name__.startswith("test_lean_web"):
        monkeypatch.setenv("DJAI_MAIL_DRYRUN", str(tmp_path / "mail.jsonl"))
        monkeypatch.delenv("DJAI_SMTP_HOST", raising=False)
