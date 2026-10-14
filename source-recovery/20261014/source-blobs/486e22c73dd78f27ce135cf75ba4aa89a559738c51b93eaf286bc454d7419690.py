"""Reports-once experimental prepared-set boundary; natural evidence stays unknown.

Public default refuses unqualified natural roles. No caller profile knob,
private import loader, second analysis pass or new grant is introduced here.
"""
from copy import deepcopy
import math
from pathlib import Path
import time
from . import intro_contract as C, authority as a, clock_plan, generated_intro
from .decision_authority import bind_set_decision, unique_original_proofs
from .component_deck import pack_intro_components, prepare_clock_asset, _receipt_proof
from .render_set import render_set
from .word_clock import observe, require_safe

REQUIRED_NATURAL = ('meter_downbeat_full_bar_coverage', 'same_source_aligned_accompaniment',
                    'residual_voice_quality', 'dry_vocal_occupancy', 'full_wet_tail_occupancy')


def observe_entry_evidence(request, reports, folder):
    """Observe original reports once; refuse until natural policy is qualified.

    This production default has no TEST provider, customer bypass or model call.
    Existing report timing/voice estimates do not establish complete physical
    bars, clean accompaniment or dry/wet vocal occupancy. Optional source-bound
    providers can be integrated only after independent qualification and review.
    """
    from .natural_roles import observe_reports
    return observe_reports(request, reports)


class _Completion:
    """Retain the original result/report/source proofs through caller callbacks."""
    def __init__(self, result, request, reports, proofs, component_proofs, clock, protected, context, output_owner, decision):
        self.result_bytes = C._buffer(result)
        self.input_bytes = C._buffer([request, reports])
        self.proofs = deepcopy(proofs)
        self.component_proofs = unique_original_proofs(component_proofs)
        self.clock = deepcopy(clock)
        self.protected = deepcopy(protected)
        self.context_identity = (context.started, context.deadline, context.clock, context._supervisor_guard,
                                 context.memory_mib, context.available_floor_mib, context._launch)
        self.output_owner = deepcopy(output_owner)
        self.decision = decision
    def retract_owned_output(self):
        a.remove_connection_owners({'output': self.output_owner, 'manifest': None})
    def verify(self, result, request, reports, context):
        if (context.started, context.deadline, context.clock, context._supervisor_guard,
                context.memory_mib, context.available_floor_mib, context._launch) != self.context_identity:
            raise ValueError('Original prepared-set completion grant changed.')
        observed = context.clock()
        start = time.monotonic()
        if (context.started, context.deadline, context.clock, context._supervisor_guard,
                context.memory_mib, context.available_floor_mib, context._launch) != self.context_identity:
            raise ValueError('Original prepared-set completion grant changed during final clock.')
        if (isinstance(observed, bool) or not isinstance(observed, (int, float))
                or not math.isfinite(observed)):
            raise ValueError('Original prepared-set final clock is invalid.')
        if C._buffer(result) != self.result_bytes or C._buffer([request, reports]) != self.input_bytes:
            raise ValueError('Original prepared-set semantic authority changed.')
        self.decision.require_clock(self.clock)
        originals = [e for e in self.clock['prepared_events'] if e['asset_kind'] == 'original']
        ordered = sorted(originals, key=lambda e: e['output_start_frame'])
        if any(a['output_end_frame'] > b['output_start_frame'] for a, b in zip(ordered, ordered[1:])):
            raise ValueError('Two dry original vocal owners overlap.')
        require_safe(observe(request, reports, self.clock, self.protected))
        a.verify(self.proofs)
        C._verify(self.component_proofs)
        # No callbacks after the original proof pass. Charge its cost against
        # the same caller deadline rather than minting a new preparation grant.
        elapsed = time.monotonic() - start
        if (context.started, context.deadline, context.clock, context._supervisor_guard,
                context.memory_mib, context.available_floor_mib, context._launch) != self.context_identity:
            raise ValueError('Original prepared-set completion grant changed during final proof.')
        if not math.isfinite(elapsed) or elapsed < 0 or observed + elapsed >= self.context_identity[1]:
            raise TimeoutError('Original deadline expired during prepared-set final proof.')


def from_reports(request, reports, map_references, automatic_closures, folder, context, progress=None):
    """Consume genuine maps once; return an explicit experimental render or refusal.

    Explicit natural refusal blocks ordinary fallback; calibrated estimates use a distinct contract.
    The separate TEST result does not claim natural/product acceptance.
    """
    from djai.mix_execution import ExecutionContext
    from djai.contracts import validate_report
    if not isinstance(context, ExecutionContext):
        raise ValueError('Prepared-set route requires original whole-job context.')
    if not 2 <= len(request['tracks']) <= 20 or not (len(reports) == len(map_references) == len(automatic_closures) == len(request['tracks'])):
        raise ValueError('Every uploaded original report and closure is required.')
    from . import natural_producer
    original_producer=natural_producer.produce
    original_observer = observe_entry_evidence
    input_bytes = C._buffer([request, reports, map_references, automatic_closures])
    original_context = (context.started, context.deadline, context.clock, context._supervisor_guard,
                        context.memory_mib, context.available_floor_mib, context._launch)
    folder = Path(folder)
    if not folder.is_absolute() or folder.resolve() != folder:
        raise ValueError('Prepared-set folder is indirect.')
    folder.mkdir(exist_ok=False)
    proofs = []; c_proofs = []; sealed = []; output_owner = None
    code_members = sorted(Path(__file__).parent.glob('*.py'))
    for path in code_members:
        proofs.append(a.reference(path))
    for track, report, reference in zip(request['tracks'], reports, map_references):
        validate_report(report)
        value, proof = a.read(reference)
        if C._buffer(value) != C._buffer(report) or report['source']['sha256'] != track['source_sha256']:
            raise ValueError('Saved original report differs from prepared input.')
        proofs.append(proof)
        source = a.reference(Path(track['source_path']))
        if (source['bytes'], source['sha256']) != (track['source_bytes'], track['source_sha256']):
            raise ValueError('Prepared source differs from uploaded original.')
        proofs.append(source)
    from djai.automatic_analysis import verify_dependency_closure
    for closure in automatic_closures:
        verify_dependency_closure(closure)
        for dependency in closure['dependencies']:
            proofs.append(a.prove_automatic_dependency(dependency))
    def seal(value):
        sealed.append((value, C._buffer(value)))
    def pure():
        if C._buffer([request, reports, map_references, automatic_closures]) != input_bytes:
            raise ValueError('Original prepared-set inputs changed.')
        if (context.started, context.deadline, context.clock, context._supervisor_guard,
                context.memory_mib, context.available_floor_mib, context._launch) != original_context:
            raise ValueError('Original prepared-set grant/context changed.')
        if natural_producer.produce is not original_producer:
            raise ValueError('Original natural producer binding changed.')
        if observe_entry_evidence is not original_observer:
            raise ValueError('Original prepared-set observation binding changed.')
        if sorted(Path(__file__).parent.glob('*.py')) != code_members:
            raise ValueError('Prepared-set code membership changed.')
        if any(C._buffer(v) != body for v, body in sealed):
            raise ValueError('Original prepared-set semantic authority changed.')
        a.verify(proofs); C._verify(unique_original_proofs(c_proofs))
    def guard():
        context.guard(); context.verify_dependencies(); pure()
    def publish(path, value):
        row = a.publish(path, value); proofs.append(row)
        return {k: row[k] for k in ('path', 'bytes', 'sha256')}
    def stage(name):
        guard()
        if progress is not None:
            progress({'stage': name})
        guard()
    try:
        guard()
        supplied = original_observer(deepcopy(request), deepcopy(reports), folder)
        guard(); seal(supplied)
        if supplied.get('schema')=='natural-prepared-entry-evidence-v1':
            produce=original_producer
            from .natural_contract import APPLICATION_CATALOGUE_BYTES,APPLICATION_CATALOGUE_SHA256
            def publish_original(path,value):
                row=a.publish(path,value); proofs.append(row); return row
            catalogue_reference={'path':str(Path(__file__).resolve().with_name('natural_methods.json')),
                'bytes':APPLICATION_CATALOGUE_BYTES,'sha256':APPLICATION_CATALOGUE_SHA256}
            supplied=produce(request,reports,automatic_closures,folder,context,catalogue_reference,
                guard=guard,publish=publish_original)
            proofs.extend(deepcopy(supplied.get('retained_transport_dependencies',[])))
            guard();seal(supplied)
        if (supplied.get('schema') == 'natural-prepared-entry-evidence-v1'
                and supplied.get('purpose') == 'natural_observation_and_independent_qualification'):
            from . import natural_contract
            supplied = natural_contract.compile_natural_entry(request, reports, supplied)
            c_proofs.extend(deepcopy(supplied.get('retained_dependencies',supplied.get('retained_policy_dependencies',[]))))
            seal(supplied); guard()
        if supplied.get('status') == 'unsupported':
            reference = publish(folder/'unsupported.json', supplied)
            guard()
            unsupported = {'status': 'unsupported', 'policy_observation': deepcopy(supplied),
                           'observation_reference': reference, 'accepted_instrumental_entry_policy': False}
            if supplied.get('refuse_playable_output') is True:
                unsupported['refuse_playable_output'] = True
            return unsupported, None
        if supplied.get('status') == 'planned_natural_contract':
            from .natural_execution import execute_from_reports
            execution_transport = deepcopy(supplied)
            execution_transport['map_references'] = deepcopy(map_references)
            seal(execution_transport); guard()
            return execute_from_reports(request,reports,automatic_closures,folder,context,execution_transport,
                guard=guard,publish=publish_original)
        if supplied.get('purpose') != 'independently_composed_TEST_only':
            raise ValueError('No qualified natural prepared-entry producer is admitted.')
        if request['instructions']['text'].strip():
            raise ValueError('Controlled prepared-set route does not resolve instructions.')
        request_ref = publish(folder/'request.json', request)
        result = {'schema': 'prepared-set-reports-once-experiment-v1', 'status': 'running',
                  'output_directory': str(folder), 'map_references': deepcopy(map_references),
                  'automatic_closures': deepcopy(automatic_closures), 'completed_analyses': len(reports),
                  'all_uploaded_tracks_required': True, 'accepted_instrumental_entry_policy': False,
                  'production_activation': False}
        tail = supplied.get('vocal_tail_authority')
        expected_sources = [{'path': t['source_path'], 'bytes': t['source_bytes'], 'sha256': t['source_sha256']} for t in request['tracks']]
        if type(tail) is not dict or tail.get('source_references') != expected_sources:
            raise ValueError('Original TEST tail observation source binding differs.')
        if (tail.get('schema') != 'instrumental-entry-vocal-tail-observation-v1'
                or tail.get('purpose') != 'TEST_policy_observation_only'
                or tail.get('status') != 'known_no_effects_TEST_only'
                or tail.get('wet_effects_invoked') is not False or tail.get('unknown_must_refuse') is not True):
            refusal = {'schema': 'prepared-entry-policy-observation-v1', 'status': 'unsupported',
                       'reason': 'Vocal tail authority is unknown; no prepared output accepted.',
                       'source_bound_tail_observation': deepcopy(tail),
                       'request_sha256': request['request_sha256'], 'production_activation': False}
            reference = publish(folder/'unsupported-tail.json', refusal); guard()
            return {'status': 'unsupported', 'policy_observation': refusal, 'observation_reference': reference,
                    'refuse_playable_output': True, 'accepted_instrumental_entry_policy': False}, None
        tail_decision = {'schema': 'prepared-entry-vocal-tail-decision-v1',
                         'status': 'known_dry_TEST_only', 'natural_vocal_quality': 'unknown',
                         'request_sha256': request['request_sha256'], 'observation': deepcopy(tail)}
        seal(tail_decision)
        result['vocal_tail_decision_reference'] = publish(folder/'vocal-tail-decision.json', tail_decision)
        backend_reference = deepcopy(supplied['backend_reference'])
        ordering_policy = supplied.get('ordering_policy', 'input_order')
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
            entry=clock_plan.resolve_original_entry_window(profile,start_bar_index=entry_bars[i])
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
                    generated=generated_intro.prepare_generated_intro(window,separation_reference=separations[i],destination=folder/f'intro-{i}.wav')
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
            if rendered['frames'] != request['target_frames'] or rendered['clock_sha256'] != C._digest(clock):
                raise ValueError('Executed prepared-set performance differs from the original clock/target.')
            result.update(status='complete_TEST_set',qualification='independently_composed_TEST_only',
                rendered={**{k:rendered[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels','global_constant_attenuation')},
                    'manifest_reference':render_ref,'asset_references':asset_refs},
                ordered_track_ids=clock['ordered_track_ids'],all_uploaded_tracks_required=True)
        if result['status'] != 'complete_TEST_set':
            guard()
            return {'status': 'unsupported', 'policy_observation': deepcopy(result),
                    'refuse_playable_output': True, 'accepted_instrumental_entry_policy': False}, None
        manifest = publish(folder/'result.json', result)
        result['manifest_reference'] = manifest
        pure(); guard()
        completion = _Completion(result, request, reports, proofs, c_proofs, clock, protected, context, output_owner, decision)
        completion.verify(result, request, reports, context)
        return result, completion
    except BaseException:
        if output_owner is not None:
            a.remove_connection_owners({'output': output_owner, 'manifest': None})
        raise
