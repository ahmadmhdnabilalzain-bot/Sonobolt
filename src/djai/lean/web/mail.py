"""The delivery email: one private download link, sent when the mix is finished.

The 24 hours start when the send succeeds. Until then the mix is held and the send is retried with
backoff, for at most ``Settings.mail_hold_hours``; after that the job fails, the invoice goes void and
the audio is deleted (Terms 9.9). The queue is ``job["delivery"]`` in ``job.json``, so it survives a restart.

Transport, from the environment, standard library only:
* ``DJAI_SMTP_HOST`` ``DJAI_SMTP_PORT`` (587) ``DJAI_SMTP_USER`` ``DJAI_SMTP_PASSWORD`` ``DJAI_MAIL_FROM``
  and ``DJAI_MAIL_REPLY_TO`` (default support@sonobolt.com, set on every email; empty stops mail). Always encrypted: STARTTLS, or implicit TLS on port 465;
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
from pathlib import Path

from . import invoices, pricing
from .util import event

RETRY_S = (300, 900, 3600, 3 * 3600, 6 * 3600)
SMTP_TIMEOUT_S = 30
GST = timezone(timedelta(hours=4))
SUPPORT = invoices.OPERATOR["email"]
UNDELIVERED = ("We could not reach your email address with your download link, so this mix was not delivered. "
               "Nothing is owed for it.")


def songs_ar(n: int) -> str:
    """"N songs" with Arabic number agreement: 1 and 2 by the noun, 3 to 10 (and x03 to x10) the plural,
    11 to 99 (and x11 to x99, and 100, 200 ...) the singular."""
    if n == 1:
        return "أغنية واحدة"          # one song
    if n == 2:
        return "أغنيتان"          # two songs
    return f"{n} {'أغانٍ' if 3 <= n % 100 <= 10 else 'أغنية'}"


def reply_to() -> str:
    """C16: every email answers to support (Terms 9.8, 9.9). Mail does not start without it (``configured``)."""
    return os.environ.get("DJAI_MAIL_REPLY_TO", SUPPORT).strip()


def configured(settings) -> bool:
    return bool(reply_to()) and bool(settings.mail_dryrun or (
        os.environ.get("DJAI_SMTP_HOST") and os.environ.get("DJAI_MAIL_FROM") and settings.public_url))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def identity(op: dict) -> tuple[str, str]:
    """B3: who sends this, in English and Arabic (Decree-Law 14/2023 Art 6(7)-(9))."""
    en = (f"{op['service']}. {op['name']}, {op['legal_form']}, {op['licence']}. {op['address']}. "
          f"{op['phone']} · {op['email']}")
    # back-translation: "Sonobolt, a service provided by Quotesdone Technologies. Sole establishment, e-trader
    # licence ... Address. Phone · email"
    ar = (f"{op['service_ar']}. {op['legal_form_ar']}، {op['licence_ar']}. {op['address_ar']}. "
          f"{op['phone']} · {op['email']}")
    return en, ar


def _email(subject: str, to: str, en: list[str], ar: list[str], *, sender: str, button: tuple[str, str] | None = None,
             base: str = "", op: dict | None = None) -> EmailMessage:
    """One email, English then Arabic (Consumer Protection Law 15/2020 Art 26), Reply-To always support."""
    op = op or invoices.OPERATOR
    answer = reply_to()
    if not answer:
        raise RuntimeError("DJAI_MAIL_REPLY_TO is empty; mail does not start without a reply address")
    foot_en, foot_ar = identity(op)
    legal = f"Terms: {base}/terms\nPrivacy: {base}/privacy"
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender or "Sonobolt <no-reply@example.invalid>"
    msg["To"] = to
    msg["Reply-To"] = answer
    msg.set_content("\n\n".join(x for x in (*en, "—", *ar, foot_en, foot_ar, legal) if x))
    e = html.escape
    small = "color:#666;font-size:13px"

    def block(paras, lang):
        attrs = ' lang="ar" dir="rtl" style="text-align:right"' if lang == "ar" else ' lang="en"'
        body = "".join(f"<p>{e(x).replace(chr(10), '<br>')}</p>" for x in paras if x)
        return f"<div{attrs}>{body}</div>"
    link = (f'<p style="margin:24px 0 28px"><a href="{e(button[0], quote=True)}" style="display:inline-block;'
            f'background:#111;color:#fff;padding:13px 26px;text-decoration:none;font-weight:600">{e(button[1])}</a></p>'
            if button else "")
    msg.add_alternative(f"""<!DOCTYPE html><html><body style="margin:0;padding:32px 16px;background:#f6f6f4">
<div style="max-width:520px;margin:auto;background:#fff;padding:32px;font:15px/1.6 Helvetica,Arial,sans-serif;color:#111">
{block(en, "en")}{link}<hr style="border:0;border-top:1px solid #ddd;margin:24px 0">{block(ar, "ar")}
<p style="{small}">{e(foot_en)}</p><p style="{small};text-align:right" lang="ar" dir="rtl">{e(foot_ar)}</p>
<p style="{small}"><a href="{e(base, quote=True)}/terms">Terms</a> · <a href="{e(base, quote=True)}/privacy">Privacy</a></p>
</div></body></html>""", subtype="html")
    return msg


def compose(to: str, *, first_name: str, summary: str, total: str, invoice_url: str, link: str, hours: float,
            expires_at: float, base: str = "", sender: str = "", summary_ar: str = "",
            op: dict | None = None) -> EmailMessage:
    """Wording: docs/brand/copy/APP-MICROCOPY.md "Delivery email", with the owner's line on responsibility and
    C16 (write to support, "unless the fault is ours"). Each Arabic line's back-translation is beside it."""
    until = datetime.fromtimestamp(expires_at, GST)
    en = [f"Hello {first_name}," if first_name else "Hello,", "Your mix is ready.", summary,
          f"Download your mix:\n{link}",
          f"Your link is open for {hours:g} hours, until {until:%H:%M}, Gulf Standard Time, on {until:%d %B %Y}. "
          "Please download your mix before then.",
          "This is the only copy. We keep no backup, so once the link closes the mix cannot be restored and, "
          "unless the fault is ours, we cannot be responsible for a mix that was not downloaded in time. A new mix "
          "would be a new order.",
          "Anyone with this link can open your mix, so please keep it private.",
          f"If the link does not work or the mix seems faulty, write to {SUPPORT}, ideally before the link "
          "closes, and we will put it right at no charge.",
          "With thanks,\nSonobolt", f"{total}. Your invoice: {invoice_url}" if total else ""]
    ar = [f"مرحباً {first_name}،" if first_name else "مرحباً،",          # "Hello ...,"
          "مكسك جاهز.",          # "Your mix is ready."
          summary_ar,
          f"نزّل مكسك:\n{link}",          # "Download your mix:"
          # "Your link stays available for N hours, until HH:MM Gulf Standard Time, on DD/MM/YYYY. Please download
          # your mix before then."
          f"يبقى رابطك متاحاً لمدة {hours:g} ساعة، حتى الساعة {until:%H:%M} بتوقيت الخليج الرسمي، يوم "
          f"{until:%d/%m/%Y}. يُرجى تنزيل مكسك قبل ذلك.",
          # "This is the only copy. We keep no backup copy, so the mix cannot be restored once the link closes,
          # and unless the fault is on our side we bear no responsibility for a mix not downloaded in time. Any
          # new mix is a new order."
          "هذه هي النسخة الوحيدة. فنحن لا نحتفظ بأي نسخة احتياطية، ولذلك لا يمكن استعادة المكس بعد إغلاق "
          "الرابط، وما لم يكن الخطأ من جانبنا، لا نتحمل المسؤولية عن مكس لم يُنزَّل في الوقت المحدد. وأي مكس "
          "جديد يُعدّ طلباً جديداً.",
          # "Anyone who has this link can open your mix, so please keep it confidential."
          "يستطيع أي شخص لديه هذا الرابط فتح مكسك، لذا يُرجى الحفاظ على سريته.",
          # "If the link does not work or the mix seems faulty, write to us at ..., preferably before the link
          # closes, and we will put it right at no charge."
          f"إذا لم يعمل الرابط أو بدا المكس معيباً، راسلنا على {SUPPORT}، ويُفضَّل أن يكون ذلك قبل إغلاق "
          "الرابط، وسنعالج الأمر دون أي مقابل.",
          "مع الشكر،\nSonobolt",          # "With thanks,"
          f"{total}. فاتورتك: {invoice_url}" if total else ""]          # "Your invoice:"
    return _email("Your mix is ready · مكسك جاهز", to, en, ar, sender=sender, base=base, op=op,
                    button=(link, "Download your mix · نزّل مكسك"))


def compose_withdrawn(to: str, *, first_name: str, reference: str, at: float, base: str = "", sender: str = "",
                      op: dict | None = None) -> EmailMessage:
    """C6: the durable record of a withdrawal (Terms 10.10)."""
    when = datetime.fromtimestamp(at, GST)
    en = [f"Hello {first_name}," if first_name else "Hello,",
          f"You withdrew from order {reference} on {when:%d %B %Y} at {when:%H:%M}, Gulf Standard Time.",
          "We stop the job and delete the audio we hold for it. Nothing is owed for it, and anything already "
          "collected for it is refunded within 14 days.",
          f"For any question, write to {SUPPORT}.", "With thanks,\nSonobolt"]
    ar = [f"مرحباً {first_name}،" if first_name else "مرحباً،",
          # "You withdrew from order ... on DD/MM/YYYY at HH:MM Gulf Standard Time."
          f"لقد انسحبت من الطلب {reference} يوم {when:%d/%m/%Y} الساعة {when:%H:%M} بتوقيت الخليج الرسمي.",
          # "We stop carrying out the order and delete the audio files we hold for it. No amount is owed by you for
          # it, and any amount already collected for it is returned to you within 14 days."
          "ونوقف تنفيذ الطلب ونحذف الملفات الصوتية التي نحتفظ بها له. ولا يُستحق عليك أي مبلغ عنه، ويُرد إليك "
          "أي مبلغ سبق تحصيله عنه خلال 14 يوماً.",
          f"لأي استفسار، راسلنا على {SUPPORT}.",          # "For any question, write to us at ..."
          "مع الشكر،\nSonobolt"]
    return _email("Your order is withdrawn · تم سحب طلبك", to, en, ar, sender=sender, base=base, op=op)


# A1: the one-time code (accounts.py). ``kind``: what the code is for; "existing" is a sign-up attempt with an email
# that already has an account, which gets a sign-in code instead (so the page never says which emails exist).
CODE_TEXT = {
    "signup": ("Your Sonobolt sign-up code · رمز التسجيل في Sonobolt",          # Your registration code in Sonobolt
               "Enter this code to confirm your email address and create your account.",
               # "Enter this code to confirm your email address and create your account."
               "أدخل هذا الرمز لتأكيد عنوان بريدك الإلكتروني وإنشاء حسابك."),
    "signin": ("Your Sonobolt sign-in code · رمز الدخول إلى Sonobolt",          # Your code for entering Sonobolt
               "Enter this code to sign in to your account.",
               "أدخل هذا الرمز لتسجيل الدخول إلى حسابك."),          # "Enter this code to sign in to your account."
    "existing": ("Your Sonobolt sign-in code · رمز الدخول إلى Sonobolt",
                 "Someone asked to create a Sonobolt account with this email address, which already has one. "
                 "If it was you, enter this code to sign in to your account. Nothing about your account changed.",
                 # "Someone asked to create a Sonobolt account with this email address, which already has an
                 # account. If it was you, enter this code to sign in to your account. Nothing in your account
                 # has changed."
                 "طلب أحدهم إنشاء حساب في Sonobolt بعنوان البريد الإلكتروني هذا، وهو مرتبط بحساب قائم. إن كنت "
                 "أنت من طلب ذلك، فأدخل هذا الرمز لتسجيل الدخول إلى حسابك. ولم يتغير شيء في حسابك."),
    "delete": ("Confirm deleting your Sonobolt account · تأكيد حذف حسابك في Sonobolt",
               # "Confirm deleting your account in Sonobolt"
               "Enter this code to confirm that you want to delete your account. This cannot be undone.",
               # "Enter this code to confirm that you wish to delete your account. This cannot be undone."
               "أدخل هذا الرمز لتأكيد رغبتك في حذف حسابك. ولا يمكن التراجع عن ذلك."),
}


def compose_code(to: str, *, code: str, kind: str, minutes: int = 10, base: str = "", sender: str = "",
                 op: dict | None = None) -> EmailMessage:
    """The one-time code email, English then Arabic. The code is the only secret in it; it goes in no log."""
    subject, line_en, line_ar = CODE_TEXT[kind]
    en = ["Hello,", line_en, f"Your code: {code}", f"It works for {minutes} minutes and only once.",
          "If you did not ask for this, ignore this email: nothing happens without the code. Never share it.",
          "Sonobolt"]
    ar = ["مرحباً،", line_ar, f"رمزك: {code}",          # "Hello," / "Your code:"
          f"يصلح لمدة {minutes} {'دقائق' if 3 <= minutes <= 10 else 'دقيقة'} ولمرة واحدة فقط.",          # "It is valid for N minutes and for one time only."
          # "If you did not ask for this, ignore this email: nothing happens without the code. Never share it."
          "إذا لم تطلب ذلك، فتجاهل هذه الرسالة: فلا يحدث شيء دون الرمز. ولا تُطلع أحداً عليه أبداً.",
          "Sonobolt"]
    return _email(subject, to, en, ar, sender=sender, base=base, op=op)


def send_code(settings, to: str, code: str | None, kind: str) -> bool:
    """One attempt, off the request so every answer takes the same time. ``code`` None (an email without an
    account, or the review account): the message is built all the same and not sent, so both cost the same work.
    Never raises; logs the error type only."""
    try:
        msg = compose_code(to, code=code or "000000", kind=kind,
                           base=(settings.public_url or "http://localhost").rstrip("/"),
                           sender=os.environ.get("DJAI_MAIL_FROM", ""), op=invoices.operator(settings))
        if code is None:
            msg.as_bytes()          # what the transport would serialise
            event("mail_skipped", what="code")          # logged like a send, so the work matches
            return False
        transport(settings, msg)
    except Exception as exc:              # noqa: BLE001 - the type only: SMTP errors can quote the address
        event("mail_failed", what="code", error=type(exc).__name__)
        return False
    event("mail_sent", what="code")
    return True


def read_dryrun(path) -> list[dict]:
    """The messages in a ``DJAI_MAIL_DRYRUN`` file, complete lines only: the writer may be appending as we read."""
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").split("\n")[:-1] if x]


def transport(settings, msg: EmailMessage) -> None:
    """Hand one message over, or raise."""
    if settings.mail_dryrun:
        line = json.dumps({"to": msg["To"], "subject": msg["Subject"], "reply_to": msg["Reply-To"],
                           "text": msg.get_body(("plain",)).get_content(),
                           "html": msg.get_body(("html",)).get_content()}) + "\n"
        fd = os.open(settings.mail_dryrun, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:                                    # one write per message, so lines don't interleave; readers
            os.write(fd, line.encode("utf-8"))  # still skip an unterminated last line (read_dryrun)
        finally:
            os.close(fd)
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
    settings = manager.settings
    base = (settings.public_url or "http://localhost").rstrip("/")
    customer = job["order"]["customer"]
    result, inv = job.get("result") or {}, manager.invoices.get(job["id"]) or {}
    songs = len(result.get("tracklist") or [])
    return compose(customer["email"], first_name=(customer.get("name") or "").split(" ")[0],
                   summary=f"{result.get('duration', '')} · {songs} songs · one file",
                   summary_ar=f"{result.get('duration', '')} · {songs_ar(songs)} · ملف واحد",          # ..., one file
                   op=invoices.operator(settings),
                   total=pricing.fmt_money(inv["total_amount"]) if inv else "",
                   invoice_url=f"{base}/api/jobs/{job['id']}/invoice.html", link=f"{base}/download/{token}",
                   hours=min(settings.retention_hours, round((expires - manager.clock()) / 3600, 1)),          # a late send: less
                   expires_at=expires, base=base,
                   sender=os.environ.get("DJAI_MAIL_FROM", ""))


def _record(manager, job: dict) -> bool:
    """Save the job (caller holds the lock). The job in memory is what counts, so a failed save must not fail
    a finished job, which would delete its mix: it is logged, and ``process_queue`` tries again until it holds."""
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
    with manager._lock:
        d = job.get("delivery") or {}
        if (d.get("state") != "pending" or job["id"] in manager._mail_busy or job.get("status") != "done"
                or job.get("audio_deleted_at") or job.get("takedown")):          # B8: no link to a mix taken down
            return False
        token = secrets.token_urlsafe(32)
        d["token_sha256"] = token_hash(token)
        if not _record(manager, job):                  # stored first: a link in the customer's hands must work
            return False
        manager._mail_busy.add(job["id"])
    expires = manager.settings.link_expiry(job["created_at"], manager.clock())
    # A crash after this send but before it is recorded leaves the delivery pending: the restart sends again with a
    # new token, so the first link stops working and the customer gets two emails. Accepted: it is rare, the customer
    # is never left without a working link, and nothing is captured twice (``Payments.settle`` is idempotent).
    try:
        transport(manager.settings, _message(manager, job, token, expires))
    except Exception as exc:              # noqa: BLE001 - the type only: SMTP errors can quote the address
        with manager._lock:
            d["attempts"] += 1
            d["next_at"] = manager.clock() + RETRY_S[min(d["attempts"], len(RETRY_S)) - 1]
            d["last_error"] = type(exc).__name__
            _record(manager, job)
            manager._mail_busy.discard(job["id"])          # in the same locked step as the attempt count: nobody sees one without the other
        event("mail_failed", job=job["id"], error=type(exc).__name__, attempts=d["attempts"])
        return False
    else:
        if manager.payments is not None:          # Terms 9.3: delivered when the link goes; only now is the delivered amount taken
            try:
                manager.payments.settle(job["id"])          # never raises for Stripe; a failure is alerted and the sweep retries
            except Exception as exc:          # noqa: BLE001 - the type only
                event("payment_settle_error", job=job["id"], error=type(exc).__name__)
        with manager._lock:
            d.update(state="sent", sent_at=manager.clock(), attempts=d["attempts"] + 1)
            d.pop("last_error", None)
            job["expires_at"] = expires          # the time the email states is the time that holds
            _record(manager, job)
            manager._mail_busy.discard(job["id"])          # with the state change, as in the failure branch
        manager.invoices.delivered(job["id"], d["sent_at"])          # Terms 9.3: delivered when the link goes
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
    """The owner's resend (a delivery problem is ours to fix): a new link and a fresh period, but never past 48 hours
    from the order (``Settings.link_expiry``)."""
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


def send_withdrawn(manager, job: dict) -> bool:
    """C6: one attempt at the withdrawal confirmation, off the request (Terms 10.10). Never raises; a failure is
    logged by type only. ponytail: no retry queue, add one if withdrawals go unconfirmed."""
    customer = (job.get("order") or {}).get("customer") or {}
    if not customer.get("email"):
        return False
    settings = manager.settings
    inv = manager.invoices.get(job["id"]) or {}
    try:
        transport(settings, compose_withdrawn(
            customer["email"], first_name=(customer.get("name") or "").split(" ")[0],
            reference=inv.get("number") or job["id"][:8], at=job.get("withdrawn_at") or manager.clock(),
            base=(settings.public_url or "http://localhost").rstrip("/"), sender=os.environ.get("DJAI_MAIL_FROM", ""),
            op=invoices.operator(settings)))
    except Exception as exc:              # noqa: BLE001 - the type only: SMTP errors can quote the address
        event("mail_failed", job=job["id"], what="withdrawn", error=type(exc).__name__)
        return False
    event("mail_sent", job=job["id"], what="withdrawn")
    return True


def compose_receipt(to: str, *, first_name: str, reference: str, length: str, minutes: int, hold: str, hours: float,
                    invoice_url: str = "", copy: bool = False, base: str = "", sender: str = "",
                    op: dict | None = None) -> EmailMessage:
    """The receipt at payment (the card hold is confirmed): what was ordered and what happens next. ``copy``: the
    owner's copy of the same message (its subject says so); the text holds no download link, since none exists yet."""
    en = [f"Hello {first_name}," if first_name else "Hello,",
          "Thank you. We have your order, and the hold on your card is in place.",
          f"Order: {reference}", f"Estimated length: {length}",
          f"We hold up to {hold} on your card. You pay only for the exact length of the mix we deliver, and nothing "
          "if we cannot deliver it.",
          f"When your mix is ready we email you a private download link. It stays open for up to {hours:g} hours from "
          "that email. The mix is the only copy: we keep no backup.",
          f"Your invoice: {invoice_url}" if invoice_url else "",
          f"For any question, write to {SUPPORT}.", "With thanks,\nSonobolt"]
    ar = [f"مرحباً {first_name}،" if first_name else "مرحباً،",          # "Hello ...,"
          # "Thank you. We have received your order, and the amount has been held on your card."
          "شكراً لك. استلمنا طلبك، وتم حجز المبلغ على بطاقتك.",
          f"الطلب: {reference}",          # "Order:"
          f"المدة المقدّرة: {invoices._length_ar(minutes)}",          # "Estimated length:"
          # "We hold up to ... on your card. You pay only for the exact length of the mix we deliver, and you pay
          # nothing if we cannot deliver it."
          f"نحجز على بطاقتك مبلغاً يصل إلى {hold}. ولا تدفع إلا عن المدة الفعلية للمكس الذي نسلّمه، ولا تدفع شيئاً "
          "إذا لم نتمكن من تسليمه.",
          # "When your mix is ready we send you a private download link by email. It stays open for N hours from
          # that email. The mix is the only copy: we keep no backup copy."
          f"عندما يصبح مكسك جاهزاً نرسل إليك رابط تنزيل خاصاً بالبريد الإلكتروني. يبقى الرابط مفتوحاً لمدة "
          f"{hours:g} ساعة كحد أقصى من وقت إرسال ذلك البريد. والمكس هو النسخة الوحيدة: لا نحتفظ بأي نسخة احتياطية.",
          f"فاتورتك: {invoice_url}" if invoice_url else "",          # "Your invoice:"
          f"لأي استفسار، راسلنا على {SUPPORT}.",          # "For any question, write to us at ..."
          "مع الشكر،\nSonobolt"]          # "With thanks,"
    subject = (f"[Copy] Receipt for order {reference}" if copy else "Your Sonobolt order · طلبك في Sonobolt")
    return _email(subject, to, en, ar, sender=sender, base=base, op=op)


def compose_reminder(to: str, *, first_name: str, expires_at: float, base: str = "", sender: str = "",
                     op: dict | None = None) -> EmailMessage:
    """One reminder, sent only while the link is still open and the mix has not been downloaded."""
    until = datetime.fromtimestamp(expires_at, GST)
    en = [f"Hello {first_name}," if first_name else "Hello,", "Your mix is still waiting to be downloaded.",
          f"Your download link closes at {until:%H:%M}, Gulf Standard Time, on {until:%d %B %Y}. Please use the link "
          "in the email we sent you when your mix was ready.",
          "After that the mix is deleted. We keep no copy, so it cannot be restored, and a new mix would be a new order.",
          f"If the link does not work, write to {SUPPORT} before it closes.", "With thanks,\nSonobolt"]
    ar = [f"مرحباً {first_name}،" if first_name else "مرحباً،",
          "مكسك لا يزال بانتظار تنزيله.",          # "Your mix is still waiting to be downloaded."
          # "Your download link closes at HH:MM Gulf Standard Time, on DD/MM/YYYY. Please use the link in the email
          # we sent you when your mix was ready."
          f"يُغلق رابط التنزيل الساعة {until:%H:%M} بتوقيت الخليج الرسمي، يوم {until:%d/%m/%Y}. يُرجى استخدام الرابط "
          "الوارد في البريد الذي أرسلناه إليك عندما أصبح مكسك جاهزاً.",
          # "After that the mix is deleted. We keep no copy, so it cannot be restored, and a new mix would be a new
          # order."
          "بعد ذلك يُحذف المكس. ولا نحتفظ بأي نسخة، ولذلك لا يمكن استعادته، وأي مكس جديد يُعدّ طلباً جديداً.",
          # "If the link does not work, write to us at ... before it closes."
          f"إذا لم يعمل الرابط، فراسلنا على {SUPPORT} قبل إغلاقه.",
          "مع الشكر،\nSonobolt"]
    return _email("Your mix link closes soon · رابط مكسك يُغلق قريباً", to, en, ar, sender=sender, base=base, op=op)
