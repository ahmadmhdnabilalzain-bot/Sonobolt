"""Twelve pure constrained-model controls; no acoustic or public-clock acceptance.

The source epoch is proved before private subject loading. These tests execute
only in the parent's guarded cloud slot. Test descriptors are not audio files.
The independent oracles characterize least squares by orthogonal residuals and
the feasible hull by all boundary intersections, not production clipping code.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import sys
from types import ModuleType
import uuid

import pytest


HERE = Path(__file__).resolve().parent
FAMILY = HERE.parent
ROOT = FAMILY.parents[1]
AFFINE_NAME = '_coherent_grid_frozen_affine_v1'
AFFINE_PATH = 'development/coherent-pulse-feasibility-candidate/affine_pulse.py'


def _encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def _digest(value):
    return hashlib.sha256(_encoded(value)).hexdigest()


def _physical(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    assert not path.is_symlink() and path.resolve() == path
    parents = []
    for parent in path.parents:
        p = parent.lstat()
        assert stat.S_ISDIR(p.st_mode) and not parent.is_symlink()
        assert parent.resolve() == parent
        parents.append((str(parent), p.st_dev, p.st_ino, p.st_mode))
    return ((s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
             s.st_mtime_ns, s.st_ctime_ns), tuple(parents))


@pytest.fixture(scope='module')
def subject():
    held = {}
    def retain(path, expected=None):
        before = _physical(path)
        body = path.read_bytes()
        assert _physical(path) == before
        if expected is not None:
            assert (len(body), hashlib.sha256(body).hexdigest()) == (
                expected['bytes'], expected['sha256'])
        held[path] = (before, body)
        return body
    origin_path = FAMILY / 'SOURCE-ORIGIN.json'
    origin = json.loads(retain(origin_path))
    for name, row in origin['files'].items():
        assert row['path'] == name and not Path(name).is_absolute()
        assert '..' not in Path(name).parts
        retain(ROOT / name, row)
    sources = sorted(p.relative_to(ROOT).as_posix()
                     for p in (ROOT / 'src/djai').rglob('*.py'))
    tests = sorted(p.relative_to(ROOT).as_posix()
                   for p in (ROOT / 'tests').rglob('*.py'))
    assert len(sources) == 114 and len(tests) == 125
    assert sources == origin['production_source_members']
    assert tests == origin['permanent_test_members']
    required = sources + tests + [AFFINE_PATH]
    required += [(HERE / name).relative_to(ROOT).as_posix()
                 for name in ('coherent_grid.py', 'test_coherent_grid.py')]
    assert all(name in origin['files'] for name in required)
    assert AFFINE_NAME not in sys.modules
    prefix = '_coherent_grid_controls_' + uuid.uuid4().hex
    package = ModuleType(prefix)
    package.__path__ = [str(FAMILY)]
    clock_package = ModuleType(prefix + '.clock')
    clock_package.__path__ = [str(HERE)]
    sys.modules[prefix] = package
    sys.modules[prefix + '.clock'] = clock_package
    try:
        path = HERE / 'coherent_grid.py'
        spec = importlib.util.spec_from_file_location(prefix + '.clock.coherent_grid', path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        exec(compile(held[path][1], str(path), 'exec'), module.__dict__)
        yield module
    finally:
        for name in list(sys.modules):
            if name == prefix or name.startswith(prefix + '.') or name == AFFINE_NAME:
                sys.modules.pop(name)
        for path, (before, body) in held.items():
            assert _physical(path) == before
            assert path.read_bytes() == body and _physical(path) == before
        assert sources == sorted(p.relative_to(ROOT).as_posix()
                                 for p in (ROOT / 'src/djai').rglob('*.py'))
        assert tests == sorted(p.relative_to(ROOT).as_posix()
                               for p in (ROOT / 'tests').rglob('*.py'))


def _case(times, *, frames=441000):
    """Constructed metadata only; no file or measured source is represented."""
    source = {'path': '/TEST/coherent-original.wav', 'bytes': 12345,
              'sha256': 'a' * 64, 'frames': frames, 'sample_rate_hz': 44100,
              'channels': 2, 'subtype': 'FLOAT'}
    report = {'schema_version': '0.2.0',
              'source': {'path': source['path'], 'name': 'coherent-original.wav',
                         'sha256': source['sha256'], 'sample_rate_hz': 44100,
                         'channels': 2, 'duration_seconds': frames / 44100},
              'analysis': {'rhythm': {
                  'status': 'estimated', 'bpm': 90.0, 'alternatives_bpm': [45.0, 180.0],
                  'beats_seconds': list(times),
                  'method': 'TEST controlled metadata; no detected acoustic truth'}}}
    return report, source


def _fraction(value):
    assert isinstance(value, list) and len(value) == 2
    assert all(type(x) is int for x in value) and value[1] > 0
    result = Fraction(*value)
    assert value == [result.numerator, result.denominator]
    return result


def _coordinates(report):
    return [Fraction(str(x)) * 44100
            for x in report['analysis']['rhythm']['beats_seconds']]


def _assert_ls(model, report):
    """Normal-equation characterization, independent of the fitting algorithm."""
    observed = _coordinates(report)
    phase = _fraction(model['ls']['phase_native_frames'])
    period = _fraction(model['ls']['period_native_frames'])
    assert period > 0
    fitted = [_fraction(x) for x in model['fitted_native_positions']]
    residuals = [_fraction(x) for x in model['residuals']]
    assert fitted == [phase + i * period for i in range(len(observed))]
    assert residuals == [x - y for x, y in zip(observed, fitted)]
    assert sum(residuals, Fraction()) == 0
    assert sum((i * value for i, value in enumerate(residuals)), Fraction()) == 0
    assert [_fraction(x) for x in model['original_native_positions']] == observed
    assert model['original_indices'] == list(range(len(observed)))
    assert [(_fraction(a), _fraction(b)) for a, b in model['cells_original']] == [
        (x - 512, x + 512) for x in observed]
    capacity = model['source_identity']['frames']
    assert [(_fraction(a), _fraction(b)) for a, b in model['cells_source_domain']] == [
        (max(Fraction(0), x - 512), min(Fraction(capacity), x + 512)) for x in observed]
    assert _fraction(model['ls']['model_bpm']) == Fraction(60 * 44100) / period
    return phase, period, residuals


def _independent_vertices(intervals):
    """Enumerate every pair of original boundary lines, without clipping."""
    boundaries = [(i, endpoint) for i, row in enumerate(intervals) for endpoint in row]
    points = set()
    for offset, (i, a) in enumerate(boundaries):
        for j, b in boundaries[offset + 1:]:
            if i == j:
                continue
            period = (b - a) / (j - i)
            phase = a - i * period
            if period > 0 and all(lo <= phase + k * period <= hi
                                  for k, (lo, hi) in enumerate(intervals)):
                points.add((phase, period))
    # Remove redundant intersections in the interior of a straight hull edge.
    return {p for p in points if not any(
        a != p and b != p and a != b
        and (a[0] - p[0]) * (b[1] - p[1]) == (a[1] - p[1]) * (b[0] - p[0])
        and (a[0] - p[0]) * (b[0] - p[0]) + (a[1] - p[1]) * (b[1] - p[1]) < 0
        for a in points for b in points)}


def _vertices(affine):
    return {(_fraction(r['phase']), _fraction(r['period'])) for r in affine['vertices']}


def _selected_point(value):
    return (_fraction(value['phase_native_frames']),
            _fraction(value['period_native_frames']))


def _objective(observed, point):
    phase, period = point
    return sum(((x - phase - i * period) ** 2
                for i, x in enumerate(observed)), Fraction())


def _assert_global_minimum(observed, affine, point):
    """Independent convex normal-cone certificate, not edge minimization code.

    For this strictly convex all-index quadratic, a feasible point is the
    unique global minimizer iff its directional derivative toward every hull
    vertex is nonnegative. We use ORIGINAL constraints and ALL vertices.
    """
    phase, period = point
    assert period > 0 and len(observed) >= 2
    intervals = [(_fraction(a), _fraction(b)) for a, b in affine['intervals_original']]
    assert len(intervals) == len(observed)
    assert all(lo <= phase + i * period <= hi for i, (lo, hi) in enumerate(intervals))
    residuals = [x - phase - i * period for i, x in enumerate(observed)]
    vertices = _vertices(affine)
    assert vertices == _independent_vertices(intervals)
    for vertex_phase, vertex_period in vertices:
        direction = sum((r * ((vertex_phase - phase) + i * (vertex_period - period))
                         for i, r in enumerate(residuals)), Fraction())
        assert direction <= 0
        assert _objective(observed, point) <= _objective(observed, (vertex_phase, vertex_period))
    return _objective(observed, point)


def _assert_optimizer_evidence(optimization, observed, affine, supplied):
    """Check retained complete evidence, without duplicating edge minimization."""
    assert [_selected_point(x) for x in optimization['supplied_vertices']] == supplied
    hull = [_selected_point(x) for x in optimization['canonical_hull']]
    assert len(hull) == len(set(hull)) and set(hull) == _vertices(affine)
    expected_edges = ([] if len(hull) == 1 else [(0, 1)] if len(hull) == 2 else
                      [(i, (i+1) % len(hull)) for i in range(len(hull))])
    edges = optimization['edge_candidates']
    assert [(r['start_index'], r['end_index']) for r in edges] == expected_edges
    for row in edges:
        start, end = hull[row['start_index']], hull[row['end_index']]
        t = _fraction(row['t'])
        assert 0 <= t <= 1
        point = tuple(a+t*(b-a) for a, b in zip(start, end))
        assert _selected_point(row['point']) == point
        assert _fraction(row['objective']) == _objective(observed, point)
        coefficients = row['quadratic_coefficients']
        a, b, c = (_fraction(coefficients[key]) for key in ('a', 'b', 'c'))
        assert a > 0
        # Three values identify a quadratic independently of its moment expansion.
        for u in (Fraction(0), Fraction(1, 2), Fraction(1)):
            position = tuple(x+u*(y-x) for x, y in zip(start, end))
            assert a*u*u+2*b*u+c == _objective(observed, position)
    assert optimization['hull_provenance_authenticated_by_optimizer'] is False


def _assert_selected(model, report):
    observed = _coordinates(report)
    selected = _selected_point(model['selected_fit'])
    phase, period = selected
    fitted = [_fraction(x) for x in model['selected_fitted_native_positions']]
    assert fitted == [phase + i * period for i in range(len(observed))]
    assert [_fraction(x) for x in model['selected_residuals']] == [x - y for x, y in zip(observed, fitted)]
    assert model['selected_projected_native_positions'] == [round(x) for x in fitted]
    assert [_fraction(x) for x in model['selected_projection_residuals']] == [
        Fraction(integer) - value
        for integer, value in zip(model['selected_projected_native_positions'], fitted)]
    assert _fraction(model['selected_fit']['model_bpm']) == Fraction(60 * 44100) / period
    assert all(v is True for v in model['selected_compatibility'].values())
    objective = _assert_global_minimum(observed, model['affine_result'], selected)
    optimization = model['optimization']
    assert optimization['status'] == 'unique_minimum'
    assert _fraction(optimization['minimum_objective']) == objective
    assert _selected_point(optimization['selected']) == selected
    assert [_selected_point(x) for x in optimization['minimizers']] == [selected]
    supplied = [(_fraction(r['phase']), _fraction(r['period']))
                for r in model['affine_result']['vertices']]
    _assert_optimizer_evidence(optimization, observed, model['affine_result'], supplied)
    return selected, objective


def _direct_optimization(subject, observed, intervals):
    """Exact degeneracy controls exercise genuine frozen solver and optimizer.

    These scalar intervals are constructed mathematical input, not source
    observations or a backdoor into the full report admission function.
    """
    observed = [Fraction(x) for x in observed]
    intervals = [(Fraction(a), Fraction(b)) for a, b in intervals]
    affine = subject._SOLVE(intervals)
    assert affine['status'] == 'feasible'
    original = _encoded(affine)
    vertices = [(_fraction(r['phase']), _fraction(r['period'])) for r in affine['vertices']]
    optimization = subject.minimize_complete_polygon(observed, vertices)
    assert _encoded(affine) == original
    assert optimization['status'] == 'unique_minimum'
    selected = _selected_point(optimization['selected'])
    objective = _assert_global_minimum(observed, affine, selected)
    assert _fraction(optimization['minimum_objective']) == objective
    assert [_selected_point(x) for x in optimization['minimizers']] == [selected]
    _assert_optimizer_evidence(optimization, observed, affine, vertices)
    return affine, optimization, selected, objective


def test_C1_interior_fit_preserves_unconstrained_result_and_every_original_index(subject):
    cases = [[1.0, 1.65, 2.3, 2.95, 3.6],
             [round(k * 512 / 22050, 6) for k in (8, 37, 65, 94, 123, 151, 180, 209, 237)]]
    for times in cases:
        report, source = _case(times)
        original = _encoded([report, source])
        model = subject.fit_report_grid(report, source)
        assert model['schema'] == 'constrained-coherent-reported-grid-model-v1'
        assert model['status'] == 'compatible_constrained_estimated_constant_grid'
        phase, period, residuals = _assert_ls(model, report)
        selected, objective = _assert_selected(model, report)
        assert selected == (phase, period)
        assert model['selected_fit'] == model['ls']
        assert model['selected_residuals'] == model['residuals']
        assert all(abs(x) <= 512 for x in residuals)
        assert objective == sum((x*x for x in residuals), Fraction())
        assert _encoded([report, source]) == original
    report, source = _case(cases[0])
    model = subject.fit_report_grid(report, source)
    assert _selected_point(model['selected_fit']) == (Fraction(44100), Fraction(28665))


def test_C2_exact_translation_and_rational_scaling_preserve_model_equivariance(subject):
    cases = [([1.0, 1.5, 2.0, 2.5, 3.0], Fraction(44100), Fraction(22050)),
             ([3.0, 3.5, 4.0, 4.5, 5.0], Fraction(132300), Fraction(22050)),
             ([1.5, 2.25, 3.0, 3.75, 4.5], Fraction(66150), Fraction(33075))]
    for times, expected_phase, expected_period in cases:
        report, source = _case(times)
        model = subject.fit_report_grid(report, source)
        assert model['status'] == 'compatible_constrained_estimated_constant_grid'
        selected, objective = _assert_selected(model, report)
        assert selected == (expected_phase, expected_period)
        assert objective == 0 and model['clock_activation'] is False


def test_C3_outside_unconstrained_fit_selects_exact_edge_minimum_without_cell_widening(subject):
    report, source = _case([1.0, 2.0, 3.0, 4.03125])
    original = _encoded([report, source])
    model = subject.fit_report_grid(report, source)
    assert model['status'] == 'compatible_constrained_estimated_constant_grid'
    old_phase, old_period, old_residuals = _assert_ls(model, report)
    delta = Fraction(11025, 8)
    assert (old_phase, old_period) == (44100-delta/5, 44100+3*delta/10)
    assert max(map(abs, old_residuals)) == Fraction(2205, 4) > 512
    assert model['compatibility']['ls_inside_every_original_cell'] is False
    selected, objective = _assert_selected(model, report)
    expected = (44100+(512-delta)/3, 44100+(delta+1024)/6)
    assert selected == expected and selected != (old_phase, old_period)
    assert selected[0]+2*selected[1] == 3*44100+512
    assert objective > _objective(_coordinates(report), (old_phase, old_period))
    assert model['affine_result']['selected_witness'] is None
    assert model['representation_half_width_native_frames'] == 512
    assert _encoded([report, source]) == original


def test_C4_quadratic_minimum_at_polygon_vertex_uses_all_constraints(subject):
    affine, optimization, selected, objective = _direct_optimization(
        subject, [0, 10, 20], [(1, 2), (12, 14), (23, 26)])
    assert affine['dimension'] == 2
    assert selected == (Fraction(1), Fraction(11)) and objective == 14
    assert selected in _vertices(affine)
    assert len(_vertices(affine)) >= 3


def test_C5_point_polygon_retains_sole_hypothesis_without_dividing_zero_edge(subject):
    affine, optimization, selected, objective = _direct_optimization(
        subject, [1, 4, 8], [(2, 2), (5, 5), (8, 8)])
    assert affine['dimension'] == 0
    assert _vertices(affine) == {(Fraction(2), Fraction(3))}
    assert selected == (Fraction(2), Fraction(3)) and objective == 2
    assert affine['selected_witness'] is None and affine['clock_activation'] is False


def test_C6_segment_polygon_earns_interior_rational_minimum_not_endpoint_choice(subject):
    affine, optimization, selected, objective = _direct_optimization(
        subject, [3, 4, 8], [(2, 2), (4, 6), (7, 10)])
    assert affine['dimension'] == 1
    assert _vertices(affine) == {(Fraction(2), Fraction(5, 2)), (Fraction(2), Fraction(4))}
    assert selected == (Fraction(2), Fraction(14, 5)) and objective == Fraction(9, 5)
    assert selected not in _vertices(affine)
    assert all(objective < _objective([Fraction(3), Fraction(4), Fraction(8)], v)
               for v in _vertices(affine))


def test_C7_empty_overlapping_and_unavailable_inputs_never_gain_a_selected_model(subject):
    report, source = _case([1.0, 2.0, 3.0, 4.1])
    model = subject.fit_report_grid(report, source)
    intervals = [(x-512, x+512) for x in _coordinates(report)]
    assert not _independent_vertices(intervals)
    assert model['status'] == 'unsupported' and model['affine_result']['status'] == 'infeasible'
    assert model['selected_fit'] is None and len(model['original_native_positions']) == 4
    report, source = _case([1.0, 1.01, 1.02])
    model = subject.fit_report_grid(report, source)
    assert model['status'] == 'unsupported' and model['affine_result']['status'] == 'unsupported'
    assert model['selected_fit'] is None and len(model['cells_original']) == 3
    report, source = _case([])
    report['analysis']['rhythm'].update(status='unavailable', bpm=None)
    model = subject.fit_report_grid(report, source)
    assert model['status'] == 'unsupported' and model['selected_fit'] is None
    assert model['clock_activation'] is False


def test_C8_malformed_nonfinite_order_and_source_geometry_are_not_repaired(subject):
    for times in ([1.0, True, 3.0], [1.0, float('nan'), 3.0],
                  [1.0, float('inf'), 3.0], [1.0, 1.0, 2.0],
                  [1.0, 3.0, 2.0], [1.0, '2.0', 3.0]):
        report, source = _case(times)
        with pytest.raises(ValueError):
            subject.fit_report_grid(report, source)
    report, source = _case([1.0, 2.0, 3.0])
    for value in (True, float('nan'), float('inf')):
        damaged = deepcopy(report)
        damaged['analysis']['rhythm']['bpm'] = value
        with pytest.raises(ValueError):
            subject.fit_report_grid(damaged, source)
    for key, value in (('frames', True), ('sample_rate_hz', True), ('bytes', -1)):
        damaged = deepcopy(source)
        damaged[key] = value
        with pytest.raises(ValueError):
            subject.fit_report_grid(report, damaged)
    for invalid in ([True, 2, 3], [1.0, 2, 3]):
        with pytest.raises(ValueError):
            subject.minimize_complete_polygon(invalid, [(Fraction(0), Fraction(1))])


def test_C9_source_domain_clipping_is_part_of_optimization_not_posthoc_projection(subject):
    report, source = _case([1.0, 2.0, 3.0], frames=88200)
    with pytest.raises(ValueError):
        subject.fit_report_grid(report, source)
    delta = Fraction(11025, 16)
    for times, edge in (([0.0, 1.0, 2.0, 3.015625], 'first'),
                        ([6.984375, 8.0, 9.0, 10.0], 'last')):
        report, source = _case(times)
        model = subject.fit_report_grid(report, source)
        assert model['status'] == 'compatible_constrained_estimated_constant_grid'
        _assert_ls(model, report)
        assert model['compatibility']['ls_inside_every_original_cell'] is True
        assert model['compatibility']['ls_inside_source_domain'] is False
        selected, objective = _assert_selected(model, report)
        if edge == 'first':
            assert _fraction(model['cells_original'][0][0]) == -512
            assert _fraction(model['cells_source_domain'][0][0]) == 0
            assert _fraction(model['fitted_native_positions'][0]) < 0
            assert selected == (Fraction(0), 44100+3*delta/14)
            assert model['selected_projected_native_positions'][0] == 0
        else:
            assert _fraction(model['cells_original'][-1][1]) == source['frames']+512
            assert _fraction(model['cells_source_domain'][-1][1]) == source['frames']
            assert _fraction(model['fitted_native_positions'][-1]) > source['frames']
            assert selected == (7*44100-9*delta/14, 44100+3*delta/14)
            assert model['selected_projected_native_positions'][-1] == source['frames']
        assert model['clock_activation'] is False


def test_C10_entire_polygon_and_uncalibrated_unknowns_survive_selected_fit(subject):
    report, source = _case([1.0, 2.0, 3.0])
    model = subject.fit_report_grid(report, source)
    assert model['status'] == 'compatible_constrained_estimated_constant_grid'
    intervals = [(x-512, x+512) for x in _coordinates(report)]
    affine = model['affine_result']
    assert _vertices(affine) == _independent_vertices(intervals)
    assert _vertices(affine) == {(Fraction(44100-512), Fraction(44100)),
                                (Fraction(44100-512), Fraction(44100+512)),
                                (Fraction(44100+512), Fraction(44100)),
                                (Fraction(44100+512), Fraction(44100-512))}
    assert affine['dimension'] == 2 and affine['selected_witness'] is None
    assert affine['event_indices_original'] == [0, 1, 2]
    assert affine['intervals_original'] == model['cells_source_domain']
    assert affine['intervals_are_calibrated_beat_bounds'] is False
    assert affine['beat_truth'] == affine['metrical_unit'] == 'unknown'
    assert affine['clock_activation'] is False and model['clock_activation'] is False
    assert model['intervals_are_calibrated_beat_bounds'] is False
    assert model['beat_truth'] == model['metrical_unit'] == model['acoustic_phase_bias'] == 'unknown'
    assert model['representation_half_width_native_frames'] == 512
    assert model['source_identity'] == {k: source[k] for k in
        ('bytes', 'sha256', 'frames', 'sample_rate_hz', 'channels', 'subtype')}
    _assert_selected(model, report)


def test_C11_complete_association_rejects_resealed_selected_or_input_tampering(subject):
    report, source = _case([1.0, 1.5, 2.0, 2.5])
    model = subject.fit_report_grid(report, source)
    moved_report, moved_source = deepcopy(report), deepcopy(source)
    moved_report['source']['path'] = moved_source['path'] = '/TEST/new-process/original.wav'
    assert subject.fit_report_grid(moved_report, moved_source) == model
    verified = subject.validate_model_association(model, moved_report, moved_source)
    assert verified == model and verified is not model
    verified['selected_fit']['phase_native_frames'][0] += 1
    assert verified != model
    for key in ('ls', 'selected_fit', 'selected_residuals', 'rhythm_input', 'optimization'):
        altered = deepcopy(model)
        if key in ('ls', 'selected_fit'):
            altered[key]['period_native_frames'][0] += 1
        elif key == 'selected_residuals':
            altered[key][0][0] += 1
        elif key == 'optimization':
            altered[key]['minimum_objective'][0] += 1
        else:
            altered[key]['bpm'] = 91.0
            altered['rhythm_input_sha256'] = _digest(altered[key])
        altered['model_sha256'] = _digest({k: v for k, v in altered.items() if k != 'model_sha256'})
        with pytest.raises(ValueError):
            subject.validate_model_association(altered, report, source)
    changed_report = deepcopy(report)
    changed_report['analysis']['rhythm']['beats_seconds'][1] += 0.01
    different_valid_model = subject.fit_report_grid(changed_report, source)
    assert different_valid_model['status'] == 'compatible_constrained_estimated_constant_grid'
    with pytest.raises(ValueError):
        subject.validate_model_association(different_valid_model, report, source)
    with pytest.raises(ValueError):
        subject.validate_model_association(model, changed_report, source)
    changed_source = deepcopy(source)
    changed_source['sha256'] = 'b'*64
    with pytest.raises(ValueError):
        subject.validate_model_association(model, report, changed_source)


def test_C12_full_hull_traversal_and_redundant_interior_points_do_not_select_a_different_minimum(subject):
    observed = [Fraction(0), Fraction(10), Fraction(20)]
    intervals = [(Fraction(1), Fraction(2)), (Fraction(12), Fraction(14)), (Fraction(23), Fraction(26))]
    affine = subject._SOLVE(intervals)
    assert affine['status'] == 'feasible'
    vertices = [(_fraction(r['phase']), _fraction(r['period'])) for r in affine['vertices']]
    centroid = tuple(sum((v[k] for v in vertices), Fraction())/len(vertices) for k in (0, 1))
    variants = [vertices, vertices[1:]+vertices[:1], list(reversed(vertices)), vertices+[centroid, vertices[0]]]
    original = _encoded(affine)
    for points in variants:
        snapshot = tuple(points)
        value = subject.minimize_complete_polygon(observed, points)
        assert tuple(points) == snapshot
        assert value['status'] == 'unique_minimum'
        selected = _selected_point(value['selected'])
        assert selected == (Fraction(1), Fraction(11))
        assert _fraction(value['minimum_objective']) == _assert_global_minimum(observed, affine, selected)
        assert [_selected_point(x) for x in value['minimizers']] == [selected]
        _assert_optimizer_evidence(value, observed, affine, points)
    assert _encoded(affine) == original
