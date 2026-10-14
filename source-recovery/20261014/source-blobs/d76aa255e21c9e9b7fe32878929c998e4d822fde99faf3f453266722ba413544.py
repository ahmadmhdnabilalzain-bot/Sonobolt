"""Private durable customer-library slice for a TEST-qualified two-source pair.

Genuine preparation/basic analysis precede a separate versioned planner and
actual variable renderer. No public CLI, model qualification or current scalar
planner activation is added here. A real enclosing ExecutionContext is required.
"""
from copy import deepcopy
import json
import math
from pathlib import Path
import time
import uuid

from ..intro_contract import (_buffer, _digest, _proof, _file_hash, _read,
                              _verify, resolve_intro_window)
from ..generated_intro import prepare_generated_intro
from .clock_plan import build_connected_pair_clock
from .component_deck import _new, _ref, pack_intro_components, prepare_clock_asset
from .render_pair import render_pair


def _publish(path, value, proofs):
    payload = _buffer(value)
    if len(payload) > 16*1024**2:
        raise ValueError('Private map/result exceeds the unchanged16MiB JSON cap.')
    identity = _new(path)
    with path.open('wb') as handle:
        handle.write(payload)
    proof = _proof(_ref(path))
    if tuple(proof['physical'][:2]) != identity or _file_hash(path) != _digest_bytes(payload):
        raise ValueError('Owned private JSON publication changed.')
    proofs.append(proof)
    return _ref(path), identity


def _digest_bytes(value):
    import hashlib
    return hashlib.sha256(value).hexdigest()


def _context_files(context):
    """Retain declared original launch/runtime/source/archive leaves once."""
    launch = context._launch
    proof = _proof({'path':str(launch[0]),'bytes':launch[0].stat().st_size,'sha256':launch[1]})
    proofs = [proof]
    def visit(value):
        if isinstance(value,dict):
            if isinstance(value.get('path'),str) and isinstance(value.get('sha256'),str):
                path = Path(value['path'])
                proofs.append(_proof({'path':str(path),'bytes':value.get('bytes',value.get('size',path.stat().st_size)),
                                      'sha256':value['sha256']}))
                if isinstance(value.get('archive_path'),str):
                    archive = Path(value['archive_path'])
                    proofs.append(_proof({'path':str(archive),'bytes':archive.stat().st_size,'sha256':value['sha256']}))
            for child in value.values():
                visit(child)
        elif isinstance(value,list):
            for child in value:
                visit(child)
    visit(launch[2]); visit(context._closures)
    return proofs


def create_generated_intro_mix(paths, *, duration_seconds, output_root,
                               control_provider=None, backend_reference,
                               execution_context, progress=None):
    """Return a durable test-control result under the ORIGINAL outer grant.

    control_provider.resolve(request,reports,owned_folder) is an explicit
    independently composed TEST boundary. It may supply sealed profile/reference
    files; it cannot replace reports or numerical analysis/render functions.
    Without that provider, the musical eligibility remains unsupported.
    """
    native_clock = time.monotonic
    backend_bytes = _buffer(backend_reference)
    from djai.mix_execution import ExecutionContext
    from djai.mix_request import prepare_mix_request
    from djai.engine import analyze
    from djai.contracts import validate_report
    if not isinstance(execution_context,ExecutionContext) or execution_context._launch is None:
        raise ValueError('Private generated-intro core requires genuine original launch authority.')
    context = execution_context
    context.guard(); context.verify_dependencies()
    context_original = (context.started,context.deadline,context.memory_mib,
                        context.available_floor_mib,context.clock,context._supervisor_guard)
    launch_object = context._launch; launch_bytes = _buffer(launch_object[2])
    closure_bytes = _buffer(context._closures)
    proofs = _context_files(context)
    root = Path(output_root)
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError('Private generated-intro output root must be direct absolute.')
    if str(root) != launch_object[2]['output_root']:
        raise ValueError('Private output root differs from the ORIGINAL grant-owned worker root.')
    folder = root/('generated-intro-job-'+uuid.uuid4().hex); folder.mkdir(parents=True,exist_ok=False)
    for module in ('customer_mix.py','clock_plan.py','component_deck.py','render_pair.py'):
        path = Path(__file__).resolve().parent/module; proofs.append(_proof(_ref(path)))
    result = {'schema':'generated-intro-customer-control-v2','status':'running',
              'output_directory':str(folder),'manifest_path':str(folder/'result.json'),'map_references':[]}
    output_identity = None
    final_manifest_identity = None
    try:
        request = prepare_mix_request(paths,duration_seconds=duration_seconds)
        request_bytes = _buffer(request)
        if [row['source_path'] for row in request['tracks']] != launch_object[2]['paths']:
            raise ValueError('Private customer source order differs from the ORIGINAL launch.')
        result['request_reference'], _ = _publish(folder/'request.json',request,proofs)
        for track in request['tracks']:
            proofs.append(_proof({'path':track['source_path'],'bytes':track['source_bytes'],'sha256':track['source_sha256']}))
        if len(request['tracks']) != 2:
            result.update(status='unsupported',reason='This private allocator supports exactly two original tracks; none may be omitted.')
        elif control_provider is None:
            result.update(status='unsupported',reason='No qualified meter/phrase/no-intro/separation provider. Actual model observations remain unqualified.')
        else:
            reports = []
            for track in request['tracks']:
                context.guard(); context.analysis_budget().guard_analysis(); _verify(proofs)
                report = analyze(Path(track['source_path']),rhythm_method='baseline',use_cache=False,
                    cache_root=folder/'cache',sound_tags=False,pitch=False,voice_activity=False)
                validate_report(report)
                if report['source']['sha256'] != track['source_sha256'] or report['source']['path'] != track['source_path']:
                    raise ValueError('Genuine basic report belongs to a different original source.')
                reference,_ = _publish(folder/(track['track_id']+'.json'),report,proofs)
                result['map_references'].append(reference); reports.append(report)
            report_bytes = _buffer(reports)
            # Qualification labels stay outside analyzer JSON. The exact full
            # produced reports are frozen before the explicit test provider.
            supplied = control_provider.resolve(deepcopy(request),deepcopy(reports),folder)
            context.guard(); _verify(proofs)
            if _buffer(reports) != report_bytes or _buffer(request) != request_bytes:
                raise ValueError('Original basic reports/request changed at qualification handoff.')
            originals = [supplied['outgoing_profile'],supplied['incoming_profile']]
            for track,report,profile in zip(request['tracks'],reports,originals):
                source=profile['source_reference']
                if (source['path']!=track['source_path'] or source['sha256']!=track['source_sha256']
                        or source['bytes']!=track['source_bytes'] or profile['report_semantic_sha256']!=_digest(report)):
                    raise ValueError('TEST profile is not bound to the complete ORIGINAL source/report.')
            window = resolve_intro_window(request,reports[1],source_reference=originals[1]['source_reference'],
                bar_profile_reference=originals[1]['bar_profile_reference'],
                qualification_policy_reference=supplied['qualification_policy_reference'])
            if window['status'] != 'test_only_eligible':
                result.update(status='unsupported',reason=window['reason'])
            else:
                clock = build_connected_pair_clock(*originals,target_frames=request['target_frames'],
                    intro_bar_window=window,return_bar_window=supplied['return_bar_window'],
                    clock_policy_reference=supplied['clock_policy_reference'],dj_policy_reference=supplied['dj_policy_reference'])
                if clock['status'] != 'planned_test_clock':
                    result.update(status='unsupported',reason=clock['reason'])
                else:
                    chosen_bytes = _buffer(clock)
                    result['planning_reference'],_ = _publish(folder/'planning.json',clock,proofs)
                    generated = prepare_generated_intro(window,separation_reference=supplied['separation_reference'],
                                                       destination=folder/'instrumental-intro.wav')
                    manifest_ref,_ = _publish(folder/'instrumental-intro.json',generated,proofs)
                    generated_reference = {**{key:generated[key] for key in ('path','bytes','sha256','frames','sample_rate_hz','channels')},
                        'generated_intro_manifest_reference':manifest_ref,'window_sha256':window['window_sha256']}
                    packed = pack_intro_components(generated_reference,folder/'intro-six-components.wav')
                    references=[originals[0]['source_reference'],packed,originals[1]['source_reference']]
                    assets=[]
                    for index,(event,reference) in enumerate(zip(clock['prepared_events'],references)):
                        context.guard(); context.verify_dependencies(); _verify(proofs)
                        remaining=context_original[1]-context.clock()
                        if not math.isfinite(remaining) or remaining<=0:
                            raise TimeoutError('Original grant expired before actual variable occurrence.')
                        backend=deepcopy(backend_reference); backend['execution_budget_seconds']=min(600.,remaining)
                        asset=prepare_clock_asset(reference,folder/(f'prepared-{index}.wav'),event=deepcopy(event),backend_reference=backend)
                        for row in asset['retained_dependencies']:
                            proofs.append(deepcopy(row))
                        assets.append(asset)
                    if _buffer(clock)!=chosen_bytes:
                        raise ValueError('Selected whole-pair decision changed during actual preparation.')
                    rendered=render_pair(deepcopy(clock),deepcopy(assets),folder/'mix.wav')
                    proofs+=deepcopy(rendered['retained_dependencies'])
                    output_proofs=[row for row in rendered['retained_dependencies']
                                   if row['path']==rendered['path'] and row['sha256']==rendered['sha256']]
                    if len(output_proofs)!=1:
                        raise ValueError('Actual renderer did not retain one original published output identity.')
                    output_identity=tuple(output_proofs[0]['physical'][:2])
                    result.update(status='complete_test_control',rendered=rendered,request_sha256=request['request_sha256'],
                        planning_sha256=_digest(clock),qualification='independently_composed_TEST_only',
                        limitations=['No public activation, actual learned eligibility or artistic acceptance.',
                            'Baseline maps do not claim supervised automatic/model closure.',
                            'Variable word/effect transforms remain unqualified; no current word/chorus instruction route.'])
        # Keep original tuple-based physical proofs private; outward records
        # use exactly the JSON representation persisted in the durable journal.
        result = json.loads(_buffer(result))
        if progress is not None:
            progress(deepcopy(result))
        context.guard();context.verify_dependencies()
        _,final_manifest_identity=_publish(folder/'result.json',result,proofs)
        result_bytes=_buffer(result)
        if progress is not None:
            progress(deepcopy(result))
        context.guard(); context.verify_dependencies()
        proof_started=native_clock();observed=context.clock()
        if isinstance(observed,bool) or not isinstance(observed,(int,float)) or not math.isfinite(observed):
            raise ValueError('Original final clock is not finite time.')
        # All caller observations precede these full original authority checks.
        _verify(proofs)
        if (context_original!=(context.started,context.deadline,context.memory_mib,context.available_floor_mib,
                               context.clock,context._supervisor_guard)
                or context._launch is not launch_object or _buffer(context._launch[2])!=launch_bytes
                or _buffer(context._closures)!=closure_bytes or _buffer(request)!=request_bytes
                or _buffer(result)!=result_bytes or _buffer(backend_reference)!=backend_bytes or context._fatal is not None):
            raise ValueError('Original launch/context/source/decision authority changed before publication.')
        elapsed=native_clock()-proof_started
        if not math.isfinite(elapsed) or elapsed<0 or observed+elapsed>=context_original[1]:
            raise TimeoutError('Original whole-job allowance expired during final byte proof.')
        return result
    except BaseException as error:
        # Only this call's original output/result inode can be retracted.
        for path,identity in ((folder/'mix.wav',output_identity),(folder/'result.json',final_manifest_identity)):
            if identity is not None:
                try:
                    now=path.lstat()
                    if (now.st_dev,now.st_ino)==identity and not path.is_symlink():
                        path.unlink()
                except OSError:
                    pass
        failure={'schema':'generated-intro-customer-control-v2','status':'failed','accepted_render':None,
                 'output_directory':str(folder),'error':{'type':type(error).__name__,'message':str(error)}}
        try:
            _publish(folder/'failed.json',failure,[])
        except OSError:
            failure['persistence_status']='failed_journal_unavailable'
        return failure
