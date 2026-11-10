"""Invoice records for mix orders (ledger DJAI-064, DJAI-067).

One invoice per order, issued when the order is placed, stored under
``DATA_DIR/invoices/<job id>.json`` -- outside the job's audio folders, so the
retention cleanup never touches it. Numbers are sequential per installation:
``DJAI-<year>-<NNNNNN>`` (counter in ``invoices/sequence.json``).

Billing by actual length (DJAI-067): at issue the invoice carries the quote for the
requested length (``billing: "quoted"``, total = the quoted maximum). When the mix is
ready ``finalize`` re-prices it for the delivered mix duration (pro-rata per minute,
capped at the quote) and sets ``billing: "final"``. Both lengths are kept:
``requested`` and ``delivered``. No VAT line.

The page is in English and Arabic (Consumer Protection Law 15/2020 Art 8(4)); each Arabic label's
back-translation is beside it. It names the seller as Cabinet Resolution 66/2023 Art 6(1) asks, is titled
"Invoice", never "Tax Invoice", and has no VAT line: the seller is not VAT-registered (VAT Decree-Law 8/2017
Art 65(4)). ``delivered_at`` is when the download link was emailed (Terms 9.3).

Without payment keys (development) every invoice stays ``unpaid`` with the note "payment integration pending".
With them (payments.py) ``set_payment`` records the Stripe ids and the state of the card hold, and the invoice is
``paid`` once the delivered amount is captured. If the mix cannot be made the invoice is marked ``void``
(nothing is owed, the hold is released); it is never deleted.
"""
from __future__ import annotations

import html
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import pricing
from .util import atomic_write_json

STATUS_UNPAID = "unpaid"
STATUS_NOTE = "unpaid (payment integration pending)"
SELLER = "Quotesdone Technologies (كوتس دن للتكنولوجيا)"
# B2/B3: the Operator of Terms 1.1, as on the trade licence. The licence holds no street address; the address is
# the one the owner gave on 8 Nov 2026 (Settings.operator_address replaces it).
OPERATOR = {"name": SELLER,
            "service": "Sonobolt, a service of Quotesdone Technologies",
            "service_ar": "Sonobolt، خدمة تقدّمها كوتس دن للتكنولوجيا",
            # back-translation: "Sonobolt, a service provided by Quotesdone Technologies"
            "legal_form": "Sole Establishment", "legal_form_ar": "مؤسسة فردية",
            "licence": "E Trader (Professional) licence no. 1633275 (Dubai DET); register no. 2883503",
            "licence_ar": "رخصة تاجر (مهنية) رقم 1633275 (دائرة الاقتصاد والسياحة في دبي)، رقم السجل 2883503",
            # back-translation: "Trader licence (professional) no. 1633275 (Department of Economy and Tourism in
            # Dubai), register no. 2883503". The words of Terms 1.1 (docs/legal) and of the site footer.
            "address": "Botanica, Jumeirah Village Circle (JVC), Dubai, United Arab Emirates",
            "address_ar": "بوتانيكا، قرية جميرا الدائرية (JVC)، دبي، الإمارات العربية المتحدة",
            # back-translation: "Botanica, Jumeirah Village Circle (JVC), Dubai, United Arab Emirates"
            "phone": "+971 56 791 8605", "email": "support@sonobolt.com", "general_email": "info@sonobolt.com"}
PAYMENT_STATUS = {          # payment state -> (invoice status, note)
    "awaiting": (STATUS_UNPAID, "unpaid (waiting for the card payment)"),
    "authorized": (STATUS_UNPAID, "unpaid (the quote is held on your card; only the final amount is charged)"),
    "capture_failed": (STATUS_UNPAID, "unpaid (the card hold could not be charged yet; we will retry)"),
    "captured": ("paid", "paid by card"),
    "released": (STATUS_UNPAID, "unpaid (the card hold was released; nothing was charged)"),
    "refunded": (STATUS_UNPAID, "refunded to your card")}
PRESET_AR = {**{k: p["label_ar"] for k, p in pricing.PRESETS.items()}, "clean": "مكس نظيف"}   # ..., clean mix
BILLING_QUOTED = ("quote for the requested length; the final amount is set from the delivered "
                  "mix length when the mix is ready, never more than this quote")
BILLING_FINAL = "billed for the delivered mix length (pro-rata per minute, at most the quote)"


def operator(settings) -> dict:
    """The Operator's details with the owner's address once given."""
    return {**OPERATOR, **({"address": settings.operator_address} if settings.operator_address else {}),
            **({"address_ar": settings.operator_address_ar} if settings.operator_address_ar else {})}


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class InvoiceStore:
    def __init__(self, root: Path, clock=time.time, seller: dict | None = None):
        self.root = Path(root)
        self.clock = clock
        self.seller = seller or OPERATOR
        self._lock = threading.Lock()

    def path(self, job_id: str) -> Path:
        return self.root / f"{job_id}.json"

    def _next_number(self, year: int) -> str:
        self.root.mkdir(parents=True, exist_ok=True)
        seq_p = self.root / "sequence.json"
        seq = json.loads(seq_p.read_text()) if seq_p.exists() else {}
        n = int(seq.get(str(year), 0)) + 1
        seq[str(year)] = n
        tmp = seq_p.with_name("sequence.json.tmp")
        tmp.write_text(json.dumps(seq))
        tmp.replace(seq_p)
        return f"DJAI-{year}-{n:06d}"

    def create(self, job_id: str, *, customer: dict, quote: dict) -> dict:
        with self._lock:
            existing = self.get(job_id)
            if existing:
                return existing
            now = self.clock()
            number = self._next_number(datetime.fromtimestamp(now, timezone.utc).year)
            unit = {"mix_per_hour": pricing.money(pricing.RATE_PER_HOUR)}
            if quote["clean"]:
                unit["clean_per_hour"] = pricing.money(pricing.CLEAN_PER_HOUR)
            inv = {"number": number, "issued_at": now, "issued_at_iso": iso(now),
                   "seller": SELLER, "seller_details": self.seller, "job_id": job_id,
                   "customer": {"name": customer.get("name", ""), "email": customer.get("email", "")},
                   "preset": quote["preset"], "preset_label": quote["preset_label"],
                   # billed length (= requested until the invoice is finalized)
                   "hours": quote["hours"], "minutes": quote["minutes"], "length": quote["length"],
                   "requested": {"hours": quote["hours"], "minutes": quote["minutes"],
                                 "length": quote["length"]},
                   "delivered": None,
                   "clean": quote["clean"],
                   "unit_prices": unit,
                   "quote": {"lines": quote["lines"], "total_amount": quote["total_amount"]},
                   "quoted_total": quote["total_amount"],
                   "lines": quote["lines"], "currency": quote["currency"],
                   "total_amount": quote["total_amount"],
                   "billing": "quoted",
                   "billing_note": BILLING_QUOTED,
                   "status": STATUS_UNPAID, "status_note": STATUS_NOTE,
                   "history": [{"at": now, "event": "issued"}]}
            atomic_write_json(self.path(job_id), inv)
            return inv

    def get(self, job_id: str) -> dict | None:
        p = self.path(job_id)
        try:
            return json.loads(p.read_text())
        except (OSError, ValueError):
            return None

    def finalize(self, job_id: str, delivered_seconds: float) -> dict | None:
        """Re-price the invoice for the delivered mix duration (DJAI-067). Idempotent;
        a void invoice is left alone. Status stays unpaid (payment integration pending)."""
        with self._lock:
            inv = self.get(job_id)
            if inv is None or inv.get("status") == "void" or inv.get("billing") == "final":
                return inv
            inv.setdefault("requested", {"hours": inv["hours"], "minutes": inv["minutes"], "length": inv["length"]})
            inv.setdefault("quoted_total", inv["total_amount"])      # invoices issued before DJAI-067
            q = {"preset": inv["preset"], "clean": inv["clean"], "minutes": inv["requested"]["minutes"],
                 "total_amount": inv["quoted_total"]}
            b = pricing.bill_delivered(q, delivered_seconds)
            inv["delivered"] = {"duration_s": b["delivered_seconds"], "minutes": b["delivered_minutes"],
                                "length": b["delivered_length"]}
            inv["hours"], inv["minutes"], inv["length"] = b["billed_hours"], b["billed_minutes"], b["billed_length"]
            inv["capped_at_quote"] = b["capped"]
            inv["lines"] = b["lines"]
            inv["total_amount"] = b["total_amount"]
            inv["billing"] = "final"
            inv["billing_note"] = BILLING_FINAL + (" — capped at the quoted length" if b["capped"] else "")
            now = self.clock()
            inv["finalized_at"] = now
            inv["history"].append({"at": now, "event": "finalized", "delivered_minutes": b["delivered_minutes"],
                                   "total_amount": b["total_amount"]})
            atomic_write_json(self.path(job_id), inv)
            return inv

    def set_payment(self, job_id: str, pay: dict) -> dict | None:
        """Record the Stripe ids and the hold's state (payments.py). ``paid`` once captured; a void invoice stays void."""
        with self._lock:
            inv = self.get(job_id)
            if inv is None:
                return None
            state = pay.get("status")
            inv["payment"] = {"provider": pay.get("provider", "stripe"), "state": state,
                              **{k: pay[k] for k in ("session", "intent", "captured_amount") if pay.get(k)}}
            if inv.get("status") != "void":
                inv["status"], inv["status_note"] = PAYMENT_STATUS.get(state, (inv["status"], inv["status_note"]))
            inv["history"].append({"at": self.clock(), "event": f"payment {state}"})
            atomic_write_json(self.path(job_id), inv)
            return inv

    def delivered(self, job_id: str, at: float) -> None:
        """The first send of the download link (Terms 9.3): the delivery date the invoice shows."""
        with self._lock:
            inv = self.get(job_id)
            if inv is not None and not inv.get("delivered_at"):
                inv["delivered_at"] = at
                atomic_write_json(self.path(job_id), inv)

    def void(self, job_id: str, reason: str) -> dict | None:
        with self._lock:
            inv = self.get(job_id)
            if inv is None or inv.get("status") == "void":
                return inv
            inv["status"] = "void"
            inv["status_note"] = f"void — {reason}; nothing is owed"
            inv["history"].append({"at": self.clock(), "event": "void", "reason": reason})
            atomic_write_json(self.path(job_id), inv)
            return inv


def public_summary(inv: dict) -> dict:
    req, dlv = inv.get("requested") or {}, inv.get("delivered") or {}
    return {"number": inv["number"], "issued_at": inv["issued_at"], "total_amount": inv["total_amount"],
            "quoted_total": inv.get("quoted_total", inv["total_amount"]),
            "billing": inv.get("billing", "quoted"), "requested_length": req.get("length", inv.get("length")),
            "delivered_length": dlv.get("length"),
            "currency": inv["currency"], "status": inv["status"], "status_note": inv["status_note"],
            "url": f"/api/jobs/{inv['job_id']}/invoice", "html_url": f"/api/jobs/{inv['job_id']}/invoice.html"}


def _length_ar(minutes) -> str:
    """"2 h 52 min" in Arabic: "2 ساعة و52 دقيقة" (2 hours and 52 minutes)."""
    h, m = divmod(int(minutes), 60)
    return " و".join(x for x in (f"{h} ساعة" if h else "", f"{m} دقيقة" if m else "") if x) or "0 دقيقة"



# The letterhead (DJAI-249: the invoice a customer gets is a Sonobolt document, not a QuotesDone one). The
# lockup is the brand kit's horizontal logo for a dark ground, copied into the app's assets by
# ``site-v3/build.mjs --app``; colours and type are the light theme of docs/brand/kit/tokens.css.
LOGO = "/assets/sonobolt-horizontal-on-dark.svg"
LOGO_SIZE = (170, 28)          # the lockup's 462.9 x 76.4 viewBox at 28 px high (the kit's minimum is 20 px)
FOOTER_LINE = "Sonobolt is a service of Quotesdone Technologies"
FOOTER_LINE_AR = "Sonobolt خدمة تقدّمها كوتس دن للتكنولوجيا"
# back-translation: "Sonobolt is a service provided by Quotesdone Technologies"
STYLE = """
 @font-face { font-family: "Host Grotesk"; src: url(/assets/fonts/host-grotesk.woff2) format("woff2"); font-weight: 400 600; font-display: swap; }
 @font-face { font-family: "Martian Mono"; src: url(/assets/fonts/martian-mono.woff2) format("woff2"); font-weight: 400; font-display: swap; }
 :root { --ink: #0B0B0C; --paper: #F4F4F2; --surface: #EAEAE7; --sheet: #FFFFFF; --line: #D4D4D0; --line-strong: #77777C;
         --muted: #55555A; --muted-on-ink: #A8A8AD; --danger: #AE3126; --danger-surface: #F6E3E0; --success: #1C6B45;
         --success-surface: #DFEDE5; --ink-hover: #2E2E32;
         --body: "Host Grotesk", system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans Arabic", "Geeza Pro", Tahoma, sans-serif;
         --mono: "Martian Mono", ui-monospace, Menlo, Consolas, monospace; }
 * { box-sizing: border-box; }
 html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
 body { margin: 0; padding: 32px 16px 48px; background: var(--surface); color: var(--ink); font: 400 14px/1.55 var(--body);
        -webkit-font-smoothing: antialiased; }
 .sheet { max-width: 794px; margin: 0 auto; background: var(--sheet); }
 .ar { display: block; text-align: right; }
 .num { font-family: var(--mono); font-size: 13px; letter-spacing: 0; }
 .band { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
         background: var(--ink); color: var(--paper); padding: 24px 48px; }
 .logo { display: block; height: 28px; width: auto; }
 h1 { margin: 0; font: 400 25px/1.25 var(--mono); letter-spacing: -.02em; text-align: right; }
 h1 .ar { display: inline; font-family: var(--body); font-weight: 500; }
 h1 .sep { color: var(--muted-on-ink); padding: 0 8px; }
 .body { padding: 32px 48px 0; }
 h2 { display: flex; justify-content: space-between; gap: 16px; margin: 0 0 8px; padding-bottom: 4px;
      border-bottom: 1px solid var(--ink); font-size: 13px; font-weight: 500; letter-spacing: .04em; color: var(--ink); }
 h2 .ar { letter-spacing: 0; }
 dl { margin: 0; } dt { color: var(--muted); font-size: 13px; } dd { margin: 0; }
 .pair { display: flex; flex-wrap: wrap; justify-content: space-between; column-gap: 12px; }
 .pair > .ar { margin-left: auto; }
 .facts { display: grid; grid-template-columns: 1.3fr 1fr 1fr 1.3fr; gap: 16px 24px; padding-bottom: 24px;
          border-bottom: 1px solid var(--line); }
 .facts dd { margin-top: 4px; } .facts.three { grid-template-columns: 1.3fr 1fr 2fr; }
 .facts .big { font: 400 16px/1.4 var(--mono); white-space: nowrap; }
 .status { display: inline-block; padding: 4px 12px; border: 1px solid var(--ink); border-radius: 2px; font-size: 13px; font-weight: 500;
           line-height: 1.25; }
 .status .ar { margin-top: 2px; }
 .status.paid { color: var(--success); background: var(--success-surface); border-color: var(--success); }
 .status.void { color: var(--danger); background: var(--danger-surface); border-color: var(--danger); }
 .parties { display: grid; grid-template-columns: 1fr 1fr; gap: 24px 32px; margin-top: 24px; }
 .party p { margin: 0; } .party .brand { font-weight: 600; font-size: 16px; }
 .party .muted, .muted { color: var(--muted); }
 section { margin-top: 32px; }
 .details { display: grid; grid-template-columns: 240px 1fr; gap: 8px 24px; }
 code { font: 400 12px/1.55 var(--mono); overflow-wrap: anywhere; }
 table { width: 100%; border-collapse: collapse; }
 th, td { padding: 12px 8px 12px 0; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
 th { font-size: 13px; font-weight: 500; letter-spacing: .04em; color: var(--muted); border-bottom-color: var(--ink); }
 .r { text-align: right; white-space: nowrap; padding-right: 0; padding-left: 8px; }
 .total td { border-bottom: 0; border-top: 2px solid var(--ink); padding-top: 16px; font-weight: 500; font-size: 16px; }
 .total .num { font-size: 20px; }
 .note { margin: 16px 0 0; color: var(--muted); }
 .notes p { margin: 0; color: var(--muted); }
 .legal { margin-top: 48px; padding: 24px 48px 32px; border-top: 1px solid var(--line); background: var(--paper);
          font-size: 13px; line-height: 1.5; color: var(--muted); }
 .legal .lead { margin: 0 0 12px; color: var(--ink); font-weight: 500; }
 .legal .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 16px 32px; }
 .legal p { margin: 0; } .legal .contact { margin-top: 12px; color: var(--ink); }
 .actions { max-width: 794px; margin: 24px auto 0; }
 .print { min-height: 48px; padding: 0 24px; border: 0; border-radius: 2px; background: var(--ink); color: var(--paper);
          font: 500 16px var(--body); cursor: pointer; }
 .print:hover { background: var(--ink-hover); }
 .print:focus-visible { outline: 2px solid var(--ink); outline-offset: 2px; }
 @media (max-width: 520px) {
   body { padding: 0 0 32px; background: var(--sheet); }
   .band { padding: 16px; } .logo { height: 24px; } h1 { font-size: 20px; }
   .body { padding: 24px 16px 0; } .legal { padding: 24px 16px; }
   .facts, .facts.three { grid-template-columns: 1fr 1fr; } .facts .big { font-size: 15px; }
   .parties, .legal .cols { grid-template-columns: 1fr; }
   .details { grid-template-columns: 1fr; gap: 0; } .details dd { margin: 2px 0 12px; }
   thead { display: none; }
   tr { display: grid; grid-template-columns: auto 1fr auto; column-gap: 12px; padding: 12px 0; border-bottom: 1px solid var(--line); }
   td { padding: 0; border: 0; } td.r { padding: 0; text-align: left; }
   tr td:first-child { grid-column: 1 / -1; margin-bottom: 4px; } tr td:last-child { text-align: right; }
   tr.total { grid-template-columns: 1fr auto; border-bottom: 0; border-top: 2px solid var(--ink); padding-top: 16px; }
   tr.total td:first-child { grid-column: auto; } .total td { border: 0; padding: 0; }
   .actions { padding: 0 16px; } .print { width: 100%; }
 }
 @page { size: A4; margin: 12mm 12mm 14mm; }
 @media print {
   body { padding: 0; background: var(--sheet); font-size: 11px; line-height: 1.45; }
   .sheet { max-width: none; }
   .band { padding: 16px 24px; }
   .body { padding: 16px 24px 0; }
   dt, h2, th, .status, .num { font-size: 11px; } code { font-size: 10px; }
   section { margin-top: 16px; } .facts { padding-bottom: 12px; gap: 12px 24px; } .parties { margin-top: 16px; }
   .facts .big { font-size: 14px; } .party .brand { font-size: 13px; }
   .details { gap: 4px 24px; }
   th, td { padding-top: 8px; padding-bottom: 8px; } .total td { padding-top: 12px; font-size: 13px; } .total .num { font-size: 16px; }
   .note { margin-top: 8px; }
   .legal { margin-top: 24px; padding: 12px 24px; font-size: 10px; }
   .actions { display: none; }
   .band, .facts, .party, tr, .total, .note, .notes, .legal { break-inside: avoid; }
   h2 { break-after: avoid; }
 }
"""


def render_html(inv: dict, retention_hours: float = 24) -> str:
    """Self-contained printable page in English and Arabic: the Sonobolt letterhead (a dark band with the logo and
    the title, the seller and the customer, the order, the items, the totals, the notes, and a footer naming
    Quotesdone Technologies with its licence and address), A4 in print, one column on a phone. Each Arabic text is
    followed by its back-translation in a comment."""
    e = lambda x: html.escape(str(x if x is not None else ""))       # noqa: E731

    def bi(en, ar) -> str:
        return f'{e(en)}<span class="ar" lang="ar" dir="rtl">{e(ar)}</span>'

    cur = inv["currency"]
    rows = "".join(
        f"<tr><td>{bi(line['description'], PRESET_AR.get(line['code'].removeprefix('mix_'), '') + ' — ' + _length_ar(line['minutes']))}</td>"
        f"<td class=r>{line['quantity_hours']:g} h</td>"
        f"<td class=\"r num\">{e(cur)} {e(line['unit_price'])} / h</td><td class=\"r num\">{e(cur)} {e(line['amount'])}</td></tr>"
        for line in inv["lines"])
    req = inv.get("requested") or {"length": inv["length"], "hours": inv["hours"], "minutes": inv["minutes"]}
    dlv = inv.get("delivered")
    capped = inv.get("capped_at_quote")
    maximum = f"{cur} {inv.get('quoted_total', inv['total_amount'])}"
    if dlv:
        delivered = bi(dlv["length"] + (" (billed at the quoted length)" if capped else ""),
                       _length_ar(dlv["minutes"]) + (" (احتُسبت بالمدة الواردة في عرض السعر)" if capped else ""))
        # "(charged at the length stated in the quote)"
    elif inv.get("status") == "void":
        delivered = bi("none — the mix could not be made", "لا شيء — تعذّر إعداد المكس")
        # "nothing, the mix could not be made"
    else:
        delivered = bi(f"pending — the final amount is set from the delivered length when the mix is ready, "
                       f"at most {maximum}",
                       f"قيد الانتظار — يُحدَّد المبلغ النهائي وفق المدة المسلَّمة عند جاهزية المكس، بحد أقصى {maximum}")
        # "pending: the final amount is set by the delivered length when the mix is ready, at most ..."
    clean_row = (f"<dt class=\"pair\">{bi('Clean mix', 'مكس نظيف')}</dt><dd class=\"pair\">"
                 f"{bi('yes — requested (clean processing is a later feature)', 'نعم — مطلوب (المعالجة النظيفة ميزة لاحقة)')}</dd>"
                 if inv["clean"] else "")          # "yes, requested (clean processing is a later feature)"
    final = inv.get("billing", "final") == "final"
    total_label = bi(f"Total ({cur})" if final else f"Quoted total (maximum) ({cur})",
                     "الإجمالي (درهم إماراتي)" if final else "إجمالي عرض السعر (الحد الأقصى) (درهم إماراتي)")
    # "Total (UAE dirham)" / "Total of the quote (the maximum) (UAE dirham)"
    quoted = f"{cur} {inv.get('quoted_total')}"
    quote_note = ("<p class=\"note\">" + bi(
        f"Quoted for the requested length: {quoted}. Billed for the delivered length, never more than the quote.",
        f"عرض السعر للمدة المطلوبة: {quoted}. تُحتسب الفاتورة وفق المدة المسلَّمة، ولا تتجاوز عرض السعر أبداً.")
        + "</p>" if inv.get("billing") == "final" and inv.get("quoted_total") else "")
    # "Price quote for the requested length: ... The invoice is calculated by the delivered length, and never
    # exceeds the quote."

    def when(ts):
        return datetime.fromtimestamp(ts, timezone.utc).strftime("%d %B %Y, %H:%M UTC")
    delivered_at = (f"<div><dt class=\"pair\">{bi('Date delivered', 'تاريخ التسليم')}</dt><dd>{e(when(inv['delivered_at']))}</dd></div>"
                    if inv.get("delivered_at") else "")
    if inv.get("status") == "void":
        status = bi(inv["status_note"], "ملغاة — لا يُستحق أي مبلغ")          # "void, no amount is owed"
    elif inv.get("status") == "paid":
        status = bi(inv["status_note"], "مدفوعة بالبطاقة")          # "paid by card"
    elif inv.get("status") == "unpaid" and inv.get("payment"):
        status = bi(inv["status_note"], "غير مدفوعة")          # "unpaid"
    elif inv.get("status") == "unpaid":
        status = bi(inv["status_note"], "غير مدفوعة (لم يُفعَّل الدفع الإلكتروني بعد)")
        # "unpaid (online payment is not yet switched on)"
    else:
        status = e(inv["status_note"])
    tone = {"paid": "paid", "void": "void"}.get(inv.get("status"), "due")
    who = inv.get("customer")
    billed = (f"<b>{e(who['name'])}</b><br>{e(who['email'])}" if who
              else bi("The name and email given with the order (on file, not shown on this link)",
                      "الاسم والبريد الإلكتروني المقدَّمان مع الطلب (محفوظان لدينا، ولا يظهران في هذا الرابط)"))
    # "The name and email given with the order (kept by us, and not shown on this link)"
    s = {**OPERATOR, **(inv.get("seller_details") or {})}
    # Cabinet Resolution 66/2023 Art 6(1): the seller is named on the invoice, with its address and contact.
    seller = (f"<p class=\"brand\">Sonobolt</p><p>{bi(s['service'], s['service_ar'])}</p>"
              f"<p><b>{e(s['name'])}</b></p><p class=\"muted\">{bi(s['address'], s['address_ar'])}</p>"
              f"<p class=\"muted\">{e(s['phone'])} · {e(s['email'])}</p>")
    footer = (f"<p class=\"lead pair\">{bi(FOOTER_LINE, FOOTER_LINE_AR)}</p>"
              f"<div class=\"cols\"><p>{e(s['name'])}<br>{e(s['legal_form'])} · {e(s['licence'])}<br>{e(s['address'])}</p>"
              f"<p lang=\"ar\" dir=\"rtl\">{e(s['legal_form_ar'])} · {e(s['licence_ar'])}<br>{e(s['address_ar'])}</p></div>"
              f"<p class=\"contact\">{e(s['phone'])} · {e(s['email'])} · {e(s.get('general_email', ''))}</p>")
    online = bool(inv.get("payment"))
    notes = bi("Prices are pro-rata to the minute of the delivered mix. "
               + ("You pay by card through Stripe: the quote is held on your card and only the final amount is "
                  "charged. " if online else "Payment is not collected online yet. ")
               + f"The mix audio is deleted {retention_hours:g} hours after its download link is emailed; "
               "this invoice is kept.",
               "تُحتسب الأسعار بالتناسب مع كل دقيقة من المكس المسلَّم. "
               + ("يتم الدفع بالبطاقة عبر Stripe: يُحجز مبلغ عرض السعر على بطاقتك ولا يُخصم إلا المبلغ النهائي. "
                  if online else "لا يُحصَّل الدفع إلكترونياً بعد. ")
               + f"يُحذف الملف الصوتي للمكس بعد {retention_hours:g} ساعة من إرسال رابط تنزيله بالبريد الإلكتروني، "
               "وتُحفظ هذه الفاتورة.")
    # "Prices are calculated in proportion to each minute of the delivered mix. [Payment is by card through
    # Stripe: the quote amount is held on your card and only the final amount is charged. | Payment is not yet
    # collected online.] The mix's audio file is deleted N hours after its download link is sent by email, and
    # this invoice is kept."
    # New headings: "من" = "From"; "تفاصيل الطلب" = "Order details"; "ملاحظات" = "Notes"; "الحالة" = "Status".
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sonobolt invoice {e(inv['number'])}</title>
<style>{STYLE}</style></head><body>
<main class="sheet">
<header class="band">
 <img class="logo" src="{LOGO}" alt="Sonobolt" width="{LOGO_SIZE[0]}" height="{LOGO_SIZE[1]}">
 <h1>Invoice<span class="sep" aria-hidden="true">/</span><span class="ar" lang="ar" dir="rtl">فاتورة</span></h1>
</header>
<div class="body">
<dl class="facts{"" if delivered_at else " three"}">
 <div><dt class="pair">{bi('Invoice number', 'رقم الفاتورة')}</dt><dd class="big">{e(inv['number'])}</dd></div>
 <div><dt class="pair">{bi('Date of issue', 'تاريخ الإصدار')}</dt><dd>{e(when(inv['issued_at']))}</dd></div>
 {delivered_at}
 <div><dt class="pair">{bi('Status', 'الحالة')}</dt><dd><span class="status {tone}" id="status">{status}</span></dd></div>
</dl>
<div class="parties">
 <div class="party"><h2>{bi('From', 'من')}</h2>{seller}</div>
 <div class="party"><h2>{bi('Billed to', 'العميل')}</h2><p>{billed}</p></div>
</div>
<section>
 <h2>{bi('Order details', 'تفاصيل الطلب')}</h2>
 <dl class="details">
  <dt class="pair">{bi('Order (job id)', 'رقم الطلب')}</dt><dd><code>{e(inv['job_id'])}</code></dd>
  <dt class="pair">{bi('Style', 'النوع')}</dt><dd class="pair">{bi(inv['preset_label'], PRESET_AR.get(inv['preset'], ''))}</dd>
  <dt class="pair">{bi('Requested length', 'المدة المطلوبة')}</dt><dd class="pair">{bi(f"{req['length']} ({req['hours']:g} h)", _length_ar(req.get('minutes', round(req['hours'] * 60))))}</dd>
  <dt class="pair">{bi('Delivered length', 'المدة المسلَّمة')}</dt><dd class="pair">{delivered}</dd>
  {clean_row}
 </dl>
</section>
<section>
<table>
 <thead><tr><th>{bi('Item', 'البند')}</th><th class=r>{bi('Quantity', 'الكمية')}</th><th class=r>{bi('Unit price', 'سعر الوحدة')}</th><th class=r>{bi('Amount', 'المبلغ')}</th></tr></thead>
 <tbody>{rows}
 <tr class="total"><td colspan=3>{total_label}</td><td class="r num">{e(cur)} {e(inv['total_amount'])}</td></tr></tbody>
</table>
{quote_note}
</section>
<section class="notes"><h2>{bi('Notes', 'ملاحظات')}</h2><p>{notes}</p></section>
</div>
<footer class="legal">{footer}</footer>
</main>
<div class="actions"><button class="print" onclick="window.print()">Print / Save as PDF · طباعة / حفظ بصيغة PDF</button></div>
</body></html>"""
