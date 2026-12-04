"""Record block ``source_quality``: lossy cutoff and verdict, mains hum and clipping, measured on the decoded input.

``compute(x, rate, container_lossless)`` returns the block; ``analyze`` stores it in ``analysis.json`` and ``build(ctx)``
copies it into the record. Every detector is a heuristic (not a probability) and says why it did not judge
(``*_status``) instead of guessing.
"""
from __future__ import annotations

from ..ears import bandwidth, clipping, hum
from .schema import status_block


def compute(x, rate: int, container_lossless: bool | None = None) -> dict:
    bw = bandwidth.measure(x, rate, container_lossless)
    hm = hum.detect(x, rate)
    cl = clipping.detect(x, rate)
    return {"obw99_hz": bw["obw99_hz"], "cutoff_hz": bw["cutoff_hz"], "wall_db": bw["drop_db"],
            "lossy_likely": bw["lossy_likely"], "bandwidth_verdict": bw["verdict"], "bandwidth_status": bw["status"],
            "hum": hm["hum"], "mains_hz": hm["mains_hz"], "hum_harmonics_hz": hm["harmonics"],
            "hum_level_dbfs": hm["level_dbfs"], "hum_status": hm["status"],
            "clipped": cl["clipped"], "clip_scaled": cl["scaled"], "clip_share": cl["clip_share"],
            "peak_dbfs": cl["peak_dbfs"], "clip_status": cl["status"], "score_kind": "heuristic"}


def build(ctx) -> dict:
    """Record block from what ``analyze`` stored in ``analysis.json`` (the record has no audio)."""
    sq = (ctx.caches.get("analysis") or {}).get("source_quality")
    if not isinstance(sq, dict) or "cutoff_hz" not in sq:
        return status_block("not_run", "source quality not stored in analysis.json")
    return sq
