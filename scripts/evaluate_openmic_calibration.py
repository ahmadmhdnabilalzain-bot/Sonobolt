"""Disjoint OpenMIC calibration/held-out experiment; no deployed defaults."""
import argparse,json,uuid
from pathlib import Path
import numpy as np
from djai.audio import ROOT,probe
from djai.cache import atomic_json,file_hash
from djai.jobs import run_worker
from djai.tag_model import installed_tag_model
from djai.instrument_evaluation import evaluate_instruments
from djai.instrument_thresholds import fit_thresholds,evaluate_thresholds
from evaluate_openmic_pilot import aggregate

DEST=ROOT/'benchmarks/openmic-calibration'
PANN=ROOT/'benchmarks/openmic-pilot/panns-protocol.json'
PATHS={'calibration':DEST/'calibration-selection.json','test':DEST/'test-selection.json','pilot':ROOT/'benchmarks/openmic-pilot/selection.json'}
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def matrices(rows):return ([r['reference']['labels'] for r in rows],[r['scores'] for r in rows],[r['reference']['known_mask'] for r in rows])

def preflight():
    p=read(PANN);cohorts={k:read(path) for k,path in PATHS.items()}
    if installed_tag_model()!=p['model']:raise ValueError('Frozen Cnn6 model changed')
    for name,h in p['source_implementation_sha256'].items():
        if file_hash(ROOT/'src/djai'/name)!=h:raise ValueError('Frozen PANN implementation changed: '+name)
    audit={};seen={k:set() for k in ['id','source_sha256','recording_group','artist_id']}
    for cohort,d in cohorts.items():
        if d['class_names']!=p['class_names'] or len(d['items'])!={'calibration':120,'test':68,'pilot':35}[cohort]:raise ValueError('Frozen cohort size/order changed')
        groups={k:set() for k in seen}
        for item in d['items']:
            for key in seen:
                value=item.get(key)
                if not isinstance(value,str) or not value.strip() or value in groups[key]:raise ValueError('Missing or repeated identity: '+key)
                groups[key].add(value)
            source=Path(item['audio_path'])
            if file_hash(source)!=item['source_sha256']:raise ValueError('Source identity mismatch')
            if abs(probe(source)['duration_seconds']-10)>1e-4:raise ValueError('Expected ten-second excerpts')
        for key in seen:
            if seen[key]&groups[key]:raise ValueError('Cohort leakage in '+key)
            seen[key]|=groups[key]
        evaluate_instruments([r['labels'] for r in d['items']],np.zeros((len(d['items']),20)),[r['known_mask'] for r in d['items']],class_names=p['class_names'])
        audit[cohort]={'samples':len(d['items']),'identity_counts':{k:len(v) for k,v in groups.items()},'selection_sha256':file_hash(PATHS[cohort])}
    policy={'frozen_before_predictions':True,'panns_protocol_path':str(PANN),'panns_protocol_sha256':file_hash(PANN),'cohorts':audit,
        'mapping_and_aggregation':'Exact frozen prior PANN20 mapping, Cnn6/10sec; maximum mapped score within each window then duration-weighted clip mean.',
        'fit':{'min_positive':5,'min_negative':5,'objective':'balanced accuracy','ties':'higher threshold','operator':'>='},
        'baseline_threshold':.5,'workflow':'Complete calibration predictions first; any calibration failure aborts fitting/test inference. Atomically freeze learned map and hash before any test predictions. Test labels never fit thresholds.',
        'implementation_sha256':{str(path):file_hash(path) for path in [ROOT/'src/djai/instrument_thresholds.py',ROOT/'src/djai/instrument_evaluation.py',ROOT/'scripts/evaluate_openmic_pilot.py']},
        'resource_limits':{'clips':188,'audio_seconds':1880,'memory_mib':3072,'timeout_seconds_per_job':600,'available_memory_floor_mib':256},
        'test_quota_deficits':cohorts['test'].get('missing_quota'),'limits':['Calibration experiment, no default switch or probability-calibration claim.',
            'Test piano/synthesizer have no known negatives; specificity/balanced accuracy are undefined for such classes.',
            'Enriched licensed cohorts do not estimate population prevalence. Unknown cells excluded.',
            'Declared sample/hash/recording-group/artist disjointness verified across calibration,test,original pilot; encoder training overlap remains unknown.','Test failures are recorded and metrics cover successful predictions only.']}
    path=DEST/'protocol.json'
    if path.exists():
        if read(path)!=policy:raise ValueError('Frozen calibration protocol changed')
    else:atomic_json(path,policy)
    return p,cohorts,policy

def run_phase(name,items,folder,p,record):
    phase=folder/name;phase.mkdir()
    for item in items:
        row={'id':item['id'],'reference':item}
        try:
            if file_hash(Path(item['audio_path']))!=item['source_sha256']:raise ValueError('Source changed after preflight')
            if any(file_hash(ROOT/'src/djai'/n)!=h for n,h in p['source_implementation_sha256'].items()):raise ValueError('PANN implementation changed')
            result=run_worker(Path(item['audio_path']),phase,module='djai.vocal_worker',result_name='sound-evidence.json',parameters={'model':'cnn6','window_seconds':10},timeout_seconds=600,memory_mib=3072)
            if result['source_sha256']!=item['source_sha256'] or result['analysis']['model']!=p['model'] or result['analysis']['window_seconds']!=10:raise ValueError('Worker identity/config mismatch')
            row.update(status='complete',scores=aggregate(result['analysis'],result['duration_seconds'],p),resources=result['resources'],prediction_path=result['result_path'],prediction_sha256=file_hash(Path(result['result_path'])))
        except (ValueError,RuntimeError,ImportError,OSError,KeyError) as error:row.update(status='failed',error=str(error))
        record[name].append(row);atomic_json(folder/'results.json',record)
        print(name,len(record[name]),len(items),item['id'],row['status'],flush=True)
    return all(r['status']=='complete' for r in record[name])

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run',action='store_true');args=parser.parse_args()
    p,cohorts,policy=preflight()
    if not args.run:print('Protocol/preflight ready; no inference:',DEST/'protocol.json');return
    folder=DEST/('evaluation-'+uuid.uuid4().hex);folder.mkdir()
    record={'status':'calibration_running','protocol_sha256':file_hash(DEST/'protocol.json'),'script_sha256':file_hash(Path(__file__)),'calibration':[],'test':[],'limits':policy['limits']};atomic_json(folder/'results.json',record)
    if not run_phase('calibration',cohorts['calibration']['items'],folder,p,record):
        record.update(status='aborted_calibration_failure',fit_performed=False,test_inference_started=False);atomic_json(folder/'results.json',record);print(folder/'results.json');return
    for path,h in policy['implementation_sha256'].items():
        if file_hash(Path(path))!=h:raise ValueError('Calibration implementation changed')
    learned=fit_thresholds(*matrices(record['calibration']),class_names=p['class_names'],min_positive=5,min_negative=5)
    frozen=folder/'learned-thresholds.json';atomic_json(frozen,learned)
    record.update(status='test_running',fit_performed=True,learned_thresholds_path=str(frozen),learned_thresholds_sha256=file_hash(frozen),test_inference_started=True)
    atomic_json(folder/'results.json',record)  # Persisted before the first test job.
    run_phase('test',cohorts['test']['items'],folder,p,record)
    if file_hash(frozen)!=record['learned_thresholds_sha256']:raise ValueError('Frozen thresholds changed')
    valid=[r for r in record['test'] if r['status']=='complete']
    if valid:
        arrays=matrices(valid);baseline=evaluate_instruments(*arrays,class_names=p['class_names'],threshold=.5)
        for r in baseline['per_class'].values():
            r['specificity']=r['tn']/r['negative_count'] if r['negative_count'] else None
            r['balanced_accuracy']=.5*(r['recall']+r['specificity']) if r['recall'] is not None and r['specificity'] is not None else None
        defined=[r['balanced_accuracy'] for r in baseline['per_class'].values() if r['balanced_accuracy'] is not None]
        baseline['macro_balanced_accuracy']=sum(defined)/len(defined) if defined else None;baseline['balanced_accuracy_defined_class_count']=len(defined)
        record.update(baseline=baseline,frozen_threshold_evaluation=evaluate_thresholds(*arrays,read(frozen),class_names=p['class_names']))
    record.update(status='complete' if len(valid)==68 else 'partial_test',test_attempted_count=len(record['test']),test_completed_count=len(valid),test_failed_count=len(record['test'])-len(valid),metrics_scope='Successful test predictions only; all failures retained.')
    atomic_json(folder/'results.json',record);print(folder/'results.json')
if __name__=='__main__':main()
