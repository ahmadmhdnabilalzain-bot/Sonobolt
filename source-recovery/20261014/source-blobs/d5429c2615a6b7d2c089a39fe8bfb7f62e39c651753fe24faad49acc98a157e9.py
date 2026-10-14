"""Prepare the inactive five-case GREEN stream operator from reviewed RED."""
import ast
import hashlib
import json
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI')
OWN=ROOT/'.runtime/prepared-public-controller-integration-preparation'
BASE=OWN/'operator/dispatch_red_once.py'
old=BASE.read_bytes();assert (len(old),hashlib.sha256(old).hexdigest())==(21876,'ffe983fcd184c0136d397f683b0fc9a013f5aed71867138cf42b976bceecc812')
s=old.decode();plan=json.loads((OWN/'green/COMMAND-MANIFEST.json').read_bytes())
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def replace(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
s=s.replace('connected-controller RED','connected-controller GREEN').replace('connected-prepared-controller-red','connected-prepared-controller-green')
s=s.replace('connected-prepared-red-6b3efb4584e545718a54f1e459381607','connected-prepared-green-bec4d7d8c9f24839bf6cb51b622b0991')
s=s.replace('dispatch_connected_prepared_red_once_6b3efb4584e545718a54f1e459381607','dispatch_connected_prepared_green_once_bec4d7d8c9f24839bf6cb51b622b0991')
s=s.replace('connected-prepared-red-source-6b3efb4584e545718a54f1e459381607','connected-prepared-green-source-bec4d7d8c9f24839bf6cb51b622b0991')
s=s.replace('CONNECTED_PREPARED_RED_METADATA','CONNECTED_PREPARED_GREEN_METADATA')
for prefix,path,previous_size,previous_hash in [
    ('FREEZE',OWN/'green/SOURCE-FREEZE.json',89929,'614c4360852ef3985da4b8d83d7fcccc09d0c97f09dd31ec8fc2a1aa47f2fd3a'),
    ('MANIFEST',OWN/'green/COMMAND-MANIFEST.json',3115,'9b7a8edce681ebb1444bfee54239e1565c82f0e339d6365c247b3fb012174b8c'),
    ('ARCHIVE',OWN/'GREEN-SOURCE-PACKET.zip',413959,'4ac7f7dbccba709e304beede07b2f980ec5acc3c6c5c236e7bbc75297b14adcc')]:
    r=ref(path);replace(prefix+'_BYTES='+str(previous_size),prefix+'_BYTES='+str(r['bytes']));replace(previous_hash,r['sha256'])
replace("len(freeze['candidate_files'])==134","len(freeze['candidate_files'])==135")
replace("len(rows)==135 and len({row['path'] for row in rows})==135","len(rows)==136 and len({row['path'] for row in rows})==136")
replace("len(z.infolist())==135 and len(set(z.namelist()))==135","len(z.infolist())==136 and len(set(z.namelist()))==136")
replace("plan['expected_count']==1","plan['expected_count']==5")
replace("    assert plan['expected_cases']==[{'classname':'tests.test_connected_prepared_controller',\n        'name':'test_connected_controller_returns_original_prepared_test_result'}]",'    assert plan[\'expected_cases\']=='+repr(plan['expected_cases']))
replace("str(HERE/'tests/test_connected_prepared_controller.py'),\n        '--import-mode=importlib'","str(HERE/'tests/test_connected_prepared_controller.py'),str(HERE/'tests/test_private_test_status_contract.py'),\n        '--import-mode=importlib'")
assert s.count("'candidate_rows':134")==2;s=s.replace("'candidate_rows':134","'candidate_rows':135")
new=s.encode();ast.parse(new)
functions=lambda b:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}
before=functions(old);after=functions(new);helpers=sorted(k for k in before if k!='main')
assert len(helpers)==10 and all(before[k]==after[k] for k in helpers)
out=OWN/'operator/dispatch_green_once.py'
with out.open('xb') as f:f.write(new)
operator=ref(out)
proposal={'schema':'connected-prepared-controller-green-stream-operator-proposal-v1','status':'source_only_peer_required',
    'operator_reference':operator,'original_RED_operator_reference':ref(BASE),'source_packet_reference':ref(OWN/'GREEN-SOURCE-PACKET.zip'),
    'source_freeze_reference':ref(OWN/'green/SOURCE-FREEZE.json'),'command_manifest_reference':ref(OWN/'green/COMMAND-MANIFEST.json'),
    'root_command':['/workspaces/djai-engine/.venv/bin/python','-B','/tmp/dispatch_connected_prepared_green_once_bec4d7d8c9f24839bf6cb51b622b0991.py','--no-jobs-asserted','--archive','/tmp/connected-prepared-green-source-bec4d7d8c9f24839bf6cb51b622b0991.zip','--operator-bytes',str(operator['bytes']),'--operator-sha256',operator['sha256']],
    'cwd':'/workspaces/djai-engine','unchanged_original_helper_ASTs':helpers,'original_limits':plan['limits'],'CPU_threads':2,
    'expected_cases':plan['expected_cases'],'maximum_actual_GREEN_renders':1,'canonical_activation':False,'natural_acceptance':False,
    'source_rows':449,'private_production_count':129,'canonical_production_count':116,'canonical_test_count':126,
    'source_packet_members':136,'metadata_caps':{'leaves':32,'leaf_bytes':4194304,'total_bytes':16777216},
    'counts_not_inferred':True,'qualification_claimed':False,'invoked':False}
p=OWN/'operator/GREEN-OPERATOR-PROPOSAL.json'
with p.open('xb') as f:f.write((json.dumps(proposal,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps({'operator':operator,'proposal':ref(p)},indent=2))
