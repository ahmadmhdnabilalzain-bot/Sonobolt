"""Track periodic low pitch on a verified estimated bass stem."""
import json
import math
from pathlib import Path
import time
from .cache import atomic_json,file_hash,fingerprint
from .jobs import run_worker
from .contracts import timestamps
from .source_activity import analyze_source_activity


def analyze_bass_pitch(separation_path,output_root,*,timeout_seconds=1800):
    started=time.monotonic()
    path=Path(separation_path).resolve()
    # Shared measurement path validates all original/stem identities and alignment.
    verified=analyze_source_activity(path)
    record=json.loads(path.read_text(encoding='utf-8'))
    if file_hash(path)!=verified['separation_sha256']:
        raise ValueError('Separation manifest changed after validation.')
    bass=next(row for row in record['stems'] if row['name']=='bass')
    remaining=timeout_seconds-(time.monotonic()-started)
    if remaining<1:
        raise ValueError('Bass pitch deadline expired during source validation.')
    pitch=run_worker(Path(bass['path']),Path(output_root),module='djai.pitch_worker',
        result_name='pitch.json',parameters={'method':'pyin','profile':'low-bass'},timeout_seconds=remaining)
    if pitch['source_sha256']!=bass['sha256'] or file_hash(Path(bass['path']))!=bass['sha256']:
        raise ValueError('Bass pitch belongs to a changed stem.')
    if not math.isfinite(pitch['duration_seconds']) or abs(pitch['duration_seconds']-verified['duration_seconds'])>.001:
        raise ValueError('Bass pitch timeline does not match original source.')
    timestamps([row['time_seconds'] for row in pitch['frames']],verified['duration_seconds'],'bass pitch')
    for row in pitch['frames']:
        value=row['frequency_hz']
        if value is not None and (not math.isfinite(value) or not 30<=value<=600):
            raise ValueError('Invalid low-bass pitch frequency.')
    if file_hash(path)!=verified['separation_sha256'] or file_hash(Path(record['source']))!=verified['source_sha256']:
        raise ValueError('Original source or separation changed during bass pitch analysis.')
    config={'profile':'low-bass','separation_sha256':verified['separation_sha256'],
        'stem_sha256':bass['sha256'],'pitch_configuration':pitch['configuration'],
        'pitch_implementation_fingerprint':pitch['implementation_fingerprint']}
    result={'status':'complete','capability_status':'estimated','source_sha256':verified['source_sha256'],
        'duration_seconds':verified['duration_seconds'],'configuration':config,
        'implementation_fingerprint':fingerprint(config),'separation_model_sha256':verified['separation_model_sha256'],
        'method':'pYIN 30-600Hz, 4096-frame analysis of a verified estimated bass stem.',
        'score_kind':'uncalibrated_model','frames':pitch['frames'],
        'modulation':pitch.get('modulation'),'pitch_distribution':pitch.get('pitch_distribution'),
        'derived_pitch':pitch,'separation_path':str(path),'stem_path':bass['path'],
        'resources':pitch['resources'],'pipeline_elapsed_seconds':time.monotonic()-started,
        'limitations':['Bass is a separation-model output name, not verified instrument identity.',
            'Leakage, overlapping bass notes, distortion and octave ambiguity can cause errors.',
            '30-600Hz bounds and single-periodic-source assumptions exclude other pitches and polyphony.',
            'No bass-line musical role, note segmentation or broad musical accuracy is established.']}
    destination=Path(pitch['result_path']).parent/'bass-pitch.json'
    result['result_path']=str(destination)
    atomic_json(destination,result)
    return result
