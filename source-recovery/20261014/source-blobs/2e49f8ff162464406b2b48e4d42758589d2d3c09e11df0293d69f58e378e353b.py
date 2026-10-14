"""All-index coherent models of reported pulses; no acoustic calibration.

Half-hop cells describe a representation hypothesis. They are not measured
beat-error intervals. A deterministic least-squares experiment is retained
only when it belongs to the complete constant-period feasible set.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
from types import ModuleType

RATE = 44100
HALF_HOP = 512
MAX_PULSES = 24000
SCHEMA = 'coherent-reported-grid-model-v1'
SOLVER_BYTES = 6311
SOLVER_SHA256 = 'fb309ea79f1a88e7e11411d3642b4b68996b17d22292d91e33a9ad256281dc6e'
SOLVER_NAMESPACE = '_coherent_grid_frozen_affine_v1'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def _digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def _parents(path):
    rows = []
    for parent in reversed(path.parents):
        item = parent.lstat()
        if (not stat.S_ISDIR(item.st_mode) or parent.is_symlink() or parent.resolve() != parent
                or getattr(item, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0)):
            raise ValueError('Frozen solver ancestry is not a direct directory.')
        rows.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return tuple(rows)


def _stamp(path):
    item = path.lstat()
    if (not stat.S_ISREG(item.st_mode) or item.st_nlink != 1 or path.is_symlink() or path.resolve() != path
            or getattr(item, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0)):
        raise ValueError('Frozen solver is not an original single-link file.')
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns, _parents(path))


def _load_solver():
    root = next((p for p in Path(__file__).resolve().parents
                 if (p / 'src/djai/__init__.py').is_file()), None)
    if root is None:
        raise ValueError('Frozen affine solver repository is unavailable.')
    path = root / 'development/coherent-pulse-feasibility-candidate/affine_pulse.py'
    before = _stamp(path)
    with path.open('rb') as stream:
        descriptor = os.fstat(stream.fileno())
        # Path ctime is retained, but Windows descriptor ctime is not portable.
        if (descriptor.st_dev, descriptor.st_ino, descriptor.st_mode,
                descriptor.st_nlink, descriptor.st_size, descriptor.st_mtime_ns) != before[:6]:
            raise ValueError('Frozen solver descriptor changed.')
        raw = stream.read(SOLVER_BYTES + 1)
        after = os.fstat(stream.fileno())
        if (after.st_dev, after.st_ino, after.st_mode, after.st_nlink,
                after.st_size, after.st_mtime_ns) != before[:6]:
            raise ValueError('Frozen solver changed during its original read.')
    if (len(raw) != SOLVER_BYTES or hashlib.sha256(raw).hexdigest() != SOLVER_SHA256
            or _stamp(path) != before):
        raise ValueError('Frozen affine solver bytes or physical authority changed.')
    if SOLVER_NAMESPACE in sys.modules:
        raise ValueError('Frozen affine solver namespace is already occupied.')
    module = ModuleType(SOLVER_NAMESPACE)
    module.__file__ = str(path)
    sys.modules[SOLVER_NAMESPACE] = module
    try:
        exec(compile(raw, str(path), 'exec'), module.__dict__)
        if _stamp(path) != before or path.read_bytes() != raw:
            raise ValueError('Frozen solver changed during module creation.')
        return module
    except BaseException:
        if sys.modules.get(SOLVER_NAMESPACE) is module:
            del sys.modules[SOLVER_NAMESPACE]
        raise


_SOLVER = _load_solver()
_SOLVE = _SOLVER.solve_affine_pulses


def _pair(value):
    return [value.numerator, value.denominator]


def rational(value):
    if (not isinstance(value, list) or len(value) != 2
            or any(type(v) is not int for v in value) or value[1] <= 0):
        raise ValueError('A canonical rational pair is required.')
    result = Fraction(*value)
    if _pair(result) != value:
        raise ValueError('A reduced rational pair is required.')
    return result


def _finite(value, label):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(label + ' must be a finite number, not bool.')
    return Fraction(str(value))


def _source_identity(source):
    keys = ('bytes', 'sha256', 'frames', 'sample_rate_hz', 'channels', 'subtype')
    if not isinstance(source, dict) or any(k not in source for k in keys):
        raise ValueError('Complete original native source identity is required.')
    identity = {k: deepcopy(source[k]) for k in keys}
    if (type(identity['bytes']) is not int or identity['bytes'] <= 0
            or type(identity['frames']) is not int or not 2 <= identity['frames'] <= 1200 * RATE
            or type(identity['sample_rate_hz']) is not int or identity['sample_rate_hz'] != RATE
            or type(identity['channels']) is not int or identity['channels'] != 2
            or identity['subtype'] not in ('PCM_U8', 'PCM_16', 'PCM_24', 'PCM_32', 'FLOAT', 'DOUBLE')
            or not isinstance(identity['sha256'], str) or len(identity['sha256']) != 64
            or any(c not in '0123456789abcdef' for c in identity['sha256'])):
        raise ValueError('Original source identity is outside the native route.')
    return identity


def fit_report_grid(report, source_reference):
    """Return an exact, sealed experimental model without changing a report.

    Every original index constrains both the LS witness and the complete
    polygon. Refusal retains fitted values and the polygon where available.
    Source paths are deliberately absent from identity: separately admitted
    same-byte regeneration must still reproduce every numeric model field.
    """
    original = encoded([report, source_reference])
    source = _source_identity(source_reference)
    if not isinstance(report, dict) or report.get('source', {}).get('sha256') != source['sha256']:
        raise ValueError('Report and original source identity differ.')
    if (report['source'].get('sample_rate_hz') != source['sample_rate_hz']
            or report['source'].get('channels') != source['channels']):
        raise ValueError('Report and original native source geometry differ.')
    duration = _finite(report['source']['duration_seconds'], 'Report duration')
    if abs(duration - Fraction(source['frames'], RATE)) > Fraction(1, RATE):
        raise ValueError('Report duration and native capacity differ.')
    rhythm = report.get('analysis', {}).get('rhythm')
    if not isinstance(rhythm, dict):
        rhythm = None
    result = {'schema': SCHEMA, 'status': 'unsupported', 'reason': None,
        'source_identity': source, 'rhythm_input': deepcopy(rhythm),
        'rhythm_input_sha256': _digest(rhythm),
        'original_indices': [], 'original_native_positions': [],
        'cells_original': [], 'cells_source_domain': [], 'ls': None,
        'residuals': [], 'fitted_native_positions': [],
        'projected_native_positions': [], 'projection_residuals': [],
        'affine_result': None,
        'compatibility': {'positive_period': False, 'ls_inside_every_original_cell': False,
            'ls_inside_source_domain': False, 'projected_order_and_capacity': False},
        'representation_half_width_native_frames': HALF_HOP,
        'intervals_are_calibrated_beat_bounds': False,
        'beat_truth': 'unknown', 'metrical_unit': 'unknown',
        'acoustic_phase_bias': 'unknown', 'clock_activation': False,
        'assumptions': ['complete_unchanged_reported_event_order',
            'experimental_constant_positive_period',
            'half_hop_cells_are_representation_hypotheses_not_acoustic_error_bounds'],
        'solver_source': {'bytes': SOLVER_BYTES, 'sha256': SOLVER_SHA256}}

    def finish(reason=None):
        result['reason'] = reason
        if reason is None:
            result['status'] = 'compatible_estimated_constant_grid'
        result['model_sha256'] = _digest(result)
        if encoded([report, source_reference]) != original:
            raise ValueError('Original report-grid inputs changed.')
        return result

    values = rhythm.get('beats_seconds') if rhythm else None
    if (rhythm is None or rhythm.get('status') != 'estimated'
            or rhythm.get('bpm') is None or not isinstance(values, list) or len(values) < 2):
        return finish('sufficient_original_estimated_grid_unavailable')
    if len(values) > MAX_PULSES or _finite(rhythm['bpm'], 'Display estimated BPM') <= 0:
        raise ValueError('Original reported grid exceeds its finite contract.')
    positions = [_finite(v, 'Reported pulse') * RATE for v in values]
    frames = source['frames']
    if (any(not 0 <= v <= frames for v in positions)
            or any(a >= b for a, b in zip(positions, positions[1:]))):
        raise ValueError('Original reported positions must be ordered within capacity.')
    cells = [(v - HALF_HOP, v + HALF_HOP) for v in positions]
    clipped = [(max(Fraction(0), lo), min(Fraction(frames), hi)) for lo, hi in cells]
    n = len(positions)
    mean_i = Fraction(n - 1, 2)
    mean_x = sum(positions, Fraction()) / n
    period = sum(((i - mean_i) * (x - mean_x) for i, x in enumerate(positions)), Fraction()) / sum(((i - mean_i) ** 2 for i in range(n)), Fraction())
    phase = mean_x - period * mean_i
    fitted = [phase + i * period for i in range(n)]
    projected = [round(x) for x in fitted]
    affine = _SOLVE(clipped)
    positive = period > 0
    inside = all(lo <= x <= hi for x, (lo, hi) in zip(fitted, cells))
    capacity = all(0 <= x <= frames for x in fitted)
    projected_valid = (all(0 <= x <= frames for x in projected)
                       and all(a < b for a, b in zip(projected, projected[1:])))
    result.update(original_indices=list(range(n)),
        original_native_positions=[_pair(x) for x in positions],
        cells_original=[[_pair(lo), _pair(hi)] for lo, hi in cells],
        cells_source_domain=[[_pair(lo), _pair(hi)] for lo, hi in clipped],
        ls={'phase_native_frames': _pair(phase), 'period_native_frames': _pair(period),
            'model_bpm': _pair(Fraction(60 * RATE, 1) / period) if positive else None},
        residuals=[_pair(x - f) for x, f in zip(positions, fitted)],
        fitted_native_positions=[_pair(x) for x in fitted],
        projected_native_positions=projected,
        projection_residuals=[_pair(p - f) for p, f in zip(projected, fitted)],
        affine_result=affine,
        compatibility={'positive_period': positive,
            'ls_inside_every_original_cell': inside, 'ls_inside_source_domain': capacity,
            'projected_order_and_capacity': projected_valid})
    if affine['status'] != 'feasible':
        return finish('complete_representation_polygon_' + affine['status'])
    if not positive or not inside or not capacity or not projected_valid:
        return finish('least_squares_witness_incompatible_with_original_cells_or_capacity')
    return finish()


def validate_model_association(model, report, source_reference):
    """Validate the original seal and every field against a fresh exact fit."""
    if not isinstance(model, dict) or model.get('schema') != SCHEMA:
        raise ValueError('An original coherent grid model is required.')
    body = {k: v for k, v in model.items() if k != 'model_sha256'}
    if _digest(body) != model.get('model_sha256'):
        raise ValueError('The original coherent model seal differs.')
    fresh = fit_report_grid(report, source_reference)
    if encoded(model) != encoded(fresh):
        raise ValueError('Prepublished model does not match the complete live report-grid fit.')
    return deepcopy(model)
