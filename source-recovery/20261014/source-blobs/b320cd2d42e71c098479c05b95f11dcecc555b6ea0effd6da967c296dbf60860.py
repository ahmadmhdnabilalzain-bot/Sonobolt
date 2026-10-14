"""Finite stdlib audit of the original six-recipe metadata; no target imports."""
import base64, hashlib, io, json, math, pathlib, re, stat, zipfile
ROOT = pathlib.Path('C:/Users/Opera/Projects/DJAI')
ACT = ROOT/'.runtime/constructed-separation-stream-actual-73e1bea75cf2457787f7890612cff9e9'
SRC = ROOT/'.runtime/constructed-separation-quality-preparation/full-writer-successor'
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
begin=[i for i,s in enumerate(lines) if s.startswith('CONSTRUCTED_SEPARATION_METADATA_BEGIN')]
end=[i for i,s in enumerate(lines) if s.startswith('CONSTRUCTED_SEPARATION_METADATA_END')]
assert begin==[1] and end==[len(lines)-1]
start=lines[1].split(); stop=lines[-1].split(); assert start[1:]==stop[1:]
packed=base64.b64decode(''.join(lines[2:-1]),validate=True)
assert len(packed)==int(start[1])==125926 and sha(packed)==start[2]=='585181811b3b0ff733be841a3a1e3b353e57ace562fbadb85b0d0e7f9eedf7f3'
assert packed==read(ACT/'ORIGINAL-METADATA.zip')
assert read(ACT/'SSH.stderr.txt')==b'' and read(ACT/'SSH.EXIT.txt').strip()==b'0'
z=zipfile.ZipFile(io.BytesIO(packed)); names=z.namelist()
assert len(names)==len(set(names))==28 and z.testzip() is None
assert all(not n.startswith('/') and '..' not in pathlib.PurePosixPath(n).parts for n in names)
data={n:z.read(n) for n in names}
assert all(b==read(ACT/'metadata'/n) for n,b in data.items())
assert set(names)=={p.relative_to(ACT/'metadata').as_posix() for p in (ACT/'metadata').rglob('*') if p.is_file()}
assert max(map(len,data.values()))<=16*1024**2 and sum(map(len,data.values()))<=32*1024**2
collection=decode(data['COLLECTION.json']); original={r['archive_member']:r for r in collection['original_records']}
assert len(original)==len(collection['original_records'])==27 and list(original)==names[:-1]
assert not collection['original_omissions'] and collection['counts_not_inferred'] is True
for n,r in original.items():
    matches(data[n],r['original_reference']); physical=r['original_physical']
    assert physical[4]==len(data[n]) and stat.S_ISREG(physical[2]) and physical[3]==1 and len(physical)==8
    assert [v[0] for v in physical[7]]==[str(p) for p in pathlib.PurePosixPath(r['original_reference']['path']).parents]
    assert all(stat.S_ISDIR(v[3]) for v in physical[7])
plan=decode(read(SRC/'payload/COMMAND-MANIFEST.json')); freeze=decode(read(SRC/'payload/SOURCE-FREEZE.json'))
protocol=decode(read(SRC/'payload/PROTOCOL.json'))
guard=decode(data['guard/result.json']); result=decode(data['RESULT.json']); seal=decode(data['INPUTS-SEALED.json'])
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
assert len(freeze['owned_files'])==5 and len(freeze['external_files'])==307
for row in freeze['owned_files']: matches(read(SRC/'payload'/row['path']),row)
for row in freeze['external_files']: matches(read(ROOT/row['path']),row)
for key,base,glob,count in [('production_members','src/djai','*.py',116),('permanent_test_members','tests','*.py',126),('script_members','scripts','*.py',53)]:
    actual=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/base).rglob(glob) if p.is_file())
    assert sorted(freeze[key])==actual and len(actual)==count
production={('/workspaces/djai-engine/'+r['path']):r['sha256'] for r in freeze['external_files'] if r['path'] in freeze['production_members']}
assert len(production)==116 and production==guard['source_hashes_at_launch']
expectedpost={'errors':[],'permanent_members':126,'production_members':116,'rows':312,'script_members':53}
assert collection['source_postflight']==terminal['source_postflight']==expectedpost
assert result['status']=='complete_two_case_diagnostic_only'
assert result['attempted_model_calls']==4 and result['separation_calls']==result['residual_voice_calls']==2
assert result['completed_separations']==result['completed_residual_observations']==2
assert result['render_calls']==0 and result['new_fixture_generation'] is False
assert result['case_order']==plan['case_order']==protocol['case_order']==[c['id'] for c in result['cases']]==[c['id'] for c in seal['cases']]
assert result['source_references']==protocol['sources']
assert all(result[k] is False for k in ('natural_acceptance','vocal_absence_certified','entry_eligible','production_activation'))
assert result['final_full_source_model_input_reproof'] is True and result['reference_metric_controls']['status']=='arithmetic_controls_passed'
assert result['deadline_monotonic']==result['started_monotonic']+600 and result['analysis_deadline_monotonic']==result['started_monotonic']+510
assert seal['status']=='both_original_mixtures_and_reference_views_admitted_before_first_new_model_call'
assert seal['original_started_monotonic']==result['started_monotonic'] and seal['original_deadline_monotonic']==result['deadline_monotonic']
matches(data['INPUTS-SEALED.json'],result['input_seal_reference']); matches(read(SRC/'payload/PROTOCOL.json'),seal['protocol_reference'])
assert seal['original_recipes_reference']==protocol['recipes_seal_reference']
assert seal['voice_model']==freeze['expected_model_manifest'] and len(freeze['model_asset_references'])==23
assert freeze['stem_checkpoint_reference']['sha256']==seal['stem_model']['sha256'] and freeze['stem_checkpoint_reference']['bytes']==seal['stem_model']['bytes']
for leaf,row in seal['voice_model']['assets'].items():
    assert {'path':'/workspaces/djai-engine/models/veracity-svd-audit/'+leaf,**row} in freeze['model_asset_references']
prior=ROOT/'.runtime/residual-six-stream-actual-fc04eeee74b64617882a50dd8788725a-restored-protocol/metadata'
matches(read(prior/'RESULT.json'),protocol['calibration_result_reference']);matches(read(prior/'RECIPES-SEALED.json'),protocol['recipes_seal_reference'])
oldresult=decode(read(prior/'RESULT.json')); oldseal=decode(read(prior/'RECIPES-SEALED.json'))
assert oldresult['construction']==oldseal['construction']==protocol['construction']
lookup={r['id']:r for r in oldresult['cases']}
jobs=[]; rows=[]

def audit_metrics(metrics):
    windows=metrics['windows']; full=metrics['full_window']
    assert metrics['window_count']==metrics['scorable_accompaniment_windows']==metrics['identifiable_projection_windows']==len(windows)==8
    assert metrics['vocal_absence_certified'] is False and metrics['quality_activated'] is False
    assert [(w['start_frame'],w['end_frame']) for w in windows]==[(i*44100,(i+1)*44100) for i in range(8)]
    assert full['sample_values']==705600 and all(w['measurement']['sample_values']==88200 for w in windows)
    for m in [full,*[w['measurement'] for w in windows]]:
        assert m['vocal_absence_certified'] is False and m['quality_activated'] is False
        for key in ('accompaniment_error','no_op_error','zero_output_error'):
            v=m[key];assert v['status']=='measured' and v['ratio']>=0 and math.isfinite(v['ratio'])
            assert v['exact_zero']==(v['ratio']==0)
            if v['ratio']: near(v['db'],10*math.log10(v['ratio']))
            else: assert v['db'] is None
        assert m['beats_noop_and_zero']==(m['accompaniment_error']['ratio']<min(m['no_op_error']['ratio'],1))
        p=m['projection'];assert p['status']=='identifiable_zero_lag_components'
        near(p['alpha_A']-1,p['accompaniment_gain_error']);near(p['alpha_V']**2,p['vocal_component_energy_ratio'])
        near(p['cross_correlation'],m['accompaniment_vocal_dot']/math.sqrt(m['accompaniment_energy']*m['vocal_energy']))
        near(p['relative_determinant'],1-p['cross_correlation']**2)
        assert p['improves_identifiable_vocal_component']==(p['alpha_V']**2<p['no_op_alpha_V']**2)
        near(p['unexplained_residual_ratio']['ratio'],p['unexplained_residual_energy']/(m['accompaniment_energy']+m['vocal_energy']))
    ratios=sorted(w['measurement']['accompaniment_error']['ratio'] for w in windows)
    near(metrics['median_accompaniment_error'],(ratios[3]+ratios[4])/2);near(metrics['worst_accompaniment_error'],ratios[-1])

for c,s,p in zip(result['cases'],seal['cases'],protocol['cases']):
    assert c['status']=='objective_separation_measured' and s['status']=='prepared_originals_verified'
    for k in ('id','recipe','source_reference','derived_clock'): assert c[k]==s[k]==p[k]==lookup[c['id']][k]
    for k,v in s.items():
        if k!='status':assert c[k]==v
    assert c['baseline_voice_artifact']==p['artifact_reference']==lookup[c['id']]['artifact_reference']
    assert c['baseline_voice_summary']==p['summary']==lookup[c['id']]['summary']
    assert c['known_original_recipe_bit_identity'] and c['no_gain_normalization_or_time_fit'] and c['reconstructed_source_sample_identity']
    assert c['new_audio_fixture_generation'] is False and c['detector_change_not_quality_gate'] is True
    for kind,leaf,source,grantkey,mink in [('separation','separation.json',c['source_reference'],'separation_grant_seconds',25),('residual','voice-activity.json',c['accompaniment_reference'],'voice_grant_seconds',5)]:
        refkey=kind+'_artifact'; leafs=[n for n in names if n.startswith('workers/'+c['id']+'-'+kind+'/') and n.endswith('/'+leaf)]
        assert len(leafs)==1; prefix=leafs[0].rsplit('/',1)[0]+'/';jobs.append(prefix)
        a=decode(data[leafs[0]]);status=decode(data[prefix+'job-status.json']);job=decode(data[prefix+'job.json'])
        matches(data[leafs[0]],c[refkey]);assert original[leafs[0]]['original_reference']==c[refkey]
        for k,r in c[kind+'_worker_records'].items():matches(data[prefix+k],r)
        assert not data[prefix+'worker.log']
        assert a['result_path']==c[refkey]['path'] and a['status']==status['status']=='complete'
        assert a['source_sha256']==status['source_sha256']==job['source_sha256']==source['sha256']
        assert job['source']==source['path'] and job['destination']==str(pathlib.PurePosixPath(a['result_path']).parent)
        assert status['request_sha256']==sha(data[prefix+'job.json'])==a['supervision']['request_sha256']
        assert status['result_sha256']==sha(data[leafs[0]]) and status['cleanup_complete'] is a['supervision']['cleanup_complete'] is True
        assert status['cleanup_state']=='verified_observed_identities' and status['implementation_hashes']==a['supervision']['implementation_hashes']==production
        assert status['worker_result_sha256_before_supervisor_fields']==a['supervision']['worker_result_sha256_before_supervisor_fields']
        assert status['resources']==a['resources']==c[kind+'_worker_resources'] and a['resources']['elapsed_seconds']<c[grantkey]
        assert status['limits']=={'timeout_seconds':c[grantkey],'memory_mib':3072,'available_memory_floor_mib':256,'cleanup_seconds':5.0}
        assert mink<=c[grantkey]<510 and a['resources']['peak_process_tree_rss_mib']<3072
        if kind=='separation':
            assert job['segment_seconds']==2 and job['overlap']==.25
            assert a['model']==seal['stem_model'] and a['canonical_frames']==352800 and a['duration_seconds']==8
            assert a['configuration']=={'segment_seconds':2,'overlap':.25,'device':'cpu','threads':2,'weighting':'Hann with 0.001 floor, normalized overlap/add'}
            assert c['canonical_reference']['path']==a['canonical_path'] and c['canonical_reference']['sha256']==a['canonical_sha256']
            assert [t['name'] for t in a['stems']]==['drums','bass','other','vocals']
            for t,r in zip(a['stems'],c['stem_references']):
                assert t['path']==r['path'] and t['sha256']==r['sha256']
                assert (t['frames'],t['sample_rate_hz'],t['channels'],t['time_origin_seconds'],t['normalization_applied'])==(352800,44100,2,0,False)
        else:
            assert a['model']==seal['voice_model'] and a['source_duration_seconds']==8 and a['source_timeline']['frames']==352800
            assert (a['canonical']['frames'],a['canonical']['sample_rate_hz'],a['canonical']['channels'])==(176400,22050,1)
            assert a['configuration']=={'output_chunk_frames':16,'sample_rate_hz':22050,'hop_samples':315,'context_frames':115,'spectrogram_border_frames':57,'smoothing':'56-frame upper median; replicate 28 left/27 right; rank 29','diagnostic_threshold':.51,'comparison':'strictly_greater','silence_shortcut':False}
            assert a['frame_count']==561 and a['frame_centers_seconds']==[i/70 for i in range(561)]
            rawscores=a['raw_scores'];assert a['author_smoothed_scores']==[sorted(rawscores[max(0,min(560,j))] for j in range(i-28,i+28))[28] for i in range(561)]
            for key in ('raw_scores','author_smoothed_scores'):
                scores=a[key];assert len(scores)==561 and all(math.isfinite(v) and 0<=v<=1 for v in scores)
                passing=[i for i,v in enumerate(scores) if v>.51]
                expected={'maximum':max(scores),'strict_author_threshold_pass':bool(passing),'passing_score_frames':len(passing),'all_score_frames':561,'unweighted_fraction':len(passing)/561,'positive_length_score_bin_seconds':sum(max(0.,min(8.,(i+1)/70)-i/70) for i in passing),'not_vocal_duration_or_frame_accuracy':True}
                assert c['residual_summary'][key]==expected
                assert c['detector_maximum_change'][key]==expected['maximum']-c['baseline_voice_summary'][key]['maximum']
    for metrics in [c['reference_measurements'],*c['reference_baselines'].values()]:audit_metrics(metrics)
    rows.append({'id':c['id'],'recipe':c['recipe'],'full_window':c['reference_measurements']['full_window'],'window_measurements':c['reference_measurements']['windows'],'median_error':c['reference_measurements']['median_accompaniment_error'],'worst_error':c['reference_measurements']['worst_accompaniment_error'],'baseline_voice_summary':c['baseline_voice_summary'],'residual_voice_summary':c['residual_summary'],'separation_artifact':c['separation_artifact'],'residual_artifact':c['residual_artifact'],'worker_resources':{k:c[k] for k in ('separation_worker_resources','residual_worker_resources')}})
assert len(set(jobs))==4
output={'schema':'constructed-separation-two-case-independent-qualified-v1','status':'qualified_actual_two_constructed_separation_diagnostics_only','reviewer':'architecture_review','case_count':2,'separations':2,'residual_observations':2,'renders':0,'archive_members':28,'original_records':27,'guard':{k:guard[k] for k in ('status','returncode','output_directory','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib','limits')},'cases':rows,'source_closure':{'rows':312,'owned':5,'external':307,'production':116,'permanent_tests':126,'scripts':53,'all_local_source_rows_reproved':True,'cloud_before_and_after_original_owner_proofs_attributed_to_producer':True,'model_original_references':freeze['model_asset_references'],'model_or_media_bodies_read_locally':False},'input_seal_reference':result['input_seal_reference'],'source_freeze_reference':ref(SRC/'payload/SOURCE-FREEZE.json'),'command_manifest_reference':ref(SRC/'payload/COMMAND-MANIFEST.json'),'operator_reference':ref(SRC/'dispatch_once.py'),'original_metadata_reference':ref(ACT/'ORIGINAL-METADATA.zip'),'original_stdout_reference':ref(ACT/'SSH.stdout.txt'),'original_cloud_records':collection['original_records'],'verified':{'strict_frame_base64_length_hash_zip_crc_exact_members':True,'four_original_jobs_requests_artifacts_sources_cleanup':True,'fixed_original_recipes_and_input_seal':True,'before_inference_order_basis':'Original reviewed source order and seal/result joins, not an independent seal timestamp.','model23_reference_joins':True,'scores561_threshold_upper_median_and_score_bin_summary_recomputed':True,'full_and_8_windows_ratio_log_projection_identity_summary_checks':True,'raw_waveform_metrics_not_independently_recomputed':True,'source312_guard_terminal_footer_joins':True},'scope':['Two development mixtures from known guitar/singing/speech recordings and original fixed recipes; not heldout.','Joint accompaniment error and identifiable zero-lag vocal projection remain separate from detector response.','The residual detector crossing no threshold does not certify voice absence: the Arabic speech residual retains a measurable source-aligned component.','No timing fit, gain normalization, new input generation, rendered mix, natural acceptance, entry eligibility or production activation.','Producer physical ancestry and model/media proof attributed to original cloud records. Reviewer checked local original metadata and source bytes only.','Observed-process cleanup excludes unobserved descendants.'],'numerical_target_imports_cloud_execution_by_reviewer':False}
for p,(stamp,digest) in list(held.items()):
    b=read(p);assert held[p]==(stamp,digest)
body=(json.dumps(output,indent=2,sort_keys=True,allow_nan=False)+'\n').encode();out=OUT/'QUALIFIED.json'
with out.open('xb') as f:f.write(body)
assert out.read_bytes()==body
print(json.dumps({'path':out.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':sha(body),'cases':2,'members':28,'status':output['status']}))
