"""Protocol-based vocal-positive pilot; no framewise/lyric accuracy claims."""
import json,uuid
from pathlib import Path
import numpy as np
from djai.audio import ROOT
from djai.cache import atomic_json,file_hash
from djai.jobs import run_worker

DEST=ROOT/'benchmarks/vocalset-pilot'


def main():
    manifest_path=DEST/'manifest.json';manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest['status']!='complete':raise ValueError('Acquisition incomplete')
    if file_hash(DEST/'selection.json')!=manifest['selection_sha256']:raise ValueError('Frozen policy changed')
    folder=DEST/('evaluation-'+uuid.uuid4().hex);folder.mkdir()
    result={'status':'running','manifest_sha256':file_hash(manifest_path),
        'script_sha256':file_hash(Path(__file__)),'results':[],
        'reference':'Each selected clip is unaccompanied singing according to publisher protocol; no framewise hand timings.',
        'protocol':{'whole_clip_majority_vocal_only_threshold':.5,'worker_memory_mib':3072,'worker_deadline_seconds':300,
                    'classifier_thresholds':'Existing sound_tags content_candidate unchanged'},
        'limits':['Six independent singer identities, one clip each; no held-out population accuracy claim.',
            'PANNs training overlap unknown; AudioSet-trained classifier.',
            'Positive-only pilot cannot estimate false-positive rate, precision or balanced accuracy.',
            'Window proportions include breaths and recording silence; they are not framewise vocal accuracy.',
            'No lyrics, language, singer identity or instrument identity accuracy measured.',
            'No automatic classifier threshold or default changes.']}
    atomic_json(folder/'results.json',result)
    for item in manifest['items']:
        row={key:item[key] for key in ['id','singer','task','audio_sha256','duration_seconds','zip_member']}
        try:
            source=Path(item['audio_path'])
            if file_hash(source)!=item['audio_sha256']:raise ValueError('Selected source identity changed')
            prediction=run_worker(source,folder/'workers',module='djai.vocal_worker',result_name='sound-evidence.json',
                parameters={},timeout_seconds=300,memory_mib=3072)
            if file_hash(source)!=item['audio_sha256']:raise ValueError('Source changed during inference')
            evidence=prediction['analysis'];windows=evidence['intervals']
            proportions=evidence['candidate_duration_proportions']
            duration=sum(v['end_seconds']-v['start_seconds'] for v in windows)
            if abs(duration-item['duration_seconds'])>.1:raise ValueError('Prediction duration mismatch')
            any_vocal=max([v['vocal_score'] for v in windows],default=0)
            weighted_vocal=sum(v['vocal_score']*(v['end_seconds']-v['start_seconds']) for v in windows)/duration
            weighted_instrument=sum(v['instrument_score']*(v['end_seconds']-v['start_seconds']) for v in windows)/duration
            row.update(status='complete',prediction_path=prediction['result_path'],prediction_sha256=file_hash(Path(prediction['result_path'])),
                resources=prediction['resources'],candidate_duration_proportions=proportions,
                majority_vocal_only=proportions.get('vocal_only',0)>.5,
                any_window_vocal_score_ge_point5=any_vocal>=.5,
                max_vocal_score=any_vocal,duration_weighted_vocal_score=weighted_vocal,
                duration_weighted_instrument_score=weighted_instrument,window_count=len(windows),
                model=evidence['model'],decision_policy=evidence['decision_policy'])
        except (ValueError,RuntimeError,OSError,KeyError) as error:
            row.update(status='failed',error=f'{type(error).__name__}: {error}')
        result['results'].append(row);atomic_json(folder/'results.json',result)
        print(item['id'],row['status'],row.get('candidate_duration_proportions'),flush=True)
    rows=[r for r in result['results'] if r['status']=='complete']
    result['status']='complete' if len(rows)==len(manifest['items']) else 'partial'
    result['summary']={'completed_clips':len(rows),'majority_vocal_only_count':sum(r['majority_vocal_only'] for r in rows),
        'any_vocal_window_count':sum(r['any_window_vocal_score_ge_point5'] for r in rows),
        'macro_vocal_only_duration_proportion':float(np.mean([r['candidate_duration_proportions'].get('vocal_only',0) for r in rows])) if rows else None}
    atomic_json(folder/'results.json',result);print(folder/'results.json',flush=True)


if __name__=='__main__':main()
