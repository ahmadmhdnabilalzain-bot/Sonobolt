"""Run unchanged earned10 functions against this NEW child, preserving assertions.

Only the test fixture's HERE points to this subject; no function/context/policy
or expensive boundary changes beyond the explicitly declared original fixture.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORIGIN_PIN = (1853, 'a986526e2f112f6411bca90222fcf5001cc44f4b5166d55685c16143f869be22')
TEST_PIN = (13186, '4cc74959178795bd970312f279cb613c7e1cd29b6d8ea5490ed9477a2caad7c5')


def verified(path, pin):
    with Path(path).open('rb') as stream:
        raw = stream.read(pin[0] + 1)
    if (len(raw), hashlib.sha256(raw).hexdigest()) != pin:
        raise ValueError('Original regression/source-family bytes changed.')
    return raw


origin = json.loads(verified(HERE / 'SOURCE-ORIGIN.json', ORIGIN_PIN))
for relative, pin in origin['files'].items():
    verified(ROOT / relative, (pin['bytes'], pin['sha256']))
original_path = ROOT / 'development/jam-alt-child-default-readiness-candidate/test_child_default_readiness.py'
verified(original_path, TEST_PIN)
spec = importlib.util.spec_from_file_location('_unchanged_earned_child10_' + uuid.uuid4().hex, original_path)
original = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = original
spec.loader.exec_module(original)
verified(original_path, TEST_PIN)
verified(HERE / 'SOURCE-ORIGIN.json', ORIGIN_PIN)


@pytest.fixture(autouse=True)
def original_fixture_targets_new_child(monkeypatch):
    monkeypatch.setattr(original, 'HERE', HERE)


_TEST_NAMES = ['test_new_child_declares_exact_earned_default10_source_and_release_admission', 'test_real_default_child_route_reaches_original_adapter_and_returns_honest_unsupported', 'test_direct_earned_default_route_control_proves_fixture_before_child_activation', 'test_typed_noncomplete_diagnostic_is_retained_with_zero_scores_not_fake_completion', 'test_original_typed_resource_failure_propagates_without_fake_unsupported_success', 'test_invalid_or_nonzero_noncomplete_metadata_still_fails_closed']
for _name in _TEST_NAMES:
    globals()[_name] = getattr(original, _name)
