"""Subsequent software control of genuine selection/packing/residual orchestration.

This is not part of the held first17-case packet. Catalogue, report predictions
and worker/model observations are explicit source-fixture fakes. The genuine
producer, component packing, accompaniment sum, admission and allocator run;
no model quality, natural label, renderer or customer acceptance is tested.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import time


def test_genuine_producer_uses_bound_learned_window_and_one_residual_call_per_source(tmp_path,monkeypatch):
    import numpy as np
    import soundfile as sf
    import djai.jobs as jobs
    import djai.voice_activity_query as queries
    from djai.prepared_set import natural_producer as P, intro_contract as C,authority as a
    from djai.prepared_set.natural_admission import ROLES
    from djai.mix_execution import ExecutionContext
    from djai.mix_request import prepare_mix_request
    from djai.automatic_analysis import POLICY
    helpers=Path(__file__).parent
    spec=importlib.util.spec_from_file_location('_producer_carriers',helpers/'controlled_sources.py')
    f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
    spec=importlib.util.spec_from_file_location('_explicit_fake_policy',helpers/'test_natural_execution.py')
    t=importlib.util.module_from_spec(spec);spec.loader.exec_module(t)
    originals=tmp_path/'originals';originals.mkdir();rows=f.make_sources(originals)[:2]
    request=prepare_mix_request([r['source']['path'] for r in rows],duration_seconds=75)
    checkpoint=f.save(tmp_path/'NOT-A-MODEL.json',{'software_only':True,'not_calibration':True})
    implementation=f.ref(P.__file__);catalogue=t.fake_catalogue(checkpoint)
    for method in catalogue['methods']:
        method.update(method_id=P.METHOD_IDS[method['role']],implementation_reference=implementation,
            applicability={'sample_rate_hz':['44100'],'frontend':['native_stereo_pcm_identity'],
                           'language':['unknown'],'content':['unclassified']})
        if method['role']=='native_bar_geometry':
            method['role_parameters']={'estimated_beat_unit':'quarter_note','estimated_meter_numerator':4,'estimated_meter_denominator':4}
    runtime=f.save(tmp_path/'NOT-A-RUNTIME.json',{'software_only':True})
    reports=[];closures=[]
    for row in rows:
        source=row['source'];duration=source['frames']/44100;times=[v/44100 for v in row['beats']]
        report={'schema_version':'0.2.0','source':{'sha256':source['sha256'],'duration_seconds':duration},
            'analysis':{'rhythm':{'status':'estimated','bpm':row['bpm'],'method':'software_original_prediction',
                'beats_seconds':times,'downbeats_seconds':times[::4],'checkpoint_sha256':checkpoint['sha256']},
                'timbre':{'frames':[]},'structure':{'boundary_candidates':[]},
                'lyrics':{'status':'complete','source_sha256':source['sha256'],'duration_seconds':duration,
                    'windows':[{'start_seconds':0.,'end_seconds':duration,'status':'unintelligible_or_uncertain',
                                'segments':[],'internal_skip_events':{'events':[]},'diagnostic_segments_omitted':0}]}},
            'processing':{'automatic_branches':[{'name':'stems','status':'complete','result_path':row['separation_reference']['path']}]}}
        learned=deepcopy(report['analysis']['rhythm'])
        learned.update(method='software_bound_learned_prediction',score_kind='uncalibrated_model')
        # Baseline has no matched eight-cycle window; positive preparation must
        # come entirely from the separately saved learned observation.
        report['analysis']['rhythm'].update(beats_seconds=[],downbeats_seconds=[],bpm=None,status='unavailable')
        artifact={'status':'complete','source_sha256':source['sha256'],'source_duration_seconds':duration,
            'duration_seconds':duration,'rhythm':learned,'model':checkpoint,
            'runtime_and_model_assets':[checkpoint,runtime],'configuration':{'cpu_threads':2,'max_source_seconds':1200},
            'implementation_fingerprint':'explicit_software_fixture','dual_logits_available':False,'musical_quality_verified':False}
        model_ref=f.save(tmp_path/('learned-'+str(len(reports))+'.json'),artifact)
        observation=deepcopy(learned);observation.update(source_sha256=source['sha256'],source_duration_seconds=duration,
            artifact_reference={k:model_ref[k] for k in ('path','sha256')},dual_logits_available=False,musical_quality_verified=False)
        report['analysis']['rhythm_model']=observation
        report['processing']['automatic_branches'].append({'name':'rhythm_model','status':'complete','result_path':model_ref['path']})
        reports.append(report)
        separation=json.loads(Path(row['separation_reference']['path']).read_bytes())
        refs=[f.ref(source['path']),row['separation_reference'],checkpoint,runtime,model_ref,*[f.ref(v['path']) for v in separation['stems']]]
        closures.append({'policy_version':POLICY,'full_music_understanding':False,'source_sha256':source['sha256'],
                         'dependencies':[{**a.reference(Path(v['path'])),'role':'software_control_original'} for v in refs]})
    began=time.monotonic();context=ExecutionContext(started_monotonic=began,deadline_monotonic=began+600,supervisor_guard=lambda:None)
    folder=tmp_path/'producer';folder.mkdir();calls=[];query_calls=[]
    def fixed_catalogue(reference):return deepcopy(catalogue),[C._proof(checkpoint),C._proof(implementation)]
    monkeypatch.setattr(P,'load_application_catalogue',fixed_catalogue)
    monkeypatch.setattr(P,'request_backend',lambda context:{**checkpoint,'capability':'software_no_backend_execution'})
    def controlled_worker(path,output_root,**kw):
        index=len(calls);assert index<2
        assert kw['module']=='djai.veracity_activity_worker' and kw['memory_mib']==3072
        assert 0<kw['timeout_seconds']<=(context.deadline-context.started-90)/(2-index)
        waveform,rate=sf.read(path,always_2d=True,dtype='float32')
        source=rows[index];first,last=source['beats'][0],source['beats'][32]
        separation=json.loads(Path(source['separation_reference']['path']).read_bytes())
        component=[sf.read(v['path'],always_2d=True,dtype='float64')[0][first:last] for v in separation['stems'] if v['name']!='vocals']
        expected=sum(component).astype(np.float32)
        assert rate==44100 and np.array_equal(waveform,expected)
        assert f.carrier(waveform[:,0],f.VOICES[index])<1e-6
        dest=Path(output_root);dest.mkdir();canonical=dest/'canonical-software-only.wav'
        sf.write(canonical,waveform[::2].mean(axis=1),22050,subtype='FLOAT')
        result={'status':'complete','source_sha256':f.ref(path)['sha256'],'result_path':str(dest/'voice-activity.json'),
            'canonical':f.ref(canonical),'supervision':{'cleanup_complete':True},
            'model':{'assets':{'dataset/jamendo/models/model_log_0mean/model.pt':checkpoint}},
            'raw_scores':[.1],'software_only_raw_artifact':True}
        f.save(dest/'voice-activity.json',result);f.save(dest/'job-status.json',{'status':'complete','cleanup_complete':True})
        calls.append({'input':f.ref(path),'grant':kw['timeout_seconds'],'result':deepcopy(result)})
        return result
    def controlled_query(artifact,**kw):
        assert artifact==calls[-1]['result'] and kw['source_sha256']==calls[-1]['input']['sha256']
        query_calls.append(deepcopy(kw))
        return {'observations':{'raw':{'max_on_intersected_display_bins':.1}},'unknown_requested_seconds':0,
                'software_only_query':True}
    monkeypatch.setattr(jobs,'run_worker',controlled_worker);monkeypatch.setattr(queries,'query_voice_activity',controlled_query)
    retained=[]
    def publish(path,value):row=a.publish(path,value);retained.append(row);return row
    original_reports=C._buffer(reports)
    result=P.produce(request,reports,closures,folder,context,checkpoint,guard=context.guard,publish=publish)
    assert C._buffer(reports)==original_reports
    assert result['new_worker_calls']==2 and result['prepared_entry_count']==2
    assert len(calls)==len(query_calls)==2 and result['natural_program']['status']=='planned_natural_program'
    assert result['natural_program']['ordered_track_ids']==[v['track_id'] for v in request['tracks']]
    for index,entry in enumerate(result['source_entries']):
        assert entry['learned_rhythm_artifact_reference']==reports[index]['analysis']['rhythm_model']['artifact_reference']
        assert reports[index]['analysis']['rhythm']['beats_seconds']==[]
        assert entry['canonical_boundary_frames']==rows[index]['beats'][0:33:4]
        assert entry['residual_input_reference']==calls[index]['input']
        assert entry['residual_artifact_reference']['path']==calls[index]['result']['result_path']
        assert entry['selected_window']['method_outputs']['instrumental_residual_quality']['input_reference']==entry['prepared_asset_reference']
        assert entry['selected_window']['method_outputs']['word_and_phrase_cut_quality']['full_selected_window_coverage'] is True
    assert all(v['result']['supervision']['cleanup_complete'] is True for v in calls)
    a.verify(retained+result['retained_transport_dependencies']);context.guard();context.verify_dependencies()
    assert not list(folder.rglob('mix.wav'))
