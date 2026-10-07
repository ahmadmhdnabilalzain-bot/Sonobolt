import json
import pytest
from djai.lyrics_worker import inspect_decoded_segments


def segment(**kw):
    return dict({'start':0.,'end':1.,'text':' lyric ','avg_logprob':-1.,'no_speech_prob':.6,'words':[]},**kw)


def test_inclusive_boundaries_preserve_accepted_text_and_timeline():
    accepted,d=inspect_decoded_segments([segment(end=3)],4,2)
    assert accepted==[{'start_seconds':4.,'end_seconds':6,'text':' lyric ','status':'estimated','avg_logprob':-1.,'no_speech_score':.6,'words':[]}]
    assert d['rejected_segments']==[] and d['decoder_segment_count']==1


def test_both_threshold_reasons_and_raw_scores_retained():
    accepted,d=inspect_decoded_segments([segment(avg_logprob=-1.01,no_speech_prob=.61)],0,2)
    assert not accepted
    assert d['rejection_reason_counts']=={'low_avg_logprob':1,'high_no_speech_prob':1}
    assert d['rejected_segments'][0]['text']==' lyric '


@pytest.mark.parametrize('changes',[{'start':float('nan')},{'end':float('inf')},{'avg_logprob':float('nan')},{'no_speech_prob':'bad'},{'text':None}])
def test_invalid_metadata_is_explicit_and_json_finite(changes):
    accepted,d=inspect_decoded_segments([segment(**changes)],0,2)
    assert not accepted and d['rejected_segments'][0]['invalid_metadata_fields']
    json.dumps(d,allow_nan=False)


def test_invalid_timing_and_empty_text():
    accepted,d=inspect_decoded_segments([segment(start=2,end=1),segment(text='  ')],0,3)
    assert not accepted
    assert d['rejection_reason_counts']=={'invalid_timing':1,'empty_text':1}


def test_diagnostic_caps_are_flagged_without_silent_accepted_text_changes():
    text='x'*9000
    accepted,d=inspect_decoded_segments([segment(text=text)]*130,0,2)
    assert len(accepted)==130 and accepted[0]['text']==text
    assert len(d['decoder_segments'])==128 and len(d['decoder_segments'][0]['text'])==8192
    assert d['diagnostic_segments_omitted']==2 and d['diagnostic_texts_truncated']==130


def test_rejection_counts_include_omitted_diagnostics():
    _,d=inspect_decoded_segments([segment(avg_logprob=-2)]*130,0,2)
    assert len(d['rejected_segments'])==128
    assert d['rejection_reason_counts']['low_avg_logprob']==130


def test_default_missing_confidence_keeps_previous_rejection():
    x=segment();del x['avg_logprob'];del x['no_speech_prob']
    accepted,d=inspect_decoded_segments([x],0,2)
    assert not accepted and d['rejected_segments'][0]['avg_logprob']==-99


def test_upstream_capture_exact_only_cap_and_cleanup():
    import logging
    from djai.lyrics_worker import capture_internal_skips
    logger=logging.getLogger('pjs-test-exact');logger.setLevel(logging.WARNING)
    before=list(logger.handlers)
    with capture_internal_skips(logger,30,40) as result:
        logger.debug('unrelated secret %s','not retained')
        for _ in range(130):logger.debug('No speech threshold is met (%f > %f)',.91,.6)
    assert result['count']==130 and len(result['events'])==128 and result['truncated']
    assert result['events'][0]['no_speech_prob']==.91
    assert result['events'][0]['window_start_seconds']==30
    assert logger.level==logging.WARNING and logger.handlers==before


def test_upstream_capture_cleanup_on_lazy_generator_failure():
    import logging
    from djai.lyrics_worker import capture_internal_skips
    logger=logging.getLogger('pjs-test-exception');logger.setLevel(logging.ERROR)
    before=list(logger.handlers)
    def lazy():
        logger.debug('No speech threshold is met (%f > %f)',.8,.6)
        raise RuntimeError('generator failure')
        yield
    with pytest.raises(RuntimeError):
        with capture_internal_skips(logger,0,1) as result:list(lazy())
    assert result['count']==1 and logger.level==logging.ERROR and logger.handlers==before
