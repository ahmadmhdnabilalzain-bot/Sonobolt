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

Payment integration is not built: every invoice is ``unpaid`` with the note
"payment integration pending". If the mix cannot be made the invoice is marked
``void`` (nothing is owed); it is never deleted.
"""
from __future__ import annotations

import html
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import pricing

STATUS_UNPAID = "unpaid"
STATUS_NOTE = "unpaid (payment integration pending)"
SELLER = "DJAI Mix"
BILLING_QUOTED = ("quote for the requested length; the final amount is set from the delivered "
                  "mix length when the mix is ready, never more than this quote")
BILLING_FINAL = "billed for the delivered mix length (pro-rata per minute, at most the quote)"


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class InvoiceStore:
    def __init__(self, root: Path, clock=time.time):
        self.root = Path(root)
        self.clock = clock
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
        from .jobs import atomic_write_json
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
                   "seller": SELLER, "job_id": job_id,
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
        from .jobs import atomic_write_json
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

    def void(self, job_id: str, reason: str) -> dict | None:
        from .jobs import atomic_write_json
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


def render_html(inv: dict, retention_hours: float = 24) -> str:
    """Self-contained printable page (white, A4-friendly; "Print / Save as PDF")."""
    e = lambda x: html.escape(str(x if x is not None else ""))       # noqa: E731
    CUR = e(inv["currency"])
    rows = "".join(
        f"<tr><td>{e(line['description'])}</td><td class=r>{line['quantity_hours']:g} h</td>"
        f"<td class=r>{CUR} {e(line['unit_price'])} / h</td><td class=r>{CUR} {e(line['amount'])}</td></tr>"
        for line in inv["lines"])
    req = inv.get("requested") or {"length": inv["length"], "hours": inv["hours"]}
    dlv = inv.get("delivered")
    if dlv:
        delivered = f"{dlv['length']}" + (" (billed at the quoted length)" if inv.get("capped_at_quote") else "")
    elif inv.get("status") == "void":
        delivered = "none — the mix could not be made"
    else:
        delivered = (f"pending — the final amount is set from the delivered length when the mix is ready, "
                     f"at most {CUR} {inv.get('quoted_total', inv['total_amount'])}")
    clean_row = ("<dt>Clean mix</dt><dd>yes — requested (clean processing is a later feature)</dd>"
                 if inv["clean"] else "")
    total_label = "Total" if inv.get("billing", "final") == "final" else "Quoted total (maximum)"
    quote_note = (f"<p class=\"muted\">Quoted for the requested length: {CUR} {e(inv['quoted_total'])}. "
                  f"Billed for the delivered length, never more than the quote.</p>"
                  if inv.get("billing") == "final" and inv.get("quoted_total") else "")
    issued = datetime.fromtimestamp(inv["issued_at"], timezone.utc).strftime("%d %B %Y, %H:%M UTC")
    who = inv.get("customer")
    billed = (f"{e(who['name'])}<br>{e(who['email'])}" if who
              else "The name and email given with the order (on file, not shown on this link)")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Invoice {e(inv['number'])}</title>
<style>
 body {{ font: 14px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: #111; background: #fff;
        max-width: 760px; margin: 32px auto; padding: 0 20px; }}
 h1 {{ font-size: 24px; margin: 0; }} .muted {{ color: #555; }}
 .head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; margin-bottom: 28px; }}
 table {{ width: 100%; border-collapse: collapse; margin: 18px 0; }}
 th, td {{ padding: 8px 6px; border-bottom: 1px solid #ddd; text-align: left; vertical-align: top; }}
 th {{ font-size: 12px; text-transform: uppercase; letter-spacing: .5px; color: #555; }}
 .r {{ text-align: right; white-space: nowrap; }} .total td {{ font-weight: 700; font-size: 16px; border-bottom: 0; }}
 .status {{ display: inline-block; padding: 3px 10px; border: 1px solid #b45309; color: #b45309; border-radius: 99px; font-size: 12px; }}
 dl {{ display: grid; grid-template-columns: 160px 1fr; gap: 4px 12px; margin: 0; }} dt {{ color: #555; }} dd {{ margin: 0; }}
 .print {{ margin-top: 24px; }} @media print {{ .print {{ display: none; }} body {{ margin: 0 auto; }} }}
</style></head><body>
<div class="head">
 <div><h1>Invoice</h1><div class="muted">{e(inv['seller'])}</div></div>
 <div style="text-align:right"><div><b>{e(inv['number'])}</b></div><div class="muted">{e(issued)}</div>
  <div style="margin-top:6px"><span class="status" id="status">{e(inv['status_note'])}</span></div></div>
</div>
<dl>
 <dt>Billed to</dt><dd>{billed}</dd>
 <dt>Order (job id)</dt><dd><code>{e(inv['job_id'])}</code></dd>
 <dt>Preset</dt><dd>{e(inv['preset_label'])}</dd>
 <dt>Requested length</dt><dd>{e(req['length'])} ({req['hours']:g} h)</dd>
 <dt>Delivered length</dt><dd>{e(delivered)}</dd>
 {clean_row}
</dl>
<table>
 <thead><tr><th>Item</th><th class=r>Quantity</th><th class=r>Unit price</th><th class=r>Amount</th></tr></thead>
 <tbody>{rows}
 <tr class="total"><td colspan=3>{total_label} ({e(inv['currency'])})</td><td class=r>{CUR} {e(inv['total_amount'])}</td></tr></tbody>
</table>
{quote_note}<p class="muted">Prices are pro-rata to the minute of the delivered mix. Payment is not collected online yet.
The mix audio is deleted {retention_hours:g} hours after its download link is emailed; this invoice is kept.</p>
<button class="print" onclick="window.print()">Print / Save as PDF</button>
</body></html>"""
