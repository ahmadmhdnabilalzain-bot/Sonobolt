"""Pure TEST records/tokens; no real ART labels, media, model or inference."""
import importlib.util
import hashlib
import json
import os
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
import pytest


@pytest.fixture(autouse=True)
def source_epoch():
    here = Path(__file__).resolve().parent
    root = next(p for p in here.parents if (p / 'src/djai/__init__.py').is_file())
    origin_raw = (here / 'SOURCE-ORIGIN.json').read_bytes()
    origin = json.loads(origin_raw)
    assert sorted(p.relative_to(root).as_posix() for p in (root / 'src/djai').rglob('*.py')) == origin['source_members']
    stamps = {}
    def verify():
        assert (here / 'SOURCE-ORIGIN.json').read_bytes() == origin_raw
        assert sorted(p.relative_to(root).as_posix() for p in (root / 'src/djai').rglob('*.py')) == origin['source_members']
        for name, pin in origin['files'].items():
            path = root / name; before = path.lstat()
            assert not path.is_symlink() and before.st_nlink == 1 and path.resolve() == path
            with path.open('rb') as stream:
                fd = os.fstat(stream.fileno()); raw = stream.read()
            after = path.lstat()
            stamp = (before.st_dev, before.st_ino, before.st_mode, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            assert (fd.st_dev, fd.st_ino, fd.st_mode) == stamp[:3]
            assert (after.st_dev, after.st_ino, after.st_mode, after.st_size, after.st_mtime_ns, after.st_ctime_ns) == stamp
            assert (len(raw), hashlib.sha256(raw).hexdigest()) == (pin['bytes'], pin['sha256'])
            assert stamps.setdefault(name, stamp) == stamp
    verify()
    try:
        yield
    finally:
        verify()


@pytest.fixture
def core():
    path = Path(__file__).with_name('assessment_core.py')
    spec = importlib.util.spec_from_file_location('_artbeat_core_controls', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def records(core):
    capacities, predictions, selected = [], [], []
    for identity in core.IDS:
        source = {'path': '/workspaces/djai-engine/.runtime/TEST/' + identity + '.wav',
                  'bytes': 100, 'sha256': 'a' * 64}
        clock = {'frames': 1000, 'sample_rate_hz': 100, 'channels': 2}
        ref = {'path': '/workspaces/djai-engine/.runtime/TEST/' + identity + '.json',
               'bytes': 100, 'sha256': 'b' * 64}
        capacities.append({'id': identity, 'status': 'capacity_complete',
                           'source_reference': source, 'native_clock': clock})
        selected.append({'id': identity, 'original_audio_member':
                         {'bytes': source['bytes'], 'sha256': source['sha256']}})
        predictions.append({'id': identity, 'status': 'prediction_complete',
                            'source_reference': source, 'native_clock': clock,
                            'configuration': deepcopy(core.CONFIGURATION),
                            'model_reference': {'bytes': 81058141, 'sha256': '8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331'},
                            'provider_qualification': 'unknown', 'new_forward_passes': 1,
                            'beats_seconds': [1.0, 2.0], 'logits_reference': ref,
                            'prediction_reference': ref})
    return capacities, predictions, selected


def test_exact_decimal_bom_and_capacity_without_retiming(core):
    clock = {'frames': 1000, 'sample_rate_hz': 100, 'channels': 2}
    assert core.parse_reference(b'\xef\xbb\xbf0\r\n1.25e0\r\n10\r\n', clock) == (Fraction(0), Fraction(5, 4), Fraction(10))
    assert core.exact_seconds('1e-512') == Fraction(1, 10**512)


def test_huge_exponents_are_refused_before_fraction_expansion(core):
    for token in ('1e513', '1e-513', '1e99999999999999999999999999999999'):
        with pytest.raises(core.UnsupportedReference, match='exponent'):
            core.exact_seconds(token)


def test_duplicates_reversal_and_blank_rows_are_not_repaired(core):
    clock = {'frames': 1000, 'sample_rate_hz': 100, 'channels': 2}
    for raw in (b'1\n1\n', b'2\n1\n', b'1\n\n2', b'1\n\n', b'1\v2'):
        with pytest.raises(core.UnsupportedReference):
            core.parse_reference(raw, clock)


def test_nonfinite_headers_columns_whitespace_and_outside_capacity_refuse(core):
    clock = {'frames': 1000, 'sample_rate_hz': 100, 'channels': 2}
    for raw in (b'NaN', b'Infinity', b'time', b'1,2', b' 1', b'-1', b'10.0001'):
        with pytest.raises(core.UnsupportedReference):
            core.parse_reference(raw, clock)


def test_representation_and_row_byte_bounds_are_finite(core):
    clock = {'frames': 1000, 'sample_rate_hz': 100, 'channels': 2}
    for raw in (b'1' * 65, b'1\n' * 10001, b'1' * 65537):
        with pytest.raises(core.UnsupportedReference):
            core.parse_reference(raw, clock)
    with pytest.raises(ValueError):
        core.capacity_duration({'frames': True, 'sample_rate_hz': 100, 'channels': 2})


def test_all_eight_complete_before_first_reference_callback(core):
    capacity, prediction, selected = records(core)
    opened = []
    def reference_gate(cases):
        core.validate_all_eight(capacity, cases, selected)
        opened.append('first_csv')
    with pytest.raises(ValueError, match='eight'):
        reference_gate(prediction[:-1])
    assert opened == []
    reference_gate(prediction)
    assert opened == ['first_csv']


def test_source_config_and_failed_outcomes_cannot_be_rebased(core):
    capacity, prediction, selected = records(core)
    for role, replacement in [('status', 'failed'), ('new_forward_passes', 2),
                              ('provider_qualification', 'accepted'), ('source_reference', {})]:
        changed = deepcopy(prediction); changed[3][role] = replacement
        with pytest.raises(ValueError):
            core.validate_all_eight(capacity, changed, selected)
    changed = deepcopy(prediction); changed[7]['configuration']['model'] = 'small0'
    with pytest.raises(ValueError):
        core.validate_all_eight(capacity, changed, selected)


def test_empty_prediction_remains_visible_and_matching_is_fixed_one_to_one(core):
    capacity, prediction, selected = records(core)
    prediction[0]['beats_seconds'] = []
    assert core.validate_all_eight(capacity, prediction, selected)
    result = core.match_timestamp_agreement((Fraction(1), Fraction(2)), ())
    assert result['reference_count'] == 2 and result['f1'] == 0
    result = core.match_timestamp_agreement((Fraction(1), Fraction(2)), (Fraction(107, 100), Fraction(208, 100)))
    assert result['true_positive'] == 1
    assert result['target'] == 'publisher_timestamp_agreement'
