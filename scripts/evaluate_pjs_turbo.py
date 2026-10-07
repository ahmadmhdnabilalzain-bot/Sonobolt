"""Frozen matched forced-decoding development comparison; explicit freeze/run."""
import argparse,importlib.metadata,json,uuid
from pathlib import Path
from djai.cache import atomic_json,file_hash
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'benchmarks/pjs-turbo-comparison';PROTOCOL=OUT/'protocol.json'

def codes():
 names=['lyrics_policy_diagnostic_worker.py','turbo_probe_worker.py','turbo_lyric_model.py','turbo_int8_model.py','lyrics_worker.py','fast_lyric_model.py','audio.py','jobs.py','cache.py','text_evaluation.py']
 return {str(p):file_hash(p) for p in [Path(__file__),*[ROOT/'src/djai'/n for n in names]]}
def versions():return {d.metadata['Name']:d.version for d in importlib.metadata.distributions() if d.metadata['Name']}
def models():
 from djai.fast_lyric_model import installed_fast_model
 from djai.turbo_int8_model import installed_turbo_int8_model
 return {'small-int8':installed_fast_model(),'turbo-int8':installed_turbo_int8_model()}
def freeze():
 if PROTOCOL.exists():raise ValueError('Refuse overwrite frozen protocol')
 selection=ROOT/'benchmarks/pjs-validation/selection.json';negative=ROOT/'benchmarks/lyrics-policy-diagnostic/protocol.json'
 refs=json.loads(selection.read_text(encoding='utf-8'));controls=json.loads(negative.read_text(encoding='utf-8'))['negative_controls']
 cases=[];hashes={str(p):file_hash(p) for p in [selection,negative,selection.with_name('selection-frozen.json')]}
 for item in refs['items']:
  for kind in ('song','speech'):
   a=item['audio'][kind];cases.append({'id':item['id']+'-'+kind,'group':item['id'],'kind':kind,'source':a['audio_path'],'sha256':a['sha256'],'reference':item['original_script_text'],'duration_seconds':a['duration_seconds']})
 for c in controls:cases.append({**c,'group':c['id'],'kind':'negative'})
 if len(cases)!=18 or len(controls)!=6:raise ValueError('Expected 12 positive / six negative cases')
 for c in cases:
  if not 0<c['duration_seconds']<=30 or file_hash(Path(c['source']))!=c['sha256']:raise ValueError('Case identity or duration mismatch')
  hashes[c['source']]=c['sha256']
 p={'status':'frozen_before_predictions','cases':cases,'file_hashes':hashes,'code_hashes':codes(),'environment_versions':versions(),'models':models(),'backends':['small-int8','turbo-int8'],'turbo_checkpoint_profile':'prequantized-int8','resources':{'memory_mib':3072,'timeout_seconds':600,'available_memory_floor_mib':256,'serial':True},'decoder':{'language':None,'beam_size':3,'temperature':0,'word_timestamps':True,'condition_on_previous_text':False,'vad_filter':False,'reference_prompt':None,'outer_gates_bypassed':True,'upstream_filters_unchanged':True},'scoring':'Only fixed CURRENT outer segment policy. Separately report raw diagnostic candidate text when untruncated. Raw and normalized CER; no Japanese WER. No upstream_override scoring.','limitations':refs['limitations']+['Six negative controls reused from earlier development experiments.','Pair dependence and one singer preclude independent population claims.','No threshold fitting, prompt tuning or default promotion.']}
 OUT.mkdir(exist_ok=True);atomic_json(PROTOCOL,p)
def check(p):
 if codes()!=p['code_hashes'] or versions()!=p['environment_versions'] or models()!=p['models'] or json.loads(PROTOCOL.read_text(encoding='utf-8'))!=p:raise ValueError('Frozen code/model/package/protocol changed')
 for path,h in p['file_hashes'].items():
  if file_hash(Path(path))!=h:raise ValueError('Frozen source/reference changed: '+path)
def summarize(rows):
 output={}
 for backend in ('small-int8','turbo-int8'):
  output[backend]={}
  for kind in ('song','speech','negative'):
   subset=[r for r in rows if r['backend']==backend and r['kind']==kind];valid=[r for r in subset if r['status']=='complete']
   s={'attempted':len(subset),'complete':len(valid),'failed':len(subset)-len(valid)}
   if kind=='negative':s.update(false_nonempty_current=sum(r['current']['nonempty'] for r in valid),characters_current=sum(r['current']['characters'] for r in valid))
   else:
    for scope in ('current','raw_candidates'):
     scored=[r[scope]['metrics'] for r in valid if r[scope]['metrics'] is not None]
     s[scope]={'scored':len(scored)}
     for metric in ('raw_characters','normalized_characters'):
      errors=sum(x[metric]['errors'] for x in scored);den=sum(x[metric]['reference_codepoints'] for x in scored)
      s[scope][metric]={'errors':errors,'reference_codepoints':den,'micro_cer':errors/den if den else None}
   output[backend][kind]=s
 return output
def run(p):
 from djai.jobs import run_worker
 from djai.lyrics_policy_diagnostic_worker import compare_policies
 from djai.text_evaluation import score_text_detailed
 check(p);dest=OUT/('evaluation-'+uuid.uuid4().hex);dest.mkdir();result={'status':'running','protocol_sha256':file_hash(PROTOCOL),'cases':[]}
 for case in p['cases']:
  for backend in p['backends']:
   check(p);row={k:case[k] for k in ('id','group','kind','sha256')};row['backend']=backend
   print('Starting '+case['id']+' '+backend,flush=True)
   try:
    module,name=('djai.lyrics_policy_diagnostic_worker','lyrics-policy-diagnostic.json') if backend=='small-int8' else ('djai.turbo_probe_worker','turbo-probe.json')
    x=run_worker(Path(case['source']),dest,module=module,result_name=name,parameters=({'checkpoint_profile':'prequantized-int8'} if backend=='turbo-int8' else {}),timeout_seconds=600,memory_mib=3072)
    if x['status']!='complete' or x['source_sha256']!=case['sha256'] or x['model']!=p['models'][backend]:raise ValueError('Worker identity/status mismatch')
    if backend=='turbo-int8' and x['configuration'].get('checkpoint_profile')!='prequantized-int8':raise ValueError('Turbo checkpoint profile mismatch')
    windows=x['windows'] if backend=='small-int8' else [x['decoder_diagnostics']]
    current=compare_policies(windows)['current'];truncated=current['diagnostic_truncated']
    raw=''.join(s['text'] for w in windows for s in w.get('decoder_segments',[]) if isinstance(s.get('text'),str))
    current['metrics']=None if truncated else score_text_detailed(case['reference'],current['text'],word_policy='none')
    rawrow={'text':raw,'diagnostic_truncated':truncated,'nonempty':bool(raw.strip()),'characters':len(raw),'metrics':None if truncated else score_text_detailed(case['reference'],raw,word_policy='none')}
    row.update(status='complete',current=current,raw_candidates=rawrow,resources=x['resources'],result_path=x['result_path'],result_sha256=file_hash(Path(x['result_path'])),language_hypotheses=x.get('language_hypotheses'))
   except Exception as e:row.update(status='failed',error=str(e))
   result['cases'].append(row);result['summary']=summarize(result['cases']);atomic_json(dest/'results.json',result);print(case['id']+' '+backend+' '+row['status'],flush=True)
 check(p)
 for r in result['cases']:
  if r['status']=='complete' and file_hash(Path(r['result_path']))!=r['result_sha256']:raise ValueError('Output changed')
 result['status']='complete' if all(r['status']=='complete' for r in result['cases']) else 'complete_with_failures';result['final_freeze_verified']=True
 result['paired_groups']=[{'group':g,'case_ids':[r['id'] for r in result['cases'] if r['group']==g]} for g in sorted({r['group'] for r in result['cases'] if r['kind']!='negative'})]
 atomic_json(dest/'results.json',result);print(dest/'results.json')
if __name__=='__main__':
 a=argparse.ArgumentParser();g=a.add_mutually_exclusive_group();g.add_argument('--freeze',action='store_true');g.add_argument('--run',action='store_true');v=a.parse_args()
 if v.freeze:freeze();print(PROTOCOL)
 else:
  p=json.loads(PROTOCOL.read_text(encoding='utf-8'));run(p) if v.run else check(p)
