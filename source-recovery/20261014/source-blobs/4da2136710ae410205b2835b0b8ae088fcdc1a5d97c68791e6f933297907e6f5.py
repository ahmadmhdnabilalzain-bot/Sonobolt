from pathlib import Path
p=Path('tests/test_intro_selection.py')
s=p.read_text(encoding='utf-8')
s=s.replace("'text': 'حركة', 'score': .8}]}}", "'text': 'حركة', 'score': .8},\n                          {'start_frame': onset + 350, 'end_frame': onset + 600,\n                           'text': 'دول', 'score': .8},\n                          {'start_frame': onset + 650, 'end_frame': onset + 900,\n                           'text': 'كلمات', 'score': .8}]}}")
s=s.replace("'unmatched_voice', 'earlier_voice', 'onset_disagreement'", "'unmatched_voice', 'onset_disagreement'")
s=s.replace("        {'start_frame': 4000, 'end_frame': 4500, 'text': 'confident later', 'score': .99})", "        {'start_frame': 4500, 'end_frame': 4900, 'text': 'confident later', 'score': .99})")
s+='''

@pytest.mark.parametrize('caption', ['موسيقى', '[Music]', 'Musique', 'Música', '音楽'])
def test_known_whole_caption_is_retained_but_does_not_replace_lyrical_phrase(tmp_path, caption):
    stems, grid, arrays = fixture(tmp_path, bars=12)
    evidence = independent_voice(stems, arrays)
    caption_row = {'start_frame': 1000, 'end_frame': 1500, 'text': caption,
                   'segment_text': caption, 'score': .9}
    evidence['transcription']['words'].insert(0, caption_row)
    evidence['intervals'].insert(0, {'start_frame': 100, 'end_frame': 2000})
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'selected'
    activity = result['cue_selection']['vocal_activity']
    assert activity['onset_frame'] == 3500
    assert activity['excluded_non_lyrical_annotations'][0]['word'] == caption_row
    assert activity['earlier_unmatched_voice_intervals'] == [{'start_frame': 100, 'end_frame': 2000}]
    assert len(activity['phrase_anchor_words']) == 3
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


def test_earlier_uncertain_singing_detector_interval_does_not_define_lexical_cue(tmp_path):
    stems, grid, arrays = fixture(tmp_path)
    evidence = independent_voice(stems, arrays)
    evidence['intervals'].insert(0, {'start_frame': 100, 'end_frame': 2000})
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'selected'
    assert result['cue_selection']['vocal_onset_frame'] == 3500
    assert result['cue_selection']['vocal_activity']['earlier_unmatched_voice_intervals']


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
'''
p.write_text(s,encoding='utf-8')
