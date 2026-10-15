"""Prospective V2 connected controls, Ubicloud only; synthetic producer/model boundary."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf
from djai import intro_preparation as prep, intro_selection as select
from djai.cache import file_hash

ROOT = Path(__file__).resolve().parents[2]
POLICY = 'acoustic_phrase_start_v2'


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT/relative)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def evidence(tmp_path, words=None):
    helper = module('v2_original_selection_fixture', 'tests/test_intro_selection.py')
    stems, grid, arrays = helper.fixture(tmp_path)
    value = helper.independent_voice(stems, arrays)
    value['transcription']['words'] = [] if words is None else words
    value['earliest_positive_voice_witness'] = {
        'interval': value['intervals'][0], 'sample_rate_hz': 8000, 'frames': value['frames'],
        'coverage_start_frame': 0, 'coverage_end_frame': value['frames'],
        'threshold': .51, 'comparison': 'strictly_greater', 'short_positive_events_retained': True}
    return stems, grid, value


@pytest.mark.parametrize('words', [[], [{'start_frame':3500,'end_frame':3800,'score':.01,'text':'uncertain'}]])
def test_v2_has_no_lexical_count_score_prerequisite_while_default_and_v1_still_refuse(tmp_path, words):
    stems, grid, value = evidence(tmp_path, words)
    original = deepcopy(value)
    result = select.select_intro(stems, grid, cue_policy='first_vocal', vocal_evidence=value,
                                 vocal_anchor_policy=POLICY)
    assert result['status'] == 'selected'
    activity = result['cue_selection']['vocal_activity']
    assert activity['evidence_kind'] == 'acoustic_voice_anchor_v2'
    assert activity['schema'] == 'acoustic-voice-anchor-v2' and 'first_word' not in activity
    assert activity['original_transcription']['words'] == words
    assert 'all_positive_intervals' not in activity
    assert activity['sustained_voice_intervals'] == value['intervals']
    assert activity['lead_phrase_established'] is False and value == original
    for policy in ('corroborated_word_timestamp','acoustic_phrase_start_v1'):
        rejected = select.select_intro(stems, grid, cue_policy='first_vocal', vocal_evidence=value,
                                       vocal_anchor_policy=policy)
        assert rejected['status'] == 'unsupported'


@pytest.mark.parametrize('early_frames', [1, 1199])
def test_v2_never_skips_earlier_raw_positive_even_below150ms(tmp_path, early_frames):
    stems, grid, value = evidence(tmp_path)
    early = {'start_frame':1600,'end_frame':1600+early_frames}
    value['earliest_positive_voice_witness']['interval'] = early
    with pytest.raises(ValueError, match='raw positive|unknown activity'):
        select._bound_vocal_phrase(value,stems['vocals'],value['frames'],8000,.5,vocal_anchor_policy=POLICY)


def test_earlier_lexical_contradiction_refuses_but_later_words_do_not_retime_earliest_voice(tmp_path):
    stems, grid, value = evidence(tmp_path, [{'start_frame':6000,'end_frame':6300,'score':.9,'text':'later'}])
    activity = select._bound_vocal_phrase(value,stems['vocals'],value['frames'],8000,.5,vocal_anchor_policy=POLICY)
    assert activity['onset_frame'] == 3500
    value['transcription']['words'] = [{'start_frame':1000,'end_frame':1300,'score':.1,'text':'earlier'}]
    with pytest.raises(ValueError, match='Earlier lexical'):
        select._bound_vocal_phrase(value,stems['vocals'],value['frames'],8000,.5,vocal_anchor_policy=POLICY)


def typed_empty(base, monkeypatch):
    helper = module('v2_supervised_boundary_fixture', 'development/vocal-path-rebinding-red/test_vocal_path_rebinding.py')
    source,path,value = helper.construct(base,monkeypatch)
    root = path.parent; word_path = Path(value['reports']['words']['path'])
    words = json.loads(word_path.read_text(encoding='utf8'))
    for window in words['windows']:
        window['decoded_segments'] = []; window['segments'] = []
    helper.write_json(word_path,words)
    value['reports']['words']['sha256'] = helper.digest(word_path)
    value['evidence_exports_sha256'][str(word_path)] = helper.digest(word_path)
    value['transcription']['words'] = []
    value['transcription']['lexical_projection'] = select.lexical_word_projection([])
    helper.write_json(path,value)
    status_path = root/'job-status.json'; status = json.loads(status_path.read_text(encoding='utf8'))
    status['result_sha256'] = helper.digest(path); helper.write_json(status_path,status)
    return source,path,value,helper


def admit(path, source, vocals):
    dependencies = {str(source):file_hash(source),str(vocals):file_hash(vocals)}
    return prep._vocal_entry_input(path,source,source,{'vocals':vocals},sf.info(source),dependencies,
                                   vocal_anchor_policy=POLICY)


def test_real_supervised_consumer_replays_empty_original_decoder_and_raw_first_witness(tmp_path,monkeypatch):
    source,path,value,helper = typed_empty(tmp_path/'producer',monkeypatch)
    vocals = tmp_path/'producer/vocals.wav'
    before = {p:file_hash(p) for p in (source,path,Path(value['reports']['words']['path']))}
    bound = admit(path,source,vocals)
    assert bound['transcription']['words'] == []
    assert bound['earliest_positive_voice_witness']['voice_report_sha256'] == value['reports']['voice']['sha256']
    selected = select._bound_vocal_phrase(bound,vocals,bound['frames'],bound['sample_rate_hz'],.5,vocal_anchor_policy=POLICY)
    assert selected['onset_frame'] == bound['earliest_positive_voice_witness']['interval']['start_frame']
    assert {p:file_hash(p) for p in before} == before


@pytest.mark.parametrize('defect',['report_hash','native_frames','source_hash'])
def test_real_supervised_consumer_refuses_stale_report_native_or_foreign_source(tmp_path,monkeypatch,defect):
    source,path,value,helper = typed_empty(tmp_path/'producer',monkeypatch)
    if defect == 'report_hash':
        word_path = Path(value['reports']['words']['path'])
        word_path.write_bytes(word_path.read_bytes()+b' ')
    else:
        value['frames' if defect=='native_frames' else 'source_sha256'] = value['frames']+1 if defect=='native_frames' else '0'*64
        helper.write_json(path,value)
        status_path = path.parent/'job-status.json'; status = json.loads(status_path.read_text(encoding='utf8'))
        status['result_sha256'] = helper.digest(path); helper.write_json(status_path,status)
    with pytest.raises(ValueError): admit(path,source,tmp_path/'producer/vocals.wav')


def connected(tmp_path,monkeypatch):
    helper = module('v2_preparation_packet_fixture','tests/test_intro_preparation.py')
    source,separation,grid_path,record = helper.packet(tmp_path)
    info=sf.info(source); vocals=next(Path(r['path']) for r in record['stems'] if r['name']=='vocals')
    voice={'start_frame':35900,'end_frame':46000}
    value={'status':'estimated','evidence_kind':'corroborated_vocal_phrase','method':'synthetic controlled producer, not ML',
        'frames':info.frames,'sample_rate_hz':info.samplerate,'time_origin_seconds':0,'vocals_sha256':file_hash(vocals),
        'intervals':[voice],'transcription':{'method':'synthetic original accepted estimate','coverage_start_frame':0,
        'coverage_end_frame':info.frames,'words':[{'start_frame':28000,'end_frame':38200,'score':.1,'text':'uncertain'}]},
        'earliest_positive_voice_witness':{'interval':voice,'sample_rate_hz':info.samplerate,'frames':info.frames,
        'coverage_start_frame':0,'coverage_end_frame':info.frames,'threshold':.51,'comparison':'strictly_greater',
        'short_positive_events_retained':True}}
    evidence_path=tmp_path/'synthetic-evidence.json'; evidence_path.write_text(json.dumps(value),encoding='utf8')
    def controlled(path,s,c,stems,i,dependencies,*,vocal_anchor_policy):
        assert vocal_anchor_policy==POLICY and Path(path)==evidence_path and s==source
        dependencies[str(evidence_path)]=file_hash(evidence_path)
        return deepcopy(value)
    monkeypatch.setattr(prep,'_vocal_entry_input',controlled)
    result=prep.prepare_from_evidence(source,separation,grid_path,tmp_path/'prepared',
        vocal_evidence_path=evidence_path,vocal_anchor_policy=POLICY)
    return source,result


def test_connected_v2_native_pickup_span_render_publication_and_independent_consumer(tmp_path,monkeypatch):
    source,result=connected(tmp_path,monkeypatch)
    assert result['preparation_status']=='prepared_experimental'
    assert result['cue_source_frame']==36000 and result['selection']['cue_selection']['vocal_onset_frame']==35900
    proof=result['acoustic_voice_anchor_preservation_v2']; assert proof['protected_source_span_frames']==[28000,46000]
    assert proof['protected_span_preroll_frames']==8000 and proof['protected_tail_frames']>=8000
    assert 'acoustic_anchor_preservation' not in result
    prep.verify_intro_publication(result,Path(result['audio']['full']).parent,source)
    consumer=module('v2_independent_natural_mapping','development/acoustic-phrase-anchor-natural-regression/runner.py')
    mapping=consumer.anchor_mapping(result)
    assert mapping['protected_source_span_frames']==[28000,46000]
    original,rate=sf.read(source,dtype='float32',always_2d=True)
    rendered,actual=sf.read(result['audio']['full'],dtype='float32',always_2d=True)
    assert actual==rate and np.array_equal(rendered[result['cue_output_frame']:],original[36000:])
    assert result['verification']['inserted_gap_frames']==0 and result['professional_qualified'] is False
    # One retained source frame has no128-frame fade, matching the actual prefix helper.
    tiny={'vocal_anchor_policy':POLICY,'cue_source_frame':1,'cue_output_frame':8000,
        'construction':{'final_bar_start_frame':0},'verification':{'inserted_gap_frames':0},
        'junction':{'source_pickup_head_fade_frames':0,'trimmed_preroll_frames':0},
        'selection':{'cue_source_frame':1,'cue_selection':{'source_frame':1,'vocal_onset_frame':1,
            'protected_span_preroll_frames':0,'vocal_activity':{'schema':'acoustic-voice-anchor-v2',
            'evidence_kind':'acoustic_voice_anchor_v2','vocal_anchor_policy':POLICY,
            'lexical_prerequisite_applied':False,'protected_source_span_frames':[1,3],'onset_frame':1}}},
        'acoustic_voice_anchor_preservation_v2':{'schema':'acoustic-voice-span-preservation-v2','policy':POLICY,
            'protected_source_span_frames':[1,3],'protected_output_span_frames':[8000,8002],
            'acoustic_onset_source_frame':1,'bar_cue_source_frame':1,'protected_span_preroll_frames':0,
            'source_preroll_start_frame':0,'protected_tail_frames':0,'protected_span_trimmed_or_shifted':False,
            'first_phonation_or_lead_vocal_qualified':False}}
    assert consumer.anchor_mapping(tiny)['source_pickup_head_fade_frames']==0
    tiny['junction']['source_pickup_head_fade_frames']=1
    with pytest.raises(ValueError):consumer.anchor_mapping(tiny)


@pytest.mark.parametrize('defect',['output_span','protection','relabel_v1','schema'])
def test_v2_publication_and_independent_consumer_refuse_span_drift(tmp_path,monkeypatch,defect):
    source,result=connected(tmp_path,monkeypatch)
    if defect=='output_span':result['acoustic_voice_anchor_preservation_v2']['protected_output_span_frames'][0]+=1
    if defect=='protection':result['acoustic_voice_anchor_preservation_v2']['protected_tail_frames']=0
    if defect=='relabel_v1':result['vocal_anchor_policy']='acoustic_phrase_start_v1'
    if defect=='schema':result['selection']['cue_selection']['vocal_activity']['schema']='wrong'
    with pytest.raises(ValueError):prep.verify_intro_publication(result,Path(result['audio']['full']).parent,source)
    consumer=module('v2_adverse_natural_mapping','development/acoustic-phrase-anchor-natural-regression/runner.py')
    with pytest.raises((ValueError,KeyError)):consumer.anchor_mapping(result)

@pytest.mark.parametrize('duration',[1199,1200])
def test_first_positive_150ms_native_boundary_is_not_relaxed(tmp_path,duration):
    stems,grid,value=evidence(tmp_path)
    value['intervals'][0]['end_frame']=3500+duration
    value['earliest_positive_voice_witness']['interval']=deepcopy(value['intervals'][0])
    if duration==1199:
        with pytest.raises(ValueError):
            select._bound_vocal_phrase(value,stems['vocals'],value['frames'],8000,.5,vocal_anchor_policy=POLICY)
    else:
        result=select._bound_vocal_phrase(value,stems['vocals'],value['frames'],8000,.5,vocal_anchor_policy=POLICY)
        assert result['onset_frame']==3500
