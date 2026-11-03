"""Declared-cut orchestration; synthetic seams do not establish a chorus end."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest
import test_labelled_entry as E
R=E.load('runner')

def fixture(tmp_path):
    spec,docs,inputs,frames,builder=E.fixture(tmp_path);a=docs['alignment']
    proof=copy.deepcopy(a['sections'][0]['selected_candidate']['proofs'][0]);proof['reference_line_range']=[76,76]
    candidate={'start_word_interval_frames':[20*44100,21*44100],'proofs':[proof],'ordered_matched_lines':[76]}
    a['sections'].append({'section_id':'chorus_3','label':'chorus','occurrence':3,'status':'estimated','candidates':[candidate],
        'selected_candidate':candidate,'unique_neighbor_bounds_frames':[19*44100,frames]})
    a['line_matches']=[{'section_index':1,'reference_line_range':[76,76],'start_word_interval_frames':[25*44100,round(25.2*44100)],
        'matched_extent_frames':[25*44100,round(25.7*44100)],'proof':proof}]
    E.write(spec,docs,'alignment');pin=E.pin(Path(spec['alignment']['path']))
    entry={'inputs':{'alignment':pin,'metric':{'bytes':1,'sha256':'f'*64}},'original_source_identity':{'bytes':11,'sha256':'a'*64}}
    grid={'source_sha256':inputs['source']['sha256'],'events_inferred_by_decoder':True,'metric_analysis_identity':entry['inputs']['metric'],
        'downbeat_frames':list(range(0,frames+1,4*44100))}
    cut={'policy':'after_third_chorus_candidate_v1','cut_frame':28*44100,'previous_bar_frame':24*44100,'alignment':spec['alignment']}
    return cut,entry,grid,inputs,frames,docs,spec

def test_declared_cut_requires_same_labelled_source_and_retained_word_context(tmp_path):
    cut,entry,grid,inputs,frames,docs,spec=fixture(tmp_path)
    result=R.prepare_labelled_outro(cut,entry,grid,inputs,frames)
    assert result['entry_frame']==28*44100 and result['last_matched_word_end_frame']==round(25.7*44100)
    assert result['unchanged_source_prefix_end_frame']==26*44100
    assert result['section_end_verified'] is result['physical_vocal_tail_verified'] is False
    assert result['omitted_source_range_frames']==[28*44100,frames]

def test_wrong_source_chorus_cut_and_unbound_alignment_are_rejected(tmp_path):
    for fault in ('source','chorus','cut_word','unobserved','alignment','no_entry'):
        root=tmp_path/fault;root.mkdir();cut,entry,grid,inputs,frames,docs,spec=fixture(root)
        if fault=='source':docs['alignment']['vocal_source']['sha256']='0'*64
        elif fault=='chorus':docs['alignment']['sections'][1]['occurrence']=2
        elif fault=='cut_word':cut.update(cut_frame=24*44100,previous_bar_frame=20*44100)
        elif fault=='unobserved':cut['cut_frame']-=1
        elif fault=='alignment':entry['inputs']['alignment']['sha256']='0'*64
        else:entry=None
        if fault in ('source','chorus'):
            E.write(spec,docs,'alignment');cut['alignment']=spec['alignment'];entry['inputs']['alignment']=E.pin(Path(spec['alignment']['path']))
        with pytest.raises(ValueError):R.prepare_labelled_outro(cut,entry,grid,inputs,frames)

def test_connected_declared_cut_uses_real_kernel_reference_and_one_master(tmp_path,monkeypatch):
    import test_runner as B
    import soundfile as sf
    job,arrays,state=B.render_seam(tmp_path,monkeypatch);D=B.D;rate=44100;cut=20*rate;previous=18*rate
    grid={'status':'estimated','source_sha256':job['inputs']['source']['sha256'],'beats_per_bar':4,'professional_qualified':False,
        'meter_authority':'synthetic software seam','beat_frames':list(range(0,len(arrays['source'])+1,rate//2)),
        'downbeat_frames':list(range(0,len(arrays['source'])+1,2*rate)),'downbeat_indices':list(range(0,49,4)),
        'local_observed_evidence':{'software_seam':True}}
    original_loader=D.load_ending_component
    fake_entry=SimpleNamespace(prepare=lambda *a,**k:(dict(grid),dict(state['cue']),{'software_seam':True,
        'original_source_identity':{'bytes':100,'sha256':'a'*64}}),check_unchanged=lambda *a:None)
    monkeypatch.setattr(D,'load_ending_component',lambda repo,name:fake_entry if name=='labelled_entry' else original_loader(repo,name))
    path=tmp_path/'alignment.json';path.write_text('{}');pin=D.identity(path)
    selection={'entry_frame':cut,'previous_bar_frame':previous,'unchanged_source_prefix_end_frame':19*rate,'alignment_identity':pin,
        'section_end_verified':False,'policy':'after_third_chorus_candidate_v1'}
    monkeypatch.setattr(D,'prepare_labelled_outro',lambda *a:dict(selection))
    job.update(labelled_entry={'software_seam':True},labelled_outro={'alignment':{'path':str(path),'sha256':pin['sha256']}})
    result=D.render_saved(job,tmp_path/'render',review_policy='reference_engineering',grid_policy='local_observed')
    assert len(state['masters'])==1 and result['reference_handoff']['accepted'] is True
    assert result['reference_handoff']['policy']=='declared_labelled_cut_eight_bar_reference_v1'
    saved,rate=sf.read(tmp_path/'render/export/full.wav',dtype='float32',always_2d=True)
    assert len(saved)==48*rate and result['original_body_verified_frames']==15*rate
    assert np.array_equal(saved[16*rate:31*rate],(arrays['source'][4*rate:19*rate].astype(np.float64)*.5).astype(np.float32))
    assert result['outro_join']['omitted_source_range_frames']==[cut,len(arrays['source'])]
    assert result['musical_acceptance'] is result['professional_audio_review_passed'] is False

def test_labelled_cut_cannot_publish_an_unused_separate_outro_clock(tmp_path,monkeypatch):
    monkeypatch.setattr(R,'decode',lambda *a:pytest.fail('ambiguous clock reached decoding'))
    output=tmp_path/'refused-clock-combination'
    with pytest.raises(ValueError,match='unsupported_explicit_tail_policy'):
        R.render_saved({'labelled_outro':{},'outro_rhythm':{}},output)
    assert not output.exists()


def selected_window_fixture(tmp_path):
    cut,entry,grid,inputs,frames,docs,spec=fixture(tmp_path);rate=44100;frames=400*rate
    a=docs['alignment'];a['original_source']['native_frames']=400*48000;a['vocal_source']['frames']=frames
    section=a['sections'][1];section['unique_neighbor_bounds_frames']=[230*rate,round(331.581*rate)]
    section['selected_candidate']['start_word_interval_frames']=[round(237.72*rate),round(238.10*rate)]
    later=copy.deepcopy(section);later.update(section_id='chorus_4',occurrence=4)
    later['selected_candidate']['start_word_interval_frames']=[round(248.44*rate),round(248.70*rate)]
    a['sections'].append(later)
    proof=copy.deepcopy(a['line_matches'][0]['proof']);proof['reference_line_range']=[35,35]
    terminal={'section_index':1,'reference_line_range':[35,35],'start_word_interval_frames':[round(246.8*rate),round(247.1*rate)],
        'matched_extent_frames':[round(246.8*rate),round(247.26*rate)],'proof':proof}
    repeated=copy.deepcopy(terminal);repeated.update(reference_line_range=[33,33],
        start_word_interval_frames=[round(248.44*rate),round(248.70*rate)],
        matched_extent_frames=[round(248.44*rate),round(250.58*rate)])
    repeated['proof']['reference_line_range']=[33,33]
    a['line_matches']=[terminal,repeated]
    reference={'sections':[{'section_id':'chorus_3','lines':[{'line_number':33},{'line_number':34},{'line_number':35}]}]}
    P=E.load('propose_cut')
    a['reference']={'descriptor_canonical_sha256':P.hashlib.sha256(P.json.dumps(reference,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()}
    E.write(spec,docs,'alignment');entry['inputs']['alignment']=E.pin(Path(spec['alignment']['path']))
    grid['downbeat_frames']=[round(t*rate) for t in (244.70,246.62,248.52,250.44,252.36)]
    metric={'source_frames':frames,'decoders':{'dbn':{'downbeat_frames':grid['downbeat_frames']}}}
    proposal_cut,proposal=P.propose(a,reference,metric);proposal_cut['alignment']=spec['alignment']
    return proposal_cut,proposal,entry,grid,inputs,frames,docs,spec,reference,metric,P


def test_actual_proposer_and_consumer_share_next_selected_context_without_borrowing_repeat(tmp_path):
    cut,proposal,entry,grid,inputs,frames,docs,spec,reference,metric,P=selected_window_fixture(tmp_path)
    before=Path(spec['alignment']['path']).read_bytes()
    result=R.prepare_labelled_outro(cut,entry,grid,inputs,frames)
    assert result['selected_context_window_frames']==proposal['selected_context_window_frames']==[round(237.72*44100),round(248.44*44100)]
    assert result['last_matched_word_end_frame']==proposal['latest_matched_word_end_frame']==round(247.26*44100)
    assert result['entry_frame']==round(248.52*44100) and result['previous_bar_frame']==round(246.62*44100)
    assert result['original_unique_neighbor_bounds_frames']==[230*44100,round(331.581*44100)]
    assert result['excluded_later_context_evidence']==[docs['alignment']['line_matches'][1]]
    assert result['next_selected_contexts'][0]['section_id']=='chorus_4'
    assert result['cut_beyond_selected_context_frames']==round(.08*44100)
    assert result['physical_pickup_overlap_unverified'] is True
    assert result['section_end_verified'] is result['physical_vocal_tail_verified'] is False
    assert Path(spec['alignment']['path']).read_bytes()==before


def test_selected_context_malformed_bounds_intervals_and_proofs_remain_refused(tmp_path):
    for fault in ('bounds_boolean','bounds_end','selected_outside','next_boolean','next_end','next_not_candidate','extent_crosses_stop','proof'):
        root=tmp_path/fault;root.mkdir()
        cut,proposal,entry,grid,inputs,frames,docs,spec,reference,metric,P=selected_window_fixture(root)
        a=docs['alignment'];section=a['sections'][1];later=a['sections'][2]
        if fault=='bounds_boolean':section['unique_neighbor_bounds_frames'][0]=True
        elif fault=='bounds_end':section['unique_neighbor_bounds_frames'][1]=frames+1
        elif fault=='selected_outside':section['selected_candidate']['start_word_interval_frames'][0]=1
        elif fault=='next_boolean':later['selected_candidate']['start_word_interval_frames'][0]=True
        elif fault=='next_end':later['selected_candidate']['start_word_interval_frames'][1]=frames+1
        elif fault=='next_not_candidate':later['candidates']=[]
        elif fault=='extent_crosses_stop':a['line_matches'][0]['matched_extent_frames'][1]=round(249*44100)
        else:a['line_matches'][0]['proof']['source_identity']['sha256']='bad'
        E.write(spec,docs,'alignment');cut['alignment']=spec['alignment'];entry['inputs']['alignment']=E.pin(Path(spec['alignment']['path']))
        with pytest.raises(ValueError,match='labelled_outro_binding_invalid'):
            R.prepare_labelled_outro(cut,entry,grid,inputs,frames)


def test_missing_terminal_line_cannot_be_borrowed_from_next_selected_section(tmp_path):
    cut,proposal,entry,grid,inputs,frames,docs,spec,reference,metric,P=selected_window_fixture(tmp_path)
    a=docs['alignment'];a['line_matches']=[a['line_matches'][1]]
    a['line_matches'][0]['reference_line_range']=[35,35]
    a['line_matches'][0]['proof']['reference_line_range']=[35,35]
    with pytest.raises(ValueError,match='third_chorus_terminal_line_unmatched'):
        P.propose(a,reference,metric)
    E.write(spec,docs,'alignment');cut['alignment']=spec['alignment'];entry['inputs']['alignment']=E.pin(Path(spec['alignment']['path']))
    with pytest.raises(ValueError,match='labelled_outro_binding_invalid'):
        R.prepare_labelled_outro(cut,entry,grid,inputs,frames)


def test_joint_donor_filter_precedes_eight_vs_four_priority_and_keeps_three_percent():
    rate=8000;bounds=[4200*i for i in range(9)]+[34000+4000*i for i in range(5)]
    drums=np.full((bounds[-1],2),.1,np.float32);other=np.zeros_like(drums);other[34000:]=.001
    grid={'downbeat_frames':bounds,'downbeat_indices':list(range(0,36,4))+list(range(40,60,4)),'beats_per_bar':4}
    default=R.select_donor(drums,other,grid,rate)
    joint=R.select_donor(drums,other,grid,rate,4000)
    assert default['repeat']==1 and default['source_start_frame']==0
    assert joint['repeat']==2 and joint['source_start_frame']==34000
    assert joint['joint_outro_geometry']['maximum_relative_difference']==0
    assert joint['joint_outro_geometry']['required_bar_frames']==4000
    with pytest.raises(ValueError):R.select_donor(drums,other,grid,rate,3000)
    with pytest.raises(ValueError):R.select_donor(drums,other,grid,rate,True)


def test_connected_release_keeps_original_body_and_single_uniform_master(tmp_path,monkeypatch):
    binding=tmp_path/'release-binding';binding.mkdir()
    proposed,_,entry,metric_grid,inputs,frames,*_=selected_window_fixture(binding)
    proposed['vocal_release']='measured_next_context_pickup_release_v1'
    bound=R.prepare_labelled_outro(proposed,entry,metric_grid,inputs,frames)
    assert bound['vocal_release_policy']==proposed['vocal_release']
    assert bound['last_matched_word_end_frame']==round(247.26*44100)
    proposed['vocal_release']='unrecognized_release'
    with pytest.raises(ValueError,match='labelled_outro_binding_invalid'):
        R.prepare_labelled_outro(proposed,entry,metric_grid,inputs,frames)
    import test_runner as B
    import soundfile as sf
    job,arrays,state=B.render_seam(tmp_path,monkeypatch);D=B.D;rate=44100;cut=20*rate;previous=18*rate
    old_voice=arrays['vocals'].copy();arrays['vocals'][round(19.2*rate):round(19.85*rate)]=0
    arrays['source'][:]=(arrays['source'].astype(np.float64)-old_voice+arrays['vocals']).astype(np.float32)
    grid={'status':'estimated','source_sha256':job['inputs']['source']['sha256'],'beats_per_bar':4,'professional_qualified':False,
        'meter_authority':'synthetic software seam','beat_frames':list(range(0,len(arrays['source'])+1,rate//2)),
        'downbeat_frames':list(range(0,len(arrays['source'])+1,2*rate)),'downbeat_indices':list(range(0,49,4)),
        'local_observed_evidence':{'software_seam':True}}
    loader=D.load_ending_component
    fake_entry=SimpleNamespace(prepare=lambda *a,**k:(dict(grid),dict(state['cue']),{'software_seam':True,
        'original_source_identity':{'bytes':100,'sha256':'a'*64}}),check_unchanged=lambda *a:None)
    monkeypatch.setattr(D,'load_ending_component',lambda repo,name:fake_entry if name=='labelled_entry' else loader(repo,name))
    path=tmp_path/'alignment.json';path.write_text('{}');pin=D.identity(path)
    selection={'entry_frame':cut,'previous_bar_frame':previous,'unchanged_source_prefix_end_frame':19*rate,'alignment_identity':pin,
        'section_end_verified':False,'policy':'after_third_chorus_candidate_v1','vocal_release_policy':'measured_next_context_pickup_release_v1',
        'last_matched_word_end_frame':round(18.8*rate),'next_selected_contexts':[{'start_word_interval_frames':[round(19.95*rate),round(20.3*rate)]}]}
    monkeypatch.setattr(D,'prepare_labelled_outro',lambda *a:dict(selection))
    job.update(labelled_entry={'software_seam':True},labelled_outro={'alignment':{'path':str(path),'sha256':pin['sha256']},
        'vocal_release':'measured_next_context_pickup_release_v1'})
    result=D.render_saved(job,tmp_path/'render',review_policy='reference_engineering',grid_policy='local_observed')
    assert len(state['masters'])==1 and result['reference_handoff']['accepted'] is True
    assert result['single_uniform_gain_no_compression'] is True
    saved,rate=sf.read(tmp_path/'render/export/full.wav',dtype='float32',always_2d=True)
    assert np.array_equal(saved[16*rate:31*rate],(arrays['source'][4*rate:19*rate].astype(np.float64)*.5).astype(np.float32))
    release=result['labelled_outro']['vocal_release']
    assert release['policy']=='measured_next_context_pickup_release_v1'
    assert release['removed_vocal_range_frames'][0]<=round(19.95*rate) and release['protected_word_end_frame']==round(18.8*rate)
    assert result['musical_acceptance'] is result['professional_audio_review_passed'] is False
