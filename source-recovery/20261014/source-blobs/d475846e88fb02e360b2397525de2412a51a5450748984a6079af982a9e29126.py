"""Narrow GREEN derivative of the qualified original whole-bar RED operator."""
import ast
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OWN=Path(__file__).resolve().parent
BASE=OWN/'dispatch_red_once.py'
raw=BASE.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(21816,'0bd823ffa4f86b660e38fe7d3232b77b56621669fdefc79036f7933d127a3196')
s=raw.decode();plan=json.loads((OWN/'green/COMMAND-MANIFEST.json').read_bytes())
def ref(path):
    b=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def replace(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
s=s.replace('whole-bar5/6/7 RED controls','whole-bar5/6/7 GREEN controls')
s=s.replace('ef792f027e1b4d49aa0b3ce572f9a685','3c2b63ca58b24482a6c8a3e5074c964a')
s=s.replace('prepared-whole-bars-red-','prepared-whole-bars-green-')
s=s.replace('dispatch_prepared_whole_bars_red_once_','dispatch_prepared_whole_bars_green_once_')
s=s.replace('prepared-whole-bar-range-red-','prepared-whole-bar-range-green-')
s=s.replace('PREPARED_WHOLE_BARS_RED_METADATA','PREPARED_WHOLE_BARS_GREEN_METADATA')
for prefix,path,old_size,old_sha in (
    ('FREEZE',OWN/'green/SOURCE-FREEZE.json',103399,'a1f48b589e5ee78a4e91d0642da3776d2638e1d226a17e3aada7426954246b9d'),
    ('MANIFEST',OWN/'green/COMMAND-MANIFEST.json',3665,'9fe75db14e5658d6b84adf68c0cc160e3cc6b356a24a5f9c648c11d2109afec1'),
    ('ARCHIVE',OWN/'GREEN-SOURCE44.zip',199974,'216eebaa221cc7a02377b323f6c5dedd40af9e495be3878995e46381802dc7b4')):
    r=ref(path);replace(prefix+'_BYTES='+str(old_size),prefix+'_BYTES='+str(r['bytes']));replace(old_sha,r['sha256'])
replace("plan['positive_renders']==0","plan['positive_renders']==3")
lines=s.splitlines(keepends=True)
idx=[i for i,line in enumerate(lines) if "assert plan['expected_red']==" in line]
assert len(idx)==1
lines[idx[0]]="    assert plan['expected_green']=="+repr(plan['expected_green'])+'\n'
s=''.join(lines)
new=s.encode();ast.parse(new)
func=lambda b:{n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}
a,b=func(raw),func(new);helpers=sorted(k for k in a if k!='main')
assert len(helpers)==10 and all(a[k]==b[k] for k in helpers)
out=OWN/'dispatch_green_once.py'
with out.open('xb') as f:f.write(new)
operator=ref(out)
proposal={'schema':'prepared-whole-bars-green-stream-operator-proposal-v1','status':'source_only_inactive_peer_required',
    'operator_reference':operator,'original_RED_operator_reference':ref(BASE),
    'qualified_RED_reference':ref(ROOT/'.runtime/prepared-whole-bars-red-actual-independent/RED-QUALIFIED.json'),
    'source_packet_reference':ref(OWN/'GREEN-SOURCE44.zip'),'source_freeze_reference':ref(OWN/'green/SOURCE-FREEZE.json'),
    'command_manifest_reference':ref(OWN/'green/COMMAND-MANIFEST.json'),
    'root_command':['/workspaces/djai-engine/.venv/bin/python','-B',
        '/tmp/dispatch_prepared_whole_bars_green_once_3c2b63ca58b24482a6c8a3e5074c964a.py','--no-jobs-asserted',
        '--archive','/tmp/prepared-whole-bars-green-source-3c2b63ca58b24482a6c8a3e5074c964a.zip',
        '--operator-bytes',str(operator['bytes']),'--operator-sha256',operator['sha256']],
    'cwd':'/workspaces/djai-engine','unchanged_original_helper_ASTs':helpers,'original_limits':plan['limits'],
    'CPU_threads':2,'source_rows':357,'source_packet_members':44,'expected_cases':plan['expected_cases'],
    'expected_green':plan['expected_green'],'maximum_create_mix_calls':3,'maximum_final75_second_renders':3,
    'metadata_caps':{'leaves':32,'leaf_bytes':4194304,'total_bytes':16777216,'bass_records':6,
        'case_observation_envelopes':3,'case_results':3,'case_requests':3,'reached_pcm_checks':3},
    'stream_markers':['PREPARED_WHOLE_BARS_GREEN_METADATA_BEGIN','PREPARED_WHOLE_BARS_GREEN_METADATA_END'],
    'scope':'Original three complete test bodies and metadata collector retained; literal guard outcomes/counts remain separate from intendedGREEN.',
    'counts_not_inferred':True,'qualification_claimed':False,'invoked':False,'canonical_activation':False,'natural_acceptance':False}
p=OWN/'GREEN-OPERATOR-PROPOSAL.json'
with p.open('xb') as f:f.write((json.dumps(proposal,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps({'operator':operator,'proposal':ref(p)},indent=2))
