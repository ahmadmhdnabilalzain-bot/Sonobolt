"""Explicit reference integration controls; synthetic seams, cloud execution only."""
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

import importlib.util


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


B=load('existing_generic_controls_reference_integration',Path(__file__).with_name('test_runner.py'))
D=B.D
R=load('actual_reference_policy_integration',Path(__file__).with_name('reference_handoff.py'))


def reviewer(monkeypatch,state,events):
    """Use the real reference helper and assert ordering, rather than fake a pass."""
    observed=[]
    def review(*args,**kwargs):
        assert state['masters']==[]
        events.append('reference')
        result=R.review_outro(*args,**kwargs)
        observed.append(result)
        return result
    monkeypatch.setattr(D,'load_reference',lambda repo:SimpleNamespace(review_outro=review))
    return observed


def test_actual_reference_rejects_corrupt_produced_pcm_before_any_master(tmp_path,monkeypatch):
    job,arrays,state=B.render_seam(tmp_path,monkeypatch)
    events=[]
    observed=reviewer(monkeypatch,state,events)
    original_load=D.load_adapter
    def adapter(repo,name):
        module=original_load(repo,name)
        if name!='mvsep-outro-loop':
            return module
        original=module.assemble_outro
        def corrupt(*args,**kwargs):
            pcm,report=original(*args,**kwargs)
            pcm=pcm.copy()
            pcm[kwargs['previous_bar_frame']+47,0]+=.125
            return pcm,report
        return SimpleNamespace(analyze_tail=module.analyze_tail,
            select_tail_entry=module.select_tail_entry,assemble_outro=corrupt)
    monkeypatch.setattr(D,'load_adapter',adapter)
    output=tmp_path/'reference-refused'
    with pytest.raises(ValueError,match='reference'):
        D.render_saved(job,output,review_policy='reference_engineering')
    assert events==['reference'] and len(observed)==1
    assert observed[0]['accepted'] is False
    assert observed[0]['preservation']['whole_reference']['matched'] is False
    retained=json.loads((output/'REFERENCE-HANDOFF.json').read_text(encoding='utf-8'))
    assert retained==observed[0]
    assert state['masters']==[]
    assert not (output/'unmastered.wav').exists()
    assert not (output/'export/RESULT.json').exists()


def test_actual_reference_admission_preserves_body_and_failed_legacy_observations(tmp_path,monkeypatch):
    import djai.quality as Q
    job,arrays,state=B.render_seam(tmp_path,monkeypatch,handoff_failure=True)
    events=[]
    observed=reviewer(monkeypatch,state,events)
    master=Q.master_peak_copy
    def one_master(*args,**kwargs):
        assert len(observed)==1 and observed[0]['accepted'] is True
        events.append('master')
        return master(*args,**kwargs)
    monkeypatch.setattr(Q,'master_peak_copy',one_master)
    before={role:D.identity(Path(row['path'])) for role,row in job['inputs'].items()}
    output=tmp_path/'reference-success'
    result=D.render_saved(job,output,review_policy='reference_engineering')
    assert events==['reference','master'] and len(state['masters'])==1
    assert observed[0]['status']=='passed_reference_engineering_contract'
    assert observed[0]['prebar_energy']['passed'] is True
    assert result['review_policy']=='reference_engineering'
    assert result['handoff_measurement_role']==(
        'advisory_raw_M_S_statuses_reference_construction_required_before_master')
    assert result['reference_handoff']==observed[0]
    assert all(row['status']=='failed_engineering_policy' and row['momentary_delta_lu']==4.
               for row in result['handoffs'].values())
    assert state['masters'][0]['kwargs']==dict(ceiling_dbfs=-3.,export_mp3=True,normalize_peak=True)
    saved,rate=sf.read(output/'export/full.wav',dtype='float32',always_2d=True)
    expected=(arrays['source'][176400:793800].astype(np.float64)*.5).astype(np.float32)
    assert rate==44100 and np.array_equal(saved[705600:1323000],expected)
    assert result['original_body_verified_frames']==617400
    assert result['single_uniform_gain_no_compression'] is True
    assert result['musical_acceptance'] is result['professional_audio_review_passed'] is False
    assert result['vocal_absence_established'] is False
    assert before=={role:D.identity(Path(row['path'])) for role,row in job['inputs'].items()}
    assert json.loads((output/'export/RESULT.json').read_text(encoding='utf-8'))==result


def test_malformed_or_unsupported_reference_verdict_never_reaches_master(tmp_path,monkeypatch):
    job,arrays,state=B.render_seam(tmp_path,monkeypatch)
    valid={'accepted':True,'status':'passed_reference_engineering_contract',
        'policy':'source_bound_observed_grid_handoff_v1_candidate','policy_version':1,
        'musical_acceptance':False,'professional_qualified':False}
    invalid=[{'accepted':'true'}, {'status':'unsupported_reference_engineering_contract'},
        {'policy':'unowned_acceptance'}, {'policy_version':2}, {'policy_version':True},
        {'musical_acceptance':True}, {'professional_qualified':True}]
    observed=[]
    for index,change in enumerate(invalid):
        verdict={**valid,**change}
        def review(*args,**kwargs):
            assert state['masters']==[]
            observed.append(dict(verdict))
            return dict(verdict)
        monkeypatch.setattr(D,'load_reference',lambda repo:SimpleNamespace(review_outro=review))
        output=tmp_path/f'malformed-{index}'
        with pytest.raises(ValueError,match='reference'):
            D.render_saved(job,output,review_policy='reference_engineering')
        retained=json.loads((output/'REFERENCE-HANDOFF.json').read_text(encoding='utf-8'))
        assert {key:retained[key] for key in verdict}==verdict
        assert retained['incoming_grid']['professional_qualified'] is False
        assert not (output/'export/RESULT.json').exists()
    assert len(observed)==len(invalid) and state['masters']==[]
