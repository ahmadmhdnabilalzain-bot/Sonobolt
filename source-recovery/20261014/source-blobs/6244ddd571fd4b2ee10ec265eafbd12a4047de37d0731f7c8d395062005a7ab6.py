"""Independent retained metadata qualification; standard library only."""
from pathlib import Path
import collections, hashlib, io, json, stat, zipfile, xml.etree.ElementTree as ET
R=Path.cwd(); O=Path(__file__).resolve().parent
C=R/'.runtime/canonical128-fixture-full-regression-stream-actual-ed7257a855794c47833902fc69339908'
P=R/'.runtime/canonical128-fixture-full-regression-preparation'
held={}
def stamp(p):
    s=p.lstat(); assert stat.S_ISREG(s.st_mode)
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(p):
    first=stamp(p); raw=p.read_bytes(); assert stamp(p)==first
    if p in held: assert held[p]==(first,raw)
    else: held[p]=(first,raw)
    return raw
def digest(b): return hashlib.sha256(b).hexdigest()
def ref(p):
    b=read(p); return dict(path=p.relative_to(R).as_posix(),bytes=len(b),sha256=digest(b))
def wire(v): return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
m=json.loads(read(P/'packet/INTAKE-MANIFEST.json'))
assert ref(C/'ORIGINAL-METADATA.zip')['sha256']=='cd3f0b9a6b502559459d42a34bcea29e39fc9830bd4c59266a1c20d2bef3a4dd'
with zipfile.ZipFile(io.BytesIO(read(C/'ORIGINAL-METADATA.zip'))) as z:
    assert len(z.namelist())==len(set(z.namelist()))==23 and z.testzip() is None
    data={n:z.read(n) for n in z.namelist()}
for name,raw in data.items(): assert read(C/'metadata'/name)==raw
j=lambda n:json.loads(data[n])
collection=j('COLLECTION.json'); records=collection['original_records']
assert len(records)==22 and {r['archive_member'] for r in records}==set(data)-{'COLLECTION.json'}
byname={r['archive_member']:r for r in records}
for row in records:
    raw=data[row['archive_member']]; rr=row['original_reference']
    assert (len(raw),digest(raw))==(rr['bytes'],rr['sha256'])
    assert row['original_physical'][4]==len(raw) and len(row['original_physical'])==8
assert collection['original_omissions']==[] and collection['media_or_model_bodies_collected'] is False
g=j('guard/result.json'); d=j('operator/DISPATCH.json'); t=j('operator/TERMINAL.json')
assert g['status']=='complete' and g['returncode']==t['guard_returncode']==0
assert t['guard_status']=='complete' and collection['operator_returncode']==0
assert g['command']==m['child_command'] and d['command']==m['guard_command']
assert d['limits']==m['limits']==g['limits']==dict(deadline_seconds=600,process_tree_mib=3072,available_floor_mib=256,minimum_launch_mib=1536)
assert d['manifest_sha256']==ref(P/'packet/INTAKE-MANIFEST.json')['sha256']
assert d['source_zip_sha256']==ref(P/'SOURCE22.zip')['sha256']
assert g['elapsed_seconds']<600 and g['peak_process_tree_rss_mib']<3072
assert g['stdout_sha256']==digest(data['guard/stdout.txt']) and g['stderr_sha256']==digest(data['guard/stderr.txt'])
assert g['source_inventory_unchanged'] is True
mirror={r['path']:r for r in m['mirror_rows']}
flat={m['mirror_root']+'/'+p:r['sha256'] for p,r in mirror.items() if p.startswith('src/djai/') and p.endswith('.py') and '/' not in p[len('src/djai/'): ]}
assert len(flat)==116 and g['source_hashes_at_launch']==flat
local_rows=0
for row in m['original_rows']:
    if row['path']=='models/basic-pitch/nmp.onnx': continue
    assert ref(R/row['path'])==row; local_rows+=1
assert local_rows==323
for row in m['packet_rows']: assert {k:ref(P/'packet'/row['path'])[k] for k in ('bytes','sha256')}=={k:row[k] for k in ('bytes','sha256')}
for prefix,count in [('src/djai',116),('tests',126),('scripts',53)]:
    members=sorted(p.relative_to(R).as_posix() for p in (R/prefix).rglob('*.py'))
    assert members==m['original_membership'][prefix] and len(members)==count
cases=list(ET.fromstring(data['tests.xml']).iter('testcase'))
ids=[{'classname':c.get('classname'),'name':c.get('name')} for c in cases]
assert len(cases)==len({tuple(x.values()) for x in ids})==1635
counts={'tests':len(cases),'failed':sum(c.find('failure') is not None for c in cases),'errors':sum(c.find('error') is not None for c in cases),'skipped':sum(c.find('skipped') is not None for c in cases)}
counts['passed']=counts['tests']-counts['failed']-counts['errors']-counts['skipped']
assert counts==dict(tests=1635,passed=1630,failed=0,errors=0,skipped=5)==t['observed_counts']
old_ids=[(x['classname'],x['name']) for x in ids if x!=m['new_case']]
assert len(old_ids)==1634 and digest(wire(old_ids))==m['historical_original_case_sequence_sha256']
skips=[dict(ids[i],message=c.find('skipped').get('message')) for i,c in enumerate(cases) if c.find('skipped') is not None]
assert skips==m['historical_original_skips']
new=[c for c in cases if {'classname':c.get('classname'),'name':c.get('name')}==m['new_case']]
assert len(new)==1 and not any(new[0].find(k) is not None for k in ('error','failure','skipped'))
assert all(c.find('failure') is None and c.find('error') is None for c in cases)
assert collection['source_postflight']==dict(canonical_rows=324,canonical_source_members=116,errors=[],new_test_members=1,original_test_members=126,prospective_rows=337,prospective_source_members=128)
assert t['canonical_original_rows_reproved']==324 and t['prospective_rows_reproved']==337
assert t['prospective_source_members']==128 and t['original_test_members']==126
assert t['original_suite_comparison']['original_case_sequence_matches'] is True
assert t['original_suite_comparison']['failure_ids']==[]
assert t['original_suite_comparison']['observed_skips']==skips
obs=j('refusal/OBSERVATION.json'); state=j('controller/controller-result.json'); core=j('core/result.json'); launch=j('controller/worker-launch.json'); policy=j('core/unsupported.json')
assert obs['controller_state']==state and obs['public_result']==core==j('controller/cli-result.json')
assert state['status']==core['status']=='unsupported' and state['returncode']==2
assert state['cleanup_complete'] is True and state['cleanup_state']=='verified'
assert state['worker_launch_sha256']==digest(data['controller/worker-launch.json'])
assert launch['execution']['deadline_monotonic']==launch['execution']['started_monotonic']+600
assert launch['execution']['memory_mib']==3072 and launch['execution']['available_floor_mib']==256
assert launch['execution']['supervisor_pid']==obs['parent_pid']!=obs['original_worker_pid'] and obs['original_worker_birth']>0
inventory=launch['execution']['implementation']['source_inventory']
assert len(inventory)==128 and inventory==state['implementation']['source_inventory']
assert [r['name'] for r in inventory]==obs['source_members']
for row in inventory: assert row['sha256']==mirror['src/djai/'+row['name']]['sha256'] and row['path']==m['mirror_root']+'/src/djai/'+row['name']
assert core['completed_analyses']==2 and len(core['map_paths'])==len(core['automatic_analysis'])==2
assert core['prepared_entry_policy']['policy_observation']==policy
assert policy['refuse_playable_output'] is True and policy['prepared_asset_count']==policy['new_worker_calls']==policy['render_count']==0
assert all(v=='unknown_unqualified' for v in policy['required_natural_authorities'].values())
request=j('core/request.json')
assert core['planning']==j('core/planning.json') and core['planning']['request_sha256']==request['request_sha256']==digest(wire({k:v for k,v in request.items() if k!='request_sha256'}))
for i in range(2):
    raw=data[f'core/map-{i}.json']; report=j(f'core/map-{i}.json'); auto=j(f'core/automatic-{i}.json')
    source=obs['source_references'][i]; cm=core['execution']['canonical_maps'][i]
    assert report['source']['path']==source['path'] and report['source']['sha256']==source['sha256']==auto['source_sha256']
    assert digest(raw)==cm['sha256']==auto['map_sha256']
    assert digest(wire(report))==cm['semantic_sha256']==auto['map_semantic_sha256']==policy['original_report_observations'][i]['report_semantic_sha256']
    assert policy['original_report_observations'][i]['source_reference']==source
    deps=core['automatic_analysis'][i]['closure']['dependencies']
    match=[r for r in deps if r['role']=='automatic_manifest']; assert len(match)==1 and match[0]['sha256']==digest(data[f'core/automatic-{i}.json'])
assert j('refusal/REACHED.json')['status']=='all_refusal_oracles_reached'
assert collection['source_postflight']['errors']==[] and t['recursive_membership_reproved'] is True
previous=R/'.runtime/canonical128-full-regression-actual-independent/FAILED-QUALIFIED.json'
assert ref(previous)==dict(path=previous.relative_to(R).as_posix(),bytes=47478,sha256='3f9574b691444f6cd84b54ec44aa528e21ae078c86f1613d16a039c14edbc7bc')
peer=R/'.runtime/canonical128-fixture-full-regression-independent/SOURCE-REVIEW.json'
assert ref(peer)['sha256']=='226ff81fabf4b358c5c74a7070bd1fa4e8fd46321799a69a4376c45ca1becd58'
assert m['unchanged_permanent_test_files']==123
assert m['original_test_function_assertions_unchanged'] is True
assert m['fixture_override_targets']==['tests/test_analysis_obligation_queue.py','tests/test_mix_execution.py','tests/test_mix_automatic_job.py','development/technique-integration-candidate/harness.py']
for key in ('fixture_migration_reference','fixture_migration_source_review_reference'):
    row=m[key]; assert ref(R/row['path'])==row
assert ref(R/m['prior_failed_guard_archive_reference']['path'])==m['prior_failed_guard_archive_reference']
assert all(m['environment'][k]=='2' for k in ('MKL_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'))
queue_cases=[ids[i] for i,c in enumerate(cases) if c.get('classname')=='tests.test_analysis_obligation_queue']
assert len(queue_cases)==10
branch_outcomes=[]
for i in range(2):
    auto=j(f'core/automatic-{i}.json')
    assert auto['baseline_complete'] is True and auto['status']=='partial'
    states={b['name']:b['status'] for b in auto['branches']}
    assert states=={'dedicated_voice':'unavailable','sound_candidates':'unavailable','lyrics':'dependency_unavailable','stems':'unavailable','sections':'dependency_unavailable','pitch':'complete','notes':'complete'}
    branch_outcomes.append({'source_index':i,'manifest_status':auto['status'],'baseline_complete':auto['baseline_complete'],'branch_statuses':states})
result={'schema':'prospective-canonical128-fixture-full-regression-qualified-v1','status':'qualified_actual_prospective_mirror_fullsuite_and_public_refusal_no_activation',
 'archive_reference':ref(C/'ORIGINAL-METADATA.zip'),'intake_manifest_reference':ref(P/'packet/INTAKE-MANIFEST.json'),'review_script_reference':ref(Path(__file__).resolve()),
 'independent_source_review_reference':ref(peer),'failed_predecessor_qualification_reference':ref(previous),
 'original_cloud_records':{n:r['original_reference'] for n,r in byname.items()},
 'outcome':{'counts':counts,'guard_output_directory':g['output_directory'],'guard_status':g['status'],'guard_returncode':g['returncode'],'elapsed_seconds':g['elapsed_seconds'],'peak_process_tree_rss_mib':g['peak_process_tree_rss_mib'],'minimum_sampled_available_memory_mib':g['minimum_sampled_available_memory_mib'],'limits':g['limits'],'original_case_sequence_exact':True,'original_skips':skips,'source_inventory_unchanged_as_recorded':g['source_inventory_unchanged'],'recorded_stdout_sha256_matches':True,'recorded_stderr_sha256_matches':True,'cpu_threads':2},
 'refusal_control':{'case':m['new_case'],'passed':True,'genuine_original_baseline_analyses':2,'automatic_analysis_outcomes':branch_outcomes,'controller_status':'unsupported','worker_returncode':2,'cleanup':'verified','source_inventory_rows':128,'source_map_request_launch_policy_semantic_joins':True,'prepared_assets':0,'new_policy_worker_calls':0,'render_count':0,'all_five_natural_authorities':'unknown_unqualified'},
 'fixture_scope':{'controlled_fixture_targets':m['fixture_override_targets'],'unchanged_permanent_test_files':123,'permanent_test_membership':126,'original_assertions_unchanged':True,'assertion_source_proof':ref(peer),'queue_cases':queue_cases,'queue_counts':dict(passed=10,failed=0,errors=0,skipped=0),'q9_controlled_boundary':'The same existing adapter validator is explicitly bound at contracts.validate_report; actual source_bytes is added before the original request digest. Existing source/map/owner/closure/from_reports guards and all assertions remain. This controlled report is not natural observation evidence.','observer_scope':'Three already-controlled technical fixtures supply unsupported observation without the optional refusal flag. This preserves downstream planner/render/security assertions under the explicitly supported technical fallback. The genuine public default observer is untouched and refuses output in the separate new case.'},
 'source_scope':{'canonical_original_membership':[116,126,53],'local_nonmodel_original_rows_checked':323,'model_body_read_locally':False,'prospective_intake_rows':337,'prospective_source_rows':128,'original_permanent_tests':126,'new_regression_files':1,'guard_flat_launch_rows':116,'recursive_controller_launch_rows':128,'producer_terminal':t,'producer_collection_postflight':collection['source_postflight'],'local_source_row_read_stability_checked':True},
 'limitations':['Original cloud physical ownership and postflight are producer-reported; local retained bytes, hashes, case identities and metadata joins were verified independently. No local model/audio bodies were read.','Exactly four reviewed fixture overlays are active only in the prospective mirror. Three permanent test files differ in fixture/setup while all126 file membership and all original assertions remain; the development harness is the fourth changed file.','The previous actual1594PASS/26FAIL/10ERROR/5SKIP record remains failed and unchanged. This fresh run earns its own exact1630PASS/5SKIP result.','The two public automatic manifests remain partial: pitch and notes complete; unavailable learned branches and dependent branches retain their explicit statuses. No optional branch is relabeled complete.','Prospective128-source mirror only, original canonical116 unchanged. No canonical installation, current CI qualification, natural musical acceptance or customer readiness credit.'],
 'natural_acceptance':False,'production_activation':False,'ci_credit':False}
for p,(s,b) in list(held.items()):assert stamp(p)==s and read(p)==b
out=O/'QUALIFIED.json'; raw=json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False).encode()+b'\n'
with out.open('xb') as f:f.write(raw)
print(json.dumps({'path':str(out),'bytes':len(raw),'sha256':digest(raw),'counts':counts}))
