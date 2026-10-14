"""Reviewer-only first-word proxy evaluation AFTER all blind predictions finish."""
import argparse
import math
from pathlib import Path
import numpy as np
from common import ROOT, load, save, sha, verify_freeze

SEED = 20261014
BANDS = (.07, .15, .5, 1.)

def summarize(rows, method):
    actual = [row[method]['signed_error_seconds'] for row in rows if row[method]['status'] == 'supported_experimental']
    errors = np.abs(actual)
    return {'planned_cases': len(rows), 'supported_cases': len(actual), 'refused_or_failed_cases': len(rows)-len(actual),
            'coverage_fraction': len(actual)/len(rows) if rows else None,
            'conditional_mean_absolute_first_word_proxy_error_seconds': float(np.mean(errors)) if len(errors) else None,
            'conditional_median_absolute_first_word_proxy_error_seconds': float(np.median(errors)) if len(errors) else None,
            'conditional_max_absolute_first_word_proxy_error_seconds': float(np.max(errors)) if len(errors) else None,
            'signed_mean_error_seconds': float(np.mean(actual)) if actual else None,
            'descriptive_bands': {str(band): {'supported_within': int(np.count_nonzero(errors <= band)),
                'fraction_all_planned': int(np.count_nonzero(errors <= band))/len(rows) if rows else None} for band in BANDS},
            'professional_pass_threshold': None}

def paired_artist_bootstrap(rows):
    families = sorted({row['artist_family'] for row in rows})
    if len(families) < 2:
        return {'status': 'unsupported_fewer_than_two_artist_families'}
    random = np.random.default_rng(SEED); draws = []; undefined = 0
    for _ in range(2000):
        selected = random.choice(families, len(families), replace=True)
        sample = [row for family in selected for row in rows if row['artist_family'] == family
                  and row['acoustic_first']['status'] == row['asr_first']['status'] == 'supported_experimental']
        if not sample:
            undefined += 1; continue
        draws.append(float(np.mean([abs(row['acoustic_first']['signed_error_seconds'])-abs(row['asr_first']['signed_error_seconds']) for row in sample])))
    return {'status': 'descriptive_paired_artist_family_bootstrap_common_supported_cases_only',
            'artist_families': len(families), 'draws': 2000, 'undefined_draws': undefined, 'seed': SEED,
            'mean_acoustic_minus_asr_absolute_error_ci95_seconds': list(map(float,np.percentile(draws,[2.5,97.5]))) if draws else None,
            'qualification_limit': 'Few families; conditional paired subset omits refusals, which are reported in full separately.'}

def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--labels', required=True); args = parser.parse_args()
    verify_freeze(); ledger_path = ROOT / 'batch-all/LEDGER.json'; ledger = load(ledger_path)
    assert ledger['status'] == 'complete_experimental_predictions_with_all_refusals_retained' and ledger['completed'] == ledger['planned'] == 8
    assert ledger['human_labels_read'] is False
    ledger_sha = sha(ledger_path); catalogue = load(ROOT / 'BOUND-SOURCE-CATALOGUE.json')
    cases = {row['recording_family_id']: row for row in ledger['cases']}
    inputs = {row['recording_family_id']: row for row in catalogue['tracks']}
    assert set(cases) == set(inputs) and len(cases) == 8
    # This is the first human-label file read by this executable.
    label_path = Path(args.labels); label_sha = sha(label_path); labels = load(label_path)
    assert labels['scope'] == 'reviewer_only_independent_manual_first_lexical_word'
    truth = {row['recording_family_id']: row for row in labels['labels']}; assert len(truth) == len(labels['labels']) == 8 and set(truth) == set(inputs)
    joined = []
    for family, source in inputs.items():
        label = truth[family]; summary = cases[family]
        assert label['source_sha256'] == source['source_sha256'] and label['manually_annotated'] is True
        reference = label['first_lexical_word_seconds']
        assert type(reference) in (int,float) and math.isfinite(reference) and reference >= 0
        assert isinstance(label['annotation_clock_description'], str) and label['annotation_clock_description'].strip()
        row = {'recording_family_id': family, 'source_sha256': source['source_sha256'], 'split': source['split'],
               'artist_family': source['artist_family'], 'language': source['language'], 'case_status': summary['status'],
               'human_first_word_reference_seconds': reference, 'annotation_clock_description': label['annotation_clock_description'],
               'annotation_uncertainty_seconds': label.get('annotation_uncertainty_seconds'),
               'first_phonation_ground_truth_available': False, 'GT_shift_applied': False}
        if summary['status'] == 'predicted_experimental_only':
            path = ROOT / 'cases' / family.replace(':','-') / 'DECISIONS.json'; assert sha(path) == summary['decisions_sha256']
            decision = load(path); clock = decision['native_source_clock']; assert reference < clock['frames']/clock['sample_rate_hz']
            row['native_rate_hz'] = clock['sample_rate_hz']; row['native_clock'] = clock
            for method in ('asr_first','acoustic_first'):
                measured = decision[method]
                detail = {key: measured.get(key) for key in ('status','reason','onset_frame','onset_seconds')}
                if measured['status'] == 'supported_experimental':
                    error = measured['onset_seconds']-reference
                    detail.update(signed_error_seconds=error, signed_error_native_frames=measured['onset_frame']-round(reference*clock['sample_rate_hz']),
                        interpretation='earlier_vocalization_or_false_detection_uncertainty' if error<0 else 'later_than_first_lexical_word_reference',
                        descriptive_error_bands_seconds={str(band): abs(error)<=band for band in BANDS})
                row[method] = detail
            row['full_source_earliest_svd_seconds'] = decision['earliest_full_source_svd_onset_seconds']
            row['first_word_reference_outside120s_decision_coverage'] = reference >= 120
        else:
            for method in ('asr_first','acoustic_first'):
                row[method] = {'status':'failed_stage','reason':summary.get('failed_stage'),'onset_frame':None,'onset_seconds':None}
        joined.append(row)
    report = {'status': 'evaluated_experimental_first_word_proxy_not_first_phonation_qualification', 'ledger_sha256': ledger_sha,
        'labels_sha256': label_sha, 'policy_source_sha256': sha(ROOT/'policy.py'), 'source_freeze_sha256': sha(ROOT/'SOURCE-FREEZE-V4.json'),
        'all_cases': joined, 'rights_refusals': catalogue['rights_refusals'], 'planned_cases':8, 'known_development_cases_excluded':True,
        'overall':{method:summarize(joined,method) for method in ('asr_first','acoustic_first')},
        'per_split':{split:{method:summarize([row for row in joined if row['split']==split],method) for method in ('asr_first','acoustic_first')} for split in ('development','heldout')},
        'strictly_new_label_unseen_heldout':{
            'excluded_prior_coordinator_label_exposure_family_ids':['jamendo:1219578'],
            'methods':{method:summarize([row for row in joined if row['split']=='heldout' and row['recording_family_id']!='jamendo:1219578'],method)
                       for method in ('asr_first','acoustic_first')},
            'paired_artist_bootstrap':paired_artist_bootstrap([row for row in joined if row['split']=='heldout' and row['recording_family_id']!='jamendo:1219578'])},
        'paired_bootstrap':paired_artist_bootstrap(joined), 'thresholds_fitted':False,'GT_onset_shift_used':False,
        'professional_qualified':False,'production_ready':False,
        'limits':['Manual first-word labels are not first-phonation truth; earlier acoustic proposals remain ambiguous.',
                  'Dataset/player/native MP3 clock differences are disclosed, never corrected from observed prediction errors.',
                  'Seven new sources plus one previously acquired inference-held German reserve; its manual first-word label was exposed in coordinator history. A separate strictly new label-unseen heldout subset has three families.',
                  'Actual rights exclusions removed Spanish hiphop/French country cases and limit genre/language coverage.',
                  'V2 uses fixed uncalibrated defaults and retains short earlier crossings; no finite small benchmark can establish universal track support.']}
    assert sha(ledger_path)==ledger_sha and sha(label_path)==label_sha
    save(ROOT/'REVIEWER-ONLY-EVALUATION.json', report)
    print(__import__('json').dumps({'status':report['status'],'overall':report['overall'],'per_split':report['per_split'],
        'report_sha256':sha(ROOT/'REVIEWER-ONLY-EVALUATION.json'),'professional_qualified':False},indent=2))

if __name__ == '__main__':
    main()
