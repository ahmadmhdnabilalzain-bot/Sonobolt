"""Draft source assembly only. Never seal/dispatch before focused110 outcome."""
import ast
import hashlib
import json
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE=Path(__file__).parent
OLD=ROOT/'.runtime/canonical128-fixture-full-regression-preparation'
FOCUSED=ROOT/'.runtime/prepared-mix-connected-union-preparation'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(path):
    b=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def write(path,body):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(body)
    assert path.read_bytes()==body
def read(row):
    p=ROOT/row['path'];assert ref(p)==row;return p.read_bytes()
manifest=json.loads((OLD/'packet/INTAKE-MANIFEST.json').read_bytes())
freeze=json.loads((FOCUSED/'packet/SOURCE-FREEZE.json').read_bytes())
assert len(manifest['mirror_rows'])==337 and len(freeze['owned_files'])==158
files={};lineage={};external=[]
for row in manifest['mirror_rows']:
    name=row['path']
    if name=='models/basic-pitch/nmp.onnx':external.append(row);continue
    p=OLD/'packet'/name
    if not p.exists():p=ROOT/name
    b=p.read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256']),name
    files[name]=b;lineage[name]=ref(p)
for row in freeze['owned_files']:
    name=row['path'].split('/packet/',1)[1];files[name]=read(row);lineage[name]=row
historical='regression/test_canonical_prepared_refusal.py'
original=files.pop(historical);oldref=lineage.pop(historical)
assert len(original)==5982 and sha(original)=='525aead45bdc02e974e2f61f0c4c34eff470259d214641b22994e44cc796c0cc'
write(BASE/'preserved/test_canonical_prepared_refusal_128.py',original)
files['tests/test_canonical_prepared_refusal.py']=original
lineage['tests/test_canonical_prepared_refusal.py']=oldref
source=sorted(n for n in files if n.startswith('src/djai/') and n.endswith('.py'))
tests=sorted(n for n in files if n.startswith('tests/') and n.endswith('.py'))
scripts=sorted(n for n in files if n.startswith('scripts/') and n.endswith('.py'))
assert len(source)==142 and len(tests)==139 and len(scripts)==53
for name,b in files.items():
    if name.endswith('.py'):ast.parse(b,filename=name)
    write(BASE/'draft'/name,b)
compat=['tests/test_mix_execution.py','tests/test_mix_automatic_job.py','development/technique-integration-candidate/harness.py']
assert all(files[n]==(OLD/'packet'/n).read_bytes() for n in compat)
oldqueue=(OLD/'packet/tests/test_analysis_obligation_queue.py').read_bytes()
assert len(oldqueue)==22888 and sha(oldqueue)=='b0e1689ef9c4ac99f888153b294c2e88e3765d0e72c626605477f30de4f940be'
assert files['tests/test_analysis_obligation_queue.py']==(FOCUSED/'packet/tests/test_analysis_obligation_queue.py').read_bytes()
record={'schema':'prepared142-full-regression-unsealed-assembly-v1','status':'draft_only_not_dispatchable',
 'focused110_source_proposal':ref(FOCUSED/'SOURCE-PROPOSAL.json'),'earlier128_full_regression_proposal':ref(OLD/'SOURCE-PROPOSAL.json'),
 'counts':{'production_python':142,'permanent_test_python':139,'script_python':53,'draft_files':len(files),'external_original_model_rows':len(external)},
 'draft_files':[{'target':n,'body':ref(BASE/'draft'/n),'original_source':lineage[n]} for n in sorted(files)],
 'external_original_rows':external,'preserved_historical_refusal':ref(BASE/'preserved/test_canonical_prepared_refusal_128.py'),
 'compatibility':{'three_of_four_original_fixture_migrations_byte_exact':compat,'queue_migrated_foundation_sha256':sha(oldqueue),'queue_eight_branch_overlay_exact_to_focused110':True,'old_receipts_not_relabelled':True},
 'required_before_sealing':['Focused110 original outcome qualified.','Genuine current142 refusal oracle successor, old128 test preserved.','Remaining canonical learned-rhythm fixture consistency inspected; no old seven-branch runtime assertions adopted as eight.','All permanent case IDs statically derived and original1635 sequence reconciled; no subset or skip additions.','Source operator/root runtime/CI exact recursive142/139/53 admission independently reviewed.'],
 'unverified':['No test/target import/inference/model acquisition/cloud/canonical operation.','Historical full128 timing269seconds does not establish full142 runtime.','No archive/finalmanifest/operator/proposal sealed and no readiness/merge clearance.']}
body=(json.dumps(record,indent=2,sort_keys=True)+'\n').encode();write(BASE/'DRAFT-ASSEMBLY.json',body)
print(json.dumps({'record':ref(BASE/'DRAFT-ASSEMBLY.json'),'counts':record['counts']}))
