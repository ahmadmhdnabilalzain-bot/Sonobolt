"""Preflight complete byte packet before applying only its explicit files."""
from pathlib import Path
import ast,hashlib,json,subprocess,zipfile
root=Path('/tmp/djai-intro-combined-candidate-20261014')
archive=Path('/tmp/djai-combined-candidate-v3.zip')
def sha(data):return hashlib.sha256(data).hexdigest()
with zipfile.ZipFile(archive) as z:
    m=json.loads(z.read('TRANSPORT-MANIFEST.json'))
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==m['baseline_head']
    names=set();changes=[]
    for row in m['files']:
        name=row['path'];assert name.startswith(('src/djai/','tests/')) and '..' not in Path(name).parts and name not in names
        names.add(name);target=root/name
        if row['baseline_sha256'] is None:assert not target.exists(),name
        else:assert sha(target.read_bytes())==row['baseline_sha256'],name
        data=z.read(name);assert sha(data)==row['candidate_sha256'],name
        ast.parse(data,filename=name)
        changes.append((target,data))
    assert len(changes)==11,len(changes)
    for target,data in changes:target.write_bytes(data)
subprocess.run(['git','diff','--check'],cwd=root,check=True)
print(json.dumps({'status':'combined_exact_bytes_applied','files':len(changes),'transport_sha256':sha(archive.read_bytes())}))
