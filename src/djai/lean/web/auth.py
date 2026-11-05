"""Who is signed in. Accounts are not built yet, so this is a stub that fails closed.

TODO(accounts): replace with Apple and Google sign-in. Needed for real accounts:
* OAuth apps at Apple and Google (client ids, keys, redirect URLs on the production host), verified
  id tokens, and a stable ``sub`` as the user id (Apple can hide the email behind a relay address);
* a users table and a session: an HttpOnly, Secure, SameSite cookie, with CSRF protection on POST and
  ``allow_credentials`` plus exact origins in the CORS settings;
* ``user_id`` on each job at ``POST /api/jobs``, and ``JobManager.jobs_for`` matching it instead of the email;
* account deletion (Privacy 5), and login required for the job, invoice and withdraw routes.

Until then ``DJAI_DEV_AUTH=1`` trusts an ``X-Dev-User`` header on a development server. Never set it in
production: anyone could then list anyone's mixes.
"""
from __future__ import annotations

import os

from fastapi import Request


def current_user(request: Request) -> str | None:
    """The signed-in user's email, or None."""
    if os.environ.get("DJAI_DEV_AUTH") == "1":
        return request.headers.get("x-dev-user", "").strip().casefold() or None
    return None
