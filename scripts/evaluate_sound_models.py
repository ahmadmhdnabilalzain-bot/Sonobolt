"""Frozen development comparison: existing Cnn6 and fresh Cnn14, ten-second context."""
import csv, hashlib, inspect, json, uuid
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from djai.audio import ROOT, probe
from djai.cache import atomic_json, file_hash
from djai.jobs import run_worker
from djai.tag_model import installed_tag_model, Cnn6Inference, MODEL_ROOT
from djai.tag_model_cnn14 import installed_tag_model_cnn14
from djai.sound_tags import sound_groups, content_candidate

DEST=ROOT/'benchmarks/sound-model-development'
PRIOR=ROOT/'benchmarks/sound-context-development'
BASE=PRIOR/'evaluation-8adb455bdb614258a5fcc098cb00472a/results.json'

def read(path):return json.loads(path.read_text(encoding='utf-8'))

def metrics(analysis,duration):
    rows=analysis['intervals']; proportions={};presence=0
    for row in rows:
        weight=(row['end_seconds']-row['start_seconds'])/duration
        key=row['candidate_content_type'];proportions[key]=proportions.get(key,0)+weight
        presence+=weight*(row['vocal_score']>=.5)
    return dict(candidate_duration_proportions=proportions,vocal_presence_duration_proportion=presence,
        any_vocal_window=any(r['vocal_score']>=.5 for r in rows),majority_vocal_presence=presence>.5,
        majority_vocal_only=proportions.get('vocal_only',0)>.5,
        majority_instrumental_only=proportions.get('instrumental_only',0)>.5,
        max_vocal_score=max(r['vocal_score'] for r in rows))

def main():
    prior=read(PRIOR/'selection.json');base=read(BASE)
    cnn6=installed_tag_model();cnn14=installed_tag_model_cnn14()
    if cnn6!=prior['model'] or cnn14 is None:raise ValueError('Frozen Cnn6 model changed or Cnn14 missing')
    for name in ['labels.csv','ontology.json']:
        if cnn6['assets'][name]['sha256']!=cnn14['assets'][name]['sha256']:raise ValueError('Taxonomy differs')
    # Ontology-only object avoids loading either neural checkpoint in this parent.
    model=object.__new__(Cnn6Inference)
    with (MODEL_ROOT/'labels.csv').open(encoding='utf-8') as stream:model.labels=list(csv.DictReader(stream))
    model.ontology={r['id']:r for r in read(MODEL_ROOT/'ontology.json')}
    voice,instruments,excluded=sound_groups(model)
    baseline={r['id']:r for r in base['results'] if r['window_seconds']==10}
    if len(baseline)!=14 or len(prior['items'])!=14:raise ValueError('Expected frozen fourteen sources')
    for item in prior['items']:
        if file_hash(Path(item['audio_path']))!=item['audio_sha256']:raise ValueError('Source hash changed')
        if not 0<probe(Path(item['audio_path']))['duration_seconds']<=30:raise ValueError('Duration budget')
        row=baseline[item['id']];path=Path(row['prediction_path'])
        if row['status']!='complete' or file_hash(path)!=row['prediction_sha256']:raise ValueError('Baseline integrity')
        pred=read(path)
        if pred['source_sha256']!=item['audio_sha256'] or pred['model']!=cnn6 or pred['window_seconds']!=10 or pred['excluded_vocal_instrument_ids']!=excluded:raise ValueError('Baseline identity/policy mismatch')
        for interval in pred['intervals']:
            scores=np.asarray(interval['class_scores']);v=float(max(scores[voice]));i=float(max(scores[instruments]))
            if v!=interval['vocal_score'] or i!=interval['instrument_score'] or content_candidate(v,i,interval['rms_dbfs'])!=interval['candidate_content_type']:raise ValueError('Baseline current taxonomy/threshold parity failed')
    policy={'frozen_before_predictions':True,'items':prior['items'],'baseline_selection_sha256':file_hash(PRIOR/'selection.json'),
        'baseline_results_path':str(BASE),'baseline_results_sha256':file_hash(BASE),'models':{'cnn6':cnn6,'cnn14':cnn14},
        'window_seconds':10,'historical_policy_file_sha256':prior['sound_policy_sha256'],
        'current_policy_file_sha256':file_hash(ROOT/'src/djai/sound_tags.py'),
        'function_sha256':{f.__name__:hashlib.sha256(inspect.getsource(f).encode()).hexdigest() for f in [sound_groups,content_candidate]},
        'baseline_validation':'Every stored 527-class interval recomputed exactly under current taxonomy and content thresholds; whole file changed for optional adapter support.',
        'protocol':'Same frozen 6 singing positives and 8 acoustic guitar protocol negatives; fresh Cnn14 runs, historical Cnn6 ten-second baseline reused. Consecutive windows, last window zero padded; silence gate -70 dBFS.',
        'metrics':'Any vocal window >=0.5; duration majority (>0.5) vocal presence, vocal_only, instrumental_only. Existing content thresholds unchanged.',
        'limits':['Development comparison; model selection motivated by prior failures, not unbiased model selection.', 'Training overlap unknown. Clip protocol labels are not detailed human timings.', 'GuitarSet sources share a lead sheet; no broad genre or instrument generalization.', 'No threshold tuning or default promotion. Scores uncalibrated.'],
        'resource_limits':{'memory_mib':3072,'timeout_seconds':600,'available_memory_floor_mib':256,'max_audio_seconds':30}}
    DEST.mkdir(parents=True,exist_ok=True);selection=DEST/'selection.json'
    if selection.exists():
        if read(selection)!=policy:raise ValueError('Frozen selection changed')
    else:atomic_json(selection,policy)
    folder=DEST/('evaluation-'+uuid.uuid4().hex);folder.mkdir()
    record={'status':'running','selection_sha256':file_hash(selection),'script_sha256':file_hash(Path(__file__)), 'results':[],'limits':policy['limits']}
    for item in prior['items']:
        old=baseline[item['id']];pred=read(Path(old['prediction_path']))
        record['results'].append(dict(old,model='cnn6',reused_baseline=True,**{'max_vocal_score':metrics(pred,pred['duration_seconds'])['max_vocal_score']}))
    atomic_json(folder/'results.json',record)
    for item in prior['items']:
        row={'id':item['id'],'reference_group':item['reference_group'],'model':'cnn14','window_seconds':10,'reused_baseline':False}
        try:
            if file_hash(ROOT/'src/djai/sound_tags.py')!=policy['current_policy_file_sha256']:raise ValueError('Policy changed during experiment')
            result=run_worker(Path(item['audio_path']),folder,module='djai.vocal_worker',result_name='sound-evidence.json',parameters={'model':'cnn14','window_seconds':10},timeout_seconds=600,memory_mib=3072)
            if result['source_sha256']!=item['audio_sha256'] or result['analysis']['model']!=cnn14:raise ValueError('Output identity mismatch')
            row.update(status='complete',resources=result['resources'],prediction_path=result['result_path'],prediction_sha256=file_hash(Path(result['result_path'])),**metrics(result['analysis'],result['duration_seconds']))
        except (ValueError,OSError,KeyError) as error:row.update(status='failed',error=str(error))
        record['results'].append(row);atomic_json(folder/'results.json',record)
        print(item['id'],row['status'],row.get('max_vocal_score'),flush=True)
    record['summary']=[]
    for group in sorted({i['reference_group'] for i in prior['items']}):
        for name in ['cnn6','cnn14']:
            rows=[r for r in record['results'] if r['status']=='complete' and r['reference_group']==group and r['model']==name]
            record['summary'].append({'reference_group':group,'model':name,'completed_clips':len(rows),**{k:sum(r[k] for r in rows) for k in ['any_vocal_window','majority_vocal_presence','majority_vocal_only','majority_instrumental_only']},'macro_vocal_presence_duration_proportion':float(np.mean([r['vocal_presence_duration_proportion'] for r in rows])) if rows else None})
    record['status']='complete' if all(r['status']=='complete' for r in record['results']) else 'partial'
    atomic_json(folder/'results.json',record);print(folder/'results.json',flush=True)

if __name__=='__main__':main()
