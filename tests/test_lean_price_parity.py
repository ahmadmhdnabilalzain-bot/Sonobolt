"""The price and the default length cap are written in code, on the site and in the Terms. They must agree.

Sources compared: ``web/pricing.py`` and ``web/settings.py`` (the truth the app charges and enforces),
``site-v3/src/limits.js`` (what the order page offers), and clause 10.1 of the Terms, which exists twice
(``docs/legal`` is what the app serves, ``site-v3/src/legal`` is what the site builds) in English and Arabic.
Texts are only read here; a text that disagrees is an xfail(strict) that turns red once the owning change lands.
"""
import re
from pathlib import Path

import pytest

from djai.lean.web.pricing import RATE_PER_HOUR
from djai.lean.web.settings import Settings

ROOT = Path(__file__).resolve().parents[1]
LIMITS_JS = ROOT / "site-v3" / "src" / "limits.js"
TERMS = [pytest.param(ROOT / d / name, lang, id=f"{d.replace('/', '-')}-{lang}")
         for d in ("docs/legal", "site-v3/src/legal") for name, lang in (("TERMS.md", "en"), ("TERMS.ar.md", "ar"))]


def _limit(name: str) -> int:
    """A numeric constant exported by limits.js (the site's one source for price and length)."""
    return int(re.search(rf"export const {name} = (\d+);", LIMITS_JS.read_text(encoding="utf-8")).group(1))


def _terms_price_and_hours(path: Path, lang: str) -> tuple[int, int]:
    """(AED per hour, longest order in hours) as clause 10.1 states them."""
    clause = next(line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("10.1 "))
    price, hours = ((r"AED (\d+) per hour", r"up to (\d+) hours") if lang == "en"
                    else (r"(\d+) درهم", r"حتى (\d+) ساعات"))
    return int(re.search(price, clause).group(1)), int(re.search(hours, clause).group(1))


def test_site_price_is_the_price_the_app_charges():
    assert _limit("AED_PER_HOUR") == RATE_PER_HOUR


def test_site_cap_is_the_cap_the_app_enforces():
    assert _limit("MAX_HOURS") * 60 == Settings().max_minutes


@pytest.mark.parametrize("path, lang", TERMS)
def test_terms_state_the_price_the_app_charges(path, lang):
    assert _terms_price_and_hours(path, lang)[0] == RATE_PER_HOUR


@pytest.mark.parametrize("path, lang", TERMS)
def test_terms_never_promise_less_than_the_app_allows(path, lang):
    assert _terms_price_and_hours(path, lang)[1] * 60 >= Settings().max_minutes


@pytest.mark.xfail(strict=True, reason="Terms 10.1 says up to 8 hours (hedged by 'or the lower maximum shown on the "
                   "order page'); the default cap is 4 h until a host renders longer mixes in time (DJAI-138). "
                   "Flips when the Terms or the cap change.")
@pytest.mark.parametrize("path, lang", TERMS)
def test_terms_state_the_default_cap(path, lang):
    assert _terms_price_and_hours(path, lang)[1] * 60 == Settings().max_minutes
