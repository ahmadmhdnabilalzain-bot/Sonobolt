"""Independent stdlib audit of retained metadata; no engine/audio imports."""
import hashlib,json,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path.cwd();HOME=ROOT/'.runtime/natural-saved-entry-actual-independent'
A=ROOT/'.runtime/natural-saved-entry-stream-actual-c6a00a7979ea4a86afc032b0dbab7a70'
P=ROOT/'.runtime/natural-saved-entry-dispatch-preparation/payload'
def sha(b):return hashlib.sha256(b).hexdigest()
def stamp(p):
 s=p.lstat();return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def enc(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def pin(b,r):assert (len(b),sha(b))==(r['bytes'],r['sha256']),r['path']
zpath=A/'ORIGINAL-METADATA.zip';raw=zpath.read_bytes()
assert (len(raw),sha(raw))==(29672,'c2ef4457de9859ff16bd3ae8131bf091df78f6b35d795f7cad8a16cb79016f89')
with zipfile.ZipFile(zpath) as z:
 assert z.testzip() is None and len(z.namelist())==11 and len(set(z.namelist()))==11
 bodies={n:z.read(n) for n in z.namelist()}
for n,b in bodies.items():assert (A/'metadata'/n).read_bytes()==b
data={n:json.loads(b) for n,b in bodies.items() if n.endswith('.json')}
collection=data['COLLECTION.json'];guard=data['guard/result.json'];result=data['DIAGNOSTIC-RESULT.json'];entries=data['entries/prepared-natural-diagnostic.json']
records={r['archive_member']:r for r in collection['original_records']}
assert set(records)==set(bodies)-{'COLLECTION.json'} and len(records)==10
for n,r in records.items():
 pin(bodies[n],r['original_reference']);assert r['original_physical'][4]==len(bodies[n]) and r['original_physical'][3]==1
assert collection['original_omissions']==[] and collection['media_or_model_bodies_collected'] is False
freeze=json.loads((P/'SOURCE-FREEZE.json').read_bytes());manifest=json.loads((P/'COMMAND-MANIFEST.json').read_bytes())
pin((P/'SOURCE-FREEZE.json').read_bytes(),collection['source_freeze_reference'])
pin((P/'COMMAND-MANIFEST.json').read_bytes(),collection['source_manifest_reference'])
held={}
for base,rows in ((P,freeze['owned_files']),(ROOT,freeze['external_files'])):
 for row in rows:
  path=base/row['path'];before=stamp(path);body=path.read_bytes();pin(body,row);assert stamp(path)==before;held[path]=(before,body)
assert len(held)==308 and freeze['row_count']==308
for folder,key,count in [('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)]:
 assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))==freeze[key] and len(freeze[key])==count
expected_launch={'/workspaces/djai-engine/'+r['path']:r['sha256'] for r in freeze['external_files'] if r['path'].startswith('src/djai/')}
assert len(expected_launch)==116 and guard['source_hashes_at_launch']==expected_launch
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
assert guard['command']==manifest['child_argv'] and guard['limits']==manifest['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
for leaf in ('stdout','stderr'):assert sha(bodies['guard/'+leaf+'.txt'])==guard[leaf+'_sha256']
assert guard['elapsed_seconds']<600 and guard['peak_process_tree_rss_mib']<3072 and guard['minimum_sampled_available_memory_mib']>=256
assert bodies['operator/guard-parent-stdout.txt'].decode().strip()==records['guard/result.json']['original_reference']['path']
assert bodies['operator/guard-parent-stderr.txt']==b''
dispatch=data['operator/DISPATCH.json'];terminal=data['operator/TERMINAL.json']
assert dispatch['command']==manifest['guard_argv'] and dispatch['limits']==manifest['limits'] and dispatch['root_no_jobs_asserted'] is True
assert terminal['returncode']==0 and terminal['source_postflight']==collection['source_postflight']=={'errors':[],'permanent_members':126,'production_members':116,'rows':308,'script_members':53}
cases=list(ET.fromstring(bodies['proof-controls.xml']).iter('testcase'))
actual=[{'classname':x.attrib['classname'],'name':x.attrib['name']} for x in cases]
assert actual==manifest['expected_cases'] and len(cases)==4 and all(len(x)==0 for x in cases)
counts={'passed':4,'failed':0,'errors':0,'skipped':0}
assert result['software_controls']==counts and result['software_controls_returncode']==0
assert result['status']=='complete_saved_entry_diagnostic_only' and result['prepared_assets']==result['source_entries_considered']==2
assert result['deadline_monotonic']==result['started_monotonic']+600 and result['analysis_deadline_monotonic']==result['started_monotonic']+510
for k in ('original_customer_run_complete','render_performed','natural_acceptance','production_activation','entry_eligible','original_sources_repeated'):assert result[k] is False
assert result['new_model_calls']==result['new_separation_calls']==0 and result['automatic_candidate_selected'] is None and result['original_pair_failure_preserved'] is True
pin(bodies['entries/prepared-natural-diagnostic.json'],result['preparation_reference'])
assert entries['status']=='conditional_prepared_entries_and_planner_abstention'
assert entries['new_worker_calls']==entries['render_count']==0 and entries['separation_repeated'] is False
for k in ('entry_eligible','production_activation','render_authorized'):assert entries[k] is False
assert entries['original_deadline']==result['deadline_monotonic'] and entries['analysis_deadline']==result['analysis_deadline_monotonic']
assert entries['automatic_ranking']['selected_candidate'] is None and entries['automatic_ranking']['abstention_reasons']
prepared=[]
for i,row in enumerate(entries['source_entries']):
 p=row['prepared_entry'];s=row['geometry_selection'];g=s['selected_geometry'];bounds=g['canonical_boundary_frames']
 assert s['source_index']==p['source_index']==i and p['geometry']==g and len(bounds)==9 and g==s['all_eight_cycle_alternatives'][0]
 assert p['status']=='prepared_conditional_geometry_only' and p['prepared_observed_cycle_count']==g['observed_cycle_count']==8
 assert p['canonical_start_frame']==bounds[0] and p['canonical_end_frame']==bounds[-1] and p['frames']==bounds[-1]-bounds[0]
 assert p['sample_rate_hz']==44100 and p['component_layout']==['drums_left','drums_right','bass_left','bass_right','other_left','other_right']
 assert [v['name'] for v in p['component_sources']]==['drums','bass','other']
 assert p['gain']==1 and p['resampling']=='none' and p['normalization_applied'] is False
 assert all(p[k] is False for k in ('vocal_absence_certified','musical_entry_qualified','render_authorized'))
 assert p['native_to_canonical_mapping']['status']=='unqualified' and p['native_to_canonical_mapping']['native_boundary_frames'] is None
 for n in range(4,9):assert p['mixing_cycle_prefixes'][str(n)]==bounds[:n+1]
 prepared.append({'source_index':i,'original_source':p['original_source'],'separation_reference':p['separation_reference'],
 'component_sources':p['component_sources'],'asset_reference_as_reported':p['asset_reference'],'component_layout':p['component_layout'],
 'canonical_frame_interval':[bounds[0],bounds[-1]],'frame_count':p['frames'],'sample_rate_hz':p['sample_rate_hz'],
 'duration_rational_seconds':[p['frames'],p['sample_rate_hz']],'eight_observed_cycle_boundaries':bounds,
 'retained_eight_cycle_alternative_count':len(s['all_eight_cycle_alternatives']),
 'native_mapping_qualified':False,'vocal_absence_certified':False,'render_authorized':False})
for path,(before,body) in held.items():assert stamp(path)==before and path.read_bytes()==body and stamp(path)==before
q={'schema':'natural-saved-entry-diagnostic-actual-qualified-v1','status':'qualified_actual_conditional_two_assets_four_software_controls_only',
 'original_archive_reference':ref(zpath),'original_cloud_records':{n:r['original_reference'] for n,r in records.items()},
 'qualification_method':'Independent stdlib ZIP/XML/JSON/source-byte audit only; no target imports, numerical recomputation, model/audio bodies or cloud observations.',
 'outcome':{'counts':counts,'case_ids':actual,'source_entries_considered':2,'prepared_assets':2,'new_model_calls':0,'new_separation_calls':0,'renders':0},
 'guard':{k:guard[k] for k in ('status','returncode','output_directory','limits','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib','source_inventory_unchanged','stdout_sha256','stderr_sha256')},
 'source_audit':{'freeze_reference':collection['source_freeze_reference'],'local_freeze_reference':ref(P/'SOURCE-FREEZE.json'),'all308_local_source_rows_exact_before_after':True,'production_members':116,'permanent_test_members':126,'script_members':53,'launch116_exact':True,'operator_postflight_as_recorded':terminal['source_postflight']},
 'command_manifest_reference':collection['source_manifest_reference'],'preparation_reference':result['preparation_reference'],'prepared_entries':prepared,
 'planner':entries['automatic_ranking'],'resource_deadlines':{k:result[k] for k in ('started_monotonic','deadline_monotonic','analysis_deadline_monotonic')},
 'evidence_limits':['Original cloud physical owner tuples and complete component/assets readback are producer-reported and bound to original metadata, not independently rehashed from cloud here.','Actual packed asset references retained; audio bodies were not downloaded or re-read locally.','Eight observed cycles are not independently verified musical bars; native phase and pre-entry prefix consumption remain unresolved.','Saved opening30s residual scores do not establish selected-window vocal absence or accompaniment fidelity.','No original customer completion, final customer mix, eligibility, natural quality, CI, or production activation earned.','Historical JSON transport copies had fresh owners; old TMP physical continuity is not asserted.'],
 'omissions_as_recorded':collection['original_omissions'],'natural_acceptance':False,'entry_eligible':False,'production_activation':False,
 'checker_reference':ref(HOME/'qualify.py')}
out=HOME/'QUALIFIED.json'
with out.open('xb') as f:f.write(enc(q))
print(json.dumps(ref(out)))
