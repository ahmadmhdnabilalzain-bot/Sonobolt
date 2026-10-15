"""Independent synthetic trust-boundary controls; execute only on cloud CI.

Byte fixtures are not recordings. Renderer/decoder seams test orchestration,
not acoustic accuracy, listening quality or professional acceptance.
"""
import copy
from contextlib import nullcontext
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import sys
import pytest


def load():
    path=Path(__file__).with_name('render_demixed_retained.py')
    spec=importlib.util.spec_from_file_location('independent_retained_demixed_adapter',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


C=load()


def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,sort_keys=True),encoding='utf8')


def setup_case(tmp_path,monkeypatch,*,fault=None):
    for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(name,raising=False)
    repo=tmp_path/'repo';engine=repo/'development/playlist24-engine';engine.mkdir(parents=True)
    adapter=engine/'render_demixed_retained.py';adapter.write_bytes(b'# source identity fixture\n')
    monkeypatch.setattr(C,'__file__',str(adapter))
    src=repo/'src/djai';src.mkdir(parents=True);(src/'observed.py').write_bytes(b'# fixed canonical fixture\n')
    native=tmp_path/'native-artifact';native.mkdir();(native/'preserved.mp3').write_bytes(b'preserved native bytes')
    diagnostic=tmp_path/'diagnostic';diagnostic.mkdir();case=diagnostic/'case12';case.mkdir()
    work=tmp_path/'render-case';pins=tmp_path/'pins.json';authority=engine/'DEMIXED-RENDER-EVIDENCE.json';admission=tmp_path/'ADMISSION.json'
    state=dict(renderer_calls=[],restore_calls=0,cleanup_calls=0,clock=0.,fault=fault)
    frames=20*44100;grid={'status':'synthetic_observed_grid','source_sha256':'filled_below','sample_rate_hz':44100,'local_observed_evidence':{'fixture':True}}
    cue={'status':'synthetic_returned_cue','cue_frame':10000,'pickup_frames':500}
    peaks={'beats_seconds':[0.,.5,1.],'downbeats_seconds':[0.]}
    modules={name:SimpleNamespace() for name in ('launch','normalize','diagnose_demixed','runner','batch_render')}
    for name,module in modules.items():
        f=engine/(name+'.py');f.write_bytes(('# fixed '+name+' source fixture\n').encode());module.__file__=str(f)
    identities={role:{'bytes':len(('whole-common-'+role).encode()),'sha256':hashlib.sha256(('whole-common-'+role).encode()).hexdigest()} for role in C.STEMS}
    original={'bytes':23,'sha256':hashlib.sha256(b'original native fixture').hexdigest()}
    put(pins,{'schema':'playlist24-original-source-pins-v1','files':[{'order':n,**original} for n in range(1,31)]})
    pcm={role:{'frames':frames,'sample_rate_hz':44100,'channels':2,'PCM_sha256':hashlib.sha256(('PCM-'+role).encode()).hexdigest()} for role in C.STEMS}
    rows={role:{'output_identity':identities[role],'input_identity':{'bytes':10,'sha256':'1'*64},'native_geometry':{'frames':frames,'sample_rate_hz':44100,'channels':2}} for role in C.STEMS}
    normalized={'status':'seven_common_rate_files_equal_length','order':12,'common_frames':frames,'sample_rate_hz':44100,'channels':2,'files':rows}
    put(case/'analysis/common/NORMALIZATION-RESULT.json',normalized)
    grid['source_sha256']=identities['source']['sha256']
    inputs={'schema':'demixed_seven_native_common_inputs_v1','order':12,'files':identities,'whole_PCM':pcm,'original_source_identity':original,'normalized_result_identity':C.identity(case/'analysis/common/NORMALIZATION-RESULT.json')}
    post={'checkpoint':C.CHECKPOINT,'code_provenance':{name:C.identity(m.__file__) for name,m in modules.items()},'installed_dependency_versions':{n:'fixture-v1' for n in ('librosa','numpy','scipy','soundfile','torch')},'source_identity':identities['source']}
    put(case/'POSTERIOR.json',post);put(case/'INPUTS.json',inputs);put(case/'FEATURES.json',{'synthetic':True});put(case/'PEAK-HYPOTHESIS.json',peaks)
    (case/'RAW-LOGITS.npy').write_bytes(b'inert NPY byte fixture; separate control validates actual arrays')
    (case/'PROBABILITIES.npy').write_bytes(b'inert NPY byte fixture; separate control validates actual arrays')
    selected={'status':'cue_estimate_returned_not_accepted','grid':grid,'cue':cue,'musical_acceptance':False,'refusal_diagnostics':[]}
    put(case/'DEMIXED-local_observed-CUE.json',selected)
    put(case/'CUE-COMPARISON.json',{'demixed_local_observed':{'status':selected['status'],'report_identity':C.identity(case/'DEMIXED-local_observed-CUE.json')}})
    result={'schema':'playlist24_demixed_diagnostic_v1','status':'demixed_diagnostic_complete','order':12,'checkpoint':C.CHECKPOINT,'renderer_activation':False,'musical_acceptance':False,'professional_qualified':False,'posterior_identity':C.identity(case/'POSTERIOR.json'),'cue_comparison_identity':C.identity(case/'CUE-COMPARISON.json'),'shared_case_allowance_seconds':600,'memory_mib':3072,'model_downloads_during_case':0,'provider_requests':0,'audio_exports':0,'source_identity':identities['source'],'native_frames':frames,'sample_rate_hz':44100}
    put(case/'DEMIXED-RESULT.json',result)
    guardroot=diagnostic/'guard';guardroot.mkdir();(guardroot/'stdout.txt').write_bytes(b'actual original stdout fixture\n');(guardroot/'stderr.txt').write_bytes(b'')
    guard={'status':'complete','returncode':0,'source_inventory_unchanged':True,'limits':C.LIMITS,'command':['python','-B','development/playlist24-engine/diagnose_demixed.py','--order','12'],'source_hashes_at_launch':{'/workspaces/repo/src/djai/observed.py':C.identity(src/'observed.py')['sha256']},'elapsed_seconds':42.,'peak_process_tree_rss_mib':800.,'minimum_sampled_available_memory_mib':1000.,'stdout_sha256':C.identity(guardroot/'stdout.txt')['sha256'],'stderr_sha256':C.identity(guardroot/'stderr.txt')['sha256']}
    put(guardroot/'result.json',guard)
    actual={'run_id':91,'run_attempt':1,'head_sha':'a'*40,'run_status':'completed','run_conclusion':'success','artifact_id':92,'artifact_name':'synthetic-evidence-only','artifact_bytes':123,'artifact_sha256':'b'*64}
    auth={'schema':'playlist24-retained-demixed-render-evidence-v1','status':'independently_reviewed_actual_diagnostic','musical_acceptance':False,'professional_audio_review_passed':False,'actual':actual,'cases':{'12':{'directory':'case12','authorized_grid_policy':'local_observed','files':{},'guard':{'result':'guard/result.json','stdout':'guard/stdout.txt','stderr':'guard/stderr.txt'}}}}
    def seal():
        a=auth['cases']['12'];a['files']={p.relative_to(diagnostic).as_posix():C.identity(p) for p in diagnostic.rglob('*') if p.is_file()}
        put(authority,auth);state['committed_authority']=authority.read_bytes()
        put(admission,{'schema':'playlist24-fixed-demixed-artifact-v1','run':actual['run_id'],'head':actual['head_sha'],'attempt':1,'artifact_id':92,'artifact_name':actual['artifact_name'],'archive_bytes':123,'archive_sha256':actual['artifact_sha256'],'authority_identity':C.identity(authority),'all_members_CRC_verified':True,'all_paths_verified':True,'extracted_evidence_only_no_audio_or_model':True})
    seal()
    def git_run(argv,**kw):
        assert argv==['git','-C',str(repo),'show','HEAD:development/playlist24-engine/DEMIXED-RENDER-EVIDENCE.json']
        return SimpleNamespace(stdout=state['committed_authority'])
    monkeypatch.setattr(C,'subprocess',SimpleNamespace(run=git_run,PIPE=subprocess.PIPE,DEVNULL=subprocess.DEVNULL))
    monkeypatch.setattr(C,'time',SimpleNamespace(monotonic=lambda:state['clock']))
    monkeypatch.setattr(C,'shutil',SimpleNamespace(disk_usage=lambda p:SimpleNamespace(free=8*1024**3)))
    monkeypatch.setattr(importlib.metadata,'version',lambda name:'fixture-v1')
    def restore(root,out,**kw):
        state['restore_calls']+=1;assert Path(root)==native and kw=={'order':12,'expected_source_sha256':original['sha256'],'expected_source_bytes':original['bytes']}
        out.mkdir(parents=True);m=out/'native-manifest.json';put(m,{'inert':True});return m,{'inert':True}
    def normalize(manifest,out):
        out.mkdir();files={}
        for role in C.STEMS:
            p=out/(role+'.wav');p.write_bytes(('whole-common-'+role).encode());files[role]={'path':str(p),**C.identity(p)}
        put(out/'PRIVATE-COMMON-STEMS.json',{'schema':'playlist24-private-common-stems-v1','order':12,'files':files})
        put(out/'PRIVATE-RENDER-JOB.json',{'inputs':{role:{'path':files[role]['path'],'sha256':files[role]['sha256']} for role in ('source','drums','bass','other','vocals')}})
        put(out/'NORMALIZATION-RESULT.json',normalized)
        answer=copy.deepcopy(normalized)
        if fault=='clock':answer['common_frames']=True
        if fault=='native_file':(out/'guitar.wav').write_bytes(b'tampered seventh real role')
        return answer
    def measure(path,frames_arg,remaining):
        remaining();assert frames_arg==frames
        answer=copy.deepcopy(pcm[path.stem])
        if fault=='PCM' and path.stem=='piano':answer['PCM_sha256']='0'*64
        return answer
    def renderer(job,out,**kw):
        state['renderer_calls'].append(copy.deepcopy(kw));assert kw=={'review_policy':'reference_engineering','tail_policy':'terminal_endpoint','grid_policy':'local_observed'}
        out.mkdir();put(out/'GRID.json',grid);put(out/'CUE.json',cue);export=out/'export';export.mkdir()
        exports={}
        for name in ('full.wav','full.mp3'):
            p=export/name;p.write_bytes(('verified synthetic export '+name).encode());exports[name]={**C.identity(p),'meter':{'true_peak_dbfs':-3.2}}
        report={'status':'rendered_engineering_candidate','review_policy':'reference_engineering','tail_policy':'terminal_endpoint','grid_policy':'local_observed','grid_selection':grid['local_observed_evidence'],'grid_publication_identity':C.identity(out/'GRID.json'),'reference_handoff':{'accepted':True,'status':'passed_reference_engineering_contract'},'inputs':{role:identities[role] for role in job['inputs']},'source_frames':frames,'sample_rate_hz':44100,'single_uniform_gain_no_compression':True,'musical_acceptance':False,'professional_audio_review_passed':False,'vocal_absence_established':False,'exports':exports}
        if fault=='peak_NaN':report['exports']['full.mp3']['meter']['true_peak_dbfs']=float('nan')
        if fault=='peak_high':report['exports']['full.wav']['meter']['true_peak_dbfs']=-2.99
        if fault=='master_flag':report['single_uniform_gain_no_compression']=False
        if fault=='musical_claim':report['musical_acceptance']=True
        if fault=='reference_reject':report['reference_handoff']['accepted']=False
        put(export/'RESULT.json',report)
        if fault=='export_bytes':(export/'full.wav').write_bytes(b'post report export replacement')
        if fault=='post_stem':(work/'analysis/common/bass.wav').write_bytes(b'post renderer changed stem')
        if fault=='post_authority':authority.write_bytes(b'post renderer changed authority')
        if fault=='post_evidence':(case/'INPUTS.json').write_bytes(b'post renderer evidence mutation')
        if fault=='post_code':Path(modules['runner'].__file__).write_bytes(b'post renderer code mutation')
        if fault=='post_rhythm':(work/'RHYTHM.json').write_bytes(b'post renderer rhythm mutation')
        if fault=='deadline':state['clock']=600.
        return report
    def cleanup(root):
        assert Path(root)==work;state['cleanup_calls']+=1
        if fault=='cleanup':raise ValueError('https://private.invalid/secret-capability')
        removed=[]
        for p in (work/'analysis/common').glob('*.wav'):
            removed.append({'relative_path':p.relative_to(work).as_posix(),**C.identity(p)});p.unlink()
        return removed
    modules['launch'].restore_saved_stems=restore;modules['normalize'].normalize=normalize
    modules['diagnose_demixed'].offline=nullcontext;modules['diagnose_demixed'].measure_pcm=measure
    modules['runner'].grid_from_rhythm=lambda report,sha,n,**kw:copy.deepcopy(grid)
    modules['runner'].select_vocal_cue=lambda vocals,g:dict(cue,extra=True) if fault=='cue' else copy.deepcopy(cue)
    modules['runner'].render_saved=renderer;modules['batch_render'].cleanup_owned_intermediates=cleanup
    monkeypatch.setattr(C,'local',lambda name:modules[name])
    monkeypatch.setattr(C,'retained_hypothesis',lambda paths,docs,n,D:copy.deepcopy(peaks))
    monkeypatch.setitem(sys.modules,'soundfile',SimpleNamespace(read=lambda *a,**kw:(SimpleNamespace(shape=(frames,2)),44100)))
    def run():return C.render_retained(native,pins,diagnostic,admission,authority,work,order=12)
    return SimpleNamespace(run=run,state=state,repo=repo,native=native,diagnostic=diagnostic,case=case,work=work,pins=pins,authority=authority,admission=admission,auth=auth,seal=seal,guard=guard,guardroot=guardroot,modules=modules,grid=grid,cue=cue)


def test_committed_authority_requires_exact_Git_blob_and_false_claims(tmp_path,monkeypatch):
    x=setup_case(tmp_path,monkeypatch)
    assert C.committed_authority(x.authority,x.repo)==x.auth
    put(x.authority,dict(x.auth,musical_acceptance=True))
    with pytest.raises(ValueError,match='differs_from_current_commit'):C.committed_authority(x.authority,x.repo)
    x.state['committed_authority']=x.authority.read_bytes()
    with pytest.raises(ValueError,match='schema_invalid'):C.committed_authority(x.authority,x.repo)
    with pytest.raises(ValueError,match='relative_path_invalid'):C.owned(x.diagnostic,'../outside.json')
    (x.diagnostic/'alias').symlink_to(x.case,target_is_directory=True)
    with pytest.raises(ValueError,match='symlink_path_forbidden'):C.owned(x.diagnostic,'alias/INPUTS.json')
    monkeypatch.setenv('GH_TOKEN','injected credential must not reach renderer')
    with pytest.raises(ValueError,match='credentials_must_not_be_injected'):x.run()
    assert x.state['renderer_calls']==[] and x.state['restore_calls']==0


def test_original_guard_and_local_cue_are_required_before_restore(tmp_path,monkeypatch):
    for fault in ('returncode','command','source','resource','stream','cue'):
        with monkeypatch.context() as patch:
            x=setup_case(tmp_path/fault,patch)
            if fault=='returncode':x.guard['returncode']=True
            elif fault=='command':x.guard['command'][-1]='17'
            elif fault=='source':x.guard['source_hashes_at_launch']['/workspaces/repo/src/djai/observed.py']='0'*64
            elif fault=='resource':x.guard['elapsed_seconds']=600.001
            elif fault=='stream':x.guard['stdout_sha256']='0'*64
            else:
                p=x.case/'DEMIXED-local_observed-CUE.json';q=json.loads(p.read_bytes());q['status']='cue_estimator_refused';put(p,q)
            put(x.guardroot/'result.json',x.guard);x.seal()
            with pytest.raises(ValueError):x.run()
            assert x.state['restore_calls']==0 and x.state['renderer_calls']==[]


def test_retained_arrays_require_exact_native_feature_clock_sigmoid_and_peaks(tmp_path):
    import numpy as np
    import torch
    frames=44100;D=SimpleNamespace(FFT=4096,HOP=1024,STREAMS=(('v',),('p',),('d',),('b',),('o','g')))
    D.vendor_evidence=lambda:{'fixed':'publisher-source'}
    D.peak_hypothesis=lambda probabilities,n:{'observed':float(probabilities[0,0]),'native_frames':n}
    count=(frames+D.FFT)//D.HOP+1
    raw=np.linspace(-2,2,count*2,dtype=np.float32).reshape(count,2);prob=torch.from_numpy(raw.copy()).sigmoid().numpy()
    paths={name:tmp_path/name for name in ('RAW-LOGITS.npy','PROBABILITIES.npy')}
    for name,value in zip(paths,(raw,prob)):
        with paths[name].open('wb') as f:np.save(f,value,allow_pickle=False)
    clock={'output_offset_correction_applied':False,'publisher_activation_native_frame':'k*1024'}
    post={'schema':'demixed_raw_posterior_diagnostic_v1','shape':[count,2],'native_frames':frames,'native_rate_hz':44100,'logits_identity':C.identity(paths['RAW-LOGITS.npy']),'probabilities_identity':C.identity(paths['PROBABILITIES.npy']),'raw_float32_logits_sha256':hashlib.sha256(np.asarray(raw,dtype='<f4').tobytes()).hexdigest(),'clock':clock,'vendor':D.vendor_evidence()}
    feature={'shape':[5,count,128],'FFT':4096,'hop':1024,'center_argument':False,'explicit_zero_pad_each_side':4096,'complex_stereo_mean_before_magnitude_squared':True,'stream_roles':[list(x) for x in D.STREAMS],'clock':clock}
    docs={'POSTERIOR.json':post,'FEATURES.json':feature,'PEAK-HYPOTHESIS.json':D.peak_hypothesis(prob,frames)}
    assert C.retained_hypothesis(paths,docs,frames,D)==docs['PEAK-HYPOTHESIS.json']
    changed=copy.deepcopy(docs);changed['POSTERIOR.json']['native_frames']+=1
    with pytest.raises(ValueError,match='native_feature'):C.retained_hypothesis(paths,changed,frames,D)
    changed=copy.deepcopy(docs);changed['FEATURES.json']['clock']['output_offset_correction_applied']=True
    with pytest.raises(ValueError,match='native_feature'):C.retained_hypothesis(paths,changed,frames,D)
    prob[0,0]=np.nextafter(prob[0,0],np.float32(1.))
    with paths['PROBABILITIES.npy'].open('wb') as f:np.save(f,prob,allow_pickle=False)
    docs['POSTERIOR.json']['probabilities_identity']=C.identity(paths['PROBABILITIES.npy'])
    with pytest.raises(ValueError,match='exact_recorded_sigmoid'):C.retained_hypothesis(paths,docs,frames,D)


def test_connected_candidate_calls_unchanged_renderer_once_and_cleans_seven_PCM(tmp_path,monkeypatch):
    x=setup_case(tmp_path,monkeypatch);before=(x.native/'preserved.mp3').read_bytes()
    answer=x.run()
    assert answer['status']=='rendered_retained_demixed_engineering_candidate'
    assert x.state['renderer_calls']==[{'review_policy':'reference_engineering','tail_policy':'terminal_endpoint','grid_policy':'local_observed'}]
    assert x.state['restore_calls']==x.state['cleanup_calls']==1 and len(answer['cleanup_removed_replayable_PCM'])==7
    assert (x.native/'preserved.mp3').read_bytes()==before and not list((x.work/'analysis/common').glob('*.wav'))
    assert set(answer['exports'])=={'full.wav','full.mp3'}
    assert answer['inference_calls']==answer['provider_requests']==0
    assert answer['musical_acceptance'] is answer['professional_qualified'] is answer['BeatThis_supervision_claimed'] is False
    binding=json.loads((x.work/'DEMIXED-RENDER-BINDING.json').read_bytes())
    assert set(binding['seven_files'])==set(C.STEMS) and set(binding['seven_whole_PCM'])==set(C.STEMS)
    assert binding['actual']==x.auth['actual']


def test_seven_role_PCM_clock_source_or_cue_refusal_never_calls_renderer(tmp_path,monkeypatch):
    for fault in ('clock','native_file','PCM','cue','original'):
        with monkeypatch.context() as patch:
            x=setup_case(tmp_path/fault,patch,fault=fault)
            if fault=='original':
                q=json.loads(x.pins.read_bytes());q['files'][11]['sha256']='0'*64;put(x.pins,q)
            answer=x.run()
            assert answer['status']=='retained_demixed_render_refused' and x.state['renderer_calls']==[]
            assert x.state['cleanup_calls']==1 and (x.native/'preserved.mp3').is_file()
            assert 'private.invalid' not in json.dumps(answer)


def test_post_renderer_stem_evidence_authority_code_and_rhythm_mutations_refuse(tmp_path,monkeypatch):
    for fault in ('post_stem','post_authority','post_evidence','post_code','post_rhythm'):
        with monkeypatch.context() as patch:
            x=setup_case(tmp_path/fault,patch,fault=fault);answer=x.run()
            assert answer['status']=='retained_demixed_render_refused' and answer['phase']=='final_bindings'
            assert len(x.state['renderer_calls'])==1 and x.state['cleanup_calls']==1
            assert (x.native/'preserved.mp3').is_file() and 'exports' not in answer


def test_export_peak_identity_reference_and_uniform_gain_contracts_fail_closed(tmp_path,monkeypatch):
    for fault in ('peak_NaN','peak_high','export_bytes','master_flag','musical_claim','reference_reject'):
        with monkeypatch.context() as patch:
            x=setup_case(tmp_path/fault,patch,fault=fault);answer=x.run()
            assert answer['status']=='retained_demixed_render_refused' and len(x.state['renderer_calls'])==1
            assert 'exports' not in answer and x.state['cleanup_calls']==1


def test_cleanup_or_shared_deadline_overrides_candidate_without_private_exception(tmp_path,monkeypatch):
    for fault in ('cleanup','deadline'):
        with monkeypatch.context() as patch:
            x=setup_case(tmp_path/fault,patch,fault=fault);answer=x.run()
            assert answer['status']=='retained_demixed_render_refused' and len(x.state['renderer_calls'])==1
            assert answer['phase']==('cleanup' if fault=='cleanup' else 'shared_deadline')
            assert 'private.invalid' not in json.dumps(answer) and 'secret-capability' not in json.dumps(answer)
            assert (x.native/'preserved.mp3').is_file()
