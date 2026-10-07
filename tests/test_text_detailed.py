import pytest
from djai.text_evaluation import score_text_detailed


def test_japanese_does_not_invent_word_boundaries():
    result=score_text_detailed('私は歌う','私は歌')
    assert result['normalized_characters']['cer']==.25
    assert result['normalized_words'] is None


def test_canonical_equivalence_raw_and_normalized_are_separate():
    result=score_text_detailed('é','e\u0301')
    assert result['raw_characters']['errors']==2
    assert result['normalized_characters']['errors']==0


def test_arabic_diacritics_and_repeated_syllables_remain():
    result=score_text_detailed('لَا لا لا','لا',word_policy='whitespace')
    assert result['normalized_words']['errors']==2
    assert result['normalized_characters']['errors']==5


def test_empty_reference_and_insertions_are_not_zero_error():
    r=score_text_detailed('','歌歌歌')
    assert r['raw_characters']['cer'] is None
    assert r['raw_characters']['errors']==3
    assert r['raw_characters']['negative_case_pass'] is False
    assert score_text_detailed('歌','歌歌歌')['normalized_characters']['cer']==2


def test_space_and_punctuation_removal_is_explicit():
    r=score_text_detailed('Hi, world!','hi world',word_policy='whitespace')
    assert r['raw_characters']['errors']>0
    assert r['normalized_characters']['cer']==0
    assert r['normalized_words']['wer']==0


@pytest.mark.parametrize('reference,estimate,policy',[(None,'','none'),('a','a','guessed'),('a'*2001,'b'*2000,'none'),('a'*25001,'','none')])
def test_invalid_or_excessive_comparisons_rejected(reference,estimate,policy):
    with pytest.raises(ValueError):score_text_detailed(reference,estimate,word_policy=policy)
