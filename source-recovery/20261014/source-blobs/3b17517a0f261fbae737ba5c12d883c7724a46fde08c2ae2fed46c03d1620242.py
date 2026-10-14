from pathlib import Path
import hashlib,json,sys
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path('/workspaces/djai-engine')
p=root/'development/generated-intro-nonzero-entry-20ms-candidate/SOURCE-FREEZE.json'
b=p.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(31619,'adfc4cb10f8c42497fa796ba0d6c017b624edb5040dee90916723e375eed55fd')
d=json.loads(b); rows=d['owned_files']+d['external_files']; errors=[]
for row in rows:
    p=root/row['path']
    if not p.is_file():
        errors.append({'path':row['path'],'error':'missing'});continue
    raw=p.read_bytes()
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(row['bytes'],row['sha256']):
        errors.append({'path':row['path'],'error':'different'})
assert len(rows)==169
print(json.dumps({'checked':len(rows),'errors':errors}))
raise SystemExit(bool(errors))
