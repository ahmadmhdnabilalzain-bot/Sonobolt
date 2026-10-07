"""Separate frozen six-song rejection diagnostic; default is preflight only."""
import argparse,collections,importlib.metadata,json,uuid
from pathlib import Path
from djai.cache import file_hash,atomic_json
from djai.fast_lyric_model import installed_fast_model
from djai.tag_model import installed_tag_model
ROOT=Path(__file__).resolve().parents[1];P=ROOT/'benchmarks/pjs-pilot';PROTOCOL=P/'rejection-protocol-v2.json'
ORIGINAL=P/'lyrics-evaluation-7a7fa8535d2b45d5b73278512e24bbb8/results.json'
def code():
    files=[Path(__file__),*[ROOT/'src/djai'/x for x in ['lyrics_worker.py','lyrics.py','text_evaluation.py','fast_lyric_model.py','jobs.py','audio.py','cache.py']]]
    return {str(f.relative_to(ROOT)):file_hash(f) for f in files}
def versions():return {d.metadata['Name']:d.version for d in importlib.metadata.distributions() if d.metadata['Name']}
def check(protocol):
    if code()!=protocol['code_hashes'] or versions()!=protocol['environment_versions']:raise ValueError('Frozen code/environment changed')
    if installed_fast_model()!=protocol['models']['small-int8'] or installed_tag_model()!=protocol['models']['vocal']:raise ValueError('Model identity changed')
    for f,h in protocol['file_hashes'].items():
        if file_hash(Path(f))!=h:raise ValueError('Frozen input changed: '+f)
    if json.loads(PROTOCOL.read_text(encoding='utf-8'))!=protocol:raise ValueError('Protocol changed')
def freeze():
    if PROTOCOL.exists():raise ValueError('Refuse protocol overwrite')
    old=json.loads(ORIGINAL.read_text(encoding='utf-8'));oldprotocol=json.loads((P/'lyrics-protocol-v2.json').read_text(encoding='utf-8'))
    cases=[];hashes={str(ORIGINAL):file_hash(ORIGINAL),str(P/'lyrics-protocol-v2.json'):file_hash(P/'lyrics-protocol-v2.json')}
    for case in oldprotocol['cases']:
        if case['kind']!='song':continue
        evidence=next(x for x in old['cases'] if x['id']==case['id'])['vocal']
        path=Path(evidence['result_path'])
        if file_hash(path)!=evidence['result_sha256']:raise ValueError('Old vocal evidence altered')
        vocal=json.loads(path.read_text(encoding='utf-8'))
        if vocal['source_sha256']!=case['source_sha256']:raise ValueError('Vocal source mismatch')
        hashes[str(path)]=evidence['result_sha256'];hashes[case['source']]=case['source_sha256']
        cases.append(dict(case,vocal_evidence_path=str(path)))
    value={'version':'pjs-rejection-2','supersedes':{'path':'rejection-protocol.json','sha256':file_hash(P/'rejection-protocol.json'),'reason':'Preprediction addition of exact upstream skip capture; jobs CLAP registration/audio48k support hashes refreshed, ASR parameters unchanged'},'status':'frozen_before_replay','cases':cases,'file_hashes':hashes,'code_hashes':code(),'environment_versions':versions(),
        'environment_change':'Eight new packages total including Transformers5.17 installed after v2 according to integration record; not used by Whisper. Current full distribution versions recorded, no earlier package version changed per root.',
        'models':{'small-int8':installed_fast_model(),'vocal':installed_tag_model()},
        'policy':{'backend':'small-int8','language':None,'reference_prompt':None,'memory_mib':3072,'timeout_seconds':600,'available_memory_floor_mib':256,'serial':True,'vocal_gate':'Unchanged .2, reuse immutable v2 Cnn6 evidence','acceptance':'Unchanged avg_logprob >= -1 and no_speech_prob <= .6 plus valid text/timing',
            'raw_decoder_text':'Concatenate bounded decoder-segment text, including rejected candidates; score only when diagnostics untruncated. Never accepted output.','word_policy':'none'},
        'limits':['Diagnostic of earlier observed failures, not independent generalization.','Source sentences are not human verification of performed omissions/repetitions.','Six songs one singer; no default promotion.','Rejected decoder candidates may be hallucinated or unreliable.']}
    atomic_json(PROTOCOL,value)
def run(p):
    from djai.lyrics import transcribe
    from djai.text_evaluation import score_text_detailed
    check(p);out=P/('rejection-evaluation-'+uuid.uuid4().hex);out.mkdir();result={'protocol_sha256':file_hash(PROTOCOL),'status':'running','cases':[]}
    for c in p['cases']:
        check(p);print('Starting '+c['id'],flush=True)
        row={'id':c['id']}
        try:
            prediction=transcribe(Path(c['source']),out,language=None,backend='small-int8',vocal_evidence_path=c['vocal_evidence_path'],timeout_seconds=600,memory_mib=3072)
            if prediction['source_sha256']!=c['source_sha256'] or abs(prediction['duration_seconds']-c['duration_seconds'])>.001:raise ValueError('Result identity/timing')
            w=prediction['windows'];accepted=''.join(s['text'] for x in w for s in x['segments']);raw=''.join(s['text'] for x in w for s in x['decoder_segments'])
            truncated=any(x['diagnostic_segments_truncated'] or x['diagnostic_texts_truncated'] for x in w)
            row.update({'status':'complete','result_path':prediction['result_path'],'result_sha256':file_hash(Path(prediction['result_path'])),'resources':prediction['resources'],
                'accepted_text':accepted,'accepted_metrics':score_text_detailed(c['reference'],accepted,word_policy='none'),
                'diagnostic_decoder_text':raw,'diagnostic_decoder_metrics':None if truncated else score_text_detailed(c['reference'],raw,word_policy='none'),
                'diagnostic_truncated':truncated,'rejection_reason_counts':dict(sum((collections.Counter(x['rejection_reason_counts']) for x in w),collections.Counter())),
                'decoder_segment_count':sum(x['decoder_segment_count'] for x in w),'internal_skip_events':[x.get('internal_skip_events') for x in w]})
        except Exception as e:row.update({'status':'failed','error':str(e)})
        result['cases'].append(row);atomic_json(out/'results.json',result);print(c['id']+' '+row['status'],flush=True)
    check(p)
    for row in result['cases']:
        if row['status']=='complete' and file_hash(Path(row['result_path']))!=row['result_sha256']:raise ValueError('Output changed')
    result['status']='complete' if all(r['status']=='complete' for r in result['cases']) else 'complete_with_failures';result['final_freeze_verified']=True
    atomic_json(out/'results.json',result);print(out/'results.json',flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();g=a.add_mutually_exclusive_group();g.add_argument('--freeze',action='store_true');g.add_argument('--run',action='store_true');args=a.parse_args()
    if args.freeze:freeze();print(PROTOCOL)
    else:
        protocol=json.loads(PROTOCOL.read_text(encoding='utf-8'))
        if args.run:run(protocol)
        else:check(protocol);print('Frozen replay preflight passed; no inference')
