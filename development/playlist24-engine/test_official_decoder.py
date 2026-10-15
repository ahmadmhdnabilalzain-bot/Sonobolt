"""Independent software controls for nonadmitting official decoder hypotheses."""
import copy
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import numpy as np
import pytest

def load():
    p=Path(__file__).with_name('diagnose_official_decoder.py')
    s=importlib.util.spec_from_file_location('controlled_official_decoder',p)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def test_joint_is_exact_publisher_arithmetic_without_sigmoid_or_epsilon():
    m=load();p=np.array([[.9,.2],[.1,.8],[0,0],[1,1]],dtype=np.float32)
    before=p.copy();actual=m.joint_probabilities(p)
    expected=np.column_stack((np.maximum(p[:,0]-p[:,1],np.zeros(len(p))),p[:,1]))
    assert np.array_equal(actual,expected) and actual.dtype==np.float64
    assert np.array_equal(p,before) and actual[2].tolist()==[0,0]
    for bad in (p.astype('float64'),p[:,0],np.empty((0,2),dtype='float32'),
                np.array([[np.nan,0]],dtype='float32'),np.array([[1.01,0]],dtype='float32')):
        with pytest.raises(ValueError):m.joint_probabilities(bad)

def test_two_real_processor_interfaces_use_exact_distinct_inputs_and_parameters(monkeypatch):
    m=load();calls=[];p=np.array([[.7,.2],[.4,.5]],dtype='float32')
    class Beat:
        def __init__(self,**kw):calls.append(('beat_config',kw))
        def __call__(self,value):calls.append(('beat_input',value.copy()));return np.array([0.,.5])
    class Down:
        def __init__(self,**kw):calls.append(('down_config',kw))
        def __call__(self,value):calls.append(('down_input',value.copy()));return np.array([[.1,1.],[.6,2.]])
    monkeypatch.setitem(sys.modules,'madmom_infer.features.beats',SimpleNamespace(DBNBeatTrackingProcessor=Beat))
    monkeypatch.setitem(sys.modules,'madmom_infer.features.downbeats',SimpleNamespace(DBNDownBeatTrackingProcessor=Down))
    beat,down=m.decode_pair(p)
    expected=dict(min_bpm=55.,max_bpm=215.,fps=44100/1024,transition_lambda=100,observation_lambda=6,num_tempi=None,threshold=.2)
    assert calls[0]==('beat_config',expected) and calls[1]==('down_config',dict(expected,beats_per_bar=[3,4]))
    assert np.array_equal(calls[2][1],p[:,0]) and np.array_equal(calls[3][1],m.joint_probabilities(p))
    assert beat.tolist()==[0.,.5] and down.tolist()==[[.1,1.],[.6,2.]]

def test_native_events_keep_both_original_outputs_and_never_claim_observed_or_equal():
    m=load();p=np.full((100,2),.4,dtype='float32')
    result=m.decoded_hypotheses(np.array([-.1,.1,.6,1.1]),np.array([[0.,1.],[.5,2.],[1.,3.]]),p,44100)
    assert result['beat_only_decoder']['all_returned_seconds']==[-.1,.1,.6,1.1]
    assert result['beat_only_decoder']['native_seconds']==[.1,.6]
    assert result['joint_downbeat_decoder']['native_time_position_rows']==[[0.,1.],[.5,2.]]
    assert result['joint_downbeat_decoder']['native_out_of_range_count']==1
    assert result['beat_only_decoder']['native_out_of_range_count']==2
    assert result['output_offset_seconds']==0 and result['activation_fps']==44100/1024
    assert result['separate_decoders_forced_equal'] is False
    assert result['inferred_tempo_and_meter_constrained'] is True
    assert all(result[k] is False for k in ('observed_events','renderer_admission_authority','musical_acceptance','professional_qualified','activation'))
    for bad in (np.array([[0.,5.]]),np.array([[0.,1.],[0.,2.]]),np.array([[np.nan,1.]])):
        with pytest.raises(ValueError):m.decoded_hypotheses(np.array([.1]),bad,p,44100)

def test_hypothetical_associations_stay_separate_and_both_success_and_refusal_nonadmitting():
    m=load();p=np.full((100,2),.4,dtype='float32')
    h=m.decoded_hypotheses(np.array([.1,.6]),np.array([[0.,1.],[.5,2.]]),p,44100)
    seen=[];mask=np.array([True,False],dtype=bool)
    def grid(report,*args,**kw):
        seen.append(copy.deepcopy(report['analysis']['rhythm']));return {'test':len(seen)}
    def replay(actual_mask,actual_grid,*args):
        assert actual_mask is mask
        if actual_grid['test']==2:raise ValueError('earlier_voice')
        return {'cue_frame':17}
    outcomes=m.hypothetical_replay(h,mask,44100,44100,1.,.1,SimpleNamespace(grid_from_rhythm=grid),replay,'a'*64,{'earlier_voice'})
    assert seen[0]['beats_seconds']==[.1,.6] and seen[1]['beats_seconds']==[0.,.5]
    assert outcomes[0]['status']=='mechanistic_cue_returned_nonadmitting'
    assert outcomes[1]['status']=='mechanistic_cue_refused' and outcomes[1]['reason_code']=='earlier_voice'
    for row in outcomes:
        assert row['original_failures_waived'] is False and row['renderer_admission_authority'] is False
        assert row['observed_events'] is row['activation'] is row['musical_acceptance'] is False

def original_guard_fixture(m):
    guard={'status':'complete','returncode':0,'source_inventory_unchanged':True,
      'limits':dict(process_tree_mib=3072,available_floor_mib=256,deadline_seconds=600,minimum_launch_mib=1536),
      'command':['python','-B','development/playlist24-engine/diagnose_demixed.py','--order','12'],
      'source_hashes_at_launch':{'original/context':'digest'},'elapsed_seconds':1.,
      'peak_process_tree_rss_mib':128.,'minimum_sampled_available_memory_mib':1024.,
      'stdout_sha256':m.identity(b'original')['sha256'],'stderr_sha256':m.identity(b'')['sha256']}
    return guard

def test_original_guard_keeps_resource_source_command_stream_and_boolean_boundaries():
    m=load();W=SimpleNamespace(guard_inventory=lambda x:x,canonical_inventory=lambda repo:{'original/context':'digest'})
    for fault in (None,'status','bool_exit','limits','source','order','stream','memory'):
        g=original_guard_fixture(m)
        if fault=='status':g['status']='failed'
        if fault=='bool_exit':g['returncode']=False
        if fault=='limits':g['limits']['deadline_seconds']=601
        if fault=='source':g['source_hashes_at_launch']={'current/context':'digest'}
        if fault=='order':g['command'][-1]='17'
        if fault=='stream':g['stdout_sha256']='0'*64
        if fault=='memory':g['peak_process_tree_rss_mib']=3073
        raw=json.dumps(g).encode();files={'g/result.json':raw,'g/stdout.txt':b'original','g/stderr.txt':b''}
        config={'original_guards':{'12':dict(member='g/result.json',**m.identity(raw))}}
        archive=SimpleNamespace(read=lambda name:files[name])
        if fault:
            with pytest.raises(ValueError):m.original_guard(archive,config,12,W,Path('.'))
        else:assert m.original_guard(archive,config,12,W,Path('.'))['guard_complete_zero_exit'] is True

def diagnostic_fixture(tmp_path,monkeypatch):
    from contextlib import nullcontext
    m=load();repo=tmp_path/'repo';here=repo/'development/playlist24-engine';here.mkdir(parents=True)
    source=here/'diagnose_official_decoder.py';source.write_bytes(Path(m.__file__).read_bytes());m.__file__=str(source)
    reuse='development/playlist24-engine/runner.py';(repo/reuse).write_bytes(b'old analysis context retained\n')
    archive_path=tmp_path/'archive.zip';archive_path.write_bytes(b'fixed reviewed archive')
    frames=44100*8;P=np.full(((frames+4096)//1024+1,2),.4,dtype=np.float32);buffer=io.BytesIO();np.save(buffer,P,allow_pickle=False)
    raw=buffer.getvalue();pin={'bytes':123,'sha256':'a'*64};roles=('source','vocals','drums','bass','piano','guitar','other')
    inputs={'files':{x:pin for x in roles},'whole_PCM':{x:dict(frames=frames,sample_rate_hz=44100,channels=2) for x in roles}}
    post=dict(native_frames=frames,native_rate_hz=44100,source_identity=pin,code_provenance={'original':'context'},probabilities_identity=m.identity(raw))
    diagnostic={'active_window_runs':[[0,160]]};reference={'status':'cue_estimator_refused','refusal_diagnostics':[diagnostic]}
    original={'status':'cue_estimator_refused','refusal_diagnostics':[diagnostic],'reason_code':'earlier_voice'}
    base='_temp/demixed-comparisons/12/';guard=original_guard_fixture(m);guard_raw=json.dumps(guard).encode()
    files={base+n:json.dumps(v).encode() for n,v in [('INPUTS.json',inputs),('POSTERIOR.json',post),('REFERENCE-CUE.json',reference),('DEMIXED-local_observed-CUE.json',original)]}
    files.update({base+'PROBABILITIES.npy':raw,'g/result.json':guard_raw,'g/stdout.txt':b'original','g/stderr.txt':b''})
    state={'archive_closed':0,'decode_calls':0,'compatibility':[]}
    def close():state['archive_closed']+=1
    archive=SimpleNamespace(read=lambda name:files[name],close=close)
    config={'schema':'retained_demixed_official_decoder_source_v1','orders':[12,17],
      'reused_files':{reuse:m.identity((repo/reuse).read_bytes())},'diagnostic_actual':{'immutable':'archive'},
      'original_guards':{'12':dict(member='g/result.json',**m.identity(guard_raw))},'official_publisher':{'source':'pinned'}}
    (here/'OFFICIAL-DECODER-SOURCE.json').write_text(json.dumps(config))
    renderer=SimpleNamespace(grid_from_rhythm=lambda *a,**k:{'derived_only':True})
    mask=np.ones(160,dtype=bool)
    T=SimpleNamespace(retained_archive=lambda p,a:archive,active_mask=lambda d,i:(mask,44100,frames,1.,.1),
      load_renderer=lambda p:renderer,mask_cue_function=lambda *a:(lambda *args:dict(cue_frame=1),'cueAST','continuationAST'),SAFE={'earlier_voice'})
    def compat(old,current):state['compatibility'].append((old,current));return {'bound_old_analysis':True}
    W=SimpleNamespace(renderer_compatibility=compat,guard_inventory=lambda x:x,canonical_inventory=lambda repo:{'original/context':'digest'})
    DB=SimpleNamespace(offline=nullcontext)
    for name in ('launch','normalize','diagnose_demixed','batch_render'):(here/(name+'.py')).write_bytes((name+' original\n').encode())
    monkeypatch.setattr(m,'local',lambda n:dict(diagnose_demixed_threshold=T,diagnose_dbn=DB,render_demixed_retained=W)[n])
    monkeypatch.setattr(m,'decoder_dependency',lambda *a:{'code_only':'pinned'})
    def decode(p):state['decode_calls']+=1;return np.array([0.,.5]),np.array([[0.,1.],[.5,2.]])
    monkeypatch.setattr(m,'decode_pair',decode)
    return SimpleNamespace(m=m,repo=repo,here=here,archive=archive_path,state=state,decode=decode)

def test_connected_diagnostic_uses_one_posterior_pair_and_saves_only_nonadmitting_evidence(tmp_path,monkeypatch):
    x=diagnostic_fixture(tmp_path,monkeypatch);root=tmp_path/'result'
    answer=x.m.diagnose_retained_decoder(x.archive,root,order=12)
    assert answer['status']=='official_decoder_diagnostic_complete' and x.state['decode_calls']==1
    assert len(x.state['compatibility'])==2 and x.state['archive_closed']==1
    assert answer['audio_reads']==answer['inference_calls']==answer['provider_requests']==answer['model_downloads']==0
    assert all(p.suffix=='.json' for p in root.iterdir()) and len(list(root.iterdir()))==4
    for path in root.iterdir():
        row=json.loads(path.read_bytes());assert row['renderer_admission_authority'] is row['observed_events'] is row['activation'] is False

def test_connected_decoder_or_post_code_failure_never_creates_success_or_audio(tmp_path,monkeypatch):
    for fault in ('decoder_exception','post_code_mutation'):
        with monkeypatch.context() as patch:
            folder=tmp_path/fault;folder.mkdir();x=diagnostic_fixture(folder,patch)
            def fail(p):
                if fault=='decoder_exception':raise RuntimeError('private text must not escape')
                (x.here/'runner.py').write_bytes(b'changed')
                return x.decode(p)
            patch.setattr(x.m,'decode_pair',fail);root=folder/'result'
            answer=x.m.diagnose_retained_decoder(x.archive,root,order=12)
            assert answer['status']=='official_decoder_diagnostic_refused'
            assert not (root/'OFFICIAL-DECODER-RESULT.json').exists()
            assert 'private text' not in json.dumps(answer) and answer['private_exception_content_copied'] is False
            assert answer['renderer_admission_authority'] is answer['activation'] is False

def test_shared_deadline_and_credential_refusal_cannot_publish_candidate(tmp_path,monkeypatch):
    x=diagnostic_fixture(tmp_path,monkeypatch);ticks=iter([0.,601.,0.])
    monkeypatch.setattr(x.m,'time',SimpleNamespace(monotonic=lambda:next(ticks)))
    answer=x.m.diagnose_retained_decoder(x.archive,tmp_path/'late',order=12)
    assert answer['status']=='official_decoder_diagnostic_refused' and x.state['decode_calls']==0
    monkeypatch.setenv('MVSEP_API_KEY','dummy')
    with pytest.raises(ValueError):x.m.diagnose_retained_decoder(x.archive,tmp_path/'credential',order=12)
    assert not (tmp_path/'credential').exists()
