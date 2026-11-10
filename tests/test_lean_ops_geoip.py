"""tools/ops/geoip_dbip.py (the image's DB-IP fetch and check) and that its output is what web/geo.py reads.
Tiny fixture tables only; no real DB-IP file is in Git and nothing is downloaded."""
from __future__ import annotations

import sys
import urllib.error
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "ops"))
import geoip_dbip as g  # noqa: E402

from djai.lean.web import geo  # noqa: E402

TABLE = (b"0.0.0.0,0.255.255.255,ZZ\n1.0.0.0,1.0.0.255,AU\n5.30.0.0,5.31.255.255,AE\n"
         b"2001:8f8::,2001:8f8:ffff:ffff:ffff:ffff:ffff:ffff,AE\n::,::ffff,ZZ\n")
SMALL = {"min_rows": 5, "min_bytes": 100}


def test_months_walk_back_across_a_year():
    assert list(g.months(date(2026, 11, 10))) == [(2026, 11), (2026, 10)]
    assert list(g.months(date(2027, 1, 3))) == [(2027, 1), (2026, 12)]


def test_validate_accepts_dbip_form_and_refuses_junk():
    assert g.validate(TABLE, **SMALL) == 5
    for bad in (b"", b"<html>not found</html>" * 20, TABLE + b"1.0.0.9,1.0.0.1,AU\n",
                TABLE + b"1.0.0.0,1.0.0.9,AUS\n", TABLE + b"1.0.0.0,::1,AU\n"):
        with pytest.raises(ValueError):
            g.validate(bad, **SMALL)
    with pytest.raises(ValueError):
        g.validate(TABLE)                       # real thresholds: a 5 row table is a stub


def test_fetch_falls_back_to_previous_month(tmp_path):
    tried = []

    def opener(year, month):
        tried.append((year, month))
        if (year, month) == (2026, 11):
            raise urllib.error.HTTPError("u", 404, "not yet", None, None)
        return TABLE

    out = tmp_path / "c.csv"
    assert g.fetch(str(out), date(2026, 11, 2), opener, **SMALL) == "2026-10"
    assert tried == [(2026, 11), (2026, 10)] and out.read_bytes() == TABLE


def test_fetch_fails_when_neither_month_is_good(tmp_path):
    out = tmp_path / "c.csv"
    with pytest.raises(SystemExit, match="no usable DB-IP file"):
        g.fetch(str(out), date(2026, 11, 2), lambda y, m: b"short", **SMALL)
    assert not out.exists()


def test_fetched_file_is_what_geo_reads(tmp_path):
    out = tmp_path / "c.csv"
    g.fetch(str(out), date(2026, 11, 2), lambda y, m: TABLE, **SMALL)
    geo._ranges.cache_clear()
    p = str(out)
    assert geo.in_country("5.30.1.2", p, "AE") and geo.in_country("2001:8f8::5", p, "AE")
    assert not geo.in_country("1.0.0.7", p, "AE") and not geo.in_country("8.8.8.8", p, "AE")
    assert not geo.in_country("2001:4860::1", p, "AE")
