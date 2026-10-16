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
