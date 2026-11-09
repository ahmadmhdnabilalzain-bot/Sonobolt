"""Prices, presets and song-count estimates for mix orders (ledger DJAI-064, DJAI-067).

* ``RATE_PER_HOUR`` (AED 99, the owner's price of 8 Nov 2026) per hour of mix, pro-rata to the minute (a
  length is rounded to the nearest whole minute and every minute costs a sixtieth of it). One flat total: card fees are
  ours and no line is added at checkout. At most ``Settings.max_minutes`` per mix (4 h by default, B9), always one file.
* The customer uploads songs and we ESTIMATE the length of the mix from them (``estimate_length``, calibrated on
  real renders, ``docs/LENGTH-ESTIMATE.md``). The price at the estimate is shown with a low/high band (information).
  The card hold ("the quote", ``order_quote``) is the estimate plus 10% (``HOLD_MARGIN_PERCENT``, the owner's rule of
  9 Nov), rounded up to the minute, never more than ``max_minutes``: a mix that runs longer than that is billed at
  the hold (our estimate was wrong, not the customer's problem), a shorter one is billed as delivered.
* Billing is by the ACTUAL delivered length (DJAI-067): when the mix is ready the invoice is finalized for the
  real mix duration (``bill_delivered``), capped at the quote's minutes, so the final amount is never more than
  the hold. No VAT line.
* "Clean mix?" (DJ-mix preset only, +AED 20 per hour, same pro-rata rule; not priced by the owner yet) is hidden
  while ``CLEAN_AVAILABLE`` is False: ``quote(clean=True)`` is refused ("coming
  soon"). The code path is kept; setting the flag to True re-enables the option.
* Amounts are ``Decimal`` rounded half-up to the cent per line; total = sum of lines.

Length estimate (method and limits; numbers and error are in ``docs/LENGTH-ESTIMATE.md``)
* DJ mix: ``DJ_FIXED_SECONDS + sum(min(DJ_SECONDS_PER_SONG, song))``. In 9 real renders (8 distinct song sets, 3 to
  28 songs) the mix length followed the NUMBER of songs, not their durations (correlation of a song's duration with
  the time it plays: -0.04), because every song plays at most 120 s (``djedit.MAX_PLAY_S``). The ``min`` with the
  song's own length is a physical bound, not measured (no song shorter than 134 s was in the data).
* Full songs: the sum of the durations, ±``FULL_BAND``. One real render (3 songs, +3.8%) backs it; the band is the
  tempo rule's bound (songs more than 10 BPM apart are not joined), not a measured error.
* The band (``low_minutes`` to ``high_minutes``) is ``BAND_K`` x (``DJ_SIGMA_SECONDS`` x sqrt(songs) + ``DJ_SLOPE_SE_SECONDS`` x songs): the per-song scatter
  plus the standard error of the fitted slope, which grows with the order and matters for the 50 to 170 song orders
  that are extrapolated from two sets of 10 and 28. A heuristic, not a probability: in a nested leave-one-set-out check
  (everything refitted without the held-out set) 8 of the 9 renders fell inside it (7 of 9 without the slope term).
  A mix that comes out longer than the hold is billed at the hold.
"""
from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal

CURRENCY = "AED"
RATE_PER_HOUR = Decimal("99")          # the only place the price is written
CLEAN_PER_HOUR = Decimal("20")          # the old share of the base rate; hidden, so never charged
CLEAN_AVAILABLE = False          # DJAI-067: hidden until clean processing exists
CLEAN_COMING_SOON = "Clean mixes are coming soon; this option is not available yet."
# Length estimate, fitted 9 Nov 2026 on 9 real renders (docs/LENGTH-ESTIMATE.md); tests/test_lean_web_length.py
# re-fits DJ_* from docs/length-calibration.json and fails if these drift from the data.
DJ_FIXED_SECONDS = 46.0          # intro and tail of the whole mix
DJ_SECONDS_PER_SONG = 85.6       # what one more song adds to the mix
DJ_SIGMA_SECONDS = 12.6          # leave-one-set-out error, per sqrt(song)
DJ_SLOPE_SE_SECONDS = 1.35       # standard error of DJ_SECONDS_PER_SONG, per song: widens the band for big orders
BAND_K = 2.0
HOLD_MARGIN_PERCENT = 10         # the card hold is the estimate plus this much (owner, 9 Nov 2026)
PLAYED_PER_MIX = 1.13            # played minutes (before the overlaps) per mix minute, pooled over the renders: the planner's ceiling
FULL_BAND = 0.07                 # Full songs: ±7%, the tempo rule's bound (one real render, +3.8%)
CENT = Decimal("0.01")

PRESETS = {
    "dj": {"id": "dj", "label": "DJ mix", "label_ar": "مكس دي جي", "clean_allowed": True,
           "description": "Songs are shortened and joined into one continuous mix with transitions."},
    "full": {"id": "full", "label": "Full songs", "label_ar": "أغانٍ كاملة", "clean_allowed": False,
             "description": "Every song plays whole, joined to the next."},
}


class PricingError(ValueError):
    """Invalid order parameters (message is shown to the client)."""


def clean_available() -> bool:
    return bool(CLEAN_AVAILABLE)


def public_presets() -> list[dict]:
    """Presets as offered right now (``clean_allowed`` is False while clean is hidden)."""
    return [{**p, "clean_allowed": bool(p["clean_allowed"] and clean_available())} for p in PRESETS.values()]


def money(x: Decimal) -> str:
    return str(Decimal(x).quantize(CENT, rounding=ROUND_HALF_UP))


def fmt_money(x) -> str:
    return f"{CURRENCY} {Decimal(x).quantize(CENT, rounding=ROUND_HALF_UP):,}"


def fmt_length(minutes: int) -> str:
    h, m = divmod(int(minutes), 60)
    if h and m:
        return f"{h} h {m} min"
    return f"{h} h" if h else f"{m} min"


def billed_minutes(hours: float) -> int:
    """Ordered length in whole minutes (nearest minute, halves rounded up)."""
    return int((Decimal(str(hours)) * 60).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def seconds_to_minutes(seconds: float) -> int:
    """Delivered length in whole minutes (nearest minute, halves rounded up)."""
    s = max(0.0, float(seconds or 0.0))
    if not math.isfinite(s):
        raise PricingError("Delivered length is not a finite number.")
    return int((Decimal(str(s)) / 60).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _lines(preset: str, minutes: int, clean: bool, suffix: str = "") -> list[dict]:
    p = PRESETS[preset]
    qty_h = Decimal(minutes) / 60
    lines = [{"code": f"mix_{preset}", "description": f"{p['label']} — {fmt_length(minutes)}{suffix}",
              "quantity_hours": float(round(qty_h, 4)), "minutes": minutes,
              "unit_price": money(RATE_PER_HOUR), "unit": "per hour, pro-rata per minute",
              "amount": money(RATE_PER_HOUR * minutes / 60)}]
    if clean:
        lines.append({"code": "clean", "description": f"Clean mix — {fmt_length(minutes)}{suffix}",
                      "quantity_hours": float(round(qty_h, 4)), "minutes": minutes,
                      "unit_price": money(CLEAN_PER_HOUR), "unit": "per hour, pro-rata per minute",
                      "amount": money(CLEAN_PER_HOUR * minutes / 60)})
    return lines


def quote(preset: str, hours: float, clean: bool = False, *, min_minutes: float = 1.0,
          max_minutes: float = 480.0) -> dict:
    """Price of an order. Raises ``PricingError`` for an unknown preset, a length out
    of range, or a clean request on a preset without that option."""
    p = PRESETS.get(preset)
    if p is None:
        raise PricingError(f"Unknown preset “{preset}” (choose DJ mix or Full songs).")
    minutes = billed_minutes(hours)
    if not min_minutes <= minutes <= max_minutes:
        raise PricingError(f"Length must be between {fmt_length(math.ceil(min_minutes))} and "
                           f"{fmt_length(int(max_minutes))}.")
    if clean and not clean_available():
        raise PricingError(CLEAN_COMING_SOON)
    if clean and not p["clean_allowed"]:
        raise PricingError(f"Clean mix is only offered for the DJ mix preset, not {p['label']}.")
    qty_h = Decimal(minutes) / 60
    lines = _lines(preset, minutes, bool(clean))
    total = sum((Decimal(line["amount"]) for line in lines), Decimal(0))
    return {"preset": preset, "preset_label": p["label"], "hours": float(round(qty_h, 4)),
            "minutes": minutes, "length": fmt_length(minutes), "clean": bool(clean),
            "currency": CURRENCY, "lines": lines, "total_amount": money(total), "total": fmt_money(total)}


def bill_delivered(quote: dict, delivered_seconds: float) -> dict:
    """Final charge for a finished mix (DJAI-067): the real mix duration, pro-rata per
    minute at the quote's rates, never more than the quoted length (so never more than
    the quoted total). ``quote`` is a ``quote()`` result."""
    delivered = seconds_to_minutes(delivered_seconds)
    requested = int(quote["minutes"])
    billed = min(delivered, requested)
    lines = _lines(quote["preset"], billed, bool(quote.get("clean")), " delivered")
    total = sum((Decimal(line["amount"]) for line in lines), Decimal(0))
    quoted = Decimal(quote["total_amount"])
    if total > quoted:                     # cannot happen (same rates, fewer minutes); belt and braces
        total = quoted
    return {"delivered_seconds": round(float(delivered_seconds or 0.0), 2), "delivered_minutes": delivered,
            "delivered_length": fmt_length(delivered), "requested_minutes": requested,
            "billed_minutes": billed, "billed_length": fmt_length(billed),
            "billed_hours": float(round(Decimal(billed) / 60, 4)), "capped": delivered > requested,
            "lines": lines, "total_amount": money(total), "total": fmt_money(total),
            "quoted_total": money(quoted)}


def estimate_length(preset: str, song_seconds) -> dict:
    """The mix length for these songs (seconds each, as ffprobe reads them): the estimate in whole minutes and a
    low/high band. Method and error: the module docstring and ``docs/LENGTH-ESTIMATE.md``."""
    if preset not in PRESETS:
        raise PricingError(f"Unknown preset “{preset}” (choose DJ mix or Full songs).")
    secs = [float(s) for s in song_seconds if math.isfinite(float(s)) and float(s) > 0]
    n = len(secs)
    if preset == "dj":
        mid = DJ_FIXED_SECONDS + sum(min(DJ_SECONDS_PER_SONG, s) for s in secs)
        half = BAND_K * (DJ_SIGMA_SECONDS * math.sqrt(n) + DJ_SLOPE_SE_SECONDS * n)
        method = (f"{n} songs × ≈{DJ_SECONDS_PER_SONG / 60:.1f} min of mix each (every song is shortened to its best "
                  "part, so the length follows the number of songs, not how long they are), plus the intro")
    else:
        mid, half = sum(secs), sum(secs) * FULL_BAND
        method = f"the songs' own lengths added up, ±{FULL_BAND:.0%} for the tempo changes between songs"
    minutes = max(1, seconds_to_minutes(mid))
    low, high = max(1, math.floor((mid - half) / 60)), max(minutes, math.ceil((mid + half) / 60))
    return {"songs": n, "minutes": minutes, "length": fmt_length(minutes),
            "low_minutes": min(low, minutes), "low_length": fmt_length(min(low, minutes)),
            "high_minutes": high, "high_length": fmt_length(high), "method": method}


def order_quote(preset: str, song_seconds, clean: bool = False, *, min_minutes: float = 1.0,
                max_minutes: float = 480.0) -> dict:
    """What an order for these songs costs: ``estimate`` (with ``price``, the amount at the estimated length) and
    ``quote``, the most the customer can pay (the estimate plus ``HOLD_MARGIN_PERCENT``, rounded up to the minute, at
    most ``max_minutes``): the card hold, and the cap ``bill_delivered`` applies. Refused when even the estimate is
    over ``max_minutes``. The band is information; the hold does not follow it."""
    est = estimate_length(preset, song_seconds)
    if est["minutes"] > max_minutes:
        raise PricingError(f"These songs make a mix of about {est['length']}; the longest we make is "
                           f"{fmt_length(int(max_minutes))}. Please remove some songs.")
    at = quote(preset, est["minutes"] / 60, clean, min_minutes=min_minutes, max_minutes=max_minutes)
    hold_minutes = -(-est["minutes"] * (100 + HOLD_MARGIN_PERCENT) // 100)          # ceil, in integers
    hold = quote(preset, min(hold_minutes, int(max_minutes)) / 60, clean, min_minutes=min_minutes,
                 max_minutes=max_minutes)
    return {"estimate": {**est, "price": {k: at[k] for k in ("total_amount", "total", "currency")}}, "quote": hold}
