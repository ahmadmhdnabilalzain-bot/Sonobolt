"""Real PCM controls for source phrase selection, not listening qualification."""
from copy import deepcopy
import importlib
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf


def select(stems, grid, **options):
    try:
        module = importlib.import_module('djai.intro_selection')
    except ModuleNotFoundError:
        pytest.fail('Missing reusable source-bound intro selector')
    return module.select_intro(stems, grid, **options)


def fixture(tmp_path, meter=4, bars=8, offset=80):
    rate, period = 8000, 200
    frames = offset + bars * meter * period + 40
    grid = {'beat_frames': [offset + i * period for i in range(bars * meter + 1)],
            'downbeat_indices': list(range(0, bars * meter + 1, meter)),
            'beats_per_bar': meter, 'status': 'estimated', 'sample_rate_hz': rate}
    arrays = {name: np.zeros((frames, 2), dtype='float32')
              for name in ('drums', 'bass', 'other', 'vocals')}
    midpoint = offset + 4 * meter * period
    arrays['drums'][offset:midpoint] = [.2, -.2]
    arrays['drums'][midpoint:-40] = [.1, -.1]
    arrays['bass'][offset:-40] = .05
    arrays['other'][offset:midpoint] = .2
    arrays['other'][midpoint:-40] = .001
    paths = {name: tmp_path / (name + '.wav') for name in arrays}
    for name, array in arrays.items():
        sf.write(paths[name], array, rate, subtype='FLOAT')
    return paths, grid, arrays


def save(paths, arrays, rate=8000):
    for name, array in arrays.items():
        sf.write(paths[name], array, rate, subtype='FLOAT')


def test_selects_quiet_rhythmic_four_bars_and_preserves_antiphase_energy(tmp_path):
    stems, grid, _ = fixture(tmp_path)
    before = deepcopy(grid)
    result = select(stems, grid)
    assert result['status'] == 'selected'
    assert result['source_start_frame'] == 3280
    assert result['source_end_frame'] == 6480
    assert result['bar_offsets_frames'] == [0, 800, 1600, 2400, 3200]
    assert result['cue_source_frame'] == 80
    assert result['metrics']['drums_rms'] == pytest.approx(.1)
    assert result['grid_status'] == 'estimated'
    assert result['voice_absence_established'] is False
    assert result['professional_qualified'] is False
    assert grid == before


def test_sparse_quiet_donor_does_not_beat_strong_real_rhythm(tmp_path):
    stems, grid, arrays = fixture(tmp_path)
    arrays['drums'][3280:6480] = .001
    save(stems, arrays)
    result = select(stems, grid)
    assert result['status'] == 'selected'
    assert result['source_start_frame'] != 3280
    assert result['metrics']['drums_rms'] >= .05


def test_no_real_drums_is_unsupported_even_if_bass_is_present(tmp_path):
    stems, grid, arrays = fixture(tmp_path)
    arrays['drums'][:] = .0001
    save(stems, arrays)
    result = select(stems, grid)
    assert result['status'] == 'unsupported'
    assert result['reason']
    assert result['voice_absence_established'] is False


@pytest.mark.parametrize('meter', [2, 3, 5, 7])
def test_musical_bar_count_uses_declared_meter(tmp_path, meter):
    stems, grid, _ = fixture(tmp_path, meter=meter)
    result = select(stems, grid)
    assert result['status'] == 'selected'
    assert result['source_end_frame'] - result['source_start_frame'] == 4 * meter * 200
    assert result['bar_offsets_frames'] == [i * meter * 200 for i in range(5)]


@pytest.mark.parametrize('mutation', [
    'missing_meter', 'bool_meter', 'bad_meter', 'nan_beat', 'duplicate_beat',
    'negative_beat', 'outside_beat', 'missing_downbeat', 'downbeat_order',
    'downbeat_boolean', 'nonzero_origin', 'qualified_status', 'rate_mismatch',
])
def test_malformed_grid_is_refused(tmp_path, mutation):
    stems, grid, arrays = fixture(tmp_path)
    if mutation == 'missing_meter': grid.pop('beats_per_bar')
    if mutation == 'bool_meter': grid['beats_per_bar'] = True
    if mutation == 'bad_meter': grid['beats_per_bar'] = 8
    if mutation == 'nan_beat': grid['beat_frames'][2] = float('nan')
    if mutation == 'duplicate_beat': grid['beat_frames'][2] = grid['beat_frames'][1]
    if mutation == 'negative_beat': grid['beat_frames'][0] = -1
    if mutation == 'outside_beat': grid['beat_frames'][-1] = len(arrays['drums']) + 1
    if mutation == 'missing_downbeat': grid.pop('downbeat_indices')
    if mutation == 'downbeat_order': grid['downbeat_indices'][1:3] = [8, 4]
    if mutation == 'downbeat_boolean': grid['downbeat_indices'][1] = True
    if mutation == 'nonzero_origin': grid['time_origin_seconds'] = .1
    if mutation == 'qualified_status': grid['status'] = 'qualified'
    if mutation == 'rate_mismatch': grid['sample_rate_hz'] = 16000
    assert select(stems, grid)['status'] == 'unsupported'


@pytest.mark.parametrize('mutation', ['missing', 'mono', 'frames', 'rate', 'nan', 'duplicate'])
def test_unaligned_or_invalid_stems_are_refused(tmp_path, mutation):
    stems, grid, arrays = fixture(tmp_path)
    if mutation == 'missing': stems.pop('vocals')
    if mutation == 'mono': sf.write(stems['bass'], arrays['bass'][:, 0], 8000, subtype='FLOAT')
    if mutation == 'frames': sf.write(stems['bass'], arrays['bass'][:-1], 8000, subtype='FLOAT')
    if mutation == 'rate': sf.write(stems['bass'], arrays['bass'], 16000, subtype='FLOAT')
    if mutation == 'nan':
        arrays['vocals'][100, 1] = np.nan
        save(stems, arrays)
    if mutation == 'duplicate': stems['vocals'] = stems['drums']
    assert select(stems, grid)['status'] == 'unsupported'


def test_missing_local_downbeat_does_not_fabricate_complete_bars(tmp_path):
    stems, grid, _ = fixture(tmp_path, bars=4)
    grid['downbeat_indices'].remove(8)
    assert select(stems, grid)['status'] == 'unsupported'


def test_unstable_beat_clock_is_unsupported(tmp_path):
    stems, grid, _ = fixture(tmp_path, bars=4)
    grid['beat_frames'][8] += 80
    assert select(stems, grid)['status'] == 'unsupported'


def test_candidate_search_and_retained_alternatives_are_bounded(tmp_path):
    stems, grid, arrays = fixture(tmp_path, bars=150)
    arrays['drums'][:] = [.1, -.1]
    arrays['other'][:] = .01
    save(stems, arrays)
    result = select(stems, grid)
    assert result['status'] == 'selected'
    assert result['candidate_count'] <= 128
    assert len(result['candidates']) <= 3
    assert result['search_truncated'] is True
    assert result['available_candidate_count'] == 147


def test_opening_cue_is_independent_of_late_stable_donor_with_pickup(tmp_path):
    # Beat zero is a pickup; the first regular bar sequence begins at beat 3.
    # Early model timestamps jitter, so donor stability starts much later.
    stems, grid, _ = fixture(tmp_path, bars=12)
    grid['downbeat_indices'] = [0] + list(range(3, 48, 4))
    for index in range(1, 23, 2):
        grid['beat_frames'][index] += 60
    result = select(stems, grid)
    assert result['status'] == 'selected'
    assert result['cue_source_frame'] == 740
    assert result['source_start_frame'] >= 4680
    assert result['cue_selection']['status'] == 'estimated'
    assert result['cue_selection']['source_beat_index'] == 3
    assert result['cue_selection']['supporting_downbeat_indices'] == [3, 7, 11, 15, 19]


def test_late_first_regular_sequence_is_refused_instead_of_skipping_song(tmp_path):
    stems, grid, _ = fixture(tmp_path, bars=12)
    grid['downbeat_indices'] = [0, 3, 6, 9] + list(range(12, 49, 4))
    result = select(stems, grid)
    assert result['status'] == 'unsupported'
    assert 'opening' in result['reason'].lower()


def test_late_grid_origin_is_refused_even_if_beat_index_zero_is_supported(tmp_path):
    stems, grid, _ = fixture(tmp_path, bars=8, offset=40000)
    result = select(stems, grid)
    assert result['status'] == 'unsupported'
    assert 'opening' in result['reason'].lower()


def test_rms_leakage_never_approves_an_automatic_first_vocal_cue(tmp_path):
    stems, grid, arrays = fixture(tmp_path, bars=12)
    arrays['vocals'][3500:5500] = [.2, -.2]
    # A short earlier transient must not become the sustained vocal entry.
    arrays['vocals'][900:1000] = .3
    save(stems, arrays)
    result = select(stems, grid, cue_policy='first_vocal')
    assert result['status'] == 'unsupported'
    assert 'corroborated' in result['reason'].lower()
    assert result['vocal_activity_diagnostic']['onset_frame'] == 3500
    assert result['vocal_activity_diagnostic']['evidence_kind'] == 'separated_vocals_activity_heuristic'
    assert result['professional_qualified'] is False


def test_first_vocal_policy_has_no_opening_fallback_for_silent_vocal_stem(tmp_path):
    stems, grid, _ = fixture(tmp_path)
    result = select(stems, grid, cue_policy='first_vocal')
    assert result['status'] == 'unsupported'
    assert 'vocal' in result['reason'].lower()


def test_early_vocal_pickup_cannot_be_placed_under_generated_instrumental_intro(tmp_path):
    stems, grid, arrays = fixture(tmp_path, offset=1600)
    arrays['vocals'][200:2000] = .2
    save(stems, arrays)
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=independent_voice(stems, arrays, onset=200))
    assert result['status'] == 'unsupported'
    assert 'preced' in result['reason'].lower()


def test_first_vocal_policy_can_target_later_vocal_bar_after_long_instrumental_opening(tmp_path):
    stems, grid, arrays = fixture(tmp_path, bars=30)
    arrays['vocals'][16200:18200] = .2
    save(stems, arrays)
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=independent_voice(stems, arrays, onset=16200))
    assert result['status'] == 'selected'
    assert result['cue_source_frame'] == 16080
    assert result['cue_selection']['onset_within_body_bar_frames'] == 120


def independent_voice(stems, arrays, onset=3500):
    from djai.cache import file_hash
    return {'status': 'estimated', 'evidence_kind': 'corroborated_vocal_phrase', 'sample_rate_hz': 8000,
            'frames': len(arrays['vocals']), 'vocals_sha256': file_hash(stems['vocals']),
            'time_origin_seconds': 0, 'method': 'controlled independent voice activity timeline',
            'intervals': [{'start_frame': onset, 'end_frame': onset + 1600}],
            'transcription': {'method': 'controlled original-script word timestamps',
                'coverage_start_frame': 0, 'coverage_end_frame': len(arrays['vocals']),
                'words': [{'start_frame': onset, 'end_frame': onset + 300,
                           'text': 'حركة', 'score': .8},
                          {'start_frame': onset + 350, 'end_frame': onset + 600,
                           'text': 'دول', 'score': .8},
                          {'start_frame': onset + 650, 'end_frame': onset + 900,
                           'text': 'كلمات', 'score': .8}]}}


def test_bound_independent_voice_timeline_can_supply_the_first_vocal_bar(tmp_path):
    stems, grid, arrays = fixture(tmp_path)
    evidence = independent_voice(stems, arrays)
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'selected'
    assert result['cue_source_frame'] == 3280
    assert result['cue_selection']['vocal_onset_frame'] == 3500
    assert result['cue_selection']['evidence_kind'] == 'corroborated_vocal_phrase'
    assert result['cue_selection']['status'] == 'estimated'


@pytest.mark.parametrize('case', ['hash', 'rate', 'frames', 'origin', 'status', 'empty', 'outside', 'negative', 'order', 'bool'])
def test_malformed_independent_voice_evidence_is_refused_without_heuristic_fallback(tmp_path, case):
    stems, grid, arrays = fixture(tmp_path)
    arrays['vocals'][3500:5500] = .2
    save(stems, arrays)
    evidence = independent_voice(stems, arrays)
    if case == 'hash': evidence['vocals_sha256'] = '0' * 64
    if case == 'rate': evidence['sample_rate_hz'] = 16000
    if case == 'frames': evidence['frames'] -= 1
    if case == 'origin': evidence['time_origin_seconds'] = 1
    if case == 'status': evidence['status'] = 'unavailable'
    if case == 'empty': evidence['intervals'] = []
    if case == 'outside': evidence['intervals'][0]['end_frame'] = 900000
    if case == 'negative': evidence['intervals'][0]['start_frame'] = -1
    if case == 'order': evidence['intervals'] = [{'start_frame': 4000, 'end_frame': 4500}, {'start_frame': 3500, 'end_frame': 3900}]
    if case == 'bool': evidence['intervals'][0]['start_frame'] = True
    assert select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)['status'] == 'unsupported'


def test_unsupported_cue_policy_is_refused(tmp_path):
    stems, grid, _ = fixture(tmp_path)
    assert select(stems, grid, cue_policy='whatever')['status'] == 'unsupported'


def test_bounded_vocal_pickup_preserves_early_word_before_following_phrase_bar(tmp_path):
    stems, grid, arrays = fixture(tmp_path, bars=12)
    arrays['vocals'][3904:5904] = .2  # 22 ms before the next bar at frame 4080.
    save(stems, arrays)
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=independent_voice(stems, arrays, onset=3904))
    assert result['status'] == 'selected'
    assert result['cue_source_frame'] == 4080
    cue = result['cue_selection']
    assert cue['vocal_onset_frame'] == 3904
    assert cue['vocal_pickup_frames'] == 176
    assert cue['estimated_output_vocal_onset_relative_cue_frames'] == -176
    assert cue['preroll_source_start_frame'] == 3280
    assert cue['pickup_policy'] == 'preserve_bounded_pickup'
    assert cue['pickup_bound_frames'] == 560
    assert result['voice_absence_established'] is False


def test_vocal_onset_outside_pickup_bound_keeps_its_containing_bar(tmp_path):
    stems, grid, arrays = fixture(tmp_path, bars=12)
    arrays['vocals'][3500:5500] = .2  # 72.5 ms before next bar; outside 70 ms.
    save(stems, arrays)
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=independent_voice(stems, arrays))
    assert result['cue_source_frame'] == 3280
    assert result['cue_selection']['vocal_pickup_frames'] == 0
    assert result['cue_selection']['estimated_output_vocal_onset_relative_cue_frames'] == 220


def test_containing_bar_policy_can_explicitly_disallow_pickup_overlap(tmp_path):
    stems, grid, arrays = fixture(tmp_path, bars=12)
    arrays['vocals'][3904:5904] = .2
    save(stems, arrays)
    result = select(stems, grid, cue_policy='first_vocal', vocal_pickup_policy='containing_bar',
                    vocal_evidence=independent_voice(stems, arrays, onset=3904))
    assert result['cue_source_frame'] == 3280
    assert result['cue_selection']['vocal_pickup_frames'] == 0


def test_unknown_pickup_policy_is_refused(tmp_path):
    stems, grid, _ = fixture(tmp_path)
    assert select(stems, grid, vocal_pickup_policy='chop_words')['status'] == 'unsupported'


def test_unsupported_input_grid_metadata_never_claims_an_estimated_grid(tmp_path):
    stems, grid, _ = fixture(tmp_path)
    grid['status'] = 'unsupported'
    result = select(stems, grid)
    assert result['status'] == 'unsupported' and result['grid_status'] == 'unsupported'
    assert 'estimated rhythm grid' in result['reason']
    assert result['professional_qualified'] is False


def test_optional_half_beat_pickup_can_preserve_word_before_first_observed_bar(tmp_path):
    stems, grid, arrays = fixture(tmp_path, offset=2000)
    evidence = independent_voice(stems, arrays, onset=1920)
    original_grid = deepcopy(grid)
    result = select(stems, grid, cue_policy='first_vocal',
                    vocal_pickup_policy='preserve_half_beat_pickup', vocal_evidence=evidence)
    assert result['status'] == 'selected'
    cue = result['cue_selection']
    assert result['cue_source_frame'] == 2000
    assert cue['vocal_pickup_frames'] == 80 and cue['pickup_bound_frames'] == 100
    assert cue['estimated_output_vocal_onset_relative_cue_frames'] == -80
    assert cue['requires_outgoing_vocals_ended_before_pickup'] is True
    assert cue['instrumental_intro_voice_absence_claimed'] is False
    assert cue['lead_phrase_established'] is False
    assert cue['supporting_downbeat_indices'] == [0, 4, 8, 12, 16]
    assert grid == original_grid
    legacy = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert legacy['status'] == 'unsupported'


def test_pre_first_bar_pickup_beyond_half_local_beat_is_refused(tmp_path):
    stems, grid, arrays = fixture(tmp_path, offset=2000)
    result = select(stems, grid, cue_policy='first_vocal',
                    vocal_pickup_policy='preserve_half_beat_pickup',
                    vocal_evidence=independent_voice(stems, arrays, onset=1899))
    assert result['status'] == 'unsupported'
    assert 'half' in result['reason']


def test_optional_musical_pickup_requires_forward_bar_support(tmp_path):
    stems, grid, arrays = fixture(tmp_path, bars=12)
    onset = 4080-80
    grid['downbeat_indices'] = [0, 4, 8, 12, 16, 20, 24, 28, 36, 40, 44, 48]
    result = select(stems, grid, cue_policy='first_vocal',
                    vocal_pickup_policy='preserve_half_beat_pickup',
                    vocal_evidence=independent_voice(stems, arrays, onset=onset))
    assert result['status'] == 'unsupported'
    assert 'forward' in result['reason']


@pytest.mark.parametrize('case', ['missing_words', 'legacy_activity', 'empty_text', 'score_nan',
    'boolean_score', 'bad_word_clock', 'uncovered_opening', 'uncovered_word',
    'unmatched_voice', 'onset_disagreement', 'zero_word_length',
    'word_order', 'transient_voice'])
def test_first_vocal_requires_bound_correlated_voice_and_words(tmp_path, case):
    stems, grid, arrays = fixture(tmp_path, bars=40)
    evidence = independent_voice(stems, arrays)
    words = evidence['transcription']['words']
    if case == 'missing_words': words.clear()
    if case == 'legacy_activity': evidence.pop('evidence_kind')
    if case == 'empty_text': words[0]['text'] = ' '
    if case == 'score_nan': words[0]['score'] = float('nan')
    if case == 'boolean_score': words[0]['score'] = True
    if case == 'bad_word_clock': words[0]['start_frame'] = 1.5
    if case == 'uncovered_opening': evidence['transcription']['coverage_start_frame'] = 100
    if case == 'uncovered_word': evidence['transcription']['coverage_end_frame'] = 3600
    if case == 'unmatched_voice': evidence['intervals'][0] = {'start_frame': 5000, 'end_frame': 7000}
    if case == 'earlier_voice': evidence['intervals'].insert(0, {'start_frame': 100, 'end_frame': 2000})
    if case == 'onset_disagreement':
        evidence['intervals'][0] = {'start_frame': 100, 'end_frame': 12000}
        words[0].update(start_frame=10000, end_frame=10300)
    if case == 'zero_word_length': words[0]['end_frame'] = 3500
    if case == 'word_order': words.append({'start_frame': 3400, 'end_frame': 3500, 'text': 'earlier', 'score': .8})
    if case == 'transient_voice': evidence['intervals'][0]['end_frame'] = 4000
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'unsupported'
    assert result['professional_qualified'] is False


def test_word_onset_does_not_follow_instrument_leakage_in_vocal_stem(tmp_path):
    stems, grid, arrays = fixture(tmp_path, bars=20)
    arrays['vocals'][200:2500] = .4  # percussion bleed is earlier and louder
    arrays['vocals'][7000:9000] = .1
    save(stems, arrays)
    evidence = independent_voice(stems, arrays, onset=7000)
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'selected'
    assert result['cue_selection']['vocal_onset_frame'] == 7000
    assert result['cue_selection']['onset_basis'] == 'corroborated_word_timestamp'
    assert result['cue_selection']['lead_phrase_established'] is False


def test_short_earlier_detector_transient_is_not_a_sustained_phrase(tmp_path):
    stems, grid, arrays = fixture(tmp_path)
    evidence = independent_voice(stems, arrays)
    evidence['intervals'].insert(0, {'start_frame': 100, 'end_frame': 200})
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'selected'
    assert result['cue_selection']['vocal_onset_frame'] == 3500


def test_equally_restrained_donors_prefer_less_source_vocal_workload(tmp_path):
    stems, grid, arrays = fixture(tmp_path)
    arrays['drums'][80:6480] = [.1, -.1]
    arrays['other'][80:6480] = .001
    arrays['vocals'][80:3280] = .2
    save(stems, arrays)
    result = select(stems, grid)
    assert result['status'] == 'selected'
    assert result['source_start_frame'] == 3280
    assert result['metrics']['source_vocal_to_rhythm_ratio'] == 0
    assert result['voice_absence_established'] is False


@pytest.mark.parametrize('score', [0, .1, .499999])
def test_uncertain_first_word_is_refused_instead_of_skipped(tmp_path, score):
    stems, grid, arrays = fixture(tmp_path)
    evidence = independent_voice(stems, arrays)
    evidence['transcription']['words'][0]['score'] = score
    evidence['transcription']['words'].append(
        {'start_frame': 4500, 'end_frame': 4900, 'text': 'confident later', 'score': .99})
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'unsupported'
    assert 'first word' in result['reason'].lower()


def test_declared_word_score_minimum_is_a_recorded_engineering_policy(tmp_path):
    stems, grid, arrays = fixture(tmp_path)
    evidence = independent_voice(stems, arrays)
    evidence['transcription']['words'][0]['score'] = .6
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence,
                    minimum_vocal_word_score=.6)
    assert result['status'] == 'selected'
    activity = result['cue_selection']['vocal_activity']
    assert activity['minimum_first_word_score'] == .6
    assert activity['word_score_threshold_kind'] == 'engineering_filter_not_calibrated_accuracy'
    refused = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence,
                     minimum_vocal_word_score=.7)
    assert refused['status'] == 'unsupported'


@pytest.mark.parametrize('minimum', [0, -.1, 1.1, True, None, float('nan')])
def test_invalid_word_score_policy_cannot_disable_first_word_evidence(tmp_path, minimum):
    stems, grid, arrays = fixture(tmp_path)
    result = select(stems, grid, cue_policy='first_vocal',
                    vocal_evidence=independent_voice(stems, arrays), minimum_vocal_word_score=minimum)
    assert result['status'] == 'unsupported'


@pytest.mark.parametrize('caption', ['موسيقى', '[Music]', 'Musique', 'Música', '音楽'])
def test_known_whole_caption_cannot_waive_earlier_sustained_voice(tmp_path, caption):
    stems, grid, arrays = fixture(tmp_path, bars=12)
    evidence = independent_voice(stems, arrays)
    caption_row = {'start_frame': 1000, 'end_frame': 1500, 'text': caption,
                   'segment_text': caption, 'score': .9}
    evidence['transcription']['words'].insert(0, caption_row)
    evidence['intervals'].insert(0, {'start_frame': 100, 'end_frame': 2000})
    before = deepcopy(evidence)
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'unsupported'
    assert 'Earlier sustained independent voice remains unexplained' in result['reason']
    assert evidence == before
    from djai.intro_selection import lexical_word_projection
    projection = lexical_word_projection(evidence['transcription']['words'])
    assert projection['excluded'][0]['word'] == caption_row
    assert len(projection['words']) == 3
    assert result['voice_absence_established'] is False


def test_music_word_inside_a_lyric_segment_is_not_removed(tmp_path):
    from djai.intro_selection import lexical_word_projection
    word = {'start_frame': 1000, 'end_frame': 1500, 'text': 'Music',
            'segment_text': 'Music makes me dance', 'score': .9}
    projection = lexical_word_projection([word])
    assert projection['words'] == [word]
    assert projection['excluded'] == []


@pytest.mark.parametrize('text,segment', [('unknown', 'unknown'), ('موسيقى', None),
    ('Music', 'Music later'), ('[other sound]', '[other sound]')])
def test_unknown_earlier_word_cannot_be_discarded_to_reach_later_lyrics(tmp_path, text, segment):
    stems, grid, arrays = fixture(tmp_path, bars=12)
    evidence = independent_voice(stems, arrays)
    earlier = {'start_frame': 100, 'end_frame': 300, 'text': text, 'score': .9}
    if segment is not None: earlier['segment_text'] = segment
    evidence['transcription']['words'].insert(0, earlier)
    evidence['intervals'].insert(0, {'start_frame': 0, 'end_frame': 2000})
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'unsupported'


def test_earlier_unexplained_singing_interval_prevents_later_lexical_cue(tmp_path):
    stems, grid, arrays = fixture(tmp_path)
    evidence = independent_voice(stems, arrays)
    evidence['intervals'].insert(0, {'start_frame': 100, 'end_frame': 2000})
    before = deepcopy(evidence)
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'unsupported'
    assert 'Earlier sustained independent voice remains unexplained' in result['reason']
    assert evidence == before


@pytest.mark.parametrize('case', ['one_word', 'two_words', 'low_later_score', 'long_gap', 'outside_voice'])
def test_first_lyrical_phrase_needs_three_contiguous_corroborated_words(tmp_path, case):
    stems, grid, arrays = fixture(tmp_path, bars=100)
    evidence = independent_voice(stems, arrays)
    words = evidence['transcription']['words']
    if case == 'one_word': del words[1:]
    if case == 'two_words': del words[2:]
    if case == 'low_later_score': words[1]['score'] = .4
    if case == 'long_gap': words[2].update(start_frame=20000, end_frame=20400)
    if case == 'outside_voice': words[2].update(start_frame=5200, end_frame=5600)
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'unsupported'



def test_music_caption_does_not_explain_earlier_voice_in_el_haraka_shaped_control(tmp_path):
    # Source-clock synthetic control shaped like the observed model disagreement;
    # these times are evidence input, never a song-specific arrangement offset.
    stems, grid, arrays = fixture(tmp_path, bars=500)
    evidence = independent_voice(stems, arrays, onset=round(19.66 * 8000))
    evidence['intervals'] = [
        {'start_frame': round(.4714 * 8000), 'end_frame': round(18.0286 * 8000)},
        {'start_frame': round(19.457 * 8000), 'end_frame': round(33.386 * 8000)}]
    words = evidence['transcription']['words']
    words[0]['score'] = .5258
    words.insert(0, {'start_frame': round(16.68 * 8000),
        'end_frame': round(17.64 * 8000), 'text': ' موسيقى',
        'segment_text': 'موسيقى', 'score': .7589})
    before = deepcopy(evidence)
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'unsupported'
    assert 'Earlier sustained independent voice remains unexplained' in result['reason']
    assert evidence == before
    from djai.intro_selection import lexical_word_projection
    projection = lexical_word_projection(words)
    assert projection['excluded'][0]['word'] == words[0]
    assert result['professional_qualified'] is False


# Frozen controls with isolated scope_ fixture names.
"""Model-free scope controls; no waveforms, inference, scores changed or words dropped."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import pytest

@pytest.fixture
def scope_subject(monkeypatch):
    path = Path(__file__).resolve().parents[1] / 'src/djai/intro_selection.py'
    spec = importlib.util.spec_from_file_location('djai._vocal_phrase_scope_candidate', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'file_hash', lambda _: 'f' * 64)
    return module

def scope_evidence():
    rate = 8000

    def word(start, end, text, score=0.85):
        return {'start_frame': round(start * rate), 'end_frame': round(end * rate), 'text': text, 'score': score, 'language': 'en', 'segment_text': 'one two three'}
    return {'status': 'estimated', 'evidence_kind': 'corroborated_vocal_phrase', 'time_origin_seconds': 0, 'sample_rate_hz': rate, 'frames': rate * 130, 'vocals_sha256': 'f' * 64, 'method': 'frozen source clock control', 'intervals': [{'start_frame': round(4.95 * rate), 'end_frame': 8 * rate}], 'transcription': {'method': 'unchanged original-source ASR', 'coverage_start_frame': 0, 'coverage_end_frame': rate * 120, 'words': [word(5.0, 5.3, 'one'), word(5.3, 5.5, 'two'), word(5.5, 5.7, 'three'), word(54.0, 54.68, 'later'), word(54.68, 55.38, 'phrase'), word(55.36, 56.06, 'tail')]}}

def scope_call(scope_subject, data):
    return scope_subject._bound_vocal_phrase(data, Path('/owned/unchanged-vocals.wav'), data['frames'], data['sample_rate_hz'], 0.6)

def test_later_overlap_is_retained_without_invalidating_supported_earliest_phrase(scope_subject):
    data = scope_evidence()
    before = deepcopy(data)
    result = scope_call(scope_subject, data)
    assert data == before
    assert result['onset_frame'] == 5 * 8000
    assert result['first_word'] == data['transcription']['words'][0]
    assert result['phrase_anchor_words'] == data['transcription']['words'][:3]
    assert result['overlapping_word_spans'] == [{'previous_word_index': 4, 'word_index': 5, 'overlap_frames': 160}]
    assert result['word_span_validation_scope']['all_original_word_rows_preserved']
    assert result['minimum_first_word_score'] == 0.6
    assert result['onset_disagreement_bound_frames'] == 0.75 * 8000
    assert result['lead_phrase_established'] is False

def test_same_overlap_in_earliest_anchors_remains_refused(scope_subject):
    data = scope_evidence()
    data['transcription']['words'][1]['start_frame'] -= 160
    with pytest.raises(ValueError, match='first lexical phrase contains overlapping'):
        scope_call(scope_subject, data)

def test_later_word_cannot_reorder_before_earliest_phrase(scope_subject):
    data = scope_evidence()
    data['transcription']['words'][-1]['start_frame'] = 4 * 8000
    with pytest.raises(ValueError, match='ordered contained'):
        scope_call(scope_subject, data)

@pytest.mark.parametrize('mutation', ['zero_duration', 'negative_time', 'outside_coverage', 'bool_score', 'nan_score', 'negative_score', 'empty_text'])
def test_malformed_later_row_still_refuses_entire_input(scope_subject, mutation):
    data = scope_evidence()
    row = data['transcription']['words'][-1]
    if mutation == 'zero_duration':
        row['end_frame'] = row['start_frame']
    elif mutation == 'negative_time':
        row['start_frame'] = -1
    elif mutation == 'outside_coverage':
        row['end_frame'] = data['frames']
    elif mutation == 'bool_score':
        row['score'] = True
    elif mutation == 'nan_score':
        row['score'] = float('nan')
    elif mutation == 'negative_score':
        row['score'] = -0.01
    else:
        row['text'] = ' '
    with pytest.raises(ValueError, match='ordered contained'):
        scope_call(scope_subject, data)

@pytest.mark.parametrize('index', [0, 1, 2])
def test_uncertain_earliest_word_is_never_replaced_with_a_later_strong_word(scope_subject, index):
    data = scope_evidence()
    data['transcription']['words'][index]['score'] = 0.59
    with pytest.raises(ValueError, match='score minimum'):
        scope_call(scope_subject, data)

def test_earliest_word_without_voice_corroboration_is_not_skipped(scope_subject):
    data = scope_evidence()
    data['intervals'][0] = {'start_frame': 60 * 8000, 'end_frame': 63 * 8000}
    with pytest.raises(ValueError, match='earliest lexical word does not overlap'):
        scope_call(scope_subject, data)

def test_source_voice_and_word_onset_tolerance_is_unchanged(scope_subject):
    data = scope_evidence()
    data['transcription']['words'][0]['start_frame'] = 4 * 8000
    with pytest.raises(ValueError, match='onset estimates disagree'):
        scope_call(scope_subject, data)

def test_three_words_split_across_voice_intervals_are_not_newly_admitted(scope_subject):
    data = scope_evidence()
    data['intervals'] = [{'start_frame': round(4.95 * 8000), 'end_frame': round(5.35 * 8000)}, {'start_frame': round(5.4 * 8000), 'end_frame': 8 * 8000}]
    with pytest.raises(ValueError, match='first three lexical words do not share'):
        scope_call(scope_subject, data)


# Frozen controls with isolated completeness_ fixture names.
"""Independent first-voice coverage controls, with every raw row preserved."""
from copy import deepcopy
from pathlib import Path
import importlib.util
import pytest

@pytest.fixture
def completeness_subject(monkeypatch):
    path = Path(__file__).resolve().parents[1] / 'src/djai/intro_selection.py'
    spec = importlib.util.spec_from_file_location('djai._first_voice_completeness', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'file_hash', lambda _: 'f' * 64)
    return module

def completeness_evidence():
    rate = 8000
    words = [{'start_frame': int(a * rate), 'end_frame': int(b * rate), 'text': text, 'score': 0.95, 'segment_text': 'one two three'} for a, b, text in [(5, 5.3, 'one'), (5.3, 5.5, 'two'), (5.5, 5.7, 'three')]]
    return {'status': 'estimated', 'evidence_kind': 'corroborated_vocal_phrase', 'time_origin_seconds': 0, 'sample_rate_hz': rate, 'frames': rate * 130, 'vocals_sha256': 'f' * 64, 'method': 'unchanged source clock', 'intervals': [{'start_frame': 39600, 'end_frame': 64000}], 'transcription': {'method': 'unprompted source ASR', 'coverage_start_frame': 0, 'coverage_end_frame': rate * 120, 'words': words}}

def completeness_call(completeness_subject, data):
    return completeness_subject._bound_vocal_phrase(data, Path('/owned/vocals.wav'), data['frames'], data['sample_rate_hz'], 0.6)

def test_later_high_confidence_phrase_cannot_explain_earlier_sustained_voice(completeness_subject):
    data = completeness_evidence()
    data['intervals'].insert(0, {'start_frame': 8000, 'end_frame': 24000})
    before = deepcopy(data)
    with pytest.raises(ValueError, match='Earlier sustained independent voice remains unexplained'):
        completeness_call(completeness_subject, data)
    assert data == before

@pytest.mark.parametrize('frames,refused', [(1199, False), (1200, True)])
def test_same_sustained_voice_duration_boundary_is_retained(completeness_subject, frames, refused):
    data = completeness_evidence()
    data['intervals'].insert(0, {'start_frame': 8000, 'end_frame': 8000 + frames})
    before = deepcopy(data)
    if refused:
        with pytest.raises(ValueError, match='Earlier sustained independent voice remains unexplained'):
            completeness_call(completeness_subject, data)
    else:
        result = completeness_call(completeness_subject, data)
        assert result['onset_frame'] == 40000
    assert data == before

def test_original_earliest_supported_phrase_still_passes_without_claiming_voice_absence(completeness_subject):
    data = completeness_evidence()
    before = deepcopy(data)
    result = completeness_call(completeness_subject, data)
    assert result['first_word'] == data['transcription']['words'][0]
    assert result['earlier_unmatched_voice_intervals'] == []
    assert result['lead_phrase_established'] is False
    assert result['earlier_voice_completeness']['quiet_or_undetected_voice_absence_established'] is False
    assert data == before

@pytest.mark.parametrize('caption', ['[Music]', 'موسيقى', 'Musique'])
def test_excluding_text_caption_cannot_waive_earlier_acoustic_voice(completeness_subject, caption):
    data = completeness_evidence()
    data['intervals'].insert(0, {'start_frame': 8000, 'end_frame': 24000})
    data['transcription']['words'].insert(0, {'start_frame': 0, 'end_frame': 800, 'text': caption, 'segment_text': caption, 'score': 0.9})
    before = deepcopy(data)
    with pytest.raises(ValueError, match='Earlier sustained independent voice remains unexplained'):
        completeness_call(completeness_subject, data)
    assert data == before

def test_earlier_interval_ending_at_first_word_is_not_silently_merged(completeness_subject):
    data = completeness_evidence()
    data['intervals'] = [{'start_frame': 8000, 'end_frame': 40000}, {'start_frame': 40000, 'end_frame': 64000}]
    with pytest.raises(ValueError, match='Earlier sustained independent voice remains unexplained'):
        completeness_call(completeness_subject, data)
