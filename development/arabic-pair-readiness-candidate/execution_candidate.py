"""Private fixed-pair transplant of the reviewed comparison execution loop.

The original driver stays byte-identical. Its reference, profile, package,
publication and genuine automatic-analysis APIs remain the execution contract.
Only the immutable two-slot plan determines fair sharing; it never changes the
worker policy, creates a fresh allowance, or shortens reference validation.
"""
from copy import deepcopy
import math
from pathlib import Path


def run_fixed_plan(project_root, *, output_root, supervisor_guard, clock,
                   contract, plan, experiment, extra_code_paths,
                   started_monotonic, bootstrap_code):
    """Retain bootstrap authorities through both slots and final publication."""
    if not callable(supervisor_guard):
        raise ValueError('A live enclosing supervisor guard is required.')
    if plan != ((0, 'base'), (0, 'turbo-int8')):
        raise ValueError('Only the fixed first-source base/turbo readiness pair is supported.')
    if not isinstance(started_monotonic, (int, float)) or not math.isfinite(started_monotonic):
        raise ValueError('An original finite bootstrap start is required.')
    publication = contract.publication
    SharedJobBudget, BudgetExceeded = contract.SharedJobBudget, contract.BudgetExceeded
    analyze_automatic = contract.analyze_automatic
    capture_dependency_closure = contract.capture_dependency_closure
    verify_dependency_closure = contract.verify_dependency_closure
    _canonical = contract._canonical
    started = started_monotonic
    budget = SharedJobBudget(deadline_monotonic=started+600,
        supervisor_guard=supervisor_guard, clock=clock, memory_mib=3072)
    root = Path(project_root).resolve()
    folder = Path(output_root).resolve()
    folder.mkdir(parents=True, exist_ok=False)
    result = {'status':'running', 'scope':deepcopy(contract.SCOPE), 'limits':dict(contract.LIMITS),
              'experiment':deepcopy(experiment), 'cases':[], 'phases_seconds':{},
              'technical_execution_only':True, 'full_music_understanding':False,
              'network_acquisition_configured':False, 'selected_branches':['sound_candidates','lyrics'],
              'interpretation':'Fixed first-source execution-readiness pair. The unchanged six-family reference freeze is retained; this source was previously attempted. Failures and abstentions retained; no singing, timing, training-disjoint or population-accuracy acceptance.'}
    frozen_experiment = _canonical(experiment)
    for index, backend in plan:
        result['cases'].append({'source_index':index, 'backend':backend, 'status':'pending',
            'status_scope':'lyrics_branch_execution', 'profile_preflight_status':'pending',
            'recording_family':None, 'diagnostic':None})
    authorities, closures = {}, []

    def retain(identity):
        row = {key:identity[key] for key in ('path','bytes','sha256')}
        previous = authorities.get(row['path'])
        if previous is not None and previous != row:
            raise ValueError('Contradictory original comparison authority: '+row['path'])
        authorities[row['path']] = row
        return row

    def audit_identities():
        for row in authorities.values():
            publication._identity(row['path'],row['sha256'],row['bytes'])

    def expired():
        if clock() >= started+600:
            raise RuntimeError('The original whole-pair deadline expired.')

    def phase(name):
        # Observations only: every value uses the same original bootstrap start.
        result['phases_seconds'][name] = clock()-started

    def code_paths():
        return [*contract._code_paths(root), *extra_code_paths]

    publication._save_bound(folder/'results.json',result)
    try:
        budget.guard()
        # Reuse original pre-import hashes; helper loading cannot rebase them.
        code = deepcopy(bootstrap_code)
        if (len({row['path'] for row in code}) != len(code)
                or {str(path) for path in code_paths()} != {row['path'] for row in code}):
            raise ValueError('Original pair implementation file inventory changed.')
        for row in code:
            retain(row)
        audit_identities()
        phase('bootstrap_code_verified')
        references = contract.load_references()
        backend_helper = contract.load_backend(root)
        audit_identities()
        bundle = references.prepare_references(root)
        if (bundle.get('schema') != 'arabic-comparison-references-v1' or bundle.get('scope') != contract.SCOPE
                or not isinstance(bundle.get('references'),list) or len(bundle['references']) != 6
                or len({ref['provenance']['recording_family'] for ref in bundle['references']}) != 6
                or len({ref['source']['sha256'] for ref in bundle['references']}) != 6):
            raise ValueError('The comparison requires all six unique frozen references and truthful scope.')
        frozen_bundle = _canonical(bundle)
        for identity in bundle['authorities']:
            retain(identity)
        for reference in bundle['references']:
            retain(reference['source'])
            for identity in reference['files'].values():
                retain(identity)
        references.verify_references(bundle)
        phase('all_six_references_verified')
        budget.guard()
        runtime = contract.runtime_inventory()
        for identity in runtime['files']:
            retain(identity)
        runtime_identity = retain(publication._save_bound(folder/'runtime.json',runtime))
        frozen_runtime = _canonical(runtime)
        phase('runtime_inventory_retained')
        for row in result['cases']:
            row['recording_family'] = bundle['references'][row['source_index']]['provenance']['recording_family']
        protocol = {'references':bundle, 'runtime':runtime_identity, 'runtime_packages':runtime['packages'],
                    'code':code, 'limits':dict(contract.LIMITS), 'planned_cases':deepcopy(result['cases']),
                    'experiment':deepcopy(experiment),
                    'started_monotonic':started, 'deadline_monotonic':started+600,
                    'order':'fixed first source, base then turbo-int8; exactly one slot each; no retry',
                    'decoder_reference_access':'No text, reference path, language hint or prompt is passed to model adapters.'}
        protocol_identity = retain(publication._save_bound(folder/'protocol.json',protocol))
        result['protocol'] = protocol_identity
        audit_identities()
        budget.guard()
        phase('initial_authority_audit_complete')

        class SelectedScope:
            # Only discovery excludes branches outside this experiment. Every
            # normal operation delegates to the genuine verified profile adapter.
            def __init__(self, adapter):
                self.adapter = adapter
            def __getattr__(self, name):
                return getattr(self.adapter,name)
            def discover(self, branch):
                return self.adapter.discover(branch) if branch.name in {'sound_candidates','lyrics'} else None

        for slot, row in enumerate(result['cases']):
            budget.guard()
            reference = bundle['references'][row['source_index']]
            source = Path(reference['source']['path'])
            case_folder = folder/f"case-{row['source_index']:02d}-{row['backend']}"
            case_folder.mkdir()
            row['status'] = 'running'
            phase(f'slot_{slot}_profile_start')
            profile = backend_helper.prepare_profile(source,backend=row['backend'])
            for identity in profile['selection']['local_assets']:
                retain(identity)
            row['profile_path'] = str(case_folder/'profile.json')
            retain(publication._save_bound(Path(row['profile_path']),profile))
            adapters = SelectedScope(backend_helper.adapters_for_profile(profile))
            row['profile_preflight_status'] = 'complete'
            phase(f'slot_{slot}_automatic_start')
            report = analyze_automatic(source,output_root=case_folder,budget=budget,
                                       remaining_tracks=len(plan)-slot-1,adapters=adapters)
            phase(f'slot_{slot}_automatic_returned')
            closure = capture_dependency_closure(report,source_path=source,owned_root=folder)
            verify_dependency_closure(closure)
            closures.append(deepcopy(closure))
            for identity in closure['dependencies']:
                retain(identity)
            row['closure_path'] = str(case_folder/'closure.json')
            retain(publication._save_bound(Path(row['closure_path']),closure))
            row['manifest_path'] = report['processing']['automatic_manifest_path']
            row['map_path'] = closure['map_path']
            rows = {item['name']:item for item in report['processing']['automatic_branches']}
            for branch in rows.values():
                for identity in (branch.get('selection') or {}).get('local_assets',[]):
                    retain(identity)
            row['branch_status'] = {name:rows[name]['status'] for name in ('sound_candidates','lyrics')}
            if rows['lyrics']['status'] == 'complete':
                item = rows['lyrics']
                artifact, identity = publication._read_bound_json(item['result_path'],item['artifact_sha256'])
                row['artifact'] = retain(identity)
                row['diagnostic'] = references.score_reference(reference,artifact)
                row['status'] = 'complete'
            else:
                row['status'] = rows['lyrics']['status']
                row['diagnostic'] = references.score_reference(reference,{'status':'failed','error':rows['lyrics']})
                if (rows['lyrics']['status']=='deferred_budget'
                        or rows['lyrics']['status']=='dependency_unavailable'
                        and rows['sound_candidates']['status']=='deferred_budget'):
                    row['status'] = 'not_attempted_deadline'
                    row['non_attempt_reason'] = 'Lyrics worker was not launched under the original shared time allocation; profile preflight completed and original sound/lyrics branch statuses are retained.'
            retain(publication._save_bound(case_folder/'case.json',row))
            budget.guard()
            phase(f'slot_{slot}_retained')

        def audit_publication():
            # Callbacks precede the final original-authority pass, and the pure
            # deadline check follows every file read including terminal output.
            budget.guard()
            references.verify_references(bundle)
            contract._verify_runtime_layout(runtime)
            if (_canonical(bundle) != frozen_bundle or _canonical(runtime) != frozen_runtime
                    or _canonical(result['experiment']) != frozen_experiment
                    or _canonical(protocol['experiment']) != frozen_experiment):
                raise ValueError('Original reference/runtime/readiness protocol changed in memory.')
            if {str(path) for path in code_paths()} != {row['path'] for row in code}:
                raise ValueError('Original pair implementation file inventory changed.')
            for closure in closures:
                verify_dependency_closure(closure)
            audit_identities()
            expired()

        audit_publication()
        phase('prepublication_audit_complete')
        result.update(status='complete_diagnostic_execution_only',elapsed_seconds=clock()-started)
        retain(publication._save_bound(folder/'results.json',result))
        audit_publication()
        return result
    except BaseException as error:
        deadline_failure = (clock() >= budget.deadline or isinstance(error,BudgetExceeded)
                            and clock() >= budget.deadline-budget.reserve_render)
        for row in result['cases']:
            if row['status'] == 'pending':
                row['status'] = 'not_attempted_deadline' if deadline_failure else 'not_attempted_comparison_failure'
            elif row['status'] == 'running':
                row['status'] = 'failed'
                row['error'] = {'type':type(error).__name__,'message':str(error)[:2000]}
        result.update(status='failed',elapsed_seconds=clock()-started,
                      error={'type':type(error).__name__,'message':str(error)[:2000]})
        try:
            publication.save(folder/'results.json',result)
        except BaseException as persistence_error:
            if hasattr(error,'add_note'):
                error.add_note('Failed pair journal could not be persisted: '+str(persistence_error)[:2000])
        raise
