"""The web app's settings: limits, retention, quality gate. Every value reads its ``DJAI_*`` variable once, at construction."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("DJAI_DATA", "./djai-data")))
    max_file_mb: float = field(default_factory=lambda: _env_float("DJAI_MAX_UPLOAD_MB", 100))
    # an 8 h DJ mix needs ≈220 songs (≈2.2 min each), an 8 h full-songs mix ≈140 songs
    max_total_mb: float = field(default_factory=lambda: _env_float("DJAI_MAX_TOTAL_MB", 8000))
    max_files: int = field(default_factory=lambda: int(_env_float("DJAI_MAX_FILES", 250)))
    retention_hours: float = field(default_factory=lambda: _env_float("DJAI_RETENTION_HOURS", 24))
    mail_hold_hours: float = field(default_factory=lambda: _env_float("DJAI_MAIL_HOLD_HOURS", 72))
    mail_dryrun: Path | None = field(default_factory=lambda: os.environ.get("DJAI_MAIL_DRYRUN") or None)
    public_url: str = field(default_factory=lambda: os.environ.get("DJAI_PUBLIC_URL", ""))
    # one render: the critic checks, it doesn't steer (ENGINE-PLAN section 2). A reject holds the mix for a person (_check_quality)
    revise_rounds: int = field(default_factory=lambda: int(_env_float("DJAI_REVISE_ROUNDS", 0)))
    cleanup_interval_s: float = field(default_factory=lambda: _env_float("DJAI_CLEANUP_INTERVAL_S", 600))
    trust_proxy: bool = field(default_factory=lambda: os.environ.get("DJAI_TRUST_PROXY") == "1")
    min_files: int = 2
    max_queue: int = field(default_factory=lambda: int(_env_float("DJAI_MAX_QUEUE", 10)))
    jobs_per_hour: int = field(default_factory=lambda: int(_env_float("DJAI_JOBS_PER_HOUR", 20)))
    job_stall_s: float = field(default_factory=lambda: _env_float("DJAI_JOB_STALL_S", 7200))
    max_job_age_hours: float = field(default_factory=lambda: _env_float("DJAI_MAX_JOB_AGE_HOURS", 96))
    min_free_gb: float = field(default_factory=lambda: _env_float("DJAI_MIN_FREE_GB", 5))
    allowed_origins: list[str] = field(default_factory=lambda: [
        o.strip().rstrip("/") for o in os.environ.get("DJAI_ALLOWED_ORIGINS", "").split(",") if o.strip() not in ("", "*")])
    max_song_minutes: float = field(default_factory=lambda: _env_float("DJAI_MAX_SONG_MINUTES", 15))
    min_minutes: float = 1.0
    max_minutes: float = 480.0          # always one file, never segments
    keep_intermediate: bool = field(default_factory=lambda: os.environ.get("DJAI_KEEP_INTERMEDIATE") == "1")
    # quality gate (ears critic) -- the app runs unattended, so a mix the critic rejects
    # (or that could not be checked) is held for an internal review instead of delivered
    quality_check: bool = field(default_factory=lambda: os.environ.get("DJAI_QUALITY_CHECK", "1") != "0")
    hold_rejected: bool = field(default_factory=lambda: os.environ.get("DJAI_HOLD_REJECTED", "1") != "0")
    hold_unchecked: bool = field(default_factory=lambda: os.environ.get("DJAI_HOLD_UNCHECKED", "1") != "0")
    admin_token: str = field(default_factory=lambda: os.environ.get("DJAI_ADMIN_TOKEN", ""))
    legal_dir: Path = field(default_factory=lambda: Path(
        os.environ.get("DJAI_LEGAL_DIR") or Path(__file__).resolve().parents[4] / "docs" / "legal"))

    @property
    def max_file_bytes(self) -> int:
        return int(self.max_file_mb * 1024 * 1024)

    @property
    def max_total_bytes(self) -> int:
        return int(self.max_total_mb * 1024 * 1024)
