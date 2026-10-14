"""Exact affine-pulse feasibility; supplied intervals are hypotheses, not truth.

No report, acoustic observer, source, BPM, alias or desired output is an input.
All solutions of lower_i <= phase + i * period <= upper_i are retained.
"""
from fractions import Fraction


SCHEMA = "affine-pulse-feasible-set-v1"


def _exact(value):
    if type(value) is int:
        return Fraction(value)
    if type(value) is Fraction:
        return value
    raise ValueError("Coordinates must be exact integers or Fraction values; no bool or float.")


def _intervals(intervals):
    if not isinstance(intervals, (list, tuple)):
        raise ValueError("An ordered complete list or tuple of location intervals is required.")
    rows = []
    for row in intervals:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            raise ValueError("Each location interval requires exactly two endpoints.")
        lo, hi = map(_exact, row)
        if lo < 0 or hi < lo:
            raise ValueError("Intervals must have nonnegative ordered endpoints.")
        rows.append((lo, hi))
    return tuple(rows)


def _reason(rows):
    if len(rows) < 2:
        return "at_least_two_complete_intervals_required"
    if any(left[1] >= right[0] for left, right in zip(rows, rows[1:])):
        return "inclusive_overlap_or_event_order_unavailable"
    return None


def _rational(value):
    return [value.numerator, value.denominator]


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _hull(points):
    """Canonical counterclockwise vertices; retain endpoints of a segment."""
    points = sorted(set(points))
    if len(points) < 2:
        return points
    lower, upper = [], []
    for point in points:
        while len(lower) >= 2 and _cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)
    for point in reversed(points):
        while len(upper) >= 2 and _cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)
    return lower[:-1] + upper[:-1]


def _clip(vertices, phase_coefficient, period_coefficient, constant):
    """Intersect a closed convex set with a*phase + b*period + c >= 0."""
    if not vertices:
        return []

    def side(point):
        return phase_coefficient * point[0] + period_coefficient * point[1] + constant

    result = []
    for start, end in zip(vertices, vertices[1:] + vertices[:1]):
        at_start, at_end = side(start), side(end)
        if at_start >= 0:
            result.append(start)
        if (at_start < 0) != (at_end < 0):
            fraction = at_start / (at_start - at_end)
            result.append(tuple(a + fraction * (b - a) for a, b in zip(start, end)))
    return _hull(result)


def witness_satisfies(intervals, phase, period):
    """Test a caller-supplied witness against every ORIGINAL interval.

    This does not choose a witness or certify interval accuracy. Unsupported
    overlapping/missing grids have no admitted witness under this contract.
    """
    rows = _intervals(intervals)
    phase, period = _exact(phase), _exact(period)
    return (_reason(rows) is None and period > 0
            and all(lo <= phase + i * period <= hi for i, (lo, hi) in enumerate(rows)))


def solve_affine_pulses(intervals):
    """Return the complete bounded convex solution set, or explicit refusal.

    Consecutive supplied intervals must be disjoint including endpoints.
    This guarantees strictly positive periods without discarding a zero-period
    boundary. Intervals of overlapping uncertain events remain unsupported.
    A point, segment or polygon is represented by ALL canonical hull vertices;
    their closed convex hull includes every alternative, not just its vertices.
    """
    rows = _intervals(intervals)
    result = {
        "schema": SCHEMA,
        "status": "unsupported",
        "reason": _reason(rows),
        "intervals_original": [[_rational(lo), _rational(hi)] for lo, hi in rows],
        "event_indices_original": list(range(len(rows))),
        "assumptions": ["constant_positive_period", "complete_unchanged_event_order",
                        "supplied_location_intervals_are_hypotheses"],
        "dimension": None,
        "vertices": [],
        "period_bounds": None,
        "phase_bounds": None,
        "alternative_set": "closed_convex_hull_of_all_vertices",
        "selected_witness": None,
        "intervals_are_calibrated_beat_bounds": False,
        "beat_truth": "unknown",
        "metrical_unit": "unknown",
        "clock_activation": False,
    }
    if result["reason"] is not None:
        return result

    # Every solution satisfies these first/last-derived necessary bounds.
    # They bound the initial rectangle without pairwise O(n^2) interval joins.
    last = len(rows) - 1
    lower_period = (rows[-1][0] - rows[0][1]) / last
    upper_period = (rows[-1][1] - rows[0][0]) / last
    vertices = _hull([(phase, period) for phase in rows[0]
                      for period in (lower_period, upper_period)])
    for index, (lo, hi) in enumerate(rows):
        vertices = _clip(vertices, 1, index, -lo)
        vertices = _clip(vertices, -1, -index, hi)
        if not vertices:
            return {**result, "status": "infeasible",
                    "reason": "no_constant_period_satisfies_every_original_interval"}

    # Exact clipping yields only original-constraint intersections. Never
    # rebaseline an interval or choose a point in order to make a target fit.
    if not all(witness_satisfies(rows, phase, period) for phase, period in vertices):
        raise ArithmeticError("Internal feasible-set vertex violates an original interval.")
    return {**result, "status": "feasible", "reason": None,
            "dimension": 0 if len(vertices) == 1 else 1 if len(vertices) == 2 else 2,
            "vertices": [{"phase": _rational(phase), "period": _rational(period)}
                         for phase, period in vertices],
            "period_bounds": [_rational(min(point[1] for point in vertices)),
                              _rational(max(point[1] for point in vertices))],
            "phase_bounds": [_rational(min(point[0] for point in vertices)),
                             _rational(max(point[0] for point in vertices))]}
