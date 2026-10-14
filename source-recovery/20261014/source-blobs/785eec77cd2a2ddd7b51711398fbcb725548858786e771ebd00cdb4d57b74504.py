"""Finite stdlib audit of the original six-recipe metadata; no target imports."""
import base64, hashlib, io, json, math, pathlib, re, stat, zipfile
ROOT = pathlib.Path('C:/Users/Opera/Projects/DJAI')
ACT = ROOT/'.runtime/residual-six-stream-actual-fc04eeee74b64617882a50dd8788725a-restored-protocol'
SRC = ROOT/'.runtime/natural-residual-calibration-preparation/status-successor'
OUT = pathlib.Path(__file__).resolve().parent
held = {}
def sha(b): return hashlib.sha256(b).hexdigest()
def read(p):
    p=pathlib.Path(p); before=p.stat(); b=p.read_bytes(); after=p.stat()
    key=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert key(before)==key(after) and stat.S_ISREG(after.st_mode) and len(b)==after.st_size
    held[p]=(key(after),sha(b)); return b
def ref(p):
    b=read(p); return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def decode(b): return json.loads(b)
def matches(b,r): assert (len(b),sha(b))==(r['bytes'],r['sha256'])
def near(a,b): assert math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12),(a,b)
raw=read(ACT/'SSH.stdout.txt'); lines=raw.decode('utf-8').splitlines()
begin=[i for i,s in enumerate(lines) if s.startswith('RESIDUAL_SIX_METADATA_BEGIN')]
end=[i for i,s in enumerate(lines) if s.startswith('RESIDUAL_SIX_METADATA_END')]
assert begin==[1] and end==[len(lines)-1]
start=lines[1].split(); stop=lines[-1].split(); assert start[1:]==stop[1:]
packed=base64.b64decode(''.join(lines[2:-1]),validate=True)
assert len(packed)==int(start[1])==221507 and sha(packed)==start[2]=='8a031a5b6b2a3e384e116e7fcb3928fefe7a791bcf175e96fb3e7c3b49a05ec1'
assert packed==read(ACT/'ORIGINAL-METADATA.zip')
assert read(ACT/'SSH.stderr.txt')==b'' and read(ACT/'SSH.EXIT.txt').strip()==b'0'
z=zipfile.ZipFile(io.BytesIO(packed)); names=z.namelist()
assert len(names)==len(set(names))==34 and z.testzip() is None
assert all(not n.startswith('/') and '..' not in pathlib.PurePosixPath(n).parts for n in names)
data={n:z.read(n) for n in names}
assert all(b==read(ACT/'metadata'/n) for n,b in data.items())
assert set(names)=={p.relative_to(ACT/'metadata').as_posix() for p in (ACT/'metadata').rglob('*') if p.is_file()}
assert max(map(len,data.values()))<=16*1024**2 and sum(map(len,data.values()))<=32*1024**2
collection=decode(data['COLLECTION.json']); original={r['archive_member']:r for r in collection['original_records']}
assert len(original)==len(collection['original_records'])==33 and list(original)==names[:-1]
assert not collection['original_omissions'] and collection['counts_not_inferred'] is True
for n,r in original.items():
    matches(data[n],r['original_reference']); physical=r['original_physical']
    assert physical[4]==len(data[n]) and stat.S_ISREG(physical[2]) and physical[3]==1 and len(physical)==8
    assert [v[0] for v in physical[7]]==[str(p) for p in pathlib.PurePosixPath(r['original_reference']['path']).parents]
    assert all(stat.S_ISDIR(v[3]) for v in physical[7])
plan=decode(read(SRC/'payload/COMMAND-MANIFEST.json')); freeze=decode(read(SRC/'payload/SOURCE-FREEZE.json'))
protocol=decode(read(SRC/'payload/PROTOCOL.json'))
guard=decode(data['guard/result.json']); result=decode(data['RESULT.json']); seal=decode(data['RECIPES-SEALED.json'])
dispatch=decode(data['operator/DISPATCH.json']); terminal=decode(data['operator/TERMINAL.json']); footer=decode(lines[0])
for value in (collection,dispatch):
    matches(read(SRC/'payload/SOURCE-FREEZE.json'),value['source_freeze_reference'])
    matches(read(SRC/'payload/COMMAND-MANIFEST.json'),value['source_manifest_reference'])
    assert value['source_freeze_reference']['path']==freeze['candidate_root']+'/SOURCE-FREEZE.json'
matches(read(SRC/'SOURCE6.zip'),dispatch['source_zip_reference'])
assert dispatch['command']==plan['guard_argv'] and guard['command']==plan['child_argv']
assert dispatch['root_no_jobs_asserted'] is True and dispatch['limits']==guard['limits']==plan['limits']
assert guard['status']=='complete' and guard['returncode']==terminal['returncode']==footer['guard_returncode']==0
assert guard['source_inventory_unchanged'] is True
assert collection['guard_status_as_recorded']=='complete' and collection['guard_returncode_as_recorded']==collection['operator_returncode']==0
assert footer['candidate_root']==freeze['candidate_root'] and footer['terminal_bytes']==len(data['operator/TERMINAL.json']) and footer['terminal_sha256']==sha(data['operator/TERMINAL.json'])
assert data['operator/guard-parent-stdout.txt'].decode().strip()==guard['output_directory']+'/result.json'
assert not data['operator/guard-parent-stderr.txt'] and not data['guard/stderr.txt']
assert guard['stdout_sha256']==sha(data['guard/stdout.txt']) and guard['stderr_sha256']==sha(data['guard/stderr.txt'])
summary=decode(data['guard/stdout.txt']); matches(data['RESULT.json'],summary)
assert summary['result_path']==freeze['output_root']+'/RESULT.json' and summary['status']==result['status']
assert guard['elapsed_seconds']<600 and guard['peak_process_tree_rss_mib']<3072 and guard['minimum_sampled_available_memory_mib']>=256
assert freeze['row_count']==312 and len(freeze['owned_files'])==5 and len(freeze['external_files'])==307
for row in freeze['owned_files']: matches(read(SRC/'payload'/row['path']),row)
for row in freeze['external_files']: matches(read(ROOT/row['path']),row)
for key,base,glob,count in [('production_members','src/djai','*.py',116),('permanent_test_members','tests','*.py',126),('script_members','scripts','*.py',53)]:
    actual=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/base).rglob(glob) if p.is_file())
    assert sorted(freeze[key])==actual and len(actual)==count
production={('/workspaces/djai-engine/'+r['path']):r['sha256'] for r in freeze['external_files'] if r['path'] in freeze['production_members']}
assert len(production)==116 and production==guard['source_hashes_at_launch']
expectedpost={'errors':[],'permanent_members':126,'production_members':116,'rows':312,'script_members':53}
assert collection['source_postflight']==terminal['source_postflight']==expectedpost
assert result['status']=='complete_six_diagnostic_observations_only' and result['completed_model_calls']==result['attempted_model_calls']==6
assert result['case_order']==plan['expected_case_ids']==[c['id'] for c in protocol['cases']]
assert [c['id'] for c in result['cases']]==[c['id'] for c in seal['cases']]==result['case_order']
assert result['source_references']==seal['source_references']==protocol['sources']
assert all(result[k] is False for k in ('natural_acceptance','vocal_absence_certified','entry_eligible','production_activation'))
assert result['separation_calls']==0 and result['final_full_source_model_input_reproof'] is True
assert result['reference_metric_controls']['status']=='arithmetic_controls_passed'
assert result['deadline_monotonic']==result['started_monotonic']+600 and result['analysis_deadline_monotonic']==result['started_monotonic']+510
assert seal['status']=='all_six_recipes_saved_before_first_inference' and seal['started_monotonic']==result['started_monotonic'] and seal['deadline_monotonic']==result['deadline_monotonic']
matches(data['RECIPES-SEALED.json'],result['recipes_seal_reference']); matches(read(SRC/'payload/PROTOCOL.json'),seal['protocol_reference'])
assert result['construction']==seal['construction'] and seal['model_manifest']==freeze['expected_model_manifest']
assets=freeze['model_asset_references']; assert len(assets)==21 and len({r['path'] for r in assets})==21
for leaf,row in seal['model_manifest']['assets'].items():
    assert {'path':'/workspaces/djai-engine/models/veracity-svd-audit/'+leaf,**row} in assets
construction=result['construction']; gain=construction['common_gain_all_six']
near(gain,min(1,.9/construction['maximum_before_common_gain']))
for key,rms in construction['raw_RMS'].items(): near(construction['unit_RMS_multipliers'][key],1/rms)
assert construction['no_postscore_gain_or_threshold_selection'] is True
rows=[]; jobs=[]; fingerprints=set()
for c,s,p in zip(result['cases'],seal['cases'],protocol['cases']):
    assert c['recipe']==s['recipe']==p and s['status']=='prepared' and c['status']=='complete_diagnostic_only'
    for k,v in s.items():
        if k!='status': assert c[k]==v,(c['id'],k)
    assert c['derived_clock']=={'frames':352800,'sample_rate_hz':44100,'channels':2,'duration_rational':[352800,44100],'subtype':'FLOAT'}
    assert c['samplewise_vocal_activity_labels_available'] is False and c['coverage_is_conditional_dataset_role'] is True
    assert c['source_reference']['path']==freeze['output_root']+'/'+c['id']+'.wav' and c['source_reference']['bytes']==2822488
    leaf=[n for n in names if n.startswith('workers/'+c['id']+'/') and n.endswith('/voice-activity.json')]; assert len(leaf)==1
    prefix=leaf[0].rsplit('/',1)[0]+'/'; jobs.append(prefix)
    a=decode(data[leaf[0]]); status=decode(data[prefix+'job-status.json']); job=decode(data[prefix+'job.json'])
    matches(data[leaf[0]],c['artifact_reference'])
    for k,r in c['worker_records'].items(): matches(data[prefix+k],r)
    assert not data[prefix+'worker.log'] and set(n for n in names if n.startswith(prefix))=={prefix+k for k in ('job.json','job-status.json','voice-activity.json','worker.log')}
    assert a['result_path']==c['artifact_reference']['path'] and a['status']==status['status']=='complete'
    assert a['source_sha256']==status['source_sha256']==job['source_sha256']==c['source_reference']['sha256']
    assert job['source']==c['source_reference']['path'] and job['destination']==str(pathlib.PurePosixPath(a['result_path']).parent)
    assert status['request_sha256']==sha(data[prefix+'job.json'])==a['supervision']['request_sha256']
    assert status['result_sha256']==sha(data[leaf[0]]) and status['cleanup_complete'] is a['supervision']['cleanup_complete'] is True
    assert status['cleanup_state']=='verified_observed_identities' and status['implementation_hashes']==a['supervision']['implementation_hashes']==production
    assert status['worker_result_sha256_before_supervisor_fields']==a['supervision']['worker_result_sha256_before_supervisor_fields']
    assert status['resources']==a['resources']==c['worker_resources'] and a['resources']['elapsed_seconds']<c['grant_seconds']
    assert status['limits']=={'timeout_seconds':c['grant_seconds'],'memory_mib':3072,'available_memory_floor_mib':256,'cleanup_seconds':5.0}
    assert 5<=c['grant_seconds']<510 and a['resources']['peak_process_tree_rss_mib']<3072
    assert a['model']==seal['model_manifest'] and a['source_duration_seconds']==8 and a['source_timeline']['frames']==352800
    assert (a['canonical']['frames'],a['canonical']['sample_rate_hz'],a['canonical']['channels'])==(176400,22050,1)
    fingerprints.add(a['implementation_fingerprint'])
    assert a['configuration']=={'output_chunk_frames':16,'sample_rate_hz':22050,'hop_samples':315,'context_frames':115,'spectrogram_border_frames':57,'smoothing':'56-frame upper median; replicate 28 left/27 right; rank 29','diagnostic_threshold':.51,'comparison':'strictly_greater','silence_shortcut':False}
    assert a['frame_count']==561 and a['frame_centers_seconds']==[i/70 for i in range(561)]
    assert len(a['raw_logits'])==561 and all(math.isfinite(v) for v in a['raw_logits'])
    rawscores=a['raw_scores']; assert a['author_smoothed_scores']==[sorted(rawscores[max(0,min(560,j))] for j in range(i-28,i+28))[28] for i in range(561)]
    for key in ('raw_scores','author_smoothed_scores'):
        scores=a[key]; assert len(scores)==561 and all(math.isfinite(v) and 0<=v<=1 for v in scores)
        passing=[i for i,v in enumerate(scores) if v>.51]
        expected={'maximum':max(scores),'strict_author_threshold_pass':bool(passing),'passing_score_frames':len(passing),'all_score_frames':561,'unweighted_fraction':len(passing)/561,'positive_length_score_bin_seconds':sum(max(0.,min(8.,(i+1)/70)-i/70) for i in passing),'not_vocal_duration_or_frame_accuracy':True}
        assert c['summary'][key]==expected
    assert a['raw_max']==max(rawscores) and a['smoothed_max']==max(a['author_smoothed_scores']) and a['author_threshold_pass_frames']==c['summary']['author_smoothed_scores']['passing_score_frames']
    assert c['summary']['synthetic_context']['raw_frames_touching_padding']==118 and c['summary']['synthetic_context']['smoothed_frames_touching_padding']==173
    metrics=c['reference_measurements']; m=metrics['full_window']; windows=metrics['windows']
    assert metrics['window_count']==metrics['scorable_accompaniment_windows']==metrics['identifiable_projection_windows']==len(windows)==8
    assert all((w['start_frame'],w['end_frame'])==(i*44100,(i+1)*44100) for i,w in enumerate(windows))
    assert m['sample_values']==705600 and all(w['measurement']['sample_values']==88200 for w in windows)
    for measured in [m,*[w['measurement'] for w in windows]]:
        assert measured['vocal_absence_certified'] is False and measured['quality_activated'] is False
        projection=measured['projection']; assert projection['status']=='identifiable_zero_lag_components'
        assert abs(projection['alpha_A']-p['accompaniment_coefficient'])<1e-7 and abs(projection['alpha_V']-p['voice_coefficient'])<1e-7
        near(projection['vocal_component_energy_ratio'],projection['alpha_V']**2)
    ratios=sorted(w['measurement']['accompaniment_error']['ratio'] for w in windows)
    assert metrics['median_accompaniment_error']==(ratios[3]+ratios[4])/2 and metrics['worst_accompaniment_error']==ratios[-1]
    near(c['known_inserted_component_energy'],p['voice_coefficient']**2*m['vocal_energy']); near(c['known_accompaniment_energy'],p['accompaniment_coefficient']**2*m['accompaniment_energy'])
    rows.append({'id':c['id'],'summary':c['summary'],'projection':m['projection'],'accompaniment_error':m['accompaniment_error'],'known_inserted_component_energy':c['known_inserted_component_energy'],'known_accompaniment_energy':c['known_accompaniment_energy'],'grant_seconds':c['grant_seconds'],'worker_resources':c['worker_resources'],'artifact_reference':c['artifact_reference']})
assert len(set(jobs))==6 and len(fingerprints)==1
assert len(result['fixed_clip_level_comparisons'])==4
lookup={c['id']:c for c in result['cases']}
for row in result['fixed_clip_level_comparisons']:
    assert row['not_interval_accuracy_or_absence_truth'] is True
    for k,v in row['score_maximum_change_right_minus_left'].items(): assert v==lookup[row['right']]['summary'][k]['maximum']-lookup[row['left']]['summary'][k]['maximum']
output={'schema':'natural-residual-six-independent-qualified-v1','status':'qualified_actual_six_constructed_diagnostic_observations_only','reviewer':'architecture_review','case_count':6,'attempted_model_calls':6,'completed_model_calls':6,'failed_deferred_unattempted_cases':0,'archive_members':34,'guard':{k:guard[k] for k in ('status','returncode','output_directory','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib','limits')},'cases':rows,'source_closure':{'rows':312,'owned':5,'external':307,'production':116,'permanent_tests':126,'scripts':53,'all_local_source_rows_reproved':True,'cloud_before_and_after_original_owner_proofs_attributed_to_producer':True,'model_original_references':assets,'model_or_media_bodies_read_locally':False},'recipe_seal_reference':result['recipes_seal_reference'],'source_freeze_reference':ref(SRC/'payload/SOURCE-FREEZE.json'),'command_manifest_reference':ref(SRC/'payload/COMMAND-MANIFEST.json'),'source_operator_reference':ref(SRC/'dispatch_once.py'),'original_metadata_reference':ref(ACT/'ORIGINAL-METADATA.zip'),'original_stdout_reference':ref(ACT/'SSH.stdout.txt'),'original_cloud_records':collection['original_records'],'verified':{'strict_frame_base64_length_hash_zip_crc_exact_members':True,'exact_six_jobs_sources_requests_results_cleanup':True,'all_six_recipes_and_common_gain_sealed_before_inference':True,'before_inference_order_basis':'Original runner source order plus original seal/result joins; no independent per-model wallclock seal claim.','unchanged_model_manifest_21_asset_refs':True,'fixed561_scores_centers_threshold_upper_median_and_bin_metrics_recomputed':True,'reference_projection_matches_fixed_coefficients_and_8_window_summaries':True,'raw_waveform_metrics_not_independently_recomputed':True,'terminal_stdout_result_and312_postflight_join':True},'scope':['Six dependent recipes from three recordings; development and outcome-informed, not heldout.','All five known singing/speech recipes crossed the original strict>.51 threshold; the guitar-only excerpt did not. This is clip-level response on these exact recipes.','C4 and C5 preserve equal inserted voice coefficient while accompaniment is halved; recorded projection keeps this damage separate from detector scores.','No interval labels, frame accuracy, vocal absence, natural entry eligibility, separation quality, rendering, production activation or universal accuracy credit.','Observed-process cleanup excludes unobserved descendants; unchanged original supervision scope.'],'numerical_target_imports_cloud_execution_by_reviewer':False}
for p,(stamp,digest) in list(held.items()):
    b=read(p); assert held[p]==(stamp,digest)
out=OUT/'QUALIFIED.json'
body=(json.dumps(output,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
with out.open('xb') as f: f.write(body)
assert out.read_bytes()==body
print(json.dumps({'path':out.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':sha(body),'cases':6,'members':34,'status':output['status']}))
