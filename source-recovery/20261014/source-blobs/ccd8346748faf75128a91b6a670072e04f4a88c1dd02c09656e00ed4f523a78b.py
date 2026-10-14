import hashlib
import json
from pathlib import Path
import zipfile

repo = Path(__file__).resolve().parents[2]
archive = Path(__file__).with_name('DELIVERY-V6.zip')
assert hashlib.sha256(archive.read_bytes()).hexdigest() == 'c014be1c0db63dd2ac79b3ee78edb93a49dc1046f46abf247ee268ac3761c520'
folder = repo / 'demo-output/right-now-cue-aligned-v6'
folder.mkdir(exist_ok=False)
with zipfile.ZipFile(archive) as z:
    assert len(z.namelist()) == len(set(z.namelist()))
    assert all(Path(n).name == n and ':' not in n and '\\' not in n for n in z.namelist())
    manifest = json.loads(z.read('DELIVERY-MANIFEST.json'))
    assert set(z.namelist()) == {r['name'] for r in manifest} | {'DELIVERY-MANIFEST.json'}
    for row in manifest:
        data = z.read(row['name'])
        assert len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256']
    z.extractall(folder)
print(json.dumps({'status': 'complete', 'verified_members': len(z.namelist()), 'folder': str(folder)}))
