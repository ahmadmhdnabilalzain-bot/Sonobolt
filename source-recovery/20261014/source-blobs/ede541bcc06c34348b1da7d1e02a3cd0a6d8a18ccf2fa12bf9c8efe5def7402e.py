"""Bounded stdlib-only posthoc description of already-sealed GTZAN JSON.

No engine imports, array loading, inference, fitted decoder or runtime gate.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
ACTUAL = ROOT / '.runtime/gtzan-final0-tmp-feature-stream-actual-083863cd9eb4433db5a6cef5059f1eb7'
HELD = []


def stamp(path):
    s = path.lstat()
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def read(path, expected=None):
    first = stamp(path)
    raw = path.read_bytes()
    assert stamp(path) == first
    row = {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(raw),
           'sha256': hashlib.sha256(raw).hexdigest()}
    if expected:
        assert row['bytes'] == expected['bytes'] and row['sha256'] == expected['sha256']
    HELD.append((path, first, raw, row))
    return raw, row


def main():
    assessment_raw, assessment_ref = read(ACTUAL / 'metadata/ASSESSMENT-RESULT.json')
    predictions_raw, predictions_ref = read(ACTUAL / 'metadata/PREDICTIONS-SEALED.json')
    q_raw, q_ref = read(ROOT / '.runtime/gtzan-final0-feature-actual-independent/QUALIFIED.json',
                        {'bytes': 25623, 'sha256': '086a443af8edbd3d183f31841492bbdb6d9698784288b1b7ba2952cb494666f0'})
    inventory_raw, inventory_ref = read(ROOT / '.runtime/gtzan-final0-current-admission-preparation/SOURCE-PROPOSAL.json')
    assessment, predictions, qualification = map(json.loads, (assessment_raw, predictions_raw, q_raw))
    annotation_rows = {Path(r['path']).name: r for r in json.loads(inventory_raw)['literal_rows'] if r['path'].endswith('.beats')}
    assert assessment['windows_passing_by_method'] == {'minimal': 20, 'dbn': 40}
    assert qualification['windows_passing_by_method'] == assessment['windows_passing_by_method']
    assert assessment['window_denominator'] == 51
    assert assessment['reference_timing_read_before_prediction_seal'] is False
    assert len(assessment['assessments']) == len(predictions['cases']) == 10
    summaries, misses, gains, regressions, event_details = [], [], [], [], []
    for actual, prediction in zip(assessment['assessments'], predictions['cases']):
        assert actual['id'] == prediction['id']
        aid = actual['id']
        annotation = annotation_rows[actual['annotation_reference']['path']]
        raw, annotation_ref = read(ROOT / annotation['path'], actual['annotation_reference'])
        rows = [(float(line.split()[0]), int(line.split()[1])) for line in raw.decode().splitlines()]
        minimal, dbn = actual['methods']['minimal'], actual['methods']['dbn']
        assert len(minimal['windows']) == len(dbn['windows'])
        summaries.append({'id': aid, 'denominator': dbn['window_denominator'],
                          'minimal_passes': minimal['development_windows_passing'],
                          'dbn_passes': dbn['development_windows_passing'],
                          'event_f1': {m: {k: actual['methods'][m][k + '_score']['f1'] for k in ('beat', 'downbeat')} for m in ('minimal', 'dbn')}})
        for index, (mw, dw) in enumerate(zip(minimal['windows'], dbn['windows'])):
            assert mw['reference_endpoint_seconds'] == dw['reference_endpoint_seconds']
            mp = mw['annotated_cycle_correspondence'] == 'passed_development_window'
            dp = dw['annotated_cycle_correspondence'] == 'passed_development_window'
            row = {'id': aid, 'zero_based_window': index,
                   'reference_endpoint_seconds': dw['reference_endpoint_seconds'],
                   'reference_beat_index_interval': [dw['reference_start_beat_index'], dw['reference_end_beat_index']],
                   'minimal_pass': mp, 'dbn_pass': dp,
                   'dbn_complete_beats': dw['beat_correspondence_complete_no_extra_between_endpoints'],
                   'dbn_complete_downbeats': dw['downbeat_correspondence_complete_no_extra_between_endpoints']}
            if not dp:
                misses.append(row)
            if dp and not mp:
                gains.append(row)
            if mp and not dp:
                regressions.append(row)
        detail = {'id': aid, 'annotation_reference': annotation_ref, 'methods': {}}
        for method in ('minimal', 'dbn'):
            channel_details = {}
            for channel, field in (('beat', 'beats_seconds'), ('downbeat', 'downbeats_seconds')):
                truth = [t for t, position in rows if channel == 'beat' or position == 1]
                score = actual['methods'][method][channel + '_score']
                matches = dict(score['matched_original_indices'])
                times = prediction['methods'][method][field]
                assert score['reference_count'] == len(truth) and score['prediction_count'] == len(times)
                unmatched = []
                for index, time in enumerate(truth):
                    if index not in matches:
                        nearest = min(times, key=lambda p: abs(p - time)) if times else None
                        unmatched.append({'reference_index': index, 'reference_seconds': time,
                                          'nearest_prediction_seconds_descriptive_only': nearest,
                                          'nearest_signed_error_seconds': None if nearest is None else nearest - time})
                channel_details[channel] = {'unmatched_reference_events': unmatched,
                    'unmatched_prediction_events': [{'prediction_index': i, 'seconds': t} for i, t in enumerate(times) if i not in matches.values()]}
            detail['methods'][method] = channel_details
        event_details.append(detail)
    assert len(misses) == 11 and len(gains) == 20 and not regressions
    source_refs = []
    for rel in ('.runtime/gtzan-final0-tmp-recovery/payload/official_decoder.py',
                '.runtime/gtzan-final0-tmp-recovery/payload/feature_assessor.py',
                '.runtime/beat-this-installed-decoder-source-current/source/model/postprocessor.py',
                '.runtime/beat-this-installed-objective-source-current/source/model/loss.py'):
        _, ref = read(ROOT / rel)
        source_refs.append(ref)
    output = {'schema': 'gtzan-current-final0-posthoc-window-diagnostic-v1',
        'status': 'descriptive_saved_metadata_only_not_new_qualification',
        'independent_actual_qualification_reference': q_ref,
        'assessment_reference': assessment_ref, 'prediction_reference': predictions_ref,
        'annotation_inventory_reference': inventory_ref, 'source_references': source_refs,
        'method_selection': 'Both fixed official outputs retained; no reference-selected per-source winner.',
        'counts': {'reference_windows': 51, 'minimal_passes': 20, 'dbn_passes': 40,
                   'additional_dbn_passes': 20, 'dbn_misses': 11, 'minimal_passes_lost_by_dbn': 0},
        'by_source': summaries, 'exact_dbn_misses': misses, 'exact_additional_dbn_passes': gains,
        'reference_matched_event_diagnostics': event_details,
        'posthoc': True, 'new_model_calls': 0, 'new_audio_calls': 0, 'target_imports': False,
        'runtime_criterion_implemented': False, 'new_threshold_or_weight_fitting': False,
        'heldout_credit': False, 'physical_bar_or_beat_unit_qualification': False,
        'customer_intro_eligibility': False,
        'scope': 'Local retained JSON/annotation/source read and stdlib arithmetic only. Source stamps are local read stability checks, not fresh cloud owner proofs.'}
    for path, first, raw, _ in HELD:
        assert stamp(path) == first
        assert path.read_bytes() == raw
        assert stamp(path) == first
    target = HERE / 'DIAGNOSTIC.json'
    with target.open('xb') as stream:
        stream.write((json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode())
    saved = target.read_bytes()
    print(json.dumps({'path': target.relative_to(ROOT).as_posix(), 'bytes': len(saved),
                      'sha256': hashlib.sha256(saved).hexdigest(), 'counts': output['counts']}))


if __name__ == '__main__':
    main()
