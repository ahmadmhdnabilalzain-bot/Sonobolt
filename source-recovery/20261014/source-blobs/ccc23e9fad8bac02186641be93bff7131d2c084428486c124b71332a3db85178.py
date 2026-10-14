"""Independent stdlib-only metadata qualification; never imports the target."""
from pathlib import Path
import hashlib
import io
import json
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CLOUD = '/workspaces/djai-engine/'
GID = '70b4ae1734e744c095d8d833f97d03a0'
PREFIX = '.runtime/verification/guarded-' + GID + '/'
FAMILY = ROOT/'development/jamalt-pyin-current116-pair-successor'
HELD = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def physical(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and not path.is_symlink()
    return (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read(path):
    path = Path(path)
    if path not in HELD:
        original = physical(path)
        raw = path.read_bytes()
        assert physical(path) == original
        HELD[path] = (raw, original)
    return HELD[path][0]


def ref(path):
    raw = read(path)
    return dict(path=Path(path).relative_to(ROOT).as_posix(), bytes=len(raw), sha256=sha(raw))


def load(path):
    return json.loads(read(path))


def core(row):
    return {k: row[k] for k in ('path', 'bytes', 'sha256')}


def local(cloud):
    assert cloud.startswith(CLOUD) and '..' not in Path(cloud).parts
    return HERE/cloud[len(CLOUD):]


def main():
    archive_path = ROOT/'.runtime/jamalt-current116-pair70b4-metadata.zip'
    archive_ref = ref(archive_path)
    assert archive_ref['bytes'] == 5259182
    assert archive_ref['sha256'] == 'fc0c89fb8b753a8493a330d3bb501be4974dd107af1f3de9578918c94deec08e'
    manifest = load(HERE/'MANIFEST.json')
    files = manifest['files']
    assert len(files) == manifest['collected_leaf_count'] == 43
    assert manifest['schema'] == 'jamalt-current116-fixed-word-pair-metadata-intake-v1'
    with zipfile.ZipFile(io.BytesIO(read(archive_path))) as z:
        assert len(z.infolist()) == 44 and len(set(z.namelist())) == 44
        assert set(z.namelist()) == set(files) | {'MANIFEST.json'}
        for info in z.infolist():
            assert not info.flag_bits & 1 and info.file_size <= 16*1024**2
            payload = z.read(info)  # Includes CRC verification; no extraction.
            assert payload == read(HERE/info.filename)
            if info.filename != 'MANIFEST.json':
                row = files[info.filename]
                assert row['path'] == CLOUD + info.filename
                assert (len(payload), sha(payload)) == (row['bytes'], row['sha256'])
    assert manifest['absent_metadata'] == []
    assert manifest['grant_association_problem'] is None
    assert manifest['summary_association_problem'] is None
    assert manifest['json_parse_failures_preserved_raw'] == {}
    assert manifest['reference_graph_has_no_missing_followed_leaves'] is True
    assert manifest['publisher_annotation_bodies_read'] is False
    assert manifest['media_or_model_asset_bodies_read'] is False
    assert not any('reference-admission.json' in name for name in files)
    edges = manifest['graph_edges']
    for edge in edges:
        name = edge['to'][len(CLOUD):]
        assert edge['to'].startswith(CLOUD) and name in files
        for key, value in edge['declared_identity'].items():
            assert files[name][key] == value

    freeze_ref = ref(FAMILY/'SOURCE-FREEZE.json')
    assert (freeze_ref['bytes'], freeze_ref['sha256']) == (80122, '0958a05163e878dd24a03400ca60279c316bb45e80b6536fda64ecbac8e4de32')
    freeze = load(FAMILY/'SOURCE-FREEZE.json')
    rows = freeze['owned_files'] + freeze['external_files']
    assert len(rows) == 381 and len({row['path'] for row in rows}) == 381
    source = {}
    for row in rows:
        assert ref(ROOT/row['path']) == core(row)
        if row['path'] in freeze['production_members']:
            source[CLOUD+row['path']] = row['sha256']
    assert len(source) == 116
    assert freeze['production_members'] == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
    assert freeze['permanent_test_members'] == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    assert len(freeze['permanent_test_members']) == 125
    command = load(FAMILY/'COMMAND-MANIFEST.json')
    protocol = load(ROOT/command['fixed_protocol']['reference']['path'])
    sources = [{'path':CLOUD+r['path_relative_to_project'], 'bytes':r['bytes'], 'sha256':r['sha256']} for r in protocol['source_rows']]
    assert protocol['duration_seconds'] == 60 and protocol['maximum_renders'] == 2

    guard = load(HERE/PREFIX/'result.json')
    grant = load(HERE/PREFIX/'launcher-grant.json')
    summary = load(HERE/PREFIX/'worker/summary.json')
    records = {name: core(files[PREFIX+path]) for name,path in {
        'guard':'result.json','stdout':'stdout.txt','stderr':'stderr.txt',
        'grant':'launcher-grant.json','summary':'worker/summary.json',
        'request':'worker/request.json','protocol':'worker/protocol.json'}.items()}
    assert (records['guard']['bytes'],records['guard']['sha256']) == (15721,'da02d3f4a031ed14d33c439d37cda7d76c263a14b01c270500d0cf00978531b4')
    assert guard['status'] == 'failed' and guard['returncode'] == 2
    assert guard['source_hashes_at_launch'] == source
    missing = [k for k in ('stdout_sha256','stderr_sha256','source_inventory_unchanged') if k not in guard]
    assert len(missing) == 3
    assert not read(local(records['stdout']['path'])) and not read(local(records['stderr']['path']))
    assert guard['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert guard['supervisor_grant'] == records['grant']
    child = [CLOUD+'.venv/bin/python',CLOUD+'development/jamalt-pyin-current116-pair-successor/child_candidate.py']
    assert guard['command'] == child+['--grant',records['grant']['path'],'--sha256',records['grant']['sha256']]
    assert grant['jam_supervisor']['command'] == child
    assert grant['jam_supervisor']['source_hashes'] == source
    execution = grant['execution']
    assert execution['deadline_monotonic'] == execution['started_monotonic']+600
    assert execution['memory_mib'] == 3072 and execution['available_floor_mib'] == 256
    assert grant['paths'] == [r['path'] for r in sources]
    assert grant['duration_seconds'] == 60 and grant['instructions'] is None
    assert execution['source_identities'] == [{'path':r['path'],'size':r['bytes'],'sha256':r['sha256']} for r in sources]
    inventory = execution['implementation']['source_inventory']
    assert len(inventory) == 116 and {r['path']:r['sha256'] for r in inventory} == source
    assert summary['status'] == 'failed' and summary['evaluated_transitions'] == 0
    assert summary['scores'] == summary['prediction_references'] == {}
    assert summary['source_rows'] == sources and len(summary['analysis_paths']) == 1

    maps = []
    jobs = []
    for p in sorted((HERE/PREFIX/'worker/analysis').glob('automatic-map-*/result.json')):
        value = load(p)
        assert value['source_sha256'] in [r['sha256'] for r in sources]
        assert value['orchestrator_sha256'] == source[CLOUD+'src/djai/automatic_analysis.py']
        bs = []
        for branch in value['branches']:
            row = {k:branch[k] for k in ('name','status','timeout_seconds','reason') if k in branch}
            if 'result_path' in branch:
                name = branch['result_path'][len(CLOUD):]
                assert files[name]['sha256'] == branch['artifact_sha256']
                row['result_reference'] = core(files[name])
            bs.append(row)
        if 'map_path' in value:
            assert value['map_path'] == summary['analysis_paths'][0]
            assert files[value['map_path'][len(CLOUD):]]['sha256'] == value['map_sha256']
        maps.append({'reference':core(files[p.relative_to(HERE).as_posix()]),'status':value['status'],'source_sha256':value['source_sha256'],'branches':bs,'full_music_understanding':value['full_music_understanding']})
    for p in sorted((HERE/PREFIX/'worker/analysis').rglob('job-status.json')):
        value = load(p); request = load(p.with_name('job.json'))
        assert value['implementation_hashes'] == source
        assert value['request_sha256'] == sha(read(p.with_name('job.json')))
        assert value['source_sha256'] == request['source_sha256']
        assert value['source_sha256'] in [r['sha256'] for r in sources]
        assert value['cleanup_complete'] is True
        assert value['limits']['memory_mib'] == 3072 and value['limits']['available_memory_floor_mib'] == 256
        if value['status'] == 'complete':
            siblings=[q for q in p.parent.glob('*.json') if sha(read(q)) == value['result_sha256']]
            assert len(siblings) == 1
        jobs.append({'job_id':p.parent.name,'status_reference':core(files[p.relative_to(HERE).as_posix()]),'request_reference':core(files[p.with_name('job.json').relative_to(HERE).as_posix()]),'source_sha256':value['source_sha256'],'status':value['status'],'limits':value['limits'],'resources':value['resources'],'cleanup_complete':value['cleanup_complete'],'cleanup_state':value['cleanup_state'],'error_type':value.get('error_type'),'error':value.get('error')})
    failed = [j for j in jobs if j['status']=='failed']
    assert len(jobs)==9 and len(failed)==1 and failed[0]['job_id']=='job-6bfb74dfee47419f9708b3db14552eb0'
    assert failed[0]['error_type']=='WorkerResourceError' and failed[0]['error']=='Worker exceeded its time budget.'
    assert failed[0]['resources']['elapsed_seconds'] > failed[0]['limits']['timeout_seconds']
    adapter_source = read(ROOT/'src/djai/automatic_analysis.py').decode()
    separator_source = read(ROOT/'src/djai/separation.py').decode()
    assert "model='hdemucs'" in adapter_source
    assert "module='djai.stems_worker'" in separator_source
    failed_request = load(local(failed[0]['request_reference']['path']))
    assert failed_request['segment_seconds']==2 and failed_request['overlap']==0.25
    progress_path=local(failed[0]['request_reference']['path']).with_name('worker-progress.json')
    progress=load(progress_path)
    failed[0]['selected_model']='hdemucs'
    failed[0]['worker_module']='djai.stems_worker'
    failed[0]['module_association_scope']='Saved request segment_seconds2/overlap0.25 plus exact canonical LocalAdapters/separation source dispatch; no command field invented in job-status.'
    failed[0]['last_saved_progress']=progress
    failed[0]['progress_reference']=core(files[progress_path.relative_to(HERE).as_posix()])
    pitch_path = next((HERE/PREFIX/'worker/analysis').rglob('pitch.json'))
    pitch = load(pitch_path); recurrence = pitch['recurrence_execution']
    assert pitch['status']=='complete' and recurrence['backend']=='exact_floor_viterbi'
    assert [recurrence[k] for k in ('fastpath_calls','fallback_calls','silent_core_count')] == [28,0,0]
    assert recurrence['natural_pitch_accuracy_verified'] is False
    first = next(m for m in maps if m['source_sha256']==sources[0]['sha256'])
    second = next(m for m in maps if m['source_sha256']==sources[1]['sha256'])
    assert first['status']=='partial' and second['status']=='failed'
    assert {b['name']:b['status'] for b in first['branches']} == {'dedicated_voice':'complete','sound_candidates':'complete','lyrics':'complete','stems':'deferred_budget','sections':'dependency_unavailable','pitch':'complete','notes':'complete'}
    assert {b['name']:b['status'] for b in second['branches']} == {'dedicated_voice':'complete','sound_candidates':'complete','lyrics':'complete','stems':'pending'}

    output = {'schema':'jamalt-current116-natural-pair381-failed-actual-independent-qualification-v1','status':'qualified_failed_original_attempt_not_acceptance','reviewer':'audio_features','guard_id':GID,
        'archive_reference':archive_ref,'intake_manifest_reference':ref(HERE/'MANIFEST.json'),'review_script_reference':ref(Path(__file__)),
        'source_freeze_reference':freeze_ref,'command_manifest_reference':ref(FAMILY/'COMMAND-MANIFEST.json'),
        'source_review_reference':ref(ROOT/'.runtime/jamalt-current116-pair-independent/FINAL381-CLOSURE-REVIEW.json'),
        'collector_review_reference':ref(ROOT/'.runtime/jamalt-current116-pair-independent/COLLECTOR-CONTAINERS-SUCCESSOR-REVIEW.json'),
        'original_cloud_records':records,
        'outcome':{'producer_guard_status':guard['status'],'producer_child_returncode':guard['returncode'],'guard_error':guard['error'],'summary_status':summary['status'],'summary_error':summary['error'],'evaluated_transitions':0,'prediction_references':{},'scores':{},'saved_analysis_maps':summary['analysis_paths'],'outer_elapsed_seconds':guard['elapsed_seconds'],'outer_peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib'],'outer_minimum_sampled_available_memory_mib':guard['minimum_sampled_available_memory_mib'],'limits':guard['limits']},
        'maps':maps,'jobs':jobs,'failed_worker':failed[0],
        'first_source_pitch':{'reference':core(files[pitch_path.relative_to(HERE).as_posix()]),'status':pitch['status'],'recurrence':{k:recurrence[k] for k in ('backend','fastpath_calls','fallback_calls','silent_core_count','frontend_calls','installed_globals_unchanged','natural_pitch_accuracy_verified')},'source_sha256':pitch['source_sha256'],'canonical_frames':pitch['canonical_frames'],'saved_frame_rows':len(pitch['frames']),'window_count':len(pitch['windows'])},
        'verified_scope':{'archive_members':44,'literal_metadata_payloads':43,'reference_graph_edges':len(edges),'all_archive_payload_crc_bytes_sha_and_local_original_stamps':True,'source_rows':381,'current_production_members':116,'permanent_test_members':125,'guard_launch_source_mapping_exact':True,'job_implementation_mappings_exact':9,'media_or_annotations_or_models_read':False,'target_imports_or_numerical_recomputation':False,'original_Linux_physical_fields':'Retained original collector/producer declarations; local hashes verified independently, not claimed as fresh Linux lstat observations.'},
        'failed_producer_omissions':{'absent_original_fields':missing,'original_fields_backfilled':False,'empty_stream_digests':'Collection-time digest association only; not original producer stream-digest proof.'},
        'parent_observed_evidence':{'SSH_session':8635,'parent_exit_code':1,'fresh_cloud_source381_postflight_exit_code':0,'attribution':'Parent report only, kept separate from original failed producer fields.'},
        'interpretation':['First source reached a saved partial analysis map: voice/sound/lyrics/pitch/notes completed, stems deferred for startup allowance and sections unavailable. It did not establish complete music understanding.','The earlier first-source pitch timeout did not recur: current pitch completed within its own49.332-second allowance, recording28 exact fast calls. This is execution evidence, not pitch accuracy.','Second source reached completed voice/sound/lyrics workers, then the hdemucs stems branch (djai.stems_worker, segment_seconds2/overlap0.25) exhausted its54.00672935550017-second subgrant. Its map preserves branch status pending while job-status establishes failure and verified observed-process cleanup. Last saved progress reported102.0 of233.63321995464852 seconds processed; this is a saved progress observation, not a full-coverage or speed projection.','Outer350.60683609299986 seconds is below600; the immediate observed failure is the stems worker subgrant, not an observed outer600-second overrun or memory-limit failure.','No baseline/selected rendered pair, lyric-reference scoring, or evaluated transition was reached. Empty score/prediction fields must remain empty.'],
        'not_earned':['Natural two-song completion','Pair selection or word-protection acceptance','Baseline/selected waveform rendering or comparison','Musical quality, Arabic music understanding, separation quality, activation or merge']}
    for path,(raw,original) in HELD.items():
        assert path.read_bytes()==raw and physical(path)==original
    assert freeze['production_members']==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
    assert freeze['permanent_test_members']==sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    output['verified_scope']['local_original_leaves_reproved']=len(HELD)
    raw=(json.dumps(output,indent=2,allow_nan=False)+'\n').encode()
    destination=HERE/'FAILED-QUALIFIED.json'
    with destination.open('xb') as stream: stream.write(raw)
    print(json.dumps({'path':str(destination),'bytes':len(raw),'sha256':sha(raw),'failed_job':failed[0]['job_id'],'metadata_payloads':43,'source_rows':381}))


if __name__=='__main__':
    main()
