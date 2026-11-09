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


def render_html(inv: dict, retention_hours: float = 24) -> str:
    """Self-contained printable page in English and Arabic (white, A4-friendly; "Print / Save as PDF").
    Each Arabic text is followed by its back-translation in a comment."""
    e = lambda x: html.escape(str(x if x is not None else ""))       # noqa: E731

    def bi(en, ar) -> str:
        return f'{e(en)}<span class="ar" lang="ar" dir="rtl">{e(ar)}</span>'

    cur = inv["currency"]
    rows = "".join(
        f"<tr><td>{bi(line['description'], PRESET_AR.get(line['code'].removeprefix('mix_'), '') + ' — ' + _length_ar(line['minutes']))}</td>"
        f"<td class=r>{line['quantity_hours']:g} h</td>"
        f"<td class=r>{e(cur)} {e(line['unit_price'])} / h</td><td class=r>{e(cur)} {e(line['amount'])}</td></tr>"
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
    clean_row = (f"<dt>{bi('Clean mix', 'مكس نظيف')}</dt><dd>"
                 f"{bi('yes — requested (clean processing is a later feature)', 'نعم — مطلوب (المعالجة النظيفة ميزة لاحقة)')}</dd>"
                 if inv["clean"] else "")          # "yes, requested (clean processing is a later feature)"
    final = inv.get("billing", "final") == "final"
    total_label = bi(f"Total ({cur})" if final else f"Quoted total (maximum) ({cur})",
                     "الإجمالي (درهم إماراتي)" if final else "إجمالي عرض السعر (الحد الأقصى) (درهم إماراتي)")
    # "Total (UAE dirham)" / "Total of the quote (the maximum) (UAE dirham)"
    quoted = f"{cur} {inv.get('quoted_total')}"
    quote_note = ("<p class=\"muted\">" + bi(
        f"Quoted for the requested length: {quoted}. Billed for the delivered length, never more than the quote.",
        f"عرض السعر للمدة المطلوبة: {quoted}. تُحتسب الفاتورة وفق المدة المسلَّمة، ولا تتجاوز عرض السعر أبداً.")
        + "</p>" if inv.get("billing") == "final" and inv.get("quoted_total") else "")
    # "Price quote for the requested length: ... The invoice is calculated by the delivered length, and never
    # exceeds the quote."

    def when(ts):
        return datetime.fromtimestamp(ts, timezone.utc).strftime("%d %B %Y, %H:%M UTC")
    delivered_at = (f"<dt>{bi('Date delivered', 'تاريخ التسليم')}</dt><dd>{e(when(inv['delivered_at']))}</dd>"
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
    who = inv.get("customer")
    billed = (f"{e(who['name'])}<br>{e(who['email'])}" if who
              else bi("The name and email given with the order (on file, not shown on this link)",
                      "الاسم والبريد الإلكتروني المقدَّمان مع الطلب (محفوظان لدينا، ولا يظهران في هذا الرابط)"))
    # "The name and email given with the order (kept by us, and not shown on this link)"
    s = {**OPERATOR, **(inv.get("seller_details") or {})}
    seller = (f"<b>{e(s['name'])}</b>{bi(s['service'], s['service_ar'])}{bi(s['legal_form'], s['legal_form_ar'])}{bi(s['licence'], s['licence_ar'])}"
              f"{bi(s['address'], s['address_ar'])}{e(s['phone'])} · {e(s['email'])}")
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
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Invoice {e(inv['number'])}</title>
<style>
 @font-face {{ font-family: "Host Grotesk"; src: url(/assets/fonts/host-grotesk.woff2) format("woff2"); font-weight: 400 600; font-display: swap; }}
 body {{ font: 400 15px/1.5 "Host Grotesk", system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans Arabic", sans-serif; color: #0B0B0C;
        background: #fff; max-width: 780px; margin: 0 auto; padding: 40px 20px 64px; -webkit-font-smoothing: antialiased; }}
 .wm {{ display: block; height: 22px; width: auto; margin-bottom: 40px; }}
 h1 {{ font-size: 34px; font-weight: 500; letter-spacing: -.015em; line-height: 1.1; margin: 0; }} .muted {{ color: #5E5E60; }} .ar {{ display: block; text-align: right; }}
 .head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; flex-wrap: wrap; margin-bottom: 32px; }}
 table {{ width: 100%; border-collapse: collapse; margin: 24px 0; }}
 th, td {{ padding: 12px 8px 12px 0; border-bottom: 1px solid #D8D8D6; text-align: left; vertical-align: top; }}
 th {{ font-size: 12px; font-weight: 500; letter-spacing: .04em; color: #5E5E60; }}
 .r {{ text-align: right; white-space: nowrap; padding-right: 0; }} .total td {{ font-weight: 500; font-size: 18px; border-bottom: 0; }}
 .status {{ display: inline-block; padding: 4px 12px; border: 1px solid #0B0B0C; border-radius: 999px; font-size: 12px; font-weight: 500; }}
 dl {{ display: grid; grid-template-columns: 190px 1fr; gap: 8px 16px; margin: 0; }} dt {{ color: #5E5E60; }} dd {{ margin: 0; }}
 code {{ font-size: 13px; overflow-wrap: anywhere; }}
 .print {{ margin-top: 32px; min-height: 48px; padding: 0 26px; border: 0; border-radius: 999px; background: #0B0B0C; color: #F4F4F2; font: 500 16px "Host Grotesk", system-ui, sans-serif; cursor: pointer; }}
 @media print {{ .print {{ display: none; }} body {{ padding: 0; }} }}
 @media (max-width: 520px) {{ dl {{ grid-template-columns: 1fr; gap: 2px; }} dd {{ margin-bottom: 12px; }} h1 {{ font-size: 28px; }} }}
</style></head><body>
<img class="wm" src="/assets/wordmark-ink.svg" alt="Sonobolt" width="113" height="22">
<div class="head">
 <div><h1>{bi('Invoice', 'فاتورة')}</h1><div class="muted" style="margin-top:8px">{seller}</div></div>
 <div style="text-align:right"><div><b>{e(inv['number'])}</b></div><div class="muted">{e(when(inv['issued_at']))}</div>
  <div style="margin-top:6px"><span class="status" id="status">{status}</span></div></div>
</div>
<dl>
 <dt>{bi('Invoice number', 'رقم الفاتورة')}</dt><dd>{e(inv['number'])}</dd>
 <dt>{bi('Date of issue', 'تاريخ الإصدار')}</dt><dd>{e(when(inv['issued_at']))}</dd>
 {delivered_at}
 <dt>{bi('Billed to', 'العميل')}</dt><dd>{billed}</dd>
 <dt>{bi('Order (job id)', 'رقم الطلب')}</dt><dd><code>{e(inv['job_id'])}</code></dd>
 <dt>{bi('Style', 'النوع')}</dt><dd>{bi(inv['preset_label'], PRESET_AR.get(inv['preset'], ''))}</dd>
 <dt>{bi('Requested length', 'المدة المطلوبة')}</dt><dd>{bi(f"{req['length']} ({req['hours']:g} h)", _length_ar(req.get('minutes', round(req['hours'] * 60))))}</dd>
 <dt>{bi('Delivered length', 'المدة المسلَّمة')}</dt><dd>{delivered}</dd>
 {clean_row}
</dl>
<table>
 <thead><tr><th>{bi('Item', 'البند')}</th><th class=r>{bi('Quantity', 'الكمية')}</th><th class=r>{bi('Unit price', 'سعر الوحدة')}</th><th class=r>{bi('Amount', 'المبلغ')}</th></tr></thead>
 <tbody>{rows}
 <tr class="total"><td colspan=3>{total_label}</td><td class=r>{e(cur)} {e(inv['total_amount'])}</td></tr></tbody>
</table>
{quote_note}<p class="muted">{notes}</p>
<button class="print" onclick="window.print()">Print / Save as PDF · طباعة / حفظ بصيغة PDF</button>
</body></html>"""
