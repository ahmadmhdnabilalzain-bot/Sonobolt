"""Prospective software-only FT contracts; no weights, network or learned-quality claim."""
from contextlib import nullcontext
from fractions import Fraction
import gc
import hashlib
from pathlib import Path
from types import SimpleNamespace
import sys
import weakref

import numpy as np
import pytest

import ft_runner as FT


@pytest.mark.parametrize('target', range(4))
def test_selected_official_head_and_shared_affine_inverse(target):
    heads = np.stack([np.full((2, 19), n+.25, np.float32) for n in range(4)])
    before = heads.copy()
    result = FT.selected_restored(heads, target, 19, -.125, 2.)
    assert result.shape == (19, 2) and result.dtype == np.float32
    assert np.array_equal(result, np.full((19, 2), (target+.25)*2-.125, np.float32))
    assert np.array_equal(heads, before)


@pytest.mark.parametrize('fault', ['index', 'boolean', 'shape', 'dtype', 'nonfinite', 'scale'])
def test_invalid_head_or_restoration_refuses(fault):
    value = np.zeros((4, 2, 19), np.float32)
    index, scale = 0, 1.
    if fault == 'index': index = 4
    elif fault == 'boolean': index = True
    elif fault == 'shape': value = value[:, :, :-1]
    elif fault == 'dtype': value = value.astype(np.float64)
    elif fault == 'nonfinite': value[3, 1, 2] = np.inf
    elif fault == 'scale': scale = 0.
    with pytest.raises(ValueError, match='Four finite normalized heads'):
        FT.selected_restored(value, index, 19, 0., scale)


@pytest.mark.parametrize('fault', ['class', 'extra', 'args', 'kwargs', 'training', 'empty', 'quantized', 'nontensor'])
def test_safe_package_refuses_unreviewed_schemas_without_fallback(fault):
    klass, tensor = object(), object()
    package = {'klass': klass, 'args': [], 'kwargs': {}, 'state': {'weight': tensor}, 'training_args': {}, 'metrics': ()}
    if fault == 'class': package['klass'] = object()
    elif fault == 'extra': package['unknown'] = 'unreviewed'
    elif fault == 'args': package['args'] = {'not': 'positional'}
    elif fault == 'kwargs': package['kwargs'] = {1: 'not a string key'}
    elif fault == 'training': package['training_args'] = None
    elif fault == 'empty': package['state'] = {}
    elif fault == 'quantized': package['state']['__quantized'] = True
    elif fault == 'nontensor': package['state']['weight'] = 'not a tensor'
    with pytest.raises(ValueError, match='Unsupported'):
        FT.validate_package(package, klass, lambda v: v is tensor)


def test_exact_tensor_package_and_fraction_metadata_have_no_string_fallback():
    klass, tensor = object(), object()
    package = {'klass': klass, 'args': (['drums', 'bass', 'other', 'vocals'],),
               'kwargs': {'segment': Fraction(39, 5)}, 'state': {'weight': tensor}, 'training_args': {}, 'metrics': ()}
    args, kwargs, state = FT.validate_package(package, klass, lambda v: v is tensor)
    assert args == package['args'] and kwargs is package['kwargs'] and state is package['state']
    assert FT.json_metadata(kwargs) == {'segment': {'fraction_numerator': 39, 'fraction_denominator': 5}}
    for bad in (object(), np.float64(np.nan)):
        with pytest.raises(ValueError, match='Unknown/nonfinite'):
            FT.json_metadata(bad)
    # Exercise the SAME scalar validator called by the real load_target path.
    for segment in (Fraction(39, 5), 7.8):
        seconds, frames = FT.segment_geometry(segment)
        assert seconds == 7.8 and frames == 343980
        assert FT.json_metadata(segment) == ({'fraction_numerator': 39, 'fraction_denominator': 5}
                                            if isinstance(segment, Fraction) else 7.8)
    for segment in (Fraction(391, 50), Fraction(78000000000000001, 10000000000000000),
                    True, 0, float('nan'), float('inf')):
        with pytest.raises(ValueError, match='segment'):
            FT.segment_geometry(segment)


def test_checkpoint_requires_size_md5_and_official_sha8(tmp_path):
    path = tmp_path/'sample.th'
    path.write_bytes(b'explicit software byte fixture')
    body = path.read_bytes()
    expected = {'bytes': len(body), 'md5': hashlib.md5(body).hexdigest(),
                'sha256_prefix': hashlib.sha256(body).hexdigest()[:8]}
    assert FT.verify_checkpoint(path, expected) == hashlib.sha256(body).hexdigest()
    for field, wrong in [('bytes', len(body)+1), ('md5', '0'*32), ('sha256_prefix', '0'*8)]:
        with pytest.raises(ValueError, match='Official FT checkpoint'):
            FT.verify_checkpoint(path, {**expected, field: wrong})
    path.write_bytes(b'X'+body[1:])
    with pytest.raises(ValueError, match='MD5 or filename'):
        FT.verify_checkpoint(path, expected)


@pytest.mark.parametrize('fail_target', [None, 'bass'])
def test_real_ola_selected_head_order_release_and_original_deadline(monkeypatch, fail_target):
    # Software fake predictions exercise REAL unchanged production streaming OLA;
    # this does not exercise any learned weights or assert acoustic quality.
    from djai import htdemucs_worker as H
    class Tensor:
        def __init__(self, value): self.value = value
        def __getitem__(self, index): return Tensor(self.value[index])
        def unsqueeze(self, axis): return Tensor(np.expand_dims(self.value, axis))
        def cpu(self): return self
        def numpy(self): return self.value
    # A test-local tensor API seam; source controls need no Torch installation.
    # Actual FT and tensor-safe load remain guarded measurement responsibilities.
    monkeypatch.setitem(sys.modules, 'torch', SimpleNamespace(
        from_numpy=Tensor, inference_mode=nullcontext))
    original = np.zeros((23, 2), np.float32)  # Deliberately not a30s teacher.
    original[:, 0] = np.arange(23, dtype=np.float32)/100
    original[:, 1] = -original[:, 0]
    normalized = original.copy()
    calls, refs, budgets = [], [], []
    started = 123.25
    I = SimpleNamespace(check_budget=lambda R, s: budgets.append(s))
    monkeypatch.setattr(FT, 'helpers', lambda: (I, object(), object(), object(), H, object(), object()))
    monkeypatch.setattr(FT, 'environment_unchanged', lambda *a: None)
    class Model:
        def __init__(self, target): self.target = target
        def __call__(self, chunk):
            if self.target == fail_target:
                raise RuntimeError('controlled real-forward boundary failure')
            return Tensor(np.stack([np.full_like(chunk.value, float(i+1)) for i in range(4)], axis=1))
    def load(state, target, R, C):
        gc.collect()
        assert all(p() is None for p in refs), 'Previous model survived the next target load'
        model = Model(target)
        refs.append(weakref.ref(model))
        calls.append(target)
        return model, {'segment_frames': 8, 'selected_target': target}
    monkeypatch.setattr(FT, 'load_target', load)
    if fail_target is None:
        broad, recipes = FT.broad_forward(original, normalized, -.5, 2., {}, started)
        assert calls == list(FT.STEMS) and set(recipes) == set(FT.STEMS)
        assert all(np.allclose(broad[n], (i+1)*2-.5) for i, n in enumerate(FT.STEMS))
        assert all(a.shape == original.shape and a.dtype == np.float32 for a in broad.values())
    else:
        with pytest.raises(RuntimeError, match='controlled real-forward'):
            FT.broad_forward(original, normalized, -.5, 2., {}, started)
        assert calls == ['drums', 'bass']
    gc.collect()
    assert all(p() is None for p in refs)
    assert budgets and set(budgets) == {started}
    assert np.array_equal(original, normalized)


def test_foreign_case_refuses_before_fixture_models_or_output(tmp_path):
    with pytest.raises(ValueError, match='Only fixed original V03/V04'):
        FT.measure(tmp_path/'new', 'V01', tmp_path/'missing', tmp_path/'missing-assets')
    assert not (tmp_path/'new').exists()


def test_asset_membership_and_frozen_screen_are_explicit():
    row = FT.pin()
    assert tuple(row['ft_assets']) == FT.STEMS
    assert [row['ft_assets'][n]['bytes'] for n in FT.STEMS] == [84141271]*4
    assert row['cases'] == ['V03', 'V04']
    assert row['model_inference_calls'] == {'htdemucs_ft': 4, 'drumsep': 1, 'bs_roformer': 0, 'scnet': 0, 'hdemucs_high': 0}
    assert row['original_five_group_criteria']['kick_improvement_vs_current_broad_drums_db_min'] == 3
    assert row['inference']['shifts'] == 0 and row['inference']['overlap'] == .25
    assert row['profile']['timeout_seconds'] == 900


def test_observed_unused_metrics_tuple_is_not_consumed_or_exported():
    class DoNotInspect:
        def __repr__(self): raise AssertionError('unused metrics value was represented')
        def __str__(self): raise AssertionError('unused metrics value was stringified')
        def __iter__(self): raise AssertionError('unused metrics value was iterated')
    klass, tensor = object(), object()
    args, kwargs, state = [], {}, {'weight': tensor}
    package = {'klass': klass, 'args': args, 'kwargs': kwargs, 'state': state,
               'training_args': {}, 'metrics': (DoNotInspect(),)}
    result = FT.validate_package(package, klass, lambda v: v is tensor)
    assert len(result) == 3 and result[0] is args and result[1] is kwargs and result[2] is state
    package['metrics'] = ()
    assert FT.validate_package(package, klass, lambda v: v is tensor) == result


def test_missing_wrong_type_or_extra_observed_schema_fields_are_refused():
    klass, tensor = object(), object()
    package = {'klass': klass, 'args': [], 'kwargs': {}, 'state': {'weight': tensor},
               'training_args': {}, 'metrics': ()}
    for value in (None, [], {}, 'not a tuple', True):
        with pytest.raises(ValueError, match='Unsupported exact official HTDemucs package schema'):
            FT.validate_package({**package, 'metrics': value}, klass, lambda v: v is tensor)
    missing = {k: v for k, v in package.items() if k != 'metrics'}
    for invalid in (missing, {**package, 'unknown': ()}):
        with pytest.raises(ValueError, match='Unsupported exact official HTDemucs package schema'):
            FT.validate_package(invalid, klass, lambda v: v is tensor)
