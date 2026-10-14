"""Independent retained metadata qualification; standard library only."""
from pathlib import Path
import collections, hashlib, io, json, stat, zipfile, xml.etree.ElementTree as ET
R=Path.cwd(); O=Path(__file__).resolve().parent
C=R/'.runtime/canonical128-full-regression-stream-actual-6d742fe2d9f04bb89aeb8c1eb2b7b40d'
P=R/'.runtime/canonical128-full-regression-preparation'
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
assert ref(C/'ORIGINAL-METADATA.zip')['sha256']=='7a9539a9194e36c8b8a68befb7e25c8afbb89e6fc78cc272f0b650ced650efee'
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
assert g['status']=='failed' and g['returncode']==d.get('guard_returncode',1)==1
assert g['command']==m['child_command'] and d['command']==m['guard_command']
assert d['limits']==m['limits']==g['limits']==dict(deadline_seconds=600,process_tree_mib=3072,available_floor_mib=256,minimum_launch_mib=1536)
assert d['manifest_sha256']==ref(P/'packet/INTAKE-MANIFEST.json')['sha256']
assert d['source_zip_sha256']==ref(P/'SOURCE18.zip')['sha256']
assert g['elapsed_seconds']<600 and g['peak_process_tree_rss_mib']<3072
assert all(k not in g for k in ('stdout_sha256','stderr_sha256','source_inventory_unchanged'))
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
assert counts==dict(tests=1635,passed=1594,failed=26,errors=10,skipped=5)==t['observed_counts']
old_ids=[(x['classname'],x['name']) for x in ids if x!=m['new_case']]
assert len(old_ids)==1634 and digest(wire(old_ids))==m['historical_original_case_sequence_sha256']
skips=[dict(ids[i],message=c.find('skipped').get('message')) for i,c in enumerate(cases) if c.find('skipped') is not None]
assert skips==m['historical_original_skips']
new=[c for c in cases if {'classname':c.get('classname'),'name':c.get('name')}==m['new_case']]
assert len(new)==1 and not any(new[0].find(k) is not None for k in ('error','failure','skipped'))
bad=[];groups=collections.Counter()
for i,c in enumerate(cases):
    el=next((a for a in c if a.tag in ('failure','error')),None)
    if el is None:continue
    cls=c.get('classname');trace=el.text or ''
    if el.tag=='error':
        assert cls=='tests.test_analysis_obligation_queue' and '128 == 116' in trace
        reason='fixture_requires116_before_any_queue_case_assertion'
    elif cls=='tests.test_mix_execution':
        assert 'len(launches) == 1' in trace
        reason='controlled_external_inventory_fixture_refused_before_mocked_Popen'
    else:
        assert cls in ('tests.test_compact_analysis','tests.test_mix_automatic_job','tests.test_mix_controller','tests.test_selector_word_authority')
        reason='default_unsupported_policy_preempts_old_planner_render_or_terminal_oracles'
    groups[reason]+=1
    bad.append(dict(ids[i],outcome=el.tag,classification=reason,message=el.get('message','')[:400],trace_sha256=digest(trace.encode()),terminal_location=trace.splitlines()[-1]))
assert groups==dict(fixture_requires116_before_any_queue_case_assertion=10,controlled_external_inventory_fixture_refused_before_mocked_Popen=4,default_unsupported_policy_preempts_old_planner_render_or_terminal_oracles=22)
assert not any(s in data['guard/stdout.txt'] for s in (b'No space left on device',b'ENOSPC'))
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
result={'schema':'prospective-canonical128-full-regression-failed-qualified-v1','status':'qualified_actual_failed_prospective_fullsuite_no_activation',
 'archive_reference':ref(C/'ORIGINAL-METADATA.zip'),'intake_manifest_reference':ref(P/'packet/INTAKE-MANIFEST.json'),'review_script_reference':ref(Path(__file__).resolve()),
 'original_cloud_records':{n:r['original_reference'] for n,r in byname.items()},
 'outcome':{'counts':counts,'guard_status':g['status'],'guard_returncode':g['returncode'],'elapsed_seconds':g['elapsed_seconds'],'peak_process_tree_rss_mib':g['peak_process_tree_rss_mib'],'minimum_sampled_available_memory_mib':g['minimum_sampled_available_memory_mib'],'limits':g['limits'],'original_case_sequence_exact':True,'original_skips':skips,'failure_groups':dict(groups),'failed_and_error_cases':bad},
 'refusal_control':{'case':m['new_case'],'passed':True,'genuine_original_analyses':2,'controller_status':'unsupported','worker_returncode':2,'cleanup':'verified','source_inventory_rows':128,'source_map_request_launch_policy_semantic_joins':True,'prepared_assets':0,'new_policy_worker_calls':0,'render_count':0,'all_five_natural_authorities':'unknown_unqualified'},
 'source_scope':{'canonical_original_membership':[116,126,53],'local_nonmodel_original_rows_checked':323,'model_body_read_locally':False,'prospective_intake_rows':337,'prospective_source_rows':128,'original_permanent_tests':126,'new_regression_files':1,'guard_flat_launch_rows':116,'recursive_controller_launch_rows':128,'producer_terminal':t,'producer_collection_postflight':collection['source_postflight']},
 'limitations':['Failed guard has no stdout/stderr hashes or post-source inventory field; retained collection hashes independently match all22 raw leaves. No producer backfill.','Original cloud physical ownership and postflight are producer-reported; local retained bytes and metadata joins verified independently.','No ENOSPC text in retained stdout; this run demonstrates source-count fixture incompatibility, earlier policy refusal and external-inventory fixture incompatibility.','Four Popen cases root cause is source-grounded: test fixture supplies a path outside src/djai, new controller uses path.relative_to(ROOT/src/djai); original per-case controller error leaf was not collected.','New refusal passes; original22 downstream safety oracles and10 queue oracles did not reach intended assertions. A blanket change to expected unsupported would not restore those coverage boundaries.','Prospective mirror only, canonical116 unchanged; no fullsuite PASS, production activation, musical/natural acceptance or CI credit.'],
 'natural_acceptance':False,'production_activation':False}
for p,(s,b) in list(held.items()):assert stamp(p)==s and read(p)==b
out=O/'FAILED-QUALIFIED.json'; raw=json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False).encode()+b'\n'
with out.open('xb') as f:f.write(raw)
print(json.dumps({'path':str(out),'bytes':len(raw),'sha256':digest(raw),'counts':counts}))
