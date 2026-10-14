"""Prepare bounded literal metadata only; no target imports or execution."""
import ast
import hashlib
import json
from pathlib import Path
import uuid
ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
folder = ROOT/'.runtime/technique-parent-state-root-preparation'
folder.mkdir(exist_ok=False)
proposal_path = ROOT/'.runtime/technique-parent-pitch-state-preserving-successor/SOURCE-PROPOSAL.json'
raw = proposal_path.read_bytes()
assert len(raw) == 45193 and hashlib.sha256(raw).hexdigest() == '85b647e9c4c05e4fc8f3ba287ac64c12e551857f7dd31055893b30e748caa776'
proposal = json.loads(raw)
paths = [proposal_path.relative_to(ROOT).as_posix(),
 '.runtime/technique-parent-pitch-state-installation-preparation/install_parent_pitch_state_cloud_once.py',
 proposal['actual_failure_metadata']['path']]
for target in proposal['targets']:
    paths.extend(target[key]['path'] for key in ('body','original'))
rows=[]
for name in sorted(set(paths)):
    path=ROOT/name
    assert path.is_file() and not path.is_symlink()
    body=path.read_bytes()
    assert 0 < len(body) < 16*1024**2
    if name.endswith('.py'): ast.parse(body)
    rows.append({'path':name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()})
freeze={'schema':'parent-state-seven-literal-inputs-transfer-v1','activation':False,
        'owned_files':rows,'external_files':[],'row_count':len(rows)}
freeze_path=folder/'SOURCE-FREEZE.json'
freeze_body=(json.dumps(freeze,sort_keys=True,indent=2)+'\n').encode()
with freeze_path.open('xb') as stream: stream.write(freeze_body)
old=json.loads((ROOT/'.runtime/selector-current247-delegate-admission-successor/COMMAND-MANIFEST.json').read_bytes())
attempt=uuid.uuid4().hex
oldid=old['one_use']['attempt_id']
for key in ('command','guard_command'):
    old[key]=[x.replace(oldid,attempt) for x in old[key]]
for key in ('basetemp','junit'):
    old['one_use'][key]=old['one_use'][key].replace(oldid,attempt)
old['one_use']['attempt_id']=attempt
old['current_origin_reference']=proposal['targets'][1]['body']
old['status']='prospective_fresh_after_root_install_not_executed'
old['prior_failure_qualification']={'path':'.runtime/technique-current247-first-actual/FAILED-QUALIFIED.json',
 'bytes':4616,'sha256':'6867f062ef71d6729f86906c615d86d4b962ac380b0550419261300d937e60bf'}
old['source_findings']=[{'finding':'Parent controlled fixture omitted immutable pitch-source state mirror.',
 'disposition':'Prospective preserving setdefault mirror only; all42 original case functions/assertions remain unchanged.'}]
manifest_path=folder/'COMMAND-MANIFEST.json'
manifest_body=(json.dumps(old,sort_keys=True,indent=2)+'\n').encode()
with manifest_path.open('xb') as stream: stream.write(manifest_body)
print(json.dumps({'freeze_path':freeze_path.relative_to(ROOT).as_posix(),'bytes':len(freeze_body),
 'sha256':hashlib.sha256(freeze_body).hexdigest(),'payloads':len(rows),
 'command_manifest':str(manifest_path),'manifest_bytes':len(manifest_body),
 'manifest_sha256':hashlib.sha256(manifest_body).hexdigest(),'attempt':attempt}))
