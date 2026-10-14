"""Stdlib source assembly only; no target imports, cloud operations, or execution."""
import ast
import hashlib
import json
from pathlib import Path
import re

ROOT=Path('C:/Users/Opera/Projects/DJAI')
OUT=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation/current-family-draft'
PRIOR=ROOT/'development/jamalt-queued-pair-current126-candidate'
PREP=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation'
FAMILY='/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd'
WORK='/workspaces/djai-engine'

def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def row(name,body):
    return {'path':name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}

def ref(path):
    return row(path.relative_to(ROOT).as_posix(),path.read_bytes())

def functions(source):
    return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)}

OUT.mkdir(exist_ok=False)
files={}
def put(name,value):
    body=value if isinstance(value,bytes) else encoded(value)
    path=OUT/name;path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:stream.write(body)
    files[name]=row(FAMILY+'/'+name,body)
    return files[name]

old_plan=json.loads((PREP/'PLAN.json').read_bytes())
old_refs=old_plan['old_direct_refs']
for name,item in old_refs.items():
    assert row(item['path'],(PRIOR/name).read_bytes())==item
oldfreeze=json.loads((PRIOR/'SOURCE-FREEZE.json').read_bytes())
assert oldfreeze['row_count']==len(oldfreeze['owned_files'])+len(oldfreeze['external_files'])==318
epoch_path=ROOT/'.runtime/DISCOVERY-TMP-CLOUD-CURRENT-EPOCH.json'
epoch=json.loads(epoch_path.read_bytes())
canonical={item['path']:{k:item[k] for k in ('bytes','sha256')} for item in epoch['rows']}
assert len(canonical)==242
for name,pin in canonical.items():assert {k:ref(ROOT/name)[k] for k in ('bytes','sha256')}==pin
assert canonical['src/djai/automatic_analysis.py']=={'bytes':85159,'sha256':'2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'}
admission_receipt_path=ROOT/'.runtime/DISCOVERY-PYIN28-ADMISSION-INSTALLED.json'
admission_receipt=json.loads(admission_receipt_path.read_bytes())
strict_row=admission_receipt['installed']
assert strict_row=={'path':'development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json','bytes':132606,'sha256':'ee93fd8b1d4c7311e4d3e651bb2d6e919accce1795388a83820e3e492c4e537a'}
old_driver=(PRIOR/'driver_candidate.py').read_bytes()
assert old_driver.count(b'ROOT = HERE.parents[1]')==1
driver=old_driver.replace(b'ROOT = HERE.parents[1]',b"ROOT = Path('/workspaces/djai-engine')")
assert functions(driver)==functions(old_driver)
driver_ref=put('driver_candidate.py',driver)
old_supervisor=(PREP/'proposed/supervisor_candidate.py').read_bytes()
assert old_supervisor.count(b'PROJECT_ROOT = Path(__file__).resolve().parents[2]')==1
supervisor=old_supervisor.replace(b'PROJECT_ROOT = Path(__file__).resolve().parents[2]',b"PROJECT_ROOT = Path('/workspaces/djai-engine')")
assert functions(supervisor)==functions(old_supervisor)
supervisor_ref=put('supervisor_candidate.py',supervisor)
for name in ('publisher_reference.py','scorer_candidate.py','FIXED-PROTOCOL.json','PAIR-PINS.json'):
    put(name,(PRIOR/name).read_bytes())
sourcepins=json.loads((PRIOR/'SOURCE-PINS.json').read_bytes())
sourcepins['files']['src/djai/automatic_analysis.py']=canonical['src/djai/automatic_analysis.py']
sourcepins['status']='source_only_discovery_tmp_family_derivative_unexecuted'
sourcepins['historical_queued_source_pins_reference']=ref(PRIOR/'SOURCE-PINS.json')
put('SOURCE-PINS.json',sourcepins)
codes=json.loads((PRIOR/'CODE-PINS.json').read_bytes())
codes['files']['src/djai/automatic_analysis.py']=canonical['src/djai/automatic_analysis.py']
for name in ('driver_candidate.py','publisher_reference.py','scorer_candidate.py'):
    previous='development/jamalt-queued-pair-current126-candidate/'+name
    assert previous in codes['files']
    codes['files'].pop(previous)
    codes['files'][FAMILY+'/'+name]={k:files[name][k] for k in ('bytes','sha256')}
codes['strict_pyin_setup_files'][strict_row['path']]={k:strict_row[k] for k in ('bytes','sha256')}
codes['word_driver_prerequisite']['driver_reference']=driver_ref
codes['word_driver_prerequisite']['current_body_association']='Same queued driver function ASTs; only ROOT is explicitly the original canonical workspace because the source family is at the one fixed TMP path. Historical word17 remains old-body evidence.'
codes['status']='prospective_discovery_current116126_fixed_tmp_family_no_natural_outcome'
for name in codes['production_source_members']:
    assert codes['files'][name]==canonical[name]
for name in codes['permanent_test_members']:
    assert codes['permanent_test_files'][name]==canonical[name]
codes_ref=put('CODE-PINS.json',codes)
old_launcher=(PRIOR/'launcher_candidate.py').read_bytes().decode()
launcher=old_launcher.replace("DRIVER_RELATIVE = 'development/jamalt-queued-pair-current126-candidate/driver_candidate.py'",'DRIVER_RELATIVE = '+repr(FAMILY+'/driver_candidate.py'))
launcher=launcher.replace("CODE_PINS_PIN = (48485, 'd389692c5aa1d232b06b6b189a037957eb0130752572eb03014b8a2b8edc83d1')",'CODE_PINS_PIN = '+repr((codes_ref['bytes'],codes_ref['sha256'])))
launcher=launcher.replace("(29830, '67d54f6c06fc56b25e35c82a847832988f848f9555e9a0524f0f40678e8af94c')",repr((driver_ref['bytes'],driver_ref['sha256'])))
assert 'FIXED_TMP_SOURCE_PATHS' not in launcher
newline='\r\n' if '\r\n' in launcher else '\n'
insert='FIXED_TMP_SOURCE_PATHS = '+repr(tuple(FAMILY+'/'+n for n in ('driver_candidate.py','publisher_reference.py','scorer_candidate.py')))+newline
launcher=launcher.replace('DRIVER_RELATIVE = ',insert+'DRIVER_RELATIVE = ',1)
needle='    fragment = Path(relative)'+newline
extra="    if relative in FIXED_TMP_SOURCE_PATHS:"+newline+"        path = Path(relative)"+newline+"        if root != Path('/workspaces/djai-engine') or path.resolve() != path:"+newline+"            raise ValueError('Exact relocated source or canonical workspace differs.')"+newline+"        _physical(path)"+newline+"        return path"+newline
assert launcher.count(needle)==1
launcher=launcher.replace(needle,extra+needle)
old_fns=functions(old_launcher);new_fns=functions(launcher)
assert {n for n in old_fns if old_fns[n]!=new_fns[n]}=={'_confined','_driver'}
launcher_ref=put('launcher_candidate.py',launcher.encode())
for name in files:
    if name.endswith('.py'):
        body=(OUT/name).read_bytes();ast.parse(body);compile(body,name,'exec')
put('CURRENT-EPOCH.json',epoch_path.read_bytes())
discovery_q_path=ROOT/'.runtime/discovery-canonical10-actual-independent/QUALIFIED.json'
discovery_q=json.loads(discovery_q_path.read_bytes())
assert discovery_q['canonical_subject_reference']=={'path':'src/djai/automatic_analysis.py',**canonical['src/djai/automatic_analysis.py']}
assert discovery_q['outcome']['counts']=={'passed':10,'failed':0,'errors':0,'skipped':0}
baseline={'schema':'immutable_queued318_history_reference_v1','source_freeze_reference':ref(PRIOR/'SOURCE-FREEZE.json'),'code_pins_reference':ref(PRIOR/'CODE-PINS.json'),'row_count':318,'historical_automatic_analysis':{'bytes':77008,'sha256':'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb'},'current_fitness_credit':False}
put('HISTORICAL-QUEUED-BASELINE.json',baseline)
draft={'schema':'jamalt-discovery-current-family-foundation-v1','status':'inactive_unsealed_pending_actual_strict28_and_fullsuite_qualifications','fixed_family_root':FAMILY,'canonical_workspace_root':WORK,'family_source_relocation_is_broader_than_original_path_only_draft':True,'files':list(files.values()),'driver_all_function_ASTs_unchanged':True,'publisher_and_scorer_bytes_unchanged':True,'supervisor_all_function_ASTs_match_prior_TMP_path_draft':True,'launcher_changed_function_ASTs':['_confined','_driver'],'exact_launcher_TMP_source_paths':[FAMILY+'/'+n for n in ('driver_candidate.py','publisher_reference.py','scorer_candidate.py')],'canonical_discovery_qualification':ref(discovery_q_path),'strict_admission_actual_receipt':ref(admission_receipt_path),'current_epoch':ref(epoch_path),'historical_baseline':baseline,'pending':['Fresh strict28 raw records and independent qualification.','Fresh unfiltered fullsuite exact-byte TMP mirror records and independent source/command qualification.','Seal exact current/historical role contracts and original TMP raw/Q/stream/XML/scratch allowlist.','Seal child, source-freeze and one-use operator only after both qualifications exist.'],'source_only':True,'cloud_calls':False,'target_imports':False,'numerical_execution':False,'active_files_changed':False,'operator_issued':False}
with (OUT/'DRAFT.json').open('xb') as stream:stream.write(encoded(draft))
for name,item in old_refs.items():assert row(item['path'],(PRIOR/name).read_bytes())==item
for name,pin in canonical.items():assert {k:ref(ROOT/name)[k] for k in ('bytes','sha256')}==pin
print(json.dumps(ref(OUT/'DRAFT.json')))
print(json.dumps({'family':FAMILY,'driver':driver_ref,'supervisor':supervisor_ref,'launcher':launcher_ref,'code_pins':codes_ref,'pending_qualifications':2,'operator_issued':False}))
