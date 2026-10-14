"""Heldout expert-fidelity analysis; predictions are complete before labels join."""
import csv
import hashlib
import json
from pathlib import Path
from collections import defaultdict
import warnings
import zipfile
import numpy as np
from scipy.stats import pearsonr, spearmanr, kendalltau
from sklearn.isotonic import IsotonicRegression

ROOT=Path('/tmp/djai-odaq-quality-reference-20261014')
FROZEN=ROOT/'benchmark-frozen-v2'
PRED=ROOT/'blind-predictions-clock-v3/PREDICTIONS.json'
PREP=ROOT/'audio-prepared-v1'
OUT=ROOT/'evaluation-v1'
PROTOCOL_SHA='3753d1892a84d992f841b84309420011c7a27c21b1f2f5a774d40f7c7a0035da'
SEED=20261014

def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def correlations(cases):
    n=len(cases);families=len({item['family'] for item in cases})
    x=np.asarray([item['pq'] for item in cases],dtype=np.float64)
    y=np.asarray([item['subjective_mean'] for item in cases],dtype=np.float64)
    if n<3 or np.ptp(x)==0 or np.ptp(y)==0:
        return {'status':'undefined_insufficient_or_constant_values','cases':n,'families':families,
            'pearson':None,'spearman':None,'kendall':None}
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        values=[float(fun(x,y).statistic) for fun in (pearsonr,spearmanr,kendalltau)]
    return {'status':'measured','cases':n,'families':families,
        **{name:value if np.isfinite(value) else None for name,value in zip(('pearson','spearman','kendall'),values)}}

def cluster_bootstrap(cases,draws=2000,seed=SEED):
    families=sorted({item['family'] for item in cases})
    if len(families)<2:
        return {'status':'unsupported_fewer_than_two_independent_families','families':len(families),'draws':0}
    groups={family:[item for item in cases if item['family']==family] for family in families}
    random=np.random.default_rng(seed);values={name:[] for name in ('pearson','spearman','kendall')}
    undefined=0
    for _ in range(draws):
        selected=random.choice(families,len(families),replace=True)
        listeners=random.integers(0,26,size=26)
        sample=[]
        for family in selected:
            for item in groups[family]:
                sample.append({**item,'subjective_mean':float(np.mean(item['votes'][listeners]))})
        summary=correlations(sample)
        if summary['status']!='measured':undefined+=1;continue
        for name in values:
            if summary[name] is not None:values[name].append(summary[name])
    return {'status':'estimated_family_and_listener_cluster_bootstrap','families':len(families),
        'draws':draws,'undefined_draws':undefined,'seed':seed,
        'intervals95':{name:list(map(float,np.percentile(scores,[2.5,97.5]))) if scores else None for name,scores in values.items()},
        'valid_draws_by_metric':{name:len(scores) for name,scores in values.items()},
        'limits':'Few families make intervals unstable; intervals are descriptive, not professional parity certification.'}

def order_pairs(cases,draws=2000,seed=SEED):
    random=np.random.default_rng(seed);groups=defaultdict(list)
    for item in cases:groups[item['trial']].append(item)
    failures=[];agree=ties=human_ties=total=0;confident_failures=0
    for trial,items in sorted(groups.items()):
        items=sorted(items,key=lambda item:item['id'])
        for i,left in enumerate(items):
            for right in items[i+1:]:
                human=left['subjective_mean']-right['subjective_mean']
                if human==0:human_ties+=1;continue
                total+=1;model=left['pq']-right['pq']
                if model==0:ties+=1
                elif np.sign(human)==np.sign(model):agree+=1;continue
                differences=left['votes']-right['votes']
                sampled=random.integers(0,26,size=(draws,26))
                interval=list(map(float,np.percentile(np.mean(differences[sampled],axis=1),[2.5,97.5])))
                confident=interval[0]>0 or interval[1]<0
                confident_failures+=int(confident)
                failures.append({'trial':trial,'family':left['family'],'method':left['method'],'domain':left['domain'],
                    'left_id':left['id'],'right_id':right['id'],'left_condition':left['condition'],'right_condition':right['condition'],
                    'left_pq':left['pq'],'right_pq':right['pq'],'left_human_mean':left['subjective_mean'],'right_human_mean':right['subjective_mean'],
                    'failure':'model_tie' if model==0 else 'reversed_order','paired_listener_difference_ci95':interval,
                    'human_difference_interval_excludes_zero':bool(confident)})
    return {'status':'measured_within_trial_orders','strict_human_pairs':total,'human_ties':human_ties,
        'correct_orders':agree,'model_ties':ties,'reversed_orders':total-agree-ties,
        'agreement_fraction':agree/total if total else None,
        'failures_with_human_difference_ci_excluding_zero':confident_failures,'failures':failures,
        'limits':'Individual paired listener intervals are descriptive and unadjusted for multiple comparisons; not an acceptance threshold.'}

def main():
    assert not OUT.exists()
    assert digest(FROZEN/'PROTOCOL-FREEZE.json')==PROTOCOL_SHA
    protocol=json.loads((FROZEN/'PROTOCOL-FREEZE.json').read_bytes())
    labels_path=FROZEN/'HUMAN-LABELS.json'
    assert digest(labels_path)==protocol['human_labels_sha256']
    labels=json.loads(labels_path.read_bytes())['clips']
    assert len(labels)==136 and len({item['id'] for item in labels})==136
    prediction_bytes=PRED.read_bytes();predictions=json.loads(prediction_bytes)
    assert predictions['status']=='complete_blind_diagnostic_predictions' and not predictions['failures']
    assert predictions['protocol_sha256']==PROTOCOL_SHA and predictions['human_labels_read'] is False
    assert predictions['professional_qualified'] is False and len(predictions['batches'])==23
    source_map=json.loads((PREP/'WINDOW-MAP.json').read_bytes())['windows']
    windows={item['id']:item for item in source_map};assert len(windows)==184
    clip_predictions=defaultdict(list);seen=set()
    for batch in predictions['batches']:
        path=Path(batch['scores']);assert digest(path)==batch['scores_sha256']
        result=json.loads(path.read_bytes())
        assert result['status']=='diagnostic_scored' and result['professional_qualified'] is False
        assert result['model_sha256']=='a5a3c2412649cc2384ec525ffd5180ce6c4778f43bed6108e0a1303de04d014e'
        assert digest(Path(batch['guard_receipt']))==batch['guard_receipt_sha256']
        guard=json.loads(Path(batch['guard_receipt']).read_bytes())
        assert guard['status']=='complete' and guard['returncode']==0
        for segment in result['segments']:
            identifier=segment['id'];assert identifier not in seen and identifier in windows;seen.add(identifier)
            expected=windows[identifier]
            assert segment['native_pcm_sha256']==expected['native_pcm_sha256']
            assert segment['source_start_frame']==expected['pack_start_frame'] and segment['source_end_frame']==expected['pack_end_frame']
            pq=float(segment['scores']['PQ']);assert np.isfinite(pq)
            clip_predictions[expected['clip_id']].append(pq)
    assert seen==set(windows)
    # Pair listener scores by actual anonymous participant ids, not CSV order.
    csv_path=ROOT/'range-metadata-v2/ODAQ_results.csv'
    assert digest(csv_path)=='99283f9c67c27e0f7d47cccec366b59b62e971ea6cc9c1672bf6feb2992d601e'
    with zipfile.ZipFile(ROOT/'ODAQ-complete-v2.zip') as archive:
        raw=archive.read('ODAQ/ODAQ_listening_test/ODAQ_results.csv')
        assert hashlib.sha256(raw).hexdigest()==digest(csv_path)
    with csv_path.open(newline='',encoding='utf-8-sig') as stream:ratings=list(csv.DictReader(stream))
    voting=defaultdict(dict)
    for item in ratings:
        key=(item['item'],item['process']);assert item['subject'] not in voting[key]
        voting[key][item['subject']]=float(item['score'])
    subjects=sorted(next(iter(voting.values())))
    assert len(subjects)==26
    cases=[]
    for item in labels:
        assert item['eligible'] is True and item['id'] in clip_predictions
        votes=voting[(item['trial'],item['process'])]
        assert sorted(votes)==subjects
        assert abs(np.mean(list(votes.values()))-item['subjective_mean'])<1e-10
        count=sum(row['clip_id']==item['id'] for row in source_map)
        assert len(clip_predictions[item['id']])==count
        cases.append({**item,'pq':float(np.mean(clip_predictions[item['id']])),
            'window_pq':clip_predictions[item['id']],'votes':np.asarray([votes[subject] for subject in subjects])})
    calibration=[item for item in cases if item['split']=='calibration' and item['condition'].startswith('Q')]
    heldout=[item for item in cases if item['split']=='heldout' and item['condition'].startswith('Q')]
    assert len(calibration)==40 and len(heldout)==45
    assert not ({item['family'] for item in calibration}&{item['family'] for item in heldout})
    summary={'all_heldout':{'raw':correlations(heldout),'bootstrap':cluster_bootstrap(heldout),'orders':order_pairs(heldout)}}
    for domain in ('music','dialogue_mixture'):
        group=[item for item in heldout if item['domain']==domain]
        summary[domain]={'raw':correlations(group),'bootstrap':cluster_bootstrap(group),'orders':order_pairs(group)}
    method_summary={}
    for method in ('LP','PE','SH','TM','UN','DE'):
        group=[item for item in heldout if item['method']==method]
        method_summary[method]={'raw':correlations(group),'bootstrap':cluster_bootstrap(group),'orders':order_pairs(group)}
    fit=IsotonicRegression(increasing=True,out_of_bounds='clip')
    fit.fit([item['pq'] for item in calibration],[item['subjective_mean'] for item in calibration])
    mapped=fit.predict([item['pq'] for item in heldout])
    target=np.asarray([item['subjective_mean'] for item in heldout])
    calibration_result={'status':'calibration_only_increasing_isotonic_fit','calibration_cases':40,'heldout_cases':45,
        'heldout_mae':float(np.mean(np.abs(mapped-target))),'heldout_rmse':float(np.sqrt(np.mean((mapped-target)**2))),
        'x_thresholds':fit.X_thresholds_.tolist(),'y_thresholds':fit.y_thresholds_.tolist(),
        'professional_threshold':None,'heldout_labels_used_for_fit':False}
    secondary=[item for item in cases if item['split']=='heldout']
    report={'status':'evaluated_heldout_expert_technical_fidelity_only','protocol_sha256':PROTOCOL_SHA,
        'predictions_sha256':hashlib.sha256(prediction_bytes).hexdigest(),'prediction_origin':str(PRED),
        'model_sha256':'a5a3c2412649cc2384ec525ffd5180ce6c4778f43bed6108e0a1303de04d014e',
        'licensed_conditions':136,'noncommercial_conditions_excluded':104,'expert_listeners':26,
        'primary':summary,'per_method':method_summary,'calibration':calibration_result,
        'secondary_all_heldout_conditions':{'raw':correlations(secondary),'orders':order_pairs(secondary)},
        'professional_qualified':False,'DJ_taste_qualified':False,'universal_track_support':False,
        'limitations':protocol['limits']+['Per-method music heldout has one source family; population confidence intervals are unsupported.','No direct comparison to official full-dataset/expanded ODAQ rankings because this is a smaller licensed family split.'],
        'implementation_sha256':digest(Path(__file__))}
    OUT.mkdir()
    (OUT/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n')
    safe_cases=[{key:value for key,value in item.items() if key not in ('votes','subjective_scores','archive_entry')} for item in cases]
    (OUT/'JOINED-CASES.json').write_text(json.dumps(safe_cases,indent=2,sort_keys=True,allow_nan=False)+'\n')
    assert digest(FROZEN/'PROTOCOL-FREEZE.json')==PROTOCOL_SHA and PRED.read_bytes()==prediction_bytes
    print(json.dumps({'status':report['status'],'output':str(OUT),'report_sha256':digest(OUT/'REPORT.json'),
        'primary_raw':report['primary']['all_heldout']['raw'],'primary_orders':{key:value for key,value in report['primary']['all_heldout']['orders'].items() if key!='failures'},
        'per_method_raw':{key:value['raw'] for key,value in method_summary.items()},
        'calibration':calibration_result,'professional_qualified':False},indent=2))

if __name__=='__main__':main()
