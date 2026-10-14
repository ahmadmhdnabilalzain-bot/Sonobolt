"""Independent stdlib-only audit of retained eb3 JSON/log metadata; no target imports."""
import hashlib
import io
import json
from pathlib import Path
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[2]
CLOUD = '/workspaces/djai-engine/'
ARCHIVE = ROOT / '.runtime/public-eb3-original-actual-metadata.zip'
PIN = (4523997, '387931d017bb49b843ff33f021eb21c944fa7a0f3fa3f6dafbaba7dad33d0211')
OUT = ROOT / '.runtime/public-eb3-metadata-independent/FAILED-QUALIFIED.json'
held = []

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def stamp(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and not path.is_symlink()
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def hold(path):
    before = stamp(path)
    raw = path.read_bytes()
    assert stamp(path) == before
    held.append((path, before, raw))
    return raw

def local_ref(path, raw):
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(raw), 'sha256': sha(raw)}

raw = hold(ARCHIVE)
assert (len(raw), sha(raw)) == PIN
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    infos = archive.infolist()
    names = [i.filename for i in infos]
    assert len(names) == len(set(names)) == 365 and names[-1] == 'MANIFEST.json'
    assert all(not i.is_dir() and not i.flag_bits & 1 for i in infos)
    bodies = {i.filename: archive.read(i) for i in infos}
    assert all(len(bodies[i.filename]) == i.file_size for i in infos)
manifest = json.loads(bodies['MANIFEST.json'])
assert manifest['schema'] == 'public-eb3-original-metadata-intake-v1'
assert len(manifest['files']) == manifest['collected_leaf_count'] == 364
assert set(names) == set(manifest['files']) | {'MANIFEST.json'}
for name, row in manifest['files'].items():
    assert row['path'] == CLOUD + name
    assert (len(bodies[name]), sha(bodies[name])) == (row['bytes'], row['sha256'])
    physical = row['physical']
    assert len(physical) == 8 and stat.S_ISREG(physical[2]) and physical[3] == 1
    assert physical[4] == row['bytes'] and physical[7]
for edge in manifest['graph_edges']:
    name = edge['to'].removeprefix(CLOUD)
    assert name in manifest['files']
    target = manifest['files'][name]
    for key, value in edge['declared_identity'].items():
        assert key in ('bytes', 'sha256') and target[key] == value
assert len(manifest['graph_edges']) == 1092
assert not manifest['absent_metadata'] and not manifest['invalid_partial_JSON']
assert manifest['media_or_model_bodies_read'] is False
assert manifest['target_imports'] is False and manifest['tests_replayed'] is False

def body(path):
    return bodies[path.removeprefix(CLOUD)]

def data(path):
    return json.loads(body(path))

def ref(path):
    b = body(path)
    return {'path': path, 'bytes': len(b), 'sha256': sha(b)}

base = manifest['evaluation_root'] + '/'
assert base == CLOUD + 'benchmarks/autonomous-mix/evaluation-eb3c8c426e7e4a9a804cb665e91b27e8/'
result = data(base + 'results.json')
assert body(base + 'results.json') == hold(ROOT / '.runtime/PUBLIC-EB3-ORIGINAL-RESULT.json')
protocol = data(base + 'protocol.json')
workers = data(base + 'worker-results.json')
assert result['status'] == 'failed' and result['output_directory'] == base[:-1]
assert result['protocol_sha256'] == sha(body(base + 'protocol.json'))
assert result['cleanup']['cleanup_complete'] is True
assert not result['cleanup']['remaining_observed_pids'] and not result['cleanup']['errors']
assert all(key not in result for key in ('cases', 'worker_results_sha256', 'frozen_inputs_unchanged'))
assert protocol['limits'] == {'timeout_seconds': 600, 'process_tree_rss_mib': 3072, 'available_floor_mib': 256}
assert protocol['code_hashes'] == manifest['current_code_hashes']
assert len(protocol['code_hashes']) == 117 and len(protocol['source_hashes']) == 20
current = {}
for path, expected in protocol['code_hashes'].items():
    b = hold(ROOT / path.removeprefix(CLOUD))
    assert sha(b) == expected
    current[path] = expected
members = sorted(CLOUD + p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
assert len(members) == 116 and members == sorted(CLOUD + p for p in manifest['current_source_members'])
assert set(current) == set(members) | {CLOUD + 'scripts/verify_autonomous_mix.py'}
assert current[CLOUD + 'scripts/verify_autonomous_mix.py'] == '9c77e1070fb0a8c8d1edb36e2004d3d596fa428925c00400a9f1a804b3642ad5'
rows = workers['cases']
assert [r['case'] for r in rows] == ['2-source', '3-source', '20-source']
cases = []
for row, case in zip(rows, protocol['cases']):
    n = len(case['sources'])
    assert case['case'] == row['case']
    expected_command = [CLOUD + '.venv/bin/python', '-m', 'djai', 'create-mix', *case['sources'],
                        '--duration', str(case['duration_seconds']), '--output', base + 'cli-cases/' + case['case']]
    assert row['command'] == expected_command
    for stream in ('stdout', 'stderr'):
        assert sha(body(row[stream + '_path'])) == row[stream + '_sha256']
    saved = data(row['manifest_path'])
    assert data(row['stdout_path']) == saved
    assert sha(body(row['manifest_path'])) == row['manifest_sha256']
    prefix = base + 'cli-cases/' + row['case'] + '/'
    controls = [CLOUD + name for name in names if (CLOUD + name).startswith(prefix) and name.endswith('/controller-result.json')]
    assert len(controls) == 1
    cp = controls[0]
    ctrl = data(cp)
    lp = ctrl['worker_launch_path']
    launch = data(lp)
    execution = launch['execution']
    assert sha(body(lp)) == ctrl['worker_launch_sha256']
    assert ctrl['limits'] == {'timeout_seconds': 600, 'memory_mib': 3072, 'available_memory_floor_mib': 256}
    assert ctrl['cleanup_complete'] is True and ctrl['cleanup_state'] == 'verified'
    assert execution['deadline_monotonic'] == execution['started_monotonic'] + 600
    assert execution['memory_mib'] == 3072 and execution['available_floor_mib'] == 256
    assert launch['paths'] == case['sources'] and launch['duration_seconds'] == case['duration_seconds']
    assert launch['instructions'] is None
    assert execution['worker_root'] == launch['output_root']
    assert [s['path'] for s in execution['source_identities']] == case['sources']
    assert all(s['sha256'] == protocol['source_hashes'][s['path']] for s in execution['source_identities'])
    source_rows = execution['implementation']['source_inventory']
    assert len(source_rows) == 116
    assert {s['path']: s['sha256'] for s in source_rows} == {p: current[p] for p in members}
    summary = {'case': row['case'], 'status': row['status'], 'validation_status': row['validation_status'],
               'returncode': row['returncode'], 'elapsed_seconds': row['elapsed_seconds'],
               'controller_resources': ctrl['resources'], 'controller_reference': ref(cp),
               'launch_reference': ref(lp), 'result_reference': ref(row['manifest_path']),
               'stdout_reference': ref(row['stdout_path']), 'stderr_reference': ref(row['stderr_path']),
               'completed_analyses': ctrl['completed_analyses'], 'cleanup_complete': True,
               'source_and_launch_identity_metadata_cross_checked': True}
    if n in (2, 3):
        assert row['status'] == row['validation_status'] == ctrl['status'] == 'complete' and row['returncode'] == 0
        assert row['actual_frames'] == row['requested_frames'] == round(case['duration_seconds'] * 44100)
        assert row['sample_rate_hz'] == 44100 and row['channels'] == 2
        assert row['planned_source_count'] == row['prepared_source_count'] == n
        assert row['gain_application_count'] == 1 and row['minimum_one_second_or_final_partial_rms'] > .0001
        assert row['actual_sample_peak'] < .891252
        checks = row['actual_source_carrier_checks']
        assert len(checks) == n and all(c['peak_power_over_background_median'] > 100 for c in checks)
        assert row['output_sha256'] == saved['render']['output_sha256']
        assert len(saved['map_paths']) == len(saved['automatic_analysis']) == n
        for entry, observed in zip(saved['automatic_analysis'], row['public_execution']['automatic_analysis']):
            closure = entry['closure']
            record = data(closure['manifest_path'])
            report = data(closure['map_path'])
            assert record['status'] == 'partial' and record['full_music_understanding'] is False
            assert report['processing']['full_music_understanding'] is False
            assert record['branches'] == report['processing']['automatic_branches']
            assert {b['name']: b['status'] for b in record['branches']} == observed['branch_statuses']
            assert len(record['branches']) == 7 and all(b['status'] == 'complete' for b in record['branches'])
            assert record['limits']['deadline_monotonic'] == execution['deadline_monotonic']
        summary.update(recorded_waveform_checks={k: row[k] for k in ('actual_frames', 'sample_rate_hz', 'channels',
            'actual_sample_peak', 'minimum_one_second_or_final_partial_rms', 'gain_application_count',
            'actual_source_carrier_checks', 'output_sha256')},
            branch_statuses='All seven branches completed for each source; reports retain partial/unknown understanding.',
            waveform_scope='Producer checks reached and recorded under pinned verifier. No reviewer PCM read/remeasurement.')
    else:
        assert row['status'] == row['validation_status'] == ctrl['status'] == 'failed' and row['returncode'] == 2
        assert saved['failed_at_stage'] == 'analyzing' and saved['completed_analyses'] == ctrl['completed_analyses'] == 13
        assert len(saved['map_paths']) == len(saved['automatic_analysis']) == 13
        assert 'render' not in saved and 'planning' not in saved
        assert 'No space left on device' in saved['error']['message']
        summary.update(error=saved['error'], unreached='20-source planning/render/export and full-three-case terminal validation.')
    cases.append(summary)

job = next(CLOUD + n for n in names if n.endswith('job-724b46b03a9149ba82e5366aa9842729/job.json'))
js = job.replace('/job.json', '/job-status.json')
log = job.replace('/job.json', '/worker.log')
job_data, job_status = data(job), data(js)
assert job_data['source'] == base + 'sources/synthetic-14.wav'
assert job_data['source_sha256'] == protocol['source_hashes'][job_data['source']]
assert job_status['status'] == 'failed' and job_status['cleanup_complete'] is True
assert job_status['invalid_result_cleanup_complete'] is True
assert 'No space left on device' in job_status['error'] and b'No space left on device' in body(log)
assert 'Basic Pitch canonical decode failed' in job_status['error']

report = {'schema': 'public-eb3-original-partial-run-independent-qualification-v1',
    'status': 'qualified_original_failure_with_two_completed_synthetic_cases_not_full_public_acceptance',
    'archive_reference': local_ref(ARCHIVE, raw),
    'manifest_reference': {'archive_member': 'MANIFEST.json', 'bytes': len(bodies['MANIFEST.json']), 'sha256': sha(bodies['MANIFEST.json'])},
    'archive_checks': {'members': 365, 'metadata_payloads': 364, 'full_CRC_size_SHA': True,
                       'declared_metadata_edges_rechecked': 1092, 'excluded_external_or_media_references': len(manifest['excluded_references'])},
    'original_result_reference': ref(base + 'results.json'), 'original_result': result,
    'protocol_reference': ref(base + 'protocol.json'), 'worker_results_reference': ref(base + 'worker-results.json'),
    'source_audit': {'source_count': 116, 'verifier_reference': manifest['verifier_reference'],
        'current117_digest': manifest['current_inventory_digest'], 'all_local_current_bytes_match_collection_and_protocol': True,
        'all_three_launch116_and_source_hash_metadata_equal_protocol': True,
        'scope': 'Independent metadata comparison; Linux physical tuples are producer/collector records, not local live reproof.'},
    'cases': cases,
    'failure': {'cause': 'ENOSPC reported by FFmpeg writing Basic Pitch native-mono.wav for source14; propagated as WorkerFatalError then FatalAnalysisError.',
        'request_reference': ref(job), 'status_reference': ref(js), 'worker_log_reference': ref(log),
        'worker_limits': job_status['limits'], 'worker_resources': job_status['resources'],
        'worker_cleanup_complete': True, 'invalid_result_cleanup_complete': True,
        'not_established': 'Free-space capacity and root filesystem usage are root observations, not recomputed here; no claim that storage recovery alone ensures20-source success.'},
    'omissions_preserved': ['Outer failed result has no cases, worker_results_sha256, or frozen_inputs_unchanged; none backfilled.',
        'No full-run final artifact sweep or complete producer summary earned after the20-source failure.'],
    'scope': 'Metadata-only independent qualification of actual synthetic public CLI/controller execution and reached pinned-verifier observations; no PCM/media/model reads or reexecution.',
    'non_claims': ['No complete2/3/20 acceptance.', 'No natural music, beat/downbeat accuracy, instrumental intro, vocal nonoverlap, artistic quality, activation or merge acceptance.',
        'Per-case measured waveform observations are preserved producer evidence, not fresh reviewer measurements.', 'Historical/current physical ownership is not reconstructed from copied metadata.'],
    'reviewer': 'audio_features', 'reviewer_authorship_scope': 'Reviewer authored the earlier collector basis and deadline one-line source proposal; this is independent outcome/metadata audit, not independent authorship of those sources.'}
assert sorted(CLOUD + p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py')) == members
for p, s, b in held:
    assert stamp(p) == s and p.read_bytes() == b and stamp(p) == s
receipt = (json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + '\n').encode()
with OUT.open('xb') as f:
    f.write(receipt)
assert OUT.read_bytes() == receipt
print(json.dumps({'path': str(OUT), 'bytes': len(receipt), 'sha256': sha(receipt)}))
