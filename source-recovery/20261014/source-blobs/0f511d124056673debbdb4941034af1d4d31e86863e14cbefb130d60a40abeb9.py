"""Software-only fake calibration exercises the real shared PCM path.

The fake catalogue/producer is installed by this fixture, outside request data.
These controls establish implementation behavior, never natural calibration,
actual model quality, customer-positive acceptance or production activation.
"""
from copy import deepcopy
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import time
import pytest


@pytest.fixture(scope='module')
def sources(tmp_path_factory):
    helper=Path(__file__).with_name('controlled_sources.py')
    spec=importlib.util.spec_from_file_location('_natural_fixed_carriers',helper)
    f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
    return f,f.make_sources(tmp_path_factory.mktemp('natural-software-originals'))


def fake_catalogue(ref):
    from djai.prepared_set.natural_admission import ROLES
    return {'schema':'application-natural-method-catalogue-v1','selected_by':'application_source_policy',
        'software_control_only':True,'methods':[{'role':role,'method_id':'software-'+role,
        'implementation_reference':ref,'model_reference':ref,'applicability':{'fixture_domain':['synthetic_carriers']},
        'maximum_error_probability':.02,'calibration':{'qualification_reference':ref,'protocol_reference':ref,
            'status':'independently_qualified_method_calibration','prediction_before_labels':True,
            'independent_unit':'original_recording','fitted_on_evaluation_labels':False,'bound_method':'fake_software_bound',
            'score_bins':[{'lower_inclusive':0.,'upper_exclusive':.5,'independent_recordings':100,
                          'role_failures':40,'one_sided_error_upper_bound':.5,'bound_method':'fake_software_bound'},
                         {'lower_inclusive':.5,'upper_exclusive':1.,'independent_recordings':100,
                          'role_failures':0,'one_sided_error_upper_bound':.01,'bound_method':'fake_software_bound'}]}}
        for role in ROLES]}


@pytest.fixture(scope='module')
def connected(sources,tmp_path_factory):
    import djai.mix_job as job
    import djai.prepared_set as prepared
    from djai.prepared_set import natural_producer,natural_render_contract as compiler
    from djai.prepared_set.natural_program import build_natural_program
    from djai.prepared_set.natural_execution import prepare_natural_components
    from djai.automatic_analysis import LocalAdapters
    from djai.mix_execution import ExecutionContext
    from djai.prepared_set.natural_admission import ROLES
    f,rows=sources; calls=[]; active={};outcomes={};start=time.monotonic()
    context=ExecutionContext(started_monotonic=start,deadline_monotonic=start+600,supervisor_guard=lambda:None)
    class Unavailable(LocalAdapters):
        def discover(self,branch):return None
    genuine_analysis=job.analyze_automatic
    def analyse(path,**kw):
        calls.append(str(Path(path).resolve()))
        return genuine_analysis(path,**kw,adapters=Unavailable())
    policy=f.save(tmp_path_factory.mktemp('software-policy')/'FAKE-CALIBRATION.json',{'software_only':True,'not_natural_evidence':True})
    catalogue=fake_catalogue(policy)
    def controlled_policy(ref):
        # Explicit fake app release, not a per-request qualified field.
        return deepcopy(catalogue),[prepared.C._proof(policy)]
    def produce(request,reports,closures,folder,ctx,reference,*,guard,publish):
        entries=[]
        for index,(track,report,closure,row) in enumerate(zip(request['tracks'],reports,closures,rows)):
            guard();source={k:row['source'][k] for k in ('path','bytes','sha256')};beats=row['beats'];boundaries=beats[8:41:4]
            entry={'track_id':track['track_id'],'source_reference':source,'report_semantic_sha256':prepared.C._digest(report),
                'canonical_source_reference':deepcopy(row['source']),'separation_reference':row['separation_reference'],
                'canonical_boundary_frames':boundaries,'prepared_asset_frames':boundaries[-1]-boundaries[0],
                'native_source_frames':row['source']['frames'],'original_pulse_frames':beats,
                'original_bar_pulse_indices':list(range(0,len(beats),4)),'selected_bar_pulse_indices':list(range(8,41,4)),
                'estimated_beat_unit':'quarter_note','estimated_meter':[4,4],'native_bpm_rational':[row['bpm'],1]}
            mapping={'source_reference':source,'mapping_kind':'same_original_native_pcm_file',
                'same_original_native_pcm_reference':row['source'],'native_frame_count':row['source']['frames'],
                'canonical_frame_count':row['source']['frames'],'canonical_encoded_sha256':source['sha256'],
                'native_origin_frame':0,'native_frames_per_canonical_frame':[1,1],'phase_offset_fitted':False}
            entry['native_coordinate_mapping']=mapping;entry['coordinate_mapping_reference']=publish(folder/f'mapping-{index}.json',mapping)
            # Fixture-owned separation leaves are added to an explicit fake
            # branch closure; original real analysis closures stay untouched.
            fake_closure=deepcopy(closure); separation=json.loads(Path(row['separation_reference']['path']).read_bytes())
            added=[row['separation_reference'],*[f.ref(stem['path']) for stem in separation['stems']]]
            for ref in added:fake_closure['dependencies'].append({**ref,'role':'software_control_separation'})
            packed=prepare_natural_components(entry,folder/f'entry-{index}.wav',fake_closure);entry['prepared_asset_reference']=packed
            outputs={role:{'method_id':'software-'+role,'status':'complete_original_method_output',
                'implementation_reference':policy,'model_reference':policy,'quality_score':.9,
                'applicability':{'fixture_domain':'synthetic_carriers'},'full_selected_window_coverage':True,
                'input_reference':packed if role=='instrumental_residual_quality' else source,
                'source_window_frames':[boundaries[0],boundaries[-1]]} for role in ROLES}
            entry['selected_window']={'method_outputs':outputs,'detected_word_crossings':0,
                'meter_phase_ambiguity':'resolved_by_calibrated_method','original_native_coordinate_mapping':'exact_observed_mapping'}
            entries.append(entry)
        backend={**f.ref('/usr/bin/rubberband'),'version':'3.1.2','capability':'rubberband_offline_timemap',
            'version_output_sha256':'905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80',
            'help_output_sha256':'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'}
        program=build_natural_program(request,entries,mix_bars=active['bars'],backend_reference=backend)
        for entry in entries:
            event=next(e for e in program['prepared_events'] if e['asset_kind']=='original' and e['logical_track_id']==entry['track_id'])
            bounds=[event['source_to_output_keyframes'][0]['source_frame'],event['source_to_output_keyframes'][-1]['source_frame']]
            entry['program_method_outputs']={role:{**deepcopy(entry['selected_window']['method_outputs'][role]),'source_window_frames':bounds}
                for role in ('native_bar_geometry','word_and_phrase_cut_quality')}
        return {'schema':'natural-prepared-entry-evidence-v1','purpose':'natural_observation_and_independent_qualification',
                'source_entries':entries,'natural_program':program,'software_calibration_only':True}
    original_loader=compiler.load_application_catalogue;original_producer=natural_producer.produce
    job.analyze_automatic=analyse;compiler.load_application_catalogue=controlled_policy;natural_producer.produce=produce
    def execute(bars):
        assert bars not in outcomes and len(outcomes)<3
        active['bars']=bars;before=len(calls)
        result=job.create_mix([row['source']['path'] for row in rows],duration_seconds=75,
            output_root=tmp_path_factory.mktemp('natural-software-'+str(bars)),execution_context=context)
        outcomes[bars]=result
        assert calls[before:]==[row['source']['path'] for row in rows]
        return result
    try:yield f,rows,execute,context
    finally:
        job.analyze_automatic=genuine_analysis;compiler.load_application_catalogue=original_loader;natural_producer.produce=original_producer
        context.guard();context.verify_dependencies()


@pytest.mark.parametrize('bars',(5,6,7))
def test_software_calibrated_natural_execution_full_set_pcm(connected,bars):
    import numpy as np
    import soundfile as sf
    f,rows,execute,context=connected;result=execute(bars)
    assert result['status']=='complete',result.get('error')
    assert result['qualification']=='application_calibrated_natural_estimate' and result['production_activation'] is False
    core=result['prepared_entry_policy'];clock=core['planning']['program']
    pcm,rate=sf.read(result['render']['path'],dtype='float64',always_2d=True)
    assert pcm.shape==(75*44100,2) and rate==44100 and np.isfinite(pcm).all()
    assert core['prepared_entry_count']==3 and core['completed_analyses']==3
    for index,entry in enumerate(core['planning']['source_entries']):
        audio,rate=sf.read(entry['prepared_asset_reference']['path'],always_2d=True)
        assert rate==44100 and audio.shape==(rows[index]['beats'][40]-rows[index]['beats'][8],6)
        assert f.carrier(audio[:,2],f.BASSES[index])>.01 and f.carrier(audio[:,4],f.OTHERS[index])>.02
        assert f.carrier(audio[:,0]+audio[:,2]+audio[:,4],f.VOICES[index])<1e-6
    originals=[event for event in clock['prepared_events'] if event['asset_kind']=='original']
    for index,edge in enumerate(clock['transitions']):
        common=Fraction(rows[index]['bpm']+rows[index+1]['bpm'],2)
        expected=[edge['output_start_frame']+round(Fraction(k*60*44100)/common) for k in range(4*bars+1)]
        assert edge['shared_beat_frames']==expected and edge['shared_bar_frames']==expected[::4]
        incoming=next(event for event in originals if event['logical_track_id']==edge['incoming_track_id'])
        assert incoming['output_start_frame']==edge['output_end_frame']
        assert incoming['phase_regions'][0]['phase']=='return'
        for beat in (bars,2*bars,3*bars):
            center=expected[beat];sample=pcm[center-22050:center+22050,0]
            assert f.carrier(sample,f.BASSES[index+1])>.001 and f.carrier(sample,f.OTHERS[index+1])>.002
    # Outgoing original vocals remain audible inside the same overlap where
    # the incoming copy is instrumental; incoming original starts at zero-out.
    for index,edge in enumerate(clock['transitions']):
        center=edge['shared_beat_frames'][bars]
        sample=pcm[center-22050:center+22050,0]
        assert f.carrier(sample,f.VOICES[index])>.002
        assert f.carrier(sample,f.VOICES[index+1])<.0005
    boundaries=sorted({event[k] for event in originals for k in ('output_start_frame','output_end_frame')})
    for first,last in zip(boundaries,boundaries[1:]):
        assert sum(event['output_start_frame']<=first and event['output_end_frame']>=last for event in originals)==1
        for center in range(first+44100,last-44100,44100):
            assert sum(f.carrier(pcm[center-22050:center+22050,0],voice)>.002 for voice in f.VOICES)<=1
    assert context.deadline==context.started+600


def test_unqualified_score_and_outside_applicability_cannot_admit(tmp_path):
    from djai.prepared_set.natural_admission import decide_role
    file=tmp_path/'fake.json';file.write_text('{}');from djai.prepared_set.component_deck import _ref
    ref=_ref(file);catalogue=fake_catalogue(ref);role='native_bar_geometry'
    output={'method_id':'software-'+role,'status':'complete_original_method_output','implementation_reference':ref,
        'model_reference':ref,'quality_score':.9,'full_selected_window_coverage':True,'applicability':{'fixture_domain':'unseen'}}
    assert decide_role(role,output,catalogue)['status']=='unqualified'
    output['applicability']['fixture_domain']='synthetic_carriers';output['quality_score']=.1
    assert decide_role(role,output,catalogue)['status']=='unqualified'
