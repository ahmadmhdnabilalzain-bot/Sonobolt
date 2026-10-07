"""Explicit four-condition accompanied-vocal development experiment."""
import argparse,importlib.metadata,json,math,sys,time,uuid
from pathlib import Path
from djai.audio import ROOT,executable
from djai.cache import atomic_json,file_hash
OUT=ROOT/'benchmarks/accompanied-vocal-gates';PROTOCOL=OUT/'protocol.json'
CONDITIONS=[(m,w) for m in ('cnn6','cnn14') for w in (2,10)]
MODULES=['vocal_worker.py','sound_tags.py','tag_model.py','tag_model_cnn14.py','audio.py','cache.py','jobs.py']
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def identities():
 from djai.tag_model import installed_tag_model
 from djai.tag_model_cnn14 import installed_tag_model_cnn14
 models={'cnn6':installed_tag_model(),'cnn14':installed_tag_model_cnn14()}
 if any(x is None for x in models.values()):raise ValueError('Models must already be installed')
 return {'models':models,'code':{str(p):file_hash(p) for p in [Path(__file__),*sorted((ROOT/'src/djai').glob('*.py'))]},'python':sys.version,'executable_sha256':file_hash(Path(sys.executable)),'packages':{d.metadata['Name']:d.version for d in importlib.metadata.distributions() if d.metadata['Name']},'decoders':{n:file_hash(Path(executable(n))) for n in ('ffmpeg','ffprobe')}}
def freeze():
 if PROTOCOL.exists():raise FileExistsError('Preserve frozen protocol')
 jam=ROOT/'benchmarks/jam-alt-production/protocol.json';negative=ROOT/'benchmarks/turbo-production-gates/protocol.json'
 j=read(jam);n=read(negative);cases=[{**c,'class':'vocal_positive'} for c in j['cases']]+[{**c,'class':'negative_control'} for c in n['cases'] if c['kind']=='negative']
 if len(cases)!=14 or len({c['id'] for c in cases})!=14 or sum(c['class']=='vocal_positive' for c in cases)!=8:raise ValueError('Expected8positive6negative')
 hashes={str(jam):file_hash(jam),str(negative):file_hash(negative),**j['input_hashes']}
 for c in cases:
  if not 0<c['duration_seconds']<=30 or file_hash(Path(c['source']))!=c['sha256']:raise ValueError('Source identity/duration')
  hashes[c['source']]=c['sha256']
 p={'status':'frozen_before_predictions','cases':cases,'hashes':hashes,'identities':identities(),'conditions':CONDITIONS,'thresholds':[.2,.5],'resources':{'memory_mib':3072,'timeout_seconds':600,'available_memory_floor_mib':256,'serial':True},'metric':'Wholeclip max vocal_score >= fixed threshold; duration fractions weighted by actual unpadded interval duration. This is prospective gate evidence, not an ASR production run.','padding':'Last partial window zero padded to model context including clips shorter than10seconds; silence measured before padding, silence<-70dBFS uses zero scores.','limitations':['8reference-assisted excerpts from4songs;3vocablepositives stillhumanvoice.','Six previously evaluated guitar/silence controls reused as development.','Known prior failures motivated comparison; no unbiased model selection or threshold fitting.','Prior VocalSet comparisons showed limited Cnn14 singing evidence. No promised fix or default promotion.','Training overlap unknown; scores uncalibrated.']}
 OUT.mkdir(parents=True,exist_ok=True)
 with PROTOCOL.open('x',encoding='utf-8') as f:json.dump(p,f,ensure_ascii=False,indent=2)
 snapshot=OUT/'frozen-code';snapshot.mkdir(exist_ok=False)
 for original,h in p['identities']['code'].items():
  source=Path(original)
  if file_hash(source)!=h:raise ValueError('Source changed during snapshot')
  target=snapshot/source.resolve().relative_to(ROOT.resolve());target.parent.mkdir(parents=True,exist_ok=True)
  with target.open('xb') as f:f.write(source.read_bytes())
  if file_hash(target)!=h:raise ValueError('Snapshot identity mismatch')
 atomic_json(snapshot/'manifest.json',{'protocol_sha256':file_hash(PROTOCOL),'files':p['identities']['code']})
 print(PROTOCOL,file_hash(PROTOCOL))
def check(p):
 if read(PROTOCOL)!=p or identities()!=p['identities']:raise ValueError('Frozen implementation changed')
 for original,h in p['identities']['code'].items():
  target=OUT/'frozen-code'/Path(original).resolve().relative_to(ROOT.resolve())
  if file_hash(target)!=h:raise ValueError('Frozen source snapshot changed')
 for name,h in p['hashes'].items():
  if file_hash(Path(name))!=h:raise ValueError('Frozen source/reference changed: '+name)
def evidence(folder):
 out=[]
 try: paths=sorted(folder.glob('job-*/*'))
 except Exception as e:return [{'path':str(folder),'evidence_error':'enumeration: '+type(e).__name__+': '+str(e)}]
 for path in paths:
  row={'path':str(path)}
  try:
   if not path.is_file():continue
   row.update(sha256=file_hash(path),bytes=path.stat().st_size)
   if path.name in ('job-status.json','worker-error.json','job.json'):
    try:row['record']=read(path)
    except Exception as e:row['record_decode_error']=type(e).__name__+': '+str(e)
  except Exception as e:row['evidence_error']=type(e).__name__+': '+str(e)
  out.append(row)
 return out
def metrics(x,case,model,window,manifest):
 if x.get('status')!='complete' or x.get('source_sha256')!=case['sha256']:raise ValueError('Worker status/source')
 if not isinstance(x.get('duration_seconds'),(int,float)) or not math.isfinite(x['duration_seconds']) or abs(x['duration_seconds']-case['duration_seconds'])>.001:raise ValueError('Worker duration mismatch')
 a=x['analysis']
 if a['model']!=manifest or a['window_seconds']!=window:raise ValueError('Model/context mismatch')
 rows=a['intervals'];duration=case['duration_seconds'];prev=0;observations=[]
 if not isinstance(rows,list) or not 1<=len(rows)<=15:raise ValueError('Window count')
 for r in rows:
  start,end,v=r['start_seconds'],r['end_seconds'],r['vocal_score']
  if any(isinstance(z,bool) or not isinstance(z,(int,float)) or not math.isfinite(z) for z in (start,end,v)) or abs(start-prev)>.001 or not start<end<=duration+.001 or not 0<=v<=1:raise ValueError('Invalid interval')
  if abs(start/window-round(start/window))>1e-4 or end-start>window+.001:raise ValueError('Unexpected context alignment')
  scores=r['class_scores']
  if len(scores)!=527 or any(not isinstance(z,(int,float)) or isinstance(z,bool) or not math.isfinite(z) or not 0<=z<=1 for z in scores):raise ValueError('Invalid527scores')
  observations.append({'start_seconds':start,'end_seconds':end,'score':v,'zero_padding_seconds':max(0,window-(end-start)),'rms_dbfs':r['rms_dbfs']});prev=end
 if abs(prev-duration)>.001:raise ValueError('Missing coverage')
 return {'max_vocal_score':max(r['score'] for r in observations),'windows':observations,'thresholds':{str(t):{'any_window_pass':any(r['score']>=t for r in observations),'duration_fraction':sum((r['end_seconds']-r['start_seconds'])*(r['score']>=t) for r in observations)/duration} for t in (.2,.5)}}
def summarize(rows,cases):
 out={}
 for cls in ('vocal_positive','negative_control'):
  ids={c['id'] for c in cases if c['class']==cls};common=sorted(i for i in ids if all(any(r['id']==i and r['condition']==f'{m}-{w}s' and r['status']=='complete' for r in rows) for m,w in CONDITIONS));out[cls]={'expected':len(ids),'common_success_ids':common,'conditions':{}}
  for m,w in CONDITIONS:
   cond=f'{m}-{w}s';valid=[r for r in rows if r['condition']==cond and r['id'] in ids and r['status']=='complete'];matched=[r for r in valid if r['id'] in common]
   out[cls]['conditions'][cond]={'completed':len(valid),'passes':{str(t):sum(r['metrics']['thresholds'][str(t)]['any_window_pass'] for r in valid) for t in (.2,.5)},'common_passes':{str(t):sum(r['metrics']['thresholds'][str(t)]['any_window_pass'] for r in matched) for t in (.2,.5)}}
 return out
def run(p):
 from djai.jobs import run_worker
 check(p);dest=OUT/('evaluation-'+uuid.uuid4().hex);dest.mkdir();r={'status':'running','protocol_sha256':file_hash(PROTOCOL),'cases':[{'id':c['id'],'condition':f'{m}-{w}s','class':c['class'],'status':'not_attempted'} for c in p['cases'] for m,w in CONDITIONS]}
 atomic_json(dest/'results.json',r)
 try:
  for c in p['cases']:
   for m,w in CONDITIONS:
    check(p);folder=dest/(c['id']+'-'+m+'-'+str(w));folder.mkdir();row=next(x for x in r['cases'] if x['id']==c['id'] and x['condition']==f'{m}-{w}s');row.update(status='running',folder=str(folder))
    print('Starting',row['id'],row['condition'],flush=True)
    try:
     x=run_worker(Path(c['source']),folder,module='djai.vocal_worker',result_name='sound-evidence.json',parameters={'model':m,'window_seconds':w},timeout_seconds=600,memory_mib=3072)
     row.update(result_path=x['result_path'],result_sha256=file_hash(Path(x['result_path'])),resources=x['resources'])
     row['metrics']=metrics(x,c,m,w,p['identities']['models'][m]);row['status']='complete'
    except BaseException as e:
     row.update(status='cancelled' if isinstance(e,KeyboardInterrupt) else 'failed',error=type(e).__name__+': '+str(e))
     if not isinstance(e,Exception):raise
    finally:row['job_evidence']=evidence(folder)
    r['summary']=summarize(r['cases'],p['cases']);atomic_json(dest/'results.json',r)
  check(p)
  for row in r['cases']:
   for e in row['job_evidence']:
    if 'sha256' not in e or file_hash(Path(e['path']))!=e['sha256']:raise ValueError('Evidence identity unavailable/changed')
   if 'result_path' in row and file_hash(Path(row['result_path']))!=row['result_sha256']:raise ValueError('Result changed')
  r['evidence_verification']={'status':'verified_bytes','malformed_json_records':sum('record_decode_error' in e for row in r['cases'] for e in row['job_evidence'])}
  r.update(status='complete' if all(x['status']=='complete' for x in r['cases']) else 'complete_with_failures',final_freeze_verified=True)
 except BaseException as e:r.update(status='aborted',fatal_error=type(e).__name__+': '+str(e));atomic_json(dest/'results.json',r);raise
 atomic_json(dest/'results.json',r);print(dest/'results.json')
if __name__=='__main__':
 a=argparse.ArgumentParser();g=a.add_mutually_exclusive_group(required=True);g.add_argument('--freeze',action='store_true');g.add_argument('--run',action='store_true');g.add_argument('--check',action='store_true');v=a.parse_args()
 if v.freeze:freeze()
 else:
  p=read(PROTOCOL);run(p) if v.run else check(p)
