from pathlib import Path
p=Path('tests/test_intro_selection.py')
s=p.read_text(encoding='utf-8')+'''

@pytest.mark.parametrize('score', [0, .1, .499999])
def test_uncertain_first_word_is_refused_instead_of_skipped(tmp_path, score):
    stems, grid, arrays = fixture(tmp_path)
    evidence = independent_voice(stems, arrays)
    evidence['transcription']['words'][0]['score'] = score
    evidence['transcription']['words'].append(
        {'start_frame': 4000, 'end_frame': 4500, 'text': 'confident later', 'score': .99})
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
'''
p.write_text(s,encoding='utf-8')
p=Path('src/djai/intro_selection.py')
s=p.read_text(encoding='utf-8').replace('def _bound_vocal_phrase(evidence, path, frames, rate):', 'def _bound_vocal_phrase(evidence, path, frames, rate, minimum_word_score):')
s=s.replace("    voice, word = sustained[0], words[0]\n", "    voice, word = sustained[0], words[0]\n    if word['score'] < minimum_word_score:\n        raise ValueError('The first word fails the declared engineering score minimum; later words cannot replace an uncertain opening.')\n")
s=s.replace("            'first_word': word, 'corroborating_voice_interval': voice,", "            'first_word': word, 'corroborating_voice_interval': voice,\n            'minimum_first_word_score': minimum_word_score,\n            'word_score_threshold_kind': 'engineering_filter_not_calibrated_accuracy',")
s=s.replace('def _first_vocal_cue(grid, meter, rate, reader, path, evidence, pickup_policy):', 'def _first_vocal_cue(grid, meter, rate, reader, path, evidence, pickup_policy, minimum_word_score):')
s=s.replace('_bound_vocal_phrase(evidence, path, reader.frames, rate)', '_bound_vocal_phrase(evidence, path, reader.frames, rate, minimum_word_score)')
s=s.replace("                 vocal_pickup_policy='preserve_bounded_pickup') -> dict:", "                 vocal_pickup_policy='preserve_bounded_pickup', minimum_vocal_word_score=.5) -> dict:")
s=s.replace("    try:\n        if cue_policy not in", "    try:\n        if (isinstance(minimum_vocal_word_score, bool)\n                or not isinstance(minimum_vocal_word_score, (int, float))\n                or not np.isfinite(minimum_vocal_word_score)\n                or not 0 < minimum_vocal_word_score <= 1):\n            raise ValueError('A finite positive bounded first-word engineering score minimum is required.')\n        if cue_policy not in")
s=s.replace("paths['vocals'], vocal_evidence, vocal_pickup_policy))", "paths['vocals'], vocal_evidence, vocal_pickup_policy,\n                                                   minimum_vocal_word_score))")
p.write_text(s,encoding='utf-8')
