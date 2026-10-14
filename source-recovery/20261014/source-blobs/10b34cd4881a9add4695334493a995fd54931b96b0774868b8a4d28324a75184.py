"""Application-owned window selection and actual derivative observations.

The current catalogue admits no methods. A calibrated source-policy release is
needed before this path spends a residual worker call or renders. Customers do
not submit approved windows, confidence labels, reference annotations or policy.
"""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
import math
from . import intro_contract as C, authority as a
from .natural_admission import load_application_catalogue,decide_role,evaluate_window
from .natural_roles import observe_reports,observe_words
from .natural_execution import prepare_natural_components
from .natural_program import build_natural_program

METHOD_IDS={'native_bar_geometry':'original-pulse-cycle-regularity-v1',
    'word_and_phrase_cut_quality':'original-word-coverage-and-positive-cut-v1',
    'instrumental_residual_quality':'original-full-window-veracity-residual-v1'}


def _method(catalogue,role):
    matches=[m for m in catalogue['methods'] if m['role']==role and m['method_id']==METHOD_IDS[role]]
    return matches[0] if len(matches)==1 else None


def _output(method,score,source,frames,domain,*,covered):
    """Raw score features only; the source-owned calibration owns error bounds."""
    return {'status':'complete_original_method_output','method_id':method['method_id'],
        'implementation_reference':deepcopy(method['implementation_reference']),
        'model_reference':deepcopy(method['model_reference']),'quality_score':score,
        'input_reference':deepcopy(source),'source_window_frames':frames,
        'applicability':domain,'full_selected_window_coverage':covered}


def _sum_components(source,destination,proofs):
    import numpy as np
    import soundfile as sf
    from .render_set import _reserve
    import os
    owners={}; destination=Path(destination); descriptor=None
    try:
        _reserve(destination,owners)
        descriptor=os.open(destination,os.O_RDONLY)
        first=os.fstat(descriptor)
        if (first.st_dev,first.st_ino,first.st_mode,first.st_nlink)!=owners[str(destination)][0]:
            raise ValueError('Original accompaniment descriptor changed.')
        with sf.SoundFile(source['path']) as reader,sf.SoundFile(destination,'w',samplerate=44100,
                channels=2,format='WAV',subtype='FLOAT') as writer:
            if (reader.frames,reader.samplerate,reader.channels)!=(source['frames'],44100,6):
                raise ValueError('Residual derivative is not the original full component entry.')
            for block in reader.blocks(blocksize=16384,dtype='float64',always_2d=True):
                summed=block[:,0:2]+block[:,2:4]+block[:,4:6]
                if not np.isfinite(summed).all() or np.max(np.abs(summed),initial=0)>1e6:
                    raise ValueError('Original accompaniment sum is nonfinite.')
                writer.write(summed)
            writer.flush()
        item=os.fstat(descriptor)
        final_writer=(item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns)
        row=a.reference(destination); identity,parents=owners[str(destination)]
        if row['physical'][:7]!=final_writer or row['physical'][:4]!=identity or row['physical'][-1]!=parents:
            raise ValueError('Original accompaniment writer changed.')
        C._verify(proofs)
        return {k:row[k] for k in ('path','bytes','sha256')},row
    except BaseException:
        for path,(identity,parents) in owners.items():a.remove_owned({'path':path,'identity':identity,'parents':parents})
        raise
    finally:
        if descriptor is not None:os.close(descriptor)


def produce(request,reports,closures,folder,context,catalogue_reference,*,guard,publish):
    observed=observe_reports(request,reports)
    catalogue,policy_proofs=load_application_catalogue(catalogue_reference)
    methods={role:_method(catalogue,role) for role in METHOD_IDS}
    if any(value is None for value in methods.values()):
        return observed
    # Concrete score producer code/model hashes must be application selected.
    code=C._proof({'path':str(Path(__file__).resolve()),'bytes':Path(__file__).stat().st_size,'sha256':C._file_hash(Path(__file__).resolve())})
    for method in methods.values():
        if any(method['implementation_reference'][k]!=code[k] for k in ('path','bytes','sha256')):
            raise ValueError('Installed natural score producer does not match its calibrated implementation.')
        C._proof(method['model_reference'])
    geometry_scope=methods['native_bar_geometry'].get('role_parameters',{})
    if geometry_scope!={'estimated_beat_unit':'quarter_note','estimated_meter_numerator':4,'estimated_meter_denominator':4}:
        return observed
    if request['instructions']['text'].strip():
        return {**observed,'status':'unsupported','refuse_playable_output':True,'reason':'Natural no-effect route does not interpret nonempty instructions.'}
    from .natural_learned_observation import select_learned_rhythm
    selected_rhythms=[]; learned_proofs=[]; learned_owners=[]
    for report,closure in zip(reports,closures):
        selected,proofs,owners=select_learned_rhythm(report,closure,
            checkpoint_sha256=methods['native_bar_geometry']['model_reference']['sha256'])
        if selected is None:return observed
        selected_rhythms.append(selected);learned_proofs.extend(proofs);learned_owners.extend(owners)
    observed=observe_reports(request,reports,rhythm_observations=selected_rhythms)
    entries=[]; actual_proofs=policy_proofs+[code]+learned_proofs; owned=list(learned_owners)
    observed['prepared_entry_count']=0;observed['derived_artifact_references']=[]
    observed['worker_attempts']=[]
    def incomplete():
        observed['retained_transport_dependencies']=deepcopy(owned)
        return observed
    for index,(track,report,closure,source_entry) in enumerate(zip(request['tracks'],reports,closures,observed['source_entries'])):
        guard(); source=source_entry['source_reference']
        # Initial positive scope is native stereo PCM at 44100. Compressed or
        # resampled files need the separately implemented decoded-coordinate
        # producer; existing two-file identity evidence is not generalized.
        import soundfile as sf
        header=sf.info(source['path'])
        if (header.samplerate!=44100 or header.channels!=2 or header.format not in ('WAV','WAVEX')
                or header.subtype not in ('PCM_16','PCM_24','PCM_32','FLOAT','DOUBLE')):
            return incomplete()
        canonical={**source,'frames':header.frames,'sample_rate_hz':44100,'channels':2}
        actual_proofs.append(C._source(canonical))
        rhythm=selected_rhythms[index]
        if rhythm.get('checkpoint_sha256')!=methods['native_bar_geometry']['model_reference']['sha256']:
            return incomplete()
        if not any(dep['sha256']==methods['word_and_phrase_cut_quality']['model_reference']['sha256'] for dep in closure['dependencies']):
            return incomplete()
        pulses=[round(v*44100) for v in rhythm['beats_seconds']]
        cycles=source_entry['role_observations']['geometry']['pulse_cycle_observation']
        bars=[v['pulse_index'] for v in cycles['downbeat_anchors'] if v['status']=='matched']
        domain={'sample_rate_hz':'44100','frontend':'native_stereo_pcm_identity',
                'language':'unknown','content':'unclassified'}
        candidates=[]
        for window in source_entry['role_observations']['candidate_windows']:
            geometry=window['geometry']; endpoints=[round(v*44100) for v in geometry['nine_observed_boundary_seconds']]
            try: indices=[pulses.index(v) for v in endpoints]
            except ValueError:continue
            if len(set(endpoints))!=9 or any(a>=b for a,b in zip(endpoints,endpoints[1:])):continue
            periods=[b-a for a,b in zip(pulses[indices[0]:indices[-1]],pulses[indices[0]+1:indices[-1]+1])]
            if not periods:continue
            # A descriptive regularity score, not estimated meter truth.
            score=max(0.,1-(max(periods)-min(periods))/(sum(periods)/len(periods)))
            words=window['word_observation']; span=(endpoints[-1]-endpoints[0])/44100
            word_score=min(1.,words['analyzed_decoder_window_seconds']/span)
            method_outputs={'native_bar_geometry':_output(methods['native_bar_geometry'],score,source,
                    [endpoints[0],endpoints[-1]],domain,covered=True),
                'word_and_phrase_cut_quality':_output(methods['word_and_phrase_cut_quality'],word_score,source,
                    [endpoints[0],endpoints[-1]],domain,covered=words['unknown_decoder_window_seconds']==0)}
            preliminary=[decide_role(role,method_outputs[role],catalogue) for role in method_outputs]
            if words['detected_crossings'] or any(v['status']!='estimated_role_admitted' for v in preliminary):continue
            candidates.append((sum(v['estimated_role_error_upper_bound'] for v in preliminary),endpoints[0],
                endpoints,indices,method_outputs,words))
        candidates=[v for v in candidates if all(b-a==4 for a,b in zip(v[3],v[3][1:]))]
        if not candidates:return incomplete()
        _,_,endpoints,indices,outputs,words=min(candidates,key=lambda v:(v[0],v[1]))
        periods=[b-a for a,b in zip(pulses[indices[0]:indices[-1]],pulses[indices[0]+1:indices[-1]+1])]
        branch=[r for r in report['processing']['automatic_branches'] if r['name']=='stems' and r['status']=='complete']
        if len(branch)!=1:return incomplete()
        dep=[r for r in closure['dependencies'] if r['path']==branch[0]['result_path']]
        if len(dep)!=1:return incomplete()
        separation_ref={k:dep[0][k] for k in ('path','bytes','sha256')}
        entry={'track_id':track['track_id'],'source_reference':source,'report_semantic_sha256':C._digest(report),
            'canonical_source_reference':canonical,'separation_reference':separation_ref,
            'learned_rhythm_artifact_reference':deepcopy(rhythm['artifact_reference']),
            'canonical_boundary_frames':endpoints,'prepared_asset_frames':endpoints[-1]-endpoints[0],
            'native_source_frames':header.frames,'original_pulse_frames':pulses,
            'original_bar_pulse_indices':bars,'selected_bar_pulse_indices':indices,
            'estimated_beat_unit':geometry_scope['estimated_beat_unit'],'estimated_meter':[4,4],
            'native_bpm_rational':[Fraction(60*44100*len(periods),sum(periods)).numerator,
                                   Fraction(60*44100*len(periods),sum(periods)).denominator]}
        # The source PCM is its own canonical reference, so these indices have
        # exact identity without inventing a decoder offset or musical phase.
        mapping={'source_reference':source,'native_frame_count':header.frames,'canonical_frame_count':header.frames,
            'mapping_kind':'same_original_native_pcm_file','canonical_encoded_sha256':source['sha256'],
            'same_original_native_pcm_reference':canonical,'native_origin_frame':0,
            'native_frames_per_canonical_frame':[1,1],'phase_offset_fitted':False,
            'scope':'same original PCM file; encoded identity, not a separate decoded-file comparison'}
        entry['native_coordinate_mapping']=mapping
        entry['coordinate_mapping_reference']=publish(folder/('native-identity-'+str(index)+'.json'),mapping)
        packed=prepare_natural_components(entry,folder/('natural-entry-'+str(index)+'.wav'),closure)
        entry['prepared_asset_reference']=packed
        manifest,mproof=C._read(packed['component_manifest_reference']);actual_proofs+=[mproof]+manifest['retained_dependencies']
        observed['prepared_entry_count']+=1
        observed['derived_artifact_references'].append(deepcopy(packed))
        owned.extend([a.reference(Path(packed['path'])),a.reference(Path(packed['component_manifest_reference']['path']))])
        guard(); summed,sum_owner=_sum_components(packed,folder/('natural-residual-input-'+str(index)+'.wav'),unique(actual_proofs))
        owned.append(sum_owner);observed['derived_artifact_references'].append(deepcopy(summed))
        from djai.jobs import run_worker
        allowance=(context.deadline-context.clock()-90)/(len(reports)-index)
        if not math.isfinite(allowance) or allowance<1:raise TimeoutError('Original remaining natural analysis allowance cannot launch residual worker.')
        guard()
        observed['new_worker_calls']+=1
        observed['worker_attempts'].append({'source_index':index,'input_reference':deepcopy(summed),'grant_seconds':min(600.,allowance)})
        voice=run_worker(Path(summed['path']),folder/('residual-worker-'+str(index)),
            module='djai.veracity_activity_worker',result_name='voice-activity.json',parameters={},
            timeout_seconds=min(600.,allowance),memory_mib=context.memory_mib)
        voice_ref=a.reference(Path(voice['result_path']))
        saved_voice,_=a.read(voice_ref)
        if C._buffer(saved_voice)!=C._buffer(voice) or voice.get('supervision',{}).get('cleanup_complete') is not True:
            raise ValueError('Original residual worker result/cleanup differs.')
        status_ref=a.reference(Path(voice['result_path']).parent/'job-status.json')
        status,_=a.read(status_ref)
        if status.get('status')!='complete' or status.get('cleanup_complete') is not True:
            raise ValueError('Residual worker supervision is incomplete.')
        owned.extend([voice_ref,status_ref,a.reference(Path(voice['canonical']['path']))])
        guard();a.verify(owned)
        from djai.voice_activity_query import query_voice_activity
        query=query_voice_activity(voice,source_sha256=summed['sha256'],start_seconds=0,
            end_seconds=(endpoints[-1]-endpoints[0])/44100)
        if (voice['model']['assets']['dataset/jamendo/models/model_log_0mean/model.pt']['sha256']
                !=methods['instrumental_residual_quality']['model_reference']['sha256']):
            raise ValueError('Actual residual checkpoint differs from calibrated method.')
        raw=query['observations']['raw']['max_on_intersected_display_bins']
        outputs['instrumental_residual_quality']=_output(methods['instrumental_residual_quality'],1-raw,packed,
            [endpoints[0],endpoints[-1]],domain,covered=query['unknown_requested_seconds']==0)
        selected={'method_outputs':outputs,'detected_word_crossings':words['detected_crossings'],
            'meter_phase_ambiguity':'resolved_by_calibrated_method','original_native_coordinate_mapping':'exact_observed_mapping'}
        entry['selected_window']=selected;entry['residual_query']=query
        entry['residual_input_reference']=summed;entry['residual_artifact_reference']=voice_ref
        if evaluate_window(selected,catalogue)['status']!='estimated_musical_roles_admitted':return incomplete()
        entries.append(entry)
    backend=request_backend(context)
    program=None
    for count in range(8,3,-1):
        candidate=build_natural_program(request,entries,mix_bars=count,backend_reference=backend)
        program=candidate
        if candidate['status']!='unsupported':break
    # Complete used-source coverage is separate from the incoming window.
    if program['status']!='unsupported':
        for entry,report in zip(entries,reports):
            event=next(e for e in program['prepared_events'] if e['asset_kind']=='original' and e['logical_track_id']==entry['track_id'])
            first,last=event['source_to_output_keyframes'][0]['source_frame'],event['source_to_output_keyframes'][-1]['source_frame']
            word=observe_words(report,first/44100,last/44100)
            pulse=[v for v in entry['original_pulse_frames'] if first<=v<=last]
            differences=[b-a for a,b in zip(pulse,pulse[1:])]
            full_score=max(0.,1-(max(differences)-min(differences))/(sum(differences)/len(differences))) if differences else 0.
            full_geometry_covered=(len(pulse)>=2 and all(entry['original_pulse_frames'][v] in pulse for v in entry['original_bar_pulse_indices'] if first<=entry['original_pulse_frames'][v]<=last))
            entry['program_method_outputs']={
                'native_bar_geometry':_output(methods['native_bar_geometry'],full_score,entry['source_reference'],[first,last],domain,covered=full_geometry_covered),
                'word_and_phrase_cut_quality':_output(methods['word_and_phrase_cut_quality'],min(1.,word['analyzed_decoder_window_seconds']/((last-first)/44100)),entry['source_reference'],[first,last],domain,covered=word['unknown_decoder_window_seconds']==0)}
            if word['detected_crossings'] or any(decide_role(role,out,catalogue)['status']!='estimated_role_admitted' for role,out in entry['program_method_outputs'].items()):
                return incomplete()
    if program['status']=='unsupported':return {**incomplete(),'status':'unsupported','refuse_playable_output':True,'reason':program['reason']}
    guard();a.verify(owned);C._verify(unique(actual_proofs))
    return {**observed,'source_entries':entries,'natural_program':program,'retained_transport_dependencies':deepcopy(owned)}


def unique(rows):
    from .decision_authority import unique_original_proofs
    return unique_original_proofs(rows)


def request_backend(context):
    from .component_deck import BACKEND_SHA256,VERSION_SHA256,HELP_SHA256
    path=Path('/usr/bin/rubberband');proof=C._proof({'path':str(path),'bytes':path.stat().st_size,'sha256':BACKEND_SHA256})
    return {k:proof[k] for k in ('path','bytes','sha256')}|{'version':'3.1.2',
        'version_output_sha256':VERSION_SHA256,'help_output_sha256':HELP_SHA256,'capability':'rubberband_offline_timemap'}
