"""Prospective cloud controls; no checkpoints or target runtime loaded here."""
import copy

import numpy as np
import pytest

from bsr_runner import cpu_document, validate_predictions, score_broad, helpers


def test_cpu_adaptation_keeps_architecture_sdpa_chunk_and_stem_order():
    doc={'audio':{'sample_rate':44100,'num_channels':2,'chunk_size':485100},
         'model':{'dim':384,'depth':8,'stereo':True,'num_stems':4,'flash_attn':True},
         'training':{'instruments':['drums','bass','other','vocals'],'target_instrument':None,'use_amp':True},
         'inference':{'batch_size':2,'num_overlap':2}}
    before=copy.deepcopy(doc)
    actual=cpu_document(doc)
    assert doc==before and actual['model']==before['model']
    assert actual['audio']==before['audio'] and actual['inference']['num_overlap']==2
    assert actual['training']['use_amp'] is False and actual['inference']['batch_size']==1
    assert actual['model']['flash_attn'] is True  # Author SDPA path on CPU, not CUDA inference.


def test_exact_four_named_channel_first_outputs_and_no_gain_or_clip():
    sample=np.arange(24,dtype=np.float32).reshape(2,12)
    predictions={name:sample.copy() for name in ('drums','bass','other','vocals')}
    result=validate_predictions(predictions,frames=12)
    np.testing.assert_array_equal(result['bass'],sample.T)
    assert result['bass'].max()==23
    bad=dict(predictions); bad['bass']=sample[:,:-1]
    with pytest.raises(ValueError): validate_predictions(bad,frames=12)
    bad=dict(predictions); bad['kick']=bad.pop('other')
    with pytest.raises(ValueError): validate_predictions(bad,frames=12)
    bad={name:value.copy() for name,value in predictions.items()}; bad['bass'][0,0]=np.nan
    with pytest.raises(ValueError): validate_predictions(bad,frames=12)


def test_combined_drums_gold_separate_from_kick_proxy_and_empty_targets():
    _,teacher=helpers()
    kick=np.zeros((20,2),dtype=np.float32); kick[2:4]=1
    snare=np.zeros_like(kick); snare[8:10]=1
    bass=np.zeros_like(kick); bass[12:15]=.5
    refs={'kick':kick,'snare':snare,'bass':bass}
    support={'kick':[[2,4]],'snare':[[8,10]],'bass':[[12,15]]}
    outputs={'drums':kick+snare,'bass':bass,'vocals':np.zeros_like(kick),'other':np.zeros_like(kick)}
    result=score_broad(refs,kick+snare,support,outputs,measure=teacher.measure_named)
    assert result['bs_roformer_drums']['error_energy']==0
    assert result['bs_roformer_bass']['error_energy']==0
    assert result['drums_as_kick_proxy']['error_energy']>0
    assert result['drums_as_kick_proxy']['estimate_is_isolated_kick'] is False
    assert result['empty_target_vocals']['target_absent_energy']==0
    assert result['empty_target_other']['target_absent_energy']==0
