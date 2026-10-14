"""Stdlib-only audit of retained synthetic public CLI metadata; no engine imports."""
import ast
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[2]
CLOUD = '/workspaces/djai-engine/'
BASE = '/tmp/djai-autonomous-mix/evaluation-88087d958a4a4b2492afd186a26d14d3/'
ARCHIVE = ROOT / '.runtime/public-88087-original-actual-metadata.zip'
ARCHIVE_PIN = (6795608, '004644f5c31958bb75f83010c45ac8262c8e0c824f478e82b5972892b51ec340')
RESULT_PATH = ROOT / '.runtime/PUBLIC-88087-ORIGINAL-RESULT.json'
RESULT_PIN = (146138, '0289aea114775e8fc6864858d2b39483e0cd787deece7f4c0368ff8b53a785ce')
OUT = Path(__file__).with_name('QUALIFIED.json')
VERIFIER = CLOUD + '.runtime/verify_autonomous_mix_tmp.py'
VERIFIER_SHA = 'a29764e2b6bf8a24f5e408c9671f2305cc1f696ce452bf00ad885413319f3edb'
INVENTORY_SHA = '227b2e4bc9a1e9402aaf12e4474ab714a01d946e9855366db3d71b7852ffe3a8'
held = []


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def fields(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def parents(path):
    result = []
    for p in path.parents:
        s = p.lstat()
        assert stat.S_ISDIR(s.st_mode) and not p.is_symlink()
        result.append((str(p), s.st_dev, s.st_ino, s.st_mode))
    return tuple(result)


def read(path):
    before = fields(path.lstat())
    chain = parents(path)
    assert stat.S_ISREG(before[2]) and before[3] == 1 and not path.is_symlink()
    with path.open('rb') as f:
        first = fields(os.fstat(f.fileno()))
        assert first[:6] == before[:6]
        raw = f.read()
        assert fields(os.fstat(f.fileno())) == first
    assert len(raw) == before[4] and fields(path.lstat()) == before and parents(path) == chain
    return (path, before, chain, raw)


def hold(path):
    row = read(path)
    held.append(row)
    return row[3]


def local_ref(path, raw):
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(raw), 'sha256': sha(raw)}


raw = hold(ARCHIVE)
assert (len(raw), sha(raw)) == ARCHIVE_PIN
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    infos = archive.infolist()
    names = [i.filename for i in infos]
    assert len(names) == len(set(names)) == 513 and names[-1] == 'MANIFEST.json'
    assert all(not i.is_dir() and not i.flag_bits & 1 and not PurePosixPath(i.filename).is_absolute()
               and '..' not in PurePosixPath(i.filename).parts and '\\' not in i.filename for i in infos)
    assert all(i.file_size <= 16 * 1024**2 for i in infos)
    assert sum(i.file_size for i in infos) <= 64 * 1024**2
    bodies = {i.filename: archive.read(i) for i in infos}  # ZipFile checks every CRC.
    assert all(len(bodies[i.filename]) == i.file_size for i in infos)
manifest = json.loads(bodies['MANIFEST.json'])
assert manifest['schema'] == 'public-88087-original-metadata-intake-v1'
assert manifest['evaluation_root'] + '/' == BASE
assert len(manifest['files']) == manifest['collected_leaf_count'] == 512
assert set(names) == set(manifest['files']) | {'MANIFEST.json'}
for name, row in manifest['files'].items():
    assert row['path'] == BASE + name
    assert (len(bodies[name]), sha(bodies[name])) == (row['bytes'], row['sha256'])
    physical = row['physical']
    assert len(physical) == 8 and stat.S_ISREG(physical[2]) and physical[3] == 1
    assert physical[4] == row['bytes'] and physical[7]
    assert name.endswith(('.json', '.txt', '.log'))
for edge in manifest['graph_edges']:
    assert edge['to'].startswith(BASE)
    target = manifest['files'][edge['to'][len(BASE):]]
    for key, value in edge['declared_identity'].items():
        assert key in ('bytes', 'sha256') and target[key] == value
assert len(manifest['graph_edges']) == 1931
assert not manifest['absent_metadata'] and not manifest['invalid_partial_JSON']
assert manifest['media_or_model_bodies_read'] is False
assert manifest['target_imports'] is False and manifest['tests_replayed'] is False
assert manifest['producer_fields_unmodified'] is True


def body(path):
    assert path.startswith(BASE)
    return bodies[path[len(BASE):]]


def data(path):
    return json.loads(body(path))


def ref(path):
    b = body(path)
    return {'path': path, 'bytes': len(b), 'sha256': sha(b)}


result = data(BASE + 'results.json')
original = hold(RESULT_PATH)
assert (len(original), sha(original)) == RESULT_PIN and body(BASE + 'results.json') == original
protocol = data(BASE + 'protocol.json')
workers = data(BASE + 'worker-results.json')
assert result['status'] == 'complete' and result['output_directory'] == BASE[:-1]
assert result['protocol_sha256'] == sha(body(BASE + 'protocol.json'))
assert result['worker_results_sha256'] == sha(body(BASE + 'worker-results.json'))
assert result['cases'] == workers['cases'] and result['frozen_inputs_unchanged'] is True
assert result['cleanup']['cleanup_complete'] is True
assert not result['cleanup']['alive_before_cleanup'] and not result['cleanup']['remaining_observed_pids']
assert not result['cleanup']['errors'] and result['cleanup']['observed_process_count'] == 351
assert result['elapsed_seconds'] < 600 and result['peak_process_tree_rss_mib'] <= 3072
assert result['minimum_available_memory_mib'] >= 256
assert protocol['status'] == 'frozen_before_execution'
assert protocol['limits'] == {'timeout_seconds': 600, 'process_tree_rss_mib': 3072, 'available_floor_mib': 256}
assert protocol['code_hashes'] == protocol['archived_code_hashes'] == manifest['current_code_hashes']
assert len(protocol['code_hashes']) == 117 and len(protocol['source_hashes']) == 20
assert manifest['current_inventory_digest'] == INVENTORY_SHA == sha(encode(protocol['code_hashes']))
assert manifest['producer_field_presence'] == {'cases': True, 'frozen_inputs_unchanged': True, 'worker_results_sha256': True}
current = {}
for path, expected in protocol['code_hashes'].items():
    assert path.startswith(CLOUD)
    b = hold(ROOT / path[len(CLOUD):])
    assert sha(b) == expected
    current[path] = expected
members = sorted(CLOUD + p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
assert len(members) == 116 and members == sorted(CLOUD + p for p in manifest['current_source_members'])
assert set(current) == set(members) | {VERIFIER} and current[VERIFIER] == VERIFIER_SHA
collection = {r['path']: r for r in manifest['collection_inputs']}
assert len(collection) == len(manifest['collection_inputs'])
for path, expected in current.items():
    assert collection[path]['sha256'] == expected
collector_path = ROOT / '.runtime/collect_public_88087_metadata.py'
collector_raw = hold(collector_path)
assert (len(collector_raw), sha(collector_raw)) == (18005, '87ea92c33105d73705986a026fbe48ac6daf87fc6e72810f17836cc1168e0ba9')
assert collection[CLOUD + collector_path.relative_to(ROOT).as_posix()]['sha256'] == sha(collector_raw)
assert all(collection[row['path']] == row for row in manifest['files'].values())

# Only parse constant policy declarations; never import production code.
tree = ast.parse(hold(ROOT / 'src/djai/automatic_analysis.py').decode('utf-8'))
policies = {}
for node in tree.body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        if node.targets[0].id in ('POLICY', 'PAIR_QUEUE_POLICY'):
            policies[node.targets[0].id] = ast.literal_eval(node.value)
assert set(policies) == {'POLICY', 'PAIR_QUEUE_POLICY'}
branch_names = ['dedicated_voice', 'sound_candidates', 'lyrics', 'stems', 'sections', 'pitch', 'notes']
rows = workers['cases']
assert [r['case'] for r in rows] == ['2-source', '3-source', '20-source']
assert [(c['case'], len(c['sources']), c['duration_seconds']) for c in protocol['cases']] == [
    ('2-source', 2, 12.123), ('3-source', 3, 18.321), ('20-source', 20, 120.456)]
cases = []
artifact_metadata_checks = 0
artifact_declaration_only = set()
all_branch_counts = Counter()
for row, case in zip(rows, protocol['cases']):
    n = len(case['sources'])
    assert case['case'] == row['case']
    assert case['sources'] == [BASE + f'sources/synthetic-{i:02d}.wav' for i in range(1, n + 1)]
    expected_command = [CLOUD + '.venv/bin/python', '-m', 'djai', 'create-mix', *case['sources'],
                        '--duration', str(case['duration_seconds']), '--output', BASE + 'cli-cases/' + case['case']]
    assert row['command'] == expected_command
    for stream in ('stdout', 'stderr'):
        assert sha(body(row[stream + '_path'])) == row[stream + '_sha256']
    saved = data(row['manifest_path'])
    assert data(row['stdout_path']) == saved
    assert sha(body(row['manifest_path'])) == row['manifest_sha256']
    public = row['public_execution']
    cp = public['controller_manifest_path']
    ctrl = data(cp)
    lp = ctrl['worker_launch_path']
    launch = data(lp)
    execution = launch['execution']
    assert sha(body(cp)) == public['controller_manifest_sha256']
    assert lp == public['worker_launch_path'] and sha(body(lp)) == ctrl['worker_launch_sha256'] == public['worker_launch_sha256']
    assert ctrl['limits'] == {'timeout_seconds': 600, 'memory_mib': 3072, 'available_memory_floor_mib': 256}
    assert ctrl['cleanup_complete'] is True and ctrl['cleanup_state'] == 'verified' and public['cleanup_complete'] is True
    assert ctrl['resources'] == public['controller_resources']
    assert ctrl['resources']['elapsed_seconds'] < 600 and ctrl['resources']['peak_process_tree_rss_mib'] <= 3072
    assert execution['deadline_monotonic'] == execution['started_monotonic'] + 600
    assert execution['memory_mib'] == 3072 and execution['available_floor_mib'] == 256
    assert launch['paths'] == case['sources'] and launch['duration_seconds'] == case['duration_seconds']
    assert launch['instructions'] is None and execution['worker_root'] == launch['output_root']
    assert [s['path'] for s in execution['source_identities']] == case['sources']
    assert all(s['sha256'] == protocol['source_hashes'][s['path']] for s in execution['source_identities'])
    source_rows = execution['implementation']['source_inventory']
    assert len(source_rows) == 116
    assert {s['path']: s['sha256'] for s in source_rows} == {p: current[p] for p in members}
    assert row['status'] == row['validation_status'] == ctrl['status'] == saved['status'] == 'complete'
    assert row['returncode'] == ctrl['returncode'] == 0 and ctrl['completed_analyses'] == n
    assert row['actual_frames'] == row['requested_frames'] == round(case['duration_seconds'] * 44100)
    assert row['sample_rate_hz'] == 44100 and row['channels'] == 2
    assert row['planned_source_count'] == row['prepared_source_count'] == n
    assert row['gain_application_count'] == saved['render']['gain_application_count'] == 1
    assert row['minimum_one_second_or_final_partial_rms'] > .0001
    assert row['actual_sample_peak'] <= 10**(-1/20) + 1e-6
    assert row['output_sha256'] == saved['render']['output_sha256'] == ctrl['output_sha256']
    assert saved['render']['path'] == ctrl['output_path']
    assert len(saved['map_paths']) == len(saved['automatic_analysis']) == n
    request = data(saved['request_path'])
    planning = data(saved['planning_path'])
    assert planning == saved['planning']
    tracks = planning['plan']['tracks']
    assert len(tracks) == len(saved['render']['tracks']) == n
    assert sorted(t['source_path'] for t in tracks) == sorted(case['sources'])
    assert sorted((t['source_path'], t['source_sha256']) for t in saved['render']['tracks']) == sorted(
        (p, protocol['source_hashes'][p]) for p in case['sources'])
    checks = row['actual_source_carrier_checks']
    assert len(checks) == n
    for index, (check, track) in enumerate(zip(checks, tracks)):
        assert check['track_id'] == track['track_id']
        assert check['expected_carrier_hz'] == 220 + 32 * case['sources'].index(track['source_path'])
        dry_start = track['start_frame'] + (planning['plan']['transitions'][index-1]['frames'] if index else 0)
        dry_end = (planning['plan']['transitions'][index]['start_frame'] if index < n-1
                   else track['start_frame'] + track['frames'])
        start = dry_start + (dry_end-dry_start)//4
        assert check['output_start_frame'] == start
        assert check['measured_frames'] == min(22050, dry_end-start) and check['measured_frames'] >= 4410
        assert check['peak_power_over_background_median'] > 100
    coverage = []
    counts = Counter()
    for index, (entry, observed, map_path, track) in enumerate(zip(saved['automatic_analysis'],
            public['automatic_analysis'], saved['map_paths'], request['tracks'])):
        closure = entry['closure']
        record = data(closure['manifest_path'])
        report = data(closure['map_path'])
        copied = data(map_path)
        assert copied == report and sha(body(closure['map_path'])) == record['map_sha256']
        assert sha(body(map_path)) == observed['map_sha256']
        assert record['status'] == 'partial' and record['full_music_understanding'] is False
        assert report['processing']['status'] == report['processing']['music_understanding_status'] == 'partial'
        assert report['processing']['full_music_understanding'] is False and closure['full_music_understanding'] is False
        assert record['network_used'] is False and record['policy_version'] == policies['POLICY']
        assert closure['source_sha256'] == record['source_sha256'] == track['source_sha256'] == protocol['source_hashes'][track['source_path']]
        assert report['source']['sha256'] == track['source_sha256']
        assert record['branches'] == report['processing']['automatic_branches']
        assert [b['name'] for b in record['branches']] == branch_names
        statuses = {b['name']: b['status'] for b in record['branches']}
        assert statuses == observed['branch_statuses']
        assert all(v in ('complete', 'failed', 'unavailable', 'dependency_unavailable', 'deferred_budget', 'deferred_memory') for v in statuses.values())
        assert record['limits']['deadline_monotonic'] == execution['deadline_monotonic'] == observed['shared_deadline_monotonic']
        assert record['limits']['memory_mib'] == 3072 and record['limits']['available_floor_mib'] == 256
        assert record['limits']['render_reserve_seconds'] == 90 and record['limits']['hard_preemption'] == 'enclosing_supervisor_required'
        if n == 2:
            assert record['scheduling_policy'] == policies['PAIR_QUEUE_POLICY']
            assert record['limits']['collection_size'] == 2 and record['upload_slot'] == index
            assert all(b['queue_terminal'] is True and type(b['admission_attempts']) is int
                       and 0 <= b['admission_attempts'] <= 15 and type(b['worker_attempts']) is int
                       and b['worker_attempts'] in (0, 1) for b in record['branches'])
        else:
            assert record['limits']['remaining_tracks'] == n-index-1
        assert observed['automatic_manifest_path'] == closure['manifest_path']
        assert observed['automatic_manifest_sha256'] == sha(body(closure['manifest_path']))
        dependencies = closure['dependencies']
        assert len(dependencies) == observed['dependency_count'] and len({d['path'] for d in dependencies}) == len(dependencies)
        for dep in dependencies:
            assert row['artifact_identities'][dep['path']] == {'bytes': dep['bytes'], 'sha256': dep['sha256']}
        for name, status in statuses.items():
            counts[(name, status)] += 1
            all_branch_counts[(name, status)] += 1
        coverage.append({'track_id': entry['track_id'], 'source_path': track['source_path'], 'branch_statuses': statuses})
    for path, declared in row['artifact_identities'].items():
        if path.startswith(BASE) and path[len(BASE):] in manifest['files']:
            found = manifest['files'][path[len(BASE):]]
            assert declared == {'bytes': found['bytes'], 'sha256': found['sha256']}
            artifact_metadata_checks += 1
        elif path in current:
            assert declared['sha256'] == current[path] and declared['bytes'] == collection[path]['bytes']
            artifact_metadata_checks += 1
        else:
            artifact_declaration_only.add(path)
    cases.append({'case': row['case'], 'status': 'complete', 'returncode': 0,
        'requested_duration_seconds': case['duration_seconds'], 'elapsed_seconds': row['elapsed_seconds'],
        'controller_resources': ctrl['resources'], 'controller_reference': ref(cp), 'launch_reference': ref(lp),
        'result_reference': ref(row['manifest_path']), 'stdout_reference': ref(row['stdout_path']),
        'stderr_reference': ref(row['stderr_path']), 'request_reference': ref(saved['request_path']),
        'planning_reference': ref(saved['planning_path']), 'completed_analyses': n, 'cleanup_complete': True,
        'branch_counts': {name: {status: count for (branch, status), count in counts.items() if branch == name} for name in branch_names},
        'per_source_coverage': coverage,
        'recorded_waveform_checks': {k: row[k] for k in ('actual_frames', 'sample_rate_hz', 'channels', 'actual_sample_peak',
            'minimum_one_second_or_final_partial_rms', 'gain_application_count', 'actual_source_carrier_checks', 'output_sha256')},
        'artifact_identity_count': len(row['artifact_identities']),
        'controller_fields_absent': [key for key in ('stdout_sha256', 'stderr_sha256', 'source_inventory_unchanged',
            'source_inventory_after', 'minimum_launch_mib', 'cpu_threads') if key not in ctrl],
        'waveform_scope': 'Recorded observations produced by the pinned executing verifier; reviewer read no PCM and did not remeasure.'})

report = {'schema': 'public-88087-original-completed-run-independent-qualification-v1',
    'status': 'qualified_actual_completed_synthetic_public_two_three_twenty_source_run',
    'archive_reference': local_ref(ARCHIVE, raw),
    'manifest_reference': {'archive_member': 'MANIFEST.json', 'bytes': len(bodies['MANIFEST.json']), 'sha256': sha(bodies['MANIFEST.json'])},
    'archive_checks': {'members': 513, 'metadata_payloads': 512, 'full_CRC_size_SHA': True,
        'declared_metadata_edges_rechecked': 1931, 'excluded_external_or_media_references': len(manifest['excluded_references']),
        'metadata_or_current_source_artifact_identity_comparisons': artifact_metadata_checks,
        'unique_artifact_declarations_without_local_payload': len(artifact_declaration_only),
        'absence_or_invalid_metadata': False},
    'original_result_reference': ref(BASE + 'results.json'),
    'original_result_summary': {k: v for k, v in result.items() if k != 'cases'},
    'protocol_reference': ref(BASE + 'protocol.json'), 'worker_results_reference': ref(BASE + 'worker-results.json'),
    'worker_log_reference': ref(BASE + 'worker.log'),
    'source_audit': {'source_count': 116, 'verifier_count': 1, 'verifier_reference': {
        'path': VERIFIER, 'bytes': 29209, 'sha256': VERIFIER_SHA}, 'current117_digest': INVENTORY_SHA,
        'all_local_current_bytes_match_collection_and_protocol': True,
        'all_three_launch116_and_source_hash_metadata_equal_protocol': True,
        'collector_reference': local_ref(collector_path, collector_raw),
        'automatic_analysis_is_unchanged_77008_original': current[CLOUD + 'src/djai/automatic_analysis.py'] == 'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb',
        'scope': 'Copied Linux physical tuples are preserved evidence; this audit reproves local copied bytes, not live cloud inode continuity.'},
    'resource_scope': {'whole_public_driver_limits': protocol['limits'], 'render_reserve_seconds_each_analysis': 90,
        'minimum_launch_mib': {'value': 1536, 'basis': 'Pinned driver source rejects below this before creating fixtures; result has no separate launch-memory sample.'},
        'cpu_threads': {'value': 2, 'basis': 'Pinned driver constructs OMP/OPENBLAS/MKL environment values2; not kernel CPU affinity or a retained environment snapshot.'},
        'per_case_parent_grants': 'Exact started+600,3072MiB,256MiB checked in each original launch; nested driver overall remains600.'},
    'cases': cases,
    'field_presence_and_limits': {'outer_complete_fields_present': ['cases', 'worker_results_sha256', 'frozen_inputs_unchanged'],
        'outer_absent_fields': [k for k in ('returncode', 'stdout_sha256', 'stderr_sha256', 'source_inventory_after', 'source_inventory_unchanged') if k not in result],
        'separate_session_status': {'basis': 'Parent report only', 'public_session': 53894, 'public_exit': 0, 'collector_session': 86282, 'collector_exit': 0},
        'no_absent_producer_field_backfill': True,
        'finality': 'Pinned source performs artifact and frozen-input proof after terminal publication; complete result and retained per-case identities record that execution, not fresh reviewer media proof.'},
    'interpretation': ['The actual customer CLI completed2/3/20 synthetic uploads through supervisor, automatic-analysis policy, planning, rendering and exact-frame export.',
        'All seven analysis branches completed for2 and3 sources. The20-source case explicitly retains budget deferrals and dependency-unavailable analyses; output completion is not complete feature coverage.',
        'Reports consistently retain partial/full_music_understanding=false even where all seven branches complete.',
        'This separate TMP attempt completed; earlier deadline-check and ENOSPC failures remain historical failed executions.'],
    'protocol_limitations_literal': protocol['limitations'],
    'scope': 'Independent stdlib-only retained-metadata qualification; no cloud probe, engine import, target test, audio/model read or DSP.',
    'non_claims': ['No natural music or expert/artistic quality acceptance.', 'No beat/downbeat accuracy, generated intro or vocal nonoverlap acceptance.',
        'No full CI/Repair, cross-platform or merge acceptance.', 'No activation or performance credit for the inactive discovery-retention successor.',
        'No reproduced PCM, source waveform or installed model payload hashes in this local metadata audit.'],
    'reviewer': 'audio_features', 'reviewer_authorship_scope': 'Reviewer authored the metadata collector and earlier deadline expression proposal; qualification independently checks the actual outcome, not independent source authorship.'}


def reprove():
    assert sorted(CLOUD + p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py')) == members
    for retained in held:
        assert read(retained[0]) == retained


reprove()
receipt = (json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n').encode()
owner = None
try:
    with OUT.open('xb') as f:
        owner = fields(os.fstat(f.fileno()))[:2]
        f.write(receipt)
        f.flush()
        os.fsync(f.fileno())
    original_receipt = read(OUT)
    assert original_receipt[1][:2] == owner and original_receipt[3] == receipt
    reprove()
    print(json.dumps({'path': str(OUT), 'bytes': len(receipt), 'sha256': sha(receipt)}))
    reprove()
    assert read(OUT) == original_receipt
except BaseException:
    if owner is not None:
        try:
            if fields(OUT.lstat())[:2] == owner and not OUT.is_symlink():
                OUT.unlink()
        except OSError:
            pass
    raise
