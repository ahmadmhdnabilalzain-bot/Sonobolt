"""Prospective Ubicloud-only cascade contract controls; no model loading."""
from pathlib import Path
import os

import numpy as np
import pytest

from cascade_runner import (helpers,hold,infer_kit,pcm_sha,score_cascade,sha,use_session,PROFILE)


class ControlledSession:
    model_name='drumsep-6stem'
    status='ready'

    def __init__(self,fail=False):
        self.calls=[]; self.loaded=False; self.closed=False; self.fail=fail

    def load(self): self.loaded=True
    def close(self): self.closed=True

    def infer(self,audio,**kwargs):
        self.calls.append((audio.copy(),kwargs))
        if self.fail: raise RuntimeError('controlled actual inference boundary')
        return {name:audio.copy() if name=='kick' else np.zeros_like(audio)
                for name in ('kick','snare','toms','hh','ride','crash')}


def bound_inputs(tmp_path):
    helpers()  # Real immutable adapter import path, no model discovery/load.
    drums=np.zeros((40,2),dtype=np.float32); drums[3:8]=[1.25,-.75]
    bass=np.zeros_like(drums); bass[15:20]=.5
    broad={'drums':drums,'bass':bass,'other':np.zeros_like(drums),'vocals':np.zeros_like(drums)}
    original=drums+bass
    path=tmp_path/'original-bsr-drums.pcm'; path.write_bytes(drums.astype('<f4').tobytes())
    record={'path':str(path),'sha256':sha(path),'decoded_pcm_sha256':pcm_sha(drums)}
    return original,broad,record,hold(record)


def test_exact_original_bsr_drums_fullband_single_mdx_and_additive_residuals(tmp_path):
    original,broad,row,proof=bound_inputs(tmp_path)
    before=broad['drums'].copy(); session=ControlledSession()
    result=use_session(original,broad,session=session,drums_record=row,drums_proof=proof,
                       started=0,clock=lambda:10)
    assert session.loaded and session.closed and len(session.calls)==1
    observed,settings=session.calls[0]
    np.testing.assert_array_equal(observed,before)
    assert observed.max()==1.25 and settings=={'sample_rate':44100,'batch_size':1,'overlap':4,'progress':False}
    np.testing.assert_array_equal(broad['drums'],before)
    reconstructed=sum((v.astype(np.float64) for v in [*result['groups'].values(),*result['residuals'].values()]),np.zeros(original.shape))
    np.testing.assert_allclose(reconstructed,original,atol=1e-7,rtol=0)
    assert result['metadata']['input_drum_pcm_sha256']==row['decoded_pcm_sha256']
    assert set(result['residuals'])=={'drum_separation','broad_separation'}
    assert result['metadata']['normalization_applied'] is False


def test_changed_same_geometry_input_and_same_byte_owner_substitution_refuse_before_call(tmp_path):
    original,broad,row,proof=bound_inputs(tmp_path); session=ControlledSession()
    changed={name:value.copy() for name,value in broad.items()}; changed['drums'][4,0]+=.1
    with pytest.raises(ValueError,match='MDX input differs'):
        infer_kit(original,changed,session=session,drums_record=row,drums_proof=proof)
    assert session.calls==[]
    path=Path(row['path']); replacement=tmp_path/'replacement.pcm'; replacement.write_bytes(path.read_bytes())
    os.replace(replacement,path)
    assert sha(path)==row['sha256']
    with pytest.raises(ValueError,match='owner/content changed'):
        infer_kit(original,broad,session=session,drums_record=row,drums_proof=proof)
    assert session.calls==[]


def test_total_profile_exhaustion_blocks_second_inference_and_closes_session(tmp_path):
    original,broad,row,proof=bound_inputs(tmp_path); session=ControlledSession()
    assert PROFILE=={'name':'FULLCHAIN900','timeout_seconds':900,'process_tree_memory_mib':3072,
                    'floor_mib':256,'minimum_launch_mib':1536,'cpu_threads':2}
    with pytest.raises(TimeoutError,match='total measurement deadline'):
        use_session(original,broad,session=session,drums_record=row,drums_proof=proof,
                    started=0,clock=lambda:900)
    assert session.calls==[] and session.loaded is False and session.closed


def test_model_failure_preserves_original_bsr_and_closes_session(tmp_path):
    original,broad,row,proof=bound_inputs(tmp_path); session=ControlledSession(fail=True)
    with pytest.raises(RuntimeError,match='controlled actual inference boundary'):
        use_session(original,broad,session=session,drums_record=row,drums_proof=proof,
                    started=0,clock=lambda:800)
    assert session.closed and len(session.calls)==1 and sha(Path(row['path']))==row['sha256']
    assert pcm_sha(broad['drums'])==row['decoded_pcm_sha256']


def test_true_named_kick_and_bass_metrics_no_fake_hdemucs_baseline():
    _,teacher=helpers()
    kick=np.zeros((100,2),dtype=np.float32); kick[10:15]=1
    snare=np.zeros_like(kick); snare[40:45]=.7
    bass=np.zeros_like(kick); bass[70:80]=.5
    refs={'kick':kick,'snare':snare,'bass':bass}
    support={'kick':[[10,15]],'snare':[[40,45]],'bass':[[70,80]]}
    broad={'drums':kick+snare,'bass':bass,'other':np.zeros_like(kick),'vocals':np.zeros_like(kick)}
    actual=score_cascade(refs,kick+snare,support,broad,{'kick':kick,'snare':snare},measure=teacher.measure_named)
    for name in ('cascade_mdx_kick','cascade_mdx_snare','bs_roformer_bass'):
        assert actual[name]['error_energy']==0 and actual[name]['latency_or_gain_fitted'] is False
    assert actual['drums_as_kick_proxy']['error_energy']>0
    assert all('hdemucs' not in name for name in actual)
    assert actual['empty_target_vocals']['target_absent_energy']==0
    assert actual['empty_target_other']['target_absent_energy']==0
