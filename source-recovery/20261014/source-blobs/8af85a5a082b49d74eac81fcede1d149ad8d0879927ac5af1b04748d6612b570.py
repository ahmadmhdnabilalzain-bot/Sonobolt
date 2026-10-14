"""Tiny inactive-source footer successor; preserve original source and metadata."""
import ast
import hashlib
import json
from pathlib import Path

ROOT=Path('C:/Users/Opera/Projects/DJAI')
PREP=ROOT/'.runtime/jamalt-discovery-root-transfer-preparation'
SAVED=PREP/'footer-original'
SAVED.mkdir(exist_ok=False)

def encode(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def row(name,body):return {'path':name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def ref(path):return row(path.relative_to(ROOT).as_posix(),path.read_bytes())
def functions(body):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(body).body if isinstance(n,ast.FunctionDef)}
def write(path,body):
    with path.open('wb') as stream:stream.write(body)

for name in ('unpack_once.py','COMMANDS.json','SOURCE-PROPOSAL.json','STATIC-CHECK.json'):
    with (SAVED/name).open('xb') as stream:stream.write((PREP/name).read_bytes())
original=(PREP/'unpack_once.py').read_bytes()
assert (len(original),hashlib.sha256(original).hexdigest())==(9629,'ce3a5cd59662ccb9e6fbe8ce6cbebd95ee2d42ad96e2c0024fd13d4035fe26ed')
body=original.decode()
hold="rehold()\nassert parents(INTAKE)==intake_ancestry\nassert sorted(p.relative_to(FAMILY).as_posix() for p in FAMILY.rglob('*'))==expected_members\n"
marker="write_new(INTAKE/'UNPACKED.json',receipt_body)\n"
assert body.count(marker)==1
body=body.replace(marker,marker+hold)+hold
ast.parse(body);compile(body,'unpack_once.py','exec')
assert functions(original)==functions(body)
write(PREP/'unpack_once.py',body.encode())
p=json.loads((PREP/'SOURCE-PROPOSAL.json').read_bytes())
c=json.loads((PREP/'COMMANDS.json').read_bytes())
unpacker=row(p['unpacker_reference']['path'],body.encode())
p['unpacker_reference']=unpacker
for value in (p['metadata_only_intake_argv'],c['metadata_only_intake_argv']):
    value[-3]=str(unpacker['bytes']);value[-1]=unpacker['sha256']
write(PREP/'COMMANDS.json',encode(c))
commands=row(p['command_reference']['path'],(PREP/'COMMANDS.json').read_bytes())
p['command_reference']=commands
for transfer in p['transfer_allowlist']:
    if transfer['destination']['path']==unpacker['path']:transfer['destination']=unpacker
    if transfer['destination']['path']==commands['path']:transfer['destination']=commands
p['footer_successor']={'scope':'Only terminal all-ledger rehold, intake ancestry and exact family membership after receipt write and again after printed footer.',
    'original_source_reference':ref(SAVED/'unpack_once.py'),
    'original_proposal_reference':ref(SAVED/'SOURCE-PROPOSAL.json'),
    'original_commands_reference':ref(SAVED/'COMMANDS.json'),
    'all_existing_helper_ASTs_unchanged':True,'no_payload_behavior_or_cap_changes':True}
write(PREP/'SOURCE-PROPOSAL.json',encode(p))
for transfer in p['transfer_allowlist']:
    source=ROOT/transfer['local'];raw=source.read_bytes()
    assert row(transfer['destination']['path'],raw)==transfer['destination']
template=(PREP/'unpack_once.template.py').read_text()
assert body==template.replace('MANIFEST_BYTES=0','MANIFEST_BYTES=12606').replace("MANIFEST_SHA='UNSEALED'","MANIFEST_SHA='ed94d3e2eb46a28583bc69fc69c174f94239de80d29fb81e0c9ee5a8582b87e0'")
check=json.loads((SAVED/'STATIC-CHECK.json').read_bytes())
check['proposal_reference']=ref(PREP/'SOURCE-PROPOSAL.json')
check['original_static_check_reference']=ref(SAVED/'STATIC-CHECK.json')
check['footer_successor_checks']={'existing_helper_ASTs_equal':True,'after_receipt_full_ledger_ancestry_membership':True,
    'after_printed_footer_full_ledger_ancestry_membership':True,'all_six_actual_transport_buffers_rechecked':True}
write(PREP/'STATIC-CHECK.json',encode(check))
print(json.dumps({'proposal':ref(PREP/'SOURCE-PROPOSAL.json'),'unpacker':unpacker,'commands':commands,'static':ref(PREP/'STATIC-CHECK.json')}))
