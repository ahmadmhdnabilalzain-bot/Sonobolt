"""Synthetic songs as the booth keeps them: the parts that are read, and the three files that are played (DJAI-626)."""
from __future__ import annotations


def three(parts: dict) -> dict:
    """The instrumental and the beat and bass of these parts (drums, bass, vocals, other)."""
    beat = parts["drums"] + parts["bass"]
    return {"instrumental": beat + parts["other"], "beat_bass": beat}
