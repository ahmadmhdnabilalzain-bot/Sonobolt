"""Reasoning layer of the engine (docs/ENGINE-PLAN.md): decide from numbers before any audio."""
from .song import Fact, Song, trust, understand

__all__ = ["Fact", "Song", "trust", "understand"]
