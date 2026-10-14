"""Metadata-only independent intake. Does not import the project or recompute audio."""
from pathlib import Path
import ast
import collections
import hashlib
import json
import math

ROOT = Path(__file__).resolve().parents[2]
CLOUD = '/workspaces/djai-engine/'
BASE = ROOT / '.runtime/cloud-reports'
AUDIT = ROOT / 'development/beat-unit-pareto-audit-candidate'
FOLDER = BASE / 'beat-unit-pareto-audit-44513fdbc99a4b4db4a55a0f53c53ee1'
OLD = BASE / 'launch-8bc6ae8b20734a60814a6cd21594d3e7/worker/b03-fixed-decoders-c5faf42db96947aea4ab791729291256'
HELD = {}
REFS = {}

def stamp(path):
    s = path.lstat()
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def read(path, expected=None, name=None):
    path = Path(path)
    if not path.is_absolute():
        path = ROOT / path
    before = stamp(path)
    raw = path.read_bytes()
    assert before == stamp(path), str(path)
    row = dict(path=path.relative_to(ROOT).as_posix(), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    if expected is not None:
        assert (row['bytes'], row['sha256']) == (expected['bytes'], expected['sha256']), str(path)
    HELD[path] = (before, row)
    if name:
        REFS[name] = row
    return raw

def js(path, expected=None, name=None):
    return json.loads(read(path, expected, name))

def freeze(folder, expected_count, name):
    value = js(folder / 'SOURCE-FREEZE.json', name=name)
    rows = value['files'] + value['external_files']
    assert len(rows) == expected_count
    for row in rows:
        read(row['path'], row)

def score_check(score):
    for name in ('beat_scores', 'downbeat_scores'):
        value = score[name]
        m, n, d = (value[k] for k in ('matches', 'prediction_count', 'reference_count'))
        assert all(type(x) is int and x >= 0 for x in (m, n, d)) and m <= min(n, d)
        assert len(value['matched_original_indices']) == len(value['signed_errors_seconds']) == m
        assert len({x[0] for x in value['matched_original_indices']}) == m
        assert len({x[1] for x in value['matched_original_indices']}) == m
        assert all(0 <= x[0] < d and 0 <= x[1] < n for x in value['matched_original_indices'])
        assert all(math.isfinite(x) and abs(x) <= value['tolerance_seconds'] for x in value['signed_errors_seconds'])
        for key, expected in [('precision', m/n if n else 0), ('recall', m/d if d else 0), ('f1', 2*m/(n+d) if n+d else 0)]:
            assert math.isclose(value[key], expected, rel_tol=1e-12, abs_tol=1e-12)
    assert score['window_denominator'] == len(score['windows'])
    assert score['template_windows_passing'] == 0
    assert all(w['bars'] == 8 and w['phrase_qualification'] == 'unavailable_no_phrase_reference' for w in score['windows'])

def brief(score):
    return dict(beat_f1=score['beat_scores']['f1'], downbeat_f1=score['downbeat_scores']['f1'],
                strict_template_windows=score['template_windows_passing'], template_denominator=score['window_denominator'])

freeze(AUDIT, 252, 'audit_source_freeze')
freeze(ROOT / 'development/beat-unit-pareto-runtime-composition-candidate', 262, 'composer_source_freeze')
guard_folder = BASE / 'guarded-ddb6c626e5ec4b8fb34cd4e5fe46bce4'
guard = js(guard_folder / 'result.json', name='guard')
stdout = read(guard_folder / 'stdout.txt', name='stdout')
stderr = read(guard_folder / 'stderr.txt', name='stderr')
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
assert guard['limits'] == dict(process_tree_mib=3072, available_floor_mib=256, deadline_seconds=600, minimum_launch_mib=1536)
assert hashlib.sha256(stdout).hexdigest() == guard['stdout_sha256']
assert stderr == b'' and hashlib.sha256(stderr).hexdigest() == guard['stderr_sha256']
assert 0 < guard['elapsed_seconds'] < 600 and guard['peak_process_tree_rss_mib'] < 3072 and guard['minimum_sampled_available_memory_mib'] >= 256
footer = json.loads(stdout)
assert footer['terminal_saved_logit_bar_cycle_audit_complete'] is True
for short, long in [('started_monotonic', 'original_started_monotonic'), ('deadline_monotonic', 'original_deadline_monotonic')]:
    assert footer[long] == guard['execution'][short]
assert math.isclose(footer['original_deadline_monotonic']-footer['original_started_monotonic'], 600, abs_tol=1e-9)
source = {CLOUD+p.relative_to(ROOT).as_posix(): hashlib.sha256(read(p)).hexdigest() for p in (ROOT/'src/djai').rglob('*.py')}
assert len(source) == 114 and source == guard['source_hashes_at_launch']
result = js(BASE/'beat-unit-pareto-two-source-results.json', footer['result_reference'], 'result')
read(FOLDER/'results.json', footer['result_reference'])
assert len(list(FOLDER.iterdir())) == 17
runtime = js(BASE/'beat-unit-pareto-runtime-admission1.json', result['runtime_admission_reference'], 'runtime')
assert len(runtime['files']) == len({r['path'] for r in runtime['files']}) == 20469
assert len(runtime['distribution_closure']) == 45 and len(runtime['fingerprint_metadata']) == 18
assert sorted(runtime['source_members']) == sorted(p[len(CLOUD):] for p in source) and len(runtime['test_members']) == 125
by_path = {r['path']: r for r in runtime['files']}
assert len(runtime['new_experiment_authorities']) == 13
for row in runtime['new_experiment_authorities'].values():
    read(row['path'][len(CLOUD):], row)
    assert by_path[row['path']] == row
launch = js(BASE/'beat-unit-pareto-two-source-launch.json', result['launch_reference'], 'launch')
execution = launch['execution']
for key in ('started_monotonic', 'deadline_monotonic', 'supervisor_pid', 'supervisor_birth'):
    assert execution[key] == guard['execution'][key]
assert execution['memory_mib'] == 3072 and execution['available_floor_mib'] == 256
assert {r['path']: r['sha256'] for r in execution['implementation']['source_inventory']} == source
assert result['original_deadline_monotonic'] == execution['deadline_monotonic']
expected_command = ['.venv/bin/python', '-B', CLOUD+'development/beat-unit-pareto-audit-candidate/run_audit.py',
                    '--runtime', result['runtime_admission_reference']['path'], '--runtime-bytes', str(result['runtime_admission_reference']['bytes']),
                    '--runtime-sha256', result['runtime_admission_reference']['sha256']]
assert guard['command'] == expected_command
for key in ('protocol_reference', 'saved_input_reference'):
    row = result[key]
    read(row['path'][len(CLOUD):], row)
    assert by_path[row['path']] == row
saved = js(AUDIT/'SAVED-INPUTS.json')
original = js(OLD/'results.json', saved['original_result_reference'], 'original_final0_result')
assert result['case_count'] == len(result['cases']) == 2 and result['status'] == 'complete_experimental_bar_cycle_audit'
assert result['new_network_forward_passes'] == 0 and result['checkpoint_loaded'] is False
assert result['confident_automatic_profiles'] == 0 and result['P11'] is False and result['P22'] is False
assert result['proof_schedule'] == 'three_full_original_runtime_barriers_v1'
assert result['selected_model_name'] == 'final0' and result['selected_model_reference'] == runtime['checkpoint_reference']

order = ['minimal', 'joint_dbn', 'dbn2', 'dbn3', 'dbn4', 'dbn6']
summaries = []
for index, (case, old, fixed) in enumerate(zip(result['cases'], original['cases'], saved['cases'])):
    assert case['id'] == old['id'] == fixed['id']
    assert case['source_reference'] == old['source_reference'] == fixed['source_reference']
    assert case['annotation_reference'] == old['annotation_reference']
    assert case['original_logits_reference'] == old['original_logits_reference'] == fixed['original_logits_reference']
    assert case['baseline_references'] == fixed['baseline_references']
    read(OLD/f'{index}-logits.json', fixed['original_logits_reference'])  # bytes/hash only
    for name, row in case['baseline_references'].items():
        prior = js(OLD/Path(row['path']).name, row, f'original_{index}_{name}')
        decoder = old['decoders']['dbn' if name == 'joint_dbn' else name]
        assert row == decoder['prediction_reference']
        assert case['original_scores_unchanged'][name] == decoder['scores']
        score_check(case['original_scores_unchanged'][name])
    refs = case['observation_references']
    assert set(refs) == {'decision', 'features', 'hypotheses'} and set(refs['hypotheses']) == set(order)
    for row in [refs['features'], *refs['hypotheses'].values(), refs['decision']]:
        read(FOLDER/Path(row['path']).name, row)
    decision = js(FOLDER/f'{index}-decision.json')
    assert decision['agreed_windows'] == [] and decision['automatic_profiles'] == 0
    assert decision['status'] == 'insufficient_eight_bar_evidence' and decision['dominance_relation'] == 'ordinary_pareto_all_ge_any_gt'
    assert decision['original_events_retimed_or_inserted'] is False and decision['method_revision'] == 'outcome_informed_no_heldout_claim'
    assert all(decision[k] == 'unknown' for k in ('notation', 'phrase', 'intro_eligibility', 'provider_qualification'))
    coords = decision['coordinates']
    frontier = [n for n in order if not any(all(a >= b for a, b in zip(coords[m], coords[n])) and any(a > b for a, b in zip(coords[m], coords[n])) for m in order if m != n)]
    assert frontier == decision['frontier']
    assert math.isclose(decision['common_domain_seconds'], len(decision['common_feature_centers'])*882/44100, abs_tol=1e-12)
    for name in order:
        hypothesis = js(FOLDER/f'{index}-{name}.json')
        assert hypothesis['name'] == name and hypothesis['semantic_meter'] == 'unknown'
        assert hypothesis['fixed_group'] == (None if name in ('minimal', 'joint_dbn') else int(name[-1]))
        if name in ('minimal', 'joint_dbn'):
            prior = js(OLD/Path(case['baseline_references'][name]['path']).name)
            assert hypothesis['raw_decoder_events'] == {'beats_seconds': prior['raw_beats_seconds'], 'downbeats_seconds': prior['raw_downbeats_seconds']}
        for window in decision['hypothesis_windows'][name]:
            assert len(window['endpoint_indices']) == len(window['endpoint_seconds']) == len(window['native_frames']) == 9
            assert len(window['local_pulse_counts']) == 8 and window['supported'] == (not window['reasons']) and window['semantic_meter'] == 'unknown'
    for score in case['new_hypothesis_T05_diagnostics'].values():
        score_check(score)
    clock = case['original_clock_mapping']
    assert (clock['native_frames'], clock['native_rate_hz'], clock['analysis_rate_hz'], clock['verified_analysis_frames']) == (984506, 44100, 22050, 492253)
    assert clock['native_frames']*clock['analysis_rate_hz'] == clock['verified_analysis_frames']*clock['native_rate_hz']
    assert clock['saved_logit_frames'] == (984506+881)//882 == 1117 and clock['fps'] == 50
    assert clock['logit_frame_to_native_frames'] == 882 and clock['duration_fit_or_timestamp_retiming'] is False
    diag = case['bar_cycle_reference_diagnostics']
    assert diag['candidate_count'] == diag['unique_matched'] == diag['incorrect_or_ambiguous_admissions'] == 0
    assert diag['windows'] == [] and diag['old_T05_reclassified'] is False
    summaries.append(dict(id=case['id'], native_source_clock=case['native_source_clock'], clock_mapping=clock, frontier=frontier,
                          decision=decision['status'], common_domain_seconds=decision['common_domain_seconds'], agreed_candidate_windows=0,
                          hypothesis_windows={n:dict(candidate_windows=len(ws), supported_windows=sum(w['supported'] for w in ws),
                                                     failed_predicates=dict(collections.Counter(x for w in ws for x in w['reasons'])))
                                              for n, ws in decision['hypothesis_windows'].items()},
                          original_scores_exactly_unchanged=True, original_T05={n:brief(s) for n,s in case['original_scores_unchanged'].items()},
                          new_hypothesis_diagnostics_not_selection_basis={n:brief(s) for n,s in case['new_hypothesis_T05_diagnostics'].items()},
                          observation_references=refs))

text = (AUDIT/'audit_saved.py').read_text()
ast.parse(text)
assert text.index("'observation_references': _publish_observation") < text.index("authority.full('before_reference')") < text.index("_score_observations(h, record['cases']")
start = text.index('def _score_observations')
assert text.index('authority.require_reference_gate()', start) < text.index('old_result = read(', start)
js('.runtime/beat-unit-pareto-controls-actual-qualification/QUALIFIED.json', name='controls_qualification')
js('.runtime/beat-unit-pareto-runtime-actual-qualification/QUALIFIED.json', name='runtime_qualification')
read(Path(__file__), name='review_script')
for path, (physical, row) in list(HELD.items()):
    assert stamp(path) == physical
    read(path, row)
receipt = dict(schema='beat-unit-pareto-two-source-independent-metadata-qualification-v1',
               status='qualified_completed_experimental_run_with_no_bar_window_acceptance',
               review_method='Stdlib literal hashes, JSON associations, count arithmetic and static source-order review only; no project imports, audio/JAMS bodies, model execution or scorer rerun.',
               references=REFS, guard={k:guard[k] for k in ('status','returncode','command','limits','execution','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib','source_inventory_unchanged')},
               verification=dict(audit_freeze_rows=252, composer_freeze_rows=262, source_members=114,
                   original_local_metadata_reproved=len(HELD), literal_observation_files=16, literal_output_folder_files=17,
                   runtime_rows=20469, runtime_distributions=45, fingerprint_states=18, runtime_source_test_members=[114,125], experiment_roles=13,
                   score_count_arithmetic_checked=24, original_T05_score_objects_exactly_equal_prior_result=True,
                   annotation_order='Admitted source publishes both cases features, six hypotheses and decision (16 files), then full before_reference and required gate before old scores/JAMS parse. Original completed footer confirms terminal path; no independent event-time trace is claimed.',
                   remote_source_postflight='Parent reports actual source252 exit0/errors[]; all252 local identities independently match.',
                   remote_physical_proof='Attributed to completed cloud guard/component and qualified runtime composer. No local recreation of Linux runtime identity.'),
               cases=summaries, outcome=dict(cases=2, agreed_candidate_bar_windows=0, confident_automatic_profiles=0, fresh_network_forwards=0, checkpoint_loaded=False, original_T05_reclassified=False, P11=False, P22=False),
               limitations=['Two 22.324399-second performances of one composition; neither independent held-out evaluation nor broad genre evidence.',
                            'Ordinary Pareto is an outcome-informed revision. Passing finite controls does not establish musical correctness.',
                            'Zero accepted windows means zero incorrect admissions cannot establish useful recall or reliable bar understanding.',
                            'Pulse group counts do not establish notation; phrase, no-intro, vocal absence and natural separation quality remain unknown.',
                            'No automatic provider/intro activation or reinterpretation of original zero-of-eight T05 results.',
                            'All diagnostic scores are retained without post-result winner selection or tuning.'])
payload = (json.dumps(receipt, indent=2, sort_keys=True)+'\n').encode()
target = Path(__file__).with_name('QUALIFIED.json')
with target.open('xb') as stream:
    stream.write(payload)
assert target.read_bytes() == payload
print(json.dumps(dict(path=target.relative_to(ROOT).as_posix(), bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest(), status=receipt['status'], original_local_metadata_reproved=len(HELD))))
