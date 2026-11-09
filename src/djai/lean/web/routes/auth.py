"""Sign-up, sign-in, the account page and account deletion (accounts.py; CODE-CHANGES A1, A2, A5, A6, A8, A9).

* ``GET  /account`` (also ``/account/delete``, the public deletion page Google Play asks for)   the account page
* ``GET  /api/auth/me``                 who is signed in, and the acceptance tick to show
* ``GET  /api/auth/open/{terms|privacy}?lang=``   opens a document and records that this browser opened it
* ``POST /api/auth/signup``             name, phone, email, dob, accept, statement_sha256 -> a code by email
* ``POST /api/auth/signin``             email -> a code by email (the same answer for any email)
* ``POST /api/auth/verify``             email, code, next -> the session cookie, rotated
* ``POST /api/auth/signout``            ends this session on the server ({"everywhere": true}: all of them)
* ``POST /api/account/accept``          a new Terms version, opened and ticked (A9)
* ``POST /api/account/delete/start``    a fresh code, and what deleting would stop
* ``POST /api/account/delete``          code -> the account is deleted
Every POST here needs the CSRF token (security.py).
"""
from __future__ import annotations

import threading
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from .. import mail, statements
from ..accounts import BIND_COOKIE, KEPT, OPENED_COOKIE, SENT, SESSION_TTL_S, normal_email, signup_statement
from ..context import AppContext
from ..guards import real_client_ip
from ..security import SESSION_COOKIE, page_csp, safe_next
from ..statements import TERMS_VERSION

BIND_TTL_S = 180 * 86400
ACCOUNT_PAGE = Path(__file__).resolve().parent.parent / "static" / "account.html"


class SignupIn(BaseModel):
    name: str = ""
    phone: str = ""
    email: str = ""
    dob: str = ""
    accept: bool = False
    statement_sha256: str = ""
    platform: str = "web"
    app_version: str = ""


class EmailIn(BaseModel):
    email: str = ""


class CodeIn(BaseModel):
    email: str = ""
    code: str = ""
    next: str = "/"


class AcceptIn(BaseModel):
    statement_sha256: str = ""
    platform: str = "web"
    app_version: str = ""


class DeleteIn(BaseModel):
    code: str = ""


class SignoutIn(BaseModel):
    everywhere: bool = False


def _cookie(response, name: str, value: str, max_age: int) -> None:
    response.set_cookie(name, value, max_age=max_age, path="/", secure=True, httponly=True, samesite="lax")


def router(ctx: AppContext) -> APIRouter:
    accounts, settings, manager = ctx.accounts, ctx.settings, ctx.manager
    r = APIRouter()

    def send(email: str, code: str | None, kind: str) -> None:
        """Off the request, and the same work either way (``mail.send_code`` builds an unsent message for a decoy),
        so mailed and unmailed answers take the same time."""
        threading.Thread(target=mail.send_code, args=(settings, email, code, kind), daemon=True).start()

    def signed_in(http: Request) -> dict:
        account = accounts.account_for(http)
        if account is None:
            raise HTTPException(401, "Please sign in.")
        return account

    def me(account: dict | None) -> dict:
        shown = signup_statement()
        out = {"signed_in": account is not None, "terms_version": TERMS_VERSION,
               "statement": shown, "statement_sha256": statements.sha256(shown)}
        if account:
            out["account"] = {"name": account["name"], "email": account["email"], "phone": account["phone"],
                              "phone_verified": False, "terms_version": account["terms_version"]}
            out["terms_current"] = account["terms_version"] == TERMS_VERSION
        return out

    @r.get("/account", include_in_schema=False)
    @r.get("/account/delete", include_in_schema=False)
    def account_page():
        return FileResponse(ACCOUNT_PAGE, media_type="text/html",
                            headers={"Cache-Control": "no-store", "Content-Security-Policy": page_csp(ACCOUNT_PAGE)})

    @r.get("/api/auth/me")
    def who(http: Request):
        return JSONResponse(me(accounts.account_for(http)), headers={"Cache-Control": "no-store"})

    @r.get("/api/auth/open/{doc}", include_in_schema=False)
    def open_doc(doc: str, http: Request, lang: str = "en"):
        if doc not in ("terms", "privacy"):
            raise HTTPException(404, "No such document.")
        lang = "ar" if lang == "ar" else "en"
        token = accounts.open_doc(http, doc, lang)
        response = RedirectResponse(f"/{doc}" + ("?lang=ar" if lang == "ar" else ""), status_code=303)
        _cookie(response, OPENED_COOKIE, token, 3600)
        return response

    def sent(token: str, new: bool) -> JSONResponse:
        """The same answer for every email; a new browser gets the cookie its code is tied to."""
        response = JSONResponse({"sent": True, "message": SENT}, status_code=202)
        if new:
            _cookie(response, BIND_COOKIE, token, BIND_TTL_S)
        return response

    @r.post("/api/auth/signup", status_code=202)
    def signup(body: SignupIn, http: Request):
        token, new = accounts.binding(http)
        email, code = accounts.start_signup(http, token, **body.model_dump())
        send(email, code, "signup" if code and not accounts.by_email(email) else "existing")
        return sent(token, new)

    @r.post("/api/auth/signin", status_code=202)
    def signin(body: EmailIn, http: Request):
        token, new = accounts.binding(http)
        email, code = accounts.start_signin(http, token, body.email)
        send(email, code, "signin")
        return sent(token, new)

    @r.post("/api/auth/verify")
    def verify(body: CodeIn, http: Request):
        email = normal_email(body.email)
        bound_to = http.cookies.get(BIND_COOKIE)
        purpose, payload = accounts.check_code(email, body.code, real_client_ip(http, settings),
                                               ("signup", "signin"), bound_to, accounts.known_browser(email, bound_to))
        if ctx.strikes.refused(email):          # COPYRIGHT.md 8: known only once the code proves the address
            raise HTTPException(403, "We cannot open an account for this email address under the repeat-infringer "
                                     "rules in section 8 of our Copyright Policy (/copyright).")
        flag = purpose == "signup" and ctx.strikes.phone_matches(payload.get("phone", ""))
        account = accounts.finish(purpose, payload, email, flag)
        rotated = accounts.new_binding()          # a planted or copied binding never becomes known
        accounts.remember_browser(account["id"], bound_to, rotated)
        token = accounts.open_session(account["id"], http.cookies.get(SESSION_COOKIE))
        response = JSONResponse({**me(account), "next": safe_next(body.next)}, headers={"Cache-Control": "no-store"})
        _cookie(response, SESSION_COOKIE, token, SESSION_TTL_S)
        _cookie(response, BIND_COOKIE, rotated, BIND_TTL_S)
        return response

    @r.post("/api/auth/signout")
    def signout(http: Request, body: SignoutIn | None = None):
        account = accounts.account_for(http)
        accounts.forget_browser((account or {}).get("id"), http.cookies.get(BIND_COOKIE))
        accounts.end_session(http.cookies.get(SESSION_COOKIE), everywhere=bool(body and body.everywhere))
        response = JSONResponse({"signed_in": False})
        for name in (SESSION_COOKIE, BIND_COOKIE):
            response.delete_cookie(name, path="/", secure=True, httponly=True, samesite="lax")
        return response

    @r.post("/api/account/accept")
    def accept(body: AcceptIn, http: Request):
        account = accounts.reaccept(http, signed_in(http), body.statement_sha256, body.platform, body.app_version)
        return me(account)

    @r.post("/api/account/delete/start")
    def delete_start(http: Request):
        account = signed_in(http)
        accounts.limit_sends(account["email"], real_client_ip(http, settings))
        send(account["email"], accounts.issue(account["email"], "delete", account["id"]), "delete")
        return {"sent": True, **accounts.holdings(manager, account), "kept": KEPT}

    @r.post("/api/account/delete")
    def delete(body: DeleteIn, http: Request):
        account = signed_in(http)
        accounts.check_code(account["email"], body.code, real_client_ip(http, settings), ("delete",), account["id"],
                            known=True)
        result = accounts.delete(manager, account)
        response = JSONResponse(result)
        for name in (SESSION_COOKIE, BIND_COOKIE):
            response.delete_cookie(name, path="/", secure=True, httponly=True, samesite="lax")
        return response

    return r
