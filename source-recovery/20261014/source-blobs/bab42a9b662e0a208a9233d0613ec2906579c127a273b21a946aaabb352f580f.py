"""Inactive internal connection from real automatic maps to an intro consumer.

Default create_mix calls the canonical customer core. The separate opt-in entry
does not add a customer checkbox, detector, CLI route or public qualification.
"""
from copy import deepcopy
import math
import os
from pathlib import Path
import time
import uuid

from .decision import buffer, digest, decide
from .reuse import load, ROOT, HERE
from .word_clock import observe, require_safe


def create_mix(paths, *, duration_seconds, output_root, instructions=None,
               progress=None, execution_context=None):
    """Preserve the existing default behavior and instruction contract exactly."""
    from djai.mix_job import create_mix as canonical
    return canonical(paths,duration_seconds=duration_seconds,output_root=output_root,
        instructions=instructions,progress=progress,execution_context=execution_context)


def create_generated_intro_mix(paths, *, duration_seconds, output_root,
                               execution_context, instructions=None, progress=None,
                               test_control_provider=None, backend_reference=None, _test_adapters=None, _return_transport_owners=False):
    """Use original files/duration through automatic analysis and durable decision.

    No real eligible producer is installed. With no TEST provider this persists
    unsupported automatic evidence and produces no playable output. Explicit
    TEST-only composition evidence can exercise the actual v3 clock/DSP route.
    """
    native_clock=time.monotonic
    from djai.mix_execution import ExecutionContext
    from djai.mix_request import prepare_mix_request
    from djai.automatic_analysis import analyze_automatic, write_json
    from djai.contracts import validate_report
    from djai import automatic_analysis as automatic_module, mix_request as request_module, contracts as report_module
    if not isinstance(execution_context,ExecutionContext) or execution_context._launch is None:
        raise ValueError('Intro connection requires the original genuine whole-job context.')
    if progress is not None and not callable(progress):
        raise ValueError('Progress callback must be callable.')
    if _test_adapters is not None and getattr(_test_adapters,'purpose',None)!='subprocess_known_composition_TEST_only':
        raise ValueError('Only the explicit subprocess TEST adapter may suppress optional discovery.')
    context=execution_context; modules=load()
    contract=modules['intro_contract']; helper=modules['customer_mix']
    proofs=helper._context_files(context)
    for row in __import__('json').loads((HERE/'REUSE-PINS.json').read_bytes())['files']:
        proofs.append(contract._proof({**row,'path':str(ROOT/row['path'])}))
    for path in list(HERE.glob('*.py'))+[HERE/'REUSE-PINS.json']:
        proofs.append(contract._proof({'path':str(path),'bytes':path.stat().st_size,
                                      'sha256':contract._file_hash(path)}))
    original_context=(context.started,context.deadline,context.memory_mib,context.available_floor_mib,
                      context.clock,context._supervisor_guard,context._launch)
    original_launch=buffer(context._launch[2]); closure_bytes=buffer(context._closures)
    bindings=(analyze_automatic,write_json,prepare_mix_request,validate_report)
    provider_binding=None
    if test_control_provider is not None:
        if getattr(test_control_provider,'purpose',None)!='independently_composed_TEST_only':
            raise ValueError('Only a separately labeled TEST control may use the unqualified renderer.')
        provider_binding=getattr(test_control_provider,'resolve',None)
        if not callable(provider_binding):
            raise ValueError('Explicit TEST control requires a resolver.')
    root=Path(output_root)
    if not root.is_absolute() or root.resolve()!=root or str(root)!=context._launch[2]['output_root']:
        raise ValueError('Output root differs from the original grant-owned worker root.')
    folder=root/('intro-connection-'+uuid.uuid4().hex);folder.mkdir(parents=True,exist_ok=False)
    result={'schema':'automatic-intro-connection-job-v1','status':'running','stage':'preparing',
        'output_directory':str(folder),'manifest_path':str(folder/'result.json'),
        'map_references':[],'automatic_closures':[],'all_uploaded_tracks_required':True,
        'production_activation':False,'qualification':'unknown'}
    sealed={};sequence=0; output_owner=None;manifest_owner=None
    def seal(name,value):
        sealed[name]=(value,buffer(value))
    def pure_verify():
        load();contract._verify(proofs)
        if any(buffer(value)!=raw for value,raw in sealed.values()):
            raise ValueError('Original request/report/decision/clock/result buffer changed.')
        current=(context.started,context.deadline,context.memory_mib,context.available_floor_mib,
                 context.clock,context._supervisor_guard,context._launch)
        if current!=original_context or context._launch is not original_context[-1]:
            raise ValueError('Original context identity changed.')
        if buffer(context._launch[2])!=original_launch or buffer(context._closures)!=closure_bytes or context._fatal is not None:
            raise ValueError('Original launch or automatic closures changed.')
        if bindings!=(automatic_module.analyze_automatic,automatic_module.write_json,
                      request_module.prepare_mix_request,report_module.validate_report):
            raise ValueError('Original pipeline function bindings changed.')
    def stage(name):
        nonlocal sequence
        context.guard();context.verify_dependencies();pure_verify()
        result['stage']=name
        helper._publish(folder/('state-'+str(sequence)+'.json'),result,proofs);sequence+=1
        if progress is not None:progress(deepcopy(result))
        context.guard();context.verify_dependencies();pure_verify()
    def publish(path,value):
        nonlocal manifest_owner
        if path==folder/'result.json':
            payload=buffer(value)
            if len(payload)>16*1024**2:raise ValueError('Final result exceeds the unchanged JSON cap.')
            parents=tuple((str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in path.parents)
            if any(p.resolve()!=p or p.is_symlink() for p in path.parents):
                raise ValueError('Final result ancestor is indirect.')
            with path.open('xb') as handle:
                stamp=os.fstat(handle.fileno())
                # Capture the original descriptor before any write/readback.
                manifest_owner={'path':str(path),'identity':(stamp.st_dev,stamp.st_ino,stamp.st_mode),
                                'nlink':stamp.st_nlink,'parents':parents}
                handle.write(payload);handle.flush();os.fsync(handle.fileno())
            reference={'path':str(path),'bytes':len(payload),'sha256':digest_bytes(payload)}
            proof=contract._proof(reference)
            now=path.lstat()
            if ((now.st_dev,now.st_ino,now.st_mode)!=manifest_owner['identity'] or now.st_nlink!=manifest_owner['nlink']
                    or tuple((str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in path.parents)!=parents):
                raise ValueError('Final result descriptor or original ancestors changed.')
            proofs.append(proof)
            return reference,manifest_owner
        return helper._publish(path,value,proofs)
    def digest_bytes(value):
        import hashlib
        return hashlib.sha256(value).hexdigest()
    try:
        context.guard();context.verify_dependencies();pure_verify()
        request=prepare_mix_request(paths,duration_seconds=duration_seconds,instructions=instructions)
        if [t['source_path'] for t in request['tracks']]!=context._launch[2]['paths']:
            raise ValueError('Normalized source order differs from the original grant.')
        seal('request',request)
        result['request_reference'],_=publish(folder/'request.json',request)
        for track in request['tracks']:
            proofs.append(contract._proof({'path':track['source_path'],'bytes':track['source_bytes'],
                                           'sha256':track['source_sha256']}))
        stage('analyzing')
        reports=[];closures=[];budget=context.analysis_budget()
        for index,track in enumerate(request['tracks']):
            context.guard();pure_verify()
            report=analyze_automatic(Path(track['source_path']),output_root=folder/'analysis',
                budget=budget,remaining_tracks=len(request['tracks'])-index-1,adapters=_test_adapters)
            validate_report(report)
            if (report['source']['sha256']!=track['source_sha256'] or report['source']['path']!=track['source_path']
                    or abs(report['source']['duration_seconds']-track['source_header']['duration_seconds'])>.1):
                raise ValueError('Full automatic report differs from original source/time.')
            closure=context.retain_analysis(report,source_path=Path(track['source_path']),owned_root=folder)
            closure_bytes=buffer(context._closures)
            for row in closure['dependencies']:proofs.append(contract._proof(row))
            # Same lossless compact writer and cap as canonical automatic maps.
            path=folder/('map-'+track['track_id']+'.json');write_json(path,report)
            reference={'path':str(path),'bytes':path.stat().st_size,'sha256':contract._file_hash(path)}
            proofs.append(contract._proof(reference))
            reports.append(report);closures.append(closure)
            result['map_references'].append(reference);result['automatic_closures'].append(deepcopy(closure))
            seal('report-'+str(index),report);seal('closure-'+str(index),closure)
            result['completed_analyses']=len(reports);stage('analyzing')
        decision=decide(request,reports,closures);seal('automatic-decision',decision)
        result['automatic_decision_reference'],_=publish(folder/'automatic-decision.json',decision)
        if provider_binding is None or len(request['tracks'])!=2 or request['instructions']['text'].strip():
            result.update(status='unsupported',qualification='unknown',reason=decision['unknown_reasons'])
        else:
            supplied=provider_binding(deepcopy(request),deepcopy(reports),folder)
            context.guard();context.verify_dependencies();pure_verify()
            if (getattr(test_control_provider,'purpose',None)!='independently_composed_TEST_only'
                    or getattr(test_control_provider,'resolve')!=provider_binding):
                raise ValueError('Original TEST provider binding changed.')
            profiles=[supplied['outgoing_profile'],supplied['incoming_profile']]
            for track,report,profile in zip(request['tracks'],reports,profiles):
                source=profile['source_reference']
                if (source['path']!=track['source_path'] or source['sha256']!=track['source_sha256']
                        or source['bytes']!=track['source_bytes'] or profile['report_semantic_sha256']!=digest(report)):
                    raise ValueError('TEST profile differs from complete original automatic map.')
            seal('test-inputs',supplied)
            window=contract.resolve_intro_window(request,reports[1],source_reference=profiles[1]['source_reference'],
                bar_profile_reference=profiles[1]['bar_profile_reference'],
                qualification_policy_reference=supplied['qualification_policy_reference'])
            entry=modules['clock_plan'].resolve_original_entry_window(profiles[1],start_bar_index=supplied['entry_bar_index'])
            if window['status']!='test_only_eligible' or entry['status']!='test_only_supported_entry':
                result.update(status='unsupported',reason=window.get('reason',entry.get('reason')),qualification='TEST_only_unknown')
            else:
                clock=modules['clock_plan'].build_connected_pair_clock(*profiles,target_frames=request['target_frames'],
                    intro_bar_window=window,original_entry_window=entry,
                    clock_policy_reference=supplied['clock_policy_reference'],dj_policy_reference=supplied['dj_policy_reference'])
                if clock['status']!='planned_test_clock':
                    result.update(status='unsupported',reason=clock['reason'],qualification='TEST_only_unknown')
                else:
                    seal('clock',clock)
                    test_decision={'schema':'test-only-generated-intro-decision-v1',
                        'scope':'independently_composed_TEST_only','status':'eligible_control_only',
                        'request_sha256':request['request_sha256'],'automatic_decision_sha256':digest(decision),
                        'original_report_sha256':[digest(report) for report in reports],
                        'clock_sha256':digest(clock),'intro_window':window,'original_entry_window':entry,
                        'real_stem_quality':'unknown','production_activation':False}
                    seal('test-decision',test_decision)
                    result['test_decision_reference'],_=publish(folder/'test-decision.json',test_decision)
                    word_observation=observe(request,reports,clock);require_safe(word_observation);seal('words',word_observation)
                    result['word_observation_reference'],_=publish(folder/'word-clock.json',word_observation)
                    result['planning_reference'],_=publish(folder/'planning.json',clock)
                    stage('rendering_TEST_control')
                    generated=modules['generated_intro'].prepare_generated_intro(window,
                        separation_reference=supplied['separation_reference'],destination=folder/'intro.wav')
                    # This immutable consumer accepts only owned aligned TEST
                    # stems. Real structural observations cannot enter this route.
                    if generated['status']!='complete_test_control':
                        raise ValueError('Real structural stem observations cannot become TEST media.')
                    manifest,_=publish(folder/'intro.json',generated)
                    generated_ref={**{k:generated[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels')},
                        'generated_intro_manifest_reference':manifest,'window_sha256':window['window_sha256']}
                    components=modules['component_deck'].pack_intro_components(generated_ref,folder/'components.wav')
                    assets=[]
                    for index,(event,reference) in enumerate(zip(clock['prepared_events'],
                            (profiles[0]['source_reference'],components,profiles[1]['source_reference']))):
                        context.guard();context.verify_dependencies();pure_verify()
                        remaining=original_context[1]-context.clock()
                        if not math.isfinite(remaining) or remaining<=0:raise TimeoutError('Original deadline expired.')
                        backend=deepcopy(backend_reference);backend['execution_budget_seconds']=min(600.,remaining)
                        assets.append(modules['component_deck'].prepare_clock_asset(reference,folder/f'prepared-{index}.wav',
                            event=deepcopy(event),backend_reference=backend))
                    rendered=modules['render_pair'].render_pair(clock,assets,folder/'mix.wav')
                    output_rows=[row for row in rendered['retained_dependencies']
                                 if row['path']==str(folder/'mix.wav') and row['sha256']==rendered['sha256']]
                    if len(output_rows)!=1 or rendered['path']!=str(folder/'mix.wav'):
                        raise ValueError('Actual renderer lost its one original owned output proof.')
                    # Use its original physical proof, not a newly observed path.
                    # This must precede every fallible retained-asset readback.
                    output_owner=deepcopy(output_rows[0])
                    for row in rendered['retained_dependencies']:
                        now=(modules['component_deck']._receipt_proof(Path(row['path']))
                             if row['bytes']==0 else contract._proof(row))
                        if 'physical' not in row or buffer(now['physical'])!=buffer(row['physical']):
                            raise ValueError('Original render/asset physical authority changed.')
                        proofs.append(deepcopy(row))
                    require_safe(observe(request,reports,clock))
                    result.update(status='complete_test_control',qualification='independently_composed_TEST_only',
                        automatic_eligibility='unsupported',rendered=rendered,request_sha256=request['request_sha256'],
                        limitations=['No automatic meter/phrase/no-intro or real separation-quality activation.',
                            'Accepted words use original source cuts/fades and planned maps; phoneme DSP alignment remains unqualified.',
                            'Two-track private developer route; no public CLI or all-set allocation.'])
        # Outward record has the exact representation persisted in JSON.
        result=__import__('json').loads(buffer(result));stage(result['status'])
        _,manifest_owner=publish(folder/'result.json',result);seal('result',result)
        if progress is not None:progress(deepcopy(result))
        context.guard();context.verify_dependencies()
        if 'clock' in sealed:require_safe(observe(request,reports,sealed['clock'][0]))
        proof_started=native_clock();observed=context.clock()
        if isinstance(observed,bool) or not isinstance(observed,(int,float)) or not math.isfinite(observed):
            raise ValueError('Original final caller clock is not finite.')
        pure_verify()
        elapsed=native_clock()-proof_started
        if not math.isfinite(elapsed) or elapsed<0 or observed+elapsed>=original_context[1]:
            raise TimeoutError('Original allowance expired during final authority proof.')
        return (result,deepcopy(output_owner),deepcopy(manifest_owner)) if _return_transport_owners else result
    except BaseException as error:
        for path,owner in ((folder/'mix.wav',output_owner),(folder/'result.json',manifest_owner)):
            if owner is not None:
                try:
                    if owner is output_owner:
                        now=contract._stamp(path);original=owner['physical']
                        if (now[:2]==original[:2] and now[5]==original[5] and now[6]==original[6]
                                and owner['path']==str(path)):
                            path.unlink()
                    else:
                        stamp=path.lstat()
                        parents=tuple((str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in path.parents)
                        if ((stamp.st_dev,stamp.st_ino,stamp.st_mode)==owner['identity']
                                and stamp.st_nlink==owner['nlink'] and parents==owner['parents']
                                and path.resolve()==path and not path.is_symlink()
                                and all(p.resolve()==p and not p.is_symlink() for p in path.parents)):
                            path.unlink()
                except (OSError,ValueError):pass
        failure={'schema':'automatic-intro-connection-job-v1','status':'failed','accepted_render':None,
            'error':{'type':type(error).__name__,'message':str(error)[:2000]},'output_directory':str(folder)}
        try:helper._publish(folder/'failed.json',failure,[])
        except BaseException as secondary:error.add_note('Failure journal unavailable: '+str(secondary)[:1000])
        raise
