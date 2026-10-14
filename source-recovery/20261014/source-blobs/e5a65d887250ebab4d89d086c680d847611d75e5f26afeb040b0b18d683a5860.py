"""Historical1635 identities plus static new inventory; no pytest collection."""
import ast
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile
ROOT=Path('C:/Users/Opera/Projects/DJAI');BASE=Path(__file__).parent
OLD=ROOT/'.runtime/canonical128-fixture-full-regression-stream-actual-ed7257a855794c47833902fc69339908'
FOCUSED=ROOT/'.runtime/prepared-mix-connected-union-preparation'
archive=(OLD/'ORIGINAL-METADATA.zip').read_bytes()
assert len(archive)==212858 and hashlib.sha256(archive).hexdigest()=='cd3f0b9a6b502559459d42a34bcea29e39fc9830bd4c59266a1c20d2bef3a4dd'
with zipfile.ZipFile(OLD/'ORIGINAL-METADATA.zip') as z:
    assert z.testzip() is None
    xml=z.read('tests.xml');assert xml==(OLD/'metadata/tests.xml').read_bytes()
baseline=[(c.attrib['classname'],c.attrib['name']) for c in ET.fromstring(xml).iter('testcase')]
assert len(baseline)==1635 and len(set(baseline))==1635
relocated=[('tests.test_canonical_prepared_refusal' if c=='regression.test_canonical_prepared_refusal' else c,n) for c,n in baseline]
oldclasses={c for c,n in relocated}
derived=[]
for path in sorted((FOCUSED/'packet/tests').glob('test_*.py')):
    classname='tests.'+path.stem
    for node in ast.parse(path.read_bytes()).body:
        if not isinstance(node,ast.FunctionDef) or not node.name.startswith('test_'):continue
        ds=[d for d in node.decorator_list if isinstance(d,ast.Call) and isinstance(d.func,ast.Attribute) and d.func.attr=='parametrize']
        assert len(ds)<=1
        suffixes=['']
        if ds:
            d=ds[0];assert not d.keywords
            names=ast.literal_eval(d.args[0]).split(',');values=ast.literal_eval(d.args[1]);suffixes=[]
            for i,value in enumerate(values):
                row=value if len(names)>1 else (value,)
                suffixes.append('['+'-'.join(str(v) if isinstance(v,(str,int,float,bool)) or v is None else name+str(i) for name,v in zip(names,row))+']')
        derived.extend((classname,node.name+s) for s in suffixes)
assert len(derived)==124
overlap=[x for x in derived if x in relocated]
assert len(overlap)==48
assert all(x in relocated for x in derived if x[0] in oldclasses)
added=[x for x in derived if x not in relocated]
assert len(added)==76
full=sorted(relocated+added)
assert len(full)==1711 and len(set(full))==1711
report={'schema':'prepared142-full-regression-static-case-reconciliation-v1','status':'draft_not_actual_collection',
 'historical_original_archive':{'bytes':len(archive),'sha256':hashlib.sha256(archive).hexdigest()},
 'historical_cases':1635,'existing_eight_branch_cases_same_IDs':48,'new_cases':76,'prospective_full_cases':1711,
 'relocation':'Exact existing public refusal identity moves regression.test_canonical_prepared_refusal to tests.test_canonical_prepared_refusal; function name unchanged.',
 'new_case_ids':[{'classname':c,'name':n} for c,n in added],
 'prospective_case_set':[{'classname':c,'name':n} for c,n in full],
 'boundaries':['Static sets reconcile coverage; runtime pytest order and outcomes must be observed.','No old outcomes relabelled or new skip/xfail granted; historical five skips still require actual reason qualification.','No final full-regression source/dispatch sealed pending corrected focused gate.']}
body=(json.dumps(report,indent=2,sort_keys=True)+'\n').encode();path=BASE/'DRAFT-CASES.json'
with path.open('xb') as f:f.write(body)
assert path.read_bytes()==body
print(json.dumps({'path':path.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),'prospective_cases':1711,'new_cases':76}))
