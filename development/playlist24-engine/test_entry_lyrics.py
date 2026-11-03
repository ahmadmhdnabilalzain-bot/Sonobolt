"""Focused diagnostic controls; synthetic orchestration is not ASR accuracy."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest

def load():
    s=importlib.util.spec_from_file_location('entry_lyrics_controls',Path(__file__).with_name('entry_lyrics.py'))
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
C=load()
def put(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v),encoding='utf8')
def lyric(tokens,*,start=50.,frames=14454272):
    words=[{'text':t,'start_seconds':start+i*.3,'end_seconds':start+i*.3+.2} for i,t in enumerate(tokens)]
    return {'status':'complete','source_sha256':'a'*64,'duration_seconds':frames/44100,
        'source_timeline':{'frames':frames,'sample_rate_hz':44100,'channels':2,'method':'native_decoded_frame_count'},
        'windows':[{'status':'transcribed_candidate','start_seconds':0.,'end_seconds':frames/44100,
            'segments':[{'status':'estimated','start_seconds':words[0]['start_seconds'],'end_seconds':words[-1]['end_seconds'],'words':words}]}]}
def reference(text):return {'id':36940115,'artistName':'Craig David','trackName':'7 Days','duration':233.,'plainLyrics':text,'syncedLyrics':'[00:01.00]Never use this clock'}

def test_multiline_words_match_after_extended_unmatched_preamble_without_catalog_clock():
    r=reference('Meet me on the avenue\nThen we walk back home\nAnother unrelated final line')
    l=lyric('spoken words unrelated to the song meet me on the avenue then we walk back home'.split(),start=20.)
    result=C.match_words(l,r,'a'*64,14454272)
    assert result['status']=='lexical_anchor_candidates' and result['anchors'][0]['start_seconds']==pytest.approx(21.8)
    assert result['anchors'][0]['reference_lines']==[1,2] and result['catalog_timestamps_used'] is False
    assert result['duration_mismatch_seconds']==pytest.approx(14454272/44100-233.)
    assert result['physical_cue_activation'] is result['chorus_labels_inferred'] is False

def test_repeated_reference_lines_and_repeated_singing_keep_all_ambiguities():
    r=reference('Meet me on the avenue\nThen we walk back home\nMeet me on the avenue\nThen we walk back home')
    l=lyric(('meet me on the avenue then we walk back home '*2).split())
    result=C.match_words(l,r,'a'*64,14454272)
    first=[x for x in result['anchors'] if x['reference_lines'] in ([1,2],[3,4])]
    assert len(first)==4 and len({x['start_seconds'] for x in first})==2
    assert all(x['reference_pair_occurrences']>=2 for x in first)
    assert result['first_vocal_cue_selected'] is None

def test_wrong_source_malformed_times_and_unaccepted_words_do_not_become_anchors():
    r=reference('Meet me on the avenue\nThen we walk back home');good=lyric('meet me on the avenue then we walk back home'.split())
    for fault in ('source','NaN','outside','reverse'):
        l=copy.deepcopy(good);w=l['windows'][0]['segments'][0]['words']
        if fault=='source':l['source_sha256']='b'*64
        elif fault=='NaN':w[0]['start_seconds']=float('nan')
        elif fault=='outside':w[0]['end_seconds']=999.
        else:w[1]['start_seconds']=w[0]['start_seconds']-.1
        with pytest.raises(ValueError):C.match_words(l,r,'a'*64,14454272)
    good['windows'][0]['end_seconds']-=1/16000
    assert C.match_words(good,r,'a'*64,14454272)['anchors']
    short=copy.deepcopy(good);short['windows'][0]['end_seconds']-=.1
    with pytest.raises(ValueError):C.match_words(short,r,'a'*64,14454272)
    good['windows'][0]['status']='unintelligible_or_uncertain'
    assert C.match_words(good,r,'a'*64,14454272)['anchors']==[]

def setup(tmp_path,monkeypatch,*,mutation=False):
    for n in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(n,raising=False)
    engine=tmp_path/'repo/development/playlist24-engine';engine.mkdir(parents=True)
    wrapper=engine/'entry_lyrics.py';wrapper.write_bytes(b'current wrapper fixture');monkeypatch.setattr(C,'__file__',str(wrapper))
    native=tmp_path/'native';native.mkdir();work=tmp_path/'work';ref=tmp_path/'reference.json';put(ref,reference('Meet me on the avenue\nThen we walk back home'))
    expected=tmp_path/'expected.json';orig=b'actual original synthetic bytes';(native/'source.mp3').write_bytes(orig)
    original=C.identity(native/'source.mp3');put(expected,{'schema':'playlist24-original-source-pins-v1','files':[{'order':i,**original} for i in range(1,31)]})
    state={'transcribe':0,'cleanup':0};mods={n:SimpleNamespace() for n in ('launch','normalize','batch_render')}
    for n,m in mods.items():p=engine/(n+'.py');p.write_bytes(n.encode());m.__file__=str(p)
    def restore(root,out,**kw):
        assert kw=={'order':17,'expected_source_sha256':original['sha256'],'expected_source_bytes':original['bytes']}
        out.mkdir(parents=True);manifest=out/'native.json';rows={}
        for role in C.ROLES:
            p=native/(role+'.mp3');p.write_bytes(orig if role=='source' else role.encode());rows[role]={'path':str(p),**C.identity(p)}
        put(manifest,{'files':rows});return manifest,{}
    def normalize(manifest,out):
        out.mkdir();rows={};private={}
        for role in C.ROLES:
            p=out/(role+'.wav');p.write_bytes(('common-'+role).encode());private[role]={'path':str(p),**C.identity(p)}
            rows[role]={'input_identity':C.identity(native/(role+'.mp3')),'output_identity':C.identity(p),'common_geometry':{'frames':14454272,'sample_rate_hz':44100,'channels':2,'PCM_sha256':'c'*64}}
        put(out/'PRIVATE-COMMON-STEMS.json',{'schema':'playlist24-private-common-stems-v1','order':17,'files':private})
        return {'status':'seven_common_rate_files_equal_length','common_frames':14454272,'sample_rate_hz':44100,'channels':2,'files':rows}
    def transcribe(path,out,**kw):
        state['transcribe']+=1;assert Path(path).name=='vocals.wav'
        assert kw['backend']=='turbo-int8' and kw['language']=='en' and kw['memory_mib']==3072 and 0<kw['timeout_seconds']<=600 and 'vocal_evidence_path' not in kw
        result=lyric('meet me on the avenue then we walk back home'.split());result['source_sha256']=C.identity(path)['sha256']
        out.mkdir();p=out/'pipeline.json';result['result_path']=str(p);put(p,result)
        if mutation:ref.write_bytes(b'changed reference after ASR')
        return result
    def cleanup(root):state['cleanup']+=1;return []
    mods['launch'].restore_saved_stems=restore;mods['normalize'].normalize=normalize;mods['batch_render'].cleanup_owned_intermediates=cleanup
    monkeypatch.setattr(C,'local',lambda n:mods[n]);monkeypatch.setattr(C,'transcriber',lambda:transcribe)
    return SimpleNamespace(run=lambda:C.run(native,expected,ref,work),state=state,work=work)

def test_fullsong_genuine_gate_API_native_link_and_cleanup_are_connected(tmp_path,monkeypatch):
    x=setup(tmp_path,monkeypatch);r=x.run()
    assert r['status']=='entry_lyrics_diagnostic_complete' and r['full_song_transcription_requested'] is True
    assert r['original_source']!=r['vocal_stem_source'] and r['shared_native_frames']==14454272
    assert x.state=={'transcribe':1,'cleanup':1} and r['musical_acceptance'] is r['physical_cue_activation'] is False

def test_post_ASR_reference_mutation_refuses_and_still_cleans(tmp_path,monkeypatch):
    x=setup(tmp_path,monkeypatch,mutation=True);r=x.run()
    assert r['status']=='entry_lyrics_diagnostic_refused' and x.state=={'transcribe':1,'cleanup':1}
    assert 'anchors' not in r and r['private_exception_content_copied'] is False

def test_reference_fetch_is_fixed_bounded_and_rejects_wrong_record(tmp_path,monkeypatch):
    fake_repo=tmp_path/'fake-repo'
    monkeypatch.setattr(C,'__file__',str(fake_repo/'development/playlist24-engine/entry_lyrics.py'))
    class Reply:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def geturl(self):return C.URL
        def read(self,count):assert count==2*1024**2+1;return json.dumps(reference('One line\nSecond line')).encode()
    calls=[]
    def request(req,**kw):
        assert 'https://github.com/ahmadmhdnabilalzain-bot/djai-engine' in req.get_header('User-agent')
        calls.append((req.full_url,kw));return Reply()
    monkeypatch.setattr(C.urllib.request,'urlopen',request)
    r=C.fetch_reference(tmp_path/'reference.json');assert calls==[(C.URL,{'timeout':30})] and r['record_id']==36940115
    with pytest.raises(ValueError):C.fetch_reference(fake_repo/'forbidden-reference.json')
    assert len(calls)==1
    q=reference('One line\nSecond line');q['id']=3
    with pytest.raises(ValueError):C.reference_document(q)


def test_explicit_absent_reference_preserves_full_ASR_but_never_alignment(tmp_path,monkeypatch):
    x=setup(tmp_path/'allowed',monkeypatch);base=tmp_path/'allowed';(base/'reference.json').unlink()
    result=C.run(base/'native',base/'expected.json',base/'reference.json',x.work,allow_missing_reference=True)
    assert result['status']=='entry_lyrics_transcription_complete_alignment_unavailable'
    assert result['alignment_available'] is False and result['reference_unavailable']=={'reason':'reference_file_absent'}
    assert result['full_song_transcription_requested'] is True and result['genuine_public_vocal_gate_used'] is True
    assert result['transcription_identity'] and result['seven_common_identities'].keys()==set(C.ROLES)
    assert result['lexical_anchor_count']==0 and result['lexical_anchor_identity'] is None
    assert result['physical_cue_activation'] is result['chorus_labels_inferred'] is False
    assert x.state=={'transcribe':1,'cleanup':1} and not (x.work/'ENTRY-LEXICAL-ANCHORS.json').exists()
    for name,payload,enabled in [('strict',None,False),('malformed',b'{not JSON',True),('invalid',b'{}',True)]:
        base=tmp_path/name;x=setup(base,monkeypatch)
        if payload is None:(base/'reference.json').unlink()
        else:(base/'reference.json').write_bytes(payload)
        with pytest.raises((ValueError,FileNotFoundError)):
            C.run(base/'native',base/'expected.json',base/'reference.json',x.work,allow_missing_reference=enabled)
        assert x.state['transcribe']==0 and not x.work.exists()


def test_fetch_HTTP_failure_reports_only_safe_numeric_fields_without_retry(monkeypatch,capsys):
    import sys
    import urllib.error
    from email.message import Message
    calls=[]
    for code,retry,expected in [(429,'120',120),(403,'secret bearer text',None),(503,'99999999999999999999',None)]:
        headers=Message();headers['Retry-After']=retry;headers['Authorization']='secret token'
        error=urllib.error.HTTPError(C.URL,code,'private provider body',headers,None)
        def refused(path):calls.append(path);raise error
        monkeypatch.setattr(C,'fetch_reference',refused)
        monkeypatch.setattr(sys,'argv',['entry_lyrics.py','--fetch-reference','unused.json'])
        assert C.main()==1
        result=json.loads(capsys.readouterr().out)
        assert result['http_status']==code and result['retry_after_seconds']==expected
        assert result['status']=='entry_lyrics_diagnostic_refused' and result['private_exception_content_copied'] is False
        assert not any(value in json.dumps(result) for value in ('secret','bearer','provider body',C.URL))
    assert len(calls)==3


def test_estimated_segment_end_does_not_clip_words_inside_their_decoded_windows():
    frames=14454273
    l=lyric(['toy'],frames=frames)
    l['windows']=[{'status':'unintelligible_or_uncertain','start_seconds':0.,'end_seconds':150.},
        {'status':'transcribed_candidate','start_seconds':150.,'end_seconds':180.,'segments':[
            {'status':'estimated','start_seconds':158.32,'end_seconds':159.78,'words':[
                {'text':'first','start_seconds':159.56,'end_seconds':159.81}]}]},
        {'status':'unintelligible_or_uncertain','start_seconds':180.,'end_seconds':270.},
        {'status':'transcribed_candidate','start_seconds':270.,'end_seconds':300.,'segments':[
            {'status':'estimated','start_seconds':270.,'end_seconds':275.5,'words':[
                {'text':'second','start_seconds':275.3,'end_seconds':275.7}]}]},
        {'status':'unintelligible_or_uncertain','start_seconds':300.,'end_seconds':frames/44100}]
    observed=C.accepted_tokens(l,'a'*64,frames)
    assert observed==[('first',159.56,159.81,1,0),('second',275.3,275.7,3,0)]
    # Keep the reported estimates exactly: neither clip words nor stretch segments.
    assert l['windows'][1]['segments'][0]['end_seconds']==159.78
    assert l['windows'][3]['segments'][0]['end_seconds']==275.5


def test_words_outside_their_own_decoded_window_still_refuse():
    frames=14454273
    good=lyric(['toy'],frames=frames)
    good['windows']=[{'status':'unintelligible_or_uncertain','start_seconds':0.,'end_seconds':150.},
        {'status':'transcribed_candidate','start_seconds':150.,'end_seconds':180.,'segments':[
            {'status':'estimated','start_seconds':158.32,'end_seconds':159.78,'words':[
                {'text':'toy','start_seconds':159.56,'end_seconds':159.81}]}]},
        {'status':'unintelligible_or_uncertain','start_seconds':180.,'end_seconds':frames/44100}]
    for start,end in ((179.9,180.01),(149.99,150.1)):
        bad=copy.deepcopy(good);word=bad['windows'][1]['segments'][0]['words'][0]
        word.update(start_seconds=start,end_seconds=end)
        with pytest.raises(ValueError):C.accepted_tokens(bad,'a'*64,frames)


@pytest.mark.parametrize('delay',[0,1,5])
def test_reference_429_retry_honors_bounded_retry_after_then_succeeds(tmp_path,monkeypatch,delay):
    import urllib.error
    from email.message import Message
    monkeypatch.setattr(C,'__file__',str(tmp_path/'repo/development/playlist24-engine/entry_lyrics.py'))
    calls=[];waits=[];headers=Message();headers['Retry-After']=str(delay)
    class Reply:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def geturl(self):return C.URL
        def read(self,count):assert count==2*1024**2+1;return json.dumps(reference('One line\nSecond line')).encode()
    def request(req,**kw):
        calls.append((req.full_url,req.get_header('User-agent'),kw))
        if len(calls)==1:raise urllib.error.HTTPError(C.URL,429,'private body',headers,None)
        return Reply()
    monkeypatch.setattr(C.urllib.request,'urlopen',request);monkeypatch.setattr(C.time,'sleep',waits.append)
    path=tmp_path/'reference.json';result=C.fetch_reference(path)
    assert result['record_id']==36940115 and path.is_file() and waits==[delay] and len(calls)==2
    assert calls[0]==calls[1] and calls[0][0]==C.URL and calls[0][2]=={'timeout':30}


def test_reference_429_retry_exhaustion_leaves_no_reference(tmp_path,monkeypatch):
    import urllib.error
    from email.message import Message
    monkeypatch.setattr(C,'__file__',str(tmp_path/'repo/development/playlist24-engine/entry_lyrics.py'))
    calls=[];waits=[];headers=Message();headers['Retry-After']='1'
    def request(req,**kw):
        calls.append((req.full_url,req.get_header('User-agent'),kw))
        raise urllib.error.HTTPError(C.URL,429,'private body',headers,None)
    monkeypatch.setattr(C.urllib.request,'urlopen',request);monkeypatch.setattr(C.time,'sleep',waits.append)
    path=tmp_path/'not-created/reference.json'
    with pytest.raises(urllib.error.HTTPError) as caught:C.fetch_reference(path)
    assert caught.value.code==429 and len(calls)==3 and calls[0]==calls[1]==calls[2] and waits==[1,1]
    assert not path.exists() and not path.parent.exists()


@pytest.mark.parametrize('code,delay',[(403,'1'),(503,'1'),(429,None),(429,''),(429,'bad'),(429,'6'),(429,'-1'),(429,'1.0')])
def test_reference_other_HTTP_or_invalid_retry_after_never_retries(tmp_path,monkeypatch,code,delay):
    import urllib.error
    from email.message import Message
    monkeypatch.setattr(C,'__file__',str(tmp_path/'repo/development/playlist24-engine/entry_lyrics.py'))
    calls=[];waits=[];headers=Message()
    if delay is not None:headers['Retry-After']=delay
    def request(req,**kw):
        calls.append(req.full_url);raise urllib.error.HTTPError(C.URL,code,'private body',headers,None)
    monkeypatch.setattr(C.urllib.request,'urlopen',request);monkeypatch.setattr(C.time,'sleep',waits.append)
    path=tmp_path/'reference.json'
    with pytest.raises(urllib.error.HTTPError):C.fetch_reference(path)
    assert calls==[C.URL] and waits==[] and not path.exists()
