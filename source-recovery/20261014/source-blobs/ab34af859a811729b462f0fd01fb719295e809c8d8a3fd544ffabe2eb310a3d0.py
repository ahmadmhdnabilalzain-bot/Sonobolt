"""Preserve raw two-root evidence and completed audio in a hash-bound return."""
from pathlib import Path
import json,zipfile,hashlib
root=Path('/tmp/djai-intro-combined-candidate-20261014')
prior=Path('/tmp/djai-aaliyah-intro-20261014')
def sha(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
assert json.loads((root/'AALIYAH-CANDIDATE-RESULT.json').read_text())['preparation_status']=='prepared_experimental'
assert json.loads((root/'MP3-EXPORT.json').read_text())['status']=='passed_engineering_policy'
assert json.loads((root/'AALIYAH-INDEPENDENT-AUDIT.json').read_text())['technical_contract_passed'] is True
paths={p: 'candidate/'+p.relative_to(root).as_posix() for p in (root/'aaliyah-output').rglob('*') if p.is_file() and not p.is_symlink()}
paths.update({p:'candidate/'+p.relative_to(root).as_posix() for p in (root/'src/djai').glob('*.py')})
for name in ('SOURCE-FREEZE.json','AALIYAH-CANDIDATE-RESULT.json','AALIYAH-INDEPENDENT-AUDIT.json','MP3-EXPORT.json','independent_audit.py','Aaliyah - One In A Million - eight bar intro.mp3'):
    paths[root/name]='candidate/'+name
paths[prior/'source.mp3']='prior/source.mp3'
paths.update({p:'prior/'+p.relative_to(prior).as_posix() for p in (prior/'output').rglob('*') if p.is_file() and not p.is_symlink()})
identities={name:sha(p) for p,name in paths.items()}
associations=json.dumps({str(prior):'prior',str(root):'candidate'},indent=2).encode()
identities['PATH-ASSOCIATIONS.json']=hashlib.sha256(associations).hexdigest()
archive=root/'aaliyah-candidate-return.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
    for p,name in sorted(paths.items(),key=lambda row:row[1]):
        assert sha(p)==identities[name],name
        z.write(p,name)
    z.writestr('PATH-ASSOCIATIONS.json',associations)
    z.writestr('RETURN-HASHES.json',json.dumps(identities,indent=2))
assert all(sha(p)==identities[name] for p,name in paths.items())
receipt={'status':'return_ready','path':str(archive),'bytes':archive.stat().st_size,'sha256':sha(archive),'returned_files':len(identities)}
with (root/'RETURN.json').open('x') as stream:json.dump(receipt,stream,indent=2)
print(json.dumps(receipt),flush=True)
