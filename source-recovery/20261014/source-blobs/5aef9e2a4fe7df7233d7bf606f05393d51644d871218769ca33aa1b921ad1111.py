"""One finite stdlib audit of already retained diagnostic metadata; no copies/runs."""
import base64,hashlib,io,json,math,os,re,stat,zipfile
from pathlib import Path,PurePosixPath
import xml.etree.ElementTree as ET
ROOT=Path('C:/Users/Opera/Projects/DJAI')
RAW=ROOT/'.runtime/natural-entry-stream-actual-72ab8e077f6d4928a26783a0658a1e49'
SOURCE=ROOT/'.runtime/natural-entry-provider-preparation/stream-preparation'
OWN=ROOT/'.runtime/natural-entry-actual-independent'
FAMILY='/tmp/djai-natural-entry-diagnostic-72ab8e077f6d4928a26783a0658a1e49'
held={}
def sha(b):return hashlib.sha256(b).hexdigest()
def stamp(s):return(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def read(p):
    a=p.lstat();assert stat.S_ISREG(a.st_mode) and not p.is_symlink()
    with p.open('rb') as f:
        assert stamp(os.fstat(f.fileno()))==stamp(a);b=f.read();assert stamp(os.fstat(f.fileno()))==stamp(a)
    assert stamp(p.lstat())==stamp(a)
    identity=(stamp(a),sha(b))
    if p in held:assert held[p]==identity
    else:held[p]=identity
    return b
def pairs(rows):
    v={}
    for k,x in rows:assert k not in v;v[k]=x
    return v
def parse(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def pin(p,size,digest):
    b=read(p);assert (len(b),sha(b))==(size,digest);return b
def ref(p,b):return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def finite(x):return type(x) in(int,float) and math.isfinite(x)
def document(name):return parse(data[name])
def semantic(v):return sha(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode())
operator=pin(SOURCE/'dispatch_once.py',19089,'42af421354b3faf37d8fe67cc3aa3ce219dc5e3233e3741f026dd80298b65088')
freeze_raw=pin(SOURCE/'payload/SOURCE-FREEZE.json',61629,'33d5674555e13cc49c0d4746fa76422e3f80d770a2b21e15e2a4c2dfe47d69e9')
command_raw=pin(SOURCE/'payload/COMMAND-MANIFEST.json',2906,'ac1fac42bbe4132c4122f4980e5f8f9a49bcc4dd0e28c6ac236ac4b3a38a918e')
sourcezip=pin(SOURCE/'SOURCE13.zip',64224,'c482d0f80631a790869ffd26415282b41aa7b7a9a48cf0fee6390f8141853795')
freeze=parse(freeze_raw);command=parse(command_raw)
assert freeze['row_count']==308 and len(freeze['owned_files'])==12 and len(freeze['external_files'])==296
for rows,base in [(freeze['owned_files'],SOURCE/'payload'),(freeze['external_files'],ROOT)]:
    for row in rows:pin(base/row['path'],row['bytes'],row['sha256'])
for folder,key,count in [('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)]:
    members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'));assert members==freeze[key] and len(members)==count
with zipfile.ZipFile(io.BytesIO(sourcezip)) as z:
    assert len(z.namelist())==13 and len(set(z.namelist()))==13 and z.testzip() is None
    for name in z.namelist():assert z.read(name)==read(SOURCE/'payload'/name)
stdout=read(RAW/'SSH.stdout.txt');stderr=read(RAW/'SSH.stderr.txt');exitraw=read(RAW/'SSH.EXIT.txt')
assert not stderr and int(exitraw.decode('utf-8-sig').strip())==0
lines=(stdout.decode('utf-16') if stdout.startswith((b'\xff\xfe',b'\xfe\xff')) else stdout.decode('utf-8-sig')).splitlines()
starts=[i for i,s in enumerate(lines) if s.startswith('NATURAL_ENTRY_METADATA_BEGIN')];ends=[i for i,s in enumerate(lines) if s.startswith('NATURAL_ENTRY_METADATA_END')]
assert starts==[1] and ends==[len(lines)-1]
a=re.fullmatch(r'NATURAL_ENTRY_METADATA_BEGIN ([0-9]+) ([0-9a-f]{64})',lines[1]);b=re.fullmatch(r'NATURAL_ENTRY_METADATA_END ([0-9]+) ([0-9a-f]{64})',lines[-1]);assert a and b and a.groups()==b.groups()
parts=lines[2:-1];assert all(re.fullmatch('[A-Za-z0-9+/=]+',x) and len(x)<=65536 for x in parts) and all(len(x)==65536 for x in parts[:-1])
joined=''.join(parts);packed=base64.b64decode(joined,validate=True)
assert base64.b64encode(packed).decode()==joined and (len(packed),sha(packed))==(215708,'6055e752c3a9d2e51f3d4b778b62f5f5b22d83cadbae34178454cf5c5105d9cf')==(int(a.group(1)),a.group(2))
summary=parse(lines[0]);assert summary['candidate_root']==FAMILY and summary['guard_returncode']==0
data={}
with zipfile.ZipFile(io.BytesIO(packed)) as z:
    names=z.namelist();assert len(names)==len(set(names))==29 and names[-1]=='COLLECTION.json' and z.testzip() is None
    assert sum(i.file_size for i in z.infolist())<=32*1024**2
    for item in z.infolist():
        name=item.filename;p=PurePosixPath(name)
        assert not p.is_absolute() and '..' not in p.parts and p.as_posix()==name and '\\' not in name
        assert not item.is_dir() and not item.flag_bits&1 and item.file_size<=16*1024**2
        data[name]=z.read(item);assert data[name]==read(RAW/'metadata'/name)
assert sorted(p.relative_to(RAW/'metadata').as_posix() for p in (RAW/'metadata').rglob('*') if p.is_file())==sorted(names)
collection=document('COLLECTION.json');records=collection['original_records'];assert [r['archive_member'] for r in records]==names[:-1]
assert collection['original_omissions']==[] and collection['qualification_claimed'] is False and collection['counts_not_inferred'] is True
refs={r['archive_member']:r['original_reference'] for r in records};assert len({r['path'] for r in refs.values()})==28
for r in records:
    n=r['archive_member'];p=r['original_physical'];reference=r['original_reference']
    assert (reference['bytes'],reference['sha256'])==(len(data[n]),sha(data[n]))
    assert len(p)==8 and stat.S_ISREG(p[2]) and p[3]==1 and p[4]==len(data[n])
    assert [x[0] for x in p[-1]]==[str(x) for x in PurePosixPath(reference['path']).parents]
    assert all(stat.S_ISDIR(x[3]) for x in p[-1])
guard=document('guard/result.json');dispatch=document('operator/DISPATCH.json');terminal=document('operator/TERMINAL.json')
assert guard['status']=='complete' and guard['returncode']==terminal['returncode']==0 and guard['source_inventory_unchanged'] is True
assert guard['command']==command['child_argv'] and dispatch['command']==command['guard_argv']
assert guard['limits']==command['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
for leaf in ('stdout','stderr'):assert guard[leaf+'_sha256']==sha(data['guard/'+leaf+'.txt'])
expected_hashes={'/workspaces/djai-engine/'+r['path']:r['sha256'] for r in freeze['external_files'] if PurePosixPath(r['path']).parent==PurePosixPath('src/djai')}
assert guard['source_hashes_at_launch']==expected_hashes
assert 0<guard['elapsed_seconds']<=600 and 0<guard['peak_process_tree_rss_mib']<=3072 and guard['minimum_sampled_available_memory_mib']>=256
assert terminal['source_postflight']==collection['source_postflight']=={'rows':308,'production_members':116,'permanent_members':126,'script_members':53,'errors':[]}
assert summary['terminal_bytes']==len(data['operator/TERMINAL.json']) and summary['terminal_sha256']==sha(data['operator/TERMINAL.json'])
for value in (dispatch,collection):
    assert value['source_freeze_reference']=={'path':FAMILY+'/SOURCE-FREEZE.json','bytes':len(freeze_raw),'sha256':sha(freeze_raw)}
    assert value['source_manifest_reference']=={'path':FAMILY+'/COMMAND-MANIFEST.json','bytes':len(command_raw),'sha256':sha(command_raw)}
xml=data['proof-controls.xml'];assert b'<!DOCTYPE' not in xml.upper() and b'<!ENTITY' not in xml.upper();tree=ET.fromstring(xml)
cases=[{'classname':c.get('classname'),'name':c.get('name')} for c in tree.findall('.//testcase')]
assert cases==command['expected_cases'] and len(cases)==8 and not tree.findall('.//failure') and not tree.findall('.//error') and not tree.findall('.//skipped')
for s in tree.findall('.//testsuite'):assert (int(s.get('tests')),int(s.get('failures')),int(s.get('errors')),int(s.get('skipped')))==(8,0,0,0)
runner=document('DIAGNOSTIC-RESULT.json');observations=document('observations/natural-entry-observations.json');inputs=parse(read(SOURCE/'payload/BRANCH-INPUTS.json'))
assert runner['status']=='complete_diagnostic_observations_only' and runner['completed_obligations']==runner['complete_model_observations']==4
assert runner['software_controls_returncode']==0 and runner['software_controls']=={'passed':8,'failed':0,'errors':0,'skipped':0}
assert runner['deadline_monotonic']==runner['started_monotonic']+600 and runner['analysis_deadline_monotonic']==runner['started_monotonic']+510
assert observations['original_deadline']==runner['deadline_monotonic'] and observations['analysis_deadline']==runner['analysis_deadline_monotonic']
assert observations['obligation_order']==runner['obligation_order']==[[0,'beat'],[0,'voice'],[1,'beat'],[1,'voice']]
assert observations['status']=='diagnostic_observations_only' and observations['original_pair_status']=='failed'
assert all(observations[k] is False for k in ('combined_reports_or_closures_fabricated','reports_or_separation_repeated','whole_track_coverage','render_performed','vocal_absence_certified','dry_wet_occupancy_certified','entry_eligible','production_activation'))
assert all(runner[k] is False for k in ('original_customer_run_complete','render_performed','natural_acceptance','production_activation','original_sources_repeated'))
assert runner['observations_reference']==refs['observations/natural-entry-observations.json']
index_by_path={r['path']:n for n,r in refs.items()};workers=[]
for number,row in enumerate(observations['observations']):
    index,kind=observations['obligation_order'][number];pair=inputs['pair'][index];lineage=row['lineage'];pending=4-number
    assert row['pending_obligations_at_grant']==pending and finite(row['grant_seconds']) and 0<row['grant_seconds']<=510/pending
    assert row['entry_eligible'] is False and row['production_activation'] is False and lineage['original_pair_status']=='failed' and lineage['baseline_only_report'] is True
    assert lineage['source']['sha256']==pair['source_reference']['sha256'] and lineage['source']['path']==pair['source_reference']['path']
    assert lineage['separation_reference']==pair['branches']['stems']['artifact_reference']
    assert lineage['start_canonical_frame']==0 and lineage['end_canonical_frame']==1323000 and lineage['sample_rate_hz']==44100
    artifact_ref=row['artifact_reference'] if kind=='beat' else row['voice_artifact']
    name=index_by_path[artifact_ref['path']];assert refs[name]==artifact_ref;artifact=document(name)
    request_name=index_by_path[row['worker_records']['job.json']['path']];status_name=index_by_path[row['worker_records']['job-status.json']['path']]
    assert refs[request_name]==row['worker_records']['job.json'] and refs[status_name]==row['worker_records']['job-status.json']
    request=document(request_name);status=document(status_name)
    assert artifact['status']==status['status']=='complete' and status['cleanup_complete'] is True and status['cleanup_state']=='verified_observed_identities'
    assert status['request_sha256']==artifact['supervision']['request_sha256']==sha(data[request_name])
    assert status['result_sha256']==sha(data[name]) and status['implementation_hashes']==artifact['supervision']['implementation_hashes']==expected_hashes
    assert status['worker_result_sha256_before_supervisor_fields']==artifact['supervision']['worker_result_sha256_before_supervisor_fields']
    assert status['limits']['timeout_seconds']==row['grant_seconds'] and status['limits']['memory_mib']==3072 and status['limits']['available_memory_floor_mib']==256
    assert status['resources']==artifact['resources']==row['worker_resources']
    assert 0<status['resources']['elapsed_seconds']<row['grant_seconds'] and 0<status['resources']['peak_process_tree_rss_mib']<=3072
    assert len(status['observed_process_identities'])>=1
    assert request['source']==lineage['derivative']['path'] and request['source_sha256']==artifact['source_sha256']==lineage['derivative']['sha256']==status['source_sha256']
    result={'index':index,'kind':kind,'original_artifact':artifact_ref,'grant_seconds':row['grant_seconds'],'pending_at_grant':pending,'resources':status['resources'],'cleanup_verified':True}
    if kind=='beat':
        assert row['status']=='model_observations_only' and row['meter_constraint'] is None and row['beat_unit']=='unknown' and row['confidence_calibrated'] is False
        assert row['configuration']==artifact['configuration'] and row['prediction']==artifact['prediction'] and row['raw_logits_reference']==artifact['raw_logits']
        assert request['checkpoint_sha256']==artifact['configuration']['checkpoint_sha256']==inputs['beat_checkpoint_reference']['sha256'] and request['max_source_seconds']==30
        assert artifact['configuration']['threads']==2 and artifact['configuration']['input_samples']==1323000
        result.update(predicted_beats=len(row['prediction']['beats_seconds']),predicted_downbeats=len(row['prediction']['downbeats_seconds']),meter_verified=False)
    else:
        assert row['status']=='residual_detector_observations_only' and row['vocal_absence_certified'] is False and row['arabic_accuracy_verified'] is False
        assert row['original_failed_journal_reference']==pair['failed_journal_reference'] and row==document('observations/residual-observation-'+str(index)+'.json')
        assert row['original_deadline']==runner['deadline_monotonic'] and row['analysis_deadline']==runner['analysis_deadline_monotonic']
        assert len(artifact['frame_centers_seconds'])==len(artifact['raw_scores'])==len(artifact['author_smoothed_scores'])==artifact['frame_count']==2101
        assert all(finite(x) and 0<=x<=1 for x in artifact['raw_scores']+artifact['author_smoothed_scores'])
        assert max(artifact['raw_scores'])==artifact['raw_max'] and max(artifact['author_smoothed_scores'])==artifact['smoothed_max']
        assert row['residual_query']['source_sha256']==artifact['source_sha256'] and row['residual_query']['start_seconds']==0 and row['residual_query']['end_seconds']==30
        result.update(residual_smoothed_max=artifact['smoothed_max'],residual_display_bin_seconds=row['residual_query']['observations']['author_smoothed']['thresholded_display_bin_duration_seconds'],original_mixture_display_bin_seconds=row['original_mixture_query']['observations']['author_smoothed']['thresholded_display_bin_duration_seconds'])
    workers.append(result)
selection=observations['candidate_selection_inputs'];families=selection['families']
assert selection['selected_candidate'] is None and all(selection[k] is False for k in ('render_authorized','entry_eligible','production_activation','full_customer_duration_or_tail_proven'))
assert selection['provider_incomplete']==[] and selection['source_sha256']==[p['source_reference']['sha256'] for p in inputs['pair']]
assert [(f['assumed_pulses_per_bar'],f['assumed_mixing_bars']) for f in families]==[(g,b) for g in (2,3,4,6) for b in (4,8)]
assert all(f['status']=='infeasible_in_declared_opening_search_domain' and not f['candidates'] for f in families)
carrier=observations['carrier_metric_controls'];assert carrier['status']=='finite_metric_controls_passed' and len(carrier['cases'])==6 and carrier['detector_calls']==0 and carrier['natural_accuracy_measured'] is False and carrier['vocal_absence_certified'] is False
for p in list(held):read(p)
report={'schema':'natural-entry-diagnostic-actual-qualified-v1','status':'qualified_actual_eight_software_controls_and_four_model_observations_only',
    'counts':{'software_passed':8,'software_failed':0,'software_errors':0,'software_skipped':0,'model_observations_complete':4,'renders':0},
    'guard':guard,'original_workers':workers,'exact_cases':cases,'original_cloud_records':refs,
    'raw_transport':{k:ref(RAW/k,read(RAW/k)) for k in ('SSH.stdout.txt','SSH.stderr.txt','SSH.EXIT.txt')},
    'original_stream_zip':{'bytes':len(packed),'sha256':sha(packed),'retained_again':False},
    'source_references':{'operator':ref(SOURCE/'dispatch_once.py',operator),'freeze':ref(SOURCE/'payload/SOURCE-FREEZE.json',freeze_raw),'command':ref(SOURCE/'payload/COMMAND-MANIFEST.json',command_raw),'packet':ref(SOURCE/'SOURCE13.zip',sourcezip)},
    'source_audit':{'local_current_rows_rehashed':308,'canonical_members':[116,126,53],'all29_retained_payloads_matched_original_frame':True,'cloud_owner_and_input_media_proof':'Attributed to pinned dispatcher/provider original-admission/final-full/terminal-continuity, not an independent local reread of media, models or cloud ancestry.'},
    'local_review_history':'Initial source-reference check selected the parent branch container instead of its artifact_reference and refused before any output; only that nested key was corrected. Original numerical run and retained metadata unchanged.',
    'timing_scope':'Original77.069s guarded run only. No comparable pre/post benchmark was run; no speedup ratio claimed.',
    'diagnostic_findings':{'conditional_families':8,'families_with_candidates':0,'search_scope':selection['search_coverage'],'qualification_blockers':selection['qualification_blockers'],'carrier_metric_controls_passed':6},
    'original_pair_status':'failed','original_customer_run_complete':False,'whole_track_coverage':False,'natural_acceptance':False,'vocal_absence_certified':False,'dry_wet_occupancy_certified':False,'render_authorized':False,'production_activation':False}
out=OWN/'QUALIFIED.json';body=(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
with out.open('xb') as f:assert f.write(body)==len(body);f.flush();os.fsync(f.fileno())
assert read(out)==body
for p in list(held):read(p)
print(json.dumps(ref(out,body)),flush=True)
