"""Private two-track create_mix through automatic reports, prepared entries and one render."""
from copy import deepcopy
import math
from pathlib import Path
import time
import uuid
from .reuse import load,source_epoch
from .next_engine.set_clock import build_set_clock
from .next_engine.decision_authority import bind_set_decision,unique_original_proofs
from .next_engine.component_deck import pack_intro_components,prepare_clock_asset,_receipt_proof
from .next_engine.render_set import render_set
from .word_clock import observe,require_safe
from .natural_profile import observe_natural_profile_requirements


def create_mix(paths,*,duration_seconds,output_root,execution_context,instructions=None,
                   test_control_provider=None,backend_reference=None,ordering_policy='input_order',
                   test_adapters=None,progress=None,_return_transport_owners=False):
    """No real eligible bar/stem provider exists; real observations refuse.

    Caller files, exact duration and optional words are normalized unchanged.
    This private entry never modifies the production default or public GUI/CLI.
    """
    if len(paths)!=2:raise ValueError('Prepared-entry create_mix requires exactly two original uploads.')
    native=time.monotonic;modules=load();C=modules['intro_contract'];a=modules['authority']
    code_proofs=source_epoch()
    from djai.mix_execution import ExecutionContext
    from djai.mix_request import prepare_mix_request
    from djai.automatic_analysis import analyze_automatic,write_json
    from djai.contracts import validate_report
    from djai import automatic_analysis as automatic_module,mix_request as request_module,contracts as report_module
    original_bindings=(analyze_automatic,write_json,prepare_mix_request,validate_report)
    if not isinstance(execution_context,ExecutionContext) or execution_context._launch is None:
        raise ValueError('All-set consumer requires one original typed whole-job launch.')
    context=execution_context;launch=context._launch
    original_context=(context.started,context.deadline,context.clock,context._supervisor_guard,context.memory_mib,context.available_floor_mib,launch)
    launch_bytes=C._buffer(launch[2]);closure_bytes=C._buffer(context._closures)
    if test_adapters is not None and getattr(test_adapters,'purpose',None)!='adjacent_set_TEST_optional_unavailable':
        raise ValueError('Only the explicit TEST fixture may suppress optional discovery.')
    provider=None
    if test_control_provider is not None:
        if getattr(test_control_provider,'purpose',None)!='independently_composed_TEST_only':raise ValueError('Real observations cannot activate TEST set media.')
        provider=getattr(test_control_provider,'resolve',None)
        if not callable(provider):raise ValueError('TEST set profile provider missing.')
    if progress is not None and not callable(progress):raise ValueError('Progress callback must be callable.')
    root=Path(output_root)
    if not root.is_absolute() or root.resolve()!=root or str(root)!=launch[2]['output_root']:
        raise ValueError('All-set output differs from the original worker root.')
    folder=root/('adjacent-set-'+uuid.uuid4().hex);folder.mkdir(exist_ok=False)
    proofs=[];c_proofs=[];sealed=[];output_owner=None;manifest_owner=None;sequence=0
    result={'schema':'adjacent-all-track-job-v1','status':'running','output_directory':str(folder),
        'manifest_path':str(folder/'result.json'),'production_activation':False,
        'automatic_eligibility':'unsupported','map_references':[],'automatic_closures':[],
        'all_uploaded_tracks_required':True,'limitations':['Inactive library control; all-set public subprocess route unverified.',
            'Automatic beat unit/meter/phrase/entry and natural vocal separation remain unqualified.']}

    def seal(value):sealed.append((value,C._buffer(value)))
    def pure():
        load();a.verify(code_proofs+proofs);C._verify(unique_original_proofs(c_proofs))
        if any(C._buffer(value)!=body for value,body in sealed):raise ValueError('Original all-set semantic authority changed.')
        current=(context.started,context.deadline,context.clock,context._supervisor_guard,context.memory_mib,context.available_floor_mib,context._launch)
        if current!=original_context or context._launch is not launch or C._buffer(launch[2])!=launch_bytes:
            raise ValueError('Original all-set launch/grant reset or mutation.')
        if C._buffer(context._closures)!=closure_bytes or context._fatal is not None:raise ValueError('Original all-set closure/fatal authority changed.')
        if original_bindings!=(automatic_module.analyze_automatic,automatic_module.write_json,request_module.prepare_mix_request,report_module.validate_report):
            raise ValueError('Original canonical all-set analysis/request/report bindings changed.')
        if provider is not None and (getattr(test_control_provider,'resolve')!=provider or getattr(test_control_provider,'purpose',None)!='independently_composed_TEST_only'):
            raise ValueError('Original TEST provider binding changed.')
    def guard():context.guard();context.verify_dependencies();pure()
    def publish(path,value):
        row=a.publish(path,value);proofs.append(row);return {k:row[k] for k in ('path','bytes','sha256')}
    def stage(name):
        nonlocal sequence
        guard();result['stage']=name;publish(folder/f'state-{sequence}.json',result);sequence+=1
        if progress is not None:progress(deepcopy(result))
        guard()
    try:
        guard();request=prepare_mix_request(paths,duration_seconds=duration_seconds,instructions=instructions)
        if [t['source_path'] for t in request['tracks']]!=launch[2]['paths']:raise ValueError('All-set normalized upload order differs from original launch.')
        seal(request);request_ref=publish(folder/'request.json',request);result['request_reference']=request_ref
        reports=[];budget=context.analysis_budget();stage('analyzing')
        for i,track in enumerate(request['tracks']):
            guard();report=analyze_automatic(Path(track['source_path']),output_root=folder/'analysis',budget=budget,
                remaining_tracks=len(request['tracks'])-i-1,adapters=test_adapters)
            validate_report(report)
            if report['source']['sha256']!=track['source_sha256'] or report['source']['path']!=track['source_path']:
                raise ValueError('Original all-set source/report mismatch.')
            closure=context.retain_analysis(report,source_path=Path(track['source_path']),owned_root=folder)
            closure_bytes=C._buffer(context._closures)
            path=folder/f'map-{track["track_id"]}.json';write_json(path,report);proof=a.reference(path);proofs.append(proof)
            result['map_references'].append({k:proof[k] for k in ('path','bytes','sha256')})
            result['automatic_closures'].append(deepcopy(closure));reports.append(report)
            seal(report);seal(closure);result['completed_analyses']=len(reports);stage('analyzing')
        natural=observe_natural_profile_requirements(request,reports);seal(natural)
        automatic={'schema':'adjacent-set-automatic-eligibility-v1','status':'unsupported',
            'request_sha256':request['request_sha256'],'track_ids':[t['track_id'] for t in request['tracks']],
            'original_report_sha256':[C._digest(r) for r in reports],
            'natural_profile_requirements':natural,'all_uploaded_tracks_required':True,'production_activation':False}
        seal(automatic)
        result['automatic_decision_reference']=publish(folder/'automatic-decision.json',automatic);seal(automatic)
        if provider is None or request['instructions']['text'].strip():
            result.update(status='unsupported',reason='Original real automatic authorities cannot qualify all eight-bar copies/entries and stem quality.')
        else:
            supplied=provider(deepcopy(request),deepcopy(reports),folder);guard();seal(supplied)
            tail=supplied.get('vocal_tail_authority')
            expected_sources=[{'path':t['source_path'],'bytes':t['source_bytes'],'sha256':t['source_sha256']} for t in request['tracks']]
            if tail is not None and (type(tail) is not dict or tail.get('source_references')!=expected_sources):
                raise ValueError('Original TEST vocal-tail observation source binding changed.')
            dry_known=(type(tail) is dict and tail.get('schema')=='instrumental-entry-vocal-tail-observation-v1'
                and tail.get('purpose')=='TEST_policy_observation_only' and tail.get('status')=='known_no_effects_TEST_only'
                and tail.get('wet_effects_invoked') is False and tail.get('unknown_must_refuse') is True)
            tail_decision={'schema':'instrumental-entry-vocal-tail-decision-v1',
                'status':'known_dry_TEST_only' if dry_known else 'unsupported',
                'request_reference':deepcopy(request_ref),'source_references':expected_sources,
                'observation':deepcopy(tail),'wet_effects_invoked':False,'natural_vocal_quality':'unknown',
                'production_activation':False}
            result['vocal_tail_decision_reference']=publish(folder/'vocal-tail-decision.json',tail_decision);seal(tail_decision)
            if not dry_known:
                result.update(status='unsupported',reason='Vocal tail authority is unknown; instrumental-entry acceptance requires explicit source-bound dry TEST authority.')
            else:
                profiles=supplied['profiles'];separations=supplied['separation_references'];entry_bars=supplied['entry_bar_indices']
                for profile in profiles:proofs.append(a.prove(profile['bar_profile_reference']))
                if len(profiles)!=len(request['tracks']) or len(separations)!=len(profiles) or len(entry_bars)!=len(profiles):raise ValueError('TEST provider omitted an uploaded track.')
                rows=[]
                for i,(track,profile,report) in enumerate(zip(request['tracks'],profiles,reports)):
                    source=profile['source_reference']
                    if source['path']!=track['source_path'] or source['sha256']!=track['source_sha256'] or C._digest(report)!=profile['report_semantic_sha256']:
                        raise ValueError('TEST profile changed full original report/source authority.')
                    window=C.resolve_intro_window(request,report,source_reference=source,
                        bar_profile_reference=profile['bar_profile_reference'],qualification_policy_reference=supplied['qualification_policy_reference'])
                    entry=modules['base_clock'].resolve_original_entry_window(profile,start_bar_index=entry_bars[i])
                    rows.append({'track_id':track['track_id'],'profile':deepcopy(profile),'report_reference':deepcopy(result['map_references'][i]),
                        'automatic_closure':deepcopy(result['automatic_closures'][i]),'intro_window':window,'entry_window':entry})
                inputs={'schema':'adjacent-set-clock-inputs-v1','purpose':'independently_composed_TEST_only',
                    'request_reference':request_ref,'tracks':rows,'target_frames':request['target_frames'],
                    'ordering_policy':ordering_policy,'mix_bars':supplied['mix_bars'],'clock_policy_reference':supplied['clock_policy_reference'],
                    'dj_policy_reference':supplied['dj_policy_reference']}
                input_ref=publish(folder/'clock-inputs.json',inputs);seal(inputs);decision=bind_set_decision(input_ref);clock=decision.snapshot()
                result['planning_reference']=publish(folder/'clock.json',clock);seal(clock)
                if clock['status']!='planned_TEST_set':result.update(status='unsupported',reason=clock['reason'])
                else:
                    protected=supplied.get('protected_source_intervals',{});words=observe(request,reports,clock,protected);require_safe(words);seal(words)
                    result['word_observation_reference']=publish(folder/'word-clock.json',words)
                    original_index={t['track_id']:i for i,t in enumerate(request['tracks'])};assets=[];asset_refs=[]
                    stage('rendering_TEST_set')
                    prepared_entries={};result['prepared_entry_references']=[]
                    from .prepared_entry import pack_reused_entry
                    def prepare_entry(i,window):
                        if i in prepared_entries:
                            saved_source,saved_window=prepared_entries[i]
                            if C._buffer(window)!=saved_window:raise ValueError('One source requested contradictory instrumental entries.')
                            return deepcopy(saved_source)
                        guard()
                        kind=supplied['entry_kinds'][i];generated=None;generated_ref=None
                        if kind=='generate_from_same_track_TEST':
                            generated=modules['generated_intro'].prepare_generated_intro(window,separation_reference=separations[i],destination=folder/f'intro-{i}.wav')
                            if generated['status']!='complete_test_control':raise ValueError('Real structural observations cannot activate a TEST generated intro.')
                            generated_ref={k:generated[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels')}
                            generated_ref.update(generated_intro_manifest_reference=publish(folder/f'intro-{i}.json',generated),window_sha256=window['window_sha256'])
                            source=pack_intro_components(generated_ref,folder/f'components-{i}.wav')
                        elif kind=='reuse_existing_clean_TEST':
                            source=pack_reused_entry(profiles[i]['source_reference'],window,folder/f'components-{i}.wav',separation_reference=separations[i])
                        else:raise ValueError('Unqualified entry mode.')
                        packed,pack_proof=C._read(source['component_manifest_reference'])
                        # Include unused first preparation in the same original dependency/final proof ledger.
                        c_proofs.extend(deepcopy(packed['retained_dependencies'])+[pack_proof])
                        seal(generated);seal(source);seal(packed)
                        prepared_entries[i]=(deepcopy(source),C._buffer(window))
                        result['prepared_entry_references'].append({'track_id':request['tracks'][i]['track_id'],
                            'entry_kind':kind,'prepared_bar_count':8,'original_source_reference':deepcopy(profiles[i]['source_reference']),
                            'generated_intro_manifest_reference':None if generated_ref is None else deepcopy(generated_ref['generated_intro_manifest_reference']),
                            'preparation_authorities':deepcopy(packed['retained_dependencies'])+[deepcopy(pack_proof)],
                            'component_manifest_reference':deepcopy(source['component_manifest_reference']),
                            'audible_occurrence_added':False})
                        guard();return source
                    # First-track preparation is reusable lineage only; its audible original event stays unchanged.
                    first_index=original_index[clock['ordered_track_ids'][0]]
                    prepare_entry(first_index,rows[first_index]['intro_window'])
                    for index,event in enumerate(clock['prepared_events']):
                        guard();i=original_index[event['logical_track_id']]
                        if event['asset_kind']=='generated_intro':
                            window=event['clock_inputs']['prepared_entry_bar_window']
                            source=prepare_entry(i,window)
                        else:source=profiles[i]['source_reference']
                        remaining=context.deadline-context.clock()
                        if not math.isfinite(remaining) or remaining<=0:raise TimeoutError('Original all-set allowance expired before preparation.')
                        backend=deepcopy(backend_reference);backend['execution_budget_seconds']=min(600.,remaining)
                        asset=prepare_clock_asset(source,folder/f'prepared-{index}.wav',event=deepcopy(event),backend_reference=backend,decision_authority=decision)
                        assets.append(asset);asset_refs.append(publish(folder/f'asset-{index}.json',asset));guard()
                    require_safe(observe(request,reports,clock,protected));rendered=render_set(clock,assets,folder/'mix.wav',decision_authority=decision)
                    candidates=[p for p in rendered['retained_dependencies'] if p['path']==rendered['path'] and p['sha256']==rendered['sha256']]
                    if len(candidates)!=1:raise ValueError('All-set renderer lost original output ownership.')
                    output_owner=deepcopy(candidates[0])
                    for row in rendered['retained_dependencies']:
                        now=C._proof(row) if row['bytes'] else _receipt_proof(Path(row['path']))
                        if C._buffer(now['physical'])!=C._buffer(row['physical']):raise ValueError('Original all-set render proof changed.')
                        c_proofs.append(now)
                    # Every full asset is saved separately, linked losslessly. The
                    # final result need not repeat each source ledger N times.
                    linked={k:deepcopy(v) for k,v in rendered.items() if k!='assets'};linked['asset_references']=asset_refs
                    render_ref=publish(folder/'render.json',linked);seal(linked)
                    result.update(status='complete_TEST_set',qualification='independently_composed_TEST_only',
                        rendered={**{k:rendered[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels','global_constant_attenuation')},
                            'manifest_reference':render_ref,'asset_references':asset_refs},
                        ordered_track_ids=clock['ordered_track_ids'],all_uploaded_tracks_required=True)
        result=__import__('json').loads(C._buffer(result));stage(result['status'])
        manifest_owner=a.publish(folder/'result.json',result);proofs.append(manifest_owner);seal(result)
        if progress is not None:progress(deepcopy(result))
        guard()
        if result['status']=='complete_TEST_set':require_safe(observe(request,reports,clock,protected))
        observed=context.clock();start=native()
        if isinstance(observed,bool) or not isinstance(observed,(int,float)) or not math.isfinite(observed):raise ValueError('Original final caller clock is invalid.')
        pure();elapsed=native()-start
        if not math.isfinite(elapsed) or elapsed<0 or observed+elapsed>=context.deadline:raise TimeoutError('Original all-set deadline expired during final proofs.')
        return (result,deepcopy(output_owner),deepcopy(manifest_owner)) if _return_transport_owners else result
    except BaseException as error:
        if output_owner is not None:a.remove_connection_owners({'output':output_owner,'manifest':None})
        if manifest_owner is not None:a.remove_owned(manifest_owner)
        try:a.publish(folder/'failed.json',{'schema':'adjacent-all-track-job-v1','status':'failed','accepted_render':None,
            'production_activation':False,'error':{'type':type(error).__name__,'message':str(error)[:2000]}})
        except BaseException as secondary:error.add_note('Failure record unavailable: '+str(secondary)[:1000])
        raise
