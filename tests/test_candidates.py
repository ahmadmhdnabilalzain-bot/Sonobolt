import pytest
from pathlib import Path
import subprocess
from djai.candidates import pulse_plan


def source(step, drift=0):
    return {'analysis': {'rhythm': {'beats_seconds': [1+i*step+drift*i*i for i in range(40)]}}}


def test_pulse_plan_alignment_and_abstention():
    plan = pulse_plan(source(.5),source(.6))
    assert plan['second_tempo'] == pytest.approx(1.2)
    assert plan['overlap'] == 8
    assert plan['first_duration'] == 16
    with pytest.raises(ValueError, match='80 ms'):
        pulse_plan(source(.5),source(.5,.002))
    with pytest.raises(ValueError, match='transformation'):
        pulse_plan(source(.5),source(.8))


def test_alignment_guard_uses_actual_overlap():
    first = source(.5)
    first['analysis']['rhythm']['beats_seconds'] = [1+i*.6 for i in range(17)] + [10.6+i*.5 for i in range(1,24)]
    plan = pulse_plan(first,source(.5))
    assert plan['second_tempo'] == pytest.approx(1.)
    assert plan['evidence']['maximum_detected_pulse_residual_seconds'] < 1e-9


def test_candidate_executes_with_analyzed_source_hashes(tmp_path,monkeypatch):
    import importlib
    module=importlib.import_module('djai.candidates')
    first=source(.5);second=source(.6)
    for report,identity in [(first,'a'*64),(second,'b'*64)]:
        report['source']={'sha256':identity,'duration_seconds':30}
        report['analysis']['timbre']={'frames':[]}
    monkeypatch.setattr(module,'analyze',lambda path:first if path=='first' else second)
    observed={}
    def render(a,b,output,**kwargs):
        observed.update(kwargs)
        return {'folder':str(tmp_path),'decks':[{'source_sha256':'a'*64},{'source_sha256':'b'*64}]}
    monkeypatch.setattr(module,'transition',render)
    result=module.render_pulse_candidate('first','second',tmp_path)
    assert observed['expected_source_sha256']==['a'*64,'b'*64]
    assert result['candidate_plan']['evidence']['source_sha256']==observed['expected_source_sha256']
    assert result['status']=='rendered_unvalidated_candidate'


def test_search_preserves_unknown_dimensions_and_all_source_identities():
    from djai.candidates import search_pulse_candidates
    first=source(.5);second=source(.6)
    for report,identity in [(first,'a'*64),(second,'b'*64)]:
        report['source']={'sha256':identity,'duration_seconds':30}
        report['analysis']['timbre']={'frames':[]}
    result=search_pulse_candidates(first,second)
    assert 1<len(result['candidates'])<=144
    assert result['comparison']['pareto_candidate_ids']
    for row in result['candidates']:
        assert row['candidate_plan']['evidence']['source_sha256']==['a'*64,'b'*64]
        assert row['passage_comparison']['both_have_vocal_evidence_score'] is None
        plan=row['candidate_plan']
        words=row['word_activity_comparison']
        assert words['unknown_either_source_seconds']==pytest.approx(plan['overlap'])
        assert words['transformation']['second_tempo_multiplier']==plan['second_tempo']
        for name in ('first','second'):
            cuts=row['cut_boundaries'][name]['cuts']
            assert cuts[0]['time_seconds']==plan[name+'_start']
            assert cuts[1]['time_seconds']==plan[name+'_start']+plan[name+'_duration']
            assert all(cut['words']['status']=='unknown' and cut['words']['count'] is None for cut in cuts)
        assert row['cut_boundaries']['second']['cuts'][1]['time_seconds']!=pytest.approx(
            plan['second_start']+plan['second_duration']/plan['second_tempo'])
    assert 'source_sha256' not in first['analysis']['rhythm']


def test_search_maps_words_using_actual_overlap_and_tempo():
    from djai.candidates import search_pulse_candidates
    reports=[source(.5),source(.6)]
    for report,identity,start,end in zip(reports,('a'*64,'b'*64),(9,1),(10,2.2)):
        report['source']={'sha256':identity,'duration_seconds':30}
        report['analysis']['timbre']={'frames':[]}
        report['analysis']['lyrics']={
            'status':'complete','source_sha256':identity,'duration_seconds':30,
            'windows':[{'start_seconds':0,'end_seconds':30,'status':'transcribed_candidate',
                'segments':[{'start_seconds':start,'end_seconds':end,'status':'estimated',
                    'words':[{'start_seconds':start,'end_seconds':end,'text':'test'}]}]}]}
    result=search_pulse_candidates(*reports)
    row=next(r for r in result['candidates']
             if r['candidate_plan']['evidence']['first_pulse_index']==0
             and r['candidate_plan']['evidence']['second_pulse_index']==0)
    words=row['word_activity_comparison']
    assert words['simultaneous_reported_word_activity']['duration_seconds']==pytest.approx(1)
    assert words['unknown_either_source_seconds']==pytest.approx(7)
    assert words['simultaneous_reported_word_activity']['intervals']==[]
    assert words['simultaneous_reported_word_activity']['omitted_interval_count']==1
    assert words['transformation']['first_range']==[9,17]
    assert words['transformation']['second_range']==pytest.approx([1,10.6])


def test_search_retains_viable_plans_when_last_pulse_overhangs_source():
    from djai.candidates import search_pulse_candidates
    reports=[]
    for identity in ('a','b'):
        reports.append({'source':{'sha256':identity*64,'duration_seconds':20},
                        'analysis':{'rhythm':{'beats_seconds':[i*.5 for i in range(41)]},'timbre':{'frames':[]}}})
    reports[0]['analysis']['rhythm']['beats_seconds'][-1]=20.0005
    result=search_pulse_candidates(*reports,pulse_count=8)
    assert result['candidates']
    assert any('contained' in reason for reason in result['rejected_by_reason'])
    assert all(row['passage_comparison']['first']['end_seconds']<=20 for row in result['candidates'])
    assert reports[0]['analysis']['rhythm']['beats_seconds'][-1]==20.0005


@pytest.mark.parametrize('count',[True,0,3,65,4.5])
def test_search_rejects_invalid_count_before_anchor_allocation(count):
    from djai.candidates import search_pulse_candidates
    with pytest.raises(ValueError,match='Pulse count'):
        search_pulse_candidates({}, {},pulse_count=count)


@pytest.mark.parametrize('failure',[ValueError('Controlled render failure'),subprocess.TimeoutExpired('decoder',1)])
def test_alternatives_audit_each_render_and_preserve_partial_failure(tmp_path,monkeypatch,failure):
    import importlib
    from djai import cache,contracts,render_audit
    module=importlib.import_module('djai.candidates')
    reports=[source(.5),source(.6)]
    for index,report in enumerate(reports):
        report['source']={'sha256':'a'*64,'duration_seconds':30,'path':str(tmp_path/str(index))}
        report['analysis']['timbre']={'frames':[]}
    monkeypatch.setattr(contracts,'validate_report',lambda report:None)
    monkeypatch.setattr(cache,'file_hash',lambda path:'a'*64)
    attempts=[];audits=[]
    def render(a,b,folder,**controls):
        attempts.append(controls)
        if len(attempts)==2:raise failure
        destination=folder/str(len(attempts));destination.mkdir()
        return {'status':'complete','folder':str(destination),'output_sha256':'b'*64}
    def audit(performance,path):
        audits.append(path)
        return {'contract_errors':[],'status':'measured'}
    monkeypatch.setattr(module,'transition',render)
    monkeypatch.setattr(render_audit,'audit_rendered_candidate',audit)
    result=module.render_pulse_alternatives(*reports,tmp_path,max_candidates=3)
    assert len(attempts)==3 and len(audits)==2
    assert result['status']=='partial'
    assert [r['status'] for r in result['rendered_candidates']]==['rendered_unvalidated','failed','rendered_unvalidated']
    assert all(a['expected_source_sha256']==['a'*64,'a'*64] for a in attempts)
    assert (Path(result['folder'])/'alternatives.json').is_file()
