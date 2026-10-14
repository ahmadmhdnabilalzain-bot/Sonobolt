from pathlib import Path
import hashlib,json
root=Path('/workspaces/djai-engine')
p=root/'development/generated-intro-nonzero-entry-candidate/SOURCE-SUCCESSOR-FREEZE.json'
b=p.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(35056,'3ccdb6f5f994691d39e48cf643e282f2c3eeac48abb84cb263829149b6195e50')
d=json.loads(b); errors=[]
for row in d['owned_files']+d['external_files']:
    p=root/row['path']
    if not p.is_file():
        errors.append({'path':row['path'],'error':'missing'});continue
    raw=p.read_bytes()
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(row['bytes'],row['sha256']):
        errors.append({'path':row['path'],'error':'different'})
print(json.dumps({'checked':len(d['owned_files'])+len(d['external_files']),'errors':errors}))
raise SystemExit(bool(errors))
