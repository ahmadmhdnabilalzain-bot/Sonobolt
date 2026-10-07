import copy
import hashlib
import json

import pytest

import djai.cut_boundaries as cuts
import djai.loop_regions as loops


def report(duration=10.):
    return {'source': {'sha256': 'a' * 64, 'duration_seconds': duration}, 'analysis': {}}


def branch(duration=10.):
    return {'status': 'complete', 'source_sha256': 'a' * 64, 'duration_seconds': duration}


def observe(source, *times):
    return cuts.observe_cut_boundaries(cuts.prepare_cut_evidence(source),
        [{'id': str(index), 'time_seconds': value} for index, value in enumerate(times)])


def test_missing_branches_are_unknown_and_need_no_path_or_rhythm():
    value = report()
    value['analysis']['rhythm'] = object()  # Unused by arbitrary source cuts.
    result = observe(value, 0, 5, 10)
    for row in result['cuts']:
        for kind in ('notes', 'words'):
            assert row[kind] == {'status': 'unknown', 'count': None, 'event_indices': [],
                                 'reported_limit': 128, 'omitted_count': None}
    assert 'safe' not in result and 'score' not in result
    json.dumps(result, allow_nan=False)


def test_strict_interior_note_crossings_and_polyphonic_index_order():
    value = report()
    value['analysis']['polyphonic_notes'] = {**branch(), 'note_events': [
        {'start_seconds': 1., 'end_seconds': 3.},
        {'start_seconds': 2., 'end_seconds': 4.},
        {'start_seconds': .5, 'end_seconds': 2.5}]}
    result = observe(value, 1, 2, 3, 4)
    assert [row['notes']['event_indices'] for row in result['cuts']] == [[2], [0, 2], [1], []]
    assert [row['notes']['count'] for row in result['cuts']] == [1, 2, 1, 0]
    assert all(row['notes']['status'] == 'estimated' for row in result['cuts'])


def test_empty_complete_note_output_is_zero_predictions_not_unknown_or_absence():
    value = report()
    value['analysis']['polyphonic_notes'] = {**branch(), 'note_events': []}
    row = observe(value, 2)['cuts'][0]
    assert row['notes']['status'] == 'estimated' and row['notes']['count'] == 0
    assert 'absent' not in row['notes']
    assert row['words']['status'] == 'unknown'


def partial_words():
    value = report()
    value['analysis']['lyrics'] = {**branch(), 'windows': [
        {'status': 'transcribed_candidate', 'start_seconds': 0., 'end_seconds': 5., 'segments': [
            {'status': 'estimated', 'start_seconds': 0., 'end_seconds': 2., 'words': [
                {'start_seconds': .6, 'end_seconds': 1.4, 'text': 'كلمة'}]}]},
        {'status': 'vocal_unconfirmed', 'start_seconds': 5., 'end_seconds': 10., 'segments': []}]}
    return value


def test_partial_word_coverage_is_per_cut_including_legacy_segment_end_policy():
    result = observe(partial_words(), 1, 2, 2.01, 6)
    words = [row['words'] for row in result['cuts']]
    assert [(word['status'], word['count']) for word in words] == [
        ('estimated', 1), ('estimated', 0), ('unknown', None), ('unknown', None)]
    assert words[0]['event_indices'] == [0]


@pytest.mark.parametrize('windows', [[], [{'status': 'transcribed_candidate', 'segments': []}],
    [{'status': 'vocal_unconfirmed', 'segments': [{'words': [
        {'start_seconds': 1., 'end_seconds': 3., 'text': 'unaccepted'}]}]}]])
def test_empty_or_unaccepted_word_timing_cannot_establish_zero(windows):
    value = report()
    value['analysis']['lyrics'] = {**branch(), 'windows': windows}
    word = observe(value, 2)['cuts'][0]['words']
    assert word['status'] == 'unknown' and word['count'] is None


def test_explicit_source_end_is_not_divided_by_incoming_tempo():
    value = report()
    value['analysis']['polyphonic_notes'] = {**branch(), 'note_events': [
        {'start_seconds': 8.9, 'end_seconds': 9.1}]}
    plan = {'second_start': 5., 'second_duration': 4., 'second_tempo': 1.25, 'overlap': 1.}
    context = cuts.prepare_cut_evidence(value)
    result = cuts.observe_cut_boundaries(context, [
        {'id': 'source_entry', 'time_seconds': plan['second_start']},
        {'id': 'source_exit', 'time_seconds': plan['second_start'] + plan['second_duration']}])
    assert [row['time_seconds'] for row in result['cuts']] == [5., 9.]
    assert result['cuts'][1]['notes']['count'] == 1
    incorrectly_transformed = plan['second_start'] + plan['second_duration'] / plan['second_tempo']
    assert observe(value, incorrectly_transformed)['cuts'][0]['notes']['count'] == 0
    assert plan['second_start'] + plan['overlap'] * plan['second_tempo'] not in [row['time_seconds'] for row in result['cuts']]


def test_times_are_not_quantized_and_query_identity_tracks_id_and_time():
    context = cuts.prepare_cut_evidence(report())
    time = 1.123456789
    first = cuts.observe_cut_boundaries(context, [{'id': 'incoming', 'time_seconds': time}])
    second = cuts.observe_cut_boundaries(context, [{'id': 'incoming', 'time_seconds': time + .000001}])
    renamed = cuts.observe_cut_boundaries(context, [{'id': 'outgoing', 'time_seconds': time}])
    assert first['cuts'][0]['time_seconds'] == time
    assert time != round(time * 44100) / 44100
    assert len({row['query_sha256'] for row in (first, second, renamed)}) == 3


def test_prepared_context_is_snapshot_and_unused_payloads_do_not_enter_digest():
    value = partial_words()
    value['analysis']['polyphonic_notes'] = {**branch(), 'note_events': [
        {'start_seconds': 1., 'end_seconds': 3., 'pitch_bend_cents': object()}], 'resources': {'unused': object()}}
    first = cuts.prepare_cut_evidence(value)
    value['analysis']['polyphonic_notes']['resources'] = {'new': object()}
    value['analysis']['rhythm'] = {'method': 'different', 'beats_seconds': [0., 1., 2.]}
    assert cuts.prepare_cut_evidence(value).analysis_inputs_sha256 == first.analysis_inputs_sha256
    value['analysis']['polyphonic_notes']['note_events'][0]['end_seconds'] = 2.
    second = cuts.prepare_cut_evidence(value)
    assert second.analysis_inputs_sha256 != first.analysis_inputs_sha256
    old = cuts.observe_cut_boundaries(first, [{'id': 'cut', 'time_seconds': 2.5}])
    new = cuts.observe_cut_boundaries(second, [{'id': 'cut', 'time_seconds': 2.5}])
    assert old['cuts'][0]['notes']['count'] == 1 and new['cuts'][0]['notes']['count'] == 0
    with pytest.raises(ValueError):
        first.notes['intervals'][0, 0] = 0


@pytest.mark.parametrize('change', ['text', 'coverage', 'provenance'])
def test_word_text_coverage_and_model_provenance_invalidate_context(change):
    value = partial_words()
    before = cuts.prepare_cut_evidence(value)
    lyrics = value['analysis']['lyrics']
    if change == 'text':
        lyrics['windows'][0]['segments'][0]['words'][0]['text'] = 'نص آخر'
    elif change == 'coverage':
        lyrics['windows'][0]['segments'][0]['end_seconds'] = 3.
    else:
        lyrics['model'] = {'sha256': 'b' * 64}
    assert cuts.prepare_cut_evidence(value).analysis_inputs_sha256 != before.analysis_inputs_sha256


def test_many_intersections_keep_total_count_and_explicit_truncation():
    value = report()
    value['analysis']['polyphonic_notes'] = {**branch(), 'note_events': [
        {'start_seconds': 1., 'end_seconds': 3.} for _ in range(150)]}
    row = observe(value, 2)['cuts'][0]['notes']
    assert row['count'] == 150 and row['event_indices'] == list(range(128))
    assert row['omitted_count'] == 22


def test_event_cap_precedes_copy_of_unused_payload():
    value = report()
    value['analysis']['polyphonic_notes'] = {**branch(), 'note_events': [
        {'start_seconds': 1., 'end_seconds': 3., 'unused': object()}] * (cuts.MAX_EVENTS + 1)}
    with pytest.raises(ValueError, match='bounded note_events'):
        cuts.prepare_cut_evidence(value)


@pytest.mark.parametrize('mutate', [
    lambda r:r['source'].update(sha256='bad'), lambda r:r['source'].update(duration_seconds=True),
    lambda r:r['source'].update(duration_seconds=1201),
    lambda r:r['analysis'].update(polyphonic_notes={**branch(), 'source_sha256': 'b'*64, 'note_events': []}),
    lambda r:r['analysis'].update(polyphonic_notes={**branch(), 'status': 'failed', 'note_events': []}),
    lambda r:r['analysis'].update(polyphonic_notes={**branch(), 'duration_seconds': 9., 'note_events': []}),
    lambda r:r['analysis'].update(polyphonic_notes=branch()),
    lambda r:r['analysis'].update(polyphonic_notes={**branch(), 'note_events': [None]}),
    lambda r:r['analysis'].update(polyphonic_notes={**branch(), 'note_events': [{'start_seconds': 2., 'end_seconds': 1.}]}),
    lambda r:r['analysis'].update(polyphonic_notes={**branch(), 'note_events': [{'start_seconds': float('nan'), 'end_seconds': 1.}]}),
])
def test_invalid_source_or_event_evidence_rejected(mutate):
    value = report()
    mutate(value)
    with pytest.raises(ValueError):
        cuts.prepare_cut_evidence(value)


@pytest.mark.parametrize('boundaries', [[], [{'id': '', 'time_seconds': 1.}],
    [{'id': 'a', 'time_seconds': 1.}, {'id': 'a', 'time_seconds': 2.}],
    [{'id': 'a', 'time_seconds': True}], [{'id': 'a', 'time_seconds': float('inf')}],
    [{'id': 'a', 'time_seconds': -1.}], [{'id': 'a', 'time_seconds': 10.001}],
    [{'id': str(i), 'time_seconds': 1.} for i in range(129)]])
def test_invalid_boundaries_rejected(boundaries):
    with pytest.raises(ValueError):
        cuts.observe_cut_boundaries(cuts.prepare_cut_evidence(report()), boundaries)


def test_old_loop_crossing_output_is_unchanged_and_helpers_are_shared():
    assert loops._event_intervals is cuts._event_intervals
    assert loops._crossings is cuts._crossings
    notes = {**branch(), 'note_events': [
        {'start_seconds': .5, 'end_seconds': 1.5},
        {'start_seconds': 1., 'end_seconds': 2.},
        {'start_seconds': 2.5, 'end_seconds': 3.5}]}
    intervals = loops._event_intervals(notes, 'notes', 'a'*64, 10.)
    assert loops._crossings(intervals, 1., 3.) == {
        'status': 'estimated', 'start_event_indices': [0], 'end_event_indices': [2],
        'start_count': 1, 'end_count': 1, 'reported_limit': 128,
        'start_status': 'estimated', 'end_status': 'estimated'}
    value = partial_words()
    words = loops._event_intervals(value['analysis']['lyrics'], 'words', 'a'*64, 10.)
    assert loops._crossings(words, 1., 3.) == {
        'status': 'estimated', 'start_event_indices': [0], 'end_event_indices': [],
        'start_count': 1, 'end_count': None, 'reported_limit': 128,
        'start_status': 'estimated', 'end_status': 'unknown'}


def test_old_loop_projection_and_digest_have_explicit_regression():
    value = partial_words()
    value['analysis']['rhythm'] = {'method': 'rhythm-v1', 'beats_seconds': [0., .5, 1.], 'ignored': object()}
    value['analysis']['polyphonic_notes'] = {**branch(), 'note_events': [
        {'start_seconds': 1., 'end_seconds': 3., 'pitch_bends': object()}], 'resources': object()}
    expected = {'rhythm': {'method': 'rhythm-v1', 'beats_seconds': [0., .5, 1.]},
        'polyphonic_notes': {**branch(), 'note_events': [{'start_seconds': 1., 'end_seconds': 3.}]},
        'lyrics': {**branch(), 'windows': [
            {'status': 'transcribed_candidate', 'start_seconds': 0., 'end_seconds': 5., 'segments': [
                {'status': 'estimated', 'start_seconds': 0., 'end_seconds': 2., 'words': [
                    {'start_seconds': .6, 'end_seconds': 1.4, 'text': 'كلمة'}]}]},
            {'status': 'vocal_unconfirmed', 'start_seconds': 5., 'end_seconds': 10., 'segments': []}]}}
    expected_digest = hashlib.sha256(json.dumps(expected, ensure_ascii=False, sort_keys=True,
        allow_nan=False, separators=(',', ':')).encode()).hexdigest()
    assert loops._analysis_inputs(value) == expected
    assert loops.analysis_inputs_digest(value) == expected_digest
    new = observe(value, 1., 3.)
    old = loops._crossings(loops._event_intervals(expected['lyrics'], 'words', 'a'*64, 10.), 1., 3.)
    assert [(row['words']['status'], row['words']['count']) for row in new['cuts']] == [
        (old['start_status'], old['start_count']), (old['end_status'], old['end_count'])]
