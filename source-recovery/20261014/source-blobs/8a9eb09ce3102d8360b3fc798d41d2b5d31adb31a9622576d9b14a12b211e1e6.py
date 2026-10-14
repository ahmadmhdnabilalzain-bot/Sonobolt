"""Explicit unchanged case selections for the newly frozen performance source."""
import ast,hashlib,json,shlex
from pathlib import Path
root=Path(__file__).resolve().parent.parent
old='development/adjacent-tempo-set-candidate'
new='development/adjacent-tempo-set-performance-candidate'
freeze=root/new/'SOURCE-WIRE-SUCCESSOR-FREEZE.json';body=freeze.read_bytes()
if len(body)!=41057 or hashlib.sha256(body).hexdigest()!='97c3f45d832a0916c01c5ec35ffd8ffa22b2967a2ff603513fb2a800aad747c9':raise ValueError('freeze')
if (root/old/'test_set_connection.py').read_bytes()!=(root/new/'test_set_connection.py').read_bytes():raise ValueError('original tests changed')
part=json.loads((root/'development/adjacent-tempo-set-check-partition-candidate/PARTITION.json').read_bytes())
names=[n.name for n in ast.parse((root/new/'test_decision_authority.py').read_bytes()).body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
if len(names)!=3:raise ValueError('fixed three controls')
groups=[]
for i,p in enumerate(part['partitions']):
    nodes=[n.replace(old+'/',new+'/') for n in p['node_ids']]
    ids=[{'classname':r['classname'].replace('adjacent-tempo-set-candidate','adjacent-tempo-set-performance-candidate'),'name':r['name']} for r in p['expected_junit_ids']]
    if i==0:
        nodes.extend(new+'/test_decision_authority.py::'+name for name in names)
        ids.extend({'classname':'development.adjacent-tempo-set-performance-candidate.test_decision_authority','name':name} for name in names)
    filename='sixteen' if i==0 else 'twenty'
    argv=['.venv/bin/python','-B','scripts/run_guarded_check.py','--minimum-launch-mib','1536','--','.venv/bin/python','-B','-m','pytest','-q',*nodes,'--junitxml=.runtime/cloud-reports/adjacent-tempo-set-performance-'+filename+'-tests.xml']
    groups.append({'name':filename,'expected_case_count':len(ids),'expected_junit_ids':ids,'node_ids':nodes,'argv':argv,
      'command':'PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 '+shlex.join(argv),'limits':p['limits']})
result={'schema':'performance-wire212-explicit-check-selection-v1','source_freeze_reference':{'path':str(freeze),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()},
 'original_test_source_byte_exact':True,'original_case_union':14,'added_authority_controls':3,'groups':groups,
 'status':'declared_before_execution','acceptance_scope':'composite original13+1 plus three authority controls; no historical166 qualification'}
out=root/'.runtime/adjacent-set-performance-check-selection.json'
with out.open('xb') as f:f.write(json.dumps(result,sort_keys=True,indent=2).encode())
print(json.dumps({'selection':str(out),'groups':[{k:g[k] for k in ('name','expected_case_count','command')} for g in groups]}))
