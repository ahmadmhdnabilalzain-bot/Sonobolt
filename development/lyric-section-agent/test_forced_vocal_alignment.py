"""Guarded-cloud controls; no local model or audio execution authorized."""
import copy
import hashlib
import json
from pathlib import Path
import pytest
import forced_vocal_alignment as C


def test_exact_pinned_assets_and_manifest_refuse_tamper_or_symlink(tmp_path,monkeypatch):
    assets={'model.safetensors':{'bytes':4,'sha256':hashlib.sha256(b'safe').hexdigest()},'vocab.json':{'bytes':2,'sha256':hashlib.sha256(b'{}').hexdigest()}}
    monkeypatch.setattr(C,'ASSETS',assets);root=tmp_path/'model';root.mkdir()
    for name,body in [('model.safetensors',b'safe'),('vocab.json',b'{}')]: (root/name).write_bytes(body)
    assert C.verify_assets(root)==assets
    (root/'model.safetensors').write_bytes(b'evil')
    with pytest.raises(ValueError):C.verify_assets(root)
    (root/'model.safetensors').unlink();outside=tmp_path/'outside';outside.write_bytes(b'safe');(root/'model.safetensors').symlink_to(outside)
    with pytest.raises(ValueError):C.verify_assets(root)


def test_private_text_only_exact_first_canonical_lines_and_clock_are_accepted():
    lines=['Silver morning opens','Gentle rain follows','Another evening closes']
    reference={'sections':[{'section_id':'v1','label':'verse','lines':[{'line_number':i+1,'token_count':3,'normalized_tokens_sha256':C.text_digest(s)}for i,s in enumerate(lines)]}]}
    packet={'section_id':'v1','lines':[{'line_number':i+1,'text':s}for i,s in enumerate(lines)]}
    words=C.validated_text(reference,packet);assert words==[s.upper().split()for s in lines]
    for fault in ('wrong','missing','nonascii','reordered'):
        bad=copy.deepcopy(packet)
        if fault=='wrong':bad['lines'][0]['text']='Wrong unseen sentence'
        elif fault=='missing':bad['lines']=bad['lines'][:1]
        elif fault=='nonascii':bad['lines'][0]['text']='Silvér morning opens'
        else:bad['lines'].reverse()
        with pytest.raises(ValueError):C.validated_text(reference,bad)


def test_predeclared_decoys_are_deterministic_same_character_geometry_and_distinct():
    words=['SILVER','MORNING','OPENS','GENTLE','RAIN','FOLLOWS']
    decoys=C.make_decoys(words);assert len(decoys)==3 and decoys==C.make_decoys(words)
    assert all(len(v)==len(words)and sum(map(len,v))==sum(map(len,words))and v!=words for v in decoys)
    assert C.distinction({'mean_nonblank_log_posterior':-2.,'all_words_positive':True},[{'mean_nonblank_log_posterior':-1.}]*3)['supported_against_decoys']is False
    assert C.distinction({'mean_nonblank_log_posterior':-.1,'all_words_positive':True},[{'mean_nonblank_log_posterior':-2.}]*3)['supported_against_decoys']is True
    assert C.distinction({'mean_nonblank_log_posterior':-.1,'all_words_positive':False},[{'mean_nonblank_log_posterior':-2.}]*3)['supported_against_decoys']is False


def test_real_ctc_alignment_on_known_finite_emissions_keeps_target_word_clock():
    import torch
    import torchaudio
    vocab={'<pad>':0,'|':1,'A':2,'B':3,'C':4}
    raw=torch.full((12,5),-9.);path=[0,2,2,0,1,0,3,3,0,1,0,0]
    for i,k in enumerate(path):raw[i,k]=9.
    logp=raw.log_softmax(-1);summary=C.align_words(logp,['A','B'],vocab,192000,7*44100)
    assert summary['all_words_positive']is True and len(summary['word_spans'])==2
    assert all(7<=v['start_seconds']<v['end_seconds']<=19 for v in summary['word_spans'])
    assert summary['word_spans'][0]['start_seconds']==pytest.approx(7.02) and summary['word_spans'][0]['end_seconds']==pytest.approx(7.06)
    assert summary['mean_nonblank_log_posterior']>-1 and summary['forced_alignment_is_text_verification']is False
    with pytest.raises(ValueError):C.align_words(logp.clone().fill_(float('nan')),['A','B'],vocab,192000,0)


def test_redirect_auth_scope_and_unknown_errors_are_closed_without_secret_text():
    import urllib.request
    handler=C.NoRedirect()
    request=urllib.request.Request('https://huggingface.co/fixed')
    assert handler.redirect_request(request,None,302,'PRIVATE',{},'https://attacker.invalid/?token=SECRET')is None
    for url in ('http://huggingface.co/a','https://user:SECRET@huggingface.co/a','https://attacker.invalid/a'):
        with pytest.raises(ValueError):C.storage_url(url)
    assert C.storage_url('https://cas-bridge.xethub.hf.co/x?sig=PRIVATE')is True


def test_emission_once_and_current_input_model_readback_prevent_false_publication(tmp_path,monkeypatch):
    # Probe uses sealed inference and PCM seams here; real CTC kernel has its own control.
    import torch
    from types import SimpleNamespace
    model=tmp_path/'model';model.mkdir();vocal=tmp_path/'vocal.wav';vocal.write_bytes(b'controlled native FLOAT source')
    normal=tmp_path/'N.json';reference=tmp_path/'reference.json';private=tmp_path/'private.json'
    ref={'sections':[{'section_id':'v1','label':'verse','lines':[{'line_number':i+1,'token_count':3,'normalized_tokens_sha256':C.text_digest(s)}for i,s in enumerate(('Silver morning opens','Gentle rain follows'))]}]};C.save(reference,ref)
    n={'common_frames':30*44100,'sample_rate_hz':44100,'channels':2,'files':{'vocals':{'output_identity':C.identity(vocal)}}};C.save(normal,n)
    packet={'schema':'forced_vocal_alignment_private_v1','section_id':'v1','reference_identity':C.identity(reference),'normalization_identity':C.identity(normal),'vocal_identity':C.identity(vocal),'vocal_frames':30*44100,'sample_rate_hz':44100,'source_span_frames':[7*44100,15*44100],'lines':[{'line_number':1,'text':'Silver morning opens'},{'line_number':2,'text':'Gentle rain follows'}]};C.save(private,packet)
    C.save(model/'vocab.json',{str(k):k for k in range(32)})
    monkeypatch.setattr(C,'verify_assets',lambda p:{'sealed':True});monkeypatch.setattr(C,'load_model',lambda p:SimpleNamespace());monkeypatch.setattr(C,'crop_vocal',lambda *a:torch.zeros(8*16000))
    calls=[]
    def infer(model,samples):calls.append('infer');return torch.zeros((400,32)),{str(k):k for k in range(32)}
    monkeypatch.setattr(C,'infer_once',infer)
    seen=[]
    def align(emissions,words,vocab,samples,offset):seen.append(id(emissions));return {'mean_nonblank_log_posterior':-1.,'all_words_positive':True,'word_spans':[],'forced_alignment_is_text_verification':False}
    monkeypatch.setattr(C,'align_words',align);q=C.probe(vocal,reference,normal,private,C.identity(private)['sha256'],C.identity(normal)['sha256'],model,tmp_path/'out')
    assert q['status']=='forced_alignment_diagnostic_complete'and calls==['infer']and len(seen)==4 and len(set(seen))==1
    assert q['distinction']['supported_against_decoys']is False and q['renderer_activation']is q['musical_acceptance']is False
    assert 'Silver'not in (tmp_path/'out/FORCED-ALIGNMENT-RESULT.json').read_text()
    def mutate(model,samples):private.write_bytes(b'PRIVATE SECRET mutation');return torch.zeros((400,32)),{}
    monkeypatch.setattr(C,'infer_once',mutate);q=C.probe(vocal,reference,normal,private,C.identity(private)['sha256'],C.identity(normal)['sha256'],model,tmp_path/'bad')
    assert q['status']=='forced_alignment_diagnostic_refused'and 'SECRET'not in json.dumps(q)


def test_installer_accepts_exact_official_CDN_and_retains_closed_download_and_loader_failures(tmp_path,monkeypatch):
    import io
    import urllib.error
    data=b'controlled-safe-asset';assets={'model.safetensors':{'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}}
    monkeypatch.setattr(C,'ASSETS',assets)
    class Response(io.BytesIO):
        status=200
    class Opener:
        def __init__(self,mode):self.mode=mode;self.calls=[]
        def open(self,request,timeout):
            self.calls.append(request);assert not any(k.lower()=='authorization'for k in request.headers)
            if len(self.calls)==1:
                location='https://attacker.invalid/x?sig=PRIVATE-SECRET'if self.mode=='host'else'https://us.aws.cdn.hf.co/opaque?sig=PRIVATE-SECRET'
                raise urllib.error.HTTPError(request.full_url,302,'PRIVATE-SECRET',{'Location':location},None)
            if self.mode=='HTTP':raise urllib.error.HTTPError(request.full_url,403,'PRIVATE-SECRET',{},None)
            return Response(b'x'*len(data)if self.mode=='digest'else(b'bad'if self.mode=='size'else data))
    for mode in ('success','host','HTTP','digest','size','loader'):
        opener=Opener(mode);monkeypatch.setattr(C.urllib.request,'build_opener',lambda *a:opener);smokes=[]
        def smoke(root):
            smokes.append(True)
            if mode=='loader':raise ValueError('PRIVATE-SECRET loader detail')
            return {'status':'passed_safe_CPU_synthetic_smoke','actual_song_inferences':0}
        monkeypatch.setattr(C,'smoke_model',smoke);root=tmp_path/mode;q=C.install(root)
        if mode=='success':
            assert q['status']=='pinned_safe_model_installed'and smokes==[True]and (root/'model.safetensors').read_bytes()==data
            assert C.read(root/'INSTALL-RESULT.json')['loader_smoke']['actual_song_inferences']==0
        else:
            assert q['status']=='checkpoint_install_refused';f=C.read(root/'INSTALL-FAILED.json');assert 'PRIVATE-SECRET'not in json.dumps(f)
            d=f['diagnostic'];assert d['asset_basename']=='model.safetensors'and d['expected_bytes']==len(data)
            if mode=='host':assert d['closed_reason']=='redirect_host_not_allowed'and len(opener.calls)==1 and smokes==[]
            elif mode=='HTTP':assert d['HTTP_status']==403 and d['closed_reason']=='HTTP_status_refused'and smokes==[]
            elif mode=='digest':assert d['downloaded_bytes']==len(data)and d['digest_stage']=='checking'and d['closed_reason']=='asset_digest_mismatch'and smokes==[]
            elif mode=='size':assert d['downloaded_bytes']==3 and d['digest_stage']=='checking'and d['closed_reason']=='asset_size_mismatch'and smokes==[]
            else:assert f['phase']=='safe_loader_smoke'and smokes==[True]and d['closed_reason']=='owned_validation_or_runtime_refused'
