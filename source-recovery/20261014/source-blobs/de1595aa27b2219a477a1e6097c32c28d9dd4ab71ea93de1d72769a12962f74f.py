"""Preserve unexecuted intake and correct only its fixed fresh row count."""
from pathlib import Path
import ast
import hashlib
import json

ROOT=Path('C:/Users/Opera/Projects/DJAI')
P=ROOT/'.runtime/jamalt-discovery-root-transfer-preparation/fresh-prerequisites'
BACK=P/'frozen-unexecuted-v1'
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(d):return (json.dumps(d,sort_keys=True,indent=2)+'\n').encode()
def ref(path,b):return dict(path=path,bytes=len(b),sha256=sha(b))
def funcs(b):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}
names=['unpack_once.py','COMMANDS.json','SOURCE-PROPOSAL.json','CWD-WRAPPER.json']
original={n:(P/n).read_bytes() for n in names}
assert (len(original['unpack_once.py']),sha(original['unpack_once.py']))==(9913,'875f934bbf71f10f3937a8a5b018563b41cf2fb60b64a7156da4ca012c56eaa2')
before=original['unpack_once.py'];assert before.count(b"association['source_freeze_rows']==590")==1
after=before.replace(b"association['source_freeze_rows']==590",b"association['source_freeze_rows']==594")
assert funcs(before)==funcs(after);compile(after,'unpack_once.py','exec')
BACK.mkdir(exist_ok=False)
for n,b in original.items():
    with (BACK/n).open('xb') as f:f.write(b)
proposal=json.loads(original['SOURCE-PROPOSAL.json'])
oldref=proposal['unpacker_reference'];newref=ref(oldref['path'],after)
commands=json.loads(original['COMMANDS.json'])
assert commands['metadata_only_intake_argv'][-1]==oldref['sha256']
commands['metadata_only_intake_argv'][-1]=newref['sha256']
commandbody=enc(commands);commandref=ref(proposal['command_reference']['path'],commandbody)
proposal.update(unpacker_reference=newref,command_reference=commandref,metadata_only_intake_argv=commands['metadata_only_intake_argv'])
for t in proposal['transfer_allowlist']:
    if t['destination']['path']==oldref['path']:t['destination']=newref
    if t['destination']['path']==commandref['path']:t['destination']=commandref
proposal['fixed_row_count_successor']=dict(literal_before=590,literal_after=594,all_helper_ASTs_unchanged=True,predecessor_source=ref((BACK/'unpack_once.py').relative_to(ROOT).as_posix(),before),predecessor_proposal=ref((BACK/'SOURCE-PROPOSAL.json').relative_to(ROOT).as_posix(),original['SOURCE-PROPOSAL.json']))
cwd=json.loads(original['CWD-WRAPPER.json']);assert cwd['argv'][-1]==oldref['sha256'];cwd['argv'][-1]=newref['sha256']
updates={'unpack_once.py':after,'COMMANDS.json':commandbody,'SOURCE-PROPOSAL.json':enc(proposal),'CWD-WRAPPER.json':enc(cwd)}
for n,b in updates.items():
    assert (P/n).read_bytes()==original[n]
    (P/n).write_bytes(b)
for n,b in updates.items():assert (P/n).read_bytes()==b;print(json.dumps(ref((P/n).relative_to(ROOT).as_posix(),b)))
