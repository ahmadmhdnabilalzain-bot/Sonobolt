"""Run each referenced clip in a bounded local worker and preserve failures."""
import json
import argparse
from pathlib import Path
from djai.cache import file_hash, atomic_json
from djai.lyrics import transcribe
from djai.text_evaluation import score_text

root=Path(__file__).resolve().parents[1]
manifest_path=root/'benchmarks'/'fleurs-pilot'/'manifest.json'
manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
parser=argparse.ArgumentParser()
parser.add_argument('--backend',choices=['base','small-int8'],default='base')
parser.add_argument('--output',type=Path,default=root/'benchmarks'/'fleurs-pilot'/'result.json')
args=parser.parse_args()
output=args.output
if output.exists():
    raise ValueError('Results already exist; retain them and select a new run filename.')
rows=[]
for item in manifest['items']:
    print('Evaluating '+item['id'],flush=True)
    row={'id':item['id'],'language':item['language'],'status':'failed'}
    try:
        audio=manifest_path.parent/item['audio']
        if file_hash(audio)!=item['sha256']:
            raise ValueError('Reference audio hash mismatch.')
        result=transcribe(audio,root/'outputs',timeout_seconds=180,backend=args.backend)
        text=' '.join(s['text'] for w in result['windows'] for s in w['segments'])
        detected=[w['language_hypotheses'][0]['code'] for w in result['windows'] if w['language_hypotheses']]
        row.update(status='scored',metrics=score_text(item['reference_text'],text),
                   reference=item['reference_text'],estimate=text,detected_languages=detected,
                   result_path=result['result_path'],resources=result['resources'])
    except (ValueError,OSError,RuntimeError) as exc:
        row['error']=str(exc)
    rows.append(row)
    atomic_json(output,{'status':'running','manifest_sha256':file_hash(manifest_path),'items':rows})
atomic_json(output,{'status':'complete','backend':args.backend,'manifest_sha256':file_hash(manifest_path),'items':rows,
    'limitations':manifest['purpose']+' Training overlap unknown; results are development diagnostics.',
    'normalization':manifest['normalization']+' CER excludes spaces.'})
print(output,flush=True)
