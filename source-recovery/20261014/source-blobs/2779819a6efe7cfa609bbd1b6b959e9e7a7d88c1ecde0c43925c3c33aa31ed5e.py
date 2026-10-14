"""Read retained metadata only; never import the assessed implementation."""
from pathlib import Path
import hashlib, json, zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
ACTUAL = ROOT / '.runtime/gtzan-final0-tmp-feature-stream-actual-083863cd9eb4433db5a6cef5059f1eb7'
SOURCE = ROOT / '.runtime/gtzan-final0-tmp-recovery/payload'
OUT = Path(__file__).parent

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def ref(path):
    raw = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(raw), 'sha256': sha(raw)}

def j(path):
    return json.loads(path.read_bytes())

archive = ACTUAL / 'ORIGINAL-METADATA.zip'
assert ref(archive)['bytes'] == 292922
assert ref(archive)['sha256'] == '27171a88466782ac1e5398a2ca2e5ac8c7e24de4dff69d713a2aba7ae5565595'
with zipfile.ZipFile(archive) as z:
    names = z.namelist()
    assert len(names) == len(set(names)) == 10 and z.testzip() is None
    raw = {name: z.read(name) for name in names}
    for name, body in raw.items():
        assert (ACTUAL / 'metadata' / name).read_bytes() == body
records = {name: json.loads(body) for name, body in raw.items() if name.endswith('.json')}
collection = records['COLLECTION.json']
assert len(collection['original_records']) == 9
assert {r['archive_member'] for r in collection['original_records']} == set(names) - {'COLLECTION.json'}
for r in collection['original_records']:
    body = raw[r['archive_member']]
    assert (len(body), sha(body)) == (r['original_reference']['bytes'], r['original_reference']['sha256'])
    p = r['original_physical']
    assert len(p) == 8 and p[3] == 1 and p[4] == len(body) and p[7]
guard = records['guard/result.json']
manifest = j(SOURCE / 'COMMAND-MANIFEST.json')
freeze = j(SOURCE / 'SOURCE-FREEZE.json')
protocol = j(SOURCE / 'PROTOCOL.json')
assert guard['status'] == 'complete' and guard['returncode'] == 0
assert guard['command'] == manifest['child_argv'] and guard['limits'] == manifest['limits']
assert guard['source_inventory_unchanged'] is True
assert sha(raw['guard/stdout.txt']) == guard['stdout_sha256']
assert sha(raw['guard/stderr.txt']) == guard['stderr_sha256']
assert 0 <= guard['elapsed_seconds'] < 600 and guard['peak_process_tree_rss_mib'] < 3072
assert len(guard['source_hashes_at_launch']) == 116
for path, digest in guard['source_hashes_at_launch'].items():
    local = ROOT / Path(path).relative_to('/workspaces/djai-engine')
    assert sha(local.read_bytes()) == digest
for r in freeze['owned_files'] + freeze['external_files']:
    path = (SOURCE if r in freeze['owned_files'] else ROOT) / r['path']
    body = path.read_bytes()
    assert (len(body), sha(body)) == (r['bytes'], r['sha256'])
assert len(freeze['owned_files']) + len(freeze['external_files']) + len(freeze['input_metadata_files']) == freeze['row_count'] == 309
for r in freeze['input_metadata_files']:
    body = (ROOT / 'benchmarks/gtzan-features-pilot' / r['path']).read_bytes()
    assert (len(body), sha(body)) == (r['bytes'], r['sha256'])
for key, directory, count in [('production_members', 'src/djai', 116), ('permanent_test_members', 'tests', 126), ('script_members', 'scripts', 53)]:
    actual = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / directory).rglob('*.py'))
    assert actual == freeze[key] and len(actual) == count
post = collection['source_postflight']
assert post == records['operator/TERMINAL.json']['source_postflight']
assert post == {'errors': [], 'permanent_members': 126, 'production_members': 116, 'rows': 309, 'script_members': 53}
for key, name in [('source_freeze_reference', 'SOURCE-FREEZE.json'), ('source_manifest_reference', 'COMMAND-MANIFEST.json')]:
    expected = ref(SOURCE / name)
    assert collection[key]['bytes'] == expected['bytes'] and collection[key]['sha256'] == expected['sha256']
result = records['ASSESSMENT-RESULT.json']
seal = records['PREDICTIONS-SEALED.json']
assert result['status'] == 'complete_development_assessment_only'
assert (result['model_calls'], result['model_completed_calls'], result['model_loads'], result['model_load_attempts']) == (10, 10, 1, 1)
assert result['audio_calls'] == result['download_calls'] == result['renders'] == 0
assert result['deadline_monotonic'] == result['started_monotonic'] + 600
assert result['analysis_deadline_monotonic'] == result['started_monotonic'] + 510
assert result['software_controls']['passed'] == 5
assert result['software_controls']['case_names'] == manifest['expected_arithmetic_control_names']
assert result['reference_timing_read_before_prediction_seal'] is False
assert seal['reference_timing_read_before_seal'] is False
assert (len(raw['PREDICTIONS-SEALED.json']), sha(raw['PREDICTIONS-SEALED.json'])) == (result['prediction_seal_reference']['bytes'], result['prediction_seal_reference']['sha256'])
assert seal['checkpoint_reference'] == protocol['checkpoint']
assert seal['model_loading'] == result['model_loading']
assert result['model_loading']['weights_only'] is True and result['model_loading']['map_location'] == 'cpu'
assert result['model_loading']['download_api_calls'] == 0
ids = [c['id'] for c in protocol['cases']]
assert ids == [c['id'] for c in seal['cases']] == [c['id'] for c in result['assessments']]
totals = {'minimal': 0, 'dbn': 0}
summary = []
for case, prediction, assessment in zip(protocol['cases'], seal['cases'], result['assessments']):
    annotation_raw = (ROOT / 'benchmarks/gtzan-features-pilot' / case['annotation']['path']).read_bytes()
    assert (len(annotation_raw), sha(annotation_raw)) == (case['annotation']['bytes'], case['annotation']['sha256'])
    annotation = [line.split() for line in annotation_raw.decode().splitlines() if line.strip()]
    reference_times = [float(parts[0]) for parts in annotation]
    reference_down = [float(parts[0]) for parts in annotation if int(parts[1]) == 1]
    assert prediction['feature_reference'] == assessment['feature_reference'] == case['feature']
    assert assessment['annotation_reference'] == case['annotation']
    assert prediction['model_reference'] == protocol['checkpoint']
    assert prediction['feature_frames'] == case['feature_shape'][0] and prediction['feature_fps'] == 50
    row = {'id': case['id'], 'methods': {}}
    for method in ('minimal', 'dbn'):
        score = assessment['methods'][method]
        denominator = protocol['expected_reference_windows_by_id'][case['id']]
        assert score['window_denominator'] == len(score['windows']) == denominator
        passed = sum(w['annotated_cycle_correspondence'] == 'passed_development_window' for w in score['windows'])
        assert passed == score['development_windows_passing']
        totals[method] += passed
        for w in score['windows']:
            assert w['closed_position_cycles'] == len(w['cycles']) == 8
            assert w['meter_unit_qualified_bars'] is False and w['intro_eligibility'] is False
            if w['annotated_cycle_correspondence'] == 'passed_development_window':
                assert w['beat_correspondence_complete_no_extra_between_endpoints'] and w['downbeat_correspondence_complete_no_extra_between_endpoints']
                assert len(w['matching_predicted_downbeat_indices']) == 9
        compact = {}
        for kind, predkey in [('beat_score', 'beats_seconds'), ('downbeat_score', 'downbeats_seconds')]:
            s = score[kind]
            assert s['prediction_count'] == len(prediction['methods'][method][predkey])
            assert len(s['matched_original_indices']) == len(s['signed_errors_seconds']) == s['matches']
            assert s['tolerance_seconds'] == .07
            reference_events = reference_times if kind == 'beat_score' else reference_down
            predicted_events = prediction['methods'][method][predkey]
            for (i, k), error in zip(s['matched_original_indices'], s['signed_errors_seconds']):
                assert reference_events[i] - .07 <= predicted_events[k] <= reference_events[i] + .07
                assert error == predicted_events[k] - reference_events[i]
            assert len({p[0] for p in s['matched_original_indices']}) == len({p[1] for p in s['matched_original_indices']}) == s['matches']
            compact[kind] = {k: s[k] for k in ('reference_count', 'prediction_count', 'matches', 'precision', 'recall', 'f1')}
        row['methods'][method] = {'passing_windows': passed, 'window_denominator': denominator, **compact}
    summary.append(row)
assert sum(protocol['expected_reference_windows_by_id'].values()) == result['window_denominator'] == 51
assert totals == result['windows_passing_by_method'] == {'minimal': 20, 'dbn': 40}
lineage_path = ROOT / '.runtime/gtzan-exact24-tmp-copy-actual-083863cd9eb4433db5a6cef5059f1eb7/SSH.stdout.txt'
lineage = json.loads(lineage_path.read_bytes())
assert lineage['file_count'] == len(lineage['files']) == 24
expected = {r['new_reference']['path']: r['new_reference'] for r in j(SOURCE.parent / 'SOURCE-PROPOSAL.json')['exact_licensed_copy_associations']}
assert set(expected) == {r['path'] for r in lineage['files']}
for r in lineage['files']:
    assert (r['bytes'], r['sha256']) == (expected[r['path']]['bytes'], expected[r['path']]['sha256'])
    assert len(r['new_original_physical']) == 8 and r['new_original_physical'][4] == r['bytes']
receipt = {
    'schema': 'gtzan-final0-fixed-ten-feature-actual-qualified-v1',
    'status': 'qualified_actual_feature_clock_assessment_only',
    'archive_reference': ref(archive), 'original_cloud_records': collection['original_records'],
    'guard': {k: guard[k] for k in ('status', 'returncode', 'command', 'limits', 'elapsed_seconds', 'peak_process_tree_rss_mib', 'source_inventory_unchanged', 'stdout_sha256', 'stderr_sha256')},
    'source_freeze_reference': ref(SOURCE / 'SOURCE-FREEZE.json'),
    'command_manifest_reference': ref(SOURCE / 'COMMAND-MANIFEST.json'),
    'input_new_owner_lineage_reference': ref(lineage_path),
    'source_audit': post, 'software_controls': result['software_controls'],
    'model_loading': result['model_loading'], 'checkpoint_reference': seal['checkpoint_reference'],
    'model_calls': 10, 'model_completed_calls': 10, 'model_loads': 1,
    'prediction_seal_reference': result['prediction_seal_reference'],
    'comparisons': summary, 'window_denominator': 51, 'windows_passing_by_method': totals,
    'original_omissions': collection['original_omissions'],
    'scope': ['Fixed ten full publisher features; both preregistered official decoders reported, no truth-selected winner.', 'Both predictions saved before timing interpretation: original producer fields plus reviewed source ordering; no independent remote event observer.', 'Linux original owners and terminal source proofs are producer-reported. Local original ZIP payloads, local source bytes, counts and fixed associations independently checked.', 'GTZAN feature test partition excludes final0 training by separately checked publisher documentation. This fixed ten is not broad heldout generalization.', '51 overlapping eight-position-cycle windows; not independent samples, meter/beat units/native headers unknown. No customer-entry, vocal/phrase, native-frontend or render acceptance.'],
    'natural_acceptance': False, 'production_activation': False, 'audio_calls': 0, 'renders': 0,
}
target = OUT / 'QUALIFIED.json'
with target.open('xb') as f:
    f.write((json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode())
print(json.dumps(ref(target)))
