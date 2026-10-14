"""Independent first-voice coverage controls, with every raw row preserved."""
from copy import deepcopy
from pathlib import Path
import importlib.util
import pytest

@pytest.fixture
def subject(monkeypatch):
    path=Path(__file__).resolve().parents[1]/'src/djai/intro_selection.py'
    spec=importlib.util.spec_from_file_location('djai._first_voice_completeness',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    monkeypatch.setattr(module,'file_hash',lambda _: 'f'*64)
    return module

def evidence():
    rate=8000
    words=[{'start_frame':int(a*rate),'end_frame':int(b*rate),'text':text,
            'score':.95,'segment_text':'one two three'}
           for a,b,text in [(5,5.3,'one'),(5.3,5.5,'two'),(5.5,5.7,'three')]]
    return {'status':'estimated','evidence_kind':'corroborated_vocal_phrase','time_origin_seconds':0,
            'sample_rate_hz':rate,'frames':rate*130,'vocals_sha256':'f'*64,'method':'unchanged source clock',
            'intervals':[{'start_frame':39600,'end_frame':64000}],
            'transcription':{'method':'unprompted source ASR','coverage_start_frame':0,
                             'coverage_end_frame':rate*120,'words':words}}

def call(subject,data):
    return subject._bound_vocal_phrase(data,Path('/owned/vocals.wav'),data['frames'],data['sample_rate_hz'],.6)

def test_later_high_confidence_phrase_cannot_explain_earlier_sustained_voice(subject):
    data=evidence();data['intervals'].insert(0,{'start_frame':8000,'end_frame':24000})
    before=deepcopy(data)
    with pytest.raises(ValueError,match='Earlier sustained independent voice remains unexplained'):call(subject,data)
    assert data==before

@pytest.mark.parametrize('frames,refused',[(1199,False),(1200,True)])
def test_same_sustained_voice_duration_boundary_is_retained(subject,frames,refused):
    data=evidence();data['intervals'].insert(0,{'start_frame':8000,'end_frame':8000+frames})
    before=deepcopy(data)
    if refused:
        with pytest.raises(ValueError,match='Earlier sustained independent voice remains unexplained'):call(subject,data)
    else:
        result=call(subject,data);assert result['onset_frame']==40000
    assert data==before

def test_original_earliest_supported_phrase_still_passes_without_claiming_voice_absence(subject):
    data=evidence();before=deepcopy(data);result=call(subject,data)
    assert result['first_word']==data['transcription']['words'][0]
    assert result['earlier_unmatched_voice_intervals']==[]
    assert result['lead_phrase_established'] is False
    assert result['earlier_voice_completeness']['quiet_or_undetected_voice_absence_established'] is False
    assert data==before

@pytest.mark.parametrize('caption',['[Music]','موسيقى','Musique'])
def test_excluding_text_caption_cannot_waive_earlier_acoustic_voice(subject,caption):
    data=evidence();data['intervals'].insert(0,{'start_frame':8000,'end_frame':24000})
    data['transcription']['words'].insert(0,{'start_frame':0,'end_frame':800,'text':caption,'segment_text':caption,'score':.9})
    before=deepcopy(data)
    with pytest.raises(ValueError,match='Earlier sustained independent voice remains unexplained'):call(subject,data)
    assert data==before

def test_earlier_interval_ending_at_first_word_is_not_silently_merged(subject):
    data=evidence();data['intervals']=[{'start_frame':8000,'end_frame':40000},{'start_frame':40000,'end_frame':64000}]
    with pytest.raises(ValueError,match='Earlier sustained independent voice remains unexplained'):call(subject,data)