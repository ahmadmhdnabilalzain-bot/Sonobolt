"""Where an order comes from (B5, Terms 4.5), from a source that cannot be typed by the client.

* ``cloudflare``: ``DJAI_BEHIND_CLOUDFLARE=1`` and the connecting address is one of Cloudflare's published ranges
  (``cloudflare_ips.txt``, how to refresh it is in its header): then its ``CF-IPCountry`` header is believed.
* ``geoip``: ``DJAI_GEOIP_DB`` names a local country CSV in DB-IP "IP to Country Lite" form
  (``first_ip,last_ip,CC`` per line, CC BY 4.0, https://db-ip.com/db/download/ip-to-country-lite). Nothing
  leaves the server.
* ``unverified``: neither applies. A production start refuses until one of the two is set up (``app.py``).
"""
from __future__ import annotations

import bisect
import csv
from functools import lru_cache
from ipaddress import ip_address, ip_network
from pathlib import Path

CLOUDFLARE_RANGES = Path(__file__).with_name("cloudflare_ips.txt")


@lru_cache(maxsize=1)
def cloudflare_networks() -> tuple:
    lines = CLOUDFLARE_RANGES.read_text(encoding="utf-8").splitlines()
    return tuple(ip_network(x.strip()) for x in lines if x.strip() and not x.startswith("#"))


@lru_cache(maxsize=None)          # one entry per allowed country: an eviction would reread the table on a request
def _ranges(path: str, country: str) -> dict:
    """The ranges of one country only: {ip version: (sorted starts, ends)}.
    ponytail: one country in memory; load the whole table if orders ever need other countries' names."""
    rows: dict[int, list] = {4: [], 6: []}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) >= 3 and row[2].strip().upper() == country:
                first, last = ip_address(row[0].strip()), ip_address(row[1].strip())
                rows[first.version].append((int(first), int(last)))
    return {v: ([a for a, _ in sorted(r)], [b for _, b in sorted(r)]) for v, r in rows.items()}          # sorted by start


def in_country(ip: str, path: str, country: str) -> bool:
    addr = ip_address(ip)
    starts, ends = _ranges(path, country)[addr.version]
    i = bisect.bisect_right(starts, int(addr)) - 1
    return i >= 0 and int(addr) <= ends[i]


def origin(peer: str, cf_country: str | None, settings, country: str) -> tuple[str | None, str]:
    """(country code, source). With GeoIP the code is ``country`` or "other": only that country is loaded."""
    try:
        addr = ip_address(peer)
    except ValueError:
        addr = None
    if settings.behind_cloudflare and cf_country and addr and any(addr in n for n in cloudflare_networks()):
        return cf_country.strip().upper(), "cloudflare"
    if settings.geoip_db and addr:
        return (country if in_country(str(addr), settings.geoip_db, country) else "other"), "geoip"
    return None, "unverified"
