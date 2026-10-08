"""Real inspector and fusion admission; explicit candidate metadata, no models."""
import importlib.util
from pathlib import Path
import sys
import uuid

import pytest
from djai.fusion import _check_producer_intervals

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('djai._native_word_'+uuid.uuid4().hex,HERE/'lyrics_worker.py')
worker=importlib.util.module_from_spec(spec);sys.modules[spec.name]=worker
# Bind only the exact staged new helper while importing its unintegrated consumer.
# The inspector never calls this helper; restore the production namespace afterward.
import hashlib
from djai import audio
common=HERE.parents[1]/'.runtime/staged-native-clock-contract/audio_candidate.py'
assert hashlib.sha256(common.read_bytes()).hexdigest()=='9f7651b6de7cbc90e07a1fa9a8a06d994afd74e512614b6632b6f36345325df3'
shared_spec=importlib.util.spec_from_file_location('djai._word_clock_'+uuid.uuid4().hex,common)
shared=importlib.util.module_from_spec(shared_spec);sys.modules[shared_spec.name]=shared;shared_spec.loader.exec_module(shared)
shared.ROOT=audio.ROOT
sentinel=object();original=getattr(audio,'native_decoded_timeline',sentinel)
audio.native_decoded_timeline=shared.native_decoded_timeline
try:spec.loader.exec_module(worker)
finally:
    if original is sentinel:del audio.native_decoded_timeline
    else:audio.native_decoded_timeline=original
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
