"""Small control contracts; cloud execution only, no model or real network."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

loader=importlib.util.spec_from_file_location('outro_control_contracts',Path(__file__).with_name('control.py'))
C=importlib.util.module_from_spec(loader)
loader.loader.exec_module(C)


def report():
    return {'status':'passed_engineering_policy','momentary_delta_lu':2.,'short_term_delta_lu':1.,
        'momentary_lufs_observations':{'before':{'time_seconds':9.9,'momentary_lufs':-20.},
                                     'after':{'time_seconds':10.4,'momentary_lufs':-18.}},
        'short_term_lufs_observations':{'before':{'time_seconds':9.9,'short_term_lufs':-19.},
                                      'after':{'time_seconds':13.,'short_term_lufs':-18.}},
        'meter':{'untrusted-path':'PRIVATE-SENTINEL'},'reason':'PRIVATE-SENTINEL'}


def test_periodic_control_wraps_same_native_samples_at_absolute_cue_without_mutating_bed():
    bed=np.arange(16,dtype=np.float32).reshape(8,2)/32
    before=bed.tobytes()
    value=C.periodic_block(bed,8,20,12)
    expected=np.concatenate((bed[4:],bed))
    assert np.array_equal(value,expected) and value.dtype==np.float32
    assert np.array_equal(value[4],bed[0]) and np.array_equal(value[3],bed[-1])
    assert before==bed.tobytes()
    for args in ((-1,4,2),(1,1,2),(0,4,True)):
        with pytest.raises(ValueError):C.periodic_block(bed,*args)


def test_compact_observations_keep_numeric_tick_offsets_without_full_meter_or_strings():
    value=C.compact(report(),441000)
    assert value['cue_seconds']==10. and value['existing_limit_lu']==3.
    assert value['complete_numeric_observations'] is True
    assert value['diagnostic_only_no_new_acceptance'] is True
    row=value['observations']['momentary_lufs']
    assert row['delta_lu']==2. and row['before']['value_lufs']==-20.
    assert row['before']['offset_from_cue_seconds']==pytest.approx(-.1)
    assert row['after']['offset_from_cue_seconds']==pytest.approx(.4)
    assert 'PRIVATE-SENTINEL' not in json.dumps(value) and 'meter' not in value


def test_incomplete_nonfinite_or_boolean_observations_cannot_be_marked_complete():
    for key,bad in (('momentary_delta_lu',float('nan')),('short_term_delta_lu',True)):
        value=report();value[key]=bad
        projected=C.compact(value,441000)
        assert projected['complete_numeric_observations'] is False
        json.dumps(projected,allow_nan=False)
    value=report();value.pop('momentary_lufs_observations')
    assert C.compact(value,441000)['complete_numeric_observations'] is False
