"""Record blocks `sections` and `sections_status`: stub. Owned by PR-6 (docs/analysis/ANALYSIS-SPEC.md).

`build(ctx)` returns ``{"sections": [...], "sections_status": {...}}``. Until PR-6 lands: no sections and a
not-run status.
"""
from __future__ import annotations

from .schema import status_block


def build(ctx) -> dict:
    return {"sections": [], "sections_status": status_block("not_run", "not implemented (PR-6)")}
