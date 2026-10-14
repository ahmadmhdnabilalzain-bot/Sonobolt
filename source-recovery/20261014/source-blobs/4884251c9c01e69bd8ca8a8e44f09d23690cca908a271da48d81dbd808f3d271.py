"""Bundle only verified listening exports and their original receipt."""
import hashlib
import json
from pathlib import Path
import zipfile

base=Path('/tmp/djai-three-song-demo-20261013/demo/run-v1/listening-mp3')
receipt=json.loads((base/'EXPORT-RECEIPT.json').read_bytes())
if receipt['status']!='complete_experimental_listening_exports':raise ValueError('Listening export did not complete')
archive=Path('/tmp/djai-three-song-listening-20261013.zip')
rows=[]
files=list(base.glob('*.mp3'))+[base/'EXPORT-RECEIPT.json']
if len(files)!=7:raise ValueError('Expected full mix, three edits, two transition clips and receipt')
expected={Path(r['mp3']['path']).name:r['mp3'] for r in receipt['exports']}
if set(expected)!={p.name for p in files if p.suffix=='.mp3'}:raise ValueError('Declared export inventory differs')
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_STORED) as z:
    for p in sorted(files):
        data=p.read_bytes()
        if p.suffix=='.mp3' and (len(data)!=expected[p.name]['bytes'] or hashlib.sha256(data).hexdigest()!=expected[p.name]['sha256']):
            raise ValueError('Original listening export changed before bundling')
        rows.append({'name':p.name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
        z.writestr(p.name,data)
    z.writestr('LISTENING-MANIFEST.json',json.dumps({'files':rows,'original_wav_remains_authoritative':True},indent=2))
print(json.dumps({'path':str(archive),'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'files':rows},indent=2))
