"""Export explicit experimental profile from immutable completed evidence; no inference."""
import csv,json
from pathlib import Path
from djai.audio import ROOT
from djai.cache import atomic_json,file_hash
from djai.instrument_profile import profile_identity,apply_instrument_profile

def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    folder=ROOT/'benchmarks/openmic-calibration/evaluation-bc010e132be84c818c475fd22aa086b0'
    paths={'learned_map':folder/'learned-thresholds.json','calibration_protocol':ROOT/'benchmarks/openmic-calibration/protocol.json','panns_protocol':ROOT/'benchmarks/openmic-pilot/panns-protocol.json','heldout_results':folder/'results.json'}
    learned=read(paths['learned_map']);p=read(paths['panns_protocol']);result=read(paths['heldout_results'])
    if result['status']!='complete' or len(result['calibration'])!=120 or len(result['test'])!=68 or file_hash(paths['learned_map'])!=result['learned_thresholds_sha256'] or file_hash(paths['calibration_protocol'])!=result['protocol_sha256']:raise ValueError('Incomplete/mismatched calibration evidence')
    calibration_protocol=read(paths['calibration_protocol'])
    if file_hash(paths['panns_protocol'])!=calibration_protocol['panns_protocol_sha256']:raise ValueError('PANN mapping protocol changed')
    for name,asset in p['model']['assets'].items():
        if file_hash(ROOT/'models/panns-cnn6'/name)!=asset['sha256']:raise ValueError('Model asset changed')
    with (ROOT/'models/panns-cnn6/labels.csv').open(encoding='utf-8') as f:labels=list(csv.DictReader(f))
    if file_hash(ROOT/'models/panns-cnn6/labels.csv')!=p['model']['assets']['labels.csv']['sha256']:raise ValueError('Label asset changed')
    if any(learned['per_class'][n]['status']!='available' for n in p['class_names']):raise ValueError('Profile requires twenty supported cutoffs')
    profile={'schema':'djai.openmic20.experimental.v1','name':'OpenMIC20 Cnn6 experimental calibrated thresholds','class_names':p['class_names'],'model':p['model'],'mapping':p['mapping'],'vocabulary':[{'id':r['mid'],'label':r['display_name']} for r in labels],
        'thresholds':{n:learned['per_class'][n]['threshold'] for n in p['class_names']},'window_seconds':10,'threshold_operator':'>=',
        'provenance':{n:{'path':str(path),'sha256':file_hash(path)} for n,path in paths.items()},'calibration_support':{n:{k:learned['per_class'][n][k] for k in ['positive_count','negative_count','known_count']} for n in p['class_names']},
        'test_evidence':{'baseline':result['baseline'],'fitted':result['frozen_threshold_evaluation'],'tradeoff':'Known class-recording cells: baseline11TP/0FP/82TN/53FN; fitted47TP/21FP/61TN/17FN. Banjo,cello,ukulele regressed. Piano/synthesizer have no known test negatives.'},
        'attribution':{'dataset':'OpenMIC-2018, Eric Humphrey, Simon Durand, Brian McFee; individual recording licenses/attribution retained in frozen cohort selections.','dataset_source':'https://github.com/cosmir/openmic-2018','model':'PANNs, Qiuqiang Kong et al.; model/checkpoint provenance and asset hashes retained in model manifest.'},
        'limitations':p['limits']+p['taxonomy_mismatches']+['Optional experimental profile only; not a default or calibrated probability model.','Only complete ten-second windows are supported; full-song use is unvalidated extrapolation.']}
    profile['profile_sha256']=profile_identity(profile)
    # Saved held-out replay is implementation parity, not new accuracy evidence.
    for row in result['test']:
        path=Path(row['prediction_path'])
        if file_hash(path)!=row['prediction_sha256']:raise ValueError('Stored prediction changed')
        applied=apply_instrument_profile(read(path),profile)
        if len(applied['windows'])!=1 or applied['windows'][0]['status']!='experimental':raise ValueError('Unexpected held-out duration')
        for i,n in enumerate(p['class_names']):
            actual=applied['windows'][0]['classes'][n]
            if actual['score']!=row['scores'][i] or (actual['decision']=='above_threshold')!=(row['scores'][i]>=profile['thresholds'][n]):raise ValueError('Stored test decision parity failed')
    output=ROOT/'profiles/openmic20-experimental.json';output.parent.mkdir(exist_ok=True)
    if output.exists():
        if read(output)!=profile:raise ValueError('Existing profile differs; do not overwrite')
    else:atomic_json(output,profile)
    print('68 saved clips /1360 class decisions match; implementation parity only.');print(output)
if __name__=='__main__':main()
