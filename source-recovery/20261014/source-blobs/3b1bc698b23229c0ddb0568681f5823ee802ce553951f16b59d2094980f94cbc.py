"""Eight finite exact controls; future guarded pytest only, no audio evidence."""
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


HERE = Path(__file__).resolve().parent


@pytest.fixture(scope="module")
def subject():
    manifest_path = HERE / "MANIFEST.json"
    original_manifest = manifest_path.read_bytes()
    manifest = json.loads(original_manifest)
    original = {}
    for row in manifest["files"]:
        path = HERE / row["path"]
        assert path.parent == HERE and path.is_file() and not path.is_symlink()
        data = path.read_bytes()
        assert len(data) == row["bytes"]
        assert hashlib.sha256(data).hexdigest() == row["sha256"]
        original[path] = data
    spec = importlib.util.spec_from_file_location("private_coherent_pulse_math", HERE / "affine_pulse.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        yield module
    finally:
        assert manifest_path.read_bytes() == original_manifest
        for path, data in original.items():
            assert path.read_bytes() == data


def _decode(pair):
    return Fraction(*pair)


def _vertices(result):
    return {(_decode(row["phase"]), _decode(row["period"])) for row in result["vertices"]}


def _independent_vertices(intervals):
    """Small-case oracle: enumerate ALL boundary-line pairs, no clipping."""
    boundaries = [(i, Fraction(endpoint)) for i, row in enumerate(intervals) for endpoint in row]
    points = set()
    for a, (i, bound_i) in enumerate(boundaries):
        for j, bound_j in boundaries[a + 1:]:
            if i == j:
                continue
            period = (bound_j - bound_i) / (j - i)
            phase = bound_i - i * period
            if period > 0 and all(lo <= phase + k * period <= hi
                                  for k, (lo, hi) in enumerate(intervals)):
                points.add((phase, period))
    # Intersections can lie inside an edge when constraints are redundant.
    # Independent extremality: an interior-edge point has collinear neighbors
    # on both sides; remove it. Genuine polygon corners cannot satisfy this.
    return {point for point in points if not any(
        a != point and b != point and a != b
        and (a[0] - point[0]) * (b[1] - point[1]) == (a[1] - point[1]) * (b[0] - point[0])
        and (a[0] - point[0]) * (b[0] - point[0]) + (a[1] - point[1]) * (b[1] - point[1]) < 0
        for a in points for b in points)}


def _verify_original_constraints(intervals, result):
    vertices = _vertices(result)
    assert vertices
    for phase, period in vertices:
        assert period > 0
        assert all(lo <= phase + i * period <= hi for i, (lo, hi) in enumerate(intervals))
    assert result["intervals_original"] == [
        [[Fraction(lo).numerator, Fraction(lo).denominator],
         [Fraction(hi).numerator, Fraction(hi).denominator]] for lo, hi in intervals]
    assert result["event_indices_original"] == list(range(len(intervals)))
    assert result["selected_witness"] is None
    assert result["clock_activation"] is False
    assert result["intervals_are_calibrated_beat_bounds"] is False
    assert result["beat_truth"] == result["metrical_unit"] == "unknown"
    assert [_decode(x) for x in result["period_bounds"]] == [
        min(p for _, p in vertices), max(p for _, p in vertices)]


def test_A1_exact_grid_is_one_original_constraint_point(subject):
    intervals = [(10, 10), (17, 17), (24, 24), (31, 31)]
    result = subject.solve_affine_pulses(intervals)
    assert result["status"] == "feasible" and result["dimension"] == 0
    assert _vertices(result) == {(Fraction(10), Fraction(7))}
    _verify_original_constraints(intervals, result)
    assert subject.witness_satisfies(intervals, 10, 7)
    assert not subject.witness_satisfies(intervals, 10, 0)
    assert not subject.witness_satisfies(intervals, 11, 7)


def test_A2_coarse_alternating_hops_preserve_latent_alternatives_without_truth(subject):
    # Rounded-like cells are PROSPECTIVE assumptions, not detector error bounds.
    reported = [8192, 36864, 66560, 95232, 124928]
    intervals = [(point - 512, point + 512) for point in reported]
    original = tuple(intervals)
    result = subject.solve_affine_pulses(intervals)
    assert result["status"] == "feasible"
    assert subject.witness_satisfies(intervals, Fraction(7936), Fraction(29184))
    assert _decode(result["period_bounds"][0]) < _decode(result["period_bounds"][1])
    assert _vertices(result) == _independent_vertices(intervals)
    assert tuple(intervals) == original
    _verify_original_constraints(intervals, result)


def test_A3_ordered_but_contradictory_intervals_are_infeasible(subject):
    intervals = [(0, 1), (10, 11), (40, 41)]
    result = subject.solve_affine_pulses(intervals)
    assert result["status"] == "infeasible"
    assert result["vertices"] == [] and result["period_bounds"] is None
    assert result["reason"] == "no_constant_period_satisfies_every_original_interval"
    assert not _independent_vertices(intervals)
    assert not subject.witness_satisfies(intervals, 0, 10)


def test_A4_wide_competing_fits_retain_full_polygon_and_interior_witnesses(subject):
    intervals = [(0, 4), (10, 14)]
    result = subject.solve_affine_pulses(intervals)
    assert result["dimension"] == 2
    assert _vertices(result) == {(Fraction(0), Fraction(10)), (Fraction(0), Fraction(14)),
                                 (Fraction(4), Fraction(6)), (Fraction(4), Fraction(10))}
    assert result["period_bounds"] == [[6, 1], [14, 1]]
    for phase, period in ((0, 14), (4, 6), (2, 10), (1, 12)):
        assert subject.witness_satisfies(intervals, phase, period)
    assert not subject.witness_satisfies(intervals, 4, 14)
    assert not subject.witness_satisfies(intervals, 2, 5)
    _verify_original_constraints(intervals, result)


def test_A5_exact_translation_and_positive_rational_scale_preserve_all_vertices(subject):
    intervals = [(Fraction(1, 3), Fraction(4, 3)), (Fraction(10, 3), Fraction(13, 3)),
                 (Fraction(19, 3), Fraction(22, 3))]
    baseline = subject.solve_affine_pulses(intervals)
    translation, scale = Fraction(7, 5), Fraction(11, 7)
    translated = [(lo + translation, hi + translation) for lo, hi in intervals]
    scaled = [(lo * scale, hi * scale) for lo, hi in intervals]
    shifted_result = subject.solve_affine_pulses(translated)
    scaled_result = subject.solve_affine_pulses(scaled)
    assert _vertices(shifted_result) == {(phase + translation, period) for phase, period in _vertices(baseline)}
    assert _vertices(scaled_result) == {(phase * scale, period * scale) for phase, period in _vertices(baseline)}
    for rows, result in ((intervals, baseline), (translated, shifted_result), (scaled, scaled_result)):
        assert _vertices(result) == _independent_vertices(rows)
        _verify_original_constraints(rows, result)


def test_A6_bool_float_nonfinite_shape_and_invalid_endpoints_never_enter_solver(subject):
    for intervals in ([True, (2, 3)], [(True, 1), (2, 3)], [(0, False), (2, 3)],
                      [(0.0, 1), (2, 3)], [(0, float("nan")), (2, 3)],
                      [(0, float("inf")), (2, 3)], [(0, 1, 2), (3, 4)],
                      [(-1, 0), (2, 3)], [(2, 1), (3, 4)], "not-intervals"):
        with pytest.raises(ValueError):
            subject.solve_affine_pulses(intervals)
    for bad in (True, 1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            subject.witness_satisfies([(0, 1), (2, 3)], 0, bad)


def test_A7_missing_overlap_touch_and_reversed_order_are_explicitly_unsupported(subject):
    for intervals in ([], [(0, 0)], [(0, 2), (1, 3)], [(0, 2), (2, 4)], [(5, 6), (1, 2)]):
        result = subject.solve_affine_pulses(intervals)
        assert result["status"] == "unsupported" and result["reason"]
        assert result["vertices"] == [] and result["period_bounds"] is None
        assert result["clock_activation"] is False
        assert not subject.witness_satisfies(intervals, 0, 1)


def test_A8_complete_vertices_degenerate_segments_and_full_witness_constraints(subject):
    cases = ([(0, 0), (2, 4)], [(0, 2), (4, 6), (8, 10)],
             [(1, 4), (8, 9), (14, 18), (21, 26)],
             [(0, 3), (8, 11), (16, 19), (24, 27), (32, 35)])
    for intervals in cases:
        result = subject.solve_affine_pulses(intervals)
        assert result["status"] == "feasible"
        vertices = _vertices(result)
        assert vertices == _independent_vertices(intervals)
        _verify_original_constraints(intervals, result)
        for left in vertices:
            for right in vertices:
                for weight in (Fraction(0), Fraction(1, 3), Fraction(2, 3), Fraction(1)):
                    phase = weight * left[0] + (1 - weight) * right[0]
                    period = weight * left[1] + (1 - weight) * right[1]
                    assert subject.witness_satisfies(intervals, phase, period)
                    assert all(lo <= phase + i * period <= hi
                               for i, (lo, hi) in enumerate(intervals))
    assert subject.solve_affine_pulses(cases[0])["dimension"] == 1
