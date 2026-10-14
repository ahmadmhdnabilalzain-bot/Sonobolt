"""Declare two complete prospective source epochs; no target imports."""
from pathlib import Path
import ast
import hashlib
import json
import tomllib

root=Path(r'C:\Users\Opera\Projects\DJAI')
candidate=root/'development/pyin-production-integration-candidate'
def row(path, name=None):
    body=path.read_bytes()
    if path.suffix=='.py':ast.parse(body);compile(body,str(path),'exec')
    return {'path':name or path.relative_to(root).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
baseline_files={p.relative_to(root).as_posix():row(p) for p in sorted((root/'src/djai').glob('*.py'))}
test_files={p.relative_to(root).as_posix():row(p) for p in sorted((root/'tests').rglob('*.py'))}
assert len(baseline_files)==114 and len(test_files)==125
oldfreeze=json.loads((root/'development/pyin-exact-full-worker-candidate/SOURCE-FREEZE.json').read_bytes())
pins={r['path']:r for r in oldfreeze['external_files']}
assert all(v==pins[k] for k,v in baseline_files.items())
integrated_files=dict(baseline_files)
new_modules=sorted((candidate/'src/djai').glob('*.py'))
assert {p.name for p in new_modules}=={'pyin_exact.py','pyin_frontend.py','pitch_tracking.py','pitch_worker.py','mix_controller.py','automatic_analysis.py'}
for p in new_modules:
    name='src/djai/'+p.name;integrated_files[name]=row(p,name)
assert len(integrated_files)==116
private={p.relative_to(root).as_posix():row(p) for p in sorted(candidate.rglob('*')) if p.is_file()
         and p.name not in ('SOURCE-ORIGIN.json','SOURCE-FREEZE.json')}
assert len(list((candidate/'tests').glob('test_*.py')))==3
tomllib.loads((candidate/'pyproject.toml').read_text())
value={'schema':'pyin-production-integration-two-whole-source-epochs-v1',
    'status':'held_source_only_unexecuted','files':private,
    'production_epochs':{'baseline':{'members':sorted(baseline_files),'files':baseline_files},
                         'integrated':{'members':sorted(integrated_files),'files':integrated_files}},
    'permanent_test_epochs':{name:{'members':sorted(test_files),'files':test_files} for name in ('baseline','integrated')},
    'semantics':'Exactly one joint full source/test epoch; no mixed per-file unions. Integrated rows are prospective literal bodies, not actual execution or physical continuity.'}
target=candidate/'SOURCE-ORIGIN.json'
if target.exists():
    prior=target.read_bytes(); prior_sha=hashlib.sha256(prior).hexdigest()
    archive=root/'.runtime/frozen-unexecuted-pyin-integration-origin'
    archive.mkdir(exist_ok=True)
    saved=archive/(prior_sha+'.json')
    if saved.exists(): assert saved.read_bytes()==prior
    else:
        with saved.open('xb') as stream:stream.write(prior)
    target.unlink()
with target.open('x',encoding='utf-8') as stream:json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n')
print(json.dumps({'path':target.relative_to(root).as_posix(),'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
    'production_epochs':[114,116],'permanent_tests':125,'owned':len(private),'scope':'metadata AST/compile only'}))
