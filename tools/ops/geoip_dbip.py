#!/usr/bin/env python3
"""Fetch DB-IP "IP to Country Lite" for the image (stdlib only; CC BY 4.0, https://db-ip.com).

    geoip_dbip.py fetch OUT.csv          download this month's file (the previous month's if not yet published),
                                         check it, write it as plain ``first_ip,last_ip,CC`` lines
    geoip_dbip.py check FILE.csv         the same check on an existing file

The file already has the form ``web/geo.py`` reads (``DJAI_GEOIP_DB``), so nothing is converted: the check only
refuses a download that is too small, has too few rows, or has rows that are not ``ip,ip,CC``. The data is as of the
month of the build (deploy/README.md). Used by the build stage of deploy/Dockerfile; no real table is kept in Git.
"""
from __future__ import annotations

import csv
import gzip
import io
import sys
import urllib.error
import urllib.request
from datetime import date
from ipaddress import ip_address

USER_AGENT = "sonobolt-build/1.0 (+https://sonobolt.com; GeoIP country table at image build)"

URL = "https://download.db-ip.com/free/dbip-country-lite-{year:04d}-{month:02d}.csv.gz"
MIN_ROWS = 200_000          # the Lite file has roughly 500 000 rows (IPv4 and IPv6); a stub or an error page has none
MIN_BYTES = 2_000_000       # uncompressed, about 10 MB in practice
MAX_BYTES = 200_000_000     # a guard against a runaway download


def months(today: date, count: int = 2):
    """(year, month) of this month, then the one before it."""
    y, m = today.year, today.month
    for _ in range(count):
        yield y, m
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)


def validate(raw: bytes, min_rows: int = MIN_ROWS, min_bytes: int = MIN_BYTES) -> int:
    """Row count of a good table; ValueError otherwise. Every line must be ``ip,ip,CC`` with first <= last."""
    if len(raw) < min_bytes:
        raise ValueError(f"only {len(raw)} bytes")
    rows = 0
    for n, row in enumerate(csv.reader(io.StringIO(raw.decode("utf-8"), newline="")), 1):
        if len(row) < 3:
            raise ValueError(f"line {n}: fewer than 3 columns")
        first, last, cc = ip_address(row[0].strip()), ip_address(row[1].strip()), row[2].strip()
        if first.version != last.version or int(first) > int(last):
            raise ValueError(f"line {n}: bad range")
        if len(cc) != 2 or not cc.isalpha():
            raise ValueError(f"line {n}: bad country code {cc!r}")
        rows += 1
    if rows < min_rows:
        raise ValueError(f"only {rows} rows")
    return rows


def fetch_one(year: int, month: int) -> bytes:
    url = URL.format(year=year, month=month)
    # An honest client name: DB-IP's server refuses Python's default "Python-urllib" agent (403 on the GitHub runner,
    # 10 Nov 2026).
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:           # noqa: S310 - fixed https URL
        packed = resp.read(MAX_BYTES + 1)
    if len(packed) > MAX_BYTES:
        raise ValueError("download too large")
    with gzip.GzipFile(fileobj=io.BytesIO(packed)) as gz:
        raw = gz.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("unpacked file too large")
    return raw


def fetch(out: str, today: date | None = None, opener=fetch_one, **limits) -> str:
    errors = []
    for year, month in months(today or date.today()):
        try:
            raw = opener(year, month)
            rows = validate(raw, **limits)
        except (urllib.error.URLError, OSError, ValueError, EOFError, UnicodeDecodeError) as exc:
            errors.append(f"{year:04d}-{month:02d}: {type(exc).__name__}: {exc}")
            continue
        with open(out, "wb") as f:
            f.write(raw)
        print(f"DB-IP {year:04d}-{month:02d}: {rows} rows -> {out}")
        return f"{year:04d}-{month:02d}"
    raise SystemExit("no usable DB-IP file: " + "; ".join(errors))


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "fetch":
        fetch(argv[2])
        return 0
    if len(argv) == 3 and argv[1] == "check":
        with open(argv[2], "rb") as f:
            print(validate(f.read()), "rows")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
