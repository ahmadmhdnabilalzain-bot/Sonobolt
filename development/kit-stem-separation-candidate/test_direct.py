"""Prospective software controls for the direct-input diagnostic."""
import copy

import numpy as np
import pytest

from teacher import (PRIOR_REFERENCE_PINS, PROTOCOL, _check_direct_reference_identity,
                     _direct_input, _infer_direct_heads)


def test_direct_signal_is_reference_sum_without_bass_gain_or_crop():
    refs={'kick':np.full((15,2),.8,dtype=np.float32),
          'snare':np.full((15,2),.6,dtype=np.float32),
          'bass':np.full((15,2),99,dtype=np.float32)}
    original={k:v.copy() for k,v in refs.items()}
    direct=_direct_input(refs)
    np.testing.assert_array_equal(direct,refs['kick'].astype(np.float64)+refs['snare'].astype(np.float64))
    assert direct.max()>1 and direct.shape==(15,2)
    for name in refs: np.testing.assert_array_equal(refs[name],original[name])


def test_reference_contract_rejects_changed_source_hash_or_geometry():
    pins=copy.deepcopy(PRIOR_REFERENCE_PINS)
    _check_direct_reference_identity(pins,PROTOCOL)
    changed=copy.deepcopy(pins); changed['raw_sources']['kick']['raw_sha256']='0'*64
    with pytest.raises(ValueError,match='Original teacher reference'):
        _check_direct_reference_identity(changed,PROTOCOL)
    changed=copy.deepcopy(pins); changed['raw_sources']['kick']['native']['frames']-=1
    with pytest.raises(ValueError,match='Original teacher reference'):
        _check_direct_reference_identity(changed,PROTOCOL)


def test_one_exact_direct_call_and_truncated_output_refused():
    from adapter import DRUM_HEADS
    sample=np.arange(30,dtype=np.float32).reshape(15,2)
    class Session:
        model_name='drumsep-6stem'
        status='ready'
        def __init__(self): self.calls=[]; self.bad=False
        def infer(self,audio,**kwargs):
            self.calls.append((audio.copy(),kwargs))
            audio[:]=0
            heads={name:sample.copy() for name in DRUM_HEADS}
            if self.bad: heads['kick']=heads['kick'][:-1]
            return heads
    session=Session()
    result=_infer_direct_heads(sample,session)
    assert len(session.calls)==1
    np.testing.assert_array_equal(session.calls[0][0],sample)
    assert session.calls[0][1]=={'sample_rate':44100,'batch_size':1,'overlap':4,'progress':False}
    assert set(result)==set(DRUM_HEADS)
    session.bad=True
    with pytest.raises(ValueError,match='direct drum head'):
        _infer_direct_heads(sample,session)
