from pathlib import Path
p=Path('tests/test_intro_selection.py')
s=p.read_text(encoding='utf-8')+'''


def test_music_caption_and_earlier_acoustic_false_positive_do_not_supply_el_haraka_development_cue(tmp_path):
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
    result = select(stems, grid, cue_policy='first_vocal', vocal_evidence=evidence)
    assert result['status'] == 'selected'
    assert result['cue_selection']['vocal_onset_frame'] == round(19.66 * 8000)
    activity = result['cue_selection']['vocal_activity']
    assert activity['corroborating_voice_interval'] == evidence['intervals'][1]
    assert activity['excluded_non_lyrical_annotations'][0]['word'] == words[0]
    assert activity['onset_disagreement_frames'] == round(19.66 * 8000) - round(19.457 * 8000)
    assert result['professional_qualified'] is False
'''
p.write_text(s,encoding='utf-8')
