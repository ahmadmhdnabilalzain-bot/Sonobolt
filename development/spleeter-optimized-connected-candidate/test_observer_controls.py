"""Actual reader observation and genuine original-route controls for RED.

These execute independently of the deliberately unearned new backend pin. They
do not convert a pin rejection into evidence of a specific callback protection.
"""
import importlib.util
from pathlib import Path

import pytest


HERE=Path(__file__).resolve().parent


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


current=load('_optimized_connected_observer_fixture',HERE/'test_connected_verifier.py')
original=load('_original_earned_connected_control',
    HERE.parent/'spleeter-performance-integration-candidate/test_connected_verifier.py')
case=current.case


def test_new_observer_counts_every_actual_original_byte_without_model_dispatch(case):
    verifier=current.context(case)
    with current.Trace() as seen:
        verifier.assert_frozen(case.job['selection'])
    assert len(seen.repeats)==1
    actual=seen.repeats[0]
    for row in case.job['selection']['local_assets']:
        assert row['path'] in actual['files']
        assert actual['bytes'][row['path']]==row['bytes']
    assert seen.schemas==[] and seen.constructors==[]


def test_metadata_rejection_gets_no_credit_for_unread_asset_bytes(case):
    verifier=current.context(case)
    current.changed(case,'model')
    with current.Trace() as seen:
        with pytest.raises((ValueError,OSError)):
            verifier.assert_frozen(case.job['selection'])
    assert len(seen.repeats)==1
    assert seen.repeats[0]['files']==set()
    assert seen.repeats[0]['bytes']=={}


def test_original_released_route_remains_a_real_finite_gain_preserving_control(tmp_path,monkeypatch):
    c=original.case.__wrapped__(tmp_path,monkeypatch)
    result=original.execute(c)
    assert result['status']=='complete' and result['canonical_frames']==32
    assert original.audio.read_float(Path(result['canonical_path']))==[(.25,-.125)]*32
    for row in result['stems']:
        assert original.audio.read_float(Path(row['path']))==[(.0625,-.03125)]*32
    assert c.publisher_provider.__dict__['default'] is c.descriptor
