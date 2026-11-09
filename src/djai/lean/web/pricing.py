"""Prices, presets and song-count estimates for mix orders (ledger DJAI-064, DJAI-067).

* ``RATE_PER_HOUR`` (AED 99, the owner's price of 8 Nov 2026) per hour of mix, pro-rata to the minute (a
  length is rounded to the nearest whole minute and every minute costs a sixtieth of it). One flat total: card fees are
  ours and no line is added at checkout. At most ``Settings.max_minutes`` per mix (2.5 h by default, B9), always one file.
* Billing is by the ACTUAL delivered length (DJAI-067): the order shows a quote for
  the requested hours; when the mix is ready the invoice is finalized for the real
  mix duration (``bill_delivered``), capped at the requested length, so the final
  amount is never more than the quote. No VAT line.
* "Clean mix?" (DJ-mix preset only, +AED 20 per hour, same pro-rata rule; not priced by the owner yet) is hidden
  while ``CLEAN_AVAILABLE`` is False: ``quote(clean=True)`` is refused ("coming
  soon"). The code path is kept; setting the flag to True re-enables the option.
* Amounts are ``Decimal`` rounded half-up to the cent per line; total = sum of lines.

Song-count estimates (method and limits)
* DJ mix before analysis: a song occupies ≈ ``DJ_AVG_SONG_MINUTES`` (2.2 min) of the
  mix (intro + first vocal to the end of chorus 2, minus the overlap). This is a fixed
  average, not measured on the client's songs; after analysis the job uses
  ``cli.played_minutes`` per song instead.
* Full songs: the sum of the song durations (the 8-bar intro of each song overlaps the
  8-bar outro of the previous one, so a set is ≈ the sum of its songs). When the
  durations are not known yet, ``FULL_AVG_SONG_MINUTES`` (3.5 min) is assumed.
"""
from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal

CURRENCY = "AED"
RATE_PER_HOUR = Decimal("99")          # the only place the price is written
CLEAN_PER_HOUR = Decimal("20")          # the old share of the base rate; hidden, so never charged
CLEAN_AVAILABLE = False          # DJAI-067: hidden until clean processing exists
CLEAN_COMING_SOON = "Clean mixes are coming soon; this option is not available yet."
DJ_AVG_SONG_MINUTES = 2.2
FULL_AVG_SONG_MINUTES = 3.5
CENT = Decimal("0.01")

PRESETS = {
    "dj": {"id": "dj", "label": "DJ mix", "label_ar": "مزيج دي جي", "clean_allowed": True,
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


def parse_hours(value) -> float:
    try:
        h = float(str(value).strip().replace(",", "."))
    except (TypeError, ValueError):
        raise PricingError("Length must be a number of hours (for example 3.5).") from None
    if not math.isfinite(h):
        raise PricingError("Length must be a number of hours (for example 3.5).")
    return h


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


def estimate_songs(preset: str, minutes: float, uploaded: int, song_minutes: list[float] | None = None,
                   *, per_song: float | None = None) -> dict:
    """How many songs a mix of ``minutes`` needs, and whether ``uploaded`` is enough.

    ``song_minutes``: known per-song lengths (Full songs: durations; DJ mix: played
    minutes after analysis). ``per_song`` overrides the default average."""
    known = [float(m) for m in (song_minutes or []) if m and m > 0]
    if per_song is None:
        if known:
            per_song = sum(known) / len(known)
        else:
            per_song = DJ_AVG_SONG_MINUTES if preset == "dj" else FULL_AVG_SONG_MINUTES
    method = ("(from the lengths of your songs)" if known else
              f"at ≈{per_song:g} min per song (average before analysis)")
    if known and len(known) >= uploaded:
        covered = sum(known[:uploaded]) if uploaded else 0.0
    else:
        covered = sum(known) + per_song * max(0, uploaded - len(known))
    needed = max(2, math.ceil(minutes / per_song - 1e-9))
    short = max(0.0, minutes - covered)
    more = math.ceil(short / per_song - 1e-9) if short > 0 else 0
    if uploaded < 2:
        more = max(more, 2 - uploaded)
    length = fmt_length(round(minutes))
    if more:
        msg = (f"A {length} mix needs ≈{needed} songs {method}; you uploaded {uploaded} — "
               f"upload ≈{more} more song{'s' if more != 1 else ''}.")
    else:
        msg = f"≈{needed} songs are enough for {length}; you uploaded {uploaded}."
    return {"needed": needed, "uploaded": uploaded, "more": more, "enough": more == 0,
            "covered_minutes": round(covered, 1), "per_song_minutes": round(per_song, 2),
            "method": method, "message": msg}
