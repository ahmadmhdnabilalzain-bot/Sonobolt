"""Automatic generated-bed level controls; all target execution belongs to cloud CI."""
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

import test_runner as B
import test_reference_handoff as H

D=B.D


def setup(tmp_path, monkeypatch, *, minimum_gain=2., intro_delta=0., raw_bad=None, saved_bad=None):
    import djai.intro_preparation as IP
    job, arrays, state=B.render_seam(tmp_path,monkeypatch)
    state.update(gain_db=0.,references=[],audits=[])
    def reference(*args,**kwargs):
        result=H.R.review_outro(*args,**kwargs)
        state['gain_db']=kwargs.get('generated_outro_gain',{}).get('gain_db',0.)
        state['references'].append(result)
        return result
    monkeypatch.setattr(D,'load_reference',lambda repo:SimpleNamespace(review_outro=reference))
    def audit(path,frame):
        path=Path(path)
        raw=path.name=='full-raw.wav'
        kind='intro' if frame==705600 else 'outro'
        state['audits'].append((raw,path.name,kind,state['gain_db']))
        delta=intro_delta if kind=='intro' else (-3.-minimum_gain+state['gain_db'] if raw else 0.)
        if raw and kind=='outro' and raw_bad is not None:
            delta=raw_bad
        if not raw and saved_bad==(path.name,kind):
            delta=3.01
        return {'status':'passed_engineering_policy' if type(delta) in (int,float)
            and np.isfinite(delta) and abs(delta)<=3 else 'failed',
            'momentary_delta_lu':delta,'short_term_delta_lu':0.}
    monkeypatch.setattr(IP,'audit_intro_handoff',audit)
    return job,arrays,state


def test_zero_pass_preserves_default_pcm_against_explicit_zero_and_has_no_gain_key(tmp_path,monkeypatch):
    job,arrays,state=setup(tmp_path,monkeypatch,minimum_gain=0.)
    result=D.render_saved(job,tmp_path/'automatic',review_policy='reference_engineering')
    first=state['masters'][-1]['raw'].copy()
    assert result['automatic_outro_level']['status']=='passed_zero_gain'
    assert result['automatic_outro_level']['selected_gain_db']==0.
    assert len(result['automatic_outro_level']['attempts'])==1
    assert 'generated_outro_gain' not in result and 'generated_outro_gain' not in job
    job['generated_outro_gain']={'policy':'generated_outro_copy_gain_v1','gain_db':0.}
    explicit=D.render_saved(job,tmp_path/'explicit',review_policy='reference_engineering')
    assert np.array_equal(first,state['masters'][-1]['raw'])
    assert 'automatic_outro_level' not in explicit


def test_first_passing_tested_gain_preserves_inputs_body_voice_fx_and_one_master(tmp_path,monkeypatch):
    job,arrays,state=setup(tmp_path,monkeypatch)
    before={key:value.tobytes() for key,value in arrays.items()}
    result=D.render_saved(job,tmp_path/'output',review_policy='reference_engineering')
    proof=result['automatic_outro_level']
    assert [row['gain_db'] for row in proof['attempts']]==[0.,.5,1.,1.5,2.]
    assert proof['selected_gain_db']==2. and proof['minimum_passing_tested_gain'] is True
    assert proof['selection_authority']=='runner_full_raw_meter'
    assert all(row['measurement']['momentary_delta_lu'] < -3 for row in proof['attempts'][:-1])
    assert all(row['reference_status']=='passed_reference_engineering_contract' for row in proof['attempts'])
    assert len(state['masters'])==1
    assert all(row['accepted'] is True for row in state['references'])
    assert len(state['references'])==len(proof['attempts'])
    raw=state['masters'][0]['raw']
    assert np.array_equal(raw[705600:1323000],arrays['source'][176400:793800])
    assert before=={key:value.tobytes() for key,value in arrays.items()}
    gain=result['reference_handoff']['generated_outro_gain']
    assert gain['gain_db']==2. and gain['exact_stereo_linked_transform'] is True
    assert gain['saved_vocal_gain_before_global']==gain['source_body_gain_before_global']==1.
    assert gain['intro_bed_and_FX_modified'] is False
    assert result['outro_join']['vocal_component_frames_preserved']==len(arrays['source'])-793800
    assert result['outro_join']['source_vocal_contribution_PCM_sha256']==H.D.pcm_hash(arrays['vocals'][793800:])
    assert proof['fresh_WAV_MP3_both_joins_passed'] is True
    assert set(proof['saved_handoffs'])=={'full.wav','full.mp3'}
    assert all(set(row)=={'intro','outro'} for row in proof['saved_handoffs'].values())
    assert json.loads((tmp_path/'output/REFERENCE-HANDOFF.json').read_text())==result['reference_handoff']
    assert result['musical_acceptance'] is result['professional_audio_review_passed'] is False


@pytest.mark.parametrize('intro_delta',[4.,None])
def test_unresolved_long_intro_keeps_existing_advisory_semantics_without_gain_search(tmp_path,monkeypatch,intro_delta):
    job,arrays,state=setup(tmp_path,monkeypatch,intro_delta=intro_delta)
    result=D.render_saved(job,tmp_path/'unresolved',review_policy='reference_engineering')
    proof=result['automatic_outro_level']
    assert proof['status']=='noteligible_intro_unresolved'
    assert proof['selected_gain_db'] is None and proof['attempts']==[]
    assert proof['minimum_passing_tested_gain'] is False
    assert 'fresh_WAV_MP3_both_joins_passed' not in proof
    assert len(state['masters'])==1 and len(state['references'])==1
    assert result['handoffs']['intro']['momentary_delta_lu']==intro_delta
    assert result['handoff_measurement_role']=='advisory_raw_M_S_statuses_reference_construction_required_before_master'


@pytest.mark.parametrize('route',['legacy','explicit'])
def test_old_legacy_and_explicit_routes_do_not_enter_automatic_measurement(tmp_path,monkeypatch,route):
    job,arrays,state=setup(tmp_path,monkeypatch)
    if route=='explicit':job['generated_outro_gain']={'policy':'generated_outro_copy_gain_v1','gain_db':1.5}
    result=D.render_saved(job,tmp_path/route,review_policy='legacy' if route=='legacy' else 'reference_engineering')
    assert 'automatic_outro_level' not in result
    assert all(not row[0] for row in state['audits'])
    assert len(state['masters'])==1


def test_labelled_entry_only_keeps_its_route_without_automatic_raw_audits(tmp_path,monkeypatch):
    job,arrays,state=setup(tmp_path,monkeypatch)
    report=json.loads(Path(job['rhythm']['path']).read_text())
    grid=D.grid_from_rhythm(report,report['source_sha256'],len(arrays['source']))
    grid.update(grid_policy='local_observed',local_observed_evidence={'software_seam':True})
    labelled={'software_seam':True}
    checks=[]
    component=SimpleNamespace(prepare=lambda *args,**kwargs:(grid,dict(state['cue']),labelled),
        check_unchanged=lambda *args:checks.append(True))
    monkeypatch.setattr(D,'load_ending_component',lambda *args:component)
    monkeypatch.setattr(D,'load_local_grid',lambda:SimpleNamespace(build_local_grid=None))
    monkeypatch.setattr(D,'select_vocal_cue',lambda *args,**kwargs:pytest.fail('labelled route used RMS cue'))
    job['labelled_entry']={'software_seam':True}
    result=D.render_saved(job,tmp_path/'labelled',review_policy='reference_engineering',grid_policy='local_observed')
    assert result['labelled_entry']==labelled and 'automatic_outro_level' not in result
    assert all(not row[0] for row in state['audits'])
    assert len(state['masters'])==1 and len(checks)==2


@pytest.mark.parametrize('bad',[True,float('nan'),float('inf'),None,'-2'])
def test_nonfinite_or_wrong_typed_raw_outro_measurement_refuses_before_master(tmp_path,monkeypatch,bad):
    job,arrays,state=setup(tmp_path,monkeypatch,raw_bad=bad)
    if bad is None:
        import djai.intro_preparation as IP
        previous=IP.audit_intro_handoff
        def missing(path,frame):
            report=previous(path,frame)
            if Path(path).name=='full-raw.wav' and frame!=705600:report['momentary_delta_lu']=None
            return report
        monkeypatch.setattr(IP,'audit_intro_handoff',missing)
    with pytest.raises(ValueError,match='^automatic_outro_raw_measurement_unavailable$'):
        D.render_saved(job,tmp_path/'bad',review_policy='reference_engineering')
    assert state['masters']==[]
    assert not (tmp_path/'bad/export/RESULT.json').exists()
    proof=json.loads((tmp_path/'bad/AUTOMATIC-OUTRO-LEVEL.json').read_text())
    assert proof['status']=='failed_measurement_unavailable' and len(proof['attempts'])==1


def test_unknown_raw_outro_status_refuses_before_trying_a_later_passing_gain(tmp_path,monkeypatch):
    import djai.intro_preparation as IP
    job,arrays,state=setup(tmp_path,monkeypatch,minimum_gain=.5)
    original=IP.audit_intro_handoff
    def audit(path,frame):
        report=original(path,frame)
        if Path(path).name=='full-raw.wav' and frame!=705600 and state['gain_db']==0.:
            report['status']='unknown_window_status'
        return report
    monkeypatch.setattr(IP,'audit_intro_handoff',audit)
    with pytest.raises(ValueError,match='^automatic_outro_raw_measurement_unavailable$'):
        D.render_saved(job,tmp_path/'unknown',review_policy='reference_engineering')
    proof=json.loads((tmp_path/'unknown/AUTOMATIC-OUTRO-LEVEL.json').read_text())
    assert len(proof['attempts'])==1 and proof['attempts'][0]['gain_db']==0.
    assert proof['attempts'][0]['measurement']['status']=='unknown_window_status'
    assert len(state['references'])==1 and state['masters']==[]


def test_all_thirteen_gains_failing_refuse_without_master_or_silent_fallback(tmp_path,monkeypatch):
    job,arrays,state=setup(tmp_path,monkeypatch,minimum_gain=20.)
    with pytest.raises(ValueError,match='^automatic_outro_no_passing_tested_gain$'):
        D.render_saved(job,tmp_path/'none',review_policy='reference_engineering')
    proof=json.loads((tmp_path/'none/AUTOMATIC-OUTRO-LEVEL.json').read_text())
    assert [row['gain_db'] for row in proof['attempts']]==[x/2 for x in range(13)]
    assert proof['selected_gain_db'] is None and proof['minimum_passing_tested_gain'] is False
    assert len(state['references'])==13 and state['masters']==[]


def test_corrupt_candidate_cannot_buy_acceptance_with_a_good_meter(tmp_path,monkeypatch):
    job,arrays,state=setup(tmp_path,monkeypatch)
    original=D.load_adapter
    def adapter(repo,name):
        module=original(repo,name)
        if name!='mvsep-outro-loop':return module
        def assemble(source,vocals,bed,effect,rate,**kwargs):
            result,proof=module.assemble_outro(source,vocals,bed,effect,rate,**kwargs)
            if float(np.max(bed))>.15625:
                result=result.copy();result[kwargs['previous_bar_frame']+47,0]+=.125
            return result,proof
        return SimpleNamespace(analyze_tail=module.analyze_tail,select_tail_entry=module.select_tail_entry,
            assemble_outro=assemble)
    monkeypatch.setattr(D,'load_adapter',adapter)
    with pytest.raises(ValueError,match='^pre_master_reference_handoff_not_accepted$'):
        D.render_saved(job,tmp_path/'corrupt',review_policy='reference_engineering')
    assert state['masters']==[] and len(state['references'])==2
    assert state['references'][-1]['preservation']['whole_reference']['matched'] is False


@pytest.mark.parametrize('format_name,kind',[('full.wav','intro'),('full.wav','outro'),
                                           ('full.mp3','intro'),('full.mp3','outro')])
def test_each_saved_format_and_join_must_pass_after_the_one_master(tmp_path,monkeypatch,format_name,kind):
    job,arrays,state=setup(tmp_path,monkeypatch,saved_bad=(format_name,kind))
    with pytest.raises(ValueError,match='^automatic_outro_saved_handoff_failed$'):
        D.render_saved(job,tmp_path/'saved-bad',review_policy='reference_engineering')
    assert len(state['masters'])==1
    assert not (tmp_path/'saved-bad/export/RESULT.json').exists()


def test_real_FFmpeg_meter_gain_selection_and_saved_formats_preserve_body(tmp_path,monkeypatch):
    import djai.intro_preparation as IP
    import djai.quality as Q
    actual_audit=IP.audit_intro_handoff
    actual_master=Q.master_peak_copy
    actual_loudness=Q.loudness
    actual_info=sf.info
    job,arrays,state=B.render_seam(tmp_path,monkeypatch)
    rate=44100
    phase=np.arange(len(arrays['source']),dtype=np.float64)/rate
    tone=np.sin(2*np.pi*220*phase)
    source_amplitude=np.where(phase<12.,.1,.2)
    arrays['source'][:]=np.repeat((tone*source_amplitude)[:,None],2,axis=1).astype(np.float32)
    arrays['drums'][:]=np.repeat((tone*.0625)[:,None],2,axis=1).astype(np.float32)
    arrays['other'][:]=np.repeat((tone*.03125)[:,None],2,axis=1).astype(np.float32)
    arrays['vocals'][:]=np.repeat((np.sin(2*np.pi*660*phase)*.003)[:,None],2,axis=1).astype(np.float32)
    before={key:value.tobytes() for key,value in arrays.items()}
    monkeypatch.setattr(D,'load_reference',lambda repo:H.R)
    monkeypatch.setattr(IP,'audit_intro_handoff',actual_audit)
    monkeypatch.setattr(Q,'loudness',actual_loudness)
    monkeypatch.setattr(D.sf,'info',actual_info)
    def master(*args,**kwargs):
        state['masters'].append(dict(kwargs=kwargs))
        return actual_master(*args,**kwargs)
    monkeypatch.setattr(Q,'master_peak_copy',master)
    output=tmp_path/'real-meter'
    result=D.render_saved(job,output,review_policy='reference_engineering')
    proof=result['automatic_outro_level']
    assert proof['status']=='passed_selected_gain' and 0.<proof['selected_gain_db']<=6.
    assert any(abs(proof['attempts'][0]['measurement'][key])>3.
        for key in ('momentary_delta_lu','short_term_delta_lu'))
    assert proof['fresh_WAV_MP3_both_joins_passed'] is True
    assert len(state['masters'])==1
    for name in ('full.wav','full.mp3'):
        for kind,frame in [('intro',705600),('outro',1411200)]:
            meter=actual_audit(output/'export'/name,frame)
            assert meter['status']=='passed_engineering_policy'
            assert abs(meter['momentary_delta_lu'])<=3. and abs(meter['short_term_delta_lu'])<=3.
        assert result['exports'][name]['meter']['true_peak_dbfs']<=-3.
    saved,saved_rate=sf.read(output/'export/full.wav',dtype='float32',always_2d=True)
    factor=result['mastering']['applied_gain_linear']
    expected=(arrays['source'][176400:793800].astype(np.float64)*factor).astype(np.float32)
    assert saved_rate==rate and np.array_equal(saved[705600:1323000],expected)
    assert before=={key:value.tobytes() for key,value in arrays.items()}
