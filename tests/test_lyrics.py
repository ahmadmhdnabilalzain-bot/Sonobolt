from djai.lyrics_worker import bounded_words


def test_word_timeline_keeps_original_script_and_rejects_invalid_bounds():
    words = [{'start': .1, 'end': .5, 'word': 'مرحبا', 'probability': .8},
             {'start': -1, 'end': .5, 'word': 'bad'},
             {'start': 1, 'end': 20, 'word': 'outside'},
             {'start': 1, 'end': float('nan'), 'word': 'invalid'}]
    result = bounded_words(words, 30, 2)
    assert len(result) == 1
    assert result[0]['text'] == 'مرحبا'
    assert result[0]['start_seconds'] == 30.1 and result[0]['end_seconds'] == 30.5
    assert result[0]['score_kind'] == 'uncalibrated_model'
