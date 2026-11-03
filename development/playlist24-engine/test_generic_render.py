"""Generic orchestration seams; no audio/model/semantic acceptance claim."""
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
import test_generic_lyrics as T
s=importlib.util.spec_from_file_location('generic_render_controls',Path(__file__).with_name('generic_render.py'));C=importlib.util.module_from_spec(s);s.loader.exec_module(C)
def setup(tmp_path,monkeypatch):
    x=T.setup(tmp_path,monkeypatch);monkeypatch.setattr(C,'G',T.C);events=[];flags={};original={k:x.pins['files'][18][k] for k in ('bytes','sha256')}
    pin=lambda text:{'bytes':len(text.encode()),'sha256':hashlib.sha256(text.encode()).hexdigest()}
    files={role:{'input_identity':original if role=='source' else pin('saved native '+role),'output_identity':pin('controlled common '+role),
        'native_geometry':{'frames':480000,'sample_rate_hz':48000,'channels':2},'common_geometry':{'frames':441000,'sample_rate_hz':44100,'channels':2,'subtype':'FLOAT','PCM_sha256':'f'*64}} for role in T.C.ROLES}
    n={'schema':'playlist24-common-rate-admission-v1','status':'seven_common_rate_files_equal_length','common_frames':441000,'sample_rate_hz':44100,'channels':2,'files':files}
    sections=[]
    for i,start in enumerate((1,4,6),1):
        chosen={'start_word_interval_frames':[start*44100,round((start+.2)*44100)]}
        sections.append({'section_id':'chorus_'+str(i),'label':'chorus','occurrence':i,'status':'estimated','candidates':[chosen],'selected_candidate':chosen})
    reference={'schema':'labelled_lyric_reference_v1','reference_id':'toy','source_url':'https://example.org/labels',
        'sections':[{'section_id':s['section_id'],'label':'chorus','occurrence':i,'lines':[{'line_number':i}]} for i,s in enumerate(sections,1)]}
    a={'schema':'labelled_section_alignment_v1','original_source':dict(original,native_frames=480000,sample_rate_hz=48000),'vocal_source':dict(files['vocals']['output_identity'],frames=441000,sample_rate_hz=44100),
        'reference':{'descriptor_canonical_sha256':C.canonical(reference)},'sections':sections,'line_matches':[{'section_index':2,'reference_line_range':[3,3],'matched_extent_frames':[7*44100,round(7.7*44100)]}]}
    paths={k:tmp_path/(k+'.json') for k in ('alignment','metric','normalization','reference')}
    m={'original_source_identity':original,'source_identity':files['source']['output_identity'],'source_frames':441000,'decoders':{'dbn':{'downbeat_frames':[v*44100 for v in (0,2,4,6,8)]}}}
    for key,q in [('alignment',a),('metric',m),('normalization',n),('reference',reference)]:T.put(paths[key],q)
    m['normalization_identity']=T.C.identity(paths['normalization']);T.put(paths['metric'],m)
    actualD=C.local('labelled_entry');actualP=C.local('propose_cut');code=tmp_path/'render-code.txt';code.write_bytes(b'explicit orchestration seam')
    def select(q):events.append('select');return actualD.select_main_section(q)
    def propose(*args):events.append('propose');return actualP.propose(*args)
    def boundary(path,cut):events.append('boundary');assert Path(path)==x.common['vocals'];return {'cut_frame':cut,'section_end_verified':False}
    def render(job,root,**kwargs):
        events.append('render');assert job['labelled_entry']['policy']=='labelled_main_section_entry_v2' and job['labelled_entry']['section_id']=='chorus_1'
        assert kwargs=={'review_policy':'reference_engineering','tail_policy':'legacy','grid_policy':'local_observed'}
        root=Path(root);export=root/'export';export.mkdir(parents=True);exports={}
        for name in ('full.wav','full.mp3'):
            p=export/name;p.write_bytes(('fake exported '+name).encode());exports[name]={**T.C.identity(p),'meter':{'true_peak_dbfs':-3.1}}
        result={'status':'rendered_engineering_candidate','single_uniform_gain_no_compression':True,'musical_acceptance':False,'professional_audio_review_passed':False,
            'reference_handoff':{'accepted':True,'policy':'declared_labelled_cut_eight_bar_reference_v1','status':'passed_declared_cut_construction'},'original_body_verified_frames':100,
            'labelled_entry':{'policy':'labelled_main_section_entry_v2','selected_section_id':'chorus_1'},'exports':exports,'cue':{'cue_source_frame':0},'donor':{'status':'estimated'}}
        T.put(export/'RESULT.json',result)
        if flags.get('input_mutation'):x.native['source'].write_bytes(b'changed original')
        return result
    modules={name:T.C.local(name) for name in ('launch','normalize','batch_render')}
    modules.update(labelled_entry=SimpleNamespace(__file__=actualD.__file__,select_main_section=select),propose_cut=SimpleNamespace(__file__=actualP.__file__,propose=propose),
        render_labelled=SimpleNamespace(__file__=str(code),boundary_measurement=boundary),runner=SimpleNamespace(__file__=str(code),render_saved=render))
    monkeypatch.setattr(C,'local',lambda name:modules[name])
    return x,paths,a,events,flags,lambda:C.render_saved_order(x.artifact,x.expected,paths['alignment'],paths['metric'],paths['normalization'],paths['reference'],tmp_path/'out-render',order=19)

def test_generic_chorus_first_entry_and_explicit_cut_use_one_render_and_keep_exports(tmp_path,monkeypatch):
    x,paths,a,events,flags,run=setup(tmp_path,monkeypatch);q=run()
    assert q['status']=='rendered_engineering_candidate' and events==['select','propose','boundary','render']
    job=T.C.read(tmp_path/'out-render/PRIVATE-LABELLED-JOB.json');assert job['labelled_entry']['section_id']=='chorus_1' and job['labelled_outro']['cut_frame']==8*44100
    assert x.cleanups==[True] and (tmp_path/'out-render/render/export/full.wav').exists() and not any(p.exists() for p in x.common.values())
    assert q['musical_acceptance'] is q['source_section_end_verified'] is False

def test_wrong_source_and_missing_third_chorus_refuse_without_render_or_EOF_fallback(tmp_path,monkeypatch):
    for fault in ('source','third'):
        root=tmp_path/fault;root.mkdir();x,paths,a,events,flags,run=setup(root,monkeypatch)
        if fault=='source':a['original_source']['sha256']='0'*64
        else:a['sections']=a['sections'][:2]
        T.put(paths['alignment'],a);q=run()
        assert q['status']=='generic_render_refused' and 'render' not in events and x.cleanups==[True] and x.native=={}

def test_fresh_normalization_mismatch_cannot_relabel_old_source_metadata(tmp_path,monkeypatch):
    x,paths,a,events,flags,run=setup(tmp_path,monkeypatch);x.flags['source_mismatch']=True;q=run()
    assert q['status']=='generic_render_refused' and 'render' not in events and x.cleanups==[True]

def test_final_input_mutation_overrides_render_success_and_preserves_candidate_files(tmp_path,monkeypatch):
    x,paths,a,events,flags,run=setup(tmp_path,monkeypatch);flags['input_mutation']=True;q=run()
    assert q['status']=='generic_render_refused' and q['phase']=='input_readback' and x.cleanups==[True]
    assert (tmp_path/'out-render/render/export/full.wav').exists() and q['all_observed_inputs_unchanged_before_cleanup'] is False


def test_pickup_release_is_explicit_forwarded_and_consumer_must_acknowledge(tmp_path,monkeypatch):
    x,paths,a,events,flags,run=setup(tmp_path,monkeypatch)
    module=C.local('runner');original=module.render_saved;seen=[]
    def render(job,root,**kwargs):
        seen.append(job['labelled_outro'].get('vocal_release'))
        result=original(job,root,**kwargs)
        result['labelled_outro']={'vocal_release':{'policy':'measured_next_context_pickup_release_v1'}}
        result['original_vocals_unity_through_cut']=False
        T.put(Path(root)/'export/RESULT.json',result);return result
    monkeypatch.setattr(module,'render_saved',render)
    q=C.render_saved_order(x.artifact,x.expected,paths['alignment'],paths['metric'],paths['normalization'],paths['reference'],
        tmp_path/'out-release',order=19,pickup_release=True)
    assert q['status']=='rendered_engineering_candidate' and seen==['measured_next_context_pickup_release_v1']
    assert T.C.read(tmp_path/'out-release/PRIVATE-LABELLED-JOB.json')['labelled_outro']['vocal_release']==seen[0]
    assert q['pickup_release_requested'] is True and q['musical_acceptance'] is False
    monkeypatch.setattr(module,'render_saved',original)
    refused=C.render_saved_order(x.artifact,x.expected,paths['alignment'],paths['metric'],paths['normalization'],paths['reference'],
        tmp_path/'missing-release-acknowledgement',order=19,pickup_release=True)
    assert refused['status']=='generic_render_refused' and refused['phase']=='render'
    with pytest.raises(ValueError):
        C.render_saved_order(x.artifact,x.expected,paths['alignment'],paths['metric'],paths['normalization'],paths['reference'],
            tmp_path/'invalid-release',order=19,pickup_release=1)
    assert not (tmp_path/'invalid-release').exists()
