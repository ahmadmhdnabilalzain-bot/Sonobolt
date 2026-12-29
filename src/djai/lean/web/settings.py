"""The web app's settings: limits, retention, quality gate. Every value reads its ``DJAI_*`` variable once, at construction."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


# The owner's rule (9 Nov 2026): an order not finished within 24 hours is a platform failure. It is the hard ceiling of
# ``Settings.max_job_age_hours``: production refuses to start above it (app.refuse_unready_production).
MAX_JOB_AGE_LIMIT_H = 24
# A mix and its songs live 48 hours at most from the order: the job age limit plus the time the "ready" email is retried.
MAX_LIFE_H = 48
MAX_RETENTION_H = 24          # the download link, and a mix held for review
ALERT_EMAIL_DEFAULT = "management@quotesdone.com"          # the owner's business inbox, the one the daily anchor goes to


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("DJAI_DATA", "./djai-data")))
    max_file_mb: float = field(default_factory=lambda: _env_float("DJAI_MAX_UPLOAD_MB", 100))
    # every track plays 2 minutes at most, so a 4 h mix needs at least 120 tracks (pricing.min_tracks) and, by the length
    # estimate (≈86 s a track, docs/LENGTH-ESTIMATE.md), about 170: the file limit must stay above both
    max_total_mb: float = field(default_factory=lambda: _env_float("DJAI_MAX_TOTAL_MB", 8000))
    max_files: int = field(default_factory=lambda: int(_env_float("DJAI_MAX_FILES", 250)))
    retention_hours: float = field(default_factory=lambda: _env_float("DJAI_RETENTION_HOURS", 24))
    # the "ready" email is retried this long; then the order is cancelled and nothing is charged
    mail_hold_hours: float = field(default_factory=lambda: _env_float("DJAI_MAIL_HOLD_HOURS", 24))
    mail_dryrun: Path | None = field(default_factory=lambda: os.environ.get("DJAI_MAIL_DRYRUN") or None)
    public_url: str = field(default_factory=lambda: os.environ.get("DJAI_PUBLIC_URL", ""))
    # one render: the critic checks, it doesn't steer (ENGINE-PLAN section 2). A reject holds the mix for a person (_check_quality)
    revise_rounds: int = field(default_factory=lambda: int(_env_float("DJAI_REVISE_ROUNDS", 0)))
    # "groove": the one-tempo files with their own 8-bar intro (DJAI-501). Not for customers until the owner has approved the mixes
    mix_style: str = field(default_factory=lambda: os.environ.get("DJAI_MIX_STYLE", "").strip() or "djedit")
    cleanup_interval_s: float = field(default_factory=lambda: _env_float("DJAI_CLEANUP_INTERVAL_S", 600))
    trust_proxy: bool = field(default_factory=lambda: os.environ.get("DJAI_TRUST_PROXY") == "1")
    min_files: int = 2
    max_queue: int = field(default_factory=lambda: int(_env_float("DJAI_MAX_QUEUE", 10)))
    jobs_per_hour: int = field(default_factory=lambda: int(_env_float("DJAI_JOBS_PER_HOUR", 20)))
    job_stall_s: float = field(default_factory=lambda: _env_float("DJAI_JOB_STALL_S", 7200))
    # a job still queued or running after this fails (invoice void, hold released, songs deleted); never above 24 in production
    max_job_age_hours: float = field(default_factory=lambda: _env_float("DJAI_MAX_JOB_AGE_HOURS", MAX_JOB_AGE_LIMIT_H))
    # operator alerts by email (alerts.py): a failed, late or nearly-expired job, a failed capture or deletion. Empty
    # (``DJAI_ALERT_EMAIL=``) turns them off; production requires an address. The loop wakes every ``alert_interval_s``.
    alert_email: str = field(default_factory=lambda: os.environ.get("DJAI_ALERT_EMAIL", ALERT_EMAIL_DEFAULT).strip())
    alert_interval_s: float = field(default_factory=lambda: _env_float("DJAI_ALERT_INTERVAL_S", 30))
    min_free_gb: float = field(default_factory=lambda: _env_float("DJAI_MIN_FREE_GB", 5))
    allowed_origins: list[str] = field(default_factory=lambda: [
        o.strip().rstrip("/") for o in os.environ.get("DJAI_ALLOWED_ORIGINS", "").split(",") if o.strip() not in ("", "*")])
    max_song_minutes: float = field(default_factory=lambda: _env_float("DJAI_MAX_SONG_MINUTES", 15))
    min_minutes: float = 1.0
    # B9: always one file, never segments. 4 h by default, which needs a GPU host: on a CPU (stems rate 30) with the
    # 24 h age limit an order whose songs add up to more than 0.9 * 24 h / 30 = 43 minutes is refused before payment
    # (``pipeline.stems_overrun_hours``): about 12 songs of 3.5 minutes, a DJ mix of about 18 minutes. Never above what
    # the host renders (Terms 10.1: 8 h)
    max_minutes: float = field(default_factory=lambda: _env_float("DJAI_MAX_MINUTES", 240))
    # DJAI-301: the output mark carries the invoice number. Off until the owner has chosen the strength by ear; the key is
    # read from DJAI_WATERMARK_KEY_FILE / DJAI_WATERMARK_KEY at use and is never a setting
    watermark: bool = field(default_factory=lambda: os.environ.get("DJAI_WATERMARK") == "1")
    watermark_strength: float = field(default_factory=lambda: _env_float("DJAI_WATERMARK_STRENGTH", 0.05))
    keep_intermediate: bool = field(default_factory=lambda: os.environ.get("DJAI_KEEP_INTERMEDIATE") == "1")
    # quality gate (ears critic) -- the app runs unattended, so a mix the critic rejects
    # (or that could not be checked) is held for an internal review instead of delivered
    quality_check: bool = field(default_factory=lambda: os.environ.get("DJAI_QUALITY_CHECK", "1") != "0")
    hold_rejected: bool = field(default_factory=lambda: os.environ.get("DJAI_HOLD_REJECTED", "1") != "0")
    hold_unchecked: bool = field(default_factory=lambda: os.environ.get("DJAI_HOLD_UNCHECKED", "1") != "0")
    # DJAI-660: a mix that would be held is mended and sent instead (settle.py). Off until the owner has given the DJ's key
    settle: bool = field(default_factory=lambda: os.environ.get("DJAI_SETTLE", "").strip() == "1")
    settle_cap_usd: float = field(default_factory=lambda: _env_float("DJAI_SETTLE_CAP_USD", 0.50))
    admin_token: str = field(default_factory=lambda: os.environ.get("DJAI_ADMIN_TOKEN", ""))
    legal_dir: Path = field(default_factory=lambda: Path(
        os.environ.get("DJAI_LEGAL_DIR") or Path(__file__).resolve().parents[4] / "docs" / "legal"))
    # B5, Terms 4.5: who may order. "AE" (UAE residents, the owner's decision of 8 Nov 2026) or "AE-DU" (Dubai
    # residents in the UAE). It sets the residence tick; the address check stays at country level (AE) either
    # way, since an IP address cannot tell the emirates apart.
    # B5: how the order's country is known (geo.py). One of the two is needed in production.
    behind_cloudflare: bool = field(default_factory=lambda: os.environ.get("DJAI_BEHIND_CLOUDFLARE") == "1")
    geoip_db: str = field(default_factory=lambda: os.environ.get("DJAI_GEOIP_DB", "").strip())
    service_area: str = field(default_factory=lambda: os.environ.get("DJAI_SERVICE_AREA", "AE").strip().upper())
    # DJAI-473: the countries whose visitors may open the app at all (country_gate.py). Empty: everyone.
    allowed_countries: tuple[str, ...] = field(default_factory=lambda: tuple(
        c.strip().upper() for c in os.environ.get("DJAI_ALLOWED_COUNTRIES", "").split(",") if c.strip()))
    # B11/B12: the order and job pages load no analytics. The one switch for it, off; the consent banner of
    # B11 must exist before anything reads it as on.
    analytics: bool = field(default_factory=lambda: os.environ.get("DJAI_ANALYTICS") == "1")
    # DJAI-272: the API's machine-readable description (/openapi.json) for local development only; off by default and
    # never served when ``production`` is set (app.create_app).
    openapi: bool = field(default_factory=lambda: os.environ.get("DJAI_OPENAPI") == "1")
    # B10: facts only the owner can give. ``DJAI_PRODUCTION=1`` (set in deploy/Dockerfile) refuses to start
    # while any is empty (``owner_values_missing``); nothing here is guessed. The address he gave on 8 Nov 2026
    # is in ``invoices.OPERATOR``; ``DJAI_OPERATOR_ADDRESS`` (and ``_AR``) only replace it.
    production: bool = field(default_factory=lambda: os.environ.get("DJAI_PRODUCTION") == "1")
    operator_address: str = field(default_factory=lambda: os.environ.get("DJAI_OPERATOR_ADDRESS", "").strip())
    operator_address_ar: str = field(default_factory=lambda: os.environ.get("DJAI_OPERATOR_ADDRESS_AR", "").strip())
    hosting_provider: str = field(default_factory=lambda: os.environ.get("DJAI_HOSTING_PROVIDER", "").strip())
    server_country: str = field(default_factory=lambda: os.environ.get("DJAI_SERVER_COUNTRY", "").strip())
    email_provider: str = field(default_factory=lambda: os.environ.get("DJAI_EMAIL_PROVIDER", "").strip())
    email_provider_country: str = field(default_factory=lambda: os.environ.get("DJAI_EMAIL_PROVIDER_COUNTRY",
                                                                               "").strip())

    # Payment (payments.py). Keys come from the environment only and are never written to disk or logs. Both empty:
    # development without payment (every job runs at once, every invoice stays unpaid); production refuses to start.
    stripe_secret_key: str = field(default_factory=lambda: os.environ.get("DJAI_STRIPE_SECRET_KEY", "").strip(), repr=False)
    stripe_webhook_secret: str = field(default_factory=lambda: os.environ.get("DJAI_STRIPE_WEBHOOK_SECRET", "").strip(), repr=False)
    checkout_minutes: float = field(default_factory=lambda: _env_float("DJAI_CHECKOUT_MINUTES", 60))
    # The logo and icon Stripe's payment page shows instead of the account's QuotesDone ones (DJAI-249): PNG files the
    # marketing site serves (site-v3/build.mjs), fetched by Stripe, so public https addresses. Empty sends none.
    stripe_logo_url: str = field(default_factory=lambda: os.environ.get(
        "DJAI_STRIPE_LOGO_URL", "https://sonobolt.com/assets/sonobolt-logo-stripe.png").strip())
    stripe_icon_url: str = field(default_factory=lambda: os.environ.get(
        "DJAI_STRIPE_ICON_URL", "https://sonobolt.com/assets/sonobolt-icon-stripe.png").strip())

    def __post_init__(self):
        if self.service_area not in ("AE", "AE-DU"):
            raise ValueError(f"DJAI_SERVICE_AREA={self.service_area!r} is not AE or AE-DU")
        if bad := [c for c in self.allowed_countries if not (len(c) == 2 and c.isascii() and c.isalpha())]:
            raise ValueError(f"DJAI_ALLOWED_COUNTRIES: {', '.join(bad)} is not a two-letter country code (the UAE is AE)")

    def owner_values_missing(self) -> list[str]:
        """The B10 variables still empty: the hosting and email providers with their countries (Privacy 3, PDPL
        Art 13(2))."""
        return [f"DJAI_{name.upper()}" for name in ("hosting_provider", "server_country", "email_provider",
                                                     "email_provider_country")
                if not getattr(self, name)]

    def link_expiry(self, created_at: float, sent_at: float) -> float:
        """When a mix whose link goes out at ``sent_at`` is deleted: ``retention_hours`` later, and never more than
        ``MAX_LIFE_H`` after the order, so a late send gets a shorter link (the owner's 48 hour rule)."""
        return min(sent_at + self.retention_hours * 3600, created_at + MAX_LIFE_H * 3600)

    @property
    def max_file_bytes(self) -> int:
        return int(self.max_file_mb * 1024 * 1024)

    @property
    def max_total_bytes(self) -> int:
        return int(self.max_total_mb * 1024 * 1024)
