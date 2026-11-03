"""Explicit CPU acoustic-alignment diagnostic; supplied text is never verified by forcing."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

REVISION='22aad52d435eb6dbaf354bdad9b0da84ce7d6156'
MODEL='facebook/wav2vec2-base-960h'
ASSETS={
 'model.safetensors':{'bytes':377607901,'sha256':'8aa76ab2243c81747a1f832954586bc566090c83a0ac167df6f31f0fa917d74a'},
 'config.json':{'bytes':1596,'sha256':'d3ec255c063d9f95057b553b19c20135b259875834a4fe9deb218a6be25b4cf3'},
 'vocab.json':{'bytes':291,'sha256':'19727f8944fe6459fc3f240ae2c198395b740f6a029bd23e06656266b83bcf64'},
 'preprocessor_config.json':{'bytes':159,'sha256':'b225d617c025463b9e157e06afea8b90dc7078fc70b013c533328423e0486b4a'},
 'tokenizer_config.json':{'bytes':163,'sha256':'dc790594f5bc351a4311c6624f40acd95850d4aaf2a5cb3c656c9b610720b608'}}
FALSE={k:False for k in ('renderer_activation','physical_cue_activation','musical_acceptance','professional_audio_review_passed','text_actually_sung_verified','PANN_vocal_gate_pass_claimed')}
HOSTS={'huggingface.co','cdn-lfs.huggingface.co','cdn-lfs-us-1.hf.co','cas-bridge.xethub.hf.co','us.aws.cdn.hf.co'}


def require(value):
    if not value:raise ValueError('forced_vocal_alignment_invalid')
def identity(path):
    p=Path(path);require(p.is_file()and not p.is_symlink())
    with p.open('rb')as f:return {'bytes':p.stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def read(path):
    p=Path(path);require(p.stat().st_size<=16*1024**2);return json.loads(p.read_bytes())
def save(path,value):
    with Path(path).open('x',encoding='utf8')as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')
def canonical_tokens(text):return ''.join(c if unicodedata.category(c)[0]in'LMN'else' 'for c in unicodedata.normalize('NFC',text).casefold()).split()
def text_digest(text):return hashlib.sha256(' '.join(canonical_tokens(text)).encode()).hexdigest()


def verify_assets(root):
    root=Path(root);require(root.is_dir()and not root.is_symlink())
    for name,pin in ASSETS.items():require(identity(root/name)==pin)
    return ASSETS.copy()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,request,fp,code,msg,headers,newurl):return None


def storage_url(url):
    p=urllib.parse.urlsplit(url);require(p.scheme=='https'and p.hostname in HOSTS and p.username is None and p.password is None and p.port in(None,443));return True


class InstallRefused(ValueError):
    def __init__(self,reason):self.reason=reason;super().__init__('checkpoint_install_refused')


def smoke_model(root):
    import torch
    model=load_model(root);logp,_=infer_once(model,torch.zeros(16000,dtype=torch.float32))
    require(logp.ndim==2 and logp.shape[0]>0 and logp.shape[1]==32 and torch.isfinite(logp).all()and logp.device.type=='cpu'and logp.dtype==torch.float32)
    return {'status':'passed_safe_CPU_synthetic_smoke','synthetic_input_samples':16000,'inference_rate_hz':16000,'log_probability_shape':list(logp.shape),'all_finite':True,'CPU_float32':True,'actual_song_inferences':0}


def install(root):
    root=Path(root);require(not root.exists()and not root.is_symlink());root.mkdir(parents=True);started=time.monotonic()
    diagnostic={'asset_basename':None,'phase':'asset_download','allowed_public_hostname':None,'HTTP_status':None,'downloaded_bytes':0,'expected_bytes':None,'digest_stage':'not_started','closed_reason':None}
    def refuse(reason):raise InstallRefused(reason)
    try:
        opener=urllib.request.build_opener(NoRedirect())
        for name,pin in ASSETS.items():
            diagnostic.update(asset_basename=name,phase='request_open',allowed_public_hostname=None,HTTP_status=None,downloaded_bytes=0,expected_bytes=pin['bytes'],digest_stage='not_started',closed_reason=None)
            url=f'https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}';response=None
            for attempt in range(4):
                diagnostic['phase']='redirect_validation'
                host=urllib.parse.urlsplit(url).hostname
                if host not in HOSTS:refuse('redirect_host_not_allowed')
                storage_url(url);diagnostic['allowed_public_hostname']=host
                remaining=600-(time.monotonic()-started)
                if remaining<=0:refuse('shared_deadline_expired')
                diagnostic['phase']='request_open'
                try:response=opener.open(urllib.request.Request(url,headers={'User-Agent':'DJAI-bounded-public-checkpoint/1'}),timeout=min(30,remaining))
                except urllib.error.HTTPError as error:
                    diagnostic['HTTP_status']=error.code if type(error.code)is int and 100<=error.code<=599 else None
                    if error.code not in(301,302,303,307,308):refuse('HTTP_status_refused')
                    location=error.headers.get('Location')
                    if not location:refuse('redirect_location_missing')
                    url=urllib.parse.urljoin(url,location);continue
                diagnostic['HTTP_status']=response.status if type(response.status)is int else None
                break
            if response is None:refuse('redirect_limit_exceeded')
            if response.status!=200:refuse('HTTP_status_refused')
            diagnostic['phase']='download_stream';diagnostic['digest_stage']='streaming';target=root/(name+'.part');count=0;digest=hashlib.sha256()
            with response,target.open('xb')as f:
                while True:
                    if time.monotonic()-started>=600:refuse('shared_deadline_expired')
                    chunk=response.read(min(1024**2,pin['bytes']-count+1))
                    if not chunk:break
                    count+=len(chunk);diagnostic['downloaded_bytes']=count
                    if count>pin['bytes']:refuse('asset_size_exceeded')
                    digest.update(chunk);f.write(chunk)
                f.flush();os.fsync(f.fileno())
            diagnostic['phase']='asset_verification';diagnostic['digest_stage']='checking'
            if count!=pin['bytes']:refuse('asset_size_mismatch')
            if digest.hexdigest()!=pin['sha256']:refuse('asset_digest_mismatch')
            diagnostic['digest_stage']='verified';target.rename(root/name)
        diagnostic['phase']='safe_loader_smoke';verify_assets(root);smoke=smoke_model(root)
        diagnostic['phase']='final_model_verification';verify_assets(root)
        if time.monotonic()-started>=600:refuse('shared_deadline_expired')
        save(root/'INSTALL-RESULT.json',{'status':'pinned_safe_model_installed','model':MODEL,'revision':REVISION,'assets':ASSETS,'serialization':'safetensors_only','model_card_license':'Apache-2.0','no_credentials_used':True,'loader_smoke':smoke,'elapsed_seconds':time.monotonic()-started})
        return {'status':'pinned_safe_model_installed'}
    except Exception as error:
        diagnostic['closed_reason']=error.reason if type(error)is InstallRefused else 'owned_validation_or_runtime_refused'
        save(root/'INSTALL-FAILED.json',{'status':'checkpoint_install_refused','phase':diagnostic['phase'],'exception_type':type(error).__name__,'diagnostic':diagnostic})
        return {'status':'checkpoint_install_refused'}


def validated_text(reference,packet):
    sections=[s for s in reference['sections']if s['label']in('verse','chorus','prechorus','refrain')];require(sections and sections[0]['section_id']==packet['section_id']);lines=packet['lines'];require(type(lines)is list and len(lines)in(2,3));out=[]
    for actual,expected in zip(lines,sections[0]['lines']):
        require(type(actual['line_number'])is int and actual['line_number']==expected['line_number']);words=canonical_tokens(actual['text']);require(len(words)==expected['token_count']and text_digest(actual['text'])==expected['normalized_tokens_sha256']and all(re.fullmatch('[a-z]+',w)for w in words));out.append([w.upper()for w in words])
    require(len(out)==len(lines));return out


def make_decoys(words):
    require(type(words)is list and len(words)>=2 and all(type(w)is str and re.fullmatch('[A-Z]+',w)for w in words))
    # Two lexical order decoys and one fixed substitution; all preserve total characters/word count.
    split=max(1,len(words)//2);out=[list(reversed(words)),words[split:]+words[:split],[''.join(chr(65+(ord(c)-65+13)%26)for c in word)for word in words]]
    require(all(v!=words for v in out)and len({tuple(v)for v in out})==3);return out


def distinction(target,controls):
    values=[target['mean_nonblank_log_posterior'],*[v['mean_nonblank_log_posterior']for v in controls]];require(len(controls)==3 and all(type(v)in(int,float)and math.isfinite(v)for v in values))
    margin=values[0]-max(values[1:]);supported=target['all_words_positive']is True and target.get('tiny_word_span_count',0)==0 and margin>=.5
    return {'status':'distinguished_from_fixed_decoys'if supported else'UNSUPPORTED','supported_against_decoys':supported,'target_minus_best_decoy_nats_per_character':margin,'minimum_declared_margin':.5,'margin_is_uncalibrated_project_heuristic':True,'supplied_text_verified':False}


def load_model(root):
    import torch
    import transformers
    from transformers import Wav2Vec2ForCTC
    require(not any(os.environ.get(k)for k in('HF_TOKEN','HUGGING_FACE_HUB_TOKEN')));torch.set_num_threads(2)
    model=Wav2Vec2ForCTC.from_pretrained(str(root),local_files_only=True,use_safetensors=True,trust_remote_code=False).to(device='cpu',dtype=torch.float32).eval()
    require(model.config.inputs_to_logits_ratio==320 and model.config.pad_token_id==0 and model.config.vocab_size==32)
    return model


def crop_vocal(path,start,end,frames):
    import numpy as np
    import soundfile as sf
    import torch
    import torchaudio
    with sf.SoundFile(path)as f:
        require(f.samplerate==44100 and f.channels==2 and f.subtype=='FLOAT'and len(f)==frames);f.seek(start);samples=f.read(end-start,dtype='float32',always_2d=True)
    require(samples.shape==(end-start,2)and np.isfinite(samples).all());mono=torch.from_numpy(samples.mean(axis=1));return torchaudio.functional.resample(mono,44100,16000)


def infer_once(model,samples):
    import torch
    require(samples.ndim==1 and torch.isfinite(samples).all()and samples.device.type=='cpu')
    normalized=(samples-samples.mean())/torch.sqrt(samples.var(unbiased=False)+1e-7)
    with torch.inference_mode():logits=model(normalized.unsqueeze(0)).logits[0]
    require(logits.ndim==2 and logits.shape[1]==32 and torch.isfinite(logits).all())
    # The caller binds the pinned vocabulary independently of the model object.
    return logits.log_softmax(-1),None


def align_words(logp,words,vocab,samples,offset):
    import torch
    import torchaudio
    require(logp.ndim==2 and torch.isfinite(logp).all()and logp.device.type=='cpu'and logp.dtype==torch.float32 and type(samples)is int and samples>0 and type(offset)is int and offset>=0)
    labels=[];ranges=[]
    for word in words:
        if labels:labels.append(vocab['|'])
        start=len(labels);labels.extend(vocab[c]for c in word);ranges.append((start,len(labels)))
    require(labels and 0 not in labels and logp.shape[0]>=len(labels)+sum(a==b for a,b in zip(labels,labels[1:])))
    path,scores=torchaudio.functional.forced_align(logp.unsqueeze(0),torch.tensor([labels],dtype=torch.int64),blank=0)
    spans=torchaudio.functional.merge_tokens(path[0],scores[0],blank=0);require([s.token for s in spans]==labels)
    out=[];character_scores=[]
    for index,(left,right)in enumerate(ranges):
        row=spans[left:right];a,b=int(row[0].start),int(row[-1].end);require(0<=a<b<=logp.shape[0]);values=[float(s.score)for s in row];require(all(math.isfinite(v)for v in values));character_scores.extend(values)
        out.append({'word_index':index,'characters':right-left,'start_seconds':offset/44100+a*320/16000,'end_seconds':offset/44100+min(samples,b*320)/16000,'emission_span':[a,b],'mean_character_log_posterior':sum(values)/len(values),'minimum_character_posterior':math.exp(min(values)),'per_character_posterior':[math.exp(v)for v in values]})
    return {'mean_nonblank_log_posterior':sum(character_scores)/len(character_scores),'all_words_positive':all(v['end_seconds']>v['start_seconds']for v in out),'tiny_word_span_count':sum(v['emission_span'][1]-v['emission_span'][0]<=1 for v in out),'word_spans':out,'forced_alignment_is_text_verification':False,'clock':{'stride_samples':320,'sample_rate_hz':16000,'receptive_field_samples':400,'boundary_is_emission_index_not_verified_phoneme_onset':True}}


def greedy_agreement(logp,vocab,target_words):
    inverse={v:k for k,v in vocab.items()};ids=logp.argmax(-1).tolist();collapsed=[v for i,v in enumerate(ids)if v!=0 and(i==0 or ids[i-1]!=v)];text=''.join(inverse.get(v,'')for v in collapsed).replace('|',' ');words=text.split()
    return {'greedy_transcript_sha256':hashlib.sha256(' '.join(words).encode()).hexdigest(),'greedy_word_count':len(words),'target_word_count':len(target_words),'exact_target_word_multiset_overlap':sum(min(words.count(w),target_words.count(w))for w in set(target_words)),'greedy_is_not_singing_accuracy':True}


def probe(vocal,reference,normalization,private_packet,private_sha256,normalization_sha256,model_root,output):
    started=time.monotonic();root=Path(output);require(not root.exists()and not root.is_symlink());root.mkdir(parents=True);phase='admission';paths={'vocal':Path(vocal),'reference':Path(reference),'normalization':Path(normalization),'private_packet':Path(private_packet),'diagnostic_code':Path(__file__)};before={};result=None
    def remaining():require(time.monotonic()-started<600)
    try:
        require(not any(os.environ.get(k)for k in('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY','HF_TOKEN','HUGGING_FACE_HUB_TOKEN')));before={k:identity(v)for k,v in paths.items()};require(before['private_packet']['sha256']==private_sha256 and before['normalization']['sha256']==normalization_sha256);packet=read(private_packet);ref=read(reference);n=read(normalization)
        require(packet['schema']=='forced_vocal_alignment_private_v1'and packet['reference_identity']==before['reference']and packet['normalization_identity']==before['normalization']and packet['vocal_identity']==before['vocal']==n['files']['vocals']['output_identity']);frames=packet['vocal_frames'];require(type(frames)is int and frames==n['common_frames']and type(packet['sample_rate_hz'])is int and packet['sample_rate_hz']==n['sample_rate_hz']==44100 and n['channels']==2)
        if 'original_source_identity'in packet:require(packet['original_source_identity']==n['files']['source']['input_identity'])
        span=packet['source_span_frames'];require(type(span)is list and len(span)==2 and all(type(v)is int for v in span)and 0<=span[0]<span[1]<=frames and span[1]-span[0]<=20*44100);lines=validated_text(ref,packet);words=[w for line in lines for w in line];model_before=verify_assets(model_root);remaining()
        phase='model_load';model=load_model(model_root);remaining();phase='vocal_crop';samples=crop_vocal(vocal,*span,frames);remaining()
        phase='single_emission_inference';logp,_=infer_once(model,samples);remaining();vocab=read(Path(model_root)/'vocab.json')
        require(logp.ndim==2 and logp.shape[1]==len(vocab)and all(type(v)is int for v in vocab.values()))
        # One posterior array for target and every counterfactual; no extra inference or selection loop.
        import numpy as np
        emission=logp.detach().cpu().numpy().astype('<f4');require(np.isfinite(emission).all());np.save(root/'LOG-PROBABILITIES.npy',emission,allow_pickle=False)
        phase='fixed_text_comparison';hypotheses=[words,*make_decoys(words)];results=[]
        for candidate in hypotheses:remaining();results.append(align_words(logp,candidate,vocab,len(samples),span[0]))
        distinction_report=distinction(results[0],results[1:]);greedy=greedy_agreement(logp,vocab,words);known=None
        if len(lines)==3 and 'known_line3_interval_frames'in packet:
            old=packet['known_line3_interval_frames'];require(type(old)is list and len(old)==2 and all(type(v)is int for v in old)and 0<=old[0]<old[1]<=frames);start=sum(map(len,lines[:2]));last=results[0]['word_spans'][start:];known={'existing_ASR_extent_seconds':[v/44100 for v in old],'aligned_line3_extent_seconds':[last[0]['start_seconds'],last[-1]['end_seconds']],'start_delta_seconds':last[0]['start_seconds']-old[0]/44100,'end_delta_seconds':last[-1]['end_seconds']-old[1]/44100,'existing_ASR_is_not_timing_truth':True}
        phase='readback';remaining();require(all(identity(v)==before[k]for k,v in paths.items())and verify_assets(model_root)==model_before);require(np.array_equal(np.load(root/'LOG-PROBABILITIES.npy',allow_pickle=False),emission))
        import torch,torchaudio,transformers
        result={'status':'forced_alignment_diagnostic_complete','input_identities':before,'model':{'repository':MODEL,'revision':REVISION,'assets':model_before,'CPU_float32':True,'unsafe_pickle_used':False},'source_span_frames':span,'vocal_source_sample_rate_hz':44100,'inference_sample_rate_hz':16000,'emission_shape':list(emission.shape),'emission_identity':identity(root/'LOG-PROBABILITIES.npy'),'emission_calls':1,'all_text_hypotheses_share_exact_emissions':True,'target':results[0],'fixed_decoy_types':['reverse_word_order','half_rotated_word_order','fixed_character_substitution13'],'fixed_decoy_results':results[1:],'distinction':distinction_report,'greedy':greedy,'known_line3_clock_crosscheck':known,'all_inputs_unchanged':True,'versions':{'torch':torch.__version__,'torchaudio':torchaudio.__version__,'transformers':transformers.__version__},**FALSE}
    except Exception as error:result={'status':'forced_alignment_diagnostic_refused','phase':phase,'exception_type':type(error).__name__,**FALSE}
    save(root/'FORCED-ALIGNMENT-RESULT.json',result);return result


def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='mode',required=True);a=sub.add_parser('install');a.add_argument('--model-root',type=Path,required=True);a=sub.add_parser('probe')
    for name in('vocal','reference','normalization','private-packet','model-root','output'):a.add_argument('--'+name,type=Path,required=True)
    for name in('private-sha256','normalization-sha256'):a.add_argument('--'+name,required=True)
    a=p.parse_args();q=install(a.model_root)if a.mode=='install'else probe(a.vocal,a.reference,a.normalization,a.private_packet,a.private_sha256,a.normalization_sha256,a.model_root,a.output);print(json.dumps({'status':q['status']}));return 0 if q['status']in('pinned_safe_model_installed','forced_alignment_diagnostic_complete')else 2
if __name__=='__main__':raise SystemExit(main())
