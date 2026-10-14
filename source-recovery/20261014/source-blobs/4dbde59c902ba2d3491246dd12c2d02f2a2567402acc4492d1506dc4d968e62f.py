from pathlib import Path
p=Path('tests/test_intro_selection.py')
s=p.read_text(encoding='utf-8')
s=s.replace("def test_first_vocal_bar_uses_actual_sustained_stem_activity_not_opening_or_donor(tmp_path):", "def test_rms_leakage_never_approves_an_automatic_first_vocal_cue(tmp_path):")
a=s.index("    result = select(stems, grid, cue_policy='first_vocal')",s.index('def test_rms_leakage'))
b=s.index('\n\ndef test_first_vocal_policy_has_no_opening',a)
s=s[:a]+'''    result = select(stems, grid, cue_policy='first_vocal')
    assert result['status'] == 'unsupported'
    assert 'corroborated' in result['reason'].lower()
    assert result['vocal_activity_diagnostic']['onset_frame'] == 3500
    assert result['vocal_activity_diagnostic']['evidence_kind'] == 'separated_vocals_activity_heuristic'
    assert result['professional_qualified'] is False
'''+s[b:]
# All cue arrangement controls now use independently corroborated word timing.
s=s.replace("result = select(stems, grid, cue_policy='first_vocal')", "result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=independent_voice(stems, arrays, onset=200))",1) if False else s
s=s.replace("    result = select(stems, grid, cue_policy='first_vocal')\n    assert result['status'] == 'unsupported'\n    assert 'preced'", "    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=independent_voice(stems, arrays, onset=200))\n    assert result['status'] == 'unsupported'\n    assert 'preced'")
s=s.replace("    result = select(stems, grid, cue_policy='first_vocal')\n    assert result['status'] == 'selected'\n    assert result['cue_source_frame'] == 16080", "    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=independent_voice(stems, arrays, onset=16200))\n    assert result['status'] == 'selected'\n    assert result['cue_source_frame'] == 16080")
s=s.replace('def independent_voice(stems, arrays):','def independent_voice(stems, arrays, onset=3500):')
s=s.replace("return {'status': 'estimated', 'sample_rate_hz': 8000,", "return {'status': 'estimated', 'evidence_kind': 'corroborated_vocal_phrase', 'sample_rate_hz': 8000,")
s=s.replace("'intervals': [{'start_frame': 3500, 'end_frame': 4500}]}", "'intervals': [{'start_frame': onset, 'end_frame': onset + 1000}],\n            'transcription': {'method': 'controlled original-script word timestamps',\n                'coverage_start_frame': 0, 'coverage_end_frame': len(arrays['vocals']),\n                'words': [{'start_frame': onset, 'end_frame': onset + 300,\n                           'text': 'حركة', 'score': .8}]}}")
s=s.replace("== 'bound_independent_voice_activity'", "== 'corroborated_vocal_phrase'")
s=s.replace("    result = select(stems, grid, cue_policy='first_vocal')\n    assert result['status'] == 'selected'\n    assert result['cue_source_frame'] == 4080", "    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=independent_voice(stems, arrays, onset=3904))\n    assert result['status'] == 'selected'\n    assert result['cue_source_frame'] == 4080")
s=s.replace("    result = select(stems, grid, cue_policy='first_vocal')\n    assert result['cue_source_frame'] == 3280", "    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=independent_voice(stems, arrays))\n    assert result['cue_source_frame'] == 3280")
s=s.replace("cue_policy='first_vocal', vocal_pickup_policy='containing_bar')", "cue_policy='first_vocal', vocal_pickup_policy='containing_bar',\n                    vocal_evidence=independent_voice(stems, arrays, onset=3904))")
s+='''\n\n@pytest.mark.parametrize('case', ['missing_words', 'legacy_activity', 'empty_text', 'score_nan',
    'boolean_score', 'bad_word_clock', 'uncovered_opening', 'uncovered_word',
    'unmatched_voice', 'earlier_voice', 'onset_disagreement', 'zero_word_length',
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
'''
p.write_text(s, encoding='utf-8')
