"""Explicit-word detection on the lyrics block: stub. Owned by PR-8 (docs/analysis/ANALYSIS-SPEC.md).

The assembler calls `apply(ctx, lyrics)` only when `lyrics_record.build` returned a real block. `apply`
returns that block with `explicit`, `explicit_spans`, `wordlists` and per-word `explicit` flags filled in.
Until PR-8 lands it marks `explicit` as not run.
"""
from __future__ import annotations

from .schema import status_block


def apply(ctx, lyrics: dict) -> dict:
    return {**lyrics, "explicit": status_block("not_run", "not implemented (PR-8)")}
