"""Prospective controls: synthetic reports/supervision, genuine admission/render; Ubi only."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from djai import intro_preparation as prep, intro_selection as selection, intro_worker
from djai.cache import file_hash

ROOT=Path(__file__).resolve().parents[2]
POLICY='first_sustained_phrase_v1'
RATE=8000


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value)
    return value


def intervals(*pairs):
    return [{'start_frame':round(a*RATE),'end_frame':round(b*RATE)} for a,b in pairs]


def context(events, *, frames=20*RATE, end=20*RATE):
    return {'schema':'validated-raw-voice-context-v1','source_sha256':'a'*64,
        'voice_report_path':'/explicit/software/fixture/voice.json','voice_report_sha256':'b'*64,
        'words_report_path':'/explicit/software/fixture/words.json','words_report_sha256':'c'*64,
        'model':{'name':'software-fixture'},'word_model':{'name':'software-fixture'},
        'sample_rate_hz':RATE,'frames':frames,'coverage_start_frame':0,'coverage_end_frame':end,
        'time_origin_seconds':0,'threshold':.51,'comparison':'strictly_greater',
        'short_positive_events_retained':True,'all_positive_intervals':events,
        'grouping':selection.sustained_phrase_groups(events,RATE,frames,end)}


def transcript(words,end=20*RATE):
    return {'method':'explicit synthetic original word rows','coverage_start_frame':0,
            'coverage_end_frame':end,'words':words}


def word(a,b,text='actual original word'):
    return {'start_frame':round(a*RATE),'end_frame':round(b*RATE),'score':.2,'text':text}


@pytest.mark.parametrize('seconds,accepted',[(2.999875,False),(3.,True),(3.5,True)])
def test_three_seconds_are_voiced_frames_not_wall_clock(seconds,accepted):
    events=intervals((1.,1.+seconds))
    if not accepted:
        with pytest.raises(ValueError,match='three voiced'):context(events)
    else:
        result=context(events)['grouping']
        assert result['selected_onset_frame']==RATE
        assert result['groups'][0]['qualification_context_end_frame']==4*RATE


@pytest.mark.parametrize('gap,accepted',[(1.,True),(1.000125,False)])
def test_split_words_join_only_within_frozen_one_second_rests(gap,accepted):
    events=intervals((1,2),(2+gap,3+gap),(3+2*gap,4+2*gap))
    if accepted:
        group=context(events)['grouping']['groups'][0]
        assert group['voiced_frames']==3*RATE and group['event_indices']==[0,1,2]
    else:
        with pytest.raises(ValueError,match='three voiced'):context(events)


@pytest.mark.parametrize('gap,accepted',[(4.999875,False),(5.,True)])
def test_prefix_isolation_boundary_is_predeclared_not_song_timing(gap,accepted):
    events=intervals((0,.5),(.5+gap,3.5+gap))
    if accepted:
        group=context(events)['grouping']
        assert group['omitted_prefix_group_indices']==[0] and group['isolation_gap_frames']==5*RATE
        assert group['groups'][0]['classification']=='unknown_voice'
    else:
        with pytest.raises(ValueError,match='five-second'):context(events)


def test_sparse_chained_positives_do_not_accumulate_across_whole_opening():
    events=intervals(*[(i*.9,i*.9+.2) for i in range(18)])
    with pytest.raises(ValueError,match='three voiced'):context(events)


@pytest.mark.parametrize('late_frame',[False,True])
def test_three_seconds_must_cross_within_exact_eight_second_prefix(late_frame):
    events=intervals((0,.4),(1.3,1.7),(2.6,3),(3.9,4.3),(5.2,5.6),(6.5,6.9),(7.4,8))
    if late_frame:
        events[0]['end_frame']-=1;events[-1]['end_frame']+=1
        with pytest.raises(ValueError,match='three voiced'):context(events)
    else:assert context(events)['grouping']['groups'][0]['qualification_context_end_frame']==8*RATE


def test_earliest_qualifying_group_cannot_be_replaced_by_a_later_longer_one():
    group=context(intervals((1,4),(10,15)))['grouping']
    assert group['selected_group_index']==0 and group['omitted_prefix_group_indices']==[]


def test_truncated_group_and_invalid_raw_native_events_refuse():
    with pytest.raises(ValueError,match='truncated'):context(intervals((6,10)),end=10*RATE)
    for events in (intervals((1,4),(3,5)),[{'start_frame':False,'end_frame':32000}],
                   [{'start_frame':1,'end_frame':2,'label':'FX'}],intervals((1,1))):
        with pytest.raises(ValueError):selection.sustained_phrase_groups(events,RATE,20*RATE,20*RATE)


def test_short_true_lyric_remains_audited_unknown_not_definitively_effect():
    events=intervals((.5,1),(6,9.5));raw=[word(.6,.9,'genuine short lyric'),word(5.7,6.5,'pickup')]
    result=selection.sustained_phrase_record(context(events),transcript(raw))
    assert result['original_transcription']['words']==raw
    assert result['lexical_group_associations'][0]['retained_omitted_prefix_evidence'] is True
    assert result['protected_source_span_frames'][0]==round(5.7*RATE)
    assert result['onset_frame']==6*RATE and result['earlier_voice_classified_as_effects'] is False
    assert result['lead_phrase_established'] is False and result['first_phonation_qualified'] is False


@pytest.mark.parametrize('defect',['membership','threshold','coverage','unmatched_earlier_word','boolean_group_index'])
def test_forged_context_or_unexplained_lexical_evidence_refuses(defect):
    ctx=context(intervals((.5,1),(6,10)));text=transcript([word(.6,.9),word(5.8,6.5)])
    if defect=='membership':ctx['grouping']['omitted_prefix_group_indices']=[]
    if defect=='threshold':ctx['threshold']=.5
    if defect=='coverage':text['coverage_end_frame']-=1
    if defect=='unmatched_earlier_word':text['words'].insert(0,word(.1,.2,'unexplained'))
    if defect=='boolean_group_index':ctx['grouping']['selected_group_index']=True
    with pytest.raises(ValueError):selection.sustained_phrase_record(ctx,text)


def actual_typed_packet(base,monkeypatch):
    """Real typed report validator, transparent synthetic supervisor/model boundary."""
    helper=module('sustained_original_supervisor_fixture','development/vocal-path-rebinding-red/test_vocal_path_rebinding.py')
    source,path,value=helper.construct(base,monkeypatch)
    voice_path=Path(value['reports']['voice']['path']);words_path=Path(value['reports']['words']['path'])
    voice=json.loads(voice_path.read_bytes());words=json.loads(words_path.read_bytes())
    scores=[.1]*voice['frame_count']
    for i in [*range(35,70),*range(594,900)]:scores[i]=.9
    voice['author_smoothed_scores']=scores
    raw=[{'start':.55,'end':.8,'text':'short genuine lyric','avg_logprob':-.2,'no_speech_prob':.1,
          'words':[{'start':.55,'end':.8,'word':'prefix','probability':.8}]},
         {'start':7.5,'end':10.5,'text':'main phrase','avg_logprob':-.2,'no_speech_prob':.1,
          'words':[{'start':7.5,'end':8.75,'word':'main','probability':.8},
                   {'start':9.,'end':10.5,'word':'phrase','probability':.8}]}]
    from djai.lyrics_worker import inspect_decoded_segments
    accepted,_=inspect_decoded_segments(raw,0,30)
    words['windows'][0].update(decoded_segments=raw,segments=accepted)
    projected=[]
    for segment in accepted:
        for row in segment['words']:
            projected.append({'start_frame':round(row['start_seconds']*RATE),'end_frame':round(row['end_seconds']*RATE),
                'text':row['text'],'score':row['score'],'language':'ar','segment_text':segment['text']})
    helper.write_json(voice_path,voice);helper.write_json(words_path,words)
    for name,p in (('voice',voice_path),('words',words_path)):
        value['reports'][name]['sha256']=helper.digest(p);value['evidence_exports_sha256'][str(p)]=helper.digest(p)
    value['intervals']=intro_worker.voice_intervals(voice,RATE,value['frames'],value['frames'])
    value['transcription']['words']=projected
    value['transcription']['lexical_projection']=selection.lexical_word_projection(projected)
    value['raw_voice_context']={'forged':'caller groups must never be authority'}
    helper.write_json(path,value)
    status_path=path.parent/'job-status.json';status=json.loads(status_path.read_bytes())
    status['result_sha256']=helper.digest(path);helper.write_json(status_path,status)
    return source,path,value,helper


def admit(source,path,policy=POLICY):
    vocals=source.parent/'vocals.wav';dependencies={str(source):file_hash(source),str(vocals):file_hash(vocals)}
    bound=prep._vocal_entry_input(path,source,source,{'vocals':vocals},sf.info(source),dependencies,vocal_anchor_policy=policy)
    return bound,dependencies


def test_real_admission_recomputes_groups_and_retains_original_ASR(tmp_path,monkeypatch):
    source,path,value,helper=actual_typed_packet(tmp_path/'producer',monkeypatch)
    before={str(p):file_hash(p) for p in (source,path,Path(value['reports']['words']['path']))}
    bound,deps=admit(source,path)
    assert bound['raw_voice_context']['grouping']['selected_group_index']==1
    assert bound['transcription']==value['transcription'] and len(bound['transcription']['words'])==3
    assert {p:file_hash(Path(p)) for p in before}==before
    for policy in ('corroborated_word_timestamp','acoustic_phrase_start_v1','acoustic_phrase_start_v2'):
        old_bound,_=admit(source,path,policy)
        result=selection.select_intro({'drums':source.parent/'drums.wav','bass':source.parent/'bass.wav',
            'other':source.parent/'other.wav','vocals':source.parent/'vocals.wav'},
            json.loads((source.parent/'grid.json').read_bytes()),cue_policy='first_vocal',vocal_evidence=old_bound,vocal_anchor_policy=policy)
        if policy=='acoustic_phrase_start_v2':
            assert result['status']=='selected' and result['cue_selection']['vocal_onset_frame']==4000
        else:assert result['status']=='unsupported'


def test_valid_reports_without_qualifying_context_produce_policy_refusal_not_new_inference(tmp_path,monkeypatch):
    source,path,value,helper=actual_typed_packet(tmp_path/'producer',monkeypatch)
    voice_path=Path(value['reports']['voice']['path']);voice=json.loads(voice_path.read_bytes())
    voice['author_smoothed_scores']=[.1]*voice['frame_count'];helper.write_json(voice_path,voice)
    value['reports']['voice']['sha256']=helper.digest(voice_path)
    value['evidence_exports_sha256'][str(voice_path)]=helper.digest(voice_path);value['intervals']=[]
    helper.write_json(path,value);status_path=path.parent/'job-status.json';status=json.loads(status_path.read_bytes())
    status['result_sha256']=helper.digest(path);helper.write_json(status_path,status)
    bound,_=admit(source,path)
    assert bound['raw_voice_context']['grouping']['status']=='unsupported'
    result=selection.select_intro({n:source.parent/(n+'.wav') for n in ('drums','bass','other','vocals')},
        json.loads((source.parent/'grid.json').read_bytes()),cue_policy='first_sustained_phrase',
        vocal_anchor_policy=POLICY,vocal_evidence=bound)
    assert result['status']=='unsupported' and 'raw voice events' in result['reason']


def connected(tmp_path,monkeypatch):
    source,path,value,helper=actual_typed_packet(tmp_path/'producer',monkeypatch)
    result=prep.prepare_from_evidence(source,source.parent/'separation.json',source.parent/'grid.json',tmp_path/'prepared',
        cue_policy='first_sustained_phrase',vocal_anchor_policy=POLICY,vocal_evidence_path=path,
        headroom_policy='final_peak_minus3_v1')
    assert result['preparation_status']=='prepared_experimental',result
    return source,result


def test_real_admission_selection_render_publication_and_independent_consumer(tmp_path,monkeypatch):
    source,result=connected(tmp_path,monkeypatch)
    activity=result['selection']['cue_selection']['vocal_activity'];proof=result['sustained_phrase_preservation_v1']
    assert activity['voice_grouping']['selected_group_index']==1
    assert proof['protected_source_span_frames'][0]==60000
    assert result['cue_source_frame']==68000 and proof['protected_span_preroll_frames']==8000
    assert proof['protected_tail_frames']>=8000 and result['verification']['inserted_gap_frames']==0
    prep.verify_intro_publication(result,Path(result['audio']['full']).parent,source)
    consumer=module('sustained_independent_consumer','development/acoustic-phrase-anchor-natural-regression/runner.py')
    mapped=consumer.anchor_mapping(result)
    assert mapped['omitted_prefix_group_indices']==[0] and mapped['protected_source_span_frames'][0]==60000
    assert result['professional_qualified'] is False and proof['first_phonation_or_lead_vocal_qualified'] is False
    original,rate=sf.read(source,dtype='float32',always_2d=True)
    rendered,actual=sf.read(result['audio']['full'],dtype='float32',always_2d=True)
    gain=result['verification']['body_gain_linear']
    assert actual==rate and np.array_equal(rendered[result['cue_output_frame']:],
        (original[68000:].astype(np.float64)*gain).astype(np.float32))


@pytest.mark.parametrize('defect',['groups','output_span','ASR_text','prefix_effect_label','relabel_v2','raw_report'])
def test_publication_and_independent_consumer_refuse_forgery(tmp_path,monkeypatch,defect):
    source,result=connected(tmp_path,monkeypatch);original=deepcopy(result)
    activity=result['selection']['cue_selection']['vocal_activity']
    if defect=='groups':activity['voice_grouping']['omitted_prefix_group_indices']=[]
    if defect=='output_span':result['sustained_phrase_preservation_v1']['protected_output_span_frames'][0]+=1
    if defect=='ASR_text':activity['original_transcription']['words'][0]['text']='erased prefix'
    if defect=='prefix_effect_label':activity['earlier_voice_classified_as_effects']=True
    if defect=='relabel_v2':result['vocal_anchor_policy']='acoustic_phrase_start_v2'
    if defect=='raw_report':
        path=Path(activity['raw_voice_context']['voice_report_path']);value=json.loads(path.read_bytes())
        value['author_smoothed_scores'][40]=.1;path.write_text(json.dumps(value),encoding='utf8')
    consumer=module('sustained_adverse_consumer','development/acoustic-phrase-anchor-natural-regression/runner.py')
    with pytest.raises((ValueError,KeyError,OSError)):prep.verify_intro_publication(result,Path(result['audio']['full']).parent,source)
    with pytest.raises((ValueError,KeyError,OSError)):consumer.anchor_mapping(result)
    if defect=='ASR_text':
        # A second coordinated scene defeated the predecessor consumer: saved
        # accepted rows, activity text and hashes agree, but raw decoder is intact.
        coordinated=original;activity=coordinated['selection']['cue_selection']['vocal_activity']
        ctx=activity['raw_voice_context'];path=Path(ctx['words_report_path'])
        words=json.loads(path.read_bytes());raw=deepcopy(words['windows'][0]['decoded_segments'])
        words['windows'][0]['segments'][0]['words'][0]['text']='invented accepted text'
        path.write_text(json.dumps(words),encoding='utf8')
        ctx['words_report_sha256']=file_hash(path);coordinated['dependencies_sha256'][str(path)]=file_hash(path)
        activity['original_transcription']['words'][0]['text']='invented accepted text'
        assert json.loads(path.read_bytes())['windows'][0]['decoded_segments']==raw
        with pytest.raises(ValueError,match='ASR accepted words|raw decoder'):
            prep.verify_intro_publication(coordinated,Path(coordinated['audio']['full']).parent,source)
        with pytest.raises(ValueError,match='raw decoder'):
            consumer.anchor_mapping(coordinated)


def test_CLI_forwards_both_explicit_policies_and_legacy_defaults_remain(tmp_path,monkeypatch):
    from djai import cli
    observed=[]
    def controlled(*args,**kwargs):
        observed.append(kwargs);return {'preparation_status':'unsupported','status':'controlled boundary'}
    monkeypatch.setattr(prep,'prepare_intro',controlled)
    assert cli.main(['prepare-intro',str(tmp_path/'source.wav'),'--cue-policy','first_sustained_phrase',
        '--vocal-anchor-policy',POLICY])==2
    assert observed[-1]['cue_policy']=='first_sustained_phrase' and observed[-1]['vocal_anchor_policy']==POLICY
    assert cli.main(['prepare-intro',str(tmp_path/'source.wav')])==2
    assert observed[-1]['cue_policy']=='first_vocal' and 'vocal_anchor_policy' not in observed[-1]
