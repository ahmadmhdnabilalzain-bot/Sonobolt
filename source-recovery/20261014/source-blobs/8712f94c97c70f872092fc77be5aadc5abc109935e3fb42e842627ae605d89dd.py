"""Stdlib-only verification of copied, completed DBN comparison metadata.

No audio, JAMS body, checkpoint, third-party import, scorer execution or inference.
Only recorded counts, index lists, finite values and rational frame descriptors
are checked arithmetically. The actual cloud scorer retains reference authority.
"""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import math
import os
import stat

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BASE = ROOT / 'development/generated-intro-tempo-candidate/musical_qualification'
CLOUD = '/workspaces/djai-engine/'
GID = '994d589b420a42b1b376ac456321c75f'
LID = 'launch-66b39be9611d46558d8fffddcbc12675'
WID = 'b03-fixed-decoders-61b09c5dba5546d5ab31278c8fc53a95'
G = ROOT / '.runtime/cloud-reports' / ('guarded-' + GID)
L = ROOT / '.runtime/cloud-reports' / LID
W = L / 'worker' / WID
LCLOUD = CLOUD + '.runtime/finite-b03-dbn-launch/' + LID + '/'
RETAINED = {}


def require(value, message):
    if not value:
        raise ValueError(message)


def stamp(path):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and not path.is_symlink(), 'Nonregular local metadata: ' + str(path))
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def capture(path, expected=None):
    path = Path(path).absolute()
    require(path.is_relative_to(ROOT), 'Outside owned repository metadata')
    require(path.suffix.lower() not in ('.wav', '.jams', '.ckpt', '.pt'), 'Media/reference/model body prohibited')
    before = stamp(path)
    data = path.read_bytes()
    require(stamp(path) == before, 'Local metadata changed while reading')
    ref = {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    if expected is not None:
        require((ref['bytes'], ref['sha256']) == (expected['bytes'], expected['sha256']), 'Byte mismatch: ' + ref['path'])
    if path in RETAINED:
        require(RETAINED[path] == (before, data), 'Original local buffer changed')
    RETAINED[path] = (before, data)
    return data, ref


def read(path, expected=None):
    data, ref = capture(path, expected)
    return json.loads(data), ref


def triple(path, size, digest):
    return {'path': path, 'bytes': size, 'sha256': digest}


def cloud_meta(reference):
    path = reference['path']
    require(path.startswith(LCLOUD), 'Unexpected launch metadata reference')
    relative = path[len(LCLOUD):]
    require('..' not in Path(relative).parts and not Path(relative).is_absolute(), 'Unsafe copied reference')
    return read(L / relative, reference)


def near(a, b, label):
    require(type(a) in (float, int) and math.isfinite(a), 'Nonfinite ' + label)
    require(math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12), 'Arithmetic mismatch: ' + label)


def event_vector(values, label):
    require(isinstance(values, list) and len(values) <= 60001, 'Unbounded event list: ' + label)
    require(all(type(v) in (float, int) and math.isfinite(v) and v >= 0 for v in values), 'Invalid events: ' + label)
    require(all(a < b for a, b in zip(values, values[1:])), 'Unordered events: ' + label)


def recorded_score(scores, prediction_count, reference_count):
    # Verify reported arithmetic and one-to-one index structure, not gold matching.
    require(scores['prediction_count'] == prediction_count and scores['reference_count'] == reference_count, 'Recorded event counts differ')
    pairs = scores['matched_original_indices']
    errors = scores['signed_errors_seconds']
    matches = scores['matches']
    require(type(matches) is int and len(pairs) == len(errors) == matches, 'Match count differs')
    require(scores['tolerance_seconds'] == .07, 'Changed tolerance')
    require(all(len(p) == 2 and all(type(v) is int for v in p) and 0 <= p[0] < reference_count and 0 <= p[1] < prediction_count for p in pairs), 'Invalid match indices')
    require(all(a[0] < b[0] and a[1] < b[1] for a, b in zip(pairs, pairs[1:])), 'Matches are not one-to-one chronological')
    require(all(type(v) in (int, float) and math.isfinite(v) and abs(v) <= .07 + 1e-12 for v in errors), 'Recorded error exceeds original tolerance')
    near(scores['precision'], matches / prediction_count if prediction_count else 0, 'precision')
    near(scores['recall'], matches / reference_count if reference_count else 0, 'recall')
    near(scores['f1'], 2 * matches / (reference_count + prediction_count) if reference_count + prediction_count else 0, 'F1')
    return dict(pairs)


def frame_descriptor(row):
    require(type(row['exact_frame_numerator']) is int and type(row['exact_frame_denominator']) is int and row['exact_frame_denominator'] > 0, 'Invalid frame rational')
    value = Fraction(row['exact_frame_numerator'], row['exact_frame_denominator'])
    require(value.numerator == row['exact_frame_numerator'] and value.denominator == row['exact_frame_denominator'], 'Unnormalized rational')
    require(type(row['nearest_source_frame']) is int and row['nearest_source_frame'] == round(value), 'Frame rounding differs')
    return value


def main():
    checklist, checklist_ref = read(HERE / 'INTAKE-CHECKLIST.json', triple('', 12385, '59cc731cca5229e8b487e284fd5f84c84c7ed56fc389fbace127a43aadbb5715'))
    guard, guard_ref = read(G / 'result.json')
    stdout, stdout_ref = capture(G / 'stdout.txt')
    stderr, stderr_ref = capture(G / 'stderr.txt')
    require(guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True, 'Guard did not complete unchanged')
    require(guard['stdout_sha256'] == stdout_ref['sha256'] and guard['stderr_sha256'] == stderr_ref['sha256'] and stderr == b'', 'Original stream digest differs')
    require(len(stdout.splitlines()) == 1, 'Unexpected stdout beyond terminal footer')
    footer = json.loads(stdout)
    require(footer['terminal_finite_b03_fixed_decoders_complete'] is True, 'No actual terminal footer')
    result, result_ref = cloud_meta(footer['result_reference'])
    require(result_ref['bytes'] == 37733 and result_ref['sha256'] == '0cc7ec30697bb6b0c2f3c78e08d2edd191a6ac55305812a1ce7df8144cc553db', 'Unexpected completed result')
    require(result['status'] == 'complete_development_comparison' and result['case_count'] == len(result['cases']) == 2 and result['confident_automatic_profiles'] == 0, 'Result scope/status differs')
    require(result['qualification'] == 'same_composition_development_only_no_provider_promotion', 'Unexpected promotion')
    launch, launch_ref = cloud_meta(result['launch_reference'])
    runtime, runtime_ref = read(ROOT / '.runtime/cloud-reports/b03-fixed-dbn-runtime-admission1.json', result['runtime_admission_reference'])
    require((runtime_ref['bytes'], runtime_ref['sha256']) == (7771802, '99c85441800edbaac8451ba03c5d90005cfcd25c845aa7fde371dc6b91ed6457'), 'Wrong admitted runtime')
    require(runtime['schema'] == 'b03-fixed-dbn-runtime-admission-v1' and runtime['madmom_models_included'] is False, 'Runtime/schema or model scope differs')
    runtime_files = {row['path']: row for row in runtime['files']}
    require(len(runtime_files) == len(runtime['files']) == 20299, 'Runtime duplicate/count differs')
    require(sum(row['bytes'] for row in runtime['files']) == 1473302133, 'Runtime logical bytes differ')
    protocol, protocol_ref = read(BASE / 'B03-PROTOCOL.json', result['protocol_reference'])
    require((protocol_ref['bytes'], protocol_ref['sha256']) == (3160, 'dbe5bbc3b379760a7e6f0a09c0504dd2b6938fce018f0f3229450ac3d4709670'), 'Protocol changed')
    require(protocol['measurement']['bars'] == 8 and protocol['measurement']['beat_tolerance_seconds'] == protocol['measurement']['downbeat_tolerance_seconds'] == .07, 'Metric policy changed')
    require(result['selected_model_reference'] == runtime['checkpoint_reference'], 'Checkpoint association differs')
    require(result['selected_model_reference']['sha256'] == '6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b', 'Wrong checkpoint')
    require(result['selected_model']['sha256'] == result['selected_model_reference']['sha256'] and result['selected_model']['bytes'] == result['selected_model_reference']['bytes'] == 8451101, 'Selected model differs')
    require(runtime_files[runtime['checkpoint_reference']['path']] == runtime['checkpoint_reference'], 'Checkpoint not in admitted closure')
    pins, pins_ref = read(ROOT / '.runtime/EARNED-ADMISSION-INTEGRATED-PINS.json', triple('', 79205, '80447af02d8f497032c1c9809199ee932923ab922418a0bd323204489d9bb234'))
    require(len(pins['files']) == 244 and pins['source_python_count'] == 114 and pins['test_python_count'] == 125, 'Current admission count differs')
    for name, expected in pins['files'].items():
        capture(ROOT / name, expected)
    source_names = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    test_names = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py'))
    require(source_names == runtime['source_members'] and len(source_names) == 114, 'Source membership differs')
    require(test_names == runtime['test_members'] and len(test_names) == 125, 'Test membership differs')
    launch_hashes = {CLOUD + name: pins['files'][name]['sha256'] for name in source_names}
    require(launch_hashes == guard['source_hashes_at_launch'], 'Actual launch source hashes differ')
    for name in source_names + test_names:
        require(runtime_files[CLOUD + name] == dict(path=CLOUD + name, **pins['files'][name]), 'Runtime source/test row differs')
    limits = {'process_tree_mib': 3072, 'available_floor_mib': 256, 'deadline_seconds': 600, 'minimum_launch_mib': 1536}
    require(guard['limits'] == limits, 'Changed original guard limits')
    ge, le = guard['execution'], launch['execution']
    near(ge['deadline_monotonic'] - ge['started_monotonic'], 600, 'Original 600-second grant')
    for key in ('started_monotonic', 'deadline_monotonic', 'supervisor_pid', 'supervisor_birth'):
        require(le[key] == ge[key], 'Retimed/reparented launch')
    require(footer['original_started_monotonic'] == ge['started_monotonic'] and footer['original_deadline_monotonic'] == result['original_deadline_monotonic'] == ge['deadline_monotonic'], 'Footer/result retimed original allowance')
    require(le['memory_mib'] == 3072 and le['available_floor_mib'] == 256, 'Launch resource cap differs')
    require(0 < guard['elapsed_seconds'] < 600 and guard['peak_process_tree_rss_mib'] < 3072 and guard['minimum_sampled_available_memory_mib'] >= 256, 'Observed guard budget exceeded')
    command = ['.venv/bin/python', '-B', CLOUD + 'development/generated-intro-tempo-candidate/musical_qualification/temporal_comparison/two_case_admission/run_dbn.py', '--runtime', result['runtime_admission_reference']['path'], '--runtime-bytes', '7771802', '--runtime-sha256', runtime_ref['sha256']]
    require(guard['command'] == command, 'Actual command differs from admitted original command')
    inventory = le['implementation']['source_inventory']
    require(len(inventory) == 114 and len({row['path'] for row in inventory}) == 114, 'Actual original production inventory membership differs')
    archive_refs = []
    for row in inventory:
        require(row['path'].startswith(CLOUD) and row['archive_path'].startswith(LCLOUD + 'source-archive/'), 'Archive path outside original authority')
        original, original_ref = capture(ROOT / row['path'][len(CLOUD):])
        archive, archive_ref = capture(L / row['archive_path'][len(LCLOUD):])
        require(original == archive and archive_ref['sha256'] == row['sha256'], 'Copied original source archive differs')
        require(runtime_files[row['path']] == triple(row['path'], len(original), row['sha256']), 'Archived code is outside admitted closure')
        archive_refs.append(archive_ref)
    require(sorted(row['path'] for row in inventory if row['path'].startswith(CLOUD + 'src/djai/')) == sorted(launch_hashes), 'Original archive source coverage differs')
    source_authorities = []
    for relative, size, digest in [
        ('temporal_comparison/compare_decoders.py', 18785, '03c06d63b995aac7a86923e18581767b9f25aaa7f8a57d994629aaaaf4a42141'),
        ('temporal_comparison/original-measure_b03.py.txt', 22832, 'd1a27921206f7ae296a0153b9adbcb73b33c6d0f1e2660b97a7bda8537e921b4'),
        ('temporal_comparison/two_case_admission/run_dbn.py', 17715, '5d2c600cb231e5a6f98cedfb7f5109f98bd345675f1e871e9a7dad903c37df3a'),
        ('guard_b03.py', 5982, '4d88519bd96816fb5f095eb94f8f3f4330903930ff9352be0115d16de2370eb4')]:
        original, ref = capture(BASE / relative, triple('', size, digest)); source_authorities.append(ref)
        archived, archive_ref = capture(L / 'source-archive' / Path(relative).name, ref)
        require(archived == original, 'Original helper archive differs')
        require(runtime_files[CLOUD + ref['path']] == triple(CLOUD + ref['path'], size, digest), 'Helper outside admitted runtime')
        archive_refs.append(archive_ref)
    require(len(archive_refs) == 118 and {Path(ref['path']).name for ref in archive_refs} == {p.name for p in (L / 'source-archive').iterdir()}, 'Actual combined production/helper archive membership differs')
    controls, controls_ref = read(ROOT / '.runtime/dbn-controls-qualification/QUALIFIED.json', triple('', 5884, 'fd84b62eaa5d5236cf1d3c26cd71df9476a881b8d93e34e1c07eee8ec235715a'))
    require(len(controls['case_ids']) == 9 and controls['guard_id'] == 'c11f404b4e9f4a5283bd441457db193a', 'Wrong ordering software controls')
    runtime_peer, runtime_peer_ref = read(ROOT / '.runtime/dbn-runtime-qualification-ci/QUALIFIED.json')
    require(runtime_peer['runtime_reference'] == result['runtime_admission_reference'], 'Runtime peer authority differs')
    peer, peer_ref = read(ROOT / '.runtime/dbn-two-source-guard-qualification/QUALIFIED.json')
    require(peer['guard_id'] == GID and peer['result_reference']['sha256'] == result_ref['sha256'], 'Guard peer authority differs')
    outputs = [result_ref, launch_ref]
    metrics = []
    failed_window_counts = {'missing_or_nonconsecutive_beats': 0, 'missing_or_nonconsecutive_downbeats': 0, 'source_capacity_failure': 0}
    logit_lengths = []
    for index, (case, spec) in enumerate(zip(result['cases'], protocol['cases'])):
        require(case['id'] == spec['id'] and set(case['decoders']) == {'minimal', 'dbn'}, 'Changed fixed case/decoder set')
        source = triple(CLOUD + spec['audio_relative_path'], spec['audio_bytes'], spec['audio_sha256'])
        annotation = triple(CLOUD + spec['annotation_relative_path'], spec['annotation_bytes'], spec['annotation_sha256'])
        require(case['source_reference'] == source and case['annotation_reference'] == annotation, 'Wrong source/reference edition')
        require(runtime_files[source['path']] == source and runtime_files[annotation['path']] == annotation, 'Original editions not admitted')
        require(le['source_identities'][index] == {'path': source['path'], 'size': source['bytes'], 'sha256': source['sha256']}, 'Launch source binding differs')
        clock = case['native_source_clock']; native = clock['source_timeline']
        require(clock['source_sha256'] == source['sha256'] and native['frames'] == 984506 and native['sample_rate_hz'] == 44100 and native['channels'] == 1, 'Native clock differs')
        near(native['duration_seconds'], native['frames'] / native['sample_rate_hz'], 'Native frame duration')
        near(clock['source_duration_seconds'], native['container_duration_seconds'], 'Container duration')
        logits, logits_ref = cloud_meta(case['original_logits_reference']); outputs.append(logits_ref)
        require(logits['schema'] == 'original-beat-this-logits-v1' and logits['fps'] == 50 and logits['analysis_sample_rate_hz'] == 22050, 'Changed saved logit policy')
        require(logits['source_reference'] == source and logits['model_reference'] == result['selected_model_reference'] and logits['native_source_clock'] == clock, 'Saved logit source/model/clock differs')
        require(0 < len(logits['beat_logits']) == len(logits['downbeat_logits']) <= 60001, 'Unbounded/mismatched logits')
        require(all(type(v) in (float, int) and math.isfinite(v) for key in ('beat_logits', 'downbeat_logits') for v in logits[key]), 'Nonfinite original logits')
        logit_lengths.append(len(logits['beat_logits']))
        for decoder in ('minimal', 'dbn'):
            row = case['decoders'][decoder]
            prediction, prediction_ref = cloud_meta(row['prediction_reference']); outputs.append(prediction_ref)
            require(prediction['schema'] == 'fixed-decoder-prediction-v1' and prediction['decoder'] == decoder and prediction['provider_qualification'] == 'unknown', 'Unexpected predictor/schema/qualification')
            require(prediction['original_logits_reference'] == case['original_logits_reference'] and prediction['source_reference'] == source, 'Decoder did not bind same saved logits/source')
            rhythm = prediction['source_projected_prediction']['analysis']['rhythm']
            for rawkey, key in (('raw_beats_seconds', 'beats_seconds'), ('raw_downbeats_seconds', 'downbeats_seconds')):
                event_vector(prediction[rawkey], rawkey)
                require(rhythm[key] == [v for v in prediction[rawkey] if v <= native['duration_seconds']], 'Changed native source projection')
            scores = row['scores']
            beatmap = recorded_score(scores['beat_scores'], len(rhythm['beats_seconds']), 48)
            downmap = recorded_score(scores['downbeat_scores'], len(rhythm['downbeats_seconds']), 12)
            require(set(scores['metrical_level_diagnostics']) == {'half_even', 'half_odd', 'double_interpolated'}, 'Unexpected metrical diagnostic scope')
            for name, count in (('half_even', 24), ('half_odd', 24), ('double_interpolated', 95)):
                recorded_score(scores['metrical_level_diagnostics'][name], len(rhythm['beats_seconds']), count)
            coverage = scores['reference_coverage_seconds']
            require(len(coverage) == 2 and 0 <= coverage[0] < coverage[1] <= native['duration_seconds'], 'Invalid recorded coverage')
            near(scores['unannotated_tail_seconds'], native['duration_seconds'] - coverage[1], 'Unannotated tail')
            require(scores['confidence'] == 'not_calibrated_same_composition_development_reference' and scores['natural_phrase_no_intro_and_voice_absence'] == 'not_measured', 'Unexpected confidence/semantic claim')
            require(scores['window_denominator'] == len(scores['windows']) == 12 - 8 == 4, 'Changed window denominator')
            passed_count = 0
            for first, window in enumerate(scores['windows']):
                begin, end = first * 4, (first + 8) * 4
                require(window['reference_start_beat_index'] == begin and window['reference_end_beat_index'] == end and window['bars'] == 8 and window['reference_meter'] == {'numerator': 4, 'denominator': 4}, 'Changed explicit template span/meter')
                require(window['reference_downbeat_indices'] == list(range(first, first + 9)), 'Changed nine-downbeat endpoint selection')
                paired = [beatmap.get(v) for v in range(begin, end + 1)]
                downpaired = [downmap.get(v) for v in range(first, first + 9)]
                require(window['matching_predicted_beat_indices'] == paired and window['matching_predicted_downbeat_indices'] == downpaired, 'Window mappings differ from recorded original matches')
                require(len(paired) == 33 and len(downpaired) == 9, 'Incomplete original reference endpoint list')
                complete_beats = None not in paired and paired == list(range(paired[0], paired[0] + len(paired)))
                complete_down = None not in downpaired and downpaired == list(range(downpaired[0], downpaired[0] + len(downpaired)))
                endpoints = window['reference_source_endpoints']
                require(len(endpoints) == 2 and frame_descriptor(endpoints[0]) < frame_descriptor(endpoints[1]), 'Invalid reference source endpoints')
                source_ok = all(0 <= e['nearest_source_frame'] <= native['frames'] for e in endpoints)
                require(window['source_capacity_verified'] is source_ok, 'Source capacity flag differs')
                require(window['beat_correspondence_complete_no_extra_between_endpoints'] is complete_beats and window['downbeat_correspondence_complete_no_extra_between_endpoints'] is complete_down, 'Stored complete correspondence flags differ')
                passed = source_ok and complete_beats and complete_down
                require(window['observed_reference_unit_correspondence'] == ('passed_template_window' if passed else 'not_established'), 'Stored window outcome differs from strict predicate')
                if complete_beats:
                    require(len(window['predicted_source_endpoints']) == 2, 'Missing complete predicted endpoints')
                    for ep, pred_index in zip(window['predicted_source_endpoints'], (paired[0], paired[-1])):
                        require(frame_descriptor(ep) == Fraction(rhythm['beats_seconds'][pred_index]) * native['sample_rate_hz'], 'Predicted native endpoint differs')
                else:
                    require(window['predicted_source_endpoints'] is None, 'Inferred endpoint despite incomplete beat correspondence')
                require(window['phrase_qualification'] == 'unavailable_no_phrase_reference' and window['intro_eligibility'] == 'not_qualified_by_this_development_measurement', 'Window semantic promotion')
                passed_count += int(passed)
                failed_window_counts['missing_or_nonconsecutive_beats'] += int(not complete_beats)
                failed_window_counts['missing_or_nonconsecutive_downbeats'] += int(not complete_down)
                failed_window_counts['source_capacity_failure'] += int(not source_ok)
            require(scores['template_windows_passing'] == passed_count == 0, 'Window aggregate differs')
            metrics.append({'case_id': case['id'], 'decoder': decoder,
                'beats': {k: scores['beat_scores'][k] for k in ('reference_count', 'prediction_count', 'matches', 'precision', 'recall', 'f1')},
                'downbeats': {k: scores['downbeat_scores'][k] for k in ('reference_count', 'prediction_count', 'matches', 'precision', 'recall', 'f1')},
                'eight_bar_windows': {'passing': passed_count, 'denominator': len(scores['windows'])},
                'reference_coverage_seconds': coverage, 'unannotated_tail_seconds': scores['unannotated_tail_seconds']})
    require(logit_lengths == [1117, 1117] and len(outputs) == 8, 'Wrong literal output set')
    differences = []
    for case in protocol['cases']:
        m, d = [next(v for v in metrics if v['case_id'] == case['id'] and v['decoder'] == decoder) for decoder in ('minimal', 'dbn')]
        differences.append({'case_id': case['id'], 'dbn_minus_minimal_beat_f1': d['beats']['f1'] - m['beats']['f1'], 'dbn_minus_minimal_downbeat_f1': d['downbeats']['f1'] - m['downbeats']['f1'], 'additional_passing_eight_bar_windows': 0})
    for path, (physical, data) in RETAINED.items():
        require(stamp(path) == physical and path.read_bytes() == data and stamp(path) == physical, 'Original local file changed before receipt')
    require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py')) == source_names, 'Source membership changed at end')
    require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').rglob('*.py')) == test_names, 'Test membership changed at end')
    qualification = {
        'schema': 'independent-b03-dbn-completed-metadata-review-v1',
        'status': 'completed_execution_and_recorded_metric_consistency_qualified_no_intro_promotion',
        'guard_id': GID,
        'literal_records': [guard_ref, stdout_ref, stderr_ref] + outputs,
        'pre_result_checklist_reference': checklist_ref,
        'runtime_reference': runtime_ref, 'current_capture_reference': pins_ref,
        'source_authorities': source_authorities,
        'prior_software_controls_reference': controls_ref,
        'independent_runtime_review_reference': runtime_peer_ref,
        'independent_guard_review_reference': peer_ref,
        'original_command': command, 'original_execution': ge, 'limits': limits,
        'elapsed_seconds': guard['elapsed_seconds'], 'peak_process_tree_rss_mib': guard['peak_process_tree_rss_mib'],
        'minimum_sampled_available_memory_mib': guard['minimum_sampled_available_memory_mib'],
        'actual_guard_completed_zero_and_terminal_footer_associated': True,
        'actual_guard_reports_source_114_unchanged': True,
        'local_current_capture_244_full_bytes_verified': True,
        'actual_archive_count': 118, 'actual_source_archive_count': 114,
        'runtime_metadata_rows': 20299, 'runtime_logical_bytes': 1473302133,
        'local_retained_buffer_count': len(RETAINED), 'local_original_physical_and_full_bytes_reproved': True,
        'case_count': 2, 'saved_original_logits': 2, 'saved_prediction_count': 4, 'logit_frames_per_source': logit_lengths,
        'same_saved_logits_per_case': True,
        'prediction_reference_order': {
            'basis': 'Exact executed comparator lines 192-240 and immutable original helper; both source forwards and four prediction publications occur before the first JAMS semantic read. The actual zero-exit/footer and qualified nine software controls support reached orchestration.',
            'semantic_jams_reads_opened_locally': 0,
            'timestamp_only_ordering_claim': False,
            'annotation_bytes_prehashed_on_cloud': True},
        'recorded_metric_consistency_checks': ['finite saved logits/events', 'unchanged native source-capacity projection', '48/12 reference counts and actual saved prediction counts', 'one-to-one chronological bounded match indices and recorded errors within70ms', 'precision/recall/F1 arithmetic', 'all16 stored window predicates from recorded original match indices', 'normalized exact frame rationals and source capacity', 'four windows per source per decoder, no extrapolated last downbeat', 'diagnostic half/double scores remain separate and never replace original predictions'],
        'metric_rows': metrics, 'per_case_differences': differences,
        'eight_bar_totals': {'minimal': {'passing': 0, 'denominator': 8}, 'dbn': {'passing': 0, 'denominator': 8}},
        'window_failure_counts_across_sixteen': failed_window_counts,
        'decision': 'DBN is not promoted: no additional valid eight-bar window, mixed beat changes, and worse downbeat F1 on both fixed performances.',
        'confident_automatic_profiles': 0,
        'limitations': [
            'Two fixed performances of one composition; development-template references and training overlap do not establish held-out accuracy or genre generalization.',
            'This local review checks copied metadata and arithmetic consistency. It does not rescore JAMS, decode media, execute project code, run a model or verify Linux runtime leaves physically.',
            'Original cloud driver/scorer/guard and admitted runtime carry source, model, native and reference-byte execution authority; downloaded metadata alone is not a new host-physical receipt.',
            'No calibrated meter, phrase boundary, natural no-intro condition, singing absence, source separation quality, pair compatibility or generated-intro provider activation is established.',
            'Reference coverage ends before source duration; the unannotated tail is explicitly retained.',
            'The observed guard elapsed is close to the original600-second limit; no larger allowance or runtime guarantee is inferred.'],
        'author_actions': {'stdlib_metadata_only': True, 'project_imports': False, 'numerical_execution': False, 'media_or_jams_body_reads': False, 'source_mutations': False}}
    qualification['local_checker_note'] = 'Initial metadata-only checker stopped before publication when it conflated the114 production inventory rows with118 archive leaves. Corrected check separately proves114 production entries plus4 admitted helper archives; no cloud rerun or result/source change.'
    encoded = (json.dumps(qualification, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    output = HERE / 'QUALIFIED-ACTUAL.json'
    with output.open('xb') as f:
        f.write(encoded); f.flush(); os.fsync(f.fileno())
    require(output.read_bytes() == encoded, 'Qualification publication differs')
    print(json.dumps({'status': qualification['status'], 'path': output.relative_to(ROOT).as_posix(), 'bytes': len(encoded), 'sha256': hashlib.sha256(encoded).hexdigest(), 'metric_rows': metrics, 'differences': differences, 'window_failure_counts': failed_window_counts}, sort_keys=True))


if __name__ == '__main__':
    main()
