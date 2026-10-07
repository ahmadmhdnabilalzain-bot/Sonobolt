"""Frozen negative diagnostic and offline positive policy comparison."""
import argparse,importlib.metadata,json,uuid
from pathlib import Path
import numpy as np
import soundfile as sf
from djai.cache import file_hash,atomic_json
from djai.fast_lyric_model import installed_fast_model
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'benchmarks/lyrics-policy-diagnostic';PROTOCOL=OUT/'protocol.json'

def code():return {str(p.relative_to(ROOT)):file_hash(p) for p in [Path(__file__),*[ROOT/'src/djai'/x for x in ['lyrics_policy_diagnostic_worker.py','lyrics_worker.py','jobs.py','audio.py','fast_lyric_model.py','text_evaluation.py','cache.py']]]}
def versions():return {d.metadata['Name']:d.version for d in importlib.metadata.distributions() if d.metadata['Name']}
def freeze():
    if PROTOCOL.exists():raise ValueError('Refuse overwrite')
    OUT.mkdir(exist_ok=True);sources={};controls=[]
    manifest=ROOT/'benchmarks/guitarset-pilot/manifest.json';m=json.loads(manifest.read_text(encoding='utf-8'));sources[str(manifest)]=file_hash(manifest)
    selected=[]
    for style in ['solo','comp']:selected.extend(sorted([i for i in m['items'] if i['style']==style],key=lambda x:x['id'])[:2])
    if len(selected)!=4:raise ValueError('Expected two solo/two comping examples')
    for item in selected:
        path=Path(item['audio_path']);info=sf.info(path)
        if file_hash(path)!=item['audio_sha256'] or info.duration>30:raise ValueError('Guitar identity')
        sources[str(path)]=item['audio_sha256']
        controls.append({'id':'guitar-'+item['id'],'source':str(path),'sha256':item['audio_sha256'],'duration_seconds':info.duration,'reference':'','origin':item,
            'reference_basis':'GuitarSet solo/comping guitar performance protocol, not absence inferred from model output. No manual lexical-background audit; retain this assumption.'})
    for seconds in [5,20]:
        path=OUT/f'silence-{seconds}s.wav';sf.write(path,np.zeros(seconds*16000,dtype=np.float32),16000,subtype='FLOAT')
        sources[str(path)]=file_hash(path);controls.append({'id':f'silence-{seconds}s','source':str(path),'sha256':file_hash(path),'duration_seconds':seconds,'reference':'','origin':'Generated exact digital zero mono float32 at16kHz','reference_basis':'Constructed zero signal contains no lexical speech or singing.'})
    pjs=ROOT/'benchmarks/pjs-pilot';old=pjs/'lyrics-evaluation-7a7fa8535d2b45d5b73278512e24bbb8/results.json';replay=pjs/'rejection-evaluation-42626d1dacc749c88ed28c41e0a67519/results.json';text=pjs/'text-reference.json'
    positives=json.loads(replay.read_text(encoding='utf-8'))
    for p in [old,replay,text]:sources[str(p)]=file_hash(p)
    for c in positives['cases']:sources[c['result_path']]=c['result_sha256']
    result={'version':'lyrics-policy-diagnostic-1','negative_controls':controls,'file_hashes':sources,'code_hashes':code(),'environment_versions':versions(),'model':installed_fast_model(),
        'saved_positive_replay':str(replay),'saved_speech_results':str(old),'text_reference':str(text),
        'policy':'Current finitevalid text/timing + avg_logprob>=-1 + no_speech<=.6; comparator permits no_speech>.6 only if avg_logprob>-1, matching upstream strict override. No thresholds tuned.',
        'selection':'First two sorted existing GuitarSet IDs for each solo/comp style; silence5s/20s declared before predictions.',
        'resources':{'memory_mib':3072,'timeout_seconds':600,'available_memory_floor_mib':256,'serial':True},
        'limits':['Outer vocal/level gates bypassed ONLY by separate negative diagnostic worker; upstream filters/decoder parameters unchanged.','Positive6song cases previously observed; developmental, not independent validation.','Speech accepted evidence supports retention only; discarded candidates unavailable.','One GuitarSet lead sheet with paired/related performers; no independent six-negative population sample claim.','Repetition statistics descriptive, no new rejection rule.','No production default change.']}
    atomic_json(PROTOCOL,result)
def check(p):
    if code()!=p['code_hashes'] or versions()!=p['environment_versions'] or installed_fast_model()!=p['model']:raise ValueError('Frozen implementation/model/environment changed')
    if json.loads(PROTOCOL.read_text(encoding='utf-8'))!=p:raise ValueError('Protocol changed')
    for path,h in p['file_hashes'].items():
        if file_hash(Path(path))!=h:raise ValueError('Frozen file changed: '+path)
def run(p):
    from djai.jobs import run_worker
    from djai.lyrics_policy_diagnostic_worker import compare_policies
    from djai.text_evaluation import score_text_detailed
    check(p);dest=OUT/('evaluation-'+uuid.uuid4().hex);dest.mkdir();result={'protocol_sha256':file_hash(PROTOCOL),'negative_cases':[],'positive_cases':[],'speech_retention':[],'status':'running'}
    refs={i['id']:i['original_script_text'] for i in json.loads(Path(p['text_reference']).read_text(encoding='utf-8'))['items']}
    for case in json.loads(Path(p['saved_positive_replay']).read_text(encoding='utf-8'))['cases']:
        evidence=json.loads(Path(case['result_path']).read_text(encoding='utf-8'));policies=compare_policies(evidence['windows'])
        for value in policies.values():value['metrics']=None if value['diagnostic_truncated'] else score_text_detailed(refs[case['id'].removesuffix('-song')],value['text'],word_policy='none')
        result['positive_cases'].append({'id':case['id'],'policies':policies})
    for case in json.loads(Path(p['saved_speech_results']).read_text(encoding='utf-8'))['cases']:
        if case['kind']=='speech':result['speech_retention'].append({'id':case['id'],'accepted_text':case['backends']['small-int8']['text'],'metrics':case['backends']['small-int8']['metrics'],'scope':'Already accepted speech retained by both nested policies; raw discarded speech not compared.'})
    for control in p['negative_controls']:
        check(p);print('Starting '+control['id'],flush=True);row={'id':control['id'],'reference_basis':control['reference_basis']}
        try:
            x=run_worker(Path(control['source']),dest,module='djai.lyrics_policy_diagnostic_worker',result_name='lyrics-policy-diagnostic.json',parameters={},timeout_seconds=600,memory_mib=3072)
            if x['source_sha256']!=control['sha256']:raise ValueError('Worker source mismatch')
            row.update({'status':'complete','policies':x['policies'],'resources':x['resources'],'internal_skip_events':[w['internal_skip_events'] for w in x['windows']], 'result_path':x['result_path'],'result_sha256':file_hash(Path(x['result_path']))})
        except Exception as error:row.update({'status':'failed','error':str(error)})
        result['negative_cases'].append(row);atomic_json(dest/'results.json',result);print(control['id']+' '+row['status'],flush=True)
    check(p)
    for row in result['negative_cases']:
        if row['status']=='complete' and file_hash(Path(row['result_path']))!=row['result_sha256']:raise ValueError('Output changed before publication')
    result['status']='complete' if all(x['status']=='complete' for x in result['negative_cases']) else 'complete_with_failures';result['final_freeze_verified']=True;atomic_json(dest/'results.json',result);print(dest/'results.json')
if __name__=='__main__':
    a=argparse.ArgumentParser();g=a.add_mutually_exclusive_group();g.add_argument('--freeze',action='store_true');g.add_argument('--run',action='store_true');args=a.parse_args()
    if args.freeze:freeze();print(PROTOCOL)
    else:
        p=json.loads(PROTOCOL.read_text(encoding='utf-8'));run(p) if args.run else check(p)
