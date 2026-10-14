"""Recorded metric consistency only; no scorer, audio, JAMS or model import."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import math
import os
import stat

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CLOUD = '/workspaces/djai-engine/'
LID = 'launch-8bc6ae8b20734a60814a6cd21594d3e7'
L = ROOT / '.runtime/cloud-reports' / LID
PREFIX = CLOUD + '.runtime/finite-b03-dbn-launch/' + LID + '/'
W = L / 'worker/b03-fixed-decoders-c5faf42db96947aea4ab791729291256'
BASE = ROOT / 'development/beat-this-final0-comparison-candidate'
RETAINED = {}


def require(value, message):
    if not value:
        raise ValueError(message)


def stamp(path):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and not path.is_symlink(), 'Nonregular metadata')
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def capture(path, expected=None):
    path = Path(path).absolute()
    require(path.is_relative_to(ROOT), 'Outside repository')
    require(path.suffix.lower() not in ('.wav', '.jams', '.ckpt', '.pt'), 'Prohibited media/reference/model body')
    before = stamp(path)
    data = path.read_bytes()
    require(stamp(path) == before, 'Changed metadata while reading')
    ref = dict(path=path.relative_to(ROOT).as_posix(), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    if expected:
        require((ref['bytes'], ref['sha256']) == (expected['bytes'], expected['sha256']), 'Byte mismatch: ' + ref['path'])
    if path in RETAINED:
        require(RETAINED[path] == (before, data), 'Original metadata changed')
    RETAINED[path] = (before, data)
    return data, ref


def read(path, expected=None):
    data, ref = capture(path, expected)
    return json.loads(data), ref


def cloud_meta(ref):
    require(ref['path'].startswith(PREFIX), 'Unexpected original launch reference')
    suffix = ref['path'][len(PREFIX):]
    require('..' not in Path(suffix).parts and not Path(suffix).is_absolute(), 'Unsafe copy path')
    return read(L / suffix, ref)


def near(actual, expected, name):
    require(type(actual) in (int, float) and math.isfinite(actual), 'Nonfinite ' + name)
    require(math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-12), 'Arithmetic mismatch: ' + name)


def score(row, predicted, reference):
    require(row['prediction_count'] == predicted and row['reference_count'] == reference, 'Count mismatch')
    pairs, errors, matches = row['matched_original_indices'], row['signed_errors_seconds'], row['matches']
    require(type(matches) is int and 0 <= matches <= min(predicted, reference), 'Invalid matches')
    require(len(pairs) == len(errors) == matches and row['tolerance_seconds'] == .07, 'Match/tolerance mismatch')
    require(all(len(p) == 2 and all(type(v) is int for v in p) and 0 <= p[0] < reference and 0 <= p[1] < predicted for p in pairs), 'Invalid indices')
    require(all(a[0] < b[0] and a[1] < b[1] for a, b in zip(pairs, pairs[1:])), 'Nonchronological matches')
    require(all(type(v) in (int, float) and math.isfinite(v) and abs(v) <= .07 + 1e-12 for v in errors), 'Error outside tolerance')
    near(row['precision'], matches / predicted if predicted else 0, 'precision')
    near(row['recall'], matches / reference if reference else 0, 'recall')
    near(row['f1'], 2 * matches / (predicted + reference) if predicted + reference else 0, 'F1')
    return dict(pairs)


def frame(row):
    require(type(row['exact_frame_numerator']) is int and type(row['exact_frame_denominator']) is int and row['exact_frame_denominator'] > 0, 'Invalid frame rational')
    value = Fraction(row['exact_frame_numerator'], row['exact_frame_denominator'])
    require(value.numerator == row['exact_frame_numerator'] and value.denominator == row['exact_frame_denominator'], 'Unreduced frame rational')
    require(type(row['nearest_source_frame']) is int and round(value) == row['nearest_source_frame'], 'Frame rounding mismatch')
    return value


def main():
    result, result_ref = read(W / 'results.json', dict(bytes=43642, sha256='cfb8ca265001e0bea4cb7bdad058fa19b8dce4ca4cace528b4b6b5215e61071c'))
    require(result['status'] == 'complete_development_comparison' and result['case_count'] == len(result['cases']) == 2, 'Result scope differs')
    require(result['confident_automatic_profiles'] == 0 and result['qualification'] == 'same_composition_development_only_no_provider_promotion', 'Unqualified promotion')
    require(result['selected_model_name'] == 'final0' and result['proof_schedule'] == 'three_full_original_runtime_barriers_v1', 'Wrong model/proof schedule')
    protocol, protocol_ref = read(BASE / 'B03-PROTOCOL.json', result['protocol_reference'])
    require((protocol_ref['bytes'], protocol_ref['sha256']) == (3160, 'dbe5bbc3b379760a7e6f0a09c0504dd2b6938fce018f0f3229450ac3d4709670'), 'Fixed protocol mismatch')
    require(protocol['measurement']['bars'] == 8 and protocol['measurement']['beat_tolerance_seconds'] == protocol['measurement']['downbeat_tolerance_seconds'] == .07, 'Changed metrics policy')
    launch, launch_ref = cloud_meta(result['launch_reference'])
    runtime, runtime_ref = read(ROOT / '.runtime/cloud-reports/b03-final0-dbn-runtime-admission1.json', result['runtime_admission_reference'])
    files = {v['path']: v for v in runtime['files']}
    require(len(files) == len(runtime['files']) == 20339, 'Runtime membership differs')
    require(runtime['checkpoint_reference'] == result['selected_model_reference'], 'Model/runtime mismatch')
    model = result['selected_model_reference']
    require(model['bytes'] == 81058141 and model['sha256'] == '8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331', 'Wrong FINAL0 checkpoint')
    acquisition = result['selected_model']
    require(acquisition['schema'] == 'beat-this-final0-acquisition-receipt-v1' and acquisition['model'] == 'final0' and {k:acquisition['checkpoint_reference'][k] for k in ('path','bytes','sha256')} == model and files[model['path']] == model, 'Model acquisition association differs')
    near(launch['execution']['deadline_monotonic'] - launch['execution']['started_monotonic'], 600, 'Original allowance')
    require(launch['execution']['deadline_monotonic'] == result['original_deadline_monotonic'] and launch['execution']['memory_mib'] == 3072 and launch['execution']['available_floor_mib'] == 256, 'Retimed or changed caps')
    members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py'))
    require(members == runtime['source_members'] and len(members) == 114, 'Current source membership differs')
    inventory = launch['execution']['implementation']['source_inventory']
    require(sorted(v['path'][len(CLOUD):] for v in inventory) == members and len(inventory) == 114, 'Launch source membership differs')
    source_refs = []
    for row in inventory:
        require(row['path'].startswith(CLOUD) and row['archive_path'].startswith(PREFIX + 'source-archive/'), 'Wrong source/archive namespace')
        data, ref = capture(ROOT / row['path'][len(CLOUD):], files[row['path']])
        original, archive_ref = capture(L / row['archive_path'][len(PREFIX):], dict(bytes=len(data), sha256=row['sha256']))
        require(data == original, 'Launch source archive differs')
        source_refs.append(ref)
    authorities = []
    for name in ('compare_final0.py', 'run_final0.py', 'authority.py', 'original-measure_b03.py.txt'):
        path = BASE / name
        data, ref = capture(path, files[CLOUD + path.relative_to(ROOT).as_posix()])
        authorities.append(ref)
    require(b'All four original predictions must be saved before gold' in RETAINED[BASE / 'compare_final0.py'][1], 'Missing unchanged ordering predicate')
    baseline, baseline_ref = read(ROOT / '.runtime/dbn-musical-review/QUALIFIED-ACTUAL.json', dict(bytes=13183, sha256='68d608b8603b083baa4015e79128743795bfaa27cc664650110566bd0b79238e'))
    old_result_ref = next(v for v in baseline['literal_records'] if v['path'].endswith('/results.json'))
    old_result, old_ref = read(ROOT / old_result_ref['path'], old_result_ref)
    require(old_result['selected_model_reference']['sha256'] == '6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b', 'Wrong original small0 baseline')
    require(old_result['protocol_reference']['bytes'] == protocol_ref['bytes'] and old_result['protocol_reference']['sha256'] == protocol_ref['sha256'], 'Comparison protocol changed')
    outputs, metrics, differences, logits_lengths = [result_ref, launch_ref], [], [], []
    failures = dict(missing_or_nonconsecutive_beats=0, missing_or_nonconsecutive_downbeats=0, source_capacity_failure=0)
    for index, (case, spec, old_case) in enumerate(zip(result['cases'], protocol['cases'], old_result['cases'])):
        require(case['id'] == old_case['id'] == spec['id'] and set(case['decoders']) == {'minimal', 'dbn'}, 'Fixed cases differ')
        source = dict(path=CLOUD + spec['audio_relative_path'], bytes=spec['audio_bytes'], sha256=spec['audio_sha256'])
        annotation = dict(path=CLOUD + spec['annotation_relative_path'], bytes=spec['annotation_bytes'], sha256=spec['annotation_sha256'])
        require(case['source_reference'] == old_case['source_reference'] == source and case['annotation_reference'] == old_case['annotation_reference'] == annotation, 'Changed edition')
        require(files[source['path']] == source and files[annotation['path']] == annotation, 'Edition absent from admitted metadata')
        require(launch['execution']['source_identities'][index] == dict(path=source['path'], size=source['bytes'], sha256=source['sha256']), 'Launch source identity differs')
        clock = case['native_source_clock']; native = clock['source_timeline']
        require(clock == old_case['native_source_clock'] and clock['source_sha256'] == source['sha256'], 'Changed native clock')
        require(native['frames'] == 984506 and native['sample_rate_hz'] == 44100 and native['channels'] == 1 and native['method'] == 'native_decoded_frame_count', 'Wrong native geometry')
        near(native['duration_seconds'], native['frames'] / native['sample_rate_hz'], 'Native duration')
        logits, lr = cloud_meta(case['original_logits_reference']); outputs.append(lr)
        require(logits['schema'] == 'original-beat-this-logits-v1' and logits['fps'] == 50 and logits['analysis_sample_rate_hz'] == 22050, 'Logits schema differs')
        require(logits['source_reference'] == source and logits['model_reference'] == model and logits['native_source_clock'] == clock, 'Logits lineage differs')
        require(len(logits['beat_logits']) == len(logits['downbeat_logits']) == 1117, 'Logit shape mismatch')
        require(all(type(v) in (int, float) and math.isfinite(v) for k in ('beat_logits', 'downbeat_logits') for v in logits[k]), 'Nonfinite logits')
        logits_lengths.append(len(logits['beat_logits']))
        for decoder in ('minimal', 'dbn'):
            row = case['decoders'][decoder]; scores = row['scores']
            prediction, pr = cloud_meta(row['prediction_reference']); outputs.append(pr)
            require(prediction['schema'] == 'fixed-decoder-prediction-v1' and prediction['decoder'] == decoder and prediction['provider_qualification'] == 'unknown', 'Prediction scope changed')
            require(prediction['original_logits_reference'] == case['original_logits_reference'] and prediction['source_reference'] == source, 'Same-logit/source association differs')
            rhythm = prediction['source_projected_prediction']['analysis']['rhythm']
            for raw, key in (('raw_beats_seconds', 'beats_seconds'), ('raw_downbeats_seconds', 'downbeats_seconds')):
                values = prediction[raw]
                require(all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in values) and all(a < b for a, b in zip(values, values[1:])), 'Invalid saved events')
                require(rhythm[key] == [v for v in values if v <= native['duration_seconds']], 'Native projection differs')
            bm = score(scores['beat_scores'], len(rhythm['beats_seconds']), 48)
            dm = score(scores['downbeat_scores'], len(rhythm['downbeats_seconds']), 12)
            require(set(scores['metrical_level_diagnostics']) == {'half_even', 'half_odd', 'double_interpolated'}, 'Diagnostic scope differs')
            for name, count in (('half_even', 24), ('half_odd', 24), ('double_interpolated', 95)):
                score(scores['metrical_level_diagnostics'][name], len(rhythm['beats_seconds']), count)
            coverage = scores['reference_coverage_seconds']
            require(coverage == old_case['decoders'][decoder]['scores']['reference_coverage_seconds'] and 0 <= coverage[0] < coverage[1] <= native['duration_seconds'], 'Coverage changed')
            near(scores['unannotated_tail_seconds'], native['duration_seconds'] - coverage[1], 'Unannotated tail')
            require(scores['confidence'] == 'not_calibrated_same_composition_development_reference' and scores['natural_phrase_no_intro_and_voice_absence'] == 'not_measured', 'Semantic promotion')
            require(scores['window_denominator'] == len(scores['windows']) == 4, 'Window denominator differs')
            passed_count = 0
            for first, window in enumerate(scores['windows']):
                begin, end = first * 4, (first + 8) * 4
                require(window['reference_start_beat_index'] == begin and window['reference_end_beat_index'] == end and window['reference_downbeat_indices'] == list(range(first, first + 9)), 'Window indices differ')
                require(window['bars'] == 8 and window['reference_meter'] == dict(numerator=4, denominator=4), 'Reference unit/meter changed')
                paired = [bm.get(v) for v in range(begin, end + 1)]; downs = [dm.get(v) for v in range(first, first + 9)]
                require(window['matching_predicted_beat_indices'] == paired and window['matching_predicted_downbeat_indices'] == downs, 'Window match list differs')
                cb = None not in paired and paired == list(range(paired[0], paired[0] + 33))
                cd = None not in downs and downs == list(range(downs[0], downs[0] + 9))
                endpoints = window['reference_source_endpoints']
                require(endpoints == old_case['decoders'][decoder]['scores']['windows'][first]['reference_source_endpoints'], 'Reference endpoint edition differs')
                require(len(endpoints) == 2 and frame(endpoints[0]) < frame(endpoints[1]), 'Invalid reference endpoints')
                capacity = all(0 <= frame(e) <= native['frames'] and 0 <= e['nearest_source_frame'] <= native['frames'] for e in endpoints)
                require(window['source_capacity_verified'] is capacity and window['beat_correspondence_complete_no_extra_between_endpoints'] is cb and window['downbeat_correspondence_complete_no_extra_between_endpoints'] is cd, 'Window predicate differs')
                passed = capacity and cb and cd
                require(window['observed_reference_unit_correspondence'] == ('passed_template_window' if passed else 'not_established'), 'Window outcome differs')
                if cb:
                    require(len(window['predicted_source_endpoints']) == 2, 'Missing predicted endpoints')
                    for e, p in zip(window['predicted_source_endpoints'], (paired[0], paired[-1])):
                        require(frame(e) == Fraction(rhythm['beats_seconds'][p]) * 44100, 'Predicted frame differs')
                else:
                    require(window['predicted_source_endpoints'] is None, 'Inferred incomplete endpoints')
                require(window['phrase_qualification'] == 'unavailable_no_phrase_reference' and window['intro_eligibility'] == 'not_qualified_by_this_development_measurement', 'Window promotion')
                passed_count += int(passed)
                failures['missing_or_nonconsecutive_beats'] += int(not cb); failures['missing_or_nonconsecutive_downbeats'] += int(not cd); failures['source_capacity_failure'] += int(not capacity)
            require(scores['template_windows_passing'] == passed_count == 0, 'Aggregate mismatch')
            metric = dict(case_id=case['id'], decoder=decoder, beats={k:scores['beat_scores'][k] for k in ('reference_count','prediction_count','matches','precision','recall','f1')}, downbeats={k:scores['downbeat_scores'][k] for k in ('reference_count','prediction_count','matches','precision','recall','f1')}, eight_bar_windows=dict(passing=passed_count, denominator=4), reference_coverage_seconds=coverage, unannotated_tail_seconds=scores['unannotated_tail_seconds'])
            metrics.append(metric)
            old_scores = old_case['decoders'][decoder]['scores']
            differences.append(dict(case_id=case['id'], decoder=decoder, final0_minus_small0_beat_f1=scores['beat_scores']['f1']-old_scores['beat_scores']['f1'], final0_minus_small0_downbeat_f1=scores['downbeat_scores']['f1']-old_scores['downbeat_scores']['f1'], additional_passing_eight_bar_windows=0, small0_beat_f1=old_scores['beat_scores']['f1'], small0_downbeat_f1=old_scores['downbeat_scores']['f1']))
    for path, (physical, data) in RETAINED.items():
        require(stamp(path) == physical and path.read_bytes() == data and stamp(path) == physical, 'Metadata changed before publication')
    require(members == sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py')), 'Source membership changed')
    report = dict(schema='independent-final0-musical-record-consistency-v1', status='recorded_metrics_and_lineage_consistent_no_intro_qualification', result_reference=result_ref, protocol_reference=protocol_ref, launch_reference=launch_ref, runtime_reference=runtime_ref, original_model_reference=model, baseline_qualification_reference=baseline_ref, baseline_result_reference=old_ref, source_authorities=authorities, current_114_source_references=source_refs, copied_literal_records=outputs, same_saved_logits_per_case=True, saved_original_logits=2, saved_prediction_count=4, logit_frames_per_source=logits_lengths, metric_rows=metrics, model_comparison=differences, eight_bar_totals=dict(minimal=dict(passing=0, denominator=8),dbn=dict(passing=0,denominator=8)), window_failure_counts_across_sixteen=failures, confident_automatic_profiles=0, original_limits=dict(deadline_seconds=600,process_tree_mib=3072,available_floor_mib=256), original_deadline_monotonic=result['original_deadline_monotonic'], source_membership_count=114, runtime_metadata_row_count=len(files), retained_local_metadata_buffers=len(RETAINED), original_local_physical_and_full_byte_reproof=True, whole_guard_runtime_and_archive_qualification='separate_CloudCI_review_not_reissued_here', ordering_basis='Pinned executed comparator lines245-259 require both source forwards and four saved predictions before the first annotation semantic read; local review does not infer order from file timestamps.', checks=['Finite saved logits and ordered decoder events','Same original logits and source model native-clock association per decoder','Chronological one-to-one match indices and original70ms error bounds','Precision recall and F1 arithmetic including diagnostic half/double counts','All16 windows recomputed from recorded match-index lists only','Exact rational frame normalization rounding and capacity','Fixed protocol source/JAMS editions and native clocks match original small0','Current114 fullbytes match original launch inventory and copied archives'], decision='FINAL0 improves all four minimal/DBN beat F1 comparisons against small0 and all downbeat comparisons, but neither decoder produces an admissible complete eight-bar window. No automatic intro or provider qualification follows.', limitations=['Two performances of one composition with development-template references and training-overlap limits; no held-out or genre-generalized claim.','Half/double metrical scores are diagnostics only and do not change physical-quarter reference labels.','Meter phrase no-intro voice absence and natural separation quality remain unqualified.','This review checks recorded arithmetic and metadata; no audio JAMS body checkpoint body scorer inference or target imports are read/executed.','Copied metadata establishes byte associations, not new Linux physical verification; CloudCI separately qualifies whole guard/runtime.'], author_actions=dict(stdlib_metadata_only=True,project_imports=False,numerical_execution=False,media_or_gold_body_reads=False,source_mutations=False))
    encoded = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    with (HERE/'QUALIFIED.json').open('xb') as f:
        f.write(encoded); f.flush(); os.fsync(f.fileno())
    require((HERE/'QUALIFIED.json').read_bytes() == encoded, 'Report publication differs')
    print(json.dumps(dict(path=str(HERE/'QUALIFIED.json'),bytes=len(encoded),sha256=hashlib.sha256(encoded).hexdigest(),metric_rows=metrics,window_failures=failures,model_comparison=differences),sort_keys=True))


if __name__ == '__main__':
    main()
