"""Clean edit of the vocal stem: stub. Owned by PR-9 (docs/analysis/ANALYSIS-SPEC.md).

The assembler calls `apply(ctx, lyrics)` only when `lyrics_record.build` returned a real block. `apply`
returns that block with `clean` filled in. Until PR-9 lands: `clean` is not available.
"""
from __future__ import annotations

from .schema import status_block


def apply(ctx, lyrics: dict) -> dict:
    return {**lyrics, "clean": {**status_block("not_run", "not implemented (PR-9)"), "available": False}}
