"""Independent retained-analysis admission/orchestration controls, cloud-only.

Synthetic byte files are not recordings. Complete-PCM measurement has a separate
real FLOAT-file control; fake normalizer/renderer seams establish no music claim.
"""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
from types import SimpleNamespace
import numpy as np
import pytest


def load():
    p=Path(__file__).with_name('render_retained_beatthis.py')
    s=importlib.util.spec_from_file_location('independent_retained_beatthis',p)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m


C=load()
FRAMES=20*44100


def put(p,q):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,sort_keys=True),encoding='utf8')


def setup_case(tmp_path,monkeypatch,*,fault=None):
    for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(name,raising=False)
    repo=tmp_path/'repo';engine=repo/'development/playlist24-engine';engine.mkdir(parents=True)
    script=engine/'render_retained_beatthis.py';script.write_bytes(b'# current wrapper source fixture\n');monkeypatch.setattr(C,'__file__',str(script))
    (repo/'src/djai').mkdir(parents=True);(repo/'src/djai/worker.py').write_bytes(b'CURRENT context must not replace historical epochs')
    evidence=tmp_path/'evidence';evidence.mkdir();artifact=tmp_path/'native';artifact.mkdir();(artifact/'original.mp3').write_bytes(b'preserved native recording fixture')
    pins=tmp_path/'pins.json';authority=engine/'RETAINED-BEATTHIS-AUTHORITY.json';work=tmp_path/'case08'
    original={'bytes':33,'sha256':hashlib.sha256(b'independently pinned original').hexdigest()}
    put(pins,{'schema':'playlist24-original-source-pins-v1','files':[{'order':i,**original} for i in range(1,31)]})
    state={'restore':0,'renderer':[],'cleanup':0,'installed_model':0,'clock':0.,'historical_heads':[]}
    seven={role:{'bytes':len(('common-'+role).encode()),'sha256':hashlib.sha256(('common-'+role).encode()).hexdigest()} for role in C.STEMS}
    pcm={role:{'frames':FRAMES,'sample_rate_hz':44100,'channels':2,'PCM_sha256':hashlib.sha256(('PCM-'+role).encode()).hexdigest()} for role in C.STEMS}
    rows={role:{'output_identity':seven[role],'native_geometry':{'frames':FRAMES,'sample_rate_hz':44100,'channels':2},'common_geometry':pcm[role],'input_identity':{'bytes':9,'sha256':'7'*64}} for role in C.STEMS}
    normalized={'status':'seven_common_rate_files_equal_length','order':8,'common_frames':FRAMES,'sample_rate_hz':44100,'channels':2,'files':rows}
    auth={'schema':'retained_beatthis_render_authority_v1','status':'independently_reviewed_retained_analysis','musical_acceptance':False,'professional_audio_review_passed':False,'cases':{'8':{'original':original,'stages':{}}}}
    docs={};paths={};archives={};old_inventory={}
    for stage_name,profile,head in (('intro','final0','d'*40),('outro','small0','e'*40)):
        old_body=('genuine historical '+profile+' fixture').encode();old_sha=hashlib.sha256(old_body).hexdigest()
        old_inventory[profile]={'/original/src/djai/worker.py':old_sha}
        buffer=io.BytesIO()
        with tarfile.open(fileobj=buffer,mode='w') as t:
            info=tarfile.TarInfo('src/djai/worker.py');info.size=len(old_body);t.addfile(info,io.BytesIO(old_body))
        archives[head]=buffer.getvalue()
        cp=C.CHECKPOINTS[profile]
        origin={'run_id':101 if profile=='final0' else 102,'head_sha':head,'run_attempt':1,'run_status':'completed','run_conclusion':'failure','artifact_id':201 if profile=='final0' else 202,'artifact_name':'retained-'+profile,'artifact_bytes':1234,'artifact_sha256':'6'*64,'evidence_prefix':profile}
        stage={'profile':profile,'source_role':'source','origin':origin,'files':{}}
        auth['cases']['8']['stages'][stage_name]=stage
        folder=evidence/profile/'extracted'/'analysis';folder.mkdir(parents=True)
        paths[stage_name]={name:folder/(name+'.txt' if name in ('stdout','stderr') else name+'.json') for name in ('rhythm','normalization','launch','guard','stdout','stderr')}
        paths[stage_name]['stdout'].write_bytes(b'original guarded stdout\n');paths[stage_name]['stderr'].write_bytes(b'')
        rhythm={'status':'complete','backend':'beat_this','producer_module':'djai.intro_rhythm_worker','source_sha256':seven['source']['sha256'],'source_timeline':{'frames':FRAMES,'sample_rate_hz':44100,'channels':2,'method':'native_decoded_frame_count'},'model':dict(cp,code_version='1.1.0'),'analysis':{'rhythm':{'status':'estimated','checkpoint_sha256':cp['sha256'],'method':f'Beat This! {profile}, CPU, no DBN; local checkpoint.','beats_seconds':[.1,.6,1.1],'downbeats_seconds':[.1,1.1]}},'supervision':{'cleanup_complete':True,'implementation_hashes':old_inventory[profile]}}
        launch={'schema':'playlist24-normalized-analysis-launch-v1','status':'normalized_source_bound_rhythm_job_ready','source_identity':seven['source'],'common_frames':FRAMES,'sample_rate_hz':44100,'checkpoint_identity':cp,'worker_cleanup_complete':True,'supervised_worker':'djai.intro_rhythm_worker','beat_count':3,'downbeat_count':2}
        command=['python','-B','development/playlist24-engine/launch.py','--order','8','--source-sha256',original['sha256'],'--source-bytes',str(original['bytes'])]
        if profile=='final0':
            command+=['--checkpoint-profile','final0'];manifest={'bytes':100,'sha256':'5'*64}
            rhythm.update(checkpoint_profile='final0',checkpoint_identity=cp,checkpoint_manifest_identity=manifest)
            rhythm['analysis']['rhythm'].update(checkpoint_profile='final0',checkpoint_bytes=cp['bytes'])
            launch.update(checkpoint_profile='final0',checkpoint_profile_verified=True,checkpoint_manifest_identity=manifest)
        guard={'status':'complete','returncode':0,'source_inventory_unchanged':True,'limits':C.LIMITS,'command':command,'source_hashes_at_launch':old_inventory[profile],'elapsed_seconds':45.,'peak_process_tree_rss_mib':700.,'minimum_sampled_available_memory_mib':1000.,'stdout_sha256':C.identity(paths[stage_name]['stdout'])['sha256'],'stderr_sha256':C.identity(paths[stage_name]['stderr'])['sha256']}
        docs[stage_name]={'rhythm':rhythm,'normalization':copy.deepcopy(normalized),'launch':launch,'guard':guard}
    def seal():
        for name,stage in auth['cases']['8']['stages'].items():
            for label in ('rhythm','normalization','guard'):put(paths[name][label],docs[name][label])
            docs[name]['launch']['rhythm_publication_identity']=C.identity(paths[name]['rhythm']);put(paths[name]['launch'],docs[name]['launch'])
            stage['files']={label:{'member':p.relative_to(evidence/stage['profile']/'extracted').as_posix(),**C.identity(p)} for label,p in paths[name].items()}
        put(authority,auth);state['committed']=authority.read_bytes()
        for stage in auth['cases']['8']['stages'].values():
            o=stage['origin'];put(evidence/o['evidence_prefix']/'ADMISSION.json',{'schema':'playlist24-retained-beatthis-metadata-admission-v1','run':o['run_id'],'head':o['head_sha'],'attempt':1,'artifact_id':o['artifact_id'],'artifact_name':o['artifact_name'],'archive_bytes':o['artifact_bytes'],'archive_sha256':o['artifact_sha256'],'authority_identity':C.identity(authority),'all_members_CRC_verified':True,'all_paths_verified':True,'metadata_only':True})
    seal()
    def git_run(argv,**kw):
        if argv==['git','-C',str(repo),'show','HEAD:development/playlist24-engine/RETAINED-BEATTHIS-AUTHORITY.json']:return SimpleNamespace(stdout=state['committed'])
        assert argv[:4]==['git','-C',str(repo),'archive'] and argv[-1]=='src/djai'
        state['historical_heads'].append(argv[4]);return SimpleNamespace(stdout=archives[argv[4]])
    monkeypatch.setattr(C,'subprocess',SimpleNamespace(run=git_run,PIPE=subprocess.PIPE,DEVNULL=subprocess.DEVNULL))
    monkeypatch.setattr(C,'time',SimpleNamespace(monotonic=lambda:state['clock']))
    monkeypatch.setattr(C,'shutil',SimpleNamespace(disk_usage=lambda p:SimpleNamespace(free=8*1024**3)))
    modules={name:SimpleNamespace() for name in ('launch','normalize','runner','batch_render')}
    for name,module in modules.items():
        p=engine/(name+'.py');p.write_bytes(('# current '+name+' fixture\n').encode());module.__file__=str(p)
    def restore(src,out,**kw):
        state['restore']+=1;assert Path(src)==artifact and kw=={'order':8,'expected_source_sha256':original['sha256'],'expected_source_bytes':original['bytes']}
        out.mkdir(parents=True);p=out/'native.json';put(p,{'synthetic':True});return p,{'synthetic':True}
    def normalize(manifest,out):
        out.mkdir();files={}
        for role in C.STEMS:
            p=out/(role+'.wav');p.write_bytes(('common-'+role).encode());files[role]={'path':str(p),**C.identity(p)}
        put(out/'PRIVATE-COMMON-STEMS.json',{'schema':'playlist24-private-common-stems-v1','order':8,'files':files})
        put(out/'PRIVATE-RENDER-JOB.json',{'inputs':{r:{'path':files[r]['path'],'sha256':files[r]['sha256']} for r in ('source','drums','bass','other','vocals')}})
        put(out/'NORMALIZATION-RESULT.json',normalized)
        answer=copy.deepcopy(normalized)
        if fault=='clock':answer['common_frames']=True
        if fault=='file':(out/'guitar.wav').write_bytes(b'changed seventh stem')
        return answer
    def measure(path,frames,remaining):
        remaining();assert frames==FRAMES;answer=copy.deepcopy(pcm[path.stem])
        if fault=='PCM' and path.stem=='piano':answer['PCM_sha256']='0'*64
        return answer
    def build(report,sha,n,*,grid_policy):
        assert (sha,n,grid_policy)==(seven['source']['sha256'],FRAMES,'local_observed')
        return {'status':'estimated','source_sha256':sha,'sample_rate_hz':44100,'beats_per_bar':4,'local_observed_evidence':{'stage_profile':report['candidate_analysis']['historical_profile']}}
    def render(job,out,**kw):
        state['renderer'].append(copy.deepcopy(job));assert kw=={'review_policy':'reference_engineering','tail_policy':'terminal_endpoint','grid_policy':'local_observed'}
        if fault=='earlier_voice':raise ValueError('earlier_sustained_voice_precedes_supported_local_cue')
        out.mkdir();intro=json.loads(Path(job['rhythm']['path']).read_bytes());tail=json.loads(Path(job['outro_rhythm']['path']).read_bytes())
        assert intro['candidate_analysis']['historical_profile']=='final0' and tail['candidate_analysis']['historical_profile']=='small0'
        put(out/'GRID.json',intro['native_grid']);put(out/'OUTRO-GRID.json',tail['native_grid']);export=out/'export';export.mkdir();exports={}
        for name in ('full.wav','full.mp3'):
            p=export/name;p.write_bytes(('synthetic verified export '+name).encode());exports[name]={**C.identity(p),'meter':{'true_peak_dbfs':-3.2}}
        result={'status':'rendered_engineering_candidate','review_policy':'reference_engineering','tail_policy':'terminal_endpoint','grid_policy':'local_observed','grid_selection':intro['native_grid']['local_observed_evidence'],'grid_publication_identity':C.identity(out/'GRID.json'),'outro_clock':{'rhythm_identity':C.identity(job['outro_rhythm']['path']),'grid_identity':C.identity(out/'OUTRO-GRID.json')},'reference_handoff':{'accepted':True,'status':'passed_reference_engineering_contract'},'inputs':{r:seven[r] for r in job['inputs']},'source_frames':FRAMES,'sample_rate_hz':44100,'single_uniform_gain_no_compression':True,'musical_acceptance':False,'professional_audio_review_passed':False,'vocal_absence_established':False,'exports':exports}
        if fault=='EOF':result['source_frames']-=1
        if fault=='peak':result['exports']['full.wav']['meter']['true_peak_dbfs']=-2.99
        if fault=='NaN':result['exports']['full.mp3']['meter']['true_peak_dbfs']=float('nan')
        if fault=='reference':result['reference_handoff']['accepted']=False
        put(export/'RESULT.json',result)
        if fault=='post_stem':(work/'analysis/common/bass.wav').write_bytes(b'changed input after R')
        if fault=='post_authority':authority.write_bytes(b'changed authority after R')
        if fault=='post_report':paths['outro']['rhythm'].write_bytes(b'changed raw report after R')
        if fault=='post_code':Path(modules['runner'].__file__).write_bytes(b'changed current code after R')
        if fault=='post_rhythm':(work/'OUTRO-RHYTHM.json').write_bytes(b'changed saved clock after R')
        if fault=='export':(export/'full.wav').write_bytes(b'changed export after result')
        if fault=='deadline':state['clock']=600.
        return result
    def cleanup(root):
        assert Path(root)==work;state['cleanup']+=1
        if fault=='cleanup':raise ValueError('https://private.invalid/?key=SECRET')
        removed=[]
        for p in (work/'analysis/common').glob('*.wav'):
            removed.append({'relative_path':p.relative_to(work).as_posix(),**C.identity(p)});p.unlink()
        return removed
    modules['launch'].restore_saved_stems=restore;modules['normalize'].normalize=normalize
    modules['runner'].grid_from_rhythm=build;modules['runner'].render_saved=render
    modules['runner'].failure_details=lambda e:{'reason_code':None,'location':None}
    modules['batch_render'].cleanup_owned_intermediates=cleanup
    monkeypatch.setattr(C,'local',lambda name:modules[name]);monkeypatch.setattr(C,'measure_pcm',measure)
    def installed(*a,**kw):state['installed_model']+=1;raise AssertionError('A retained hypothesis must not require current model installation')
    monkeypatch.setitem(sys.modules,'djai.models',SimpleNamespace(installed_model=installed,install_model=installed))
    return SimpleNamespace(run=lambda:C.render_retained_beatthis(artifact,pins,evidence,authority,work,order=8),repo=repo,state=state,authority=authority,auth=auth,pins=pins,evidence=evidence,work=work,artifact=artifact,docs=docs,paths=paths,seal=seal,seven=seven,normalized=normalized,modules=modules)


def test_committed_authority_and_two_exact_admissions_precede_restore(tmp_path,monkeypatch):
    x=setup_case(tmp_path,monkeypatch);assert C.committed_authority(x.authority,x.repo)==x.auth
    x.authority.write_bytes(b'locally replaced authority')
    with pytest.raises(ValueError,match='not_current'):x.run()
    assert x.state['restore']==0 and x.state['renderer']==[]
    x.seal();p=x.evidence/'small0/ADMISSION.json';q=json.loads(p.read_bytes());q['metadata_only']=False;put(p,q)
    with pytest.raises(ValueError,match='admission_mismatch'):x.run()
    assert x.state['restore']==0
    with pytest.raises(ValueError,match='member_invalid'):C.owned(x.evidence,'../outside.json')


def test_original_guard_source_role_profile_and_historical_epochs_remain_binding(tmp_path,monkeypatch):
    for fault in ('role','profile','epoch','worker_epoch','stream','resource'):
        with monkeypatch.context() as patch:
            x=setup_case(tmp_path/fault,patch);stage=x.auth['cases']['8']['stages']['outro'];docs=x.docs['outro']
            if fault=='role':stage['source_role']='drums'
            elif fault=='profile':docs['guard']['command']+=['--checkpoint-profile','final0']
            elif fault=='epoch':docs['guard']['source_hashes_at_launch']={'/original/src/djai/worker.py':C.identity(x.repo/'src/djai/worker.py')['sha256']}
            elif fault=='worker_epoch':docs['rhythm']['supervision']['implementation_hashes']={'/original/src/djai/worker.py':'0'*64}
            elif fault=='stream':docs['guard']['stdout_sha256']='0'*64
            else:docs['guard']['peak_process_tree_rss_mib']=3072.01
            x.seal()
            with pytest.raises(ValueError):x.run()
            assert x.state['restore']==0 and x.state['renderer']==[]


def test_raw_profile_source_native_counts_and_manifest_must_precede_grid(tmp_path,monkeypatch):
    for fault in ('source','clock','checkpoint','count','manifest'):
        with monkeypatch.context() as patch:
            x=setup_case(tmp_path/fault,patch);stage=x.auth['cases']['8']['stages']['intro'];docs=copy.deepcopy(x.docs['intro'])
            if fault=='source':docs['rhythm']['source_sha256']='0'*64
            elif fault=='clock':docs['rhythm']['source_timeline']['frames']=True
            elif fault=='checkpoint':docs['rhythm']['model']['sha256']='0'*64
            elif fault=='count':docs['launch']['beat_count']+=1
            else:docs['rhythm']['checkpoint_manifest_identity']=docs['launch']['checkpoint_manifest_identity']=None
            calls=[];R=SimpleNamespace(grid_from_rhythm=lambda *a,**kw:calls.append(True))
            with pytest.raises(ValueError):C.rhythm_report(stage,docs,x.seven['source'],FRAMES,R)
            assert calls==[]


def test_complete_FLOAT_PCM_measurement_binds_header_EOF_and_samples(tmp_path):
    import soundfile as sf
    path=tmp_path/'real-float.wav';samples=np.linspace(-.25,.25,128,dtype=np.float32).reshape(64,2)
    sf.write(path,samples,44100,subtype='FLOAT');calls=[]
    answer=C.measure_pcm(path,64,lambda:calls.append(True))
    assert answer=={'frames':64,'sample_rate_hz':44100,'channels':2,'PCM_sha256':hashlib.sha256(np.asarray(samples,dtype='<f4').tobytes()).hexdigest()} and calls
    with pytest.raises(ValueError,match='native_PCM'):C.measure_pcm(path,63,lambda:None)
    sf.write(path,samples,48000,subtype='FLOAT')
    with pytest.raises(ValueError,match='native_PCM'):C.measure_pcm(path,64,lambda:None)
    samples[1,0]=np.nan;sf.write(path,samples,44100,subtype='FLOAT')
    with pytest.raises(ValueError,match='nonfinite'):C.measure_pcm(path,64,lambda:None)


def test_two_historical_profiles_render_once_without_current_model_or_old_cue(tmp_path,monkeypatch):
    x=setup_case(tmp_path,monkeypatch);before=(x.artifact/'original.mp3').read_bytes();answer=x.run()
    assert answer['status']=='rendered_retained_beatthis_engineering_candidate' and len(x.state['renderer'])==1
    assert x.state['historical_heads']==['d'*40,'e'*40] and x.state['installed_model']==0
    assert x.state['restore']==x.state['cleanup']==1 and len(answer['cleanup_removed_replayable_PCM'])==7
    assert (x.artifact/'original.mp3').read_bytes()==before and set(answer['exports'])=={'full.wav','full.mp3'}
    binding=json.loads((x.work/'RETAINED-BEATTHIS-BINDING.json').read_bytes())
    assert set(binding['seven_files'])==set(C.STEMS) and set(binding['seven_whole_PCM'])==set(C.STEMS)
    assert binding['historical_model_installation_not_required'] is True and binding['earliest_vocal_guard_unchanged'] is True
    assert answer['inference_calls']==answer['provider_requests']==0 and answer['musical_acceptance'] is answer['professional_qualified'] is False


def test_seven_input_mismatch_and_earlier_voice_refusal_never_publish_candidate(tmp_path,monkeypatch):
    for fault in ('clock','file','PCM','earlier_voice'):
        with monkeypatch.context() as patch:
            x=setup_case(tmp_path/fault,patch,fault=fault);answer=x.run()
            assert answer['status']=='retained_beatthis_render_refused' and 'exports' not in answer
            assert len(x.state['renderer'])==(1 if fault=='earlier_voice' else 0) and x.state['cleanup']==1
            assert (x.artifact/'original.mp3').is_file()


def test_post_input_stage_code_mutation_and_EOF_peak_reference_export_fail_closed(tmp_path,monkeypatch):
    for fault in ('post_stem','post_authority','post_report','post_code','post_rhythm','EOF','peak','NaN','reference','export'):
        with monkeypatch.context() as patch:
            x=setup_case(tmp_path/fault,patch,fault=fault);answer=x.run()
            assert answer['status']=='retained_beatthis_render_refused' and 'exports' not in answer
            assert len(x.state['renderer'])==x.state['cleanup']==1


def test_credentials_cleanup_and_shared_deadline_do_not_leak_or_claim_acceptance(tmp_path,monkeypatch):
    for fault in ('cleanup','deadline'):
        with monkeypatch.context() as patch:
            x=setup_case(tmp_path/fault,patch,fault=fault);answer=x.run()
            assert answer['status']=='retained_beatthis_render_refused' and answer['phase']==('cleanup' if fault=='cleanup' else 'shared_deadline')
            assert 'private.invalid' not in json.dumps(answer) and 'SECRET' not in json.dumps(answer)
    x=setup_case(tmp_path/'credential',monkeypatch);monkeypatch.setenv('MVSEP_API_KEY','SECRET')
    with pytest.raises(ValueError,match='credentials_forbidden'):x.run()
    assert x.state['restore']==0 and x.state['renderer']==[]
