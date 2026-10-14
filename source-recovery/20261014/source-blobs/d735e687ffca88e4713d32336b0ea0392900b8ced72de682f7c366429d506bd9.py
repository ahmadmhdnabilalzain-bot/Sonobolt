"""Original source/artifact/runtime binding controls, without model calls.

All checkpoint/runtime contents and predictions are explicit software fixtures.
These controls do not calibrate meter, beats, words or natural eligibility.
"""
from copy import deepcopy
import json
from pathlib import Path
import pytest


@pytest.fixture
def learned_fixture(tmp_path):
    from djai.prepared_set import authority as a
    def save(name,value):
        path=tmp_path/name;path.write_text(json.dumps(value,sort_keys=True),encoding='utf-8')
        return a.reference(path)
    checkpoint=save('NOT-A-MODEL.json',{'software_only':True})
    runtime=save('NOT-A-RUNTIME.json',{'software_only':True})
    rhythm={'status':'estimated','bpm':120.,'score_kind':'uncalibrated_model',
            'beats_seconds':[i*.5 for i in range(81)],'downbeats_seconds':[i*2. for i in range(21)],
            'checkpoint_sha256':checkpoint['sha256'],'method':'software_fixture'}
    source={'sha256':'a'*64,'duration_seconds':40.}
    artifact={'status':'complete','source_sha256':source['sha256'],'source_duration_seconds':40.,
              'duration_seconds':40.,'model':checkpoint,'rhythm':rhythm,
              'runtime_and_model_assets':[{k:r[k] for k in ('path','bytes','sha256')} for r in (checkpoint,runtime)],
              'configuration':{'cpu_threads':2,'max_source_seconds':1200},
              'dual_logits_available':False,'musical_quality_verified':False}
    ref=save('rhythm-model.json',artifact)
    observation=deepcopy(rhythm)
    observation.update(source_sha256=source['sha256'],source_duration_seconds=40.,
                       artifact_reference={k:ref[k] for k in ('path','sha256')},
                       dual_logits_available=False,musical_quality_verified=False)
    report={'source':source,'analysis':{'rhythm':{'beats_seconds':[], 'downbeats_seconds':[]},
                                        'rhythm_model':observation},
            'processing':{'automatic_branches':[{'name':'rhythm_model','status':'complete','result_path':ref['path']}]}}
    closure={'source_sha256':source['sha256'],'dependencies':[dict(r,role='software_fixture') for r in (checkpoint,runtime,ref)]}
    return report,closure,checkpoint,runtime,ref


def test_exact_learned_artifact_runtime_retained_without_quality_promotion(learned_fixture):
    from djai.prepared_set.natural_learned_observation import select_learned_rhythm
    from djai.prepared_set import intro_contract as C,authority as a
    report,closure,checkpoint,_,_=learned_fixture;before=C._buffer([report,closure])
    observation,proofs,owners=select_learned_rhythm(report,closure,checkpoint_sha256=checkpoint['sha256'])
    assert observation==report['analysis']['rhythm_model'] and len(proofs)==len(owners)==3
    assert observation['musical_quality_verified'] is False and observation['dual_logits_available'] is False
    assert report['analysis']['rhythm']['beats_seconds']==[] and C._buffer([report,closure])==before
    C._verify(proofs);a.verify(owners)


def test_missing_learned_observation_does_not_adopt_primary_baseline(learned_fixture):
    from djai.prepared_set.natural_learned_observation import select_learned_rhythm
    report,closure,checkpoint,_,_=learned_fixture
    del report['analysis']['rhythm_model']
    report['analysis']['rhythm']['beats_seconds']=[0.,.5,1.]
    assert select_learned_rhythm(report,closure,checkpoint_sha256=checkpoint['sha256'])==(None,[],[])


@pytest.mark.parametrize('fault',['report_prediction','source_identity'])
def test_changed_report_or_source_cannot_reuse_original_learned_artifact(learned_fixture,fault):
    from djai.prepared_set.natural_learned_observation import select_learned_rhythm
    report,closure,checkpoint,_,_=learned_fixture
    if fault=='report_prediction':report['analysis']['rhythm_model']['beats_seconds'][1]=.49
    else:report['source']['sha256']='b'*64
    with pytest.raises(ValueError):select_learned_rhythm(report,closure,checkpoint_sha256=checkpoint['sha256'])


def test_original_runtime_row_cannot_be_omitted(learned_fixture):
    from djai.prepared_set.natural_learned_observation import select_learned_rhythm
    report,closure,checkpoint,runtime,_=learned_fixture
    closure['dependencies']=[r for r in closure['dependencies'] if r['path']!=runtime['path']]
    with pytest.raises(ValueError,match='absent from the original closure'):
        select_learned_rhythm(report,closure,checkpoint_sha256=checkpoint['sha256'])


def test_same_byte_foreign_artifact_owner_is_refused_and_preserved(learned_fixture):
    from djai.prepared_set.natural_learned_observation import select_learned_rhythm
    report,closure,checkpoint,_,ref=learned_fixture
    path=Path(ref['path']);payload=path.read_bytes();backup=path.with_suffix('.original')
    path.rename(backup);path.write_bytes(payload);foreign=path.stat().st_ino
    with pytest.raises(ValueError,match='physical authority'):
        select_learned_rhythm(report,closure,checkpoint_sha256=checkpoint['sha256'])
    assert path.stat().st_ino==foreign and path.read_bytes()==backup.read_bytes()
