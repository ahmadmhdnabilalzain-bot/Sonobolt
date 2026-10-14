"""Source-only fixed union of the two reviewed metadata stream operators."""
import ast, hashlib, json, pathlib
ROOT=pathlib.Path('C:/Users/Opera/Projects/DJAI');OWN=pathlib.Path(__file__).resolve().parent
ORIGINAL=ROOT/'.runtime/prepared-public-controller-integration-preparation/operator/dispatch_green_once.py'
RANGE=ROOT/'.runtime/prepared-whole-bar-range-preparation/dispatch_green_once.py'
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def put(p,b):
    with p.open('xb') as f:f.write(b)
def encode(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
proposal=json.loads((OWN/'SOURCE-PROPOSAL.json').read_bytes());plan=json.loads((OWN/'packet/COMMAND-MANIFEST.json').read_bytes())
attempt=proposal['attempt'];remote=proposal['candidate_root']
selfpath='/tmp/dispatch_connected_range_eight_once_'+attempt+'.py'
archive='/tmp/connected-range-eight-source-'+attempt+'.zip'
original=ORIGINAL.read_text();s=original;deltas=[]
def replace(old,new,count=1):
    global s
    assert s.count(old)==count,(old,s.count(old),count)
    s=s.replace(old,new);deltas.append({'old':old,'new':new,'count':count})
replace('"""One private connected-controller GREEN, genuine worker; metadata-only stream."""','"""One private integrated eight-control run, genuine worker and full-bar renders."""')
replace('/tmp/djai-connected-prepared-green-bec4d7d8c9f24839bf6cb51b622b0991',remote)
replace('/tmp/dispatch_connected_prepared_green_once_bec4d7d8c9f24839bf6cb51b622b0991.py',selfpath)
replace('/tmp/connected-prepared-green-source-bec4d7d8c9f24839bf6cb51b622b0991.zip',archive)
for label,oldbytes,oldsha,p in [('FREEZE',90576,'4adf69b2d0eedc2f554834240b4a2cf97081a63ab37bcde96c7ecfe2d1dfc572',OWN/'packet/SOURCE-FREEZE.json'),('MANIFEST',4078,'e23b9d21a6081eb332569201bd8ed3c8d1e9af0a8029168d34ec27c744ff99d4',OWN/'packet/COMMAND-MANIFEST.json'),('ARCHIVE',418290,'ad8dc23af229ae771a7272a59d7ab30245f625889fa9fa967dc47a5a52926f36',OWN/'SOURCE138.zip')]:
    r=ref(p);replace(label+'_BYTES='+str(oldbytes),label+'_BYTES='+str(r['bytes']));replace(label+"_SHA='"+oldsha+"'",label+"_SHA='"+r['sha256']+"'")
replace('connected-prepared-controller-green','prepared-connected-range-eight',5)
replace("len(freeze['candidate_files'])==135","len(freeze['candidate_files'])==137")
replace("assert len(rows)==136 and len({row['path'] for row in rows})==136","assert len(rows)==138 and len({row['path'] for row in rows})==138")
replace("assert len(z.infolist())==136 and len(set(z.namelist()))==136","assert len(z.infolist())==138 and len(set(z.namelist()))==138")
replace("plan['expected_count']==5","plan['expected_count']==8")
replace("assert plan['maximum_renders_this_color']==1 and plan['maximum_renders_RED_and_GREEN_combined']==2","assert plan['maximum_final_renders']==4")
line=next(x for x in s.splitlines() if x.strip().startswith("assert plan['expected_cases']=="))
replace(line,"    assert plan['expected_cases']=="+repr(plan['expected_cases']))
replace("'candidate_rows':135","'candidate_rows':137",2)
replace("str(HERE/'tests/test_private_test_status_contract.py'),\n        '--import-mode=importlib'","str(HERE/'tests/test_private_test_status_contract.py'),str(HERE/'tests/test_whole_bar_range.py'),\n        '--import-mode=importlib'")
replace('len(metadata)<32','len(metadata)<47')
anchor="        assert len(freeze['candidate_production_members'])==129\n"
equivalence="""        # Both unchanged test epoch interfaces describe one identical source set.
        assert freeze['row_count']==451
        assert freeze['external_files']==freeze['canonical_external_files']
        assert freeze['production_members']==freeze['canonical_production_members']
        assert freeze['permanent_test_members']==freeze['canonical_permanent_test_members']
        assert len(freeze['owned_files'])==137
        assert [{'path':r['candidate_path'],'bytes':r['bytes'],'sha256':r['sha256']} for r in freeze['owned_files']]==freeze['candidate_files']
"""
replace(anchor,anchor+equivalence)
range_source=RANGE.read_text();first=range_source.index("    basetemp=Path(next(arg.split('=',1)[1] for arg in child if arg.startswith('--basetemp=')))")
last=range_source.index("    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):",first)
range_collector=range_source[first:last]
anchor="    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):\n"
replace(anchor,range_collector+anchor)
replace("    metadata['COLLECTION.json']=encode(collection)\n    assert sum(map(len,metadata.values()))<=16*1024**2","    metadata['COLLECTION.json']=encode(collection)\n    assert len(metadata)<=48 and sum(map(len,metadata.values()))<=16*1024**2")
replace('CONNECTED_PREPARED_GREEN_METADATA','CONNECTED_RANGE_EIGHT_METADATA',2)
def helpers(body):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(body).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert helpers(s)==helpers(original) and len(helpers(s))==10
reverse=s
for delta in reversed(deltas):
    assert reverse.count(delta['new'])==delta['count'],delta['new'];reverse=reverse.replace(delta['new'],delta['old'])
assert reverse==original
put(OWN/'dispatch_once.py',s.encode())
put(OWN/'OPERATOR-DELTA.json',encode({'predecessor':ref(ORIGINAL),'range_collector_source':ref(RANGE),'reverse_exact':True,'ten_helper_ASTs_exact':True,'changes':deltas}))
operator=ref(OWN/'dispatch_once.py')
out={'schema':'prepared-connected-range-eight-operator-proposal-v1','status':'source_only_peer_required_root_sole_executor','operator_reference':operator,
    'source_proposal_reference':ref(OWN/'SOURCE-PROPOSAL.json'),'source_packet_reference':ref(OWN/'SOURCE138.zip'),
    'source_freeze_reference':ref(OWN/'packet/SOURCE-FREEZE.json'),'command_manifest_reference':ref(OWN/'packet/COMMAND-MANIFEST.json'),
    'operator_delta_reference':ref(OWN/'OPERATOR-DELTA.json'),'predecessor_reference':ref(ORIGINAL),'range_collector_reference':ref(RANGE),
    'all10_helper_ASTs_unchanged':True,'existing_range_collector_body_exact':True,'current_source_rows':451,'zip_members':138,'expected_controls':8,
    'candidate_production_members':129,'canonical_production_members':116,'canonical_permanent_test_members':126,'canonical_script_members':53,
    'limits':plan['limits'],'CPU_threads':2,'maximum_final_renders':4,'duration_each_seconds':75,
    'metadata_bounds':{'members':48,'leaf_bytes':4194304,'total_bytes':16777216,'scope':'Exact original connected metadata and exact original three-case range observations only; no media or model bodies.'},
    'transport':{'operator_remote':selfpath,'archive_remote':archive,'cwd':'/workspaces/djai-engine','frame':'CONNECTED_RANGE_EIGHT_METADATA_BEGIN/END bytes sha256'},
    'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-B',selfpath,'--no-jobs-asserted','--archive',archive,'--operator-bytes',str(operator['bytes']),'--operator-sha256',operator['sha256']],
    'scope':'Private TEST controls only; completed source preparation is not actual integrated PASS, natural acceptance or production activation.',
    'numeric_cloud_target_imports_by_author':False}
put(OWN/'OPERATOR-PROPOSAL.json',encode(out))
print(json.dumps({'operator':operator,'proposal':ref(OWN/'OPERATOR-PROPOSAL.json'),'delta':ref(OWN/'OPERATOR-DELTA.json')}))
