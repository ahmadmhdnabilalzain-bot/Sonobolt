"""Who is signed in: the session cookie of ``accounts.py`` (email one-time code, no passwords, no social sign-in:
CODE-CHANGES M8). The old ``DJAI_DEV_AUTH`` header is gone: nothing but a server-side session names a user."""
from __future__ import annotations

from fastapi import Request


def current_user(request: Request) -> str | None:
    """The signed-in account's email (the address its orders carry), or None."""
    accounts = getattr(request.app.state, "accounts", None)
    account = accounts.account_for(request) if accounts else None
    return account["email"] if account else None
