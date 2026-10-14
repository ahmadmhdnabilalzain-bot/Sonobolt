"""Preserve literal baseline bodies and prepare inactive dependency declarations."""
from pathlib import Path
import hashlib
import json
import subprocess

root=Path(r'C:\Users\Opera\Projects\DJAI')
candidate=root/'development/pyin-production-integration-candidate'
freeze=json.loads((root/'development/pyin-exact-full-worker-candidate/SOURCE-FREEZE.json').read_bytes())
rows={row['path']:row for row in freeze['external_files']}
names=['src/djai/automatic_analysis.py','src/djai/mix_controller.py','src/djai/pitch_tracking.py','src/djai/pitch_worker.py']
retained=[]
for name in names:
    path=root/name;body=path.read_bytes();row=rows[name]
    assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
    target=candidate/'originals'/(path.name+'.txt');target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as stream:stream.write(body)
    assert target.read_bytes()==body
    retained.append({'original':row,'preserved':{'path':target.relative_to(root).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}})
path=root/'pyproject.toml';body=path.read_bytes()
git=subprocess.run(['git','show','HEAD:pyproject.toml'],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
assert body==git.stdout
old=candidate/'originals/pyproject.toml.txt'
with old.open('xb') as stream:stream.write(body)
text=body.decode();needle='  "librosa==0.11.0",'
assert text.count(needle)==1
text=text.replace(needle,needle+'\n  "numba==0.68.0",\n  "llvmlite==0.50.0",')
new=candidate/'pyproject.toml'
with new.open('xb') as stream:stream.write(text.encode())
manifest={'schema':'pyin-integration-baseline-preservation-v1','scope':'Literal source and dependency metadata only; no target imports or execution',
    'retained':retained,'dependencies':{'numba':'0.68.0','llvmlite':'0.50.0','metadata_observed_cloud':{'numba_requires_python':'>=3.10','llvmlite_requires_python':'>=3.10','numba_requires_dist':['llvmlite<0.51,>=0.50.0dev0','numpy<2.6,>=1.22']}},
    'new_dependency_declaration':{'path':new.relative_to(root).as_posix(),'bytes':new.stat().st_size,'sha256':hashlib.sha256(new.read_bytes()).hexdigest()},
    'original_dependency_declaration':{'path':old.relative_to(root).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}}
out=candidate/'BASELINE-PRESERVATION.json'
with out.open('x',encoding='utf-8') as stream:json.dump(manifest,stream,indent=2);stream.write('\n')
print(json.dumps({'preserved_sources':4,'held_dependency_declaration':manifest['new_dependency_declaration'],'production_edits':False}))
