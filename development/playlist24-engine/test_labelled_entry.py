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
