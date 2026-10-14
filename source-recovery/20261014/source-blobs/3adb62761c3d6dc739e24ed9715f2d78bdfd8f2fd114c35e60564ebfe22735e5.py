from pathlib import Path
import ast,hashlib,json,sys
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path('/workspaces/djai-engine')
p=root/'development/beat-this-final0-comparison-candidate/SOURCE-PROPOSAL.json'
b=p.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(30262,'c71e1c39d9b29f3ac7c9438826f81e53093204ebb18e115ccfe9c2a134d3780c')
d=json.loads(b); rows=d['files']+d['external_files']; errors=[]
for row in rows:
    p=root/row['path']
    if not p.is_file():
        errors.append({'path':row['path'],'error':'missing'});continue
    raw=p.read_bytes()
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(row['bytes'],row['sha256']):
        errors.append({'path':row['path'],'error':'different'})
    if p.suffix=='.py': ast.parse(raw,filename=str(p))
assert len(rows)==142
print(json.dumps({'checked':len(rows),'errors':errors,'source_only_AST':True}))
raise SystemExit(bool(errors))
