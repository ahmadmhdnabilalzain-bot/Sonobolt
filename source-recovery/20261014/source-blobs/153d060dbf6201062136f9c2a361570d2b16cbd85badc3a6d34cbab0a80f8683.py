"""Seal canonical connection-control proposal after the reviewed source install."""
from pathlib import Path
import ast
import hashlib
import json
import uuid

ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
PRIVATE=ROOT/'development/pyin-production-integration-candidate'
OUT=ROOT/'development/pyin-canonical28-connection-selection'
assert not OUT.exists();OUT.mkdir()
def ref(path):
    raw=path.read_bytes()
    if path.suffix=='.py':ast.parse(raw);compile(raw,str(path),'exec')
    return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def write(name,value):
    path=OUT/name
    with path.open('x',encoding='utf-8',newline='\n') as stream:json.dump(value,stream,indent=2,sort_keys=True);stream.write('\n')
    return ref(path)
origin=json.loads((PRIVATE/'SOURCE-ORIGIN.json').read_bytes())
future=origin['production_epochs']['integrated']['files'];permanent=origin['permanent_test_epochs']['integrated']['files']
assert len(future)==116 and len(permanent)==125
for name,row in {**future,**permanent}.items():assert ref(ROOT/name)==row
private_manifest=json.loads((PRIVATE/'CONTROL-MANIFEST.json').read_bytes())
actual=json.loads((ROOT/'.runtime/pyin-private28-actual/QUALIFIED.json').read_bytes())
mapped=actual['case_identity_association']['mappings'];assert len(mapped)==28
cases=[]
for row in mapped:
    selected=row['test_path'];name=row['test_name']
    assert name in [n.name for n in ast.parse((ROOT/selected).read_bytes()).body if isinstance(n,ast.FunctionDef)]
    classname,case=row['actual_junit_id'].split('::');assert case==name
    cases.append({'path':selected,'name':name,'junit_classname':classname})
assert len({(r['junit_classname'],r['name']) for r in cases})==28
nonce=uuid.uuid4().hex
manifest=dict(private_manifest)
manifest.update(schema='pyin-production-canonical28-command-proposal-v1',expected_cases=cases,
    basetemp='/workspaces/djai-engine/.runtime/temp/pyin-canonical28-'+nonce,
    junit='/workspaces/djai-engine/.runtime/cloud-reports/pyin-canonical28-'+nonce+'.xml',
    environment={'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1','DJAI_PYIN_CANONICAL':'1'},
    unset_environment=[],scope='Actual integrated canonical116 package algorithm/connection/constructed ownership controls, including tiny real worker; no Windows/natural/mix quality/CI acceptance credit')
manifest['command'][-2]='--basetemp='+manifest['basetemp'];manifest['command'][-1]='--junitxml='+manifest['junit']
manifest_ref=write('CONTROL-MANIFEST.json',manifest)
method_ref=write('METHOD.json',{'schema':'pyin-canonical28-method-v1','status':'held_source_only_unexecuted',
    'mode':'DJAI_PYIN_CANONICAL=1; fixtures require actual canonical root/src paths and byte-equal held six modules',
    'command_manifest':manifest_ref,'expected_count':28,'test_counts':[12,8,8],
    'production_members':116,'permanent_python_files':125,
    'private_qualification':ref(ROOT/'.runtime/pyin-private28-actual/QUALIFIED.json'),
    'private_manifest_namespace_discrepancy':'Retained original prediction mismatch; new expected namespaces derive literal actual root-relative XML identities, with unchanged source file/function mapping',
    'limits':manifest['limits'],'activation':False,'merge_clearance':False})
old=json.loads((PRIVATE/'SOURCE-FREEZE.json').read_bytes())
external={r['path']:r for r in old['owned_files']+old['external_files'] if not r['path'].startswith('src/djai/')}
external.update(future)
for name in ['development/pyin-production-integration-candidate/SOURCE-FREEZE.json',
    '.runtime/pyin-private28-actual/QUALIFIED.json','.runtime/pyin-private28-actual/result.json',
    '.runtime/pyin-private28-actual/stdout.txt','.runtime/pyin-private28-actual/stderr.txt','.runtime/pyin-private28-junit.xml',
    '.runtime/pyin-production-independent/INSTALLER-SUCCESSOR-REVIEW.json',
    '.runtime/pyin-integrated-source-install-local.json']:
    external[name]=ref(ROOT/name)
for name,row in external.items():assert ref(ROOT/name)==row
freeze_ref=write('SOURCE-FREEZE.json',{'schema':'pyin-canonical28-source-freeze-v1','status':'held_source_only_unexecuted',
    'owned_files':[manifest_ref,method_ref],'external_files':[external[k] for k in sorted(external)],
    'owned_count':2,'external_count':len(external),'total_count':len(external)+2,
    'production_members':116,'permanent_python_files':125,'activation':False,'merge_clearance':False,
    'scope':'Fresh canonical28 software controls; prior private outcome is a prerequisite only'})
source=(ROOT/'.runtime/dispatch_pyin_private28_once.py').read_text()
old_freeze=(PRIVATE/'SOURCE-FREEZE.json').read_bytes()
source=source.replace("FREEZE = 'development/pyin-production-integration-candidate/SOURCE-FREEZE.json'",'FREEZE = '+repr(freeze_ref['path']))
source=source.replace('FREEZE_BYTES = 49031','FREEZE_BYTES = '+str(freeze_ref['bytes']))
source=source.replace("FREEZE_SHA = '1583f6083d6d1184ed6dbd3c028faddd6c7333983c4113cb141cfe0aad41d30b'",'FREEZE_SHA = '+repr(freeze_ref['sha256']))
source=source.replace("MANIFEST = ROOT / 'development/pyin-production-integration-candidate/CONTROL-MANIFEST.json'",'MANIFEST = ROOT / '+repr(manifest_ref['path']))
source=source.replace("FREEZE_SHA, '286'","FREEZE_SHA, "+repr(str(len(external)+2)))
source=source.replace("manifest = read(MANIFEST, 9818, '99d9effc42c5b2c2fac32eb9e8590f284982f31cd64b6bc4975386bfb5a310d0')",'manifest = read(MANIFEST, '+str(manifest_ref['bytes'])+', '+repr(manifest_ref['sha256'])+')')
source=source.replace('pyin-production-private28-command-proposal-v1','pyin-production-canonical28-command-proposal-v1')
expected=list(manifest['command']);expected[0]=expected[6]='/workspaces/djai-engine/.venv/bin/python'
lines=source.splitlines();indices=[i for i,l in enumerate(lines) if l.startswith('expected = ')];assert len(indices)==1
lines[indices[0]]='expected = '+repr(expected);source='\n'.join(lines)+'\n'
source=source.replace("assert manifest['environment'] == {'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1'}",
    "assert manifest['environment'] == {'PYTHONPATH':'/workspaces/djai-engine/src','PYTHONDONTWRITEBYTECODE':'1','DJAI_PYIN_CANONICAL':'1'}")
source=source.replace("assert manifest['unset_environment'] == ['DJAI_PYIN_CANONICAL']","assert manifest['unset_environment'] == []")
source=source.replace('One-use private28 software-control operator; no canonical activation.',
    'One-use canonical28 connection-control operator; no merge acceptance.')
source=source.replace('one private28 software-control run','one canonical28 software-control run')
raw=source.encode();ast.parse(raw);compile(raw,'canonical28-operator','exec')
operator=ROOT/'.runtime/dispatch_pyin_canonical28_once.py'
with operator.open('xb') as stream:stream.write(raw)
print(json.dumps({'freeze':freeze_ref,'count':len(external)+2,'manifest':manifest_ref,'method':method_ref,
    'operator':ref(operator),'junit':manifest['junit'],'basetemp':manifest['basetemp'],'no_target_imports':True}))
