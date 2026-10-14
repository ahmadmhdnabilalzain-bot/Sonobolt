from pathlib import Path
import hashlib,json,sys
root=Path('/workspaces/djai-engine')
p=root/'development/beat-this-final0-acquisition-candidate/SOURCE-FREEZE.json'
b=p.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(2919,'c00d104815343918b2fc20cb5c9c073a0a3210eb050a9112e2d3ec44bb48c0ab')
d=json.loads(b)
for row in d['files']+d['original_proposal_files']:
    raw=(root/row['path']).read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
small=root/'models/beat-this-small0/small0.ckpt'
raw=small.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(8451101,'6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b')
if '--after' not in sys.argv:
    for name in ('.runtime/beat-this-final0-acquisition','.runtime/cloud-reports/beat-this-final0-acquisition.json','.runtime/cloud-reports/final0-acquisition-stdout.txt','.runtime/cloud-reports/final0-acquisition-stderr.txt'):
        p=root/name
        assert not p.exists() and not p.is_symlink(), str(p)
print(json.dumps({'source_rows':9,'source_errors':0,'original_small0_unchanged':True,'mode':'after' if '--after' in sys.argv else 'before'}))
