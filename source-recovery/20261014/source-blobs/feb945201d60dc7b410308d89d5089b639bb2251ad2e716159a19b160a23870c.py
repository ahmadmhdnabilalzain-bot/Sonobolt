"""Place exact reviewed source copies for the cloud delivery verifier."""
from pathlib import Path
import zipfile,hashlib,json
root=Path('/tmp/djai-intro-combined-candidate-20261014')
archive=Path('/tmp/djai-combined-candidate-v3.zip')
assert hashlib.sha256(archive.read_bytes()).hexdigest()=='7ac12311ea64901853bb66ed3034703b2248416f6431f24c49c93f6d748f5c0f'
target=root/'.runtime/intro-corpus-20261014/combined-candidate-v3'
with zipfile.ZipFile(archive) as z:
    manifest=json.loads(z.read('TRANSPORT-MANIFEST.json'))
    for row in manifest['files']:
        if not row['path'].startswith('src/djai/'):continue
        data=z.read(row['path']);assert hashlib.sha256(data).hexdigest()==row['candidate_sha256']
        p=target/row['path'];p.parent.mkdir(parents=True,exist_ok=True)
        assert not p.exists();p.write_bytes(data)
target.mkdir(parents=True,exist_ok=True)
audit=root/'independent_audit.py'
freeze=json.loads((root/'SOURCE-FREEZE.json').read_text())
assert hashlib.sha256(audit.read_bytes()).hexdigest()==freeze['independent_audit_sha256']
(target/'independent_audit.py').write_bytes(audit.read_bytes())
print(json.dumps({'status':'reviewed_source_transport_verified','files':6}))
