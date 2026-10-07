import copy
import pytest
from djai.lyric_comparison_summary import summarize_matched_transcriptions as summarize


def row(backend, identifier='a', kind='song', errors=1, truncated=False, nonempty=True):
    metric = {'errors': errors, 'reference_codepoints': 10}
    data = {'diagnostic_truncated': truncated, 'nonempty': nonempty,
            'characters': 2 if nonempty else 0,
            'metrics': {'raw_characters': metric, 'normalized_characters': metric}}
    return {'backend': backend, 'id': identifier, 'group': identifier, 'sha256': 'a'*64,
            'kind': kind, 'status': 'complete', 'current': data, 'raw_candidates': copy.deepcopy(data)}


def test_truncated_empty_negative_is_unknown():
    rows = [row('small-int8', kind='negative', truncated=True, nonempty=False),
            row('turbo-int8', kind='negative', nonempty=False)]
    result = summarize(rows)['negative']
    assert result['small-int8']['unknown'] == 1
    assert result['small-int8']['definite_empty'] == 0
    assert result['small-int8']['known_outcome_denominator'] == 0
    assert result['turbo-int8']['definite_empty'] == 1


def test_truncated_nonempty_is_observed_with_lower_bound():
    result = summarize([row('small-int8', kind='negative', truncated=True)])['negative']
    assert result['small-int8']['observed_nonempty'] == 1
    assert result['small-int8']['character_total_status'] == 'lower_bound'
    assert result['turbo-int8']['unknown'] == 1


def test_common_intersection_excludes_one_backend_failure():
    rows = [row('small-int8'), row('turbo-int8', errors=2),
            row('small-int8', 'b', errors=9), row('turbo-int8', 'b')]
    rows[-1]['status'] = 'failed'
    result = summarize(rows)['positive']['song']['scopes']['current']
    assert result['common_scored_case_ids'] == ['a']
    assert result['excluded_case_ids'] == ['b']
    assert result['by_backend']['small-int8']['normalized_characters']['micro_cer'] == .1
    assert result['by_backend']['turbo-int8']['normalized_characters']['micro_cer'] == .2


def test_truncation_and_missing_metrics_abstain_separately_by_scope():
    rows = [row('small-int8'), row('turbo-int8')]
    rows[0]['raw_candidates']['metrics'] = None
    result = summarize(rows)['positive']['song']['scopes']
    assert result['current']['common_scored_case_ids'] == ['a']
    assert result['raw_candidates']['common_scored_case_ids'] == []
    rows[1]['current']['diagnostic_truncated'] = True
    assert summarize(rows)['positive']['song']['scopes']['current']['common_scored_case_ids'] == []


def test_duplicate_or_mismatched_identity_rejected():
    with pytest.raises(ValueError, match='Duplicate'):
        summarize([row('small-int8'), row('small-int8')])
    rows = [row('small-int8'), row('turbo-int8')]
    rows[-1]['sha256'] = 'b'*64
    with pytest.raises(ValueError, match='identities'):
        summarize(rows)


@pytest.mark.parametrize('bad', [True, -1, float('nan'), 1.5])
def test_invalid_counts_rejected(bad):
    with pytest.raises(ValueError, match='count'):
        summarize([row('small-int8', errors=bad), row('turbo-int8')])
