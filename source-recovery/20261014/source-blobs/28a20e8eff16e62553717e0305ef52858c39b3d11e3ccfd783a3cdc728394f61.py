"""Hash completed cloud delivery files for transmission-only local checks."""
from pathlib import Path
import hashlib,json
p=Path('/tmp/djai-intro-combined-candidate-20261014/demo-output/one-in-a-million-candidate-20261014')
def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
assert json.loads((p/'delivery-evidence.json').read_text())['verification_host']=='cloud'
v={x.name:{'bytes':x.stat().st_size,'sha256':sha(x)} for x in p.iterdir() if x.is_file() and not x.is_symlink()}
receipt=p.parent/'ONE-IN-A-MILLION-DELIVERY-RETURN.json'
with receipt.open('x') as stream:json.dump(v,stream,indent=2)
print(json.dumps({'status':'delivery_transmission_manifest','files':len(v),'sha256':sha(receipt)}))
