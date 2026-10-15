"""Prospective synthetic source/report controls; functional execution is Ubi only."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf
from djai import intro_preparation as P, intro_selection as S, intro_worker as W
from djai.cache import file_hash, atomic_json
from djai.lyrics_worker import inspect_decoded_segments

ROOT = Path(__file__).resolve().parents[2]
POLICY = 'first_sustained_context_v1'
RATE = 8000


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT/path)
    owner = importlib.util.module_from_spec(spec); spec.loader.exec_module(owner)
    return owner


def older():
    return module('existing_sustained_controls', 'development/first-sustained-phrase/test_first_sustained_phrase.py')


def scene():
    O = older()
    ctx = O.context(O.intervals((.5, 1), (8.5, 12.5)), frames=40*RATE, end=40*RATE)
    grid = {'source_sha256':ctx['source_sha256'], 'status':'estimated', 'sample_rate_hz':RATE,
            'time_origin_seconds':0, 'beats_per_bar':4, 'beat_frames':list(range(4000, 320001, 4000)),
            'downbeat_indices':list(range(0, 80, 4))}
    raw = O.transcript([O.word(.6, .8, 'short lyric'), O.word(8.2, 9, 'entry')], 40*RATE)
    window = S.phrase_context_window(ctx['grouping'], RATE, 40*RATE, 40*16000)
    phrase = {'schema':'validated-phrase-context-v1', 'status':'complete', 'source_sha256':ctx['source_sha256'],
              'canonical_frames_16k':40*16000, 'window':window, 'words':[O.word(8.2, 9, 'entry')]}
    return ctx, raw, phrase, grid


@pytest.mark.parametrize('rate,seconds,onset', [(8000, 40, 8.5), (44100, 40, 8.5), (48000, 18, 2)])
def test_fixed_context_native_clock_and_source_end_clip(rate, seconds, onset):
    events = [{'start_frame':round(onset*rate), 'end_frame':round((onset+4)*rate)}]
    grouping = S.sustained_phrase_groups(events, rate, seconds*rate, seconds*rate)
    w = S.phrase_context_window(grouping, rate, seconds*rate, seconds*16000)
    assert w['start_sample_16k'] == max(0, round((onset-5)*16000))
    assert w['end_sample_16k'] == min(seconds*16000, w['start_sample_16k']+480000)
    assert w['native_start_frame'] == round(w['start_sample_16k']/16000*rate)
    assert w['selected_group_start_frame'] == round(onset*rate)


def test_original_later_unmatched_words_survive_as_diagnostics_not_cut_veto():
    ctx, text, phrase, grid = scene(); O = older()
    text['words'].extend([O.word(20, 20.3, 'high certainty later'), O.word(35, 35.2, 'later discordance')])
    text['words'][-1]['score'] = .999
    result = S.context_phrase_record(ctx, text, phrase, grid, 'preserve_bounded_pickup')
    assert result['original_transcription'] == text
    assert result['protected_source_span_frames'] == [round(8.2*RATE), round(12.5*RATE)]
    later = [row for row in result['lexical_group_associations'] if row['report_role']=='global_diagnostic'][-2:]
    assert all(not row['raw_event_indices'] and row['diagnostic_outside_active_cut'] for row in later)
    assert result['lexical_group_associations'][0]['retained_omitted_prefix_evidence']
    assert result['earlier_voice_classified_as_effects'] is False


@pytest.mark.parametrize('role', ['global', 'context'])
def test_unmatched_word_at_cut_refuses_regardless_score(role):
    ctx, text, phrase, grid = scene(); O = older()
    words = text['words'] if role=='global' else phrase['words']
    words.insert(1 if role=='global' else 0, O.word(7, 7.3, 'unresolved cut'))
    with pytest.raises(ValueError, match='active cut'):
        S.context_phrase_record(ctx, text, phrase, grid, 'preserve_bounded_pickup')


@pytest.mark.parametrize('defect', ['empty', 'left_truncated', 'window_offset', 'forged_group', 'source'])
def test_context_cannot_invent_coverage_or_group(defect):
    ctx, text, phrase, grid = scene(); O = older()
    if defect=='empty': phrase['words']=[]
    if defect=='left_truncated': phrase['words'].insert(0, O.word(3.5, 3.8))
    if defect=='window_offset': phrase['window']['start_sample_16k']+=1
    if defect=='forged_group': ctx['grouping']['selected_group_index']=0
    if defect=='source': phrase['source_sha256']='d'*64
    with pytest.raises(ValueError): S.context_phrase_record(ctx, text, phrase, grid, 'preserve_bounded_pickup')


def test_word_crossing_acoustic_entry_protects_entire_pickup_without_moving_group():
    ctx, text, phrase, grid = scene()
    value = S.context_phrase_record(ctx, text, phrase, grid, 'preserve_bounded_pickup')
    assert value['onset_frame']==round(8.5*RATE)
    assert value['protected_source_span_frames'][0]==round(8.2*RATE)
    assert value['cut_geometry']['active_cut_source_span_frames']==[round(6.5*RATE), round(8.5*RATE)]
    assert value['lead_phrase_established'] is False and value['first_phonation_qualified'] is False


def test_prior_policy_still_refuses_same_unmatched_global_row():
    ctx, text, phrase, grid = scene(); text['words'].append(older().word(20, 20.2))
    with pytest.raises(ValueError, match='outside all raw voice'):
        S.sustained_phrase_record(ctx, text)
    assert S.context_phrase_record(ctx,text,phrase,grid,'preserve_bounded_pickup')['global_ASR_erased'] is False


def packet(base, monkeypatch):
    """Real validators/PCM with transparently synthetic model and supervisor."""
    O = older(); source, path, value, H = O.actual_typed_packet(base, monkeypatch)
    wp = Path(value['reports']['words']['path']); words=json.loads(wp.read_bytes())
    words['backend']='turbo-int8'; atomic_json(wp, words)
    monkeypatch.setattr(W, 'installed_vocal_entry_models', lambda:(value['models']['voice'],value['models']['words'],None,None,'turbo-int8'))
    value['reports']['words']['sha256']=file_hash(wp); value['evidence_exports_sha256'][str(wp)]=file_hash(wp)
    _,ctx=P._vocal_report_projection(value,path.parent,source,include_sustained_context=True)
    win=S.phrase_context_window(ctx['grouping'],RATE,value['frames'],words['canonical']['frames'])
    local_start=7.5-win['start_seconds']; local_end=10.5-win['start_seconds']
    raw=[{'start':local_start,'end':local_end,'text':'main phrase','avg_logprob':-.2,'no_speech_prob':.1,
          'words':[{'start':local_start,'end':local_start+1.25,'word':'main','probability':.8},
                   {'start':9-win['start_seconds'],'end':local_end,'word':'phrase','probability':.8}]}]
    accepted,_=inspect_decoded_segments(raw,win['start_seconds'],win['end_seconds']-win['start_seconds'])
    gp=source.parent/'grid.json';cp=path.parent/'phrase-context-words.json'
    value['dependencies_sha256'][str(gp)]=file_hash(gp)
    report={'schema':'phrase-context-word-timing-v1','word_context_policy':POLICY,'status':'complete',
        'source_sha256':value['source_sha256'],'source_timeline':ctx['native_source_timeline'],'time_origin_seconds':0,
        'canonical':words['canonical'],'backend':'turbo-int8','model':value['models']['words'],
        'decoder_parameters':{'language':None,'task':'transcribe','word_timestamps':True,'temperature':0,
            'beam_size':3,'condition_on_previous_text':False,'vad_filter':False},
        'grid_reference':{'path':str(gp),'sha256':file_hash(gp)},'window':win,'decoded_segments':raw,
        'segments':accepted,'detected_language':{'code':'ar'},'global_opening_report_replaced':False,'additional_context_calls':1}
    atomic_json(cp,report)
    value.update(word_context_policy=POLICY)
    value['reports']['phrase_context']={'path':str(cp),'sha256':file_hash(cp)}
    value['evidence_exports_sha256'][str(cp)]=file_hash(cp)
    request_path=path.parent/'job.json';request=json.loads(request_path.read_bytes())
    request.update(word_context_policy=POLICY,grid_sha256=file_hash(gp));atomic_json(request_path,request)
    value['supervision']['request_sha256']=file_hash(request_path)
    atomic_json(path,value);status_path=path.parent/'job-status.json';status=json.loads(status_path.read_bytes())
    status.update(result_sha256=file_hash(path),request_sha256=file_hash(request_path));atomic_json(status_path,status)
    return source,path,value,H


def connected(tmp_path,monkeypatch):
    source,path,value,H=packet(tmp_path/'producer',monkeypatch)
    result=P.prepare_from_evidence(source,source.parent/'separation.json',source.parent/'grid.json',tmp_path/'prepared',
        cue_policy='first_sustained_phrase',vocal_anchor_policy=POLICY,vocal_evidence_path=path,headroom_policy='final_peak_minus3_v1')
    assert result['preparation_status']=='prepared_experimental',result
    return source,result


def test_connected_original_admission_render_publication_independent_raw_replay(tmp_path,monkeypatch):
    source,result=connected(tmp_path,monkeypatch)
    consumer=module('independent_context_consumer','development/acoustic-phrase-anchor-natural-regression/runner.py')
    P.verify_intro_publication(result,Path(result['audio']['full']).parent,source)
    mapping=consumer.anchor_mapping(result)
    assert mapping['status']=='passed_context_phrase_mapping_v1'
    assert mapping['protected_source_span_frames'][0]==60000
    original,rate=sf.read(source,dtype='float32',always_2d=True)
    saved,saved_rate=sf.read(result['audio']['full'],dtype='float32',always_2d=True)
    assert saved_rate==rate and np.array_equal(saved[result['cue_output_frame']:],
        (original[result['cue_source_frame']:].astype(np.float64)*result['verification']['body_gain_linear']).astype(np.float32))


@pytest.mark.parametrize('defect',['offset','source','group','accepted_raw_conflict','body_identity','relabel'])
def test_connected_publication_and_independent_consumer_refuse_tampering(tmp_path,monkeypatch,defect):
    source,result=connected(tmp_path,monkeypatch)
    activity=result['selection']['cue_selection']['vocal_activity']; phrase=activity['phrase_context']
    cp=Path(phrase['report_path']);report=json.loads(cp.read_bytes())
    if defect=='offset': report['window']['native_start_frame']+=1
    if defect=='source': report['source_sha256']='f'*64
    if defect=='group':activity['voice_grouping']['selected_group_index']=0
    if defect=='accepted_raw_conflict':
        report['segments'][0]['words'][0]['text']='invented accepted text'
        phrase['words'][0]['text']='invented accepted text'
    if defect in ('offset','source','accepted_raw_conflict'):
        atomic_json(cp,report);phrase['report_sha256']=file_hash(cp);result['dependencies_sha256'][str(cp)]=file_hash(cp)
    if defect=='body_identity':result['verification']['body_uniform_gain_equivalence']=False
    if defect=='relabel':result['vocal_anchor_policy']='first_sustained_phrase_v1'
    consumer=module('independent_context_adverse','development/acoustic-phrase-anchor-natural-regression/runner.py')
    with pytest.raises((ValueError,KeyError)):P.verify_intro_publication(result,Path(result['audio']['full']).parent,source)
    with pytest.raises((ValueError,KeyError)):consumer.context_phrase_mapping(result)


def test_actual_supervisor_request_must_opt_in_not_only_supplied_result(tmp_path,monkeypatch):
    source,path,value,H=packet(tmp_path/'producer',monkeypatch)
    request_path=path.parent/'job.json';request=json.loads(request_path.read_bytes());request.pop('word_context_policy')
    atomic_json(request_path,request);value['supervision']['request_sha256']=file_hash(request_path);atomic_json(path,value)
    sp=path.parent/'job-status.json';status=json.loads(sp.read_bytes())
    status.update(request_sha256=file_hash(request_path),result_sha256=file_hash(path));atomic_json(sp,status)
    with pytest.raises(ValueError,match='explicit original supervised request'):older().admit(source,path,POLICY)


@pytest.mark.parametrize('defect',['extra_calls','language_hint','replaced_global','accepted_raw_conflict'])
def test_real_report_admission_rejects_false_context_provenance(tmp_path,monkeypatch,defect):
    source,path,value,H=packet(tmp_path/'producer',monkeypatch)
    cp=Path(value['reports']['phrase_context']['path']);report=json.loads(cp.read_bytes())
    if defect=='extra_calls':report['additional_context_calls']=2
    if defect=='language_hint':report['decoder_parameters']['language']='en'
    if defect=='replaced_global':report['global_opening_report_replaced']=True
    if defect=='accepted_raw_conflict':report['segments'][0]['words'][0]['text']='invented accepted'
    atomic_json(cp,report);value['reports']['phrase_context']['sha256']=file_hash(cp)
    value['evidence_exports_sha256'][str(cp)]=file_hash(cp);atomic_json(path,value)
    sp=path.parent/'job-status.json';status=json.loads(sp.read_bytes());status['result_sha256']=file_hash(path);atomic_json(sp,status)
    with pytest.raises(ValueError):older().admit(source,path,POLICY)


def test_worker_context_helper_uses_one_original_window_same_loaded_model_settings(tmp_path):
    ctx,_,_,_=scene();audio=np.linspace(-.1,.1,40*16000,dtype=np.float32);path=tmp_path/'original-16k.wav'
    sf.write(path,audio,16000,subtype='FLOAT');calls=[]
    class Model:
        def transcribe(self,actual,**settings):
            calls.append((actual.copy(),settings));return [],{'language':'en','language_probability':.8}
    report=W._phrase_context_report(Model(),path,{'path':str(path),'sha256':file_hash(path),'frames':len(audio),
        'sample_rate_hz':16000,'channels':1},{'source_timeline':{'explicit':'synthetic'}},ctx['grouping'],
        SimpleNamespace(samplerate=RATE,frames=40*RATE),{'name':'controlled'},'turbo-int8',
        {'source_sha256':'a'*64,'grid_path':str(path),'grid_sha256':file_hash(path)})
    assert len(calls)==1 and report['additional_context_calls']==1
    start,end=report['window']['start_sample_16k'],report['window']['end_sample_16k']
    assert np.array_equal(calls[0][0],audio[start:end])
    assert calls[0][1]==report['decoder_parameters'] and calls[0][1]['language'] is None
    assert report['global_opening_report_replaced'] is False


def test_unsupported_group_retains_report_without_spending_context_decode(tmp_path):
    class Model:
        def transcribe(self,*args,**kwargs):raise AssertionError('No qualifying group must not call decoder')
    path=tmp_path/'owned-grid.json';path.write_text('{}',encoding='utf8')
    report=W._phrase_context_report(Model(),None,{}, {'source_timeline':{}},
        {'status':'unsupported','reason':'no qualifying raw voice'},None,{},'turbo-int8',
        {'source_sha256':'a'*64,'grid_path':str(path),'grid_sha256':file_hash(path)})
    assert report['status']=='unsupported' and report['additional_context_calls']==0
    assert report['global_opening_report_replaced'] is False


def test_CLI_explicit_context_forwarding_and_old_default(tmp_path,monkeypatch):
    from djai import cli
    calls=[]
    def boundary(*args,**kwargs):calls.append(kwargs);return {'preparation_status':'unsupported'}
    monkeypatch.setattr(P,'prepare_intro',boundary)
    assert cli.main(['prepare-intro',str(tmp_path/'source.wav'),'--cue-policy','first_sustained_phrase','--vocal-anchor-policy',POLICY])==2
    assert calls[-1]['vocal_anchor_policy']==POLICY
    assert cli.main(['prepare-intro',str(tmp_path/'source.wav')])==2
    assert calls[-1]['cue_policy']=='first_vocal' and 'vocal_anchor_policy' not in calls[-1]
