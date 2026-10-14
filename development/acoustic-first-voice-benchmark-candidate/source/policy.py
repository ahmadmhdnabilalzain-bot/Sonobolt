"""Fixed experimental acoustic-first rule; no fitted thresholds or GT input."""
import math

POLICY = {
    'version': 'source_svd_panns_experimental_midpoint_v2',
    'maximum_onset_coverage_seconds': 120,
    'svd_threshold': .51, 'svd_comparison': 'strictly_greater',
    'svd_persistence_seconds': .15, 'svd_smoothing': 'installed_author_56_frame_upper_median',
    'short_earlier_interval_rule': 'Retain every threshold crossing; earliest duration belowceil(.15*rate) refuses as transient uncertainty, never search later.',
    'panns_voice_classes': ['Singing', 'Rapping', 'Humming', 'Choir', 'Speech'],
    'panns_stem_raw_threshold': .5, 'panns_comparison': 'greater_or_equal',
    'panns_threshold_origin': 'Uncalibrated engineering sigmoid midpoint; not a validated publisher voice-onset cutoff or fitted value.',
    'panns_window_seconds': 10, 'panns_context_before_onset_seconds': 5,
    'original_mix_panns_threshold': None,
    'if_earliest_interval_not_supported': 'refuse_without_searching_later_intervals',
    'onset_authority': 'unchanged_earliest_source_svd_interval_start_not_panns_or_asr',
    'lyric_recognition_required': False,
    'production_integration': False, 'professional_qualified': False,
}


def acoustic_decision(intervals, observations, *, rate, frames):
    """Pure evaluation rule after runner validates source/model/PCM/guard origins.

    It cannot authenticate a JSON report. Inputs retain short raw threshold
    crossings; no persistence prefilter may discard earlier activity.
    """
    result = {'policy_version': POLICY['version'], 'status': 'refused', 'onset_frame': None,
              'onset_seconds': None, 'reason': None, 'professional_qualified': False,
              'production_cue_admitted': False, 'earlier_interval_skipped': False}
    if type(rate) is not int or type(frames) is not int or rate <= 0 or frames <= 0:
        raise ValueError('Invalid native clock.')
    if not intervals:
        result['reason'] = 'no_source_svd_interval_within_fixed_coverage'; return result
    previous = 0
    for row in intervals:
        first, last = row.get('start_frame'), row.get('end_frame')
        if type(first) is not int or type(last) is not int or not previous <= first < last <= min(frames, 120*rate):
            raise ValueError('Intervals are not contained sorted native-clock evidence.')
        previous = last
    first = intervals[0]
    result['all_source_svd_intervals_preserved'] = [dict(row) for row in intervals]
    if first['end_frame']-first['start_frame'] < math.ceil(.15*rate):
        result['reason'] = 'earliest_threshold_crossing_too_short_transient_voice_unknown'; return result
    if not isinstance(observations,list) or len(observations)>16:
        raise ValueError('Bounded admitted acoustic observations required.')
    pair = {}
    for row in observations:
        start,end = row.get('start_frame'),row.get('end_frame')
        if (type(start) is not int or type(end) is not int or not 0<=start<end<=frames
                or not .25<=(end-start)/rate<=10):
            raise ValueError('Classifier geometry is outside native source/window scope.')
        if row.get('role')=='straddling_first_svd':
            view=row.get('view')
            if view not in ('original','separated_vocals') or view in pair:
                raise ValueError('Duplicated or invalid matching classifier view.')
            pair[view]=row
    if set(pair) != {'original', 'separated_vocals'}:
        result['reason'] = 'missing_paired_original_and_stem_observations'; return result
    left, right = pair['original'], pair['separated_vocals']
    if (left['start_frame'], left['end_frame']) != (right['start_frame'], right['end_frame']):
        raise ValueError('Original/stem windows differ.')
    if not left['start_frame'] <= first['start_frame'] < left['end_frame']:
        raise ValueError('Classifier window does not cover proposed onset.')
    for row in pair.values():
        scores = row['target_class_raw_scores']
        if any(type(scores.get(name)) not in (int, float) or not math.isfinite(scores[name]) or not 0 <= scores[name] <= 1
               for name in [*POLICY['panns_voice_classes'], 'Music']):
            raise ValueError('Nonfinite or missing raw class observation.')
    support = max(right['target_class_raw_scores'][name] for name in POLICY['panns_voice_classes'])
    result['stem_max_voice_class_raw_score'] = support
    result['original_mix_raw_scores'] = dict(left['target_class_raw_scores'])
    result['stem_raw_scores'] = dict(right['target_class_raw_scores'])
    if support < .5:
        result['reason'] = 'earliest_interval_fails_fixed_uncalibrated_midpoint_rule'; return result
    result.update(status='supported_experimental', onset_frame=first['start_frame'],
                  onset_seconds=first['start_frame']/rate,
                  reason='earliest_source_svd_interval_with_fixed_stem_acoustic_witness')
    return result
