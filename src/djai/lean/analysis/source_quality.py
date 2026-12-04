"""Record block ``source_quality``: lossy cutoff and mains hum, measured on the decoded input.

``build(x, rate)`` returns the block. Both detectors are heuristics (not probabilities); each says why it did not
judge (``status``) instead of guessing.
"""
from __future__ import annotations

from ..ears import bandwidth, hum


def build(x, rate: int) -> dict:
    bw = bandwidth.measure(x, rate)
    hm = hum.detect(x, rate)
    return {"obw99_hz": bw["obw99_hz"], "cutoff_hz": bw["cutoff_hz"], "lossy_likely": bw["lossy_likely"],
            "bandwidth_status": bw["status"], "hum": hm["hum"], "mains_hz": hm["mains_hz"],
            "hum_harmonics_hz": hm["harmonics"], "hum_level_dbfs": hm["level_dbfs"], "hum_status": hm["status"],
            "score_kind": "heuristic"}
