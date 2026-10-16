"""Focused cloud-only entry measurements; synthetic controls are not music proof."""
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest

def load():
    path=Path(__file__).with_name('entry_measurement.py');spec=importlib.util.spec_from_file_location('entry_measurement_control',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def put(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value),encoding='utf8')

def test_native_stream_bins_partial_EOF_and_whole_PCM_hash(tmp_path):
    import soundfile as sf
    M=load();path=tmp_path/'source.wav';samples=np.zeros((10000,2),dtype=np.float32)
    samples[:4410]=.25;samples[4410:8820]=-.5;samples[8820:]=.125
    sf.write(path,samples,44100,subtype='FLOAT');calls=[]
    result=M.measure_bins(path,len(samples),lambda:calls.append(True))
    assert result['whole_PCM_sha256']==hashlib.sha256(np.asarray(samples,dtype='<f4').tobytes()).hexdigest()
    assert [(r['start_frame'],r['end_frame'],r['frames'])for r in result['bins']]==[(0,4410,4410),(4410,8820,4410),(8820,10000,1180)]
    assert [r['rms']for r in result['bins']]==[.25,.5,.125] and calls
    assert result['whole_native_frames_read']==10000 and result['analysis_window_end_frame']==10000
    with pytest.raises(ValueError):M.measure_bins(path,9999,lambda:None)
    sf.write(path,samples,48000,subtype='FLOAT')
    with pytest.raises(ValueError):M.measure_bins(path,10000,lambda:None)
    samples[-1,0]=np.nan;sf.write(path,samples,44100,subtype='FLOAT')
    with pytest.raises(ValueError):M.measure_bins(path,10000,lambda:None)
    longpath=tmp_path/'long-silence.wav'
    with sf.SoundFile(longpath,mode='w',samplerate=44100,channels=2,subtype='FLOAT')as f:
        for _ in range(900):f.write(np.zeros((4410,2),dtype=np.float32))
        f.write(np.zeros((7,2),dtype=np.float32))
    long=M.measure_bins(longpath,90*44100+7,lambda:None)
    assert len(long['bins'])==900 and long['analysis_window_end_frame']==90*44100 and long['whole_native_frames_read']==90*44100+7
    assert all(row['rms_dbfs']is None for row in long['bins'])

def fixture(tmp_path,monkeypatch,fault=None):
    M=load()
    for key in('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    artifact=tmp_path/'artifact';artifact.mkdir();(artifact/'preserved.mp3').write_bytes(b'original')
    root=tmp_path/'case';pins=tmp_path/'pins.json';source={'bytes':8,'sha256':hashlib.sha256(b'original').hexdigest()}
    put(pins,{'schema':'playlist24-original-source-pins-v1','files':[{'order':i,**source}for i in range(1,31)]})
    state={'cleanup':0,'attacks':0,'restore':0,'clock':0.};frames=44100*20
    modules={n:SimpleNamespace(__file__=str(tmp_path/(n+'.py')))for n in('launch','normalize','diagnose_dbn','batch_render')}
    for n,m in modules.items():Path(m.__file__).write_text(n)
    def restore(art,out,**kw):
        state['restore']+=1;assert Path(art)==artifact and kw=={'order':17,'expected_source_sha256':source['sha256'],'expected_source_bytes':8}
        out.mkdir();native={}
        for role in M.ROLES:
            path=out/(role+'.mp3');path.write_bytes(b'original'if role=='source'else('native-'+role).encode());native[role]={'path':str(path),**M.identity(path)}
        manifest=out/'native.json';put(manifest,{'files':native,'original_source':native['source']});return manifest,{'preserved':True}
    def normalize(manifest,out):
        out.mkdir();files={};rows={};saved=json.loads(manifest.read_bytes())['files']
        for role in M.ROLES:
            path=out/(role+'.wav');path.write_bytes(role.encode());files[role]={'path':str(path),**M.identity(path)}
            rows[role]={'input_identity':{k:saved[role][k]for k in('bytes','sha256')},'output_identity':M.identity(path),'native_geometry':{'frames':frames,'sample_rate_hz':44100,'channels':2},
                'common_geometry':{'frames':frames,'sample_rate_hz':44100,'channels':2,'subtype':'FLOAT','PCM_sha256':hashlib.sha256((role+'-PCM').encode()).hexdigest()}}
        if fault=='seventh':rows['guitar']['output_identity']={'bytes':1,'sha256':'0'*64}
        report={'status':'seven_common_rate_files_equal_length','order':17,'common_frames':frames,'sample_rate_hz':44100,'channels':2,'files':rows}
        put(out/'PRIVATE-COMMON-STEMS.json',{'schema':'playlist24-private-common-stems-v1','order':17,'files':files});put(out/'NORMALIZATION-RESULT.json',report);return report
    def bins(path,n,remaining):
        remaining();assert n==frames
        return {'whole_PCM_sha256':hashlib.sha256((path.stem+'-PCM').encode()).hexdigest(),'whole_native_frames_read':frames,'analysis_window_end_frame':frames,'bins':[]}
    def attacks(path,n,rate):
        state['attacks']+=1;assert path.name=='drums.wav'and(n,rate)==(frames,44100)
        if fault=='post':path.write_bytes(b'changed after measurement')
        if fault=='deadline':state['clock']=600.
        return np.array([0.,.5,19.99])
    def cleanup(case):
        state['cleanup']+=1
        if fault=='cleanup':raise RuntimeError('PRIVATE key contents')
        for path in(case/'analysis/common').glob('*.wav'):path.unlink()
        return ['owned common buffers']
    modules['launch'].restore_saved_stems=restore;modules['normalize'].normalize=normalize
    modules['diagnose_dbn'].drum_attacks=attacks;modules['batch_render'].cleanup_owned_intermediates=cleanup
    monkeypatch.setattr(M,'local',lambda n:modules[n]);monkeypatch.setattr(M,'measure_bins',bins)
    monkeypatch.setattr(M,'time',SimpleNamespace(monotonic=lambda:state['clock']))
    monkeypatch.setattr(M,'shutil',SimpleNamespace(disk_usage=lambda p:SimpleNamespace(free=8*1024**3)))
    return M,artifact,pins,root,state

def test_connected_measurement_preserves_inputs_cleans_owned_and_claims_no_cue(tmp_path,monkeypatch):
    M,artifact,pins,root,state=fixture(tmp_path,monkeypatch)
    r=M.measure_entry(artifact,pins,root,order=17)
    assert r['status']=='entry_measurement_complete'and state['restore']==state['attacks']==state['cleanup']==1
    assert r['source_native_frames']==20*44100 and r['grid_or_bar_claims']is r['main_entry_selected']is r['musical_acceptance']is False
    assert (artifact/'preserved.mp3').read_bytes()==b'original'and not list((root/'analysis/common').glob('*.wav'))
    raw=json.loads((root/'ENTRY-OBSERVATIONS.json').read_bytes());bins=json.loads((root/'ENTRY-BINS.json').read_bytes());assert set(bins['roles'])=={'source','drums','vocals'}
    assert raw['bins_identity']==M.identity(root/'ENTRY-BINS.json')
    assert raw['drum_attack_seconds_in_window']==[0.,.5,19.99]and raw['drum_attack_detector_is_not_kick_or_downbeat_truth']is True

def test_seventh_input_or_post_measurement_change_cannot_complete(tmp_path,monkeypatch):
    for fault in('seventh','post','deadline','cleanup'):
        with monkeypatch.context()as patch:
            folder=tmp_path/fault;folder.mkdir();M,artifact,pins,root,state=fixture(folder,patch,fault)
            r=M.measure_entry(artifact,pins,root,order=17)
            assert r['status']=='entry_measurement_refused'and state['cleanup']==1
            assert not(root/'ENTRY-MEASUREMENT-RESULT.json').exists()
            assert 'PRIVATE'not in json.dumps(r)and r['private_exception_content_copied']is False
            if fault=='seventh':assert state['attacks']==0

def test_credentials_and_unsupported_order_refuse_before_restore(tmp_path,monkeypatch):
    M,artifact,pins,root,state=fixture(tmp_path,monkeypatch)
    monkeypatch.setenv('MVSEP_API_KEY','secret')
    with pytest.raises(ValueError):M.measure_entry(artifact,pins,root,order=17)
    monkeypatch.delenv('MVSEP_API_KEY')
    with pytest.raises(ValueError):M.measure_entry(artifact,pins,root,order=16)
    assert state['restore']==0 and not root.exists()
