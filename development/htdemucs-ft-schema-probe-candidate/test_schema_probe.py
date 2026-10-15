"""Prospective pure schema and safe-loader API controls. No weights/model inference."""
from collections import OrderedDict
from contextlib import contextmanager
import json
from types import SimpleNamespace
import sys

import pytest

import schema_probe as P


class NeverConstruct:
    def __init__(self):
        raise AssertionError('A schema probe must not construct a model')


class TensorMarker:
    def __repr__(self):
        raise AssertionError('Tensor contents must never be represented')


@pytest.mark.parametrize('training', ['missing', 'none', 'dictionary'])
def test_actual_unexpected_package_schema_is_reported_without_relaxing_admission(training):
    tensor = TensorMarker()
    package = {'klass': NeverConstruct, 'args': (['drums', 'bass', 'other', 'vocals'],),
               'kwargs': {'segment': 'do not export this value'}, 'state': OrderedDict(weight=tensor)}
    if training == 'none': package['training_args'] = None
    if training == 'dictionary': package['training_args'] = {'secret_value': 'not exported'}
    result = P.summarize_package(package, klass=NeverConstruct, is_tensor=lambda x: x is tensor)
    encoded = json.dumps(result)
    assert result['package']['string_key_names'] == list(package)
    assert result['klass']['is_exact_expected_official_HTDemucs'] is True
    assert result['klass']['module_if_exact_expected'] == NeverConstruct.__module__
    assert result['args'] == {'present': True, 'type': 'builtins.tuple', 'length': 1, 'item_types': ['builtins.list']}
    assert result['training_args'] == {'present': training != 'missing',
        'type': 'builtins.dict' if training == 'dictionary' else 'builtins.NoneType'}
    assert result['state']['size'] == 1 and result['state']['all_values_tensor'] is True
    assert result['state']['tensor_count'] == 1 and result['state']['container_type'] == 'collections.OrderedDict'
    assert 'do not export' not in encoded and 'secret_value' not in encoded and 'not exported' not in encoded
    assert result['model_constructed'] is result['model_forward_performed'] is result['schema_acceptance_claimed'] is False


@pytest.mark.parametrize('value', [None, [], 'not a package', 42])
def test_non_dictionary_package_is_typed_not_interpreted_or_accepted(value):
    row = P.summarize_package(value, klass=NeverConstruct, is_tensor=lambda x: False)
    assert row['package']['is_dictionary'] is False
    assert row['schema_acceptance_claimed'] is row['tensor_values_exported'] is False
    assert set(row) == {'package_type', 'package', 'model_constructed', 'model_forward_performed',
                        'tensor_values_exported', 'schema_acceptance_claimed'}


def test_non_string_keys_and_quantized_non_tensor_state_are_explicit_metadata():
    tensor = TensorMarker()
    package = {'klass': list, 'kwargs': {1: 'hidden'},
               'state': {'weight': tensor, '__quantized': True, 7: None}}
    row = P.summarize_package(package, klass=NeverConstruct, is_tensor=lambda x: x is tensor)
    assert row['klass']['is_exact_expected_official_HTDemucs'] is False
    assert row['klass']['module_if_exact_expected'] is None
    assert row['kwargs']['non_string_key_types'] == ['builtins.int']
    assert row['state']['tensor_count'] == 1 and row['state']['all_values_tensor'] is False
    assert row['state']['quantized_marker_present'] is row['state']['quantized_marker_is_literal_true'] is True
    assert row['state']['non_tensor_value_types'] == ['builtins.NoneType', 'builtins.bool']
    assert 'hidden' not in json.dumps(row)


def test_unknown_restricted_object_is_not_stringified():
    class NoText:
        def __repr__(self): raise AssertionError('no repr')
        def __str__(self): raise AssertionError('no str')
    package = {'args': [NoText()], 'kwargs': {'x': NoText()}, 'training_args': NoText(), 'state': {}}
    row = P.summarize_package(package, klass=NeverConstruct, is_tensor=lambda x: False)
    assert row['args']['item_types'] == ['unrecognized_restricted_type']
    assert row['training_args']['type'] == 'unrecognized_restricted_type'
    assert row['state']['all_values_tensor'] is False
    json.dumps(row)


@pytest.mark.parametrize('unknown', [False, True])
def test_actual_safe_loader_api_keeps_explicit_flags_and_refuses_unknown_globals(monkeypatch, unknown):
    allowed_names = frozenset(('demucs.htdemucs.HTDemucs', 'fractions.Fraction',
                              'numpy.core.multiarray.scalar', 'numpy.dtype'))
    observed = set(allowed_names) | ({'unapproved.CustomClass'} if unknown else set())
    calls = []
    @contextmanager
    def safe_globals(values):
        calls.append(('allowlist', values))
        yield
    def load(path, **kwargs):
        calls.append(('load', path, kwargs))
        return {'klass': NeverConstruct, 'state': {}}
    torch = SimpleNamespace(serialization=SimpleNamespace(
        get_unsafe_globals_in_checkpoint=lambda p: observed, safe_globals=safe_globals), load=load)
    monkeypatch.setitem(sys.modules, 'torch', torch)
    if unknown:
        with pytest.raises(ValueError, match='Unsupported FT checkpoint globals'):
            P.load_safe_package('owned-checkpoint', SimpleNamespace(UNSAFE_NAMES=allowed_names), NeverConstruct)
        assert calls == []
    else:
        package, seen = P.load_safe_package('owned-checkpoint', SimpleNamespace(UNSAFE_NAMES=allowed_names), NeverConstruct)
        assert package['klass'] is NeverConstruct and seen == sorted(allowed_names)
        assert calls[1] == ('load', 'owned-checkpoint', {'map_location': 'cpu', 'weights_only': True, 'mmap': True})
        assert len(calls[0][1]) == 5
        assert calls[0][1][0] == (NeverConstruct, 'demucs.htdemucs.HTDemucs')


def test_original_probe_deadline_not_restarted(monkeypatch):
    calls = []
    I = SimpleNamespace(check_budget=lambda R, start: calls.append(start))
    monkeypatch.setattr(P.time, 'monotonic', lambda: 611.)
    with pytest.raises(TimeoutError, match='600second'):
        P.check_budget(I, object(), 10.)
    assert calls == [10.]
