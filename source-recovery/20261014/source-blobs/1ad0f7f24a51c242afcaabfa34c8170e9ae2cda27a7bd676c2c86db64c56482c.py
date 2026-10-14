"""Independent original metadata qualification; stdlib only, no target execution."""
import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
ACTUAL = ROOT / '.runtime/instrumental-entry-policy-compact570-actual'
SOURCE = ROOT / 'development/instrumental-entry-policy-compact-launch-successor'
FROZEN_SHA = '73db1e85833e5de1509bfd72db8b0a619fb380c5c1783e8bf62cdd16d60201ea'
GUARD_ID = 'da8ff7a044d94abdac59bfb0025c7a07'
CLOUD = '/workspaces/djai-engine/'
held = {}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')

def stamp(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and not path.is_symlink()
    parents = []
    for parent in path.parents:
        t = parent.lstat()
        assert stat.S_ISDIR(t.st_mode) and not parent.is_symlink()
        parents.append((str(parent), t.st_dev, t.st_ino, t.st_mode))
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns, tuple(parents))

def hold(path):
    path = path.absolute()
    before = stamp(path)
    with path.open('rb') as stream:
        fd = os.fstat(stream.fileno())
        assert (fd.st_dev, fd.st_ino, fd.st_mode, fd.st_nlink, fd.st_size, fd.st_mtime_ns) == before[:6]
        raw = stream.read()
    assert stamp(path) == before
    if path in held:
        assert held[path] == (raw, before)
    held[path] = (raw, before)
    return raw

def ref(path):
    raw = hold(path)
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(raw), 'sha256': digest(raw)}

def load(path):
    return json.loads(hold(path))

def check_ref(row):
    assert set(row) == {'path', 'bytes', 'sha256'}
    assert ref(ROOT / row['path']) == row

def members():
    return (sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py')),
            sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')))

def main():
    self_ref = ref(Path(__file__).resolve())
    freeze_ref = ref(SOURCE/'SOURCE-FREEZE.json')
    assert (freeze_ref['bytes'], freeze_ref['sha256']) == (121087, FROZEN_SHA)
    freeze = load(SOURCE/'SOURCE-FREEZE.json')
    rows = freeze['owned_files'] + freeze['external_files']
    assert len(rows) == 570 and len({r['path'] for r in rows}) == 570
    for row in rows:
        check_ref(row)
    row_by_path = {r['path']: r for r in rows}
    production, permanent = members()
    assert production == freeze['production_members'] and len(production) == 116
    assert permanent == freeze['permanent_test_members'] and len(permanent) == 125
    assert set(production + permanent) <= row_by_path.keys()
    manifest_ref = ref(SOURCE/'CONTROL-MANIFEST.json')
    manifest = load(SOURCE/'CONTROL-MANIFEST.json')
    assert manifest_ref['sha256'] == '8925899cc574b540df69df6d7641e18c09a9795f1ebe9128ae23ee7dccfe0fce'
    raw_names = ('result.json', 'stdout.txt', 'stderr.txt', 'tests.xml',
                 'controller-positive-original.json', 'controller-unknown-tail-original.json', 'ROOT-POSTFLIGHT.json')
    local_refs = {name: ref(ACTUAL/name) for name in raw_names}
    guard = load(ACTUAL/'result.json')
    assert guard['status'] == 'complete' and guard['returncode'] == 0
    assert guard['output_directory'] == CLOUD + '.runtime/verification/guarded-' + GUARD_ID
    assert guard['command'] == manifest['command'] and guard['limits'] == manifest['limits']
    assert guard['limits'] == {'deadline_seconds': 600, 'process_tree_mib': 3072, 'available_floor_mib': 256, 'minimum_launch_mib': 1536}
    assert guard['source_inventory_unchanged'] is True
    expected_inventory = {CLOUD+p: row_by_path[p]['sha256'] for p in production}
    assert guard['source_hashes_at_launch'] == expected_inventory
    for stream in ('stdout', 'stderr'):
        assert guard[stream+'_sha256'] == local_refs[stream+'.txt']['sha256']
    assert hold(ACTUAL/'stderr.txt') == b''
    assert b'3 passed in 131.35s' in hold(ACTUAL/'stdout.txt')
    assert 0 < guard['elapsed_seconds'] < 600
    assert 0 < guard['peak_process_tree_rss_mib'] < 3072
    assert guard['minimum_sampled_available_memory_mib'] >= 256
    xml = ET.fromstring(hold(ACTUAL/'tests.xml'))
    suites = list(xml.iter('testsuite')); cases = list(xml.iter('testcase'))
    assert len(suites) == 1 and len(cases) == 3
    assert {k: int(suites[0].get(k)) for k in ('tests','failures','errors','skipped')} == {'tests':3,'failures':0,'errors':0,'skipped':0}
    actual_cases = [{'classname': c.attrib['classname'], 'name': c.attrib['name']} for c in cases]
    assert actual_cases == manifest['expected_cases']
    assert len({(c['classname'],c['name']) for c in actual_cases}) == 3
    assert all(not list(c) for c in cases)
    test_path = SOURCE/'test_instrumental_entry_policy.py'
    current_ast = ast.parse(hold(test_path))
    tests = [n for n in current_ast.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')]
    assert [n.name for n in tests] == [r['name'] for r in actual_cases]
    old_path = ROOT/'development/instrumental-entry-policy-order-green-successor/test_instrumental_entry_policy.py'
    old_tests = {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(hold(old_path)).body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')}
    assert all(ast.dump(n, include_attributes=False) == old_tests[n.name] for n in tests)
    positive = load(ACTUAL/'controller-positive-original.json')
    negative = load(ACTUAL/'controller-unknown-tail-original.json')
    controllers = {}
    for key, value, expected_status, expected_code in [('positive',positive,'complete_TEST_set',0), ('unknown_tail',negative,'unsupported',2)]:
        assert value['schema'] == 'adjacent-set-subprocess-controller-result-v1'
        assert value['status'] == expected_status and value['production_activation'] is False
        assert value['automatic_eligibility'] == 'unsupported'
        state=value['controller_state']; envelope=value['worker_envelope']; core=envelope['core_result']; execution=envelope['execution']
        assert state['status'] == envelope['status'] == core['status'] == expected_status
        assert state['returncode'] == expected_code
        assert state['cleanup_complete'] is True and state['cleanup_state'] == 'verified'
        assert not any(state.get(k) for k in ('error','cleanup_error','persistence_error'))
        assert state['limits'] == {'timeout_seconds':600,'memory_mib':3072,'available_memory_floor_mib':256}
        assert 0 < state['resources']['elapsed_seconds'] < 600 and state['resources']['peak_process_tree_rss_mib'] < 3072
        assert execution['deadline_monotonic'] == execution['started_monotonic'] + 600.0
        assert execution['supervisor_pid'] != execution['worker_pid'] and execution['production_source_count'] == 116
        assert execution['supervisor_birth'] < execution['worker_birth']
        assert execution['launch_reference']['path'] == state['worker_launch_path']
        assert execution['launch_reference']['sha256'] == state['worker_launch_sha256']
        assert execution['launch_reference']['bytes'] <= 2*1024**2
        assert {r['path']:r['sha256'] for r in state['implementation']['source_inventory']} == expected_inventory
        assert len(state['source_identities']) == 3
        assert envelope['mode'] == 'explicit_owned_TEST_control' and envelope['optional_inference_scope'] == 'unavailable_TEST_only'
        assert envelope['production_activation'] is False and envelope['automatic_eight_bar_qualification'] == 'unknown'
        assert core['production_activation'] is False and core['automatic_eligibility'] == 'unsupported'
        assert core['completed_analyses'] == len(core['map_references']) == len(core['automatic_closures']) == 3
        core_raw = encoded(core); core_ref = envelope['core_result_reference']
        assert (len(core_raw), digest(core_raw)) == (core_ref['bytes'], core_ref['sha256'])
        assert core_ref['path'] == core['manifest_path'] == state['worker_manifest_path']
        assert envelope['original_publication_owners']['manifest']['path'] == core_ref['path']
        controllers[key] = {'status':expected_status,'worker_returncode':expected_code,'cleanup_complete':True,
            'cleanup_state':'verified','resources':state['resources'],'execution':execution,
            'core_result_reference':core_ref,'core_canonical_buffer_matches_reference':True,
            'controller_stdout_original_path':str(PurePosixPath(state['output_directory']).parent.parent/'controller-stdout.json'),
            'source_identities':state['source_identities'],'vocal_tail_decision_reference':core['vocal_tail_decision_reference'],
            'reference_scope':'Original producer-recorded references and physical tuples, not independent current Linux leaf proofs.'}
    assert positive['controller_state']['source_identities'] == negative['controller_state']['source_identities']
    pc=positive['worker_envelope']['core_result']; nc=negative['worker_envelope']['core_result']
    assert pc['ordered_track_ids'] == ['track-001','track-002','track-003']
    assert [r['track_id'] for r in pc['prepared_entry_references']] == pc['ordered_track_ids']
    assert all(r['audible_occurrence_added'] is False for r in pc['prepared_entry_references'])
    render=pc['rendered']
    assert (render['frames'],render['sample_rate_hz'],render['channels']) == (3307500,44100,2)
    assert len(render['asset_references']) == 5 and render['global_constant_attenuation'] == 1.0
    assert render['sha256'] == positive['controller_state']['output_sha256']
    owner=positive['worker_envelope']['original_publication_owners']['output']
    assert all(owner[k] == render[k] for k in ('path','bytes','sha256'))
    assert negative['worker_envelope']['original_publication_owners']['output'] is None
    assert all(k not in nc for k in ('rendered','planning_reference','prepared_entry_references'))
    assert 'tail' in nc['reason'].lower()
    post=load(ACTUAL/'ROOT-POSTFLIGHT.json')
    assert post['source_freeze_sha256'] == FROZEN_SHA and post['checked'] == 570 and post['errors'] == [] and post['exit_code'] == 0
    assert members() == (production,permanent)
    for path,(raw,physical) in list(held.items()):
        assert stamp(path) == physical and path.read_bytes() == raw and stamp(path) == physical
    result = {
      'schema':'instrumental-entry-compact570-three-policy-controls-qualified-v1',
      'status':'qualified_actual_three_TEST_policy_controls',
      'scope':'Independent metadata qualification of one original synthetic input-order three-track render and one original unknown-tail refusal. No local PCM/scorer recomputation.',
      'guard_id':GUARD_ID,'source_freeze_reference':freeze_ref,'manifest_reference':manifest_ref,
      'review_script_reference':self_ref,'local_original_metadata':local_refs,
      'counts':{'passed':3,'failed':0,'errors':0,'skipped':0,'total':3},'exact_cases':actual_cases,
      'junit_seconds':suites[0].get('time'),'guard_resources':{k:guard[k] for k in ('elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib')},
      'original_limits':guard['limits'],'original_command':guard['command'],
      'producer_proofs':{'source_inventory_count':116,'source_inventory_matches_frozen_current_source':True,'source_inventory_unchanged':True,'stdout_sha256':guard['stdout_sha256'],'stderr_sha256':guard['stderr_sha256']},
      'local_source_audit':{'frozen_rows':570,'production_members':116,'permanent_test_members':125,'literal_and_physical_pre_post_errors':[], 'three_policy_test_function_ASTs_equal_prior552':True},
      'controller_records':controllers,
      'positive_result':{'ordered_track_ids':pc['ordered_track_ids'],'prepared_entry_references':pc['prepared_entry_references'],'rendered':render},
      'unknown_tail_result':{'reason':nc['reason'],'no_output_owner':True,'no_render_or_plan_in_core':True,'cleanup_complete':True},
      'earned_reach':{
        'E1':'All three uploaded sources, including the unused first entry, passed actual PCM checks for 32 source beat intervals, full drums+bass+other sum within 2e-7, distinct accompaniment observations, excluded vocal markers below 1e-5 and three six-channel component packs.',
        'E2':'Actual 75-second stereo output passed input-order/at-most-two-events, whole 4-8 bar interval geometry, shared BPM 91/93, incoming accompaniment/bass/drum marker observations before incoming original voice, and later participation of each original.',
        'E3':'Actual output passed dry source-vocal ownership sweep and at-most-one distinct vocal marker in the declared one-second windows. A second genuine request with unknown tail authority returned code2/unsupported, verified cleanup, and test-asserted no mix.wav.'},
      'parent_postflight':{'reference':local_refs['ROOT-POSTFLIGHT.json'],'record':post,'attribution':'Parent separately observed cloud570 postflight, not an independent Linux read or backfilled producer field.'},
      'evidence_limits':[
        'Original copied guard/stdout/stderr/JUnit and two controller outputs were hashed locally and rechecked. Parent supplied transport association; no cloud access by reviewer.',
        'Passed unchanged source assertions establish the listed finite PCM controls. Reviewer read no PCM, invoked no target modules, and recomputed no spectra or audio.',
        'Nested launch/core/media/analysis references retain producer physical metadata. Embedded core canonical bytes reproduce their saved references. Recursive graph leaves and raw launch files are not yet independently collected/proved in this receipt.',
        'TEST synthetic separated stems, composed beat grid and explicit dry-tail observation. Natural vocal separation, wet-effect tail analysis, natural meter/beat/phrase truth, automatic eligibility and artistic quality remain unqualified.',
        'Input order only; no executed reordered-track acceptance. This fixed case does not establish all possible 4-8 bar selections, natural source coverage or universal simultaneous-vocal absence.',
        'Historical setup failures552 and earlier461 remain unchanged. No canonical product activation, merge, Windows, or full permanent-suite outcome is inferred.'
      ],'production_activation':False,'natural_music_qualified':False,'merge_clearance':False}
    raw=(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode('utf-8')
    output=HERE/'QUALIFIED.json'
    with output.open('xb') as stream:stream.write(raw)
    assert output.read_bytes() == raw
    print(json.dumps({'path':str(output),'bytes':len(raw),'sha256':digest(raw),'counts':result['counts']}))

if __name__ == '__main__':
    main()
