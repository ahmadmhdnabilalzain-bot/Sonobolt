"""Genuine automatic analysis, estimated local clock, R3 and global render."""
from copy import deepcopy
import math
from pathlib import Path
import time
import uuid
from . import authority as a
from .reuse import load
from .clock_authority import rebuild_clock,verify_assets


def create_local_mix(paths,*,duration_seconds,instructions=None,output_root,execution_context):
    from djai.mix_execution import ExecutionContext
    from djai.mix_request import prepare_mix_request
    from djai.automatic_analysis import analyze_automatic,write_json
    from djai.contracts import validate_report
    from djai import automatic_analysis as automatic,contracts,mix_request
    from .backend import prepare_variable_deck
    from .scheduled_backend import render_scheduled_plan
    from .native_admission import verify_native_authority
    from .clock.word_projection import observe_local_words,require_safe
    import soundfile as sf
    if not isinstance(execution_context,ExecutionContext) or execution_context._launch is None:
        raise ValueError('Local tempo requires the original typed controller grant.')
    context=execution_context;C=load();native=time.monotonic
    launch=context._launch;original_context=(context.started,context.deadline,context.clock,context._supervisor_guard,
        context.memory_mib,context.available_floor_mib,launch)
    launch_bytes=a.encoded(launch[2]);closure_bytes=a.encoded(context._closures)
    bindings=(analyze_automatic,write_json,validate_report,prepare_mix_request)
    source_proofs=a.verify_origin();proofs=[];sealed=[];assets=[];owners={'output':None,'manifest':None}
    grid_refs=deepcopy(launch[2]['local_connection']['grid_model_references'])
    if not isinstance(grid_refs,list) or len(grid_refs)!=2:
        raise ValueError('Both prepublished model references are required.')
    for grid_ref in grid_refs:proofs.append(a.prove(grid_ref))
    root=Path(output_root)
    if not root.is_absolute() or root.resolve()!=root or str(root)!=launch[2]['output_root']:
        raise ValueError('Local tempo output root differs from original grant.')
    folder=root/('local-tempo-'+uuid.uuid4().hex);folder.mkdir(exist_ok=False)
    result={'schema':'original-source-local-tempo-job-v1','status':'running','manifest_path':str(folder/'result.json'),
        'production_activation':False,'qualification':'estimated_pulse_technical_execution_only','map_references':[],
        'automatic_closures':[],'music_quality':'unknown','meter':'unknown','phrase':'unknown','generated_intro':False,
        'all_uploaded_tracks_required':True}
    def seal(value):sealed.append((value,a.encoded(value)))
    seal(grid_refs)
    def pure():
        a.verify(source_proofs+proofs)
        for asset in assets:verify_native_authority(asset['native_runtime_authority'])
        now=(context.started,context.deadline,context.clock,context._supervisor_guard,context.memory_mib,context.available_floor_mib,context._launch)
        if now!=original_context or context._launch is not launch or a.encoded(launch[2])!=launch_bytes:
            raise ValueError('Original controller grant or typed launch changed.')
        if context._fatal is not None or a.encoded(context._closures)!=closure_bytes:
            raise ValueError('Original automatic closure or fatal authority changed.')
        if bindings!=(automatic.analyze_automatic,automatic.write_json,contracts.validate_report,mix_request.prepare_mix_request):
            raise ValueError('Original automatic/request/report functions changed.')
        if any(a.encoded(value)!=body for value,body in sealed):raise ValueError('Original semantic authority changed.')
    def guard():context.guard();context.verify_dependencies();pure()
    def publish(path,value):
        row=a.publish(path,value);proofs.append(row);return row
    def words(plan,reports,request):
        return observe_local_words(request,reports,plan,master_fade_in_frames=min(441,request['target_frames']//4),
            master_fade_out_frames=min(4410,request['target_frames']//4))
    try:
        guard();request=prepare_mix_request(paths,duration_seconds=duration_seconds,instructions=instructions)
        if len(request['tracks'])!=2 or [t['source_path'] for t in request['tracks']]!=launch[2]['paths']:
            raise ValueError('This route requires exactly two original uploads unchanged.')
        seal(request);result['request_reference']=publish(folder/'request.json',request)
        reports=[];budget=context.analysis_budget()
        for i,track in enumerate(request['tracks']):
            guard();report=analyze_automatic(Path(track['source_path']),output_root=folder/'analysis',budget=budget,remaining_tracks=1-i)
            validate_report(report)
            if report['source']['sha256']!=track['source_sha256'] or report['source']['path']!=track['source_path']:
                raise ValueError('Automatic report differs from original upload.')
            closure=context.retain_analysis(report,source_path=Path(track['source_path']),owned_root=folder)
            closure_bytes=a.encoded(context._closures)
            path=folder/('map-'+track['track_id']+'.json')
            result['map_references'].append(publish(path,report))
            result['automatic_closures'].append(deepcopy(closure));reports.append(report);seal(report);seal(closure)
        source_references=[];unsupported=None
        for track in request['tracks']:
            original=a.reference(Path(track['source_path']));proofs.append(original)
            header=sf.info(original['path'])
            if (header.format not in ('WAV','WAVEX') or header.samplerate!=44100 or header.channels!=2
                    or header.subtype not in ('PCM_U8','PCM_16','PCM_24','PCM_32','FLOAT','DOUBLE')):
                unsupported='Original-source local clock currently supports native stereo44100 PCM only.';break
            row={k:original[k] for k in ('path','bytes','sha256')}
            row.update(frames=header.frames,sample_rate_hz=header.samplerate,channels=header.channels,subtype=header.subtype)
            source_references.append(row);a.prove(original)
        guard()
        if request['instructions']['text'].strip():unsupported='Instruction compliance is not activated for the local-tempo route.'
        if unsupported:
            result.update(status='unsupported',reason=unsupported)
        else:
            contract_proofs=[C._proof({k:r[k] for k in ('path','bytes','sha256')}) for r in source_proofs+proofs]
            inputs={'schema':'original-source-local-clock-inputs-v1','request_reference':result['request_reference'],
                'report_references':result['map_references'],'source_references':source_references,
                'grid_model_references':grid_refs,
                'original_closures':result['automatic_closures'],'original_contract_proofs':contract_proofs}
            input_ref=publish(folder/'clock-inputs.json',inputs);seal(inputs)
            clock=rebuild_clock(input_ref);seal(clock);result['planning_reference']=publish(folder/'clock.json',clock)
            if clock['status']!='planned_estimated_pulse_clock':result.update(status='unsupported',reason=clock['reason'])
            else:
                original_words=words(clock,reports,request);require_safe(original_words);seal(original_words)
                result['word_observation_reference']=publish(folder/'word-observation.json',original_words)
                backend,_=a.read(a.reference(a.HERE/'NATIVE-BACKEND.json'))
                for i,event in enumerate(clock['prepared_events']):
                    guard();remaining=context.deadline-context.clock()
                    if not math.isfinite(remaining) or remaining<=0:raise TimeoutError('Original grant expired before native preparation.')
                    current_backend=deepcopy(backend);current_backend['execution_budget_seconds']=min(600.,remaining)
                    asset=prepare_variable_deck(source_references[i],folder/f'prepared-{i}.wav',event=deepcopy(event),backend_reference=current_backend)
                    assets.append(asset);seal(asset);publish(folder/f'asset-{i}.json',asset)
                verify_assets(clock,assets,request=request,reports=reports,original_observation=original_words);guard();require_safe(words(clock,reports,request))
                render_plan={'plan_schema_version':'scheduled-performance-plan-v1','sample_rate_hz':44100,
                    'target_frames':request['target_frames'],'request_sha256':request['request_sha256'],
                    'master_fade_in_frames':min(441,request['target_frames']//4),'master_fade_out_frames':min(4410,request['target_frames']//4),
                    'tracks':[{'track_id':e['logical_track_id'],'source_path':asset['path'],'source_sha256':asset['sha256'],
                        'source_start_seconds':0.,'tempo_multiplier':1.,'start_frame':e['output_start_frame'],
                        'frames':e['output_end_frame']-e['output_start_frame']} for e,asset in zip(clock['prepared_events'],assets)],
                    'transitions':[{**clock['transition'],'technique':'bass_exchange'}]}
                seal(render_plan);result['render_plan_reference']=publish(folder/'render-plan.json',render_plan)
                rendered=render_scheduled_plan(render_plan,folder/'render');owners['output']=rendered['original_output_owner']
                output=a.prove(owners['output']);proofs.append(output)
                if (rendered['status']!='complete' or rendered['frames']!=request['target_frames'] or rendered['gain_application_count']!=1
                        or rendered['plan_sha256']!=C._digest(render_plan) or output['sha256']!=rendered['output_sha256']):
                    raise ValueError('Original local-clock assets lost exact global execution.')
                require_safe(words(clock,reports,request));verify_assets(clock,assets,request=request,reports=reports,original_observation=original_words)
                result['asset_references']=[a.reference(folder/f'asset-{i}.json') for i in range(2)]
                result['rendered']=rendered;seal(rendered);result['status']='complete_estimated_pulse_clock'
        owners['manifest']=publish(folder/'result.json',result);seal(result)
        # Finish every observer before the final full original-byte pass.
        guard()
        if result['status']=='complete_estimated_pulse_clock':verify_assets(clock,assets,request=request,reports=reports,original_observation=original_words);require_safe(words(clock,reports,request))
        observed=context.clock();start=native()
        if isinstance(observed,bool) or not isinstance(observed,(int,float)) or not math.isfinite(observed):raise ValueError('Final original clock invalid.')
        context._verify_dependencies_files();pure();elapsed=native()-start
        if not math.isfinite(elapsed) or elapsed<0 or observed+elapsed>=context.deadline:raise TimeoutError('Original local mix allowance expired during final proof.')
        return result,owners
    except BaseException:
        a.remove_connection_owners(owners)
        raise
