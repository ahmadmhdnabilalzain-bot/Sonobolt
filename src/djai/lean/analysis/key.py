"""Record block `key`: stub. Owned by PR-4 (docs/analysis/ANALYSIS-SPEC.md, section 3).

The assembler calls `build(ctx)` and puts the result in the record. Until PR-4 lands this returns the
not-run marker, which the schema accepts.
"""
from __future__ import annotations

from .schema import status_block


def build(ctx) -> dict:
    return status_block("not_run", "not implemented (PR-4)")
