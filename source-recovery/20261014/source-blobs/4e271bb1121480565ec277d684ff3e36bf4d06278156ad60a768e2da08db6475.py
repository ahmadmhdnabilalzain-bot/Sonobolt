import ast,hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent
base=root/'development/artbeat-eight-assessment-candidate'
freeze=base/'SOURCE-SUCCESSOR-FREEZE.json';b=freeze.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(55701,'2d6ce3a851a72c4acdb4a5835450b605684e0222b63568d1815ce08ca638a3d4')
tests=ast.parse((base/'test_assessment_controls.py').read_bytes())
names=[n.name for n in tests.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
assert len(names)==8 and len(set(names))==8
argv=['.venv/bin/python','-B','scripts/run_guarded_check.py','--minimum-launch-mib','1536','--','.venv/bin/python','-B','-m','pytest','-q','development/artbeat-eight-assessment-candidate/test_assessment_controls.py','--junitxml=.runtime/cloud-reports/artbeat-eight-software-controls.xml']
value={'source_freeze_reference':{'path':str(freeze.relative_to(root)).replace('\\','/'),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},'source_identity_count':311,'argv':argv,'command':'PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 '+' '.join(argv),'expected_cases':8,'expected_junit_ids':[{'classname':'development.artbeat-eight-assessment-candidate.test_assessment_controls','name':n} for n in names],'limits':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536},'scope':'software controls only; no real labels, media, models, numeric phase or provider acceptance'}
dest=root/'.runtime/artbeat-eight-software-selection.json'
with dest.open('xb') as f:f.write(json.dumps(value,sort_keys=True,indent=2).encode())
print('ART8 software selection sealed; not executed')
