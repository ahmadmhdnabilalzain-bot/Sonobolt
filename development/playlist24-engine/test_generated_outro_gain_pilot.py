"""Orchestration/readback controls; fake renderer receipts are not audio-quality proof."""
import copy
import importlib.util
import json
from pathlib import Path
import types

import numpy as np
import pytest
import soundfile as sf


def setup(tmp_path, monkeypatch):
    spec=importlib.util.spec_from_file_location('gain_pilot',Path(__file__).with_name('generated_outro_gain_pilot.py'))
    c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
    for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    common=tmp_path/'prepared/analysis/common';common.mkdir(parents=True)
    original=np.c_[np.linspace(-.4,.4,16000),np.linspace(.3,-.3,16000)].astype('float32')
    roles=('source','drums','bass','other','vocals','guitar','piano')
    for i,role in enumerate(roles):sf.write(common/(role+'.wav'),original if role=='source' else original/(i+1),44100,subtype='FLOAT')
    n={'order':5,'common_frames':16000,'files':{role:{'output_identity':c.R.identity(common/(role+'.wav'))} for role in roles}}
    c.R.save_json(common/'NORMALIZATION-RESULT.json',n)
    grid={'source_sha256':n['files']['source']['output_identity']['sha256'],'downbeat_frames':list(range(0,16001,1000))}
    cue={'cue_source_frame':4000,'onset_frame':3600,'pickup_frames':400,'previous_bar_frame':3000,
        'earlier_voice_guard':{'status':'no_earlier_sustained_activity_found'},'one_bar_pickup_available':True,'word_onset_verified':False}
    donor={'source_start_frame':0,'source_end_frame':8000,'bar_offsets_frames':list(range(0,8001,1000)),'repeat':1}
    construction={'intro_frames':8000,'final_bar_start_frame':7000,'selected_source_bar_offsets_frames':donor['bar_offsets_frames']}
    clocks={}
    for name in ('rhythm','outro_rhythm'):
        path=tmp_path/(name+'.json');c.R.save_json(path,grid);clocks[name]={'path':str(path),'sha256':c.R.identity(path)['sha256']}
    p={'order':5,'source':{'bytes':100,'sha256':'a'*64},'grid':grid,'prior_cue':cue,'prior_donor':donor,'prior_construction':construction,
        'prior_tail_selection':{'entry_frame':13000,'previous_bar_frame':12000},
        'identities':{name:c.R.identity(row['path']) for name,row in clocks.items()},'source_readback':[]}
    job={'inputs':{role:{'path':str(common/(role+'.wav')),'sha256':n['files'][role]['output_identity']['sha256']} for role in roles[:5]},**clocks}
    job['outro_rhythm']['grid_policy']='local_observed';jp=tmp_path/'prepared/JOB.json';pp=tmp_path/'PREFLIGHT.json'
    c.R.save_json(jp,job);c.R.save_json(pp,p);seen=[];cleaned=[]
    monkeypatch.setattr(c.shutil,'disk_usage',lambda _:types.SimpleNamespace(free=4*1024**3))
    monkeypatch.setattr(c.B,'cleanup_owned_intermediates',lambda path:cleaned.append(Path(path).name) or [])
    def execute(job_path,render):
        request=c.read(job_path);seen.append(copy.deepcopy(request));gain_db=request.get('generated_outro_gain',{}).get('gain_db')
        gain=.5/(10**((gain_db or 0)/20));export=render/'export';export.mkdir(parents=True)
        saved=np.zeros((25000,2),dtype='float32');saved[8000:16000]=(original[4000:12000].astype('float64')*gain).astype('float32')
        sf.write(export/'full.wav',saved,44100,subtype='FLOAT');(export/'full.mp3').write_bytes(b'fake mp3 proof fixture')
        for name in ('GRID.json','OUTRO-GRID.json'):c.R.save_json(render/name,grid)
        bed={'sha256':'b'*64,'shape':[8000,2]};gained={'sha256':'c'*64,'shape':[8000,2]}
        reference={'accepted':True,'status':'passed_reference_engineering_contract','policy':'source_bound_observed_grid_handoff_v1_candidate',
            'preservation':{'whole_reference':{'matched':True},'vocal_component_gain_before_global':1.,'vocal_component_retained_through_source_frame':16000,'end_fade_start_frame':20000},
            'prebar_energy':{'passed':True},'inputs_unchanged':True,'clock':{'bed_bar_offsets_frames':list(range(0,8001,1000)),'source_frames':16000},
            'musical_acceptance':False,'professional_qualified':False,'identities':{'bed':bed}}
        q={'status':'rendered_engineering_candidate','review_policy':'reference_engineering','tail_policy':'terminal_endpoint','grid_policy':'local_observed',
            'single_uniform_gain_no_compression':True,'musical_acceptance':False,'professional_audio_review_passed':False,'inputs':{role:n['files'][role]['output_identity'] for role in roles[:5]},
            'source_frames':16000,'sample_rate_hz':44100,'output_frames':25000,'original_body_verified_frames':8000,'cue':cue,'donor':donor,'construction':construction,
            'outro_clock':{'intro_grid_unchanged':True,'events_composited_or_projected':False,'rhythm_identity':p['identities']['outro_rhythm'],
                'intro_rhythm_identity':p['identities']['rhythm'],'grid_identity':c.R.identity(render/'OUTRO-GRID.json')},
            'junction':{'cue_output_frame':8000,'source_cue_frame':4000,'inserted_gap_frames':0,'original_mix_pickup_separate_from_two_stem_base':True,
                'base_before_final_bar_sample_identity':True,'trimmed_preroll_frames':0,'post_cue_PCM_identity_before_uniform_gain':True,
                'source_body_PCM_sha256':'d'*64,'joined_body_PCM_sha256':'d'*64,'source_preroll_start_frame':3000,'preroll_start_output_frame':7000,
                'source_pickup_head_fade_frames':128,'preroll_frames':1000,'melody_entry':{'protected_tail_frames':400,'fade_frames':500,'melody_gain_end':1.}},
            'outro_selection':{'entry_frame':13000,'previous_bar_frame':12000,'complete_original_tail_fits_bed':True,'explicit_diagnostic_override':False,
                'policy':'ending_pulse_terminal_endpoint_v2','policy_version':2},
            'outro_join':{'original_prefix_PCM_identity':True,'vocal_component_gain_before_global':1.,'vocal_component_frames_preserved':4000,
                'vocal_overlap_outro_frames':3000,'inserted_gap_frames':0,'outro_contains_intro_pickup':False,'bed_bar_widths_frames':[1000]*8},
            'reference_handoff':reference,'mastering':{'limiting_or_compression':False,'lufs_normalization':False,'applied_gain_linear':gain,
                'pcm_audit':{'status':'passed_uniform_gain_equivalence','uniform_gain_equivalence':True,'expected_gained_float32_pcm_sha256':'e'*64,
                    'saved_float32_pcm_sha256':'e'*64,'inserted_or_removed_frames':0,'frames':25000,'sample_rate_hz':44100,'channels':2,'gain_linear':gain,
                    'output_file_sha256':c.R.identity(export/'full.wav')['sha256']}},
            'exports':{name:{**c.R.identity(export/name),'meter':{'true_peak_dbfs':-3.2}} for name in ('full.wav','full.mp3')},
            'handoffs':{'intro':{'status':'failed_engineering_policy'},'outro':{'status':'failed_engineering_policy'}},'effect':{},'outro_effect':{},'levels':{}}
        if gain_db is not None:
            g={'policy':'generated_outro_copy_gain_v1','gain_db':gain_db,'gain_linear':10**(gain_db/20),'exact_stereo_linked_transform':True,
                'source_body_gain_before_global':1.,'saved_vocal_gain_before_global':1.,'intro_bed_and_FX_modified':False,
                'one_final_uniform_master_required':True,'automatic_selection':False,'original_bed_identity':bed,'gained_bed_identity':gained}
            q['generated_outro_gain']=g;reference['generated_outro_gain']=g;reference['identities'].update(original_bed=bed,bed=gained)
        c.R.save_json(export/'RESULT.json',q);return 0
    monkeypatch.setattr(c,'execute',execute)
    return c,jp,common/'NORMALIZATION-RESULT.json',pp,seen,cleaned,execute


def test_all_five_trials_continue_after_guard_refusal_and_compare_whole_body_gain(tmp_path,monkeypatch):
    c,jp,npth,pp,seen,cleaned,execute=setup(tmp_path,monkeypatch)
    def one_refusal(job,render):
        if c.read(job).get('generated_outro_gain',{}).get('gain_db')==3.:
            seen.append(c.read(job));return 1
        return execute(job,render)
    monkeypatch.setattr(c,'execute',one_refusal);out=tmp_path/'pilot';result=c.pilot(jp,npth,pp,out)
    assert len(result['trials'])==5 and len(seen)==5 and len(cleaned)==5 and result['status']=='completed_with_refusals'
    assert 'generated_outro_gain' not in seen[0] and [r.get('generated_outro_gain',{}).get('gain_db') for r in seen]==[None,1.5,3.,4.5,6.]
    assert result['trials'][2]['guard_exit_code']==1 and result['trials'][2]['status']=='refused'
    assert result['trials'][1]['whole_body_gain_change_vs_baseline_db']==pytest.approx(-1.5)
    assert result['trials'][4]['whole_body_gain_change_vs_baseline_db']==pytest.approx(-6)
    assert result['automatic_gain_selection'] is False and result['selected_gain'] is None and result['verified_audio_ready'] is True
    assert len(result['verified_audio'])==8 and all(c.R.identity(p)==v for p,v in result['verified_audio'].items())
    assert result['trials'][0]['wet_M_S_advisories']['outro']['status']=='failed_engineering_policy'
    for path in result['verified_audio']:
        trial=Path(path).parent.name;source=out/'trials'/trial/'render/export'/Path(path).name
        assert Path(path).stat().st_ino==source.stat().st_ino
    c2,jp2,npth2,pp2,_,_,_=setup(tmp_path/'all-refused',monkeypatch)
    monkeypatch.setattr(c2,'execute',lambda *args:1)
    refused=c2.pilot(jp2,npth2,pp2,tmp_path/'refused-pilot')
    assert len(refused['trials'])==5 and all(row['status']=='refused' for row in refused['trials'])
    assert refused['verified_audio_ready'] is False and refused['verified_audio']=={}


def test_reference_peak_body_and_source_proofs_are_required_independently(tmp_path,monkeypatch):
    c,jp,npth,pp,seen,cleaned,execute=setup(tmp_path,monkeypatch);n,p=c.read(npth),c.read(pp)
    for index,kind in enumerate(('reference','peak','body','voice')):
        render=tmp_path/f'case{index}/render';execute(jp,render);q=c.read(render/'export/RESULT.json')
        if kind=='reference':q['reference_handoff']['preservation']['whole_reference']['matched']=False
        if kind=='peak':q['exports']['full.mp3']['meter']['true_peak_dbfs']=-2.9
        if kind=='voice':q['outro_join']['vocal_component_gain_before_global']=.8
        if kind=='body':
            samples,rate=sf.read(render/'export/full.wav',dtype='float32',always_2d=True);samples[9000,0]+=.01
            sf.write(render/'export/full.wav',samples,rate,subtype='FLOAT');q['exports']['full.wav'].update(c.R.identity(render/'export/full.wav'))
            q['mastering']['pcm_audit']['output_file_sha256']=q['exports']['full.wav']['sha256']
        (render/'export/RESULT.json').write_text(json.dumps(q)+'\n',encoding='utf8')
        with pytest.raises(ValueError):c.verify(render,n,p,None,npth.parent/'source.wav')
    with (npth.parent/'guitar.wav').open('ab') as stream:stream.write(b'changed')
    with pytest.raises(ValueError,match='common_role_changed'):c.pilot(jp,npth,pp,tmp_path/'must-not-run')
    assert not (tmp_path/'must-not-run').exists()


def test_cleanup_or_atomic_link_failure_never_publishes_that_trial(tmp_path,monkeypatch):
    c,jp,npth,pp,seen,cleaned,execute=setup(tmp_path,monkeypatch)
    def cleanup(case):
        if Path(case).name=='plus-1_5':raise OSError('private text must not enter receipt')
        return []
    monkeypatch.setattr(c.B,'cleanup_owned_intermediates',cleanup);link=c.os.link
    def failed_link(source,dest,**kwargs):
        if 'plus-3' in Path(dest).parts and Path(dest).name=='full.mp3':raise OSError('link failure')
        return link(source,dest,**kwargs)
    monkeypatch.setattr(c.os,'link',failed_link);root=tmp_path/'pilot';result=c.pilot(jp,npth,pp,root)
    assert len(result['trials'])==5 and result['status']=='completed_with_refusals'
    assert not (root/'verified-audio/plus-1_5').exists() and not (root/'verified-audio/plus-3').exists()
    assert (root/'pending/plus-3/full.wav').exists() and len(result['verified_audio'])==6
    assert 'private text' not in json.dumps(result) and result['trials'][1]['cleanup_failure_type']=='OSError'
    monkeypatch.setattr(c,'pilot',lambda *args:result)
    assert c.main(['--job',str(jp),'--normalization',str(npth),'--preflight',str(pp),'--work-root',str(tmp_path/'unused')])==2
