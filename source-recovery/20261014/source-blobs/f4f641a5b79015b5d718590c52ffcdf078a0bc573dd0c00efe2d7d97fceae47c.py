"""Apply eight exact candidate files only after complete base/transport checks."""
from pathlib import Path
import hashlib, json, subprocess, zipfile
root=Path('/tmp/djai-intro-opening-candidate-20261014')
archive=Path('/tmp/djai-opening-candidate-transport.zip')
def sha(data): return hashlib.sha256(data).hexdigest()
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()=='0153f549fd9794feb34e17ad878e98252a030c6b'
with zipfile.ZipFile(archive) as z:
    manifest=json.loads(z.read('MANIFEST.json'))
    assert len(manifest['files'])==8
    changes=[]
    for row in manifest['files']:
        name=row['path']; target=root/name
        assert name.startswith(('src/djai/','tests/')) and '..' not in Path(name).parts
        assert sha(target.read_bytes())==row['baseline_sha256'],name
        data=z.read('candidate/'+name)
        assert sha(data)==row['candidate_sha256'],name
        changes.append((target,data))
    for target,data in changes: target.write_bytes(data)
    assert all(sha((root/row['path']).read_bytes())==row['candidate_sha256'] for row in manifest['files'])
subprocess.run(['git','diff','--check'],cwd=root,check=True)
print(json.dumps({'status':'applied_exact_candidate_bytes','files':8,'transport_sha256':sha(archive.read_bytes()),'patch_sha256':manifest['patch_sha256']}))
