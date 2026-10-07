from djai.text_evaluation import score_text


def test_text_error_preserves_script_and_counts_omission():
    assert score_text('مرحبا بالعالم','مرحبا')['wer']==.5
    assert score_text('HELLO, world!','hello world')['wer']==0
    assert score_text('abc','axc')['cer']==1/3
    assert score_text('','invented')['negative_case_pass'] is False
    assert score_text('','')['negative_case_pass'] is True
