"""The choosing: boundaries by dynamic programming over bar lines, names part by part. The weights are a logistic
regression per bar line and a softmax regression per part, fitted by ``tools/analysis/sections_fit.py``;
``section_weights.py`` holds the numbers.
"""
from __future__ import annotations

import numpy as np

from .. import phrases
from .section_witnesses import part_features

KINDS = ("intro", "verse", "pre_chorus", "chorus", "post_chorus", "bridge", "build", "drop", "breakdown",
         "instrumental", "outro")
NEEDS_WORDS = ("verse", "pre_chorus", "chorus", "post_chorus", "bridge", "instrumental")
# The only kinds the finder claims. Others reached the naming precision on neither labelling of the held-out songs
# (intro 0.93 / 0.90; outro 0.67 / 0.70; drop 0.50): they are a guess, said apart.
CLAIMED = ("intro",)
MAX_BARS = 32
MIN_BARS = 2
NEAR = 7                    # bars: how far apart two bars of one part are compared


# ------------------------------------------------------------------ fitting (plain numpy and scipy)
def _minimise(loss, start: np.ndarray) -> np.ndarray:
    from scipy.optimize import minimize

    return minimize(loss, start, jac=True, method="L-BFGS-B", options={"maxiter": 500}).x


def fit_logistic(x: np.ndarray, y: np.ndarray, penalty: float = 2.0) -> tuple[np.ndarray, float]:
    """``(weights, bias)`` of an L2-penalised logistic regression; ``y`` may be a share between 0 and 1."""
    def loss(theta):
        z = x @ theta[:-1] + theta[-1]
        value = np.sum(np.logaddexp(0, z) - y * z) + 0.5 * penalty * theta[:-1] @ theta[:-1]
        err = 1.0 / (1.0 + np.exp(-z)) - y
        return value, np.append(x.T @ err + penalty * theta[:-1], err.sum())

    theta = _minimise(loss, np.zeros(x.shape[1] + 1))
    return theta[:-1], float(theta[-1])


def _log_softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    return z - np.log(np.exp(z).sum(axis=1, keepdims=True))


def fit_softmax(x: np.ndarray, y: np.ndarray, weight: np.ndarray, kinds: int, penalty: float) -> tuple[np.ndarray, np.ndarray]:
    """``(weights kinds x features, bias)`` of an L2-penalised softmax regression on class numbers ``y``."""
    f = x.shape[1]
    hot = np.eye(kinds)[y] * weight[:, None]

    def loss(theta):
        w, b = theta[:kinds * f].reshape(kinds, f), theta[kinds * f:]
        logp = _log_softmax(x @ w.T + b)
        value = -np.sum(hot * logp) + 0.5 * penalty * np.sum(w * w) + 0.05 * np.sum(b * b)
        err = np.exp(logp) * weight[:, None] - hot
        return value, np.concatenate([(err.T @ x + penalty * w).ravel(), err.sum(axis=0) + 0.1 * b])

    theta = _minimise(loss, np.zeros(kinds * f + kinds))
    return theta[:kinds * f].reshape(kinds, f), theta[kinds * f:]


# ------------------------------------------------------------------ boundaries
def length_cost(bars: int) -> float:
    """A mild preference for phrases of 4, 8, 16 bars (and 12, 24, 32)."""
    return 0.0 if bars % 4 == 0 else 0.5 if bars % 2 == 0 else 1.0


def togetherness(sim: np.ndarray) -> np.ndarray:
    """``out[a, b]``: how much more alike than usual the bars of the part ``a..b`` are, summed over pairs at most
    ``NEAR`` bars apart and divided by twice that width (the score of the CBM method, arXiv 2311.18604, centred)."""
    n = len(sim)
    rows, cols = np.indices(sim.shape)
    near = np.where((np.abs(rows - cols) <= NEAR) & (rows != cols), sim - sim.mean(), 0.0)
    total = np.zeros((n + 1, n + 1))
    total[1:, 1:] = near.cumsum(axis=0).cumsum(axis=1)
    out = np.zeros((n + 1, n + 1))
    for a in range(n):
        for b in range(a + 1, min(n, a + MAX_BARS) + 1):
            out[a, b] = (total[b, b] - total[a, b] - total[b, a] + total[a, a]) / (2 * NEAR)
    return out


def choose_bounds(gain: np.ndarray, together: np.ndarray, cost: float, same: float) -> list[int]:
    """``[0, ..., n]`` with the largest sum of boundary gains, minus length costs, plus ``same`` x togetherness."""
    n = len(gain) - 1
    best = np.full(n + 1, -np.inf)
    best[0] = 0.0
    prev = np.zeros(n + 1, int)
    for b in range(1, n + 1):
        for a in range(max(0, b - MAX_BARS), b):
            if b - a < MIN_BARS and n >= MIN_BARS:
                continue
            price = cost * length_cost(b - a) * (0.5 if a == 0 or b == n else 1.0)      # pickups and cut endings
            value = best[a] + (gain[b] if b < n else 0.0) - price + same * together[a, b]
            if value > best[b]:
                best[b], prev[b] = value, a
    out = [n]
    while out[-1] > 0:
        out.append(int(prev[out[-1]]))
    return out[::-1]


def boundary_logit(seen: dict, weights: dict) -> np.ndarray:
    return seen["x"] @ np.asarray(weights["boundary"]) + weights["boundary_bias"]


def bounds_for(seen: dict, weights: dict) -> list[int]:
    return choose_bounds(boundary_logit(seen, weights) - weights["threshold"], togetherness(seen["sim"]),
                         weights["cost"], weights["same"])


# ------------------------------------------------------------------ names
def part_odds(seen: dict, bounds: list[int], weights: dict) -> np.ndarray:
    """``(parts x KINDS)``: how likely each kind is for each part."""
    x = part_features(seen, bounds)
    return np.exp(_log_softmax(x @ np.asarray(weights["part"]).T + np.asarray(weights["part_bias"])))


def letter(kind: str) -> str:
    """The letter of an unnamed part: one per kind leant to, so parts believed alike stay together."""
    return chr(ord("a") + KINDS.index(kind))


def name_parts(odds: np.ndarray, at_least: dict, *, words: bool) -> list[str]:
    """The likeliest kind of each part where it is likely enough to be named, else ``not_sure:<letter>`` (one letter
    per likeliest kind, so parts believed alike stay together). Without words no kind of the song form is named."""
    out = []
    for row in odds:
        best = int(np.argmax(row))
        kind = KINDS[best]
        named = row[best] >= at_least.get(kind, 2.0) and (words or kind not in NEEDS_WORDS)
        out.append(kind if named else f"not_sure:{letter(kind)}")
    return out


def name_drops(seen: dict, bounds: list[int], names: list[str]) -> list[str]:
    """``drop`` where ``phrases.find_drops`` finds the bass coming back after a build, in a part with little singing."""
    feat, out = seen["feat"], list(names)
    mix = np.asarray(feat["mix_db"], float)
    hits = np.asarray(feat.get("hit_rate", np.zeros(len(mix))), float)                     # attacks per beat, per bar
    voice = seen["sung"] if seen["has_words"] else seen["stems"].get("voice", np.zeros(len(mix)))
    for d in phrases.find_drops(mix, np.asarray(feat["low_db"], float), np.asarray(feat["high_db"], float), hits,
                                set(bounds), beats_per_bar=seen["beats_per_bar"]):
        for i, (a, b) in enumerate(zip(bounds, bounds[1:])):
            if a <= d["bar"] < b and voice[a:b].mean() < 0.25:
                out[i] = "drop"
    return out


def decide(seen: dict, weights: dict) -> tuple[list[int], list[str], list[str]]:
    """``(bar lines, the label of each part between them, the best guess of each)``. A label is a claim: a kind in
    ``CLAIMED`` or ``not_sure:<letter>``. The guess is the kind the model or the drop rule leans to; it is no claim."""
    bounds = bounds_for(seen, weights)
    odds = part_odds(seen, bounds, weights)
    names = name_parts(odds, weights["name_at"], words=seen["has_words"])
    names = name_drops(seen, bounds, names)
    guesses = [KINDS[int(np.argmax(row))] if x.startswith("not_sure") else x for row, x in zip(odds, names)]
    keep = join_ends(list(range(len(names) + 1)), names)[0][:-1]        # which parts stay when the ends are joined
    bounds = [bounds[i] for i in keep] + [bounds[-1]]
    guesses = [guesses[i] for i in keep]
    labels = [g if names[i] == g and g in CLAIMED else f"not_sure:{letter(g)}" for i, g in zip(keep, guesses)]
    return bounds, labels, guesses


def join_ends(bounds: list[int], labels: list[str]) -> tuple[list[int], list[str]]:
    """A song has one intro and one outro: neighbours both named so become one part."""
    keep = [i for i, x in enumerate(labels) if not (i and x == labels[i - 1] and x in ("intro", "outro"))]
    return [bounds[i] for i in keep] + [bounds[-1]], [labels[i] for i in keep]
