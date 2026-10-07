"""Sequential, checkpointed development comparisons against unchanged references."""
import argparse
import json
from pathlib import Path
import uuid
from djai.audio import ROOT
from djai.jobs import run_worker
from djai.cache import atomic_json,file_hash
from djai.music_reference import parse_guitarset
from djai.pitch_evaluation import evaluate_pitch

parser=argparse.ArgumentParser()
parser.add_argument('--manifest',type=Path,default=ROOT/'benchmarks/guitarset-pilot/manifest.json')
parser.add_argument('--methods',nargs='+',choices=['yin','pyin'],default=['yin','pyin'])
args=parser.parse_args()
manifest=json.loads(args.manifest.read_text(encoding='utf-8'))
if manifest['status']!='complete':
    raise ValueError('Acquisition incomplete.')
folder=ROOT/'benchmarks/guitarset-pilot'/('evaluation-'+uuid.uuid4().hex)
folder.mkdir()
record={'status':'running','source_manifest':str(args.manifest.resolve()),
        'source_manifest_sha256':file_hash(args.manifest),'split':'development','results':[],
        'comparison_range_hz':[65,1000],
        'promotion':'No automatic promotion; inspect coverage and errors, not only average accuracy.'}
atomic_json(folder/'results.json',record)
for item in manifest['items']:
    source=Path(item['audio_path']); annotations=Path(item['annotation_path'])
    for method in args.methods:
        row={'id':item['id'],'method':method,'audio_sha256':item['audio_sha256'],
             'annotation_sha256':item['annotation_sha256'],'performer':item['performer'],
             'lead_sheet_group':item['lead_sheet_group']}
        try:
            if file_hash(source)!=item['audio_sha256'] or file_hash(annotations)!=item['annotation_sha256']:
                raise ValueError('Pilot identity changed.')
            reference=parse_guitarset(json.loads(annotations.read_text(encoding='utf-8')))
            result=run_worker(source,ROOT/'outputs',module='djai.pitch_worker',result_name='pitch.json',parameters={'method':method})
            if abs(result['duration_seconds']-reference['duration_seconds'])>.05:
                raise ValueError('Reference/audio duration mismatch.')
            row.update(status='complete',prediction_path=result['result_path'],resources=result['resources'],
                scores=evaluate_pitch(reference,result['frames'],prediction_tolerance=.034 if method=='yin' else .006,
                                      fmin=65,fmax=1000),
                native_range_scores=evaluate_pitch(reference,result['frames'],prediction_tolerance=.034 if method=='yin' else .006,
                                      fmin=65,fmax=1000 if method=='yin' else 1800))
        except (ValueError,RuntimeError,OSError,KeyError) as error:
            row.update(status='failed',error=str(error))
        record['results'].append(row)
        atomic_json(folder/'results.json',record)
        print(item['id'],method,row['status'],flush=True)
record['status']='complete' if all(r['status']=='complete' for r in record['results']) else 'partial'
atomic_json(folder/'results.json',record)
print(folder/'results.json',flush=True)
