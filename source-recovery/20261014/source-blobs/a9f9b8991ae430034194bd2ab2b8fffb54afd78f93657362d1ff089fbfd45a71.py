"""Prepare one fresh source mirror with the four reviewed fixture migrations."""
import ast, copy, hashlib, json, uuid, zipfile
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI')
HERE=Path(__file__).resolve().parent
OLD=ROOT/'.runtime/canonical128-full-regression-preparation'
MIGRATION=ROOT/'.runtime/canonical128-fixture-migration-preparation/q9-validation-successor'
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
def encode(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
old_proposal=json.loads((OLD/'SOURCE-PROPOSAL.json').read_bytes())
old_manifest=json.loads((OLD/'packet/INTAKE-MANIFEST.json').read_bytes())
migration=json.loads((MIGRATION/'SOURCE-PROPOSAL.json').read_bytes())
old_archive=ROOT/old_proposal['candidate_archive_reference']['path']
assert ref(old_archive)==old_proposal['candidate_archive_reference']
with zipfile.ZipFile(old_archive) as z:
    assert z.testzip() is None
    payload={n:z.read(n) for n in z.namelist() if n!='INTAKE-MANIFEST.json'}
assert len(payload)==17
for row in migration['changes']:
    assert ref(ROOT/row['target'])==row['before']
    p=ROOT/row['proposed']['path'];assert ref(p)==row['proposed']
    payload[row['target']]=p.read_bytes()
assert len(payload)==21
for name,b in payload.items():ast.parse(b);save(HERE/'packet'/name,b)
attempt=uuid.uuid4().hex
old_attempt=old_proposal['attempt']
mirror='/tmp/djai-canonical128-fixture-regression-'+attempt
remote_operator='/tmp/dispatch_canonical128_fixture_regression_'+attempt+'.py'
remote_archive='/tmp/canonical128-fixture-regression-source-'+attempt+'.zip'
remote_wrapper='/tmp/canonical128-fixture-regression-cwd-'+attempt+'.py'
manifest=copy.deepcopy(old_manifest)
manifest['mirror_root']=mirror
for key in ('child_command','guard_command'):
    manifest[key]=[arg.replace(old_manifest['mirror_root'],mirror) for arg in manifest[key]]
manifest['environment']={k:v.replace(old_manifest['mirror_root'],mirror) for k,v in manifest['environment'].items()}
for row in manifest['mirror_rows']:
    if row['path'] in payload:
        b=payload[row['path']];row.update(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),source_kind='sealed_packet')
manifest['packet_rows']=[{'path':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in sorted(payload.items())]
manifest['expected_outcome']='Observed full1635 outcomes only; exact original assertion ASTs preserved, three test fixtures and one shared development fixture explicitly migrated; no skips/xfail added.'
manifest['scope']='Prospective128 isolated projection with four declared technical fixture migrations; exact genuine default public refusal control. No canonical installation or customer-positive acceptance.'
manifest['fixture_migration_reference']=ref(MIGRATION/'SOURCE-PROPOSAL.json')
manifest['fixture_migration_source_review_reference']=ref(ROOT/'.runtime/canonical128-fixture-migration-independent/SOURCE-REVIEW.json')
manifest['fixture_override_targets']=[r['target'] for r in migration['changes']]
manifest['original_test_function_assertions_unchanged']=True
manifest['original_test_file_membership_unchanged']=True
manifest['unchanged_permanent_test_files']=123
manifest['prior_failed_guard_archive_reference']=migration['original_failed_archive_reference']
assert len(manifest['original_rows'])==324 and len(manifest['mirror_rows'])==337 and len(manifest['packet_rows'])==21
assert manifest['original_membership']==old_manifest['original_membership'] and manifest['mirror_membership']==old_manifest['mirror_membership']
assert manifest['historical_original_case_sequence_sha256']==old_manifest['historical_original_case_sequence_sha256']
for row in manifest['original_rows']:
    if row['path']=='models/basic-pitch/nmp.onnx':continue
    b=(ROOT/row['path']).read_bytes();assert (len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256'])
body=encode(manifest);save(HERE/'packet/INTAKE-MANIFEST.json',body);payload['INTAKE-MANIFEST.json']=body
archive=HERE/'SOURCE22.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,b in sorted(payload.items()):z.writestr(name,b)
with zipfile.ZipFile(archive) as z:
    assert len(z.namelist())==22 and z.namelist()==sorted(payload) and z.testzip() is None
    assert all(z.read(n)==b for n,b in payload.items())
old_operator=(OLD/'dispatch_once.py').read_text()
operator=old_operator
changes={
 "MIRROR=Path("+repr(old_manifest['mirror_root'])+")":"MIRROR=Path("+repr(mirror)+")",
 "OPERATOR=Path("+repr(old_proposal['root_only_invocation'][3])+")":"OPERATOR=Path("+repr(remote_operator)+")",
 "ARCHIVE=Path("+repr(old_proposal['root_only_invocation'][5])+")":"ARCHIVE=Path("+repr(remote_archive)+")",
 'ARCHIVE_BYTES='+str(old_proposal['candidate_archive_reference']['bytes']):'ARCHIVE_BYTES='+str(ref(archive)['bytes']),
 'ARCHIVE_SHA='+repr(old_proposal['candidate_archive_reference']['sha256']):'ARCHIVE_SHA='+repr(ref(archive)['sha256']),
 'MANIFEST_BYTES='+str(old_proposal['command_manifest_reference']['bytes']):'MANIFEST_BYTES='+str(len(body)),
 'MANIFEST_SHA='+repr(old_proposal['command_manifest_reference']['sha256']):'MANIFEST_SHA='+repr(hashlib.sha256(body).hexdigest()),
 'len(ZIP_NAMES)==18 and len(set(ZIP_NAMES))==18':'len(ZIP_NAMES)==22 and len(set(ZIP_NAMES))==22',
 "len(plan['packet_rows'])==17":"len(plan['packet_rows'])==21",
}
old_zip=next(n for n in old_operator.splitlines() if n.startswith('ZIP_NAMES='))
changes[old_zip]='ZIP_NAMES='+repr(sorted(payload))
for old,new in changes.items():
    assert operator.count(old)==1,old
    operator=operator.replace(old,new)
reversed_text=operator
for old,new in reversed(list(changes.items())):reversed_text=reversed_text.replace(new,old)
assert reversed_text==old_operator
asts=lambda text:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert asts(old_operator)==asts(operator) and len(asts(operator))==10
save(HERE/'dispatch_once.py',operator.encode())
wrapper="import os,runpy,sys\nos.chdir('/workspaces/djai-engine')\nsys.argv[0]="+repr(remote_operator)+"\nrunpy.run_path(sys.argv[0],run_name='__main__')\n"
save(HERE/'cwd.py',wrapper.encode())
op=ref(HERE/'dispatch_once.py')
proposal={'schema':'canonical128-fixture-full-regression-source-v1','status':'inactive_source_only_requires_independent_peer_and_actual',
 'attempt':attempt,'candidate_root':mirror,'predecessor_proposal_reference':ref(OLD/'SOURCE-PROPOSAL.json'),
 'fixture_migration_reference':ref(MIGRATION/'SOURCE-PROPOSAL.json'),'fixture_source_review_reference':manifest['fixture_migration_source_review_reference'],
 'prior_failed_archive_reference':migration['original_failed_archive_reference'],
 'operator_reference':op,'archive_reference':ref(archive),'manifest_reference':ref(HERE/'packet/INTAKE-MANIFEST.json'),
 'wrapper_reference':ref(HERE/'cwd.py'),'source_archive_members':22,'packet_payload_files':21,'canonical_original_rows':324,'prospective_rows':337,
 'prospective_production_members':128,'permanent_test_members':126,'unchanged_permanent_test_files':123,'unchanged_test_case_assertions':True,
 'fixture_overrides':manifest['fixture_override_targets'],'full_collection_cases':1635,'expected_outcome':'observed_only_no_PASS_assumption',
 'limits':manifest['limits'],'cpu_threads':2,'scope':[
  'All16 production projection bodies and genuine default public refusal test byte exact to failed prospective128 run; only4 reviewed fixture source bodies differ.',
  'All original collection/order/assertions and same5 historical skips retained for comparison; skipped outcomes are observed, never forced. No xfail/new skip/no subset selection.',
  'Technical fixture absent-flag fallback remains separate from genuine public default-refusal acceptance. Whole suite pass would not qualify natural customer-positive output.',
  'Original324 model/metadata/source fixtures and all337 mirror rows held. BasicPitch model handling, native executable proofs, guard600/3072/CPU2 and metadata caps unchanged.',
  'Operator whole-source reversal exact after declared paths/pins/ZIP22/packet21 changes; all10 helpers AST exact. No target imports/tests/cloud/canonical mutation by author.'
 ],'root_only_cwd':'/workspaces/djai-engine',
 'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-I','-B',remote_wrapper,'--archive',remote_archive,'--no-jobs-asserted','--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']],
 'transport':[{'local':ref(p),'remote':r} for p,r in [(HERE/'dispatch_once.py',remote_operator),(archive,remote_archive),(HERE/'cwd.py',remote_wrapper)]],
 'framing':{'begin':'CANONICAL128_FULL_METADATA_BEGIN','end':'CANONICAL128_FULL_METADATA_END'},
 'canonical_activation':False,'natural_customer_positive_acceptance':False}
save(HERE/'SOURCE-PROPOSAL.json',encode(proposal))
print(json.dumps({'proposal':ref(HERE/'SOURCE-PROPOSAL.json'),'operator':op,'archive':ref(archive),'manifest':ref(HERE/'packet/INTAKE-MANIFEST.json')}))
