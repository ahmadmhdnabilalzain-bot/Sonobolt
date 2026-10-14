"""Seal one full1718 source guard; no target import or cloud dispatch."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile
ROOT=Path('C:/Users/Opera/Projects/DJAI');BASE=Path(__file__).parent;HERE=BASE/'full1718-successor'
OLD=ROOT/'.runtime/canonical128-fixture-full-regression-preparation'
FOCUSED=ROOT/'.runtime/prepared-mix-render-recovery-preparation/module-binding-four-successor'
ATTEMPT='e965ff7b88914a929d2e4a1ad1a9b765';MIRROR='/tmp/djai-full142-regression-'+ATTEMPT
SELF='/tmp/dispatch_full142_regression_'+ATTEMPT+'.py';REMOTE_ARCHIVE='/tmp/full142-regression-source-'+ATTEMPT+'.zip'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(row):
    p=ROOT/row['path'];assert ref(p)==row;return p.read_bytes()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
template_path=BASE/'templates/INTAKE-MANIFEST.UNSEALED.json';plan=json.loads(template_path.read_bytes())
files={n:read(r) for n,r in plan['source_binding_rows'].items()}
old_exec=files['src/djai/prepared_set/natural_execution.py'];new_exec=(FOCUSED/'packet/src/djai/prepared_set/natural_execution.py').read_bytes()
assert len(old_exec)==16015 and len(new_exec)==16081
assert hashlib.sha256(new_exec).hexdigest()=='ecc838d8f25b7ccb972d1b4ae1b2ea070b54d22e6e4051defd1ef0e9474faae4'
files['src/djai/prepared_set/natural_execution.py']=new_exec
assert len(files)==365
for name,b in files.items():
    if name.endswith('.py'):ast.parse(b);compile(b,name,'exec')
    write(HERE/'packet'/name,b)
for row in plan['original_rows']:
    if row['path']=='models/basic-pitch/nmp.onnx':
        assert (row['bytes'],row['sha256'])==(230444,'2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec')
        continue
    body=(ROOT/row['path']).read_bytes();assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
binding={n:ref(HERE/'packet'/n) for n in sorted(files)}
rows=[{'path':n,'bytes':r['bytes'],'sha256':r['sha256'],'source_kind':'sealed_packet'} for n,r in binding.items()]
model=next(r for r in plan['mirror_rows'] if r['path']=='models/basic-pitch/nmp.onnx')
plan['packet_rows']=rows;plan['mirror_rows']=sorted(rows+[model],key=lambda r:r['path']);plan['source_binding_rows']=binding
plan.update(status='sealed_source_only_requires_independent_source_peer_and_actual_full_guard',mirror_root=MIRROR,
 mode='all1718',selected_tests=['tests'],expected_count=1718,
 current_focus_source=ref(FOCUSED/'SOURCE-PROPOSAL.json'),full_refusal_oracle=ref(BASE/'refusal-successor/SOURCE-DRAFT.json'),
 full_refusal_source_peer=ref(ROOT/'.runtime/prepared-mix-connected-union-independent/REFUSAL-DRAFT-SOURCE-REVIEW.json'))
oldmirror='/tmp/UNSEALED-DJAI-FULL142-NOT-A-DISPATCH'
for key in ('child_command','guard_command'):plan[key]=[s.replace(oldmirror,MIRROR) for s in plan[key]]
plan['environment']={k:v.replace(oldmirror,MIRROR) for k,v in plan['environment'].items()}
for key in ('original_test_function_assertions_unchanged','original_test_file_membership_unchanged','unchanged_permanent_test_files'):
    plan.pop(key,None)
plan['case_source_reconciliation']=ref(BASE/'SEMANTIC-OVERLAY-DRAFT.json')
plan['legacy_case_semantics']='Original1634 suite identities and assertions retained subject to independently reviewed four compatibility fixture migrations and explicit eight-branch cardinality/grant accounting. Current genuine refusal remains one positive-refusal control; historical128 body preserved separately.'
assert len(plan['original_rows'])==324 and len(plan['mirror_rows'])==366 and len(plan['packet_rows'])==365
assert len(plan['expected_case_set'])==1718 and len(plan['original_case_members'])==1634
write(HERE/'packet/INTAKE-MANIFEST.json',enc(plan))
payload={**files,'INTAKE-MANIFEST.json':(HERE/'packet/INTAKE-MANIFEST.json').read_bytes()};names=sorted(payload);assert len(names)==366
archive=HERE/'SOURCE366.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for n in names:
        info=zipfile.ZipInfo(n,(2026,10,13,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,payload[n])
with zipfile.ZipFile(archive) as z:assert z.namelist()==names and z.testzip() is None and all(z.read(n)==payload[n] for n in names)
operator=(BASE/'templates/dispatch.UNSEALED.template.py').read_text()
def replace(a,b):
    global operator
    assert operator.count(a)==1,(a,operator.count(a));operator=operator.replace(a,b)
replace('UNSEALED full142 operator template. Refuses invocation until finalized source peer.','One inactive full142/1718 guarded verification; original owners retained, root alone invokes.')
replace('    raise SystemExit("Unsealed operator template; no cloud or numerical dispatch authorized by this file.")\n','')
replace("MIRROR=Path('/tmp/UNSEALED-DJAI-FULL142-NOT-A-DISPATCH')",'MIRROR=Path('+repr(MIRROR)+')')
replace("OPERATOR=Path('/tmp/UNSEALED-DJAI-FULL142-OPERATOR.py')",'OPERATOR=Path('+repr(SELF)+')')
replace("ARCHIVE=Path('/tmp/UNSEALED-DJAI-FULL142-SOURCE.zip')",'ARCHIVE=Path('+repr(REMOTE_ARCHIVE)+')')
for prefix,p in [('ARCHIVE',archive),('MANIFEST',HERE/'packet/INTAKE-MANIFEST.json')]:
    r=ref(p);replace(prefix+'_BYTES=0',prefix+'_BYTES='+str(r['bytes']));replace(prefix+'_SHA='+repr('0'*64),prefix+'_SHA='+repr(r['sha256']))
line=next(s for s in operator.splitlines() if s.startswith('ZIP_NAMES='));replace(line,'ZIP_NAMES='+repr(names))
helpers=lambda text:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert helpers(operator)==helpers((OLD/'dispatch_once.py').read_text()) and len(helpers(operator))==10
compile(operator,'dispatch_once.py','exec');write(HERE/'dispatch_once.py',operator.encode())
wrapper=ROOT/'.runtime/discovery-current-pyin28-preparation/same-size-successor/root_cwd_wrapper.py'
assert ref(wrapper)['bytes']==152 and ref(wrapper)['sha256']=='b2fcd728660e596e24e2023e4a889443b1a888a4d9237b8390d3c35fb576244b'
scope={'schema':'full142-source-identical1718-regression-source-proposal-v1','status':'inactive_requires_full_source_operator_nonauthor_peers_and_fresh_original_owner_admission',
 'source_archive':ref(archive),'source_manifest':ref(HERE/'packet/INTAKE-MANIFEST.json'),'operator':ref(HERE/'dispatch_once.py'),'old_full_dispatcher':ref(OLD/'dispatch_once.py'),
 'counts':{'original_owner_rows':324,'source_payload_rows':365,'mirror_rows':366,'recursive_source':142,'flat_guard_source':119,'permanent_test_python':140,'script_python':53,'prospective_full_cases':1718},
 'limits':plan['limits'],'cpu_threads':2,'model_reference':model,
 'model_scope':'Exact prior existing230444BasicPitch original; no BeatThis or other new model grant/acquisition/copiedweight. No full third-party-code inventory claim.',
 'source_scope':'Exact latest four-case142 production with reviewed139→140 permanent tests, three old compatibility fixtures and reviewed eight-branch queue; current genuine parent refusal retains positive-refusal semantics, never musical-positive replacement.',
 'case_scope':'All1718 permanent cases in one selected tests directory; exact required case-set equality in collector, original1634 relative sequence comparison and all actual failures/skips preserved.',
 'controls_scope':'Four earlier synthetic75-second controlled render cases included in full regression; real native/system worker controls retain original prior model scope. No natural calibration or customer-positive acceptance.',
 'ten_old_helper_ASTs_exact':True,'boot_id_required':plan['boot_id_required'],'tools_and_PATH':{'tools':plan['tools'],'inherited_PATH':plan['tool_probe_inherited_PATH'],'fresh_root_probe_required':True},
 'genuine_refusal_peer':plan['full_refusal_source_peer'],'routing':ref(BASE/'NATIVE-CI-PUBLICATION-ROUTING-DRAFT.json'),
 'transport':{'operator_remote':SELF,'archive_remote':REMOTE_ARCHIVE,'candidate_root':MIRROR},
 'cwd_wrapper_reference':ref(wrapper),'cwd_wrapper_remote':'/tmp/djai-union-cwd-wrapper-20261013.py',
 'not_included':['No unreviewed bundle23/currentfair/supervisedparent3/new datasets.','No canonical installation, CI publication, new model grants, customer-positive calibration or merge clearance.'],
 'checks':['365Python/JSON/text payload body readbacks, source AST parse/compile only; all old324 nonmodel bodies locally rechecked.','Literal366ZIP members/CRC/every body exact; model metadata pin retained without local body acquisition.','Fulloperator tenhelpers AST exact to original successful128 full dispatcher; independent source/runtime checks remain required.'],
 'readiness':False,'merge_clearance':False}
op=scope['operator'];scope['root_invocation_cwd_independent']=['/workspaces/djai-engine/.venv/bin/python','-I','-B',scope['cwd_wrapper_remote'],'/workspaces/djai-engine/.venv/bin/python','-I','-B',SELF,'--no-jobs-asserted','--archive',REMOTE_ARCHIVE,'--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']]
write(HERE/'SOURCE-PROPOSAL.json',enc(scope));print(json.dumps({n:ref(p) for n,p in {'proposal':HERE/'SOURCE-PROPOSAL.json','operator':HERE/'dispatch_once.py','archive':archive,'manifest':HERE/'packet/INTAKE-MANIFEST.json'}.items()},indent=2))
