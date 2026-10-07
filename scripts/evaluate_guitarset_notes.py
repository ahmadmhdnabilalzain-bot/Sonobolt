"""Development-only note matching; GuitarSet was included in model training."""
import json
from pathlib import Path
import uuid
from djai.audio import ROOT
from djai.jobs import run_worker
from djai.cache import file_hash,atomic_json
from djai.music_reference import parse_guitarset
from djai.note_evaluation import evaluate_notes

manifest_path=ROOT/'benchmarks/guitarset-pilot/manifest.json'
manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
folder=ROOT/'benchmarks/guitarset-pilot'/('notes-evaluation-'+uuid.uuid4().hex)
folder.mkdir()
record={'status':'running','source_manifest':str(manifest_path),'source_manifest_sha256':file_hash(manifest_path),
        'training_overlap':'GuitarSet used in Basic Pitch training; exact split unknown. These are development checks, not held-out accuracy.',
        'results':[]}
atomic_json(folder/'results.json',record)
for item in manifest['items']:
    row={'id':item['id'],'audio_sha256':item['audio_sha256'],'annotation_sha256':item['annotation_sha256']}
    try:
        audio=Path(item['audio_path']);annotations=Path(item['annotation_path'])
        if file_hash(audio)!=item['audio_sha256'] or file_hash(annotations)!=item['annotation_sha256']:
            raise ValueError('Pilot identity changed.')
        reference=parse_guitarset(json.loads(annotations.read_text(encoding='utf-8')))
        prediction=run_worker(audio,ROOT/'outputs',module='djai.basic_pitch_worker',result_name='polyphonic-notes.json',parameters={})
        if abs(prediction['duration_seconds']-reference['duration_seconds'])>.05:
            raise ValueError('Reference/audio duration mismatch.')
        row.update(status='complete',prediction_path=prediction['result_path'],prediction_sha256=file_hash(Path(prediction['result_path'])),
            model=prediction['model'],resources=prediction['resources'],scores=evaluate_notes(reference['notes'],prediction['note_events']),
            annotation_issues=reference['annotation_issues'])
    except (ValueError,RuntimeError,OSError,KeyError) as error:
        row.update(status='failed',error=str(error))
    record['results'].append(row);atomic_json(folder/'results.json',record)
    print(item['id'],row['status'],flush=True)
record['status']='complete' if all(r['status']=='complete' for r in record['results']) else 'partial'
atomic_json(folder/'results.json',record)
print(folder/'results.json',flush=True)
