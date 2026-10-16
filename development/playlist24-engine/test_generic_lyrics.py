"""Metadata/software seams; no real ASR, separation or language-accuracy claim."""
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
import entry_lyrics as E

s=importlib.util.spec_from_file_location('generic_lyrics_controls',Path(__file__).with_name('generic_lyrics.py'));C=importlib.util.module_from_spec(s);s.loader.exec_module(C)
def put(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value),encoding='utf8')
def setup(tmp_path,monkeypatch):
    for name in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(name,raising=False)
    clock=[0.];monkeypatch.setattr(C.time,'monotonic',lambda:clock[0]);flags={};calls=[];cleanups=[];native={};common={}
    pins={'schema':'playlist24-original-source-pins-v1','files':[]}
    for order in range(1,31):
        body=('original recording '+str(order)).encode();pins['files'].append({'order':order,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()})
    expected=tmp_path/'expected.json';put(expected,pins);artifact=tmp_path/'artifact';artifact.mkdir();code=tmp_path/'fake-helper.txt';code.write_bytes(b'explicit software seam')
    def restore(artifact_root,root,*,order,expected_source_sha256,expected_source_bytes):
        assert order in (5,19) and pins['files'][order-1]['sha256']==expected_source_sha256;root=Path(root);root.mkdir(parents=True)
        files={}
        for role in C.ROLES:
            p=root/(role+'.mp3');p.write_bytes(('original recording '+str(order)).encode() if role=='source' else ('saved native '+role).encode());native[role]=p
            files[role]={'path':str(p),**C.identity(p)}
        manifest=root/'PRIVATE-LOCAL-STEMS.json';put(manifest,{'schema':'playlist24-private-saved-stems-v1','order':order,'files':files});return manifest,{'status':'seven_saved_stems_recovered_exactly'}
    def normalize(manifest,root):
        root=Path(root);root.mkdir();files={};rows={}
        for role in C.ROLES:
            p=root/(role+'.wav');p.write_bytes(('controlled common '+role).encode());common[role]=p;ident=C.identity(p)
            files[role]={'path':str(p),**ident};rows[role]={'input_identity':C.identity(native[role]),'output_identity':ident,
                'native_geometry':{'frames':480000,'sample_rate_hz':48000,'channels':2},'common_geometry':{'frames':441000,'sample_rate_hz':44100,'channels':2,'subtype':'FLOAT','PCM_sha256':'f'*64}}
        if flags.get('source_mismatch'):rows['source']['input_identity']['sha256']='0'*64
        result={'schema':'playlist24-common-rate-admission-v1','status':'seven_common_rate_files_equal_length','common_frames':441000,'sample_rate_hz':44100,'channels':2,'files':rows}
        put(root/'PRIVATE-COMMON-STEMS.json',{'schema':'playlist24-private-common-stems-v1','files':files});put(root/'NORMALIZATION-RESULT.json',result);return result
    def transcribe(path,root,**kwargs):
        calls.append((Path(path),kwargs));assert Path(path)==common['vocals']
        q={'status':'complete','source_sha256':C.identity(path)['sha256'],'duration_seconds':10.,'source_timeline':{'frames':441000,'sample_rate_hz':44100,'channels':2,'method':'native_decoded_frame_count'},
            'supervision':{'cleanup_complete':not flags.get('bad_cleanup',False)},'windows':[{'status':'transcribed_candidate','start_seconds':0.,'end_seconds':10.,
            'segments':[{'status':'estimated','start_seconds':1.,'end_seconds':3.,'words':[{'text':'mañana llega','start_seconds':1.,'end_seconds':1.5},{'text':'una estrella','start_seconds':2.,'end_seconds':2.5}]}]}]}
        if flags.get('bad_clock'):q['source_timeline']['frames']-=1
        p=Path(root)/'job'/'lyrics.json';q['result_path']=str(p);put(p,q)
        if flags.get('mutate_input'):native['source'].write_bytes(b'changed original')
        if flags.get('deadline'):clock[0]=601.
        return q
    def cleanup(root):
        cleanups.append(True);removed=[]
        for p in common.values():
            if p.exists():removed.append({'relative_path':str(p.relative_to(root)),**C.identity(p)});p.unlink()
        return removed
    modules={'launch':SimpleNamespace(__file__=str(code),restore_saved_stems=restore),'normalize':SimpleNamespace(__file__=str(code),normalize=normalize),
        'batch_render':SimpleNamespace(__file__=str(code),cleanup_owned_intermediates=cleanup),'entry_lyrics':E}
    monkeypatch.setattr(C,'local',lambda name:modules[name]);monkeypatch.setattr(C,'transcriber',lambda:transcribe)
    return SimpleNamespace(expected=expected,pins=pins,artifact=artifact,flags=flags,calls=calls,cleanups=cleanups,native=native,common=common,
        run=lambda **kw:C.analyze_saved_order(artifact,expected,kw.pop('descriptor',None),tmp_path/'out',order=kw.pop('order',19),**kw))

def test_order_is_dynamic_one_complete_transcription_with_auto_language_and_no_reference(tmp_path,monkeypatch):
    x=setup(tmp_path,monkeypatch);result=x.run()
    assert result['order']==19 and result['original_source']=={k:x.pins['files'][18][k] for k in ('bytes','sha256')}
    assert len(x.calls)==1 and x.calls[0][1]['backend']=='turbo-int8' and x.calls[0][1]['language'] is None
    assert result['status']=='full_song_ASR_complete_alignment_unavailable' and result['accepted_token_count']==4
    assert result['original_source']['sha256']!=result['vocal_stem_source']['sha256'] and result['analysis_complete'] is result['render_authorized'] is False
    assert x.cleanups==[True] and all(p.exists() for p in x.native.values()) and not any(p.exists() for p in x.common.values())

def test_optional_generic_unicode_reference_uses_actual_matcher_without_catalogue_times(tmp_path,monkeypatch):
    x=setup(tmp_path,monkeypatch);path=tmp_path/'descriptor.json'
    lines=[{'line_number':i+1,'token_count':2,'normalized_tokens_sha256':hashlib.sha256(text.encode()).hexdigest()} for i,text in enumerate(('mañana llega','una estrella'))]
    put(path,{'schema':'labelled_lyric_reference_v1','reference_id':'toy_spanish','source_url':'https://example.org/labels','research_metadata':{},
        'sections':[{'section_id':'verse_1','label':'verse','occurrence':1,'lines':lines}]})
    result=x.run(order=5,language='es',descriptor=path);alignment=json.loads((tmp_path/'out/SECTION-ALIGNMENT.json').read_bytes())
    assert result['status']=='full_song_ASR_complete_labelled_candidates' and x.calls[0][1]['language']=='es'
    assert alignment['sections'][0]['selected_candidate']['start_word_interval_seconds']==[1.,1.5]
    assert alignment['catalog_timestamps_used'] is alignment['renderer_activation'] is False

def test_duplicated_order_and_wrong_normalized_original_never_reach_transcription(tmp_path,monkeypatch):
    root=tmp_path/'duplicate';root.mkdir();x=setup(root,monkeypatch);x.pins['files'].append(dict(x.pins['files'][18]));put(x.expected,x.pins)
    with pytest.raises(ValueError):x.run()
    assert x.calls==[]
    root=tmp_path/'wrong';root.mkdir();x=setup(root,monkeypatch);x.flags['source_mismatch']=True;result=x.run()
    assert result['status']=='generic_lyrics_refused' and x.calls==[] and x.cleanups==[True]

def test_input_mutation_is_retained_as_refusal_before_cleanup(tmp_path,monkeypatch):
    x=setup(tmp_path,monkeypatch);x.flags['mutate_input']=True;result=x.run()
    assert result['status']=='generic_lyrics_refused' and result['phase']=='input_readback' and result['all_observed_inputs_unchanged_before_cleanup'] is False
    assert x.cleanups==[True] and not (tmp_path/'out/SECTION-ALIGNMENT.json').exists()

def test_worker_cleanup_clock_and_shared_deadline_remain_fail_closed(tmp_path,monkeypatch):
    for fault in ('bad_cleanup','bad_clock','deadline'):
        root=tmp_path/fault;root.mkdir();x=setup(root,monkeypatch);x.flags[fault]=True;result=x.run()
        assert result['status']=='generic_lyrics_refused' and len(x.calls)==1 and x.cleanups==[True]
        if fault=='deadline':assert result['phase']=='shared_deadline'
