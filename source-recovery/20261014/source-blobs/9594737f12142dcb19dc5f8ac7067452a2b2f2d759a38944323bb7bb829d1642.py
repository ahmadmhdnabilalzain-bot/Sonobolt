from pathlib import Path
import hashlib, json, zipfile, xml.etree.ElementTree as ET
R=Path.cwd(); H=R/'.runtime/prepared-refusal-propagation-green-independent'
A=R/'.runtime/prepared-refusal-green-stream-actual-1008f549289f4e13ba1ab5f0c5f5225a'
P=R/'.runtime/customer-readiness-next-step/prepared-refusal-propagation-green/packet'
def sha(b): return hashlib.sha256(b).hexdigest()
def ref(p):
 b=p.read_bytes(); return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':sha(b)}
def pin(b,v): assert (len(b),sha(b))==(v['bytes'],v['sha256'])
def stamp(p):
 s=p.lstat(); return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
zpath=A/'ORIGINAL-METADATA.zip'
pin(zpath.read_bytes(),{'bytes':23280,'sha256':'c111615094897beeff6e4d73315fe15bf7305a2ce19ce832cc72fef759ab199e'})
with zipfile.ZipFile(zpath) as z:
 assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==18
 bodies={n:z.read(n) for n in z.namelist()}
for n,b in bodies.items(): assert (A/'metadata'/n).read_bytes()==b
d={n:json.loads(b) for n,b in bodies.items() if n.endswith('.json')}
c=d['COLLECTION.json']; g=d['guard/result.json']; records={v['archive_member']:v for v in c['original_records']}
assert set(records)==set(bodies)-{'COLLECTION.json'}
for n,v in records.items(): pin(bodies[n],v['original_reference'])
f=json.loads((P/'SOURCE-FREEZE.json').read_bytes()); m=json.loads((P/'COMMAND-MANIFEST.json').read_bytes())
pin((P/'SOURCE-FREEZE.json').read_bytes(),c['source_freeze_reference']); pin((P/'COMMAND-MANIFEST.json').read_bytes(),c['source_manifest_reference'])
held={}
for base,rows in ((P,f['candidate_files']),(R,f['canonical_external_files'])):
 for v in rows:
  p=base/v['path']; s=stamp(p); b=p.read_bytes(); pin(b,v); assert stamp(p)==s; held[p]=(s,b)
assert len(held)==449 and len(f['candidate_files'])==135 and len(f['canonical_external_files'])==314
for base,folder,key,count in ((P,'src/djai','candidate_production_members',129),(R,'src/djai','canonical_production_members',116),(R,'tests','canonical_permanent_test_members',126),(R,'scripts','canonical_script_members',53)):
 assert sorted(p.relative_to(base).as_posix() for p in (base/folder).rglob('*.py'))==f[key] and len(f[key])==count
assert g['source_hashes_at_launch']=={'/workspaces/djai-engine/'+v['path']:v['sha256'] for v in f['canonical_external_files'] if v['path'].startswith('src/djai/')}
assert g['status']=='complete' and g['returncode']==0 and g['source_inventory_unchanged'] is True
assert g['command']==m['child_argv'] and g['limits']==m['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert g['elapsed_seconds']<600 and g['peak_process_tree_rss_mib']<3072 and g['minimum_sampled_available_memory_mib']>=256
for kind in ('stdout','stderr'): assert sha(bodies['guard/'+kind+'.txt'])==g[kind+'_sha256']
assert d['operator/DISPATCH.json']['command']==m['guard_argv'] and d['operator/TERMINAL.json']['returncode']==0
assert d['operator/TERMINAL.json']['source_postflight']==c['source_postflight']=={'candidate_production_members':129,'candidate_rows':135,'canonical_external_rows':314,'canonical_permanent_members':126,'canonical_production_members':116,'canonical_script_members':53,'errors':[]}
cases=list(ET.fromstring(bodies['tests.xml']).iter('testcase'))
assert [{'classname':x.attrib['classname'],'name':x.attrib['name']} for x in cases]==m['expected_cases']
assert len(cases)==2 and all(len(x)==0 for x in cases)
observed=[]
for i in range(2):
 o=d[f'case-{i}/REFUSAL-ROUTE-OBSERVATION.json']; res=d[f'case-{i}/result.json']; u=d[f'case-{i}/unsupported.json']; policy=res['prepared_entry_policy']
 assert o['result']==res and o['original_observation']==u and len(o['genuine_analysis_calls'])==3
 assert o['render_count']==0 and o['natural_acceptance'] is False
 assert len(res['automatic_analysis'])==len(res['map_paths'])==3
 assert policy['policy_observation']==u and policy['status']=='unsupported' and policy['accepted_instrumental_entry_policy'] is False
 pin(bodies[f'case-{i}/unsupported.json'],policy['observation_reference'])
 assert u['unknown_extension']=={'count':17,'must_remain':'original'} and u['meter'] is None and u['residual_voice']['voice_absence'] is None
 if o['explicit_refusal']:
  assert u['refuse_playable_output'] is True and policy['refuse_playable_output'] is True and not o['fallback_calls'] and res['status']=='unsupported'
  assert d[f'case-{i}/planning.json']==res['planning']
 else:
  assert 'refuse_playable_output' not in u and 'refuse_playable_output' not in policy and len(o['fallback_calls'])==1
  assert res['status']=='failed' and res['error']=={'type':'ValueError','message':'controlled_nonrender_fallback_reached'}
 observed.append({'archive_case':i,'explicit_refusal':o['explicit_refusal'],'genuine_baseline_analyses':3,'ordinary_planner_calls':len(o['fallback_calls']),'render_count':0,'result_status':res['status'],'original_unknown_observation_preserved':True,'outer_refusal_flag':policy.get('refuse_playable_output','absent')})
assert sorted(o['explicit_refusal'] for o in observed)==[False,True]
for p,(s,b) in held.items(): assert stamp(p)==s and p.read_bytes()==b and stamp(p)==s
q={'schema':'prepared-refusal-propagation-green-actual-qualified-v1','status':'qualified_actual_two_private_refusal_default_software_controls',
 'original_archive_reference':ref(zpath),'original_cloud_records':{n:v['original_reference'] for n,v in records.items()},
 'outcome':{'passed':2,'failed':0,'errors':0,'skipped':0,'case_ids':m['expected_cases']},
 'guard':{k:v for k,v in g.items() if k not in ('source_hashes_at_launch','source_hashes_after')},
 'source_audit':{'source_freeze_reference':c['source_freeze_reference'],'all449_local_rows_exact_before_after':True,'private_source_members':129,'canonical_source_members':116,'permanent_members':126,'script_members':53,'original_guard_launch116_matches':True,'operator_postflight_as_reported':c['source_postflight']},
 'command_manifest_reference':c['source_manifest_reference'],'observed_routes':observed,
 'before_after':{'original_RED_reference':ref(R/'.runtime/prepared-refusal-propagation-red-independent/ACTUAL-RED-QUALIFIED.json'),'test_file_byte_identical_to_RED':(P/'tests/test_refusal_propagation.py').read_bytes()==(R/'.runtime/customer-readiness-next-step/prepared-refusal-propagation-red/packet/tests/test_refusal_propagation.py').read_bytes(),'explicit_true_before':'One ordinary-planner call and intended unsupported assertion failed.','explicit_true_after':'Zero ordinary-planner calls; unsupported result and literal refusal preserved.','absent_flag_before_and_after':'Exactly one controlled nonrender fallback, unchanged default oracle passed.'},
 'omissions_as_recorded':c['original_omissions'],
 'scope_limits':['Stdlib metadata/source review only; no target imports, tests, audio/model reads or cloud invocation by reviewer.','Original cloud physical proofs are producer-attributed; local source hashes independently checked.','Both complete unchanged test bodies passed. False/nonboolean flag behavior is not an additional actual test claim.','Private controlled create_mix routing only; zero final renders; no natural eligibility, production activation, musical quality or broader integrated-suite credit.'],
 'natural_acceptance':False,'canonical_activation':False,'checker_reference':ref(H/'qualify_actual.py')}
out=H/'ACTUAL-QUALIFIED.json'
with out.open('xb') as s: s.write((json.dumps(q,indent=2,sort_keys=True,allow_nan=False)+'\n').encode())
print(json.dumps(ref(out)))
