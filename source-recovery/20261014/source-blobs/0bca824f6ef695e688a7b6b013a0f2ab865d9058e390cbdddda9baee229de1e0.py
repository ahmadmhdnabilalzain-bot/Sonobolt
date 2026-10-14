"""Eight pure metadata controls; no acoustic or public-clock acceptance.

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


def test_C1_exact_and_quantized_grids_satisfy_independent_normal_equations(subject):
    cases = [[1.0, 1.65, 2.3, 2.95, 3.6],
             [round(k * 512 / 22050, 6) for k in (8, 37, 65, 94, 123, 151, 180, 209, 237)]]
    for times in cases:
        report, source = _case(times)
        original = _encoded([report, source])
        model = subject.fit_report_grid(report, source)
        assert model['status'] == 'compatible_estimated_constant_grid'
        phase, period, residuals = _assert_ls(model, report)
        assert all(abs(x) <= 512 for x in residuals)
        assert model['projected_native_positions'] == [round(_fraction(x))
                                                       for x in model['fitted_native_positions']]
        assert [_fraction(x) for x in model['projection_residuals']] == [
            Fraction(integer) - _fraction(exact)
            for integer, exact in zip(model['projected_native_positions'], model['fitted_native_positions'])]
        assert _encoded([report, source]) == original
    exact_report, exact_source = _case(cases[0])
    phase, period, residuals = _assert_ls(subject.fit_report_grid(exact_report, exact_source), exact_report)
    assert (phase, period) == (Fraction(44100), Fraction(28665))
    assert residuals == [0] * 5


def test_C2_translation_and_rational_scaling_preserve_fit_not_acoustic_certainty(subject):
    cases = [([1.0, 1.5, 2.0, 2.5, 3.0], Fraction(44100), Fraction(22050)),
             ([3.0, 3.5, 4.0, 4.5, 5.0], Fraction(132300), Fraction(22050)),
             ([1.5, 2.25, 3.0, 3.75, 4.5], Fraction(66150), Fraction(33075))]
    for times, expected_phase, expected_period in cases:
        report, source = _case(times)
        model = subject.fit_report_grid(report, source)
        assert model['status'] == 'compatible_estimated_constant_grid'
        phase, period, residuals = _assert_ls(model, report)
        assert (phase, period) == (expected_phase, expected_period)
        assert residuals == [0] * len(times)
        assert model['clock_activation'] is False


def test_C3_feasible_polygon_does_not_authorize_an_outside_LS_point(subject):
    report, source = _case([1.0, 2.0, 3.0, 4.03125])
    model = subject.fit_report_grid(report, source)
    assert model['status'] == 'unsupported' and model['reason']
    phase, period, residuals = _assert_ls(model, report)
    delta = Fraction(11025, 8)
    assert (phase, period) == (44100 - delta / 5, 44100 + 3 * delta / 10)
    assert max(map(abs, residuals)) == Fraction(2205, 4) > 512
    observed = _coordinates(report)
    witness = (44100 - delta / 3, 44100 + delta / 3)
    assert all(abs(x - (witness[0] + i * witness[1])) <= 512 for i, x in enumerate(observed))
    assert model['affine_result']['status'] == 'feasible'
    assert model['affine_result']['selected_witness'] is None
    assert model['clock_activation'] is False


def test_C4_empty_overlapping_and_unavailable_inputs_remain_distinct_refusals(subject):
    report, source = _case([1.0, 2.0, 3.0, 4.1])
    model = subject.fit_report_grid(report, source)
    intervals = [(x - 512, x + 512) for x in _coordinates(report)]
    assert not _independent_vertices(intervals)
    assert model['status'] == 'unsupported' and model['affine_result']['status'] == 'infeasible'
    assert len(model['original_native_positions']) == 4
    report, source = _case([1.0, 1.01, 1.02])
    model = subject.fit_report_grid(report, source)
    assert model['status'] == 'unsupported' and model['affine_result']['status'] == 'unsupported'
    assert len(model['cells_original']) == 3
    report, source = _case([])
    report['analysis']['rhythm'].update(status='unavailable', bpm=None)
    model = subject.fit_report_grid(report, source)
    assert model['status'] == 'unsupported' and model['clock_activation'] is False


def test_C5_malformed_types_nonfinite_and_order_are_not_repaired(subject):
    for times in ([1.0, True, 3.0], [1.0, float('nan'), 3.0],
                  [1.0, float('inf'), 3.0], [1.0, 1.0, 2.0],
                  [1.0, 3.0, 2.0], [1.0, '2.0', 3.0]):
        report, source = _case(times)
        with pytest.raises(ValueError):
            subject.fit_report_grid(report, source)
    report, source = _case([1.0, 2.0, 3.0])
    for value in (True, float('nan'), float('inf')):
        damaged_report = deepcopy(report)
        damaged_report['analysis']['rhythm']['bpm'] = value
        with pytest.raises(ValueError):
            subject.fit_report_grid(damaged_report, source)
    for key, value in (('frames', True), ('sample_rate_hz', True), ('bytes', -1)):
        damaged = deepcopy(source)
        damaged[key] = value
        with pytest.raises(ValueError):
            subject.fit_report_grid(report, damaged)


def test_C6_source_capacity_and_clipping_remain_original_constraints(subject):
    report, source = _case([1.0, 2.0, 3.0], frames=88200)
    with pytest.raises(ValueError):
        subject.fit_report_grid(report, source)
    # Valid observed positions can yield an LS witness outside source capacity
    # even when the complete clipped polygon is feasible. Do not project it in.
    for times, edge in (([0.0, 1.0, 2.0, 3.015625], 'first'),
                        ([6.984375, 8.0, 9.0, 10.0], 'last')):
        report, source = _case(times)
        model = subject.fit_report_grid(report, source)
        assert model['status'] == 'unsupported'
        assert model['affine_result']['status'] == 'feasible'
        assert model['compatibility']['ls_inside_every_original_cell'] is True
        assert model['compatibility']['ls_inside_source_domain'] is False
        _assert_ls(model, report)
        intervals = [(_fraction(a), _fraction(b)) for a, b in model['cells_source_domain']]
        assert _vertices(model['affine_result']) == _independent_vertices(intervals)
        if edge == 'first':
            assert _fraction(model['cells_original'][0][0]) == -512
            assert _fraction(model['cells_source_domain'][0][0]) == 0
            assert _fraction(model['fitted_native_positions'][0]) < 0
        else:
            assert _fraction(model['cells_original'][-1][1]) == source['frames'] + 512
            assert _fraction(model['cells_source_domain'][-1][1]) == source['frames']
            assert _fraction(model['fitted_native_positions'][-1]) > source['frames']
        assert model['clock_activation'] is False


def test_C7_full_polygon_vertices_and_unknown_semantics_are_retained(subject):
    report, source = _case([1.0, 2.0, 3.0])
    model = subject.fit_report_grid(report, source)
    assert model['status'] == 'compatible_estimated_constant_grid'
    intervals = [(x - 512, x + 512) for x in _coordinates(report)]
    affine = model['affine_result']
    actual = _vertices(affine)
    assert actual == _independent_vertices(intervals)
    assert actual == {(Fraction(44100 - 512), Fraction(44100)),
                      (Fraction(44100 - 512), Fraction(44100 + 512)),
                      (Fraction(44100 + 512), Fraction(44100)),
                      (Fraction(44100 + 512), Fraction(44100 - 512))}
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


def test_C8_association_rejects_resealed_tampering_and_preserves_path_relocation(subject):
    report, source = _case([1.0, 1.5, 2.0, 2.5])
    model = subject.fit_report_grid(report, source)
    moved_report, moved_source = deepcopy(report), deepcopy(source)
    moved_report['source']['path'] = moved_source['path'] = '/TEST/new-process/original.wav'
    assert subject.fit_report_grid(moved_report, moved_source) == model
    verified = subject.validate_model_association(model, moved_report, moved_source)
    assert verified == model and verified is not model
    verified['ls']['phase_native_frames'][0] += 1
    assert verified != model
    for key in ('ls', 'rhythm_input'):
        altered = deepcopy(model)
        if key == 'ls':
            altered['ls']['period_native_frames'][0] += 1
        else:
            altered['rhythm_input']['bpm'] = 91.0
            altered['rhythm_input_sha256'] = _digest(altered['rhythm_input'])
        altered['model_sha256'] = _digest({k: v for k, v in altered.items() if k != 'model_sha256'})
        with pytest.raises(ValueError):
            subject.validate_model_association(altered, report, source)
    changed_report = deepcopy(report)
    changed_report['analysis']['rhythm']['beats_seconds'][1] += 0.01
    different_valid_model = subject.fit_report_grid(changed_report, source)
    assert different_valid_model['status'] == 'compatible_estimated_constant_grid'
    with pytest.raises(ValueError):
        subject.validate_model_association(different_valid_model, report, source)
    with pytest.raises(ValueError):
        subject.validate_model_association(model, changed_report, source)
    changed_source = deepcopy(source)
    changed_source['sha256'] = 'b' * 64
    with pytest.raises(ValueError):
        subject.validate_model_association(model, report, changed_source)
