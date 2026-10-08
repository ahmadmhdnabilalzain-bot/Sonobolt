"""Score a frozen local model result separately against each SALAMI annotator."""
import argparse
import json
from pathlib import Path
from djai.cache import atomic_json,file_hash
from djai.structure_evaluation import parse_function_reference,evaluate_functions,evaluate_chorus_occurrences

parser=argparse.ArgumentParser()
parser.add_argument('manifest',type=Path)
parser.add_argument('prediction',type=Path)
parser.add_argument('output',type=Path)
parser.add_argument('--labels',choices=['guarded','raw'],default='guarded')
parser.add_argument('--occurrence-number',type=int,default=2)
parser.add_argument('--selected-end-seconds',type=float)
args=parser.parse_args()
if args.output.exists():
    raise ValueError('Choose a new evaluation output; prior results are preserved.')
manifest=json.loads(args.manifest.read_text(encoding='utf-8'))
prediction=json.loads(args.prediction.read_text(encoding='utf-8'))
if prediction['source_sha256']!=manifest['sha256'] or file_hash(Path(manifest['path']))!=manifest['sha256']:
    raise ValueError('Prediction/audio/reference identity mismatch.')
rows=prediction['segments']
if args.labels=='raw':
    rows=[dict(r,candidate_label=r['raw_label'] if r['raw_label'] not in {'start','end'} else None) for r in rows]
results=[]
for annotation in manifest['annotations']:
    path=Path(annotation['path'])
    if file_hash(path)!=annotation['sha256']:
        raise ValueError('Reference changed.')
    reference=parse_function_reference(path.read_text(encoding='utf-8'))
    occurrence=evaluate_chorus_occurrences(reference,rows,prediction['duration_seconds'],
        occurrence_number=args.occurrence_number,selected_end_seconds=args.selected_end_seconds)
    results.append({'annotator':annotation['annotator'],
                    'scores':evaluate_functions(reference,rows,prediction['duration_seconds']),
                    'occurrence_evaluation':occurrence})
record={'status':'development_comparison','source_sha256':manifest['sha256'],
        'label_policy':args.labels,'selected_occurrence_number':args.occurrence_number,
        'selected_end_seconds':args.selected_end_seconds,
        'prediction_path':str(args.prediction.resolve()),'prediction_sha256':file_hash(args.prediction),
        'reference_manifest':str(args.manifest.resolve()),'results':results,
        'edition_note':manifest['edition_note'],'training_overlap':manifest['training_overlap'],
        'promotion_decision':'No promotion: one recording, alternate annotations and unresolved edition alignment.'}
atomic_json(args.output,record)
print(json.dumps(record,indent=2))
