"""Create a read-only inventory source packet; do not invoke it."""
import ast
import hashlib
import json
from pathlib import Path

ROOT=Path('C:/Users/Opera/Projects/DJAI')
PREP=ROOT/'.runtime/jamalt-discovery-prerequisite-recovery'
INTAKE='/tmp/djai-jamalt-prerequisite-inventory-0898ccfd55a94f13a12f401bbfcf683c'

def row(path,body):return {'path':path,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def ref(path):return row(path.relative_to(ROOT).as_posix(),path.read_bytes())
def put(name,body):
    with (PREP/name).open('xb') as stream:stream.write(body)
    return row(INTAKE+'/'+name,body)

freeze=(ROOT/'.runtime/jamalt-discovery-successor-launch-preparation/sealed-family/SOURCE-FREEZE.json').read_bytes()
assert (len(freeze),hashlib.sha256(freeze).hexdigest())==(129374,'7a795dbc0fdc1467a7527a451737bee7fea50af9d6f8a140343238f4ba933ac8')
fref=put('SOURCE-FREEZE.json',freeze)
source=(PREP/'inventory.template.py').read_bytes()
ast.parse(source);compile(source,'inventory.py','exec')
iref=put('inventory.py',source)
command=['/workspaces/djai-engine/.venv/bin/python','-I','-B',iref['path'],'--operator-bytes',str(iref['bytes']),'--operator-sha256',iref['sha256']]
proposal={'schema':'jamalt-discovery-prerequisite-inventory-source-proposal-v1',
    'status':'source_only_root_transfer_and_readonly_invocation_required',
    'fixed_intake_root':INTAKE,'working_directory':'/workspaces/djai-engine','argv':command,
    'transfer_allowlist':[{'local':(PREP/Path(r['path']).name).relative_to(ROOT).as_posix(),'destination':r} for r in (fref,iref)],
    'inventory_rows':590,'canonical_epoch_rows':242,'extra_launch_observations':3,
    'local_root_stdout_destination':'.runtime/JAMALT-DISCOVERY-PREREQUISITE-INVENTORY.json',
    'local_root_stderr_destination':'.runtime/JAMALT-DISCOVERY-PREREQUISITE-INVENTORY-stderr.txt',
    'read_bound_per_file':16*1024*1024,'hash_chunk_bytes':1024*1024,
    'no_failfast_for_missing_prerequisite_rows':True,'all_missing_mismatched_unreadable_rows_reported':True,
    'canonical242_bytes_and_ownership_read_twice':True,'no_payload_imports':True,
    'no_writes_by_inventory':True,'no_cloud_calls_in_preparation':True,
    'no_numerical_execution':True,'no_missing_original_reconstruction':True,
    'source_activation':False,'qualification_earned':False}
path=PREP/'SOURCE-PROPOSAL.json'
with path.open('xb') as stream:stream.write((json.dumps(proposal,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(path)))
print(json.dumps(iref))
