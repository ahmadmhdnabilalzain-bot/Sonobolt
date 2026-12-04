"""Window voting: one label from several windows spread across a song, with how much the windows agree.

Method: each window has a score per label. The winner is the label with the best mean score; ``agreement`` is the
share of windows whose own best label equals the winner. A certainty word comes from fixed cut points on
agreement and on the margin between the best and second-best mean score. When the evidence is weak the vote
abstains: ``label`` is None and the word is ``unclear``. It does not guess.

Limits: ``agreement`` and the margin are heuristic shares of windows, not probabilities, and the cut points
(``CLEAR_AGREEMENT`` and the rest) are the author's judgement, not fitted on labelled songs. With few windows
the share is coarse (six windows move in steps of 17 %). Implemented and unit-tested on synthetic windows; not measured on real songs.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping

CLEAR_AGREEMENT = 0.75      # at least this share of windows agree with the winner
LIKELY_AGREEMENT = 0.5      # below this the vote is "unclear"
MIN_MARGIN = 0.02           # best minus second-best mean score; below it the vote is "unclear"
MIN_WINDOWS = 2             # one window cannot show agreement


def certainty_word(agreement: float, margin: float, windows: int) -> str:
    if windows < MIN_WINDOWS or margin < MIN_MARGIN or agreement < LIKELY_AGREEMENT:
        return "unclear"
    return "clear" if agreement >= CLEAR_AGREEMENT else "likely"


def vote(window_scores: Iterable[Mapping[str, float]], labels: Iterable[str] | None = None) -> dict:
    """Vote over per-window ``{label: score}`` dicts, limited to ``labels`` when given.

    Returns ``label`` (None when unclear), ``top`` (the best mean label even when the vote abstains), ``agreement``
    (share of windows, 0..1), ``margin`` (best minus second-best mean score), ``certainty`` (``clear`` / ``likely``
    / ``unclear``), ``windows``, ``mean`` (label -> mean score) and the method and limits in words."""
    rows = [{k: float(v) for k, v in w.items() if math.isfinite(float(v))} for w in window_scores]
    allowed = set(labels) if labels is not None else None
    if allowed is not None:
        rows = [{k: v for k, v in r.items() if k in allowed} for r in rows]
    rows = [r for r in rows if r]
    note = {"method": "mean score per label over windows; agreement = share of windows whose best label is the winner",
            "limits": "a heuristic share of windows, not a probability; cut points are judgement, not fitted"}
    if not rows:
        return {"label": None, "top": None, "agreement": 0.0, "margin": 0.0, "certainty": "unclear",
                "windows": 0, "mean": {}, **note}
    names = sorted({k for r in rows for k in r})
    mean = {k: sum(r.get(k, 0.0) for r in rows) / len(rows) for k in names}
    order = sorted(names, key=lambda k: (-mean[k], k))
    top = order[0]
    margin = mean[top] - mean[order[1]] if len(order) > 1 else mean[top]
    wins = sum(1 for r in rows if min(r, key=lambda k: (-r[k], k)) == top)
    agreement = wins / len(rows)
    word = certainty_word(agreement, margin, len(rows))
    return {"label": top if word != "unclear" else None, "top": top, "agreement": round(agreement, 3),
            "margin": round(margin, 4), "certainty": word, "windows": len(rows),
            "mean": {k: round(v, 4) for k, v in mean.items()}, **note}
