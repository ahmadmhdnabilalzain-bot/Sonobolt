"""Frozen GuitarSet timing pilot; dataset-overlapping development evidence only."""
import argparse
import json
from pathlib import Path
import uuid
import numpy as np
import mir_eval
from djai.audio import ROOT
from djai.cache import atomic_json,file_hash
from djai.engine import analyze
from djai.models import installed_model
from djai.music_reference import parse_guitarset


def event_scores(reference,predicted,tolerance=.07):
    reference=np.unique(np.asarray(reference,dtype=float))
    predicted=np.unique(np.asarray(predicted,dtype=float))
    if any(v.ndim!=1 or not np.isfinite(v).all() or np.any(v<0) for v in (reference,predicted)):
        raise ValueError('Invalid event timeline')
    matches=mir_eval.util.match_events(reference,predicted,tolerance)
    n=len(matches)
    errors=np.asarray([predicted[j]-reference[i] for i,j in matches])*1000
    return {'reference_count':len(reference),'prediction_count':len(predicted),'matches':n,
        'tolerance_seconds':tolerance,'precision':n/len(predicted) if len(predicted) else 0.,
        'recall':n/len(reference) if len(reference) else 0.,
        'f1':2*n/(len(reference)+len(predicted)) if len(reference)+len(predicted) else 0.,
        'matched_median_absolute_error_ms':float(np.median(abs(errors))) if n else None,
        'matched_mean_signed_error_ms':float(np.mean(errors)) if n else None,
        'matched_p95_absolute_error_ms':float(np.percentile(abs(errors),95)) if n else None,
        'error_limit':'Timing errors condition on matched events; misses/false positives appear in F1.'}


def tempo_scores(reference,predicted):
    rbpm=60/np.median(np.diff(reference)) if len(reference)>1 else None
    pbpm=60/np.median(np.diff(predicted)) if len(predicted)>1 else None
    ratio=float(pbpm/rbpm) if rbpm and pbpm else None
    return {'reference_median_bpm':float(rbpm) if rbpm else None,
        'predicted_median_bpm':float(pbpm) if pbpm else None,'estimated_to_reference_ratio':ratio,
        'relative_tolerance':.04,'exact_within_4percent':bool(ratio is not None and abs(ratio-1)<=.04),
        'half_within_4percent':bool(ratio is not None and abs(ratio/.5-1)<=.04),
        'double_within_4percent':bool(ratio is not None and abs(ratio/2-1)<=.04),
        'exact_half_or_double_within_4percent':bool(ratio is not None and min(abs(ratio/f-1) for f in [.5,1,2])<=.04)}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--manifest',type=Path,default=ROOT/'benchmarks/guitarset-pilot/manifest.json')
    parser.add_argument('--methods',nargs='+',choices=['baseline','beat-this'],default=['baseline','beat-this'])
    args=parser.parse_args()
    manifest=json.loads(args.manifest.read_text(encoding='utf-8'))
    if manifest['status']!='complete':raise ValueError('Acquisition incomplete')
    model=installed_model()
    folder=ROOT/'benchmarks/guitarset-pilot'/('timing-evaluation-'+uuid.uuid4().hex)
    folder.mkdir()
    record={'status':'running','source_manifest':str(args.manifest.resolve()),
        'source_manifest_sha256':file_hash(args.manifest),'script_sha256':file_hash(Path(__file__)),
        'split':'development; training-dataset overlap for BeatThis small0',
        'beat_this_model':model[1] if model else None,'results':[],
        'training_evidence':{'status':'GuitarSet is explicitly a training dataset for small0; exact recording inclusion unverified.',
            'model_source':'https://github.com/CPJKU/beat_this#available-models',
            'dataset_source':'https://github.com/CPJKU/beat_this_annotations#acknowledgments'},
        'limits':['Provided template metrical grid is not independent human beat-feel annotation.',
            'Eight recordings share one lead sheet; no genre or Arabic generalization claim.',
            'Matched timing errors exclude misses; F1 must accompany them.',
            'Acoustic attacks versus string-derived note onsets are diagnostics, not beat or groove accuracy.',
            'No automatic default change or model promotion.'],
        'protocol':{'beat_tolerance_seconds':.07,'downbeat_position':1,'onset_tolerance_seconds':.05,
            'tempo_relative_tolerance':.04,'initial_beats_trimmed':False,'cache':False}}
    atomic_json(folder/'results.json',record)
    for item in manifest['items']:
        for method in args.methods:
            source=Path(item['audio_path']);annotation=Path(item['annotation_path'])
            row={'id':item['id'],'method':method,'audio_sha256':item['audio_sha256'],
                'annotation_sha256':item['annotation_sha256'],'performer':item['performer'],
                'lead_sheet_group':item['lead_sheet_group']}
            try:
                if file_hash(source)!=item['audio_sha256'] or file_hash(annotation)!=item['annotation_sha256']:
                    raise ValueError('Pilot identity changed')
                reference=parse_guitarset(json.loads(annotation.read_text(encoding='utf-8')))
                beats=np.asarray([r['time_seconds'] for r in reference['beats']])
                downbeats=np.asarray([r['time_seconds'] for r in reference['beats'] if r['position']==1])
                if len(beats)<2 or np.any(np.diff(beats)<=0):raise ValueError('Invalid reference beat grid')
                prediction=analyze(source,rhythm_method=method,use_cache=False)
                if abs(prediction['source']['duration_seconds']-reference['duration_seconds'])>.05:
                    raise ValueError('Audio/reference duration mismatch')
                rhythm=prediction['analysis']['rhythm']
                estimated=np.asarray(rhythm['beats_seconds'])
                attacks=[r['time_seconds'] for r in prediction['analysis']['attacks']['events']]
                note_onsets=np.unique([r['start_seconds'] for r in reference['notes']])
                double_grid=np.sort(np.r_[beats,(beats[:-1]+beats[1:])/2])
                path=folder/(item['id']+'-'+method+'.json')
                atomic_json(path,prediction)
                if file_hash(source)!=item['audio_sha256'] or file_hash(annotation)!=item['annotation_sha256']:
                    raise ValueError('Pilot identity changed during evaluation')
                row.update(status='complete',prediction_path=str(path),prediction_sha256=file_hash(path),
                    processing=prediction['processing'],rhythm_status=rhythm['status'],
                    beat_scores=event_scores(beats,estimated),tempo_scores=tempo_scores(beats,estimated),
                    beat_level_alternatives={'half_even':event_scores(beats[::2],estimated),
                        'half_odd':event_scores(beats[1::2],estimated),'double_interpolated':event_scores(double_grid,estimated)},
                    downbeat_scores=event_scores(downbeats,rhythm.get('downbeats_seconds',[])) if method=='beat-this' else None,
                    downbeat_status='estimated' if method=='beat-this' else 'unsupported',
                    acoustic_onset_diagnostic=event_scores(note_onsets,attacks,.05),
                    reference_beat_count=len(beats),reference_downbeat_count=len(downbeats))
            except (ValueError,RuntimeError,OSError,KeyError,ImportError) as error:
                row.update(status='failed',error=f'{type(error).__name__}: {error}')
            record['results'].append(row)
            atomic_json(folder/'results.json',record)
            print(item['id'],method,row['status'],flush=True)
    record['status']='complete' if all(r['status']=='complete' for r in record['results']) else 'partial'
    record['summary']={}
    for method in args.methods:
        rows=[r for r in record['results'] if r['method']==method and r['status']=='complete']
        record['summary'][method]={'completed_items':len(rows),
            'macro_beat_f1':float(np.mean([r['beat_scores']['f1'] for r in rows])) if rows else None,
            'macro_downbeat_f1':float(np.mean([r['downbeat_scores']['f1'] for r in rows])) if rows and method=='beat-this' else None,
            'tempo_exact_count':sum(r['tempo_scores']['exact_within_4percent'] for r in rows),
            'tempo_exact_half_double_count':sum(r['tempo_scores']['exact_half_or_double_within_4percent'] for r in rows)}
    atomic_json(folder/'results.json',record)
    print(folder/'results.json',flush=True)


if __name__=='__main__':main()
