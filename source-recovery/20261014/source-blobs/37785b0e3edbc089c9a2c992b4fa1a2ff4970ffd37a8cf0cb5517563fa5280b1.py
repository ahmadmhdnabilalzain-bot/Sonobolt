import hashlib
import json
from pathlib import Path
import sys
import zipfile

archive=Path(sys.argv[1]).resolve(strict=True)
expected=sys.argv[2]
target=Path(sys.argv[3]).absolute()
if target.exists():raise ValueError('Retained evidence destination exists')
if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:raise ValueError('Original evidence ZIP identity differs')
with zipfile.ZipFile(archive) as z:
    names=z.namelist()
    if len(names)!=len(set(names)) or any(n.startswith('/') or '..' in Path(n).parts for n in names):raise ValueError('Unsafe evidence members')
    manifest=json.loads(z.read('EVIDENCE-MANIFEST.json'))
    if set(names)!={'EVIDENCE-MANIFEST.json',*(r['name'] for r in manifest['files'])}:raise ValueError('Evidence inventory differs')
    for row in manifest['files']:
        data=z.read(row['name'])
        if len(data)!=row['bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256']:raise ValueError('Original evidence member differs')
    target.mkdir(parents=True)
    z.extractall(target)
guards=[]
for p in (target/'.runtime/verification').glob('guarded-*/result.json'):
    v=json.loads(p.read_bytes())
    guards.append({'status':v['status'],'returncode':v.get('returncode'),'elapsed_seconds':v.get('elapsed_seconds'),
        'rss_mib':v.get('peak_process_tree_rss_mib'),'stage':v.get('command',[])[-5:]})
print(json.dumps({'retained':len(manifest['files']),'original_zip_sha256':expected,'guards':guards},indent=2))
