"""Real inspector and fusion admission; explicit candidate metadata, no models."""
import importlib.util
from pathlib import Path
import sys
import uuid

import pytest
from djai.fusion import _check_producer_intervals

from djai import lyrics_worker as worker
DURATION=1.000385

def inspect(word_start):
    raw_end=DURATION+.005
    rows,diagnostics=worker.inspect_decoded_segments([{'start':0.,'end':raw_end,
        'text':'synthetic candidate','avg_logprob':-.2,'no_speech_prob':.1,
        'words':[{'start':word_start,'end':raw_end,'word':'synthetic','probability':.9}]}],0.,DURATION)
    assert len(rows)==1 and rows[0]['end_seconds']==DURATION
    assert diagnostics['decoder_segment_count']==1
    assert diagnostics['decoder_segments'][0]['end_seconds']==raw_end
    assert diagnostics['decoder_segments'][0]['acceptance']=='accepted'
    evidence={'duration_seconds':DURATION,'windows':[{'start_seconds':0.,'end_seconds':DURATION,'segments':rows}]}
    return rows,diagnostics,evidence

@pytest.mark.parametrize('word_start',[DURATION,DURATION+.001])
def test_word_start_at_or_beyond_native_end_cannot_publish_nonpositive_interval(word_start):
    rows,diagnostics,evidence=inspect(word_start)
    # Segment acceptance and original decoder endpoint are reached before the
    # actual producer interval contract encounters a zero/reversed word.
    _check_producer_intervals(evidence,DURATION,'lyrics')
    assert rows[0]['words']==[]

def test_valid_straddling_word_keeps_positive_clipped_interval_and_raw_diagnostics():
    start=DURATION-.001
    rows,diagnostics,evidence=inspect(start)
    _check_producer_intervals(evidence,DURATION,'lyrics')
    assert rows[0]['words']==[{'start_seconds':start,'end_seconds':DURATION,
        'text':'synthetic','score':.9,'score_kind':'uncalibrated_model'}]
    assert diagnostics['decoder_segments'][0]['end_seconds']==DURATION+.005
