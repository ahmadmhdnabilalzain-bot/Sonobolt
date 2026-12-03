"""Prices, the one mix service and song-count estimates for mix orders (ledger DJAI-064, DJAI-067).

* ONE mix product (owner, 3 Dec 2026: "we wont keep options for the mixes"): the DJ mix. The customer picks no style,
  mode or length. ``SERVICE`` is the record of it that invoices, accounts and the attestation keep (``id`` "dj", Terms 2.2).
* Every track is heard for at most ``MAX_TRACK_SECONDS`` (120 s: from its first sound entering under the previous
  track to its last leaving, overlaps included; ``djedit.MAX_PLAY_S`` plans to it, the pipeline holds a mix that breaks it).
  So an hour of mix needs at least ``TRACKS_PER_HOUR`` = 30 tracks (``min_tracks``): the page's guidance, a floor, not
  a limit (transitions overlap, so the estimate below usually asks for more; the only limits are ``Settings.min_files``
  and ``Settings.max_minutes``).
* ``RATE_PER_HOUR`` (AED 99, the owner's price of 8 Nov 2026) per hour of mix, pro-rata to the minute (a
  length is rounded to the nearest whole minute and every minute costs a sixtieth of it). One flat total: card fees are
  ours and no line is added at checkout. At most ``Settings.max_minutes`` per mix (4 h by default, B9), always one file.
* The customer uploads songs and we ESTIMATE the length of the mix from them (``estimate_length``, calibrated on
  real renders, ``docs/LENGTH-ESTIMATE.md``). The price at the estimate is shown with a low/high band (information).
  The price shown is the estimate x ``RATE_PER_HOUR`` per minute (owner, 3 Dec 2026: "its a rate basically"), and the card
  hold ("the quote", ``order_quote``) is exactly that price, no margin (Terms, 3 Dec 2026): a mix that runs longer than
  the estimate is still billed at the hold (our estimate was wrong, not the customer's problem), a shorter one is billed
  as delivered and the rest of the hold is released. Worked example: estimate 1 h 40 min = AED 165.00 held; 1 h 37 min
  delivered = AED 160.05 charged.
* Billing is by the ACTUAL delivered length (DJAI-067): when the mix is ready the invoice is finalized for the
  real mix duration (``bill_delivered``), capped at the quote's minutes, so the final amount is never more than
  the hold. No VAT line.
* "Clean mix?" (hidden option, +AED 20 per hour, same pro-rata rule; not priced by the owner yet) is hidden
  while ``CLEAN_AVAILABLE`` is False: ``quote(clean=True)`` is refused ("coming
  soon"). The code path is kept; setting the flag to True re-enables the option.
* Amounts are ``Decimal`` rounded half-up to the cent per line; total = sum of lines.

Length estimate (method and limits; numbers and error are in ``docs/LENGTH-ESTIMATE.md``)
* DJ mix: ``DJ_FIXED_SECONDS + sum(min(DJ_SECONDS_PER_SONG, song))``. In 9 real renders (8 distinct song sets, 3 to
  28 songs) the mix length followed the NUMBER of songs, not their durations (correlation of a song's duration with
  the time it plays: -0.04), because every song plays at most 120 s (``djedit.MAX_PLAY_S``). The ``min`` with the
  song's own length is a physical bound, not measured (no song shorter than 134 s was in the data).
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
VERSIONS = ("clean", "explicit")          # the one choice a customer makes before a mix is made (owner, 3 Dec 2026); no default
CLEAN_COMING_SOON = "Clean mixes are coming soon; this option is not available yet."
# Length estimate, fitted 9 Nov 2026 on 9 real renders (docs/LENGTH-ESTIMATE.md); tests/test_lean_web_length.py
# re-fits DJ_* from docs/length-calibration.json and fails if these drift from the data.
DJ_FIXED_SECONDS = 46.0          # intro and tail of the whole mix
DJ_SECONDS_PER_SONG = 85.6       # what one more song adds to the mix
DJ_SIGMA_SECONDS = 12.6          # leave-one-set-out error, per sqrt(song)
DJ_SLOPE_SE_SECONDS = 1.35       # standard error of DJ_SECONDS_PER_SONG, per song: widens the band for big orders
BAND_K = 2.0
TRACKS_PER_HOUR = 30             # 3600 / MAX_TRACK_SECONDS: the guidance "an hour of mix needs roughly 30 songs"
PLAYED_PER_MIX = 1.13            # played minutes (before the overlaps) per mix minute, pooled over the renders: the planner's ceiling
MAX_TRACK_SECONDS = 120          # the owner's rule of 3 Dec 2026; tests keep it equal to djedit.MAX_PLAY_S
CENT = Decimal("0.01")

SERVICE = {"id": "dj", "label": "DJ mix", "label_ar": "مكس دي جي",
           "description": "Songs are shortened to at most 2 minutes each and joined into one continuous mix with transitions."}
PRESETS = {SERVICE["id"]: SERVICE}          # the services of Terms 2.2 that can be ordered: one


class PricingError(ValueError):
    """Invalid order parameters (message is shown to the client)."""


def clean_available() -> bool:
    return bool(CLEAN_AVAILABLE)


def min_tracks(minutes: float) -> int:
    """The fewest tracks a mix of ``minutes`` can be made of: every track is heard for at most ``MAX_TRACK_SECONDS``."""
    return max(1, math.ceil(float(minutes) * 60 / MAX_TRACK_SECONDS - 1e-9))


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


def _lines(minutes: int, clean: bool, suffix: str = "") -> list[dict]:
    p = SERVICE
    qty_h = Decimal(minutes) / 60
    lines = [{"code": f"mix_{p['id']}", "description": f"{p['label']} — {fmt_length(minutes)}{suffix}",
              "quantity_hours": float(round(qty_h, 4)), "minutes": minutes,
              "unit_price": money(RATE_PER_HOUR), "unit": "per hour, pro-rata per minute",
              "amount": money(RATE_PER_HOUR * minutes / 60)}]
    if clean:
        lines.append({"code": "clean", "description": f"Clean mix — {fmt_length(minutes)}{suffix}",
                      "quantity_hours": float(round(qty_h, 4)), "minutes": minutes,
                      "unit_price": money(CLEAN_PER_HOUR), "unit": "per hour, pro-rata per minute",
                      "amount": money(CLEAN_PER_HOUR * minutes / 60)})
    return lines


def quote(hours: float, clean: bool = False, *, min_minutes: float = 1.0,
          max_minutes: float = 480.0) -> dict:
    """Price of an order. Raises ``PricingError`` for a length out of range or a clean request while clean is hidden."""
    p = SERVICE
    minutes = billed_minutes(hours)
    if not min_minutes <= minutes <= max_minutes:
        raise PricingError(f"Length must be between {fmt_length(math.ceil(min_minutes))} and "
                           f"{fmt_length(int(max_minutes))}.")
    if clean and not clean_available():
        raise PricingError(CLEAN_COMING_SOON)
    qty_h = Decimal(minutes) / 60
    lines = _lines(minutes, bool(clean))
    total = sum((Decimal(line["amount"]) for line in lines), Decimal(0))
    return {"preset": p["id"], "preset_label": p["label"], "hours": float(round(qty_h, 4)),
            "minutes": minutes, "length": fmt_length(minutes), "clean": bool(clean),
            "currency": CURRENCY, "lines": lines, "total_amount": money(total), "total": fmt_money(total)}


def bill_delivered(quote: dict, delivered_seconds: float) -> dict:
    """Final charge for a finished mix (DJAI-067): the real mix duration, pro-rata per
    minute at the quote's rates, never more than the quoted length (so never more than
    the quoted total). ``quote`` is a ``quote()`` result."""
    delivered = seconds_to_minutes(delivered_seconds)
    requested = int(quote["minutes"])
    billed = min(delivered, requested)
    lines = _lines(billed, bool(quote.get("clean")), " delivered")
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


def estimate_length(song_seconds) -> dict:
    """The mix length for these songs (seconds each, as ffprobe reads them): the estimate in whole minutes and a
    low/high band. Method and error: the module docstring and ``docs/LENGTH-ESTIMATE.md``; the answer does not carry
    them, since it goes to the public quote endpoint (DJAI-272)."""
    secs = [float(s) for s in song_seconds if math.isfinite(float(s)) and float(s) > 0]
    n = len(secs)
    mid = DJ_FIXED_SECONDS + sum(min(DJ_SECONDS_PER_SONG, s) for s in secs)
    half = BAND_K * (DJ_SIGMA_SECONDS * math.sqrt(n) + DJ_SLOPE_SE_SECONDS * n)
    minutes = max(1, seconds_to_minutes(mid))
    low, high = max(1, math.floor((mid - half) / 60)), max(minutes, math.ceil((mid + half) / 60))
    return {"songs": n, "minutes": minutes, "length": fmt_length(minutes),
            "low_minutes": min(low, minutes), "low_length": fmt_length(min(low, minutes)),
            "high_minutes": high, "high_length": fmt_length(high)}


def order_quote(song_seconds, clean: bool = False, *, min_minutes: float = 1.0, max_minutes: float = 480.0) -> dict:
    """What an order for these songs costs: ``estimate`` (the length and its ``price``) and ``quote``, the same price at the
    same length: the card hold, and the cap ``bill_delivered`` applies (the customer never pays more than the price they
    were shown). Refused when the estimate is over ``max_minutes``. The low/high band is information; the hold does not
    follow it."""
    est = estimate_length(song_seconds)
    if est["minutes"] > max_minutes:
        raise PricingError(f"These songs make a mix of about {est['length']}; the longest we make is "
                           f"{fmt_length(int(max_minutes))}. Please remove some songs.")
    at = quote(est["minutes"] / 60, clean, min_minutes=min_minutes, max_minutes=max_minutes)
    return {"estimate": {**est, "min_tracks": min_tracks(est["minutes"]),
                         "price": {k: at[k] for k in ("total_amount", "total", "currency")}}, "quote": at}
