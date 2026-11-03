"""Cloud-only joins with substituted analysis; no acoustic accuracy claim."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import pytest
S=importlib.util.spec_from_file_location('track_analysis_controls',Path(__file__).with_name('track_analysis.py'))
T=importlib.util.module_from_spec(S);S.loader.exec_module(T)
def put(p,v):p.write_text(json.dumps(v),encoding='utf8')
def setup(tmp_path,monkeypatch,mutation=None,method='baseline'):
    for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(name,raising=False)
    source=tmp_path/'original.mp3';source.write_bytes(b'unchanged actual-source fixture');original=T.identity(source)
    native={'frames':15732541,'sample_rate_hz':48000,'channels':2};frames=14454273
    files={r:{'input_identity':original if r=='source' else {'bytes':100,'sha256':str(i)*64},'output_identity':{'bytes':200,'sha256':hashlib.sha256(('common-'+r).encode()).hexdigest()},
        'native_geometry':native if r=='source' else {'frames':frames,'sample_rate_hz':44100,'channels':2},
        'common_geometry':{'frames':frames,'sample_rate_hz':44100,'channels':2,'PCM_sha256':str(i)*64,'subtype':'FLOAT'}} for i,r in enumerate(T.ROLES,1)}
    norm={'status':'seven_common_rate_files_equal_length','common_frames':frames,'sample_rate_hz':44100,'channels':2,'files':files}
    np=tmp_path/'normalization.json';put(np,norm)
    base={'schema_version':'0.2.0','source':{'sha256':original['sha256'],'sample_rate_hz':48000,'channels':2,'duration_seconds':round(native['frames']/48000,6)},
        'technical':{'loudness':{'integrated_lufs':-12.3},'rms_dbfs':-10.},'analysis':{'rhythm':{'status':'estimated'},'timbre':{'frames':[{'time_seconds':0.,'rms_dbfs':-10.}]},'harmony':{'status':'candidates','chord_candidates':[{'chord':'C','score':.2}]},'structure':{'status':'partial'}},'capabilities':[]}
    state={'calls':0};paths={}
    docs={'rhythm':{'status':'complete','source_sha256':files['source']['output_identity']['sha256'],'source_timeline':{'frames':frames,'sample_rate_hz':44100,'channels':2},'supervision':{'cleanup_complete':True},'analysis':{'rhythm':{'status':'estimated'}}},
        'measurement':{'status':'entry_measurement_complete','original_source_identity':original,'source_native_frames':frames,'sample_rate_hz':44100,'seven_common_file_identities':{r:row['output_identity'] for r,row in files.items()}},
        'lyrics':{'status':'complete','source_sha256':files['vocals']['output_identity']['sha256'],'source_timeline':{'frames':frames,'sample_rate_hz':44100,'channels':2},'supervision':{'cleanup_complete':True},'duration_seconds':frames/44100,'windows':[{'status':'transcribed_candidate','start_seconds':0.,'end_seconds':frames/44100,'segments':[{'status':'estimated','start_seconds':10.,'end_seconds':11.,'words':[{'text':'toy','start_seconds':10.,'end_seconds':10.5}]}]}]},
        'sections':{'schema':'lyric_section_candidates_v1','status':'estimated','source':{'sha256':original['sha256'],'native_frames':native['frames'],'sample_rate_hz':48000},'ASR_stem_sha256':files['vocals']['output_identity']['sha256'],'ASR_native_frames':frames,'ASR_sample_rate_hz':44100,'renderer_activation':False,'verified_chorus':False}}
    for role,doc in docs.items():p=tmp_path/(role+'.json');put(p,doc);paths[role+'_path']=p
    def analyze(p,**kw):
        state['calls']+=1;assert Path(p)==source and kw=={'rhythm_method':method,'use_cache':False}
        if mutation=='source':source.write_bytes(b'changed source after analysis')
        if mutation=='normalization':np.write_bytes(b'changed normalization')
        return copy.deepcopy(base)
    monkeypatch.setattr(T,'get_analyzer',lambda:analyze)
    return source,np,norm,base,state,paths,docs

def test_direct_computation_is_retained_and_numeric_analysis_does_not_require_lyrics(tmp_path,monkeypatch):
    source,n,_,base,state,_,_=setup(tmp_path,monkeypatch)
    result=T.analyze_track(source,n,tmp_path/'out')
    assert state['calls']==1 and result['base_analysis']==base and result['base_analysis']['technical']['loudness']['integrated_lufs']==-12.3
    assert result['status']=='partial' and result['analysis_complete'] is result['editing_authorized'] is False
    assert result['numeric_acquisition_available'] is True and result['required_analysis']['key']['status']=='unavailable'
    assert result['required_analysis']['functional_structure']['status']=='unresolved'
    assert result['required_analysis']['key']['not_key_candidates'] is True and 'unverified_candidates' not in result['required_analysis']['key']
    with pytest.raises(ValueError):T.analyze_track(source,n,tmp_path/'invalid',rhythm_method='auto')
    assert state['calls']==1
    case=tmp_path/'explicit';case.mkdir();source,n,_,_,state,_,_=setup(case,monkeypatch,method='beat-this')
    r=T.analyze_track(source,n,case/'out',rhythm_method='beat-this')
    assert state['calls']==1 and r['requested_rhythm_method']=='beat-this'
    case=tmp_path/'unavailable';case.mkdir();source,n,_,base,_,_,_=setup(case,monkeypatch)
    base['analysis']['rhythm']['status']='unavailable'
    assert T.analyze_track(source,n,case/'out')['required_analysis']['rhythm']['status']=='unavailable'

def test_original48k_and_separate_common_stem_hashes_are_never_relabelled(tmp_path,monkeypatch):
    source,n,norm,base,_,paths,_=setup(tmp_path,monkeypatch)
    rows={}
    for role in T.ROLES:
        p=source if role=='source' else tmp_path/(role+'.mp3')
        if role!='source':p.write_bytes(('saved-'+role).encode())
        norm['files'][role]['input_identity']=T.identity(p);rows[role]={'path':str(p),**T.identity(p)}
    put(n,norm);manifest=tmp_path/'saved.json';put(manifest,{'schema':'playlist24-private-saved-stems-v1','source_bytes_verified_before_stems':True,'files':rows})
    paths['saved_stems_path']=manifest
    r=T.analyze_track(source,n,tmp_path/'out',**paths)
    assert r['original_source']['sha256']==base['source']['sha256']!=norm['files']['vocals']['output_identity']['sha256']
    assert r['derivative_clock']['original_frames']==15732541 and r['derivative_clock']['common_frames']==14454273
    assert r['derived_analysis']['lyrics']['source_sha256']==norm['files']['vocals']['output_identity']['sha256']
    assert r['cue_decision_authorized'] is r['chorus_decision_authorized'] is False
    assert r['provided_saved_native_stem_bytes_reverified'] is True and r['common_WAV_bytes_reverified_in_this_call'] is False

def test_wrong_original_or_geometry_refuses_without_a_success_record(tmp_path,monkeypatch):
    for fault in ('original','geometry'):
        case=tmp_path/fault;case.mkdir()
        with monkeypatch.context() as m:
            s,n,norm,_,state,_,_=setup(case,m)
            if fault=='original':norm['files']['source']['input_identity']['sha256']='0'*64
            else:norm['files']['source']['native_geometry']['frames']+=48000
            put(n,norm)
            with pytest.raises(ValueError):T.analyze_track(s,n,case/'out')
            assert state['calls']==(0 if fault=='original' else 1) and not (case/'out/TRACK-ANALYSIS.json').exists()
    case=tmp_path/'credentials';case.mkdir();s,n,_,_,state,_,_=setup(case,monkeypatch)
    monkeypatch.setenv('GH_TOKEN','private')
    with pytest.raises(ValueError):T.analyze_track(s,n,case/'out')
    assert state['calls']==0

def test_wrong_derivative_rhythm_measurement_lyrics_or_section_bindings_refuse(tmp_path,monkeypatch):
    for role in ('rhythm','measurement','lyrics','sections','lyrics_time'):
        case=tmp_path/role;case.mkdir()
        with monkeypatch.context() as m:
            s,n,_,_,_,paths,docs=setup(case,m)
            if role in ('rhythm','lyrics'):docs[role]['source_sha256']='0'*64
            elif role=='measurement':docs[role]['original_source_identity']['sha256']='0'*64
            elif role=='sections':docs[role]['source']['sample_rate_hz']=44100
            else:docs['lyrics']['windows'][0]['end_seconds']+=1.
            target='lyrics' if role=='lyrics_time' else role;put(paths[target+'_path'],docs[target])
            with pytest.raises(ValueError):T.analyze_track(s,n,case/'out',**paths)

def test_all_present_candidates_still_do_not_establish_key_structure_or_edit_permission(tmp_path,monkeypatch):
    s,n,_,_,_,paths,_=setup(tmp_path,monkeypatch);r=T.analyze_track(s,n,tmp_path/'out',**paths)
    assert r['status']=='partial' and r['required_analysis']['lyrics']['status']=='estimated'
    assert r['required_analysis']['functional_structure']['status']=='unresolved' and r['analysis_complete'] is False
    assert r['musical_acceptance'] is r['editing_authorized'] is False

def test_source_and_input_document_mutation_fail_the_final_readback(tmp_path,monkeypatch):
    for fault in ('source','normalization'):
        case=tmp_path/fault;case.mkdir()
        with monkeypatch.context() as m:
            s,n,_,_,_,_,_=setup(case,m,mutation=fault)
            with pytest.raises(ValueError):T.analyze_track(s,n,case/'out')
            assert not (case/'out/TRACK-ANALYSIS.json').exists()
