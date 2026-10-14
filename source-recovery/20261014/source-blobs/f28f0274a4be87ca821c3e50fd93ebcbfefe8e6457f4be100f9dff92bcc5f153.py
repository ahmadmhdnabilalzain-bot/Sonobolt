"""Two-admission GREEN successor after independently qualified original RED."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parents[2]
OWN=Path(__file__).resolve().parent
RED=OWN/'packet'
GREEN=OWN/'green'
ATTEMPT='3c2b63ca58b24482a6c8a3e5074c964a'
REMOTE='/tmp/djai-prepared-whole-bars-green-'+ATTEMPT
QPATH=ROOT/'.runtime/prepared-whole-bars-red-actual-independent/RED-QUALIFIED.json'
qraw=QPATH.read_bytes()
assert (len(qraw),hashlib.sha256(qraw).hexdigest())==(5292,'5a08ab531592523b5813f4debca6f1a678ce68f5382ec555640fa7cb327b648b')

def ref(path):
    raw=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def encode(value):return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(raw)
    assert path.read_bytes()==raw

original=(RED/'SOURCE-FREEZE.json').read_bytes();freeze=json.loads(original)
assert freeze['row_count']==357 and len(freeze['owned_files'])==43 and len(freeze['external_files'])==314
held={}
for row in freeze['owned_files']+freeze['external_files']:
    path=ROOT/row['path'];raw=path.read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
    held[path]=raw
GREEN.mkdir(exist_ok=False)
for row in freeze['owned_files']:write(GREEN/row['candidate_path'],held[ROOT/row['path']])
clock=GREEN/'proposed/src/djai/prepared_set/set_clock.py';before=clock.read_bytes();s=before.decode()
assert s.count('mix_bars not in (4,8)')==2
s=s.replace('mix_bars not in (4,8)','not 4<=mix_bars<=8')
assert s.count('Prepared8/mixing4or8 bar policy differs.')==1
s=s.replace('Prepared8/mixing4or8 bar policy differs.','Prepared8/mixing4through8 bar policy differs.')
assert s.count('Mix requires four or eight original full bars.')==1
s=s.replace('Mix requires four or eight original full bars.','Mix requires four through eight original full bars.')
after=s.encode();ast.parse(after);clock.write_bytes(after)
reverse=s.replace('not 4<=mix_bars<=8','mix_bars not in (4,8)').replace(
    'Prepared8/mixing4through8 bar policy differs.','Prepared8/mixing4or8 bar policy differs.').replace(
    'Mix requires four through eight original full bars.','Mix requires four or eight original full bars.')
assert reverse.encode()==before
funcs=lambda b:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}
a,b=funcs(before),funcs(after)
assert sorted(k for k in a if a[k]!=b[k])==['build_set_clock','overlap_window']
command=json.loads((RED/'COMMAND-MANIFEST.json').read_bytes());old_attempt=command['attempt'];old_root=command['candidate_metadata_root']
command=json.loads(json.dumps(command).replace(old_root,REMOTE).replace(old_attempt,ATTEMPT))
command.update(schema='prepared-whole-bar-range-green-command-v1',status='inactive_GREEN_source_requires_peer_and_parent_invocation',
    positive_renders=3,render_scope='At most one75-second genuine finalmix render for each of5/6/7 whole-bar cases; full8-bar prepared assets remain required.',
    expected_green={'passed':3,'failed':0,'errors':0,'skipped':0,'actual_result_status':'complete_TEST_set',
        'all_original_downstream_pcm_oracles_required':True})
command.pop('expected_red')
(GREEN/'COMMAND-MANIFEST.json').write_bytes(encode(command))
owned=[];changed=[]
for row in freeze['owned_files']:
    path=GREEN/row['candidate_path'];raw=path.read_bytes()
    if raw!=held[ROOT/row['path']]:changed.append(row['candidate_path'])
    if path.suffix=='.py':ast.parse(raw)
    owned.append({**ref(path),'candidate_path':row['candidate_path']})
assert changed==['COMMAND-MANIFEST.json','proposed/src/djai/prepared_set/set_clock.py']
freeze=deepcopy(freeze);freeze.update(schema='prepared-whole-bar-range-green-source-freeze-v1',
    owned_files=owned,source_only_checks={'all41_other_owned_bodies_exact':True,'original_three_case_test_bytes_exact':True,
        'all314_external_bodies_exact':True,'changed_functions':['overlap_window','build_set_clock'],
        'only_two_typed_range_admissions_and_their_messages':True,'target_imports_or_numerical_execution':False},
    original_RED_freeze_reference=ref(RED/'SOURCE-FREEZE.json'))
for row in freeze['prospective_production_files']:
    if row['path']=='src/djai/prepared_set/set_clock.py':
        row.update(bytes=len(after),sha256=hashlib.sha256(after).hexdigest())
write(GREEN/'SOURCE-FREEZE.json',encode(freeze))
for path,raw in held.items():assert path.read_bytes()==raw
assert (RED/'SOURCE-FREEZE.json').read_bytes()==original and QPATH.read_bytes()==qraw
archive=OWN/'GREEN-SOURCE44.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for path in sorted(GREEN.rglob('*')):
        if path.is_file():z.writestr(path.relative_to(GREEN).as_posix(),path.read_bytes())
with zipfile.ZipFile(archive) as z:
    assert len(z.infolist())==44 and z.testzip() is None
    assert all(z.read(path.relative_to(GREEN).as_posix())==path.read_bytes() for path in GREEN.rglob('*') if path.is_file())
proposal={'schema':'prepared-whole-bar-range-green-source-proposal-v1','status':'source_only_inactive_peer_required',
    'qualified_RED_reference':ref(QPATH),'original_RED_source_proposal':ref(OWN/'SOURCE-PROPOSAL.json'),
    'source_packet_reference':ref(archive),'source_freeze_reference':ref(GREEN/'SOURCE-FREEZE.json'),
    'command_manifest_reference':ref(GREEN/'COMMAND-MANIFEST.json'),'changed_source_reference':ref(clock),
    'unchanged_test_reference':ref(GREEN/'tests/test_whole_bar_range.py'),
    'change':'Exactly two integer range admissions accept4through8 and their two messages. Exact-int rejectsbool/noninteger; prepared original remains8bars.',
    'scope_preserved':'All41 other owned bodies including3test cases/original public7 oracles are byte exact;314external rows rechecked. No clock allocation, tempo, pitch, vocal, tail, PCM or controller change.',
    'source_rows':357,'source_packet_members':44,'current_production':116,'current_permanent_tests':126,
    'limits':command['limits'],'CPU_threads':2,'maximum_create_mix_calls':3,'maximum_final75_second_renders':3,
    'expected_cases':command['expected_cases'],'expected_outcome':command['expected_green'],
    'root_child_command':command['guard_argv'],'cwd':'/workspaces/djai-engine',
    'invoked':False,'canonical_activation':False,'natural_or_product_acceptance':False}
write(OWN/'GREEN-SOURCE-PROPOSAL.json',encode(proposal))
print(json.dumps({'proposal':ref(OWN/'GREEN-SOURCE-PROPOSAL.json'),'archive':ref(archive),
    'freeze':proposal['source_freeze_reference'],'command':proposal['command_manifest_reference'],
    'clock':ref(clock),'test':proposal['unchanged_test_reference']},indent=2))
