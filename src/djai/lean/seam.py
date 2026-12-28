"""Where a loop seam may be cut without cutting off a drum hit.

A loop is joined just before a bar line. A song does not always play its downbeat on the line: a hit that starts earlier
than the cut is lost, and what is left of it is heard late beside the other turns of the loop. ``early_hit`` says how far
before a line such a hit starts, so the cut can move in front of it.

Limits: a heuristic on the drum stem (a sharp rise to a good share of the loudest level there); a soft swell is not seen.
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d

LOOK_S = 0.060  # a hit of this line starts no earlier than this
HIT_PEAK = 0.02  # quieter drums than this hold no hit to protect
HIT_SHARE = 0.3  # a hit reaches this share of the loudest level around the line


def early_hit(drums: np.ndarray, rate: int, line: int) -> int:
    """Frames before frame ``line`` at which the drum hit of that line starts; 0 when none starts before it."""
    a = max(0, line - 2 * int(LOOK_S * rate))
    piece = drums[a : max(a, line + int(0.030 * rate))]
    lo, at = max(0, line - int(LOOK_S * rate) - a), line - a
    if len(piece) <= at or at <= lo:
        return 0
    width = max(1, int(0.001 * rate))
    env = maximum_filter1d(np.abs(piece).max(axis=1), width)
    peak = float(env[lo:].max())
    floor = float(np.percentile(env[:lo], 90)) if lo else 0.0
    if peak < HIT_PEAK or floor > peak * HIT_SHARE:
        return 0
    over = env[lo:at] > max(2.0 * floor, peak * HIT_SHARE)
    if not over.any() or over[0]:  # already sounding where the look starts: a tail, not this line's hit
        return 0
    return max(at - lo - int(np.argmax(over)) - width // 2, 0)  # the filter sees a hit half its width early
