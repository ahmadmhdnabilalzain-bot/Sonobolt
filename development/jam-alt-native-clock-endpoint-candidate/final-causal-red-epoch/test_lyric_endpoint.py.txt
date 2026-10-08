"""Real gapless frame clocks and worker publication; learned text is a test seam."""
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import uuid

import pytest
import soundfile as sf
from djai.cache import file_hash
from djai.fusion import _check_producer_intervals

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('_native_endpoint_fixture_'+uuid.uuid4().hex,HERE/'worker_fixture.py')
f=importlib.util.module_from_spec(spec);sys.modules[spec.name]=f;spec.loader.exec_module(f)
# Natural 16 kHz resample endpoint geometry must be observed by the real decoder.
f.FRAMES=44118

def case(tmp_path,monkeypatch,backend,*,short=False):
    worker,source,out,baseline,header,job,calls=f.lyric_case(tmp_path,monkeypatch,backend)
    model,_=worker._backend(backend)[1]()
    def transcribe(y,**kwargs):
        end=len(y)/16000
        calls.append((len(y),kwargs))
        row={'start':.1,'end':end,'text':'synthetic learned-boundary candidate',
             'avg_logprob':-.2,'no_speech_prob':.1,
             'words':[{'start':.1,'end':end,'word':'synthetic','probability':.9}]}
        if backend=='base':return {'segments':[row]}
        return iter([row]),SimpleNamespace(language='en',language_probability=1.,all_language_probs=[('en',1.)])
    monkeypatch.setattr(model,'transcribe',transcribe)
    if short:
        decode=worker.decode_file
        def shorter(*args,**kwargs):
            decode(*args,**kwargs)
            y,rate=sf.read(args[1],dtype='float32');sf.write(args[1],y[:-2],rate,subtype='FLOAT')
        monkeypatch.setattr(worker,'decode_file',shorter)
    original_hash=file_hash(source)
    result=worker.work(job)
    assert calls and result['status']=='complete' and file_hash(source)==original_hash
    assert json.loads((out/'lyrics.json').read_bytes())==result
    assert result['source_timeline']['frames']==f.FRAMES
    row=result['windows'][-1]
    assert row['status']=='transcribed_candidate' and len(row['segments'])==1
    assert row['segments'][0]['words'] and row['decoder_segment_count']==1
    assert row['segments'][0]['text']=='synthetic learned-boundary candidate'
    return result,baseline,out

@pytest.mark.parametrize('backend',['base','turbo-int8'])
def test_nonempty_final_segment_and_word_fit_native_source_and_real_fusion(tmp_path,monkeypatch,backend):
    result,baseline,out=case(tmp_path,monkeypatch,backend)
    canonical=sf.info(out/'canonical.wav').frames/16000
    assert canonical>result['duration_seconds']
    assert canonical-result['source_timeline']['duration_seconds']<1/16000
    assert result['duration_seconds']==baseline['duration_seconds']
    # Genuine downstream interval admission is the intended failing consumer.
    _check_producer_intervals(result,baseline['duration_seconds'],'lyrics')
    row=result['windows'][-1]
    assert row['segments'][0]['end_seconds']<=row['end_seconds']<=result['duration_seconds']
    assert row['segments'][0]['words'][0]['end_seconds']<=result['duration_seconds']
    # Preserve actual model endpoint in diagnostics; clipping is only accepted evidence.
    assert row['decoder_segments'][0]['end_seconds']==canonical

def test_short_canonical_nonempty_candidate_preserves_uncovered_native_tail(tmp_path,monkeypatch):
    result,baseline,out=case(tmp_path,monkeypatch,'base',short=True)
    canonical=sf.info(out/'canonical.wav').frames/16000
    assert canonical<result['duration_seconds']==baseline['duration_seconds']
    _check_producer_intervals(result,baseline['duration_seconds'],'lyrics')
    row=result['windows'][-1]
    assert row['end_seconds']==canonical
    assert row['segments'][0]['end_seconds']==canonical
    assert row['segments'][0]['words'][0]['end_seconds']==canonical


def test_forced_turbo_diagnostic_nonempty_endpoint_fits_native_source(tmp_path,monkeypatch):
    worker,source,out,baseline,header,job,calls=f.turbo_case(tmp_path,monkeypatch)
    model,manifest=worker.load_turbo_model()
    def transcribe(y,**kwargs):
        end=len(y)/16000
        calls.append(len(y))
        row={'start':.1,'end':end,'text':'synthetic forced diagnostic',
             'avg_logprob':-.2,'no_speech_prob':.1,
             'words':[{'start':.1,'end':end,'word':'synthetic','probability':.9}]}
        return iter([row]),SimpleNamespace(language='en',language_probability=1.,all_language_probs=[('en',1.)])
    monkeypatch.setattr(model,'transcribe',transcribe)
    monkeypatch.setattr(worker,'load_turbo_model',lambda:(model,manifest))
    original_hash=file_hash(source)
    result=worker.work(job)
    assert calls and result['status']=='complete' and file_hash(source)==original_hash
    assert json.loads((out/'turbo-probe.json').read_bytes())==result
    canonical=result['canonical']['frames']/16000
    assert canonical>result['duration_seconds']==baseline['duration_seconds']
    assert len(result['accepted_segments'])==1 and result['accepted_segments'][0]['words']
    assert result['decoder_diagnostics']['decoder_segment_count']==1
    assert result['decoder_diagnostics']['decoder_segments'][0]['end_seconds']==canonical
    assert result['accepted_segments'][0]['end_seconds']<=result['duration_seconds']
    assert result['accepted_segments'][0]['words'][0]['end_seconds']<=result['duration_seconds']
