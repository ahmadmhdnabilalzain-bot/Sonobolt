"""Explicit acquisition of six CC-BY-4.0 reference utterances; no inference uploads."""
import json
from pathlib import Path
import urllib.request
import time
from djai.cache import atomic_json, file_hash

root = Path(__file__).resolve().parents[1]/'benchmarks'/'fleurs-pilot'
root.mkdir(parents=True, exist_ok=True)
items = []
failures = []
def fetch(url,limit):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url,timeout=45) as response:
                return response.read(limit)
        except OSError:
            if attempt==2:
                raise
            time.sleep(2**attempt)
for config, language in [('ar_eg','ar'),('en_us','en'),('es_419','es')]:
    url = f'https://datasets-server.huggingface.co/rows?dataset=google/fleurs&config={config}&split=test&offset=0&length=2'
    print('Fetching '+config,flush=True)
    try:
        data = json.loads(fetch(url,2*1024**2))
    except OSError as exc:
        failures.append({'config':config,'error':str(exc)})
        print('Unavailable '+config+': '+str(exc),flush=True)
        continue
    for entry in data['rows']:
        row = entry['row']
        name = f"{config}-{entry['row_idx']}.wav"
        path = root/name
        audio_url = row['audio'][0]['src']
        if not audio_url.startswith('https://datasets-server.huggingface.co/cached-assets/google/fleurs/'):
            raise ValueError('Unexpected reference audio host.')
        if not path.exists():
            audio = fetch(audio_url,10*1024**2+1)
            if len(audio)>10*1024**2:
                raise ValueError('Reference sample exceeds acquisition budget.')
            with path.open('xb') as stream:
                stream.write(audio)
        items.append({'id': f"fleurs-{config}-{row['id']}-{entry['row_idx']}", 'audio':name,
                      'sha256':file_hash(path),'reference_text':row['transcription'],
                      'language':language,'recording_family':f"fleurs-{config}-{row['id']}",
                      'source_split':'test','local_split':'development',
                      'provenance':{'dataset':'google/fleurs','revision':'70bb2e84b976b7e960aa89f1c648e09c59f894dd',
                         'row_index':entry['row_idx'],'config':config,'license':'CC-BY-4.0',
                         'source':'https://huggingface.co/datasets/google/fleurs',
                         'training_overlap':'Unknown for Whisper/PANNs; no held-out claim.'}})
atomic_json(root/'manifest.json',{'version':'1.0.0','items':items,'acquisition_failures':failures,
    'purpose':'Six-utterance speech integration pilot; not a singing or language-wide benchmark.',
    'attribution':'FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech, Google and contributors, https://huggingface.co/datasets/google/fleurs, CC-BY-4.0.',
    'normalization':'NFC, casefold, punctuation replaced by spaces, whitespace collapsed; no script-specific equivalences.'})
print(f'Saved {len(items)} reference utterances to {root}',flush=True)
