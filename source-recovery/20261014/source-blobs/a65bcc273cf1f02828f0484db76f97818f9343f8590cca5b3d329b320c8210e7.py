"""Independent JSON/byte association review only. Never opens an audio leaf."""
import argparse
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READY = ROOT/'development/natural-voice-constructed-reference-candidate/ready'
FREEZE_PIN = (25739, '0a59fad122a39ed8d3c27cf3abca5da816181b180fe1259ec323603789289cb9')
CLOUD = '/workspaces/djai-engine/'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def raw(path, maximum=16*1024**2):
    path = Path(path)
    require(path.suffix.lower() not in ('.wav', '.mp3', '.flac', '.ogg', '.pt', '.ckpt'), 'Media/model reads forbidden.')
    require(path.stat().st_size <= maximum, 'Metadata bound exceeded.')
    data = path.read_bytes()
    return data, {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def read(path, expected=None):
    data, identity = raw(path)
    if expected is not None:
        require(identity == {k: expected[k] for k in ('bytes', 'sha256')}, 'Literal metadata reference differs: '+str(path))
    value = json.loads(data, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    return value, identity


def finite(value, minimum=None):
    require(type(value) in (int, float) and math.isfinite(value), 'Finite scalar required.')
    if minimum is not None:
        require(value >= minimum, 'Scalar below declared bound.')
    return value


def close(left, right):
    require(math.isclose(left, right, rel_tol=1e-10, abs_tol=1e-12), 'Reported scalar arithmetic is inconsistent.')


def ratio(row):
    if row['ratio'] is None:
        require(row['status'] == 'unknown_zero_reference_energy' and row['db'] is None, 'Unknown denominator was mislabeled.')
        return None
    value = finite(row['ratio'], 0)
    require(row['status'] == 'measured' and row['exact_zero'] == (value == 0), 'Ratio state differs.')
    if value:
        close(finite(row['db']), 10*math.log10(value))
    else:
        require(row['db'] is None, 'Exact zero ratio uses null logarithm.')
    return value


def check_measurement(row, sample_values):
    require(row['sample_values'] == sample_values, 'Wrong scalar measurement extent.')
    require(row['quality_activated'] is False and row['vocal_absence_certified'] is False, 'Unexpected quality/absence promotion.')
    aa, vv, av = (finite(row[key]) for key in ('accompaniment_energy', 'vocal_energy', 'accompaniment_vocal_dot'))
    require(aa >= 0 and vv >= 0, 'Negative reference energy.')
    finite(row['mixture_quantization_error_energy'], 0)
    direct, noop, zero = (ratio(row[key]) for key in ('accompaniment_error', 'no_op_error', 'zero_output_error'))
    if aa:
        require(zero == 1 and direct is not None and noop is not None, 'Nonzero accompaniment reference lost denominator.')
        require(row['beats_noop_and_zero'] == (direct < min(noop, 1.0)), 'Direct raw-gain comparison differs.')
    else:
        require(direct is None and noop is None and zero is None and row['beats_noop_and_zero'] is None, 'Silent accompaniment became a measured score.')
    projection = row['projection']
    if aa == 0 or vv == 0:
        require(projection['status'] == 'unknown_silent_reference' and projection['alpha_A'] is None and projection['alpha_V'] is None, 'Silent reference acquired projection.')
    else:
        determinant = (aa*vv-av*av)/(aa*vv)
        close(finite(projection['relative_determinant']), determinant)
        close(finite(projection['cross_correlation']), av/math.sqrt(aa*vv))
        if determinant <= 1e-6:
            require(projection['status'] == 'unknown_correlated_references' and projection['alpha_A'] is None and projection['alpha_V'] is None, 'Correlated reference acquired projection.')
        else:
            require(projection['status'] == 'identifiable_zero_lag_components', 'Identifiable projection status differs.')
            alpha_a = finite(projection['alpha_A']); alpha_v = finite(projection['alpha_V'])
            close(finite(projection['accompaniment_gain_error']), alpha_a-1)
            close(finite(projection['vocal_component_energy_ratio'], 0), alpha_v**2)
            noop_v = finite(projection['no_op_alpha_V'])
            require(projection['improves_identifiable_vocal_component'] == (abs(alpha_v) < abs(noop_v)), 'Projection comparison differs.')
            residual = finite(projection['unexplained_residual_energy'], 0)
            close(ratio(projection['unexplained_residual_ratio']), residual/(aa+vv))


def main():
    parser = argparse.ArgumentParser()
    for name in ('guard', 'stdout', 'stderr', 'summary', 'lineage', 'launch', 'worker-result', 'worker-status', 'worker-request', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    freeze_raw, freeze_id = raw(READY/'READY-FREEZE.json')
    require((freeze_id['bytes'], freeze_id['sha256']) == FREEZE_PIN, 'Original ready freeze changed.')
    freeze = json.loads(freeze_raw)
    for name, expected in freeze['files'].items():
        require(raw(READY/name)[1] == expected, 'Ready source changed: '+name)
    for name, expected in freeze['external_files'].items():
        require(raw(ROOT/name)[1] == expected, 'Original external metadata/source changed: '+name)
    config, _ = read(READY/'CONFIG.json')
    protocol, protocol_id = read(READY/'PROTOCOL.json')
    runtime, _ = read(ROOT/'.runtime/cloud-reports/natural-voice-constructed-runtime-admission.json', config['runtime_admission_reference'])
    expected_code = {CLOUD+name: next(r['sha256'] for r in runtime['files'] if r['path'] == CLOUD+name) for name in runtime['source_members']}
    guard, guard_id = read(args.guard)
    stdout, stdout_id = raw(args.stdout); stderr, stderr_id = raw(args.stderr)
    require(guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True, 'Original guard did not complete unchanged.')
    require(guard['command'] == freeze['command'][freeze['command'].index('--')+1:], 'Actual inner command differs.')
    require(guard['limits'] == {'process_tree_mib':3072, 'available_floor_mib':256, 'deadline_seconds':600, 'minimum_launch_mib':1536}, 'Guard limits changed.')
    require(guard['stdout_sha256'] == stdout_id['sha256'] and guard['stderr_sha256'] == stderr_id['sha256'], 'Literal stream hashes differ.')
    require(guard['source_hashes_at_launch'] == expected_code, 'Original launched source114 differs.')
    for key in ('source_hashes_at_end', 'source_hashes_at_finish'):
        if key in guard:
            require(guard[key] == expected_code, 'Original terminal source hashes differ.')
    lines = [json.loads(line) for line in stdout.splitlines() if line.strip()]
    require(len(lines) == 2 and lines[0]['phase'] == 'summary_published_before_terminal_proof', 'Unexpected original stdout sequence.')
    summary_ref = lines[0]['summary_reference']
    require(lines[-1] == {'terminal_constructed_reference_complete':True, 'summary_reference':summary_ref}, 'Exact completed terminal footer missing.')
    summary, summary_id = read(args.summary, summary_ref)
    require(summary['schema'] == 'constructed-natural-reference-measurement-v1' and summary['status'] == 'published_requires_terminal_footer_conditional_diagnostic_only', 'Summary schema/status changed.')
    for key in ('runtime_admission_reference', 'source_admission_reference'):
        require(summary[key] == config[key], 'Summary admission identity differs.')
    require(summary['protocol_reference'] == {'path':CLOUD+'development/natural-voice-constructed-reference-candidate/ready/PROTOCOL.json', **protocol_id}, 'Original protocol association differs.')
    require(summary['metric_reference'] == {'path':CLOUD+'development/natural-voice-constructed-reference-candidate/ready/reference_metrics.py', **raw(READY/'reference_metrics.py')[1]}, 'Original metric identity differs.')
    require(all(value is False for value in summary['qualification'].values()), 'Summary promoted conditional diagnostic.')
    require(summary['arithmetic_controls'] == {'status':'arithmetic_controls_passed', 'scope':'No music-quality conclusion.'}, 'Root arithmetic controls did not pass.')
    require(summary['limits'] == {'whole_seconds':600, 'whole_memory_mib':3072, 'available_floor_mib':256}, 'Original whole allowance changed.')
    started = finite(summary['started_monotonic'], 0); deadline = finite(summary['deadline_monotonic'], 0)
    close(deadline-started, 600)
    lineage, lineage_id = read(args.lineage, summary['reference_lineage'])
    require(lineage['separate_performances'] is True and lineage['source_clock_shift_or_resampling'] is False and lineage['source_stereo_mapping'] == 'identical_mono_duplication', 'Fixed source mapping changed.')
    require(lineage['shifted_window_control'] == 'rejected_before_audio_selection', 'Fixed-clock negative control missing.')
    require([row['reference'] for row in lineage['source_geometry']] == config['sources'], 'Original source association differs.')
    require([row['native_header']['frames'] for row in lineage['source_geometry']] == [521379,984506], 'Original source native counts differ.')
    for row in lineage['source_geometry']:
        require(row['window'] == protocol['window'] and row['native_header']['sample_rate_hz'] == 44100 and row['native_header']['channels'] == 1, 'Original fixed excerpt geometry differs.')
    peak = finite(lineage['unscaled_sum_sample_peak'], 0)
    require(peak > 0 and all(finite(x, 0) > 0 for x in lineage['original_reference_energies']), 'Original whole-reference activity prerequisite did not pass.')
    close(finite(lineage['common_gain'], 0), min(1, .9/peak))
    require(lineage['suitability'] == protocol['suitability'] and lineage['qualification'] == protocol['qualification'], 'Reference truth scope changed.')
    launch, launch_id = read(args.launch, summary['launch_reference'])
    require(launch['paths'] == [row['path'] for row in config['sources']], 'Typed original source paths changed.')
    execution = launch['execution']
    require(execution['started_monotonic'] == started and execution['deadline_monotonic'] == deadline and execution['memory_mib'] == 3072 and execution['available_floor_mib'] == 256, 'Original typed grant differs.')
    require({r['path']:r['sha256'] for r in execution['implementation']['source_inventory']} == expected_code, 'Typed source/archive inventory differs.')
    separation = summary['separation']
    require(separation['source_reference'] == lineage['reference_files']['mixture'], 'Worker did not receive frozen constructed X.')
    require(separation['canonical_mapping'] == {'sample_rate_hz':44100,'channels':2,'frames':352800,'source_origin_native_frame':0,'resampling':'none_native_rate_equals_canonical','channel_mapping':'identity_stereo','original_samples_equal':True}, 'Canonical identity mapping differs.')
    result, result_id = read(args.worker_result, separation['result_reference'])
    status, status_id = read(args.worker_status, separation['job_status_reference'])
    request, request_id = read(args.worker_request, separation['job_request_reference'])
    require(status['status'] == result['status'] == 'complete' and status['cleanup_complete'] is True and status['cleanup_state'] == 'verified_observed_identities', 'Actual worker/observed cleanup incomplete.')
    require(status['result_sha256'] == result_id['sha256'] and status['request_sha256'] == request_id['sha256'], 'Worker publication hash association differs.')
    require(status['source_sha256'] == result['source_sha256'] == request['source_sha256'] == separation['source_reference']['sha256'], 'Worker source identity differs.')
    require(request['source'] == result['source'] == separation['source_reference']['path'] and request['segment_seconds'] == 2 and request['overlap'] == .25, 'Worker source/configuration changed.')
    require(status['implementation_hashes'] == result['supervision']['implementation_hashes'] == expected_code, 'Worker original source114 differs.')
    require(result['supervision']['request_sha256'] == request_id['sha256'] and result['supervision']['cleanup_complete'] is True and result['supervision']['containment_mode'] == 'observed_pid_birth', 'Worker supervision association differs.')
    require(status['observed_process_identities'] == separation['cleanup']['identities'] and separation['cleanup']['complete'] is True, 'Observed cleanup identities differ.')
    allowance = finite(separation['worker_timeout_from_original_remaining_seconds'], 10)
    require(allowance < 600 and status['limits'] == {'timeout_seconds':allowance,'memory_mib':3072,'available_memory_floor_mib':256,'cleanup_seconds':5.0}, 'Worker allowance reset or limits differ.')
    require(result['canonical_frames'] == 352800 and result['duration_seconds'] == 8 and result['canonical_sha256'] == separation['canonical_reference']['sha256'], 'Worker frame/canonical association differs.')
    require([r['name'] for r in result['stems']] == ['drums','bass','other','vocals'], 'Four original stem names/order differ.')
    for stem, ref in zip(result['stems'], separation['stem_references']):
        require(stem['path'] == ref['path'] and stem['sha256'] == ref['sha256'] and stem['frames'] == 352800 and stem['sample_rate_hz'] == 44100 and stem['channels'] == 2 and stem['time_origin_seconds'] == 0 and stem['normalization_applied'] is False, 'Original full stem source/time association differs.')
    require(result['model']['sha256'] == summary['checkpoint_reference']['sha256'] == protocol['model']['checkpoint_sha256'], 'Original trained model association differs.')
    reconstruction = separation['reconstruction']
    close(finite(reconstruction['independent_relative_rms'],0), finite(reconstruction['worker_relative_rms'],0))
    close(reconstruction['independent_relative_rms'], math.sqrt(finite(reconstruction['error_sum_squares'],0)/finite(reconstruction['source_sum_squares'],0)))
    measure = summary['measurement']
    require(measure['policy'] == 'constructed-natural-reference-metrics-v1' and measure['window_count'] == 8 and len(measure['windows']) == 8 and measure['independent_recordings'] == 2 and measure['quality_activated'] is False and measure['vocal_absence_certified'] is False, 'Measurement scope changed.')
    check_measurement(measure['full_window'], 705600)
    for index, window in enumerate(measure['windows']):
        require(window['start_frame'] == index*44100 and window['end_frame'] == (index+1)*44100, 'One-second windows were selected or shifted.')
        check_measurement(window['measurement'], 88200)
    ratios = sorted(w['measurement']['accompaniment_error']['ratio'] for w in measure['windows'] if w['measurement']['accompaniment_error']['ratio'] is not None)
    require(measure['scorable_accompaniment_windows'] == len(ratios), 'Scorable window count changed.')
    require(measure['identifiable_projection_windows'] == sum(w['measurement']['projection']['status'] == 'identifiable_zero_lag_components' for w in measure['windows']), 'Projection window count changed.')
    if ratios:
        close(measure['median_accompaniment_error'], (ratios[(len(ratios)-1)//2]+ratios[len(ratios)//2])/2)
        close(measure['worst_accompaniment_error'], ratios[-1])
    for key in ('accompaniment_energy','vocal_energy','mixture_quantization_error_energy'):
        close(measure['full_window'][key], sum(w['measurement'][key] for w in measure['windows']))
    whole = measure['full_window']; projection = whole['projection']
    review = {'schema':'independent-constructed-reference-terminal-metadata-review-v1','status':'metadata_associations_and_reported_scalar_consistency_clear',
        'inputs':{name:{'path':str(getattr(args,name)),**raw(getattr(args,name))[1]} for name in ('guard','stdout','stderr','summary','lineage','launch','worker_result','worker_status','worker_request')},
        'ready_freeze':freeze_id,'original_source_count':2,'fixed_frames':352800,'channels':2,'sample_rate_hz':44100,
        'guard':{k:guard[k] for k in ('elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib')},
        'reported_metrics':{'full_accompaniment_error':whole['accompaniment_error'],'no_op_error':whole['no_op_error'],'zero_output_error':whole['zero_output_error'],'beats_noop_and_zero':whole['beats_noop_and_zero'],'projection':projection,'window_count':8,'identifiable_projection_windows':measure['identifiable_projection_windows'],'median_accompaniment_error':measure['median_accompaniment_error'],'worst_accompaniment_error':measure['worst_accompaniment_error'],'reconstruction_relative_rms':reconstruction['independent_relative_rms']},
        'controls':'Root self_check success and fixed-window rejection associated through exact immutable executed metric/driver. Individual sample controls are not independently rerun locally.',
        'limitations':['No local audio/sample/model/reference reopening or DSP. Scalar consistency is not an independent sample recomputation.','One deliberately constructed mixture from two separate performances, not an original artist song or unseen evaluation.','Dataset roles do not guarantee independently auditioned dryness or bleed. Joint projection measures identifiable zero-lag linear components; nonlinear residual can retain vocal material.','No vocal-absence, intro eligibility, musical-quality or production-activation certificate.'],
        'qualification_activated':False}
    payload=(json.dumps(review,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with args.output.open('xb') as stream:stream.write(payload)
    print(json.dumps({'status':review['status'],'review_path':str(args.output),'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest(),'audio_or_model_opened':False},sort_keys=True))


if __name__ == '__main__':
    main()
