"""Record block `genre`: the family call, how sure it is in plain words, and what it was read from (PR-7).

The call is the existing rule layer of ``djai.lean.genre`` (rhythm template over the drum stem, tempo, sung
language, Cnn14 tags when the model is installed). Everything here is a heuristic ranking: ``score`` is a
hand-set weighted sum, ``margin`` the gap between the best and second family. Neither is a probability and
the block says so (``score_kind``, ``margin_kind``, ``certainty.text``). Measured level, with its limits:
docs/analysis/measurements/genre.md.

``build(ctx)`` returns the not-run marker when the drum stem or beats are missing; any other exception
propagates and the assembler records ``failed`` without copying its text.
"""
from __future__ import annotations

from djai.lean import genre

from .schema import status_block

RANKED_KEEP = 5
LIMITS = [
    "Heuristic ranking from hand-set weights; not a probability and not a measured chance of being right.",
    "Earlier version of this rule layer named the right family for 13 of 40 real songs; the current version "
    "has not been measured on real full songs (no open labelled set of them).",
    "Measured only on rhythm-only drum renders and synthetic drum patterns: a weak test.",
    "Families are coarse: no sub-genres, and no class for several regional styles.",
    "Without audio tags the call stays 'unsure' unless the drum pattern is a strong match.",
]


def block_from(features: dict, tags: dict | None = None, table: dict | None = None) -> dict:
    """The record block for already-computed rhythm ``features`` and optional AudioSet ``tags``."""
    table = table or genre.rules()
    got = genre.classify(features, tags, table)
    scores = got["scores"]
    order = sorted(scores, key=lambda f: (-scores[f], f))
    rhythm = got["rhythm"]
    return {
        "family": got["family"], "sub_genre": None,
        "ranked": [{"family": f, "score": scores[f]} for f in order[:RANKED_KEEP]],
        "score_kind": "heuristic",
        "evidence": {"rhythm": rhythm["pattern"], "rhythm_score": rhythm["score"], "tempo_bpm": got["bpm"],
                     "language": features.get("language"), "tags_used": got["tags_used"]},
        "bpm_range_family": list(table["families"][got["family"]]["bpm"]),
        "margin": got["margin"], "margin_kind": "heuristic",
        "certainty": got["certainty"],
        "method": got["method"], "limits": list(LIMITS),
    }


def _tags(track_dir) -> dict | None:
    """Cnn14 tags when torch and the checkpoint are installed, else None. A broken install is not fatal."""
    if not genre.tagger_available():
        return None
    try:
        return genre.track_features(track_dir, use_tags=True)[1]
    except (ValueError, OSError):
        return None


def build(ctx) -> dict:
    if not (ctx.caches.get("analysis") or {}).get("stems"):
        return status_block("not_run", "no analysis with a drum stem for this track")
    try:
        stem = ctx.track_dir.parent.parent / str(ctx.caches["analysis"]["stems"]["paths"]["drums"]).replace("\\", "/")
        if not stem.is_file():
            raise FileNotFoundError("drums")
        features = genre.rhythm_of_track(ctx.track_dir)
    except (FileNotFoundError, KeyError):
        return status_block("not_run", "drum stem or beats are not available for this track")
    return block_from(features, _tags(ctx.track_dir))
