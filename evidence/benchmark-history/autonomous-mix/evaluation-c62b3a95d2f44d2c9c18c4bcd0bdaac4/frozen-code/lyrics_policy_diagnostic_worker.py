"""Explicit diagnostic only: bypass outer vocal/level gate, never production policy."""
import json,math,sys
from pathlib import Path
from dataclasses import asdict
import soundfile as sf
import numpy as np
from .audio import decode_file,probe
from .cache import atomic_json
from .fast_lyric_model import load_fast_model
from .lyrics_worker import inspect_decoded_segments,capture_internal_skips

def policy_accept(segment,policy):
    if policy not in {'current','upstream_override'}:raise ValueError('Unknown policy')
    try:
        start=float(segment['start_seconds']);end=float(segment['end_seconds']);lp=float(segment['avg_logprob']);ns=float(segment['no_speech_prob'])
    except (KeyError,ValueError,TypeError,OverflowError):return False
    if not all(math.isfinite(x) for x in (start,end,lp,ns)) or not 0<=start<end or not isinstance(segment.get('text'),str) or not segment['text'].strip():return False
    if set(segment.get('reasons',[])) & {'invalid_timing','invalid_metadata','empty_text'}:return False
    return lp>=-1 and (ns<=.6 or (policy=='upstream_override' and lp>-1))

def compare_policies(windows):
    rows=[s for w in windows for s in w.get('decoder_segments',[])]
    truncated=any(w.get('diagnostic_segments_truncated') or w.get('diagnostic_texts_truncated') for w in windows)
    output={}
    for policy in ('current','upstream_override'):
        chosen=[s for s in rows if policy_accept(s,policy)]
        text=''.join(s['text'] for s in chosen)
        output[policy]={'text':text,'accepted_segments':len(chosen),'nonempty':bool(text.strip()),'characters':len(text),
            'adjacent_identical_segment_texts':sum(a['text']==b['text'] for a,b in zip(chosen,chosen[1:])),
            'diagnostic_truncated':truncated,'scope':'Offline policy diagnostic, never production accepted text'}
    return output

def work(job):
    path=Path(job['source']);out=Path(job['destination']);duration=probe(path)['duration_seconds']
    if not 0<duration<=30:raise ValueError('Diagnostic limited to30seconds')
    canonical=out/'canonical.wav';decode_file(path,canonical,sample_rate=16000,channels=1)
    y,sr=sf.read(canonical,dtype='float32')
    if sr!=16000 or y.ndim!=1 or not np.isfinite(y).all():raise ValueError('Invalid diagnostic audio')
    model,manifest=load_fast_model()
    with capture_internal_skips(model.logger,0,len(y)/sr) as internal:
        segments,info=model.transcribe(y,language=None,task='transcribe',word_timestamps=True,temperature=0,beam_size=3,condition_on_previous_text=False,vad_filter=False)
        decoded=[dict(asdict(s),words=[asdict(w) for w in (s.words or [])]) for s in segments]
    _,diagnostic=inspect_decoded_segments(decoded,0,len(y)/sr)
    diagnostic['internal_skip_events']=internal
    result={'status':'complete','source_sha256':job['source_sha256'],'duration_seconds':len(y)/sr,'model':manifest,'windows':[diagnostic],
        'language_hypotheses':info.all_language_probs or [(info.language,info.language_probability)],
        'policies':compare_policies([diagnostic]),'configuration':{'diagnostic_only':True,'outer_vocal_gate_bypassed':True,'outer_silence_gate_bypassed':True,'upstream_decoder_filter_unchanged':True,'language':None,'reference_prompt':None,'backend':'small-int8'}}
    atomic_json(out/'lyrics-policy-diagnostic.json',result);return result
if __name__=='__main__':
    job=json.loads(Path(sys.argv[1]).read_text())
    try:work(job)
    except Exception as error:atomic_json(Path(job['destination'])/'worker-error.json',{'error':str(error)});raise
