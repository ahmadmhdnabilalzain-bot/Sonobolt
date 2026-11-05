"""The delivery email: one private download link, sent when the mix is finished.

The 24 hours start when the send succeeds. Until then the mix is held and the send is retried with
backoff, for at most ``Settings.mail_hold_hours``; after that the job fails, the invoice goes void and
the audio is deleted (Terms 9.9). The queue is ``job["delivery"]`` in ``job.json``, so it survives a restart.

Transport, from the environment, standard library only:
* ``DJAI_SMTP_HOST`` ``DJAI_SMTP_PORT`` (587) ``DJAI_SMTP_USER`` ``DJAI_SMTP_PASSWORD`` ``DJAI_MAIL_FROM``
  and optional ``DJAI_MAIL_REPLY_TO``. Always encrypted: STARTTLS, or implicit TLS on port 465;
* ``DJAI_PUBLIC_URL``: the link's host, never taken from a request (host-header injection);
* ``DJAI_MAIL_DRYRUN=<file>``: append each message to that file as JSON and send nothing (tests only:
  it holds live links).

Only a hash of the token is stored. A new send makes a new token, and the old link stops working. The
token and the address go in no log, event or job record; ``app.py`` redacts the path in the access log.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

RETRY_S = (300, 900, 3600, 3 * 3600, 6 * 3600)
SMTP_TIMEOUT_S = 30
GST = timezone(timedelta(hours=4))
UNDELIVERED = ("We could not reach your email address with your download link, so this mix was not delivered. "
               "Nothing is owed for it.")


def configured(settings) -> bool:
    return bool(settings.mail_dryrun or (os.environ.get("DJAI_SMTP_HOST") and os.environ.get("DJAI_MAIL_FROM")
                                         and settings.public_url))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def compose(to: str, *, first_name: str, summary: str, total: str, invoice_url: str, link: str, hours: float,
            expires_at: float, base: str = "", sender: str = "", reply_to: str = "", video_link: str = "") -> EmailMessage:
    """Wording: docs/brand/copy/APP-MICROCOPY.md "Delivery email", with the owner's line on responsibility."""
    brand = os.environ.get("DJAI_BRAND", "Sonobolt")
    footer = os.environ.get("DJAI_MAIL_FOOTER", "")          # company, address and licence, once they exist
    until = datetime.fromtimestamp(expires_at, GST)
    window = (f"Your link is open for {hours:g} hours, until {until:%H:%M}, Gulf Standard Time, on {until:%d %B %Y}. "
              "Please download your mix before then.")
    only = ("This is the only copy. We keep no backup, so once the link closes the mix cannot be restored, and we "
            "cannot be responsible for a mix that was not downloaded in time. A new mix would be a new order.")
    private = "Anyone with this link can open your mix, so please keep it private."
    fault = ("If the link does not work or the mix seems faulty, reply to this email, ideally before the link "
             "closes, and we will put it right at no charge.")
    hello = f"Hello {first_name}," if first_name else "Hello,"
    msg = EmailMessage()
    msg["Subject"] = "Your mix is ready"
    msg["From"] = sender or f"{brand} <no-reply@example.invalid>"
    msg["To"] = to
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content("\n\n".join(x for x in (
        hello, "Your mix is ready.", summary, f"Download your mix:\n{link}",
        f"Download your lyric video:\n{video_link}" if video_link else "", window, only, private, fault,
        f"With thanks,\n{brand}", f"{total}. Your invoice: {invoice_url}" if total else "", footer,
        f"Terms: {base}/terms\nPrivacy: {base}/privacy") if x))
    e = html.escape
    para = "".join(f"<p>{e(x)}</p>" for x in (window, only, private, fault))
    small = "color:#666;font-size:13px"
    invoice = (f'<p style="{small}">{e(total)}. <a href="{e(invoice_url, quote=True)}">View your invoice</a></p>'
               if total else "")
    foot = f'<p style="{small}">{e(footer)}</p>' if footer else ""
    msg.add_alternative(f"""<!DOCTYPE html><html><body style="margin:0;padding:32px 16px;background:#f6f6f4">
<span style="display:none">Available to download for {hours:g} hours.</span>
<div style="max-width:520px;margin:auto;background:#fff;padding:32px;font:15px/1.6 Helvetica,Arial,sans-serif;color:#111">
<p>{e(hello)}</p><h1 style="font-size:24px;font-weight:600;margin:16px 0 4px">Your mix is ready.</h1>
<p style="{small}">{e(summary)}</p>
<p style="margin:24px 0 28px"><a href="{e(link, quote=True)}" style="display:inline-block;background:#111;color:#fff;
padding:13px 26px;text-decoration:none;font-weight:600">Download your mix</a></p>
{f'<p><a href="{e(video_link, quote=True)}">Download your lyric video</a></p>' if video_link else ""}
{para}<p style="margin-top:28px">With thanks,<br>{e(brand)}</p>{invoice}{foot}
<p style="{small}"><a href="{e(base, quote=True)}/terms">Terms</a> · <a href="{e(base, quote=True)}/privacy">Privacy</a></p>
</div></body></html>""", subtype="html")
    return msg


def transport(settings, msg: EmailMessage) -> None:
    """Hand one message over, or raise."""
    if settings.mail_dryrun:
        with open(settings.mail_dryrun, "a", encoding="utf-8") as f:
            f.write(json.dumps({"to": msg["To"], "subject": msg["Subject"],
                                "text": msg.get_body(("plain",)).get_content(),
                                "html": msg.get_body(("html",)).get_content()}) + "\n")
        return
    if not configured(settings):
        raise RuntimeError("mail is not configured")
    host, port = os.environ["DJAI_SMTP_HOST"], int(os.environ.get("DJAI_SMTP_PORT") or 587)
    context = ssl.create_default_context()
    if port == 465:
        smtp = smtplib.SMTP_SSL(host, port, timeout=SMTP_TIMEOUT_S, context=context)
    else:
        smtp = smtplib.SMTP(host, port, timeout=SMTP_TIMEOUT_S)
    with smtp:
        if port != 465:
            smtp.starttls(context=context)
        if os.environ.get("DJAI_SMTP_USER"):
            smtp.login(os.environ["DJAI_SMTP_USER"], os.environ.get("DJAI_SMTP_PASSWORD", ""))
        smtp.send_message(msg)


def queue(job: dict, now: float) -> None:
    """Mark the link as owed. The caller saves the job; ``retention.expires_at`` is None from here to the send."""
    job["delivery"] = {"state": "pending", "queued_at": now, "next_at": now, "attempts": 0}
    job["expires_at"] = None


def _message(manager, job: dict, token: str, expires: float) -> EmailMessage:
    from . import pricing
    settings = manager.settings
    base = (settings.public_url or "http://localhost").rstrip("/")
    customer = job["order"]["customer"]
    result, inv = job.get("result") or {}, manager.invoices.get(job["id"]) or {}
    songs = len(result.get("tracklist") or [])
    return compose(customer["email"], first_name=(customer.get("name") or "").split(" ")[0],
                   summary=f"{result.get('duration', '')} · {songs} songs · one file",
                   total=pricing.fmt_money(inv["total_amount"]) if inv else "",
                   invoice_url=f"{base}/api/jobs/{job['id']}/invoice.html", link=f"{base}/download/{token}",
                   hours=settings.retention_hours, expires_at=expires, base=base,
                   sender=os.environ.get("DJAI_MAIL_FROM", ""), reply_to=os.environ.get("DJAI_MAIL_REPLY_TO", ""),
                   video_link=f"{base}/download/{token}/video" if (job.get("lyric_video") or {}).get("status") == "ready" else "")


def _record(manager, job: dict) -> bool:
    """Save the job (caller holds the lock). The job in memory is what counts, so a failed save must not fail
    a finished job, which would delete its mix: it is logged, and ``process_queue`` tries again until it holds."""
    from .jobs import event
    try:
        manager._save(job)
    except Exception as exc:              # noqa: BLE001 - the type only: its text can name the customer's file
        manager._mail_unsaved.add(job["id"])
        event("save_failed", job=job["id"], error=type(exc).__name__)
        return False
    manager._mail_unsaved.discard(job["id"])
    return True


def attempt(manager, job: dict) -> bool:
    """One send, with no lock held during SMTP. Never raises: a failure waits for the next try."""
    from .jobs import event
    with manager._lock:
        d = job.get("delivery") or {}
        if d.get("state") != "pending" or job["id"] in manager._mail_busy or job.get("status") != "done":
            return False
        token = secrets.token_urlsafe(32)
        d["token_sha256"] = token_hash(token)
        if not _record(manager, job):                  # stored first: a link in the customer's hands must work
            return False
        manager._mail_busy.add(job["id"])
    expires = manager.clock() + manager.settings.retention_hours * 3600
    try:
        transport(manager.settings, _message(manager, job, token, expires))
    except Exception as exc:              # noqa: BLE001 - the type only: SMTP errors can quote the address
        with manager._lock:
            d["attempts"] += 1
            d["next_at"] = manager.clock() + RETRY_S[min(d["attempts"], len(RETRY_S)) - 1]
            d["last_error"] = type(exc).__name__
            _record(manager, job)
        event("mail_failed", job=job["id"], error=type(exc).__name__, attempts=d["attempts"])
        return False
    else:
        with manager._lock:
            d.update(state="sent", sent_at=manager.clock(), attempts=d["attempts"] + 1)
            d.pop("last_error", None)
            job["expires_at"] = expires          # the time the email states is the time that holds
            _record(manager, job)
        event("mail_sent", job=job["id"])
        return True
    finally:
        manager._mail_busy.discard(job["id"])


def process_queue(manager, now: float) -> None:
    """Run by the cleanup task, and so at every start: saves still owed, due retries, and giving up at the cap."""
    for job in list(manager._jobs.values()):
        if job["id"] in manager._mail_unsaved:
            with manager._lock:
                _record(manager, job)
        d = job.get("delivery") or {}
        if d.get("state") != "pending" or job.get("status") != "done":
            continue
        if now >= d["queued_at"] + manager.settings.mail_hold_hours * 3600:
            with manager._lock:
                d["state"] = "failed"
                manager._fail(job, UNDELIVERED, "the download link could not be delivered")
                job["expires_at"] = now
                manager._save(job)
        elif now >= d["next_at"]:
            attempt(manager, job)


def resend(manager, job_id: str) -> dict:
    """The owner's resend (a delivery problem is ours to fix): a new link and a fresh period."""
    with manager._lock:
        job = manager._jobs[job_id]
        if job.get("status") != "done" or job.get("audio_deleted_at") or not (manager.job_dir(job_id) / "out" / "mix.mp3").is_file():
            raise ValueError("This mix is no longer held, so there is nothing to send.")
        if not ((job.get("order") or {}).get("customer") or {}).get("email"):
            raise ValueError("This order holds no email address.")
        queue(job, manager.clock())
        manager._save(job)
    attempt(manager, job)
    return manager.get(job_id)
