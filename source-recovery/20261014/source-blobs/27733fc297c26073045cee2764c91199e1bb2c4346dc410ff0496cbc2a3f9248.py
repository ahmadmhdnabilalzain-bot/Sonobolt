import hashlib,json,zipfile
from pathlib import Path
root=Path(__file__).absolute().parent.parent
p=root/'development/turbo-current-adjacent-executable-successor/INSTALLATION-MANIFEST.json'
b=p.read_bytes();assert hashlib.sha256(b).hexdigest()=='991aa14f8054acc28d9a041724d554fa71b90723d0a36d00e5c11b1a422581cf'
m=json.loads(b); assert len(m['entries'])==14
payloads={}
for entry in m['entries']:
    raw=(root/entry['preserved_original']['path']).read_bytes();r=entry['before']
    assert (len(raw),hashlib.sha256(raw).hexdigest())==(r['bytes'],r['sha256'])
    payloads[r['path']]=raw
folder=root/'.runtime/turbo-ci-predecessor-intake';folder.mkdir()
freeze={'scope':'fourteen literal preinstallation predecessor bodies only; preserve existing differing leaves','files':[e['before'] for e in m['entries']]}
f=(json.dumps(freeze,sort_keys=True,indent=2)+'\n').encode()
(folder/'SOURCE-FREEZE.json').write_bytes(f)
with zipfile.ZipFile(folder/'predecessors.zip','x',compression=zipfile.ZIP_DEFLATED) as z:
    for path,raw in payloads.items():z.writestr(path,raw)
    z.writestr('.runtime/turbo-ci-predecessor-intake/SOURCE-FREEZE.json',f)
raw=(folder/'predecessors.zip').read_bytes()
print(json.dumps({'freeze_bytes':len(f),'freeze_sha256':hashlib.sha256(f).hexdigest(),'archive_bytes':len(raw),'archive_sha256':hashlib.sha256(raw).hexdigest()}))
