"""Finite source-only derivative of the reviewed natural stream dispatcher."""
import ast,hashlib,json,pathlib,zipfile
ROOT=pathlib.Path('C:/Users/Opera/Projects/DJAI');OWN=pathlib.Path(__file__).resolve().parent
OLD=ROOT/'.runtime/natural-entry-provider-preparation/stream-preparation'
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return (json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def put(p,b):
 with p.open('xb') as f:f.write(b)
proposal=json.loads((OWN/'SOURCE-PROPOSAL.json').read_bytes());plan=json.loads((OWN/'payload/COMMAND-MANIFEST.json').read_bytes())
attempt=plan['attempt'];remote=plan['candidate_metadata_root']
selfpath='/tmp/dispatch_natural_saved_entry_once_'+attempt+'.py';archive='/tmp/natural-saved-entry-source-'+attempt+'.zip'
original=(OLD/'dispatch_once.py').read_text();s=original;changes=[]
def replace(a,b,count=1):
 global s
 assert s.count(a)==count,(a,s.count(a),count)
 s=s.replace(a,b);changes.append({'old':a,'new':b,'count':count})
replace('"""Root-only eight software controls then four natural diagnostic workers; no activation."""','"""Root-only four software controls then two saved-entry preparations; no inference or render."""')
replace('/tmp/djai-natural-entry-diagnostic-72ab8e077f6d4928a26783a0658a1e49',remote)
replace('/tmp/dispatch_natural_entry_diagnostic_once_72ab8e077f6d4928a26783a0658a1e49.py',selfpath)
replace("assert args.archive.is_absolute() and args.archive.parent==Path('/tmp')","assert args.archive==Path("+repr(archive)+")")
for label,a,b in [('FREEZE',OLD/'payload/SOURCE-FREEZE.json',OWN/'payload/SOURCE-FREEZE.json'),('MANIFEST',OLD/'payload/COMMAND-MANIFEST.json',OWN/'payload/COMMAND-MANIFEST.json'),('ARCHIVE',OLD/'SOURCE13.zip',OWN/'SOURCE13.zip')]:
 x=ref(a);y=ref(b);replace(label+'_BYTES='+str(x['bytes']),label+'_BYTES='+str(y['bytes']));replace(label+"_SHA='"+x['sha256']+"'",label+"_SHA='"+y['sha256']+"'")
replace('natural-entry-branch-diagnostic','natural-saved-entry-diagnostic',2)
replace('natural-entry-diagnostic-dispatch','natural-saved-entry-dispatch')
replace('natural-entry-diagnostic-terminal','natural-saved-entry-terminal')
replace('natural-entry-original-metadata-stream','natural-saved-entry-original-metadata-stream')
replace("plan['expected_software_count']==8","plan['expected_software_count']==4")
replace("plan['attempt']=='72ab8e077f6d4928a26783a0658a1e49'","plan['attempt']=="+repr(attempt))
replace("==(4,2,2,0,0)","==(0,0,0,0,0) and plan['maximum_prepared_assets']==2")
first=s.index("    names=['test_p1_");last=s.index("    for row in freeze['external_files']:",first)
oldnames=s[first:last]
replace(oldnames,"    assert plan['expected_cases']=="+repr(plan['expected_cases'])+'\n')
first=s.index("    fixed=[(HERE/'proof-controls.xml'");last=s.index("    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):",first)
oldcollection=s[first:last]
newcollection="""    fixed=[(HERE/'proof-controls.xml','proof-controls.xml'),(HERE/'DIAGNOSTIC-RESULT.json','DIAGNOSTIC-RESULT.json'),
           (HERE/'entries/prepared-natural-diagnostic.json','entries/prepared-natural-diagnostic.json')]
    if os.path.lexists(HERE/'entries'):graph_dirs[HERE/'entries']=parents(HERE/'entries')
    for path,name in fixed:
        if os.path.lexists(path):retain_metadata(path,name)
        else:omissions.append({'path':str(path),'reason':'original_saved_entry_diagnostic_did_not_publish_leaf'})
    if 'DIAGNOSTIC-RESULT.json' in metadata:
        value=json.loads(metadata['DIAGNOSTIC-RESULT.json'])
        assert value['schema']=='natural-saved-entry-diagnostic-runner-v1' and value['deadline_monotonic']==value['started_monotonic']+600
        assert value['analysis_deadline_monotonic']==value['started_monotonic']+510
        assert value['natural_acceptance'] is False and value['production_activation'] is False and value['render_performed'] is False
        assert value['new_model_calls']==value['new_separation_calls']==0 and value['entry_eligible'] is False
        if value['status']=='complete_saved_entry_diagnostic_only':
            assert value['software_controls']=={'passed':4,'failed':0,'errors':0,'skipped':0} and value['source_entries_considered']==2
            assert type(value['prepared_assets']) is int and 0<=value['prepared_assets']<=2 and value['automatic_candidate_selected'] is None
            prepared=metadata['entries/prepared-natural-diagnostic.json'];row=value['preparation_reference']
            assert (row['path'],row['bytes'],row['sha256'])==(str(HERE/'entries/prepared-natural-diagnostic.json'),len(prepared),hashlib.sha256(prepared).hexdigest())
            prepared=json.loads(prepared)
            assert prepared['status']=='conditional_prepared_entries_and_planner_abstention'
            assert prepared['new_worker_calls']==prepared['render_count']==0 and prepared['separation_repeated'] is False
            assert len(prepared['source_entries'])==2 and prepared['entry_eligible'] is False and prepared['production_activation'] is False and prepared['render_authorized'] is False
            assert sum(r['prepared_entry'] is not None for r in prepared['source_entries'])==value['prepared_assets']
            for name,key in [('BRANCH-INPUTS.json','original_branch_reference'),('SAVED-OBSERVATIONS.json','saved_observation_reference'),('OBSERVATION-QUALIFIED.json','original_qualification_transport_reference')]:
                row=value[key];held_copy=generated[HERE/name]
                assert (row['path'],row['bytes'],row['sha256'])==(str(HERE/name),held_copy[2],held_copy[3])
"""
replace(oldcollection,newcollection)
replace('NATURAL_ENTRY_METADATA','NATURAL_SAVED_ENTRY_METADATA',2)
def helpers(body):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(body).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert helpers(s)==helpers(original) and len(helpers(s))==10
reverse=s
for row in reversed(changes):assert reverse.count(row['new'])==row['count'];reverse=reverse.replace(row['new'],row['old'])
assert reverse==original
# Exercise the exact prospective source archive ordering and every payload pin.
freeze=json.loads((OWN/'payload/SOURCE-FREEZE.json').read_bytes());fr=ref(OWN/'payload/SOURCE-FREEZE.json')
rows=freeze['owned_files']+[{'path':'SOURCE-FREEZE.json','bytes':fr['bytes'],'sha256':fr['sha256']}]
with zipfile.ZipFile(OWN/'SOURCE13.zip') as z:
 assert z.namelist()==[r['path'] for r in rows] and len(z.namelist())==len(set(z.namelist()))==13 and z.testzip() is None
 for r in rows:
  i=z.getinfo(r['path']);b=z.read(i);assert not i.flag_bits&1 and i.file_size==r['bytes'] and (len(b),sha(b))==(r['bytes'],r['sha256'])
  assert b==(OWN/'payload'/r['path']).read_bytes()
put(OWN/'dispatch_once.py',s.encode());put(OWN/'OPERATOR-DELTA.json',enc({'predecessor':ref(OLD/'dispatch_once.py'),'ten_helper_ASTs_exact':True,'reverse_exact':True,'changes':changes}))
op=ref(OWN/'dispatch_once.py')
out={'schema':'natural-saved-entry-operator-source-v1','status':'inactive_source_peer_required','operator_reference':op,'source_proposal_reference':ref(OWN/'SOURCE-PROPOSAL.json'),
 'source_packet_reference':ref(OWN/'SOURCE13.zip'),'source_freeze_reference':ref(OWN/'payload/SOURCE-FREEZE.json'),'command_manifest_reference':ref(OWN/'payload/COMMAND-MANIFEST.json'),
 'operator_delta_reference':ref(OWN/'OPERATOR-DELTA.json'),'source_rows':308,'owned':12,'external':296,'zip_members':13,
 'all_ten_helpers_AST_exact':True,'exact_metadata_archive_preflight_passed':True,'expected_software_controls':4,'maximum_source_entries':2,
 'model_calls':0,'separation_calls':0,'renders':0,'CPU_threads':2,'limits':plan['limits'],'metadata_bounds':plan['metadata_bounds'],
 'transport':{'operator_remote':selfpath,'archive_remote':archive,'cwd':'/workspaces/djai-engine','frame':'NATURAL_SAVED_ENTRY_METADATA_BEGIN/END bytes sha256'},
 'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-B',selfpath,'--no-jobs-asserted','--archive',archive,'--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']],
 'scope':'Four exact software controls followed by genuine original branch constructor and at most two conditional six-channel assets. Actual asset count and abstentions remain literal. No natural eligibility, native clock, voice absence, final render, or customer completion authority.',
 'snapshot_scope':'Original observation and Q body bytes transported in fresh fixed TMP family; no old native owner/path restoration claim.',
 'author_performed_target_imports_numeric_cloud':False}
put(OWN/'OPERATOR-PROPOSAL.json',enc(out))
print(json.dumps({'operator':op,'proposal':ref(OWN/'OPERATOR-PROPOSAL.json'),'delta':ref(OWN/'OPERATOR-DELTA.json')}))
