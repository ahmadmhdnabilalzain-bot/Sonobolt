"""First audible-voice proposal independent of lyric recognition.

This evidence adapter has no calibrated classifier gate and cannot approve a
cue. Existing supervised origin validation must precede it; hashes identify
declared inputs and do not authenticate a report by themselves.
"""
from copy import deepcopy
import math

POLICY = 'source_svd_panns_diagnostic_only_v1'
CHECKPOINT_SHA = '8a17541944f2623a2a0164e072ac2f915dcedca99968083cc44bfbc7eb682275'
VOICE_CLASSES = ('Singing', 'Rapping', 'Humming', 'Choir', 'Speech')
TARGET_CLASSES = (*VOICE_CLASSES, 'Music')


def _sha(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def propose_first_vocal_acoustic(source_voice, classifier_windows, asr_evidence, *, source_sha256,
                                canonical_sha256, vocals_sha256, sample_rate_hz, source_frames):
    """Preserve earliest source-SVD proposal and contradictory transcription.

    Caller supplies source-SVD intervals on the native clock, actual PANNs
    windows with original/stem identities, and ASR evidence including raw and
    retained words. No probability threshold, source-word score filter or
    recognized-lyrics prerequisite is applied here. Every outcome abstains from
    production cue acceptance until a separate calibrated policy is qualified.
    """
    result = {'schema': 'djai.first_vocal_acoustic.diagnostic.v1', 'policy': POLICY,
              'status': 'unsupported', 'cue_admissible': False, 'release_decision': 'hold',
              'professional_qualified': False, 'lyric_recognition_required_for_proposal': False,
              'classifier_probability_calibrated': False, 'model_score_cutoff': None,
              'word_score_cutoff': None, 'reasons': [], 'observations': [],
              'preserved_source_voice': deepcopy(source_voice),
              'preserved_classifier_windows': deepcopy(classifier_windows),
              'preserved_asr_evidence': deepcopy(asr_evidence)}
    try:
        if (not all(_sha(value) for value in (source_sha256, canonical_sha256, vocals_sha256))
                or type(sample_rate_hz) is not int or not 8000 <= sample_rate_hz <= 192000
                or type(source_frames) is not int or source_frames <= 0):
            raise ValueError('invalid_source_identity_or_native_geometry')
        if (not isinstance(source_voice, dict) or source_voice.get('source_sha256') != source_sha256
                or source_voice.get('canonical_sha256') != canonical_sha256
                or source_voice.get('sample_rate_hz') != sample_rate_hz
                or source_voice.get('time_origin_seconds') != 0
                or not _sha(source_voice.get('origin_result_sha256'))):
            raise ValueError('source_svd_identity_or_clock_mismatch')
        coverage = source_voice.get('coverage_frames')
        if (not isinstance(coverage, list) or len(coverage) != 2
                or any(type(frame) is not int for frame in coverage)
                or coverage[0] != 0 or not 0 < coverage[1] <= source_frames):
            raise ValueError('earlier_native_source_coverage_not_established')
        intervals = source_voice.get('intervals')
        if not isinstance(intervals, list) or not intervals:
            raise ValueError('no_source_svd_voice_candidate')
        previous_end = 0
        for interval in intervals:
            start, end = interval.get('start_frame'), interval.get('end_frame')
            if (type(start) is not int or type(end) is not int
                    or not previous_end <= start < end <= coverage[1]):
                raise ValueError('invalid_or_unsorted_source_svd_intervals')
            previous_end = end
        first = intervals[0]; onset = first['start_frame']
        if not isinstance(classifier_windows, list) or not 2 <= len(classifier_windows) <= 16:
            raise ValueError('bounded_matched_classifier_views_required')
        matched = {'original': [], 'separated_vocals': []}
        identities = set()
        for window in classifier_windows:
            view = window.get('view'); first_frame, last_frame = window.get('start_frame'), window.get('end_frame')
            if (view not in matched or window.get('id') in identities
                    or not isinstance(window.get('id'), str) or not window['id']
                    or window.get('source_sha256') != (source_sha256 if view == 'original' else vocals_sha256)
                    or window.get('model_sha256') != CHECKPOINT_SHA
                    or window.get('sample_rate_hz') != sample_rate_hz
                    or type(first_frame) is not int or type(last_frame) is not int
                    or not 0 <= first_frame < last_frame <= source_frames
                    or not .25 <= (last_frame - first_frame) / sample_rate_hz <= 10
                    or not _sha(window.get('native_pcm_sha256'))
                    or not _sha(window.get('guard_receipt_sha256'))):
                raise ValueError('classifier_identity_geometry_or_origin_mismatch')
            identities.add(window['id'])
            scores = window.get('target_class_raw_scores')
            if (not isinstance(scores, dict) or set(scores) != set(TARGET_CLASSES)
                    or any(type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1 for value in scores.values())):
                raise ValueError('invalid_classifier_raw_scores')
            if first_frame <= onset < last_frame:
                matched[view].append(window)
        pairs = [(left, right) for left in matched['original'] for right in matched['separated_vocals']
                 if (left['start_frame'], left['end_frame']) == (right['start_frame'], right['end_frame'])]
        if not pairs:
            raise ValueError('no_same_clock_dual_view_window_covering_candidate')
        if not isinstance(asr_evidence, dict) or not isinstance(asr_evidence.get('retained_words'), list):
            raise ValueError('preserved_retained_asr_word_list_required_even_when_empty')
        words = asr_evidence['retained_words']
        for word in words:
            start, end = word.get('start_frame'), word.get('end_frame')
            if type(start) is not int or type(end) is not int or not 0 <= start < end <= source_frames:
                raise ValueError('invalid_preserved_asr_native_clock')
        if words:
            earliest = min(words, key=lambda word: word['start_frame'])
            result['observations'].append({'kind': 'first_retained_word_offset_from_acoustic_candidate',
                                           'offset_frames': earliest['start_frame'] - onset,
                                           'word_evidence_unfiltered': deepcopy(earliest)})
            if earliest['start_frame'] >= first['end_frame']:
                result['observations'].append({'kind': 'asr_has_no_retained_word_in_first_source_svd_interval',
                                               'automatic_candidate_skip_for_this_reason': False})
            elif earliest['end_frame'] <= onset:
                result['observations'].append({'kind': 'retained_asr_word_precedes_first_source_svd_interval',
                                               'contradiction_preserved': True})
        else:
            result['observations'].append({'kind': 'no_retained_lyrics', 'acoustic_proposal_still_available': True})
        result.update(status='acoustic_candidate_unqualified', first_voice_candidate=deepcopy(first),
                      candidate_seconds=onset / sample_rate_hz, earlier_source_scan_coverage=deepcopy(coverage),
                      same_clock_dual_view_pairs=[{'original_id': left['id'], 'vocals_id': right['id'],
                          'start_frame': left['start_frame'], 'end_frame': left['end_frame'],
                          'candidate_localized_by_panns': False} for left, right in pairs])
        result['reasons'].append('per_class_acoustic_and_onset_calibration_not_qualified')
        result['limitations'] = ['Earliest interval is an estimate within source-SVD coverage, not verified first audible voice.',
                                'PANNs observes a clip; it does not locate an onset or recognize lyrics.',
                                'Source/stem views are correlated and can share separator artifacts.',
                                'Prior supervised file/model/report-origin validation is mandatory before any future integration.',
                                'All detected earlier activity and transcription differences remain available; no fallback silently skips them.']
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        result['reasons'].append(str(error))
    return result
