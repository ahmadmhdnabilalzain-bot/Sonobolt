from pathlib import Path
import ast,hashlib,json,sys
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path('/workspaces/djai-engine')
p=root/'development/generated-intro-public-connection-candidate/SOURCE-DISCLOSURE-FREEZE.json'
b=p.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(28019,'7505f592314bc0df75c48106d5d2111f83f2cddca8a6f518652d6f6af2b753b4')
d=json.loads(b); rows=d['files']+d['external_files']; errors=[]
for row in rows:
    p=root/row['path']
    if not p.is_file():
        errors.append({'path':row['path'],'error':'missing'});continue
    raw=p.read_bytes()
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(row['bytes'],row['sha256']):
        errors.append({'path':row['path'],'error':'different'})
    if p.suffix=='.py': ast.parse(raw,filename=str(p))
assert len(rows)==150
print(json.dumps({'checked':len(rows),'errors':errors,'source_only_AST':True}))
raise SystemExit(bool(errors))
