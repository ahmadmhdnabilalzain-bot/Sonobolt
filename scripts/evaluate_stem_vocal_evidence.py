"""Frozen threshold-free estimated vocal-stem evidence development experiment."""
import argparse,json,math,uuid
from pathlib import Path
from djai.audio import ROOT,probe
from djai.cache import atomic_json,file_hash
from djai.stem_model import installed_stem_model
from djai.separation import separate
from djai.source_activity import analyze_source_activity,NAMES

DEST=ROOT/'benchmarks/stem-vocal-development'
PRIOR=ROOT/'benchmarks/sound-context-development/selection.json'
def read(path):return json.loads(path.read_text(encoding='utf-8'))

def measurements(activity):
    windows=activity['windows'];frames=sum(w['frames'] for w in windows)
    scale=max(w['stems'][n]['rms'] for w in windows for n in NAMES)
    energies={n:sum(w['frames']/frames*(w['stems'][n]['rms']/scale)**2 for w in windows) if scale else 0 for n in NAMES}
    total=sum(energies.values());rms=scale*math.sqrt(energies['vocals'])
    dist=[{'start_seconds':w['start_seconds'],'end_seconds':w['end_seconds'],'frames':w['frames'],
        'vocal_rms':w['stems']['vocals']['rms'],'vocal_sum_stem_energy_fraction':w['stems']['vocals']['sum_stem_energy_fraction']} for w in windows]
    nonzero=sorted((w['vocal_sum_stem_energy_fraction'],w['frames']) for w in dist if w['vocal_sum_stem_energy_fraction'] is not None)
    quantiles={}
    for q in [.05,.25,.5,.75,.95]:
        cumulative=0;value=None
        for value,weight in nonzero:
            cumulative+=weight
            if cumulative>=q*sum(pair[1] for pair in nonzero):break
        quantiles[str(q)]=value
    return {'vocal_rms':rms,'vocal_rms_dbfs':20*math.log10(rms) if rms else None,
        'wholeclip_vocal_sum_stem_energy_fraction':energies['vocals']/total if total else None,
        'wholeclip_stem_rms':{n:scale*math.sqrt(energies[n]) for n in NAMES},
        'window_fraction_duration_weighted_quantiles':quantiles,'window_distribution':dist}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--freeze-only',action='store_true');args=parser.parse_args()
    prior=read(PRIOR);model=installed_stem_model()
    if model is None:raise ValueError('Existing HDemucs model required')
    items=prior['items']
    if len(items)!=14:raise ValueError('Expected same fourteen sources')
    for item in items:
        if file_hash(Path(item['audio_path']))!=item['audio_sha256']:raise ValueError('Frozen source changed')
        if not 0<probe(Path(item['audio_path']))['duration_seconds']<=30:raise ValueError('Clip duration budget')
    implementation={name:file_hash(ROOT/'src/djai'/name) for name in ['stems_worker.py','chunks.py','stem_model.py','source_activity.py']}
    policy={'frozen_before_predictions':True,'items':items,'prior_selection_sha256':file_hash(PRIOR),'model':model[1],
        'configuration':{'model':'hdemucs','segment_seconds':2,'overlap':.25,'threads':2,'device':'cpu'},
        'implementation_sha256':implementation,'resource_limits':{'memory_mib':3072,'timeout_seconds':600,'available_memory_floor_mib':256},
        'metric':'Whole-clip duration/frame-weighted squared stereo RMS for each estimated stem, normalized by sum of four whole-clip stem energies. This is not average window fractions and not original mixture contribution.',
        'window_metric':'Quarter-second channel-preserving RMS and normalized sum-stem-energy fraction; full distribution and frame-weighted inverse-CDF 5/25/50/75/95 percentiles.',
        'ranking':'Threshold-free positive-negative pairwise rank AUC of wholeclip vocal sum-stem-energy fraction, ties count 0.5, no labels or thresholds derived.',
        'reuse':'Fresh fourteen separations; no prior separation reused.',
        'limits':['Six singing and eight acoustic guitar recording-protocol labels, not detailed human source timings.',
            'Model publisher reports MUSDB-HQ training; exact recording overlap remains unknown.',
            'Narrow singing protocols and related guitar recordings sharing a lead sheet do not represent broad music.',
            'Estimated stem energy can contain leakage and cancellation; stem names do not establish true voice presence.',
            'No classifier threshold, content labels or default promotion. Development study motivated by prior classifier failures.']}
    DEST.mkdir(parents=True,exist_ok=True);selection=DEST/'selection.json'
    if selection.exists():
        if read(selection)!=policy:raise ValueError('Frozen policy changed')
    else:atomic_json(selection,policy)
    if args.freeze_only:print(selection);return
    folder=DEST/('evaluation-'+uuid.uuid4().hex);folder.mkdir()
    record={'status':'running','selection_sha256':file_hash(selection),'script_sha256':file_hash(Path(__file__)), 'results':[],'limits':policy['limits']};atomic_json(folder/'results.json',record)
    for item in items:
        row={'id':item['id'],'reference_group':item['reference_group'],'source_sha256':item['audio_sha256']}
        try:
            if any(file_hash(ROOT/'src/djai'/n)!=h for n,h in implementation.items()):raise ValueError('Implementation changed')
            result=separate(Path(item['audio_path']),folder,segment_seconds=2,timeout_seconds=600,memory_mib=3072,model='hdemucs')
            if result['model']!=policy['model'] or result['source_sha256']!=item['audio_sha256']:raise ValueError('Separation identity mismatch')
            if result['configuration']!={'segment_seconds':2,'overlap':.25,'threads':2,'device':'cpu','weighting':'Hann with 0.001 floor, normalized overlap/add'}:raise ValueError('Separation configuration mismatch')
            path=Path(result['result_path']);activity=analyze_source_activity(path);activity_path=path.parent/'source-activity.json';atomic_json(activity_path,activity)
            row.update(status='complete',resources=result['resources'],separation_path=str(path),separation_sha256=file_hash(path),activity_path=str(activity_path),activity_sha256=file_hash(activity_path),**measurements(activity))
        except (ValueError,OSError,KeyError) as error:row.update(status='failed',error=str(error))
        record['results'].append(row);atomic_json(folder/'results.json',record)
        print(item['id'],row['status'],row.get('wholeclip_vocal_sum_stem_energy_fraction'),flush=True)
    positive=[r['wholeclip_vocal_sum_stem_energy_fraction'] for r in record['results'] if r['status']=='complete' and r['reference_group']=='vocal_positive']
    negative=[r['wholeclip_vocal_sum_stem_energy_fraction'] for r in record['results'] if r['status']=='complete' and r['reference_group']=='vocal_negative_acoustic_guitar']
    positive=[p for p in positive if p is not None];negative=[n for n in negative if n is not None]
    record['ranking']={'valid_positive_count':len(positive),'valid_negative_count':len(negative),'pairs':len(positive)*len(negative),'pairwise_rank_auc':sum((p>n)+.5*(p==n) for p in positive for n in negative)/(len(positive)*len(negative)) if positive and negative else None}
    record['status']='complete' if all(r['status']=='complete' for r in record['results']) else 'partial'
    atomic_json(folder/'results.json',record);print(folder/'results.json',flush=True)
if __name__=='__main__':main()
