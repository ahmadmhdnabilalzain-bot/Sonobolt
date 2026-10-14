from pathlib import Path
import ast,hashlib,json,os,stat
root=Path.cwd(); out=root/'.runtime/jamalt-discovery-actual-review-preparation'
held={}
def hold(p):
 p=Path(p); s=p.lstat(); before=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
 assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
 parents=[(str(x),x.lstat().st_dev,x.lstat().st_ino,x.lstat().st_mode) for x in p.parents]
 with p.open('rb') as f:
  z=os.fstat(f.fileno()); fd=(z.st_dev,z.st_ino,z.st_mode,z.st_nlink,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
  assert fd[:6]==before[:6]
  raw=f.read();z=os.fstat(f.fileno());assert fd==(z.st_dev,z.st_ino,z.st_mode,z.st_nlink,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 z=p.lstat();assert before==(z.st_dev,z.st_ino,z.st_mode,z.st_nlink,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 assert parents==[(str(x),x.lstat().st_dev,x.lstat().st_ino,x.lstat().st_mode) for x in p.parents]
 held[str(p)]=(raw,before,parents)
 return raw,{'path':p.relative_to(root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(n,d):
 raw=(json.dumps(d,indent=2,sort_keys=True,allow_nan=False)+'\n').encode();p=out/n
 with p.open('xb') as f:f.write(raw)
 print(n,len(raw),hashlib.sha256(raw).hexdigest())
fam=root/'.runtime/jamalt-discovery-successor-launch-preparation/sealed-family'
base,base_ref=hold(root/'.runtime/collect_queued318_pair_metadata.py');coll,coll_ref=hold(out/'collect_metadata.py')
original=ast.parse(base);successor=ast.parse(coll)
a={n.name:ast.dump(n,include_attributes=False) for n in original.body if isinstance(n,ast.FunctionDef)}
b={n.name:ast.dump(n,include_attributes=False) for n in successor.body if isinstance(n,ast.FunctionDef)}
helpers=[n for n in a if a[n]==b[n]]; assert helpers==['encode','digest','parse','parents','stamp','read','expired']
# Retain explicit examined authorities, without target imports.
refs={}
for n in ['SOURCE-FREEZE.json','COMMAND-MANIFEST.json','CURRENT-ADMISSION.json','RUNTIME-QUALIFICATIONS.json','FIXED-PROTOCOL.json','driver_candidate.py','supervisor_candidate.py','scorer_candidate.py','publisher_reference.py']:
 _,refs[n]=hold(fam/n)
_,refs['automatic_analysis.py']=hold(root/'src/djai/automatic_analysis.py')
qraw,qref=hold(fam/'qualifications/canonical_discovery_ten.json');q=json.loads(qraw)
local=[]
for key,declared in q['original_cloud_records'].items():
 suffix={'result.json':'result.json','stdout.txt':'stdout.txt','stderr.txt':'stderr.txt','tests.xml':'tests.xml'}[key]
 raw,row=hold(root/('.runtime/DISCOVERY-CANONICAL10-'+suffix)); assert row['bytes']==declared['bytes'] and row['sha256']==declared['sha256']
 local.append({'role':key,'original_cloud_reference':declared,'retained_local_copy':row,'literal_bytes_sha_equal':True,'cloud_current_existence_or_physical_continuity_established':False})
logs={}
for k in ['stdout','stderr']:
 raw,r=hold(root/('.runtime/JAMALT-DISCOVERY-OPERATOR-'+k+'.txt'));logs[k]=r
 if k=='stdout': assert not raw
 else:assert b'FileNotFoundError' in raw and b'/tmp/djai-guarded-verification/guarded-8eb6b1da37764cef9c120f4da9911703' in raw
scope={
 'schema':'jamalt-discovery-bounded-metadata-intake-plan-v1','status':'held_source_only_not_invoked',
 'collector_reference':coll_ref,'predecessor_reference':base_ref,'inspected_sources':refs,
 'source_delta':{'function_asts_changed':['main'],'seven_safety_helpers_exact':helpers,'ownership_and_zip_readback_tail':'Inherited unchanged after target-path assignment; source-only statement.'},
 'cloud_self_path':'/tmp/collect_jamalt_discovery_metadata.py','cloud_cwd':'/workspaces/djai-engine',
 'command_template':['/workspaces/djai-engine/.venv/bin/python','-I','-B','/tmp/collect_jamalt_discovery_metadata.py','--self-sha256',coll_ref['sha256'],'--guard-directory','<exact terminal guard path supplied by root>','--guard-bytes','<original terminal result byte count>','--guard-sha256','<original terminal result SHA256>'],
 'guard_parent':'/tmp/djai-jamalt-discovery-verification','guard_name_regex':'guarded-[0-9a-f]{32}',
 'output':'/tmp/djai-jamalt-discovery-<guard-id>-metadata.zip',
 'bounds':{'seconds':300,'aggregate_input_bytes':64*1024**2,'aggregate_archive_payload_bytes':64*1024**2,'leaf_bytes':16*1024**2,'payload_leaves':399,'archive_members':400,'tree_depth':10,'tree_directories':128,'tree_entries':2000,'json_containers':500000,'graph_edges':4000},
 'intake':{
 'required_originals':'Pinned terminal result; stdout/stderr when present; original launcher-grant.json when present. Missing failed fields and missing files remain explicit.',
 'tree':'Only original grant output_root==guard/worker. All bounded JSON and named stdout.txt, stderr.txt, error.txt; no arbitrary sibling guard search.',
 'source_authority':'Exact family590 plus current116/126 and runtime4 Q JSONs retained before collection and finally reproved. Local read/physical proofs are collection-time evidence.',
 'external_graph':'Only hashed job/automatic-map metadata within canonical .runtime with original song SHA association; fixed guard tree metadata may be followed. Other paths recorded excluded.',
 'excluded':'Audio, model weights, publisher reference-admission.json and annotation bodies, code archive directories. Audio paths and recorded byte/SHA/frame metadata remain in retained producer JSON.',
 'no_audio_delete_or_copy':True,'never_select_latest':True,'never_restore_missing_original_paths':True},
 'qualifier_sequence':[
 'Verify exact ZIP SHA, unique bounded safe member names, CRC, sizes, full payload hashes and each manifest file association. Metadata paths are payload data, never local paths to follow.',
 'Read original guard fields unchanged: status/child return/limits/elapsed/RSS/memory/source116 and producer stream SHA only where present. Keep independently calculated local digests separately named.',
 'Bind original grant output, command, original two source identities and deadline==started+600. Keep summary association problems and failed partials visible. No fabricated cleanup or source-post fields.',
 'Extract every analysis branch status/grant/attempt/deferred reason/artifact reference and all six stage durations. Track each source independently; unavailable, dependency_unavailable, deferred, failed and complete retain distinct meanings.',
 'Inventory every planning, prediction and render status. For completed diagnostic require baseline and candidate prediction references, exact recorded plan SHA, target2646000 frames/sample_rate44100, both recorded output references and status associations. Metadata does not independently remeasure audio.',
 'For complete technical diagnostic require evaluated_transitions1 and both baseline/candidate scores; for incomplete/failed preserve evaluated_transitions0/scores{} and partial predictions. Preserve scorer uncertainty flags and exact source reference scope.',
 'Attribute publisher-after-predictions and waveform/word checks to unchanged executed source and retained output sequence. Raw publisher line bodies remain excluded; do not independently claim their parsing or a recomputed musical score.',
 'Separate collector pre/post source proof, producer postinventory fields, and root postflight. Qualify only actual reached scope; never convert technical completion to natural/artistic/Arabic/CI/product activation acceptance.'
 ],
 'discovery_stage_fields':['registry_seconds','asset_capture_seconds','discovery_seconds','pregrant_seconds','grant_to_artifact_retention_seconds','post_worker_seconds'],
 'timing_interpretation':'Native observed fields, with null/missing retained. Registry/asset intervals are inside discovery/pregrant; do not sum overlapping fields. Grant-to-retention includes worker and returned artifact retention. Post-worker includes later checking/observers. Per-row elapsed may accumulate admissions. No speedup attribution or old27second estimate.',
 'scorer_interpretation':{'potential_line_overlap':'Scheduled publisher line envelopes only; audible_clash_established remains false.','coverage':'Unknown scheduled time is not voice absence.','effect_reads':'Nominal position/delay mapping is not perceived audibility or kernel-support proof.','quality':'artistic_quality_established and evidence_of_artistic_improvement remain false.'},
 'current_dispatch_observation':{'source':'root report plus retained local dispatcher streams','status':'preflight_failed_before_reservation','natural_guard_created':False,'natural_attempt_executed':False,'stream_references':logs,'first_missing_reference_parent':'/tmp/djai-guarded-verification/guarded-8eb6b1da37764cef9c120f4da9911703','collector_invocation_allowed_by_this_plan':False,'scope':'No natural guard has been supplied. A future separately reviewed admitted family may require its own collector source association.'},
 'activation':False,'numerical_execution':False,'cloud_access':False}
save('INTAKE-PLAN.json',scope)
save('PREREQUISITE-LOCAL-EVIDENCE.json',{'schema':'jamalt-discovery-original-prerequisite-local-evidence-v1','status':'local_retained_bytes_confirmed_no_cloud_restore','qualification_reference':qref,'original_raw_local_associations':local,'dispatch_streams':logs,'limit':'These original byte copies support historical evidence review only. They do not establish continued cloud path/inode ownership and cannot be silently copied back as an original. Missing original live paths remain missing; any recovery requires an explicit source-admission successor distinguishing retained evidence copies.','natural_attempt_executed':False,'cloud_probed':False})
for name,(raw,s,par) in list(held.items()):
 again,_=hold(Path(name));assert again==raw and held[name][1:]==(s,par)
print('all held metadata reproof exact',len(held))
