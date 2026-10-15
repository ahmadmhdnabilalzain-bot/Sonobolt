"""Prospective metadata/observer-boundary controls; no models, API or DSP."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

spec=importlib.util.spec_from_file_location('first_sustained_context_natural_driver',Path(__file__).with_name('runner.py'))
R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)


def catalog():
    return {'fixed_denominator':6,'references':[{'case_id':c,'audio':{'sha256':str(i)*64},
        'license_family':'BY-SA','license_version':None,'known_embedded_rights_conflict':None}
        for i,c in enumerate(('case01','case02','case03'),1)]}


@pytest.mark.parametrize('defect',['none','missing','duplicate','rights'])
def test_fixed_two_cases_cannot_substitute_or_expand(defect):
    value=catalog()
    if defect=='missing':value['references'][0]['case_id']='case05'
    if defect=='duplicate':value['references'][1]['audio']['sha256']=value['references'][0]['audio']['sha256']
    if defect=='rights':value['references'][0]['known_embedded_rights_conflict']='contradiction'
    if defect=='none':assert [r['case_id'] for r in R.selected_rows(value)]==['case01','case02']
    else:
        with pytest.raises(ValueError,match='Fixed case01'):R.selected_rows(value)


def test_parent_is_explicitly_unbound_and_cannot_inherit83b_or_software_receipts(monkeypatch):
    bound_source=deepcopy(R.pin());bound_source['parent']='2'*40
    bound_source['software_prerequisite']={'status':'ACTUAL_411_PASS','head':'2'*40,'run_id':123,'attempt':1,
        'required_run_id':123,
        'artifact_id':456,'artifact_bytes':1234,'artifact_sha256':'a'*64,
        'expected_cases':{'context':28,'sustained':28,'v2':16,'legacy':339,'total':411}}
    monkeypatch.setattr(R,'pin',lambda:deepcopy(bound_source))
    value=deepcopy(R.pin());value['parent']='UNBOUND_PARENT'
    with pytest.raises(ValueError,match='UNBOUND_PARENT'):R.validate_parent_binding(value,'1'*40,'2'*40)
    value['parent']='2'*40
    value['software_prerequisite']['status']='UNBOUND_ACTUAL_411'
    with pytest.raises(ValueError,match='UNBOUND_SOFTWARE'):R.validate_parent_binding(value,'1'*40,'2'*40)
    value['software_prerequisite']=deepcopy(bound_source['software_prerequisite'])
    monkeypatch.setenv('GITHUB_SHA','1'*40);monkeypatch.setenv('APPROVED_SOURCE_SHA','1'*40)
    assert R.validate_parent_binding(value,'1'*40,'2'*40)==value['software_prerequisite']
    value['software_prerequisite']['head']='3'*40
    with pytest.raises(ValueError,match='binding'):R.validate_parent_binding(value,'1'*40,'2'*40)


def test_one_real_observer_call_retains_unsupported_and_never_retries(tmp_path):
    case=tmp_path/'case01';case.mkdir();source=case/'source.mp3';source.write_bytes(b'explicit nonaudio observer fixture')
    calls=[];raw={'author_smoothed_scores':[.1,.9],'fixture':'not actual inference'}
    result={'preparation_status':'unsupported','selection':{'reason':'Lexical evidence outside all raw voice events'}}
    def observed(command,owner,environment):
        calls.append(command)
        R.atomic(owner/'output/analysis/independent-voice/voice-activity.json',raw)
        R.atomic(owner/'output/analysis/word-timing.json',{'words':['original retained estimate']})
        return result,{'exit_code':2,'timed_out':False,'cleanup_survivors':[]}
    state={'cli_invocations':0};C=SimpleNamespace(run_cli=observed)
    assert R.invoke_once(C,'case01',source,case,{},state)==result
    assert state['status']=='refused' and state['rendered'] is False and state['cli_invocations']==1
    assert len(calls)==1 and calls[0].count('prepare-intro')==1 and '--language' not in calls[0]
    assert calls[0][calls[0].index('--cue-policy')+1]=='first_sustained_phrase'
    assert calls[0][calls[0].index('--vocal-anchor-policy')+1]=='first_sustained_context_v1'
    assert '--vocal-evidence' not in calls[0] and '--cue-source-frame' not in calls[0]
    assert json.loads((case/'public-result.json').read_bytes())==result
    assert json.loads((case/'output/analysis/independent-voice/voice-activity.json').read_bytes())==raw
    with pytest.raises(ValueError,match='Exactly one'):R.invoke_once(C,'case01',source,case,{},state)
    assert len(calls)==1


def test_metadata_return_includes_raw_reports_and_refusal_but_no_media(tmp_path):
    case=tmp_path/'case';case.mkdir();R.atomic(case/'raw/voice.json',{'raw_scores':[.1,.9]})
    R.atomic(case/'raw/words.json',{'raw_decoder':['retained']});R.atomic(case/'CASE-SUMMARY.json',{'status':'refused'})
    (case/'cli.stdout.log').write_text('original log',encoding='utf8')
    (case/'source.mp3').write_bytes(b'not real audio');(case/'prepared.wav').write_bytes(b'not real audio')
    def within(path,root):
        assert root in path.parents and path.resolve(strict=True)==path;return path
    def copy(source,target,owner):
        within(source,owner);target.parent.mkdir(parents=True,exist_ok=True);assert not target.exists();shutil.copyfile(source,target)
    C=SimpleNamespace(within=within,copy_checked=copy)
    before={str(p):R.digest(p) for p in case.rglob('*') if p.is_file()}
    files=R.retain_metadata(C,case,tmp_path/'return',[0])
    assert set(files)=={'raw/voice.json','raw/words.json','CASE-SUMMARY.json','cli.stdout.log'}
    assert {str(p):R.digest(p) for p in case.rglob('*') if p.is_file()}==before
    assert not list((tmp_path/'return').rglob('*.wav')) and not list((tmp_path/'return').rglob('*.mp3'))


def test_reference_fetch_cannot_occur_before_both_terminal_seals(tmp_path):
    calls=[]
    def acquire(url,path,limit):calls.append(url);path.write_bytes(b'word_start,word_end,line_end\n1,2,nan\n')
    C=SimpleNamespace(acquire=acquire);B=SimpleNamespace(bound=lambda *args:None,first_reference=lambda *args,**kw:{'start_seconds':1})
    rows=[{'case_id':c,'word_annotation':{'url':c}} for c in R.CASES]
    statuses=[{'case_id':'case01','status':'refused'},{'case_id':'case02','status':'failed'}]
    seal=tmp_path/'seal.json';refs=tmp_path/'refs';refs.mkdir()
    with pytest.raises(ValueError,match='sealed'):R.references_after_seal(C,B,rows,statuses,seal,'a'*64,refs)
    assert calls==[]
    incomplete=deepcopy(statuses);incomplete[1]['status']='engine'
    with pytest.raises(ValueError,match='Nonterminal'):R.seal_predictions(incomplete,[{},{}],seal)
    assert not seal.exists()
    with pytest.raises(ValueError,match='identities'):R.seal_predictions(statuses,[{'case_id':'case02','prediction_files':{}}]*2,seal)
    assert not seal.exists() and calls==[]
    digest=R.seal_predictions(statuses,[{'case_id':c,'prediction_files':{}} for c in R.CASES],seal)
    scores=R.references_after_seal(C,B,rows,statuses,seal,digest,refs)
    assert calls==list(R.CASES) and all(r['lead_phrase_accuracy_claimed'] is False for r in scores)


def test_changed_prediction_seal_refuses_reference_access(tmp_path):
    path=tmp_path/'seal.json'
    statuses=[{'case_id':c,'status':'refused'} for c in R.CASES]
    digest=R.seal_predictions(statuses,[{'case_id':c,'prediction_files':{}} for c in R.CASES],path)
    R.atomic(path,{'fixed_denominator':2,'cases':[]})
    calls=[];C=SimpleNamespace(acquire=lambda *args:calls.append(args));B=SimpleNamespace()
    with pytest.raises(ValueError,match='sealed'):R.references_after_seal(C,B,[],statuses,path,digest,tmp_path)
    assert calls==[]
    owned=tmp_path/'cases'/'case01';owned.mkdir(parents=True)
    R.atomic(owned/'raw.json',{'original_decoder':'unchanged at seal'})
    entries=[{'case_id':c,'prediction_files':({'raw.json':R.digest(owned/'raw.json')} if c=='case01' else {})} for c in R.CASES]
    digest=R.seal_predictions(statuses,entries,path)
    R.atomic(owned/'raw.json',{'original_decoder':'changed after seal'})
    rows=[{'case_id':c} for c in R.CASES]
    with pytest.raises(ValueError,match='prediction changed'):R.references_after_seal(C,B,rows,statuses,path,digest,tmp_path)
    assert calls==[]


def test_context_consumer_is_explicit_and_no_v1_or_erased_global_report_can_pass():
    calls=[]
    def consumer(result):
        calls.append('context_only');return {'status':'passed_context_phrase_mapping_v1'}
    def forbidden(result):raise AssertionError('No old/default mapping fallback')
    N=SimpleNamespace(context_phrase_mapping=consumer,anchor_mapping=forbidden)
    activity={'schema':'first-sustained-context-anchor-v1','evidence_kind':'first_sustained_context_phrase',
        'global_ASR_erased':False,'outside_cut_global_ASR_is_diagnostic':True}
    value={'vocal_anchor_policy':'first_sustained_context_v1',
        'selection':{'cue_selection':{'vocal_activity':activity}}}
    assert R.context_mapping(N,value)['status']=='passed_context_phrase_mapping_v1' and calls==['context_only']
    for field,wrong in [('schema','first-sustained-phrase-anchor-v1'),('global_ASR_erased',True),
                        ('outside_cut_global_ASR_is_diagnostic',False),('first_word',{'text':'invented'})]:
        damaged=deepcopy(value);damaged['selection']['cue_selection']['vocal_activity'][field]=wrong
        with pytest.raises(ValueError,match='contextual native mapping'):R.context_mapping(N,damaged)
    N.context_phrase_mapping=lambda result:{'status':'passed_sustained_phrase_mapping'}
    with pytest.raises(ValueError,match='contextual native mapping'):R.context_mapping(N,value)
