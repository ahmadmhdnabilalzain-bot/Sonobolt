"""Source-bound lexical/DBN orchestration controls; not listening acceptance."""
import ast
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import pytest

def load(name):
    s=importlib.util.spec_from_file_location('labelled_'+name,Path(__file__).with_name(name+'.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
C=load('labelled_entry')
def pin(path):return {'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
def fixture(tmp_path):
    original={'bytes':11,'sha256':'a'*64};source={'bytes':12,'sha256':'b'*64};vocal={'bytes':13,'sha256':'c'*64};frames=44100*40
    n={'schema':'playlist24-common-rate-admission-v1','status':'seven_common_rate_files_equal_length','common_frames':frames,'sample_rate_hz':44100,'channels':2,
        'files':{'source':{'input_identity':original,'output_identity':source,'native_geometry':{'frames':48000*40,'sample_rate_hz':48000,'channels':2}},'vocals':{'output_identity':vocal}}}
    proof={'raw_report_identity':{'bytes':90,'sha256':'d'*64},'source_identity':vocal,'offset_frames':0,'accepted_token_range':[4,8],'reference_line_range':[6,6]}
    candidate={'start_word_interval_frames':[round(4.7*44100),round(5.3*44100)],'proofs':[proof],
        'ordered_line_matches':[{'reference_line':6,'start_word_interval_frames':[round(4.7*44100),round(5.3*44100)],'matched_extent_frames':[round(4.7*44100),6*44100],'proof':proof}]}
    alignment={'schema':'labelled_section_alignment_v1','renderer_activation':False,'musical_acceptance':False,'professional_audio_review_passed':False,
        'original_source':dict(original,native_frames=48000*40,sample_rate_hz=48000),'vocal_source':dict(vocal,frames=frames,sample_rate_hz=44100),
        'sections':[{'section_id':'verse_1','label':'verse','occurrence':1,'status':'estimated','candidates':[candidate],'selected_candidate':candidate}]}
    beats=list(range(40));down=list(range(0,40,4))
    metric={'schema':'official_beatthis_metric_comparison_v1','status':'comparison_complete','source_identity':source,'source_sha256':source['sha256'],
        'source_frames':frames,'sample_rate_hz':44100,'channels':2,'time_origin_seconds':0,'original_source_identity':original,'original_native_geometry':n['files']['source']['native_geometry'],
        'source_hash_relabelled':False,'all_observed_inputs_unchanged':True,'renderer_activation':False,'musical_acceptance':False,'metric_resolution':'unresolved',
        'DBN_constraints':{'beats_per_bar':[3,4]},'checkpoint':{'bytes':10,'sha256':'e'*64,'profile':'small0'},'raw_logits_identity':{'bytes':10,'sha256':'f'*64},
        'decoders':{'dbn':{'status':'estimated_decoder_hypothesis','beats_seconds':beats,'downbeats_seconds':down,'beat_frames':[v*44100 for v in beats],
        'downbeat_frames':[v*44100 for v in down],'downbeat_beat_indices':down,'sample_rate_hz':44100,'time_origin_seconds':0,'musical_meter_verified':False}}}
    spec={'policy':'labelled_verse_entry_v1','section_id':'verse_1'};docs={'alignment':alignment,'metric':metric,'normalization':n}
    for role,q in docs.items():
        path=tmp_path/(role+'.json');path.write_text(json.dumps(q),encoding='utf8');spec[role]={'path':str(path),'sha256':pin(path)['sha256']}
    def builder(beats,down,indices,**kwargs):return {'beat_frames':beats,'downbeat_frames':down,'downbeat_indices':indices,'beats_per_bar':4,**kwargs}
    return spec,docs,{'source':source,'vocals':vocal},frames,builder
def write(spec,docs,role):
    path=Path(spec[role]['path']);path.write_text(json.dumps(docs[role]),encoding='utf8');spec[role]['sha256']=pin(path)['sha256']

def test_selected_verse_uses_containing_dbn_bar_and_own_source_clock(tmp_path):
    spec,docs,inputs,frames,builder=fixture(tmp_path);grid,cue,evidence=C.prepare(spec,inputs,frames,grid_builder=builder)
    assert cue['cue_source_frame']==4*44100 and cue['onset_frame']==round(4.7*44100) and cue['pickup_frames']==0
    assert cue['cue_source_frame']!=8*44100 and cue['word_onset_verified'] is False
    assert grid['events_inferred_by_decoder'] is True and grid['metrical_truth_verified'] is False
    assert 'events_composited_or_projected' not in grid and evidence['original_source_identity']!=inputs['source']
    assert C.check_unchanged(spec,evidence) is None

def test_wrong_native_normalization_source_and_raw_binding_refuse_before_grid_builder(tmp_path):
    for fault in ('original','vocal','source','native','raw','clock'):
        root=tmp_path/fault;root.mkdir();spec,docs,inputs,frames,builder=fixture(root)
        if fault=='original':docs['alignment']['original_source']['sha256']='0'*64;role='alignment'
        elif fault=='vocal':docs['alignment']['vocal_source']['sha256']='0'*64;role='alignment'
        elif fault=='source':docs['metric']['source_identity']['sha256']='0'*64;role='metric'
        elif fault=='native':docs['metric']['original_native_geometry']['frames']+=48000;role='metric'
        elif fault=='raw':docs['alignment']['sections'][0]['selected_candidate']['proofs'][0]['raw_report_identity']['sha256']='bad';role='alignment'
        else:docs['metric']['decoders']['dbn']['beat_frames'][3]+=1;role='metric'
        write(spec,docs,role)
        with pytest.raises(ValueError):C.prepare(spec,inputs,frames,grid_builder=lambda *a,**k:pytest.fail('invalid binding reached grid'))

def test_absent_ambiguous_or_unbound_selected_section_refuses(tmp_path):
    for fault in ('absent','unresolved','not_candidate','wrong_label'):
        root=tmp_path/fault;root.mkdir();spec,docs,inputs,frames,builder=fixture(root);section=docs['alignment']['sections'][0]
        if fault=='absent':spec['section_id']='absent'
        elif fault=='unresolved':section['status']='unresolved';section['selected_candidate']=None
        elif fault=='not_candidate':section['selected_candidate']=copy.deepcopy(section['selected_candidate']);section['selected_candidate']['start_word_interval_frames'][0]+=100
        else:section['label']='intro'
        write(spec,docs,'alignment')
        with pytest.raises(ValueError):C.prepare(spec,inputs,frames,grid_builder=builder)

def test_file_and_final_readback_mutation_are_rejected(tmp_path):
    spec,docs,inputs,frames,builder=fixture(tmp_path);Path(spec['metric']['path']).write_text('{}')
    with pytest.raises(ValueError):C.prepare(spec,inputs,frames,grid_builder=builder)
    write(spec,docs,'metric');grid,cue,evidence=C.prepare(spec,inputs,frames,grid_builder=builder)
    Path(spec['alignment']['path']).write_text('{}')
    with pytest.raises(ValueError):C.check_unchanged(spec,evidence)

def test_runner_keeps_legacy_cue_calls_outside_explicit_labelled_policy():
    tree=ast.parse(Path(__file__).with_name('runner.py').read_text());render=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='render_saved')
    assert any(isinstance(n,ast.If) and ast.unparse(n.test)=='labelled is not None' for n in ast.walk(render))
    calls=[n for n in ast.walk(render) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='select_vocal_cue']
    assert len(calls)==2 and 'check_unchanged' in ast.unparse(render)

def test_invalid_labelled_binding_never_calls_legacy_cue_donor_or_master(tmp_path,monkeypatch):
    from types import SimpleNamespace
    import test_runner as B
    job,arrays,state=B.render_seam(tmp_path,monkeypatch);job['labelled_entry']={'policy':'invalid'}
    monkeypatch.setattr(B.D,'load_ending_component',lambda *a:C)
    monkeypatch.setattr(B.D,'load_local_grid',lambda:SimpleNamespace(build_local_grid=lambda *a,**k:pytest.fail('invalid entry reached grid')))
    monkeypatch.setattr(B.D,'select_vocal_cue',lambda *a,**k:pytest.fail('legacy cue must not run'))
    monkeypatch.setattr(B.D,'select_donor',lambda *a,**k:pytest.fail('invalid entry reached donor'))
    output=tmp_path/'invalid-labelled'
    with pytest.raises(ValueError,match='labelled_entry_binding_invalid'):
        B.D.render_saved(job,output,grid_policy='local_observed')
    assert state['masters']==[] and not (output/'CUE.json').exists() and not (output/'unmastered.wav').exists()

def test_real_component_loader_admits_entry_only_from_fixed_trusted_set():
    runner=load('runner');repo=Path(__file__).resolve().parents[2]
    module=runner.load_ending_component(repo,'labelled_entry')
    assert callable(module.prepare) and callable(module.check_unchanged)
    with pytest.raises(ValueError):runner.load_ending_component(repo,'arbitrary_component')


def test_main_v2_uses_chorus_first_reference_and_ignores_intro(tmp_path):
    spec,docs,inputs,frames,builder=fixture(tmp_path)
    section=docs['alignment']['sections'][0];section.update(section_id='chorus_1',label='chorus')
    docs['alignment']['sections'].insert(0,{'section_id':'intro_1','label':'intro','occurrence':1,'status':'unresolved','selected_candidate':None,'candidates':[]})
    spec.update(policy='labelled_main_section_entry_v2',section_id='chorus_1');write(spec,docs,'alignment')
    choice=C.select_main_section(docs['alignment'])
    assert choice['section_id']=='chorus_1' and choice['label']=='chorus' and choice['earliest_selected_before_grid_fitting'] is True
    grid,cue,evidence=C.prepare(spec,inputs,frames,grid_builder=builder)
    assert cue['cue_source_frame']==4*44100 and cue['onset_frame']==round(4.7*44100)
    assert cue['section_id']=='chorus_1' and 'Chorus1' in cue['method']
    assert evidence['policy']=='labelled_main_section_entry_v2' and evidence['main_section_selection']==choice


def test_main_v2_preserves_verse_one_word_bar_and_v1_output(tmp_path):
    spec,docs,inputs,frames,builder=fixture(tmp_path)
    grid1,cue1,evidence1=C.prepare(spec,inputs,frames,grid_builder=builder)
    spec['policy']='labelled_main_section_entry_v2'
    grid2,cue2,evidence2=C.prepare(spec,inputs,frames,grid_builder=builder)
    assert grid1==grid2 and cue1==cue2
    assert evidence1['policy']=='labelled_verse_entry_v1' and 'main_section_selection' not in evidence1
    assert evidence2['main_section_selection']['section_id']=='verse_1'
    assert evidence2['musical_acceptance'] is evidence2['professional_audio_review_passed'] is False


def test_main_v2_refuses_unknown_first_section_ties_and_reference_order_conflict(tmp_path):
    for fault in ('unresolved_first','tie','reversed_order'):
        root=tmp_path/fault;root.mkdir();spec,docs,inputs,frames,builder=fixture(root)
        first=docs['alignment']['sections'][0];later=copy.deepcopy(first);later.update(section_id='chorus_1',label='chorus')
        docs['alignment']['sections'].append(later)
        if fault=='unresolved_first':first.update(status='unresolved',selected_candidate=None,candidates=[])
        elif fault=='reversed_order':
            later['selected_candidate']['start_word_interval_frames']=[44100,50000]
            later['candidates']=[later['selected_candidate']]
        with pytest.raises(ValueError):C.select_main_section(docs['alignment'])


def test_main_v2_rejects_wrong_requested_section_and_malformed_main_evidence_before_grid(tmp_path):
    for fault in ('requested','boolean_interval','boolean_occurrence','no_main'):
        root=tmp_path/fault;root.mkdir();spec,docs,inputs,frames,builder=fixture(root)
        spec['policy']='labelled_main_section_entry_v2';section=docs['alignment']['sections'][0]
        if fault=='requested':spec['section_id']='chorus_9'
        elif fault=='boolean_interval':section['selected_candidate']['start_word_interval_frames'][0]=True
        elif fault=='boolean_occurrence':section['occurrence']=True
        else:section['label']='bridge'
        write(spec,docs,'alignment')
        with pytest.raises(ValueError):C.prepare(spec,inputs,frames,grid_builder=lambda *a,**k:pytest.fail('invalid main selection reached grid'))


def test_main_v2_never_moves_to_later_section_to_find_fitting_grid(tmp_path):
    spec,docs,inputs,frames,builder=fixture(tmp_path);first=docs['alignment']['sections'][0]
    first.update(section_id='chorus_1',label='chorus');later=copy.deepcopy(first);later.update(section_id='verse_1',label='verse')
    later['selected_candidate']['start_word_interval_frames']=[9*44100,round(9.2*44100)];later['candidates']=[later['selected_candidate']]
    docs['alignment']['sections'].append(later);spec.update(policy='labelled_main_section_entry_v2',section_id='chorus_1');write(spec,docs,'alignment')
    calls=[]
    def late_only(*args,**kwargs):
        calls.append(True);grid=builder(*args,**kwargs);grid['qualifying_local_four_bar_start_indices']=[2];return grid
    with pytest.raises(ValueError):C.prepare(spec,inputs,frames,grid_builder=late_only)
    assert calls==[True] and C.select_main_section(docs['alignment'])['section_id']=='chorus_1'


def test_main_v2_crossbar_word_keeps_observed_onset_full_interval_and_source_pins(tmp_path):
    spec,docs,inputs,frames,builder=fixture(tmp_path)
    selected=docs['alignment']['sections'][0]['selected_candidate']
    interval=[round(7.7*44100),round(8.3*44100)]
    selected['start_word_interval_frames']=interval.copy()
    selected['ordered_line_matches'][0]['start_word_interval_frames']=interval.copy()
    selected['ordered_line_matches'][0]['matched_extent_frames']=[interval[0],9*44100]
    write(spec,docs,'alignment')
    original_docs=copy.deepcopy(docs);original_bytes={role:Path(spec[role]['path']).read_bytes() for role in C.ROLES}
    with pytest.raises(ValueError):C.prepare(spec,inputs,frames,grid_builder=builder)
    spec['policy']='labelled_main_section_entry_v2'
    grid,cue,evidence=C.prepare(spec,inputs,frames,grid_builder=builder)
    assert cue['cue_source_frame']==4*44100 and cue['onset_frame']==interval[0]
    assert cue['first_word_interval_frames']==interval and cue['pickup_frames']==0
    assert cue['cue_source_frame']!=8*44100 and grid['source_sha256']==inputs['source']['sha256']
    assert evidence['first_word_bar_relation']=={
        'selection_rule':'observed_word_onset_containing_DBN_bar',
        'first_word_interval_frames':interval,'containing_bar_frames':[4*44100,8*44100],
        'crosses_next_barline':True,'full_word_interval_preserved':True,
        'onset_relocated':False,'later_fit_search_performed':False}
    assert evidence['selected_candidate']==original_docs['alignment']['sections'][0]['selected_candidate']
    assert evidence['main_section_selection']['start_word_interval_frames']==interval
    assert all(evidence['inputs'][role]==pin(Path(spec[role]['path'])) for role in C.ROLES)
    assert all(Path(spec[role]['path']).read_bytes()==raw for role,raw in original_bytes.items())
    assert docs==original_docs and C.check_unchanged(spec,evidence) is None
    assert evidence['musical_acceptance'] is evidence['professional_audio_review_passed'] is False


def test_main_v2_crossbar_does_not_skip_irregular_containing_run_for_later_grid(tmp_path):
    spec,docs,inputs,frames,builder=fixture(tmp_path);spec['policy']='labelled_main_section_entry_v2'
    candidate=docs['alignment']['sections'][0]['selected_candidate'];interval=[round(7.7*44100),round(8.3*44100)]
    candidate['start_word_interval_frames']=interval.copy()
    candidate['ordered_line_matches'][0]['start_word_interval_frames']=interval.copy()
    candidate['ordered_line_matches'][0]['matched_extent_frames']=[interval[0],9*44100]
    dbn=docs['metric']['decoders']['dbn']
    dbn['downbeat_beat_indices']=list(dbn['downbeat_beat_indices'])
    dbn['beats_seconds'][4]=4.5;dbn['beat_frames'][4]=round(4.5*44100)
    dbn['downbeats_seconds'][1]=4.5;dbn['downbeat_frames'][1]=round(4.5*44100)
    write(spec,docs,'alignment');write(spec,docs,'metric')
    actual_grid=load('local_grid');seen=[]
    def real_builder(*args,**kwargs):
        grid=actual_grid.build_local_grid(*args,**kwargs);seen.append(grid);return grid
    with pytest.raises(ValueError,match='labelled_entry_binding_invalid'):
        C.prepare(spec,inputs,frames,grid_builder=real_builder)
    assert len(seen)==1 and 1 not in seen[0]['qualifying_local_four_bar_start_indices']
    assert any(i>1 for i in seen[0]['qualifying_local_four_bar_start_indices'])
    assert candidate['start_word_interval_frames']==interval
    assert C.select_main_section(docs['alignment'])['start_word_interval_frames']==interval


def test_main_v2_crossbar_still_rejects_malformed_or_out_of_source_word_intervals(tmp_path):
    for fault in ('boolean_end','end_at_source_eof','reversed'):
        root=tmp_path/fault;root.mkdir();spec,docs,inputs,frames,builder=fixture(root)
        spec['policy']='labelled_main_section_entry_v2';candidate=docs['alignment']['sections'][0]['selected_candidate']
        interval=[round(7.7*44100),round(8.3*44100)]
        if fault=='boolean_end':interval[1]=True
        elif fault=='end_at_source_eof':interval[1]=frames
        else:interval.reverse()
        candidate['start_word_interval_frames']=interval.copy()
        candidate['ordered_line_matches'][0]['start_word_interval_frames']=interval.copy()
        write(spec,docs,'alignment')
        with pytest.raises(ValueError):
            C.prepare(spec,inputs,frames,grid_builder=lambda *a,**k:pytest.fail('invalid source interval reached grid'))
