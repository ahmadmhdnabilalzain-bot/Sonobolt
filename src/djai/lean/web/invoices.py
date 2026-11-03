"""Invoice records for mix orders (ledger DJAI-064).

One invoice per order, issued when the order is placed, stored under
``DATA_DIR/invoices/<job id>.json`` -- outside the job's audio folders, so the
retention cleanup never touches it. Numbers are sequential per installation:
``DJAI-<year>-<NNNNNN>`` (counter in ``invoices/sequence.json``).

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
            inv = {"number": number, "issued_at": now, "issued_at_iso": iso(now),
                   "seller": SELLER, "job_id": job_id,
                   "customer": {"name": customer.get("name", ""), "email": customer.get("email", "")},
                   "preset": quote["preset"], "preset_label": quote["preset_label"],
                   "hours": quote["hours"], "minutes": quote["minutes"], "length": quote["length"],
                   "clean": quote["clean"],
                   "unit_prices_usd": {"mix_per_hour": pricing.money(pricing.RATE_USD_PER_HOUR),
                                       "clean_per_hour": pricing.money(pricing.CLEAN_USD_PER_HOUR)},
                   "lines": quote["lines"], "currency": quote["currency"],
                   "total_usd": quote["total_usd"],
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
    return {"number": inv["number"], "issued_at": inv["issued_at"], "total_usd": inv["total_usd"],
            "currency": inv["currency"], "status": inv["status"], "status_note": inv["status_note"],
            "url": f"/api/jobs/{inv['job_id']}/invoice", "html_url": f"/api/jobs/{inv['job_id']}/invoice.html"}


def render_html(inv: dict, retention_hours: float = 48) -> str:
    """Self-contained printable page (white, A4-friendly; "Print / Save as PDF")."""
    e = lambda x: html.escape(str(x if x is not None else ""))       # noqa: E731
    rows = "".join(
        f"<tr><td>{e(line['description'])}</td><td class=r>{line['quantity_hours']:g} h</td>"
        f"<td class=r>US${e(line['unit_price_usd'])} / h</td><td class=r>US${e(line['amount_usd'])}</td></tr>"
        for line in inv["lines"])
    clean = "yes — requested (clean processing is a later feature)" if inv["clean"] else "no"
    issued = datetime.fromtimestamp(inv["issued_at"], timezone.utc).strftime("%d %B %Y, %H:%M UTC")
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
 <dt>Billed to</dt><dd>{e(inv['customer']['name'])}<br>{e(inv['customer']['email'])}</dd>
 <dt>Order (job id)</dt><dd><code>{e(inv['job_id'])}</code></dd>
 <dt>Preset</dt><dd>{e(inv['preset_label'])}</dd>
 <dt>Length</dt><dd>{e(inv['length'])} ({inv['hours']:g} h)</dd>
 <dt>Clean mix</dt><dd>{e(clean)}</dd>
</dl>
<table>
 <thead><tr><th>Item</th><th class=r>Quantity</th><th class=r>Unit price</th><th class=r>Amount</th></tr></thead>
 <tbody>{rows}
 <tr class="total"><td colspan=3>Total ({e(inv['currency'])})</td><td class=r>US${e(inv['total_usd'])}</td></tr></tbody>
</table>
<p class="muted">Prices are pro-rata to the minute. Payment is not collected online yet.
The mix audio is deleted {retention_hours:g} hours after it is ready; this invoice is kept.</p>
<button class="print" onclick="window.print()">Print / Save as PDF</button>
</body></html>"""
