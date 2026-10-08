"""Automatic installed-only evidence bridge; public routing requires supervision.

Hard preemption of baseline work belongs to the enclosing supervised mix job.
This module shares its deadline, reserves rendering time, admits optional work
serially and records incomplete coverage without changing model decision gates.
"""
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import time
import uuid

POLICY = 'automatic-evidence-bridge-v1'
LIMITATIONS = [
    'Attached outputs remain measured observations or uncalibrated candidates.',
    'Completed workers do not establish comprehensive music understanding.',
    'Dedicated voice scores do not change the existing transcription gate.',
    'Low/absent scores and empty lyrics do not establish instrumental audio.',
    'Sections do not establish reliable chorus instruction compliance.',
    'Fine instruments, meter/groove, roles/meaning and artistry remain unfinished.',
]


class FatalAnalysisError(RuntimeError):
    pass


class BudgetExceeded(FatalAnalysisError):
    pass


class SourceChanged(FatalAnalysisError):
    pass


class ProvenanceChanged(FatalAnalysisError):
    pass


@dataclass(frozen=True)
class Branch:
    name: str
    argument: str
    dependency: str | None = None
    minimum_available_mib: int = 512
    minimum_startup_seconds: float = 1.


# Ordering is policy, not a learned artistic rank. Sound scores are reused by
# transcription; successful separation is reused by structure, avoiding repeats.
BRANCHES = (
    # Actual cold voice execution took 2.821 s; the 20-source fair share offered
    # only 2.239 s and aborted the whole job. This conservative admission floor
    # defers that optional worker without increasing any shared deadline.
    # It is not a guaranteed execution-time bound for arbitrary recordings.
    Branch('dedicated_voice', 'dedicated_voice_activity', minimum_startup_seconds=5.),
    Branch('sound_candidates', 'sound_evidence', minimum_available_mib=768),
    Branch('lyrics', 'lyrics', 'sound_candidates', 1536),
    Branch('stems', 'separation', minimum_available_mib=2048),
    Branch('sections', 'semantic_structure', 'stems', 1536),
    # The observed 20-track cold pyin worker exceeded a 5.888 s grant.
    # Defer before launch when a conservative startup allowance is unavailable.
    Branch('pitch', 'pitch_tracking', minimum_startup_seconds=10.),
    Branch('notes', 'polyphonic_notes', minimum_available_mib=768),
)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()


def file_digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            value.update(block)
    return value.hexdigest()


def write_json(path, value):
    temporary = Path(path).with_name(Path(path).name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


class SharedJobBudget:
    """One budget across ALL tracks; construct once inside the supervised job.

    The required supervisor_guard is the enclosing job's live cancellation,
    deadline and process-tree guard. It must raise when that job must stop.
    Admission floors are conservative policy guesses, not measured guarantees.
    """
    def __init__(self, *, deadline_monotonic, supervisor_guard, clock=time.monotonic,
                 memory_mib=3072, reserve_render_seconds=90, reserve_baseline_seconds=10):
        if (isinstance(deadline_monotonic, bool) or not isinstance(deadline_monotonic, (int, float))
                or not math.isfinite(deadline_monotonic) or not callable(supervisor_guard)
                or not callable(clock) or memory_mib != 3072
                or not 1 <= reserve_render_seconds <= 300 or not 1 <= reserve_baseline_seconds <= 60):
            raise ValueError('Use a finite shared deadline and the enclosing 3072 MiB job guard.')
        self.deadline = float(deadline_monotonic)
        self.supervisor_guard = supervisor_guard
        self.clock = clock
        self.memory_mib = memory_mib
        self.reserve_render = float(reserve_render_seconds)
        self.reserve_baseline = float(reserve_baseline_seconds)

    def guard(self):
        try:
            self.supervisor_guard()
        except FatalAnalysisError:
            raise
        except Exception as error:
            raise BudgetExceeded('The enclosing supervisor stopped this job: '+str(error)) from error
        if self.clock() >= self.deadline:
            raise BudgetExceeded('The whole mix-job deadline expired.')

    def guard_analysis(self):
        self.guard()
        if self.clock() >= self.deadline-self.reserve_render:
            raise BudgetExceeded('Analysis consumed the time reserved for rendering.')

    def optional_deadline(self, remaining_tracks):
        if isinstance(remaining_tracks, bool) or not isinstance(remaining_tracks, int) or not 0 <= remaining_tracks <= 19:
            raise ValueError('remaining_tracks must count the other unfinished sources, from 0 to 19.')
        self.guard_analysis()
        now = self.clock()
        pool = max(0., self.deadline-now-self.reserve_render-self.reserve_baseline*remaining_tracks)
        return now+pool/(remaining_tracks+1)

    def allowance(self, track_deadline, pending_branches):
        self.guard_analysis()
        remaining = min(track_deadline, self.deadline-self.reserve_render)-self.clock()
        return max(0., remaining/max(1, pending_branches))


class LocalAdapters:
    """Explicit offline APIs only. No install function, fallback download or API.

    Integrity checks can read large checkpoints; they are covered by the outer
    job deadline. They never imply a model was musically validated or promoted.
    """
    _registries = {
        'dedicated_voice': ('djai.veracity_model', 'installed_veracity_model'),
        'sound_candidates': ('djai.tag_model', 'installed_tag_model'),
        'stems': ('djai.stem_model', 'installed_stem_model'),
        'sections': ('djai.structure_model', 'installed_structure_model'),
        'notes': ('djai.basic_pitch_model', 'installed_basic_pitch'),
    }

    @staticmethod
    def _registry(module, name):
        value = getattr(importlib.import_module(module), name)()
        return deepcopy(value[1] if isinstance(value, tuple) else value)

    @staticmethod
    def _local_assets(module_name, manifest):
        """Bind the known registry's physical files for a final callback-free pass."""
        module = importlib.import_module(module_name)
        manifest_name = 'manifest.json'
        if module_name == 'djai.structure_model':
            root, entries = Path(module.DIRECTORY).resolve(), {module.FILENAME: manifest}
        elif module_name == 'djai.veracity_model':
            root, entries = Path(module.MODEL_ROOT).resolve(), manifest['assets']
            manifest_name = 'acquisition-manifest.json'
        else:
            root = Path(module.MODEL_ROOT).resolve()
            names = {
                'djai.lyric_model': ('base.pt',),
                'djai.stem_model': ('checkpoint.pt',),
                'djai.basic_pitch_model': ('nmp.onnx',),
            }.get(module_name)
            if names is not None:
                entries = {name: manifest for name in names}
            else:
                names = module.FILES if module_name == 'djai.fast_lyric_model' else module.ASSETS
                entries = {name: manifest['assets'][name] for name in names}
        identities = []
        for name, expected in entries.items():
            asset = root/name
            if asset.is_symlink() or not asset.resolve().is_relative_to(root) or not asset.is_file():
                raise ValueError('Selected model asset path is unavailable or outside its registry.')
            sha = file_digest(asset)
            if sha != expected['sha256']:
                raise ValueError('Selected model asset identity changed after registry verification.')
            identities.append({'path': str(asset.resolve()), 'bytes': asset.stat().st_size, 'sha256': sha})
        saved_manifest = root/manifest_name
        if (saved_manifest.is_symlink() or not saved_manifest.is_file()
                or saved_manifest.stat().st_size > 16*1024**2):
            raise ValueError('Selected model registry manifest is unavailable or too large.')
        saved_sha = file_digest(saved_manifest)
        if module_name == 'djai.veracity_model':
            if saved_sha != module.AUDIT_SHA256:
                raise ValueError('Selected model acquisition manifest identity changed.')
        elif json.loads(saved_manifest.read_text(encoding='utf-8')) != manifest:
            raise ValueError('Selected model registry manifest changed after verification.')
        identities.append({'path': str(saved_manifest.resolve()), 'bytes': saved_manifest.stat().st_size,
                           'sha256': saved_sha})
        return identities

    def discover(self, branch):
        if branch.name == 'pitch':
            return {'selection': 'pyin', 'checkpoint_required': False}
        if branch.name == 'lyrics':
            # Retain the current base default when installed. A larger model's
            # name or installation alone is not evidence for a promotion.
            for backend, module, name in (
                ('base', 'djai.lyric_model', 'installed_lyric_model'),
                ('small-int8', 'djai.fast_lyric_model', 'installed_fast_model'),
                ('turbo-int8', 'djai.turbo_int8_model', 'installed_turbo_int8_model'),
            ):
                manifest = self._registry(module, name)
                if manifest is not None:
                    return {'selection': backend, 'model': manifest,
                            'local_assets': self._local_assets(module, manifest)}
            return None
        module, name = self._registries[branch.name]
        manifest = self._registry(module, name)
        return None if manifest is None else {'selection': branch.name, 'model': manifest,
                                             'local_assets': self._local_assets(module, manifest)}

    def baseline(self, path, cache_root):
        from djai.engine import analyze
        return analyze(path, rhythm_method='baseline', use_cache=True, cache_root=cache_root,
                       sound_tags=False, pitch=False, voice_activity=False)

    def resources(self):
        import psutil
        root = psutil.Process()
        rss = 0
        for process in [root]+root.children(recursive=True):
            try:
                rss += process.memory_info().rss
            except psutil.NoSuchProcess:
                pass
        return {'available_mib': psutil.virtual_memory().available/1024**2,
                'process_tree_mib': rss/1024**2}

    def execute(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
        try:
            worker_module = importlib.import_module('djai.jobs')
            fatal_type = worker_module.WorkerFatalError
            if not isinstance(fatal_type, type) or not issubclass(fatal_type, Exception):
                raise TypeError('Invalid shared worker fatal type.')
        except (ImportError, AttributeError, TypeError) as error:
            raise FatalAnalysisError('The required typed worker failure schema is unavailable; no inference launched.') from error
        try:
            return self._execute_worker(branch, path, folder, selected, dependencies, timeout, memory_mib)
        except fatal_type as error:
            raise FatalAnalysisError('Local worker aborted ('+type(error).__name__+'): '+str(error)) from error

    def _execute_worker(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
        from djai.jobs import run_worker
        if branch.name == 'lyrics':
            from djai.lyrics import transcribe
            return transcribe(path, folder, backend=selected['selection'],
                              vocal_evidence_path=dependencies['sound_candidates']['result_path'],
                              timeout_seconds=timeout, memory_mib=memory_mib)
        if branch.name == 'stems':
            from djai.separation import separate
            return separate(path, folder, timeout_seconds=timeout, memory_mib=memory_mib, model='hdemucs')
        module, result_name, parameters = {
            'dedicated_voice': ('djai.veracity_activity_worker', 'voice-activity.json', {}),
            'sound_candidates': ('djai.vocal_worker', 'sound-evidence.json', {'model': 'cnn6', 'window_seconds': 2}),
            'sections': ('djai.structure_worker', 'structure.json',
                         {'model': 'fold0', 'window_seconds': 180,
                          'separation_path': dependencies.get('stems', {}).get('result_path')}),
            'pitch': ('djai.pitch_worker', 'pitch.json', {'method': 'pyin'}),
            'notes': ('djai.basic_pitch_worker', 'polyphonic-notes.json', {}),
        }[branch.name]
        return run_worker(path, folder, module=module, result_name=result_name, parameters=parameters,
                          timeout_seconds=timeout, memory_mib=memory_mib)

    def attach(self, report, branch, artifact):
        from djai.fusion import attach_derived
        return attach_derived(report, **{branch.argument: artifact})

    def validate(self, report):
        from djai.contracts import validate_report
        validate_report(report)


def _guard_resources(budget, adapters):
    budget.guard_analysis()
    try:
        resources = adapters.resources()
    except FatalAnalysisError:
        raise
    except Exception as error:
        raise BudgetExceeded('Process resource observations are unavailable: '+str(error)) from error
    if (not isinstance(resources, dict)
            or any(isinstance(resources.get(key), bool) or not isinstance(resources.get(key), (int, float))
                   or not math.isfinite(resources[key]) or resources[key] < 0
                   for key in ('available_mib', 'process_tree_mib'))):
        raise BudgetExceeded('Process resource observations are unavailable or invalid.')
    if resources['available_mib'] < 256 or resources['process_tree_mib'] > budget.memory_mib:
        raise BudgetExceeded('Automatic analysis breached the enclosing job memory policy.')
    return resources


def _bound_artifact(artifact, report, folder, selected, branch):
    if not isinstance(artifact, dict) or artifact.get('status') != 'complete':
        raise ValueError('Worker evidence is incomplete.')
    if artifact.get('source_sha256') != report['source']['sha256']:
        raise ValueError('Worker evidence belongs to a different source.')
    duration = artifact.get('source_duration_seconds') if branch.name == 'dedicated_voice' else artifact.get('duration_seconds')
    if (isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration)
            or abs(duration-report['source']['duration_seconds']) > .1):
        raise ValueError('Worker evidence uses a different source timeline.')
    result = artifact.get('result_path')
    if not isinstance(result, str) or not Path(result).resolve().is_relative_to(folder) or not Path(result).is_file():
        raise ValueError('Worker evidence is not persisted in its owned analysis folder.')
    if Path(result).stat().st_size > 16*1024**2:
        raise ValueError('Worker evidence exceeds the 16 MiB persisted JSON budget.')
    saved = json.loads(Path(result).read_text(encoding='utf-8'))
    if saved != artifact:
        raise ValueError('Worker evidence differs from its persisted artifact.')
    model = artifact.get('analysis', {}).get('model') if branch.name == 'sound_candidates' else artifact.get('model')
    if 'model' in selected and model != selected['model']:
        raise ValueError('Worker evidence uses a different selected local model.')
    _bound_linked_authorities(artifact, folder)


def _bound_linked_authorities(artifact, folder):
    """Bind pipeline originals as well as the separately published metadata."""
    if 'supervised_worker_artifact' not in artifact:
        return
    try:
        reference = artifact['supervised_worker_artifact']
        if not isinstance(reference, dict):
            raise ValueError('Invalid supervised artifact reference.')
        def read_original(path_key, hash_key):
            raw_path, expected = reference[path_key], reference[hash_key]
            if (not isinstance(raw_path, str) or not Path(raw_path).is_absolute()
                    or not isinstance(expected, str) or len(expected) != 64
                    or any(c not in '0123456789abcdef' for c in expected)):
                raise ValueError('Invalid linked authority path or SHA-256.')
            path = Path(raw_path)
            if (path.is_symlink() or path.resolve() != path
                    or not path.is_relative_to(folder) or not path.is_file()
                    or path.stat().st_size > 16*1024**2):
                raise ValueError('Linked authority is outside its owned folder or JSON budget.')
            with path.open('rb') as stream:
                payload = stream.read(16*1024**2+1)
            if (len(payload) > 16*1024**2
                    or hashlib.sha256(payload).hexdigest() != expected
                    or path.resolve() != path or file_digest(path) != expected):
                raise ValueError('Linked supervised authority bytes changed.')
            value = json.loads(payload.decode('utf-8'))
            if not isinstance(value, dict):
                raise ValueError('Linked authority is not a JSON object.')
            digest(value)  # Reject nonfinite JSON in the same buffer whose hash was checked.
            return path, value
        worker_path, worker = read_original('path', 'sha256')
        journal_path, journal = read_original('status_path', 'status_sha256')
        if (worker_path == Path(artifact['result_path'])
                or journal_path != worker_path.parent/'job-status.json'
                or worker.get('result_path') != str(worker_path)
                or worker.get('status') != 'complete'
                or not isinstance(worker.get('supervision'), dict)
                or worker['supervision'].get('cleanup_complete') is not True
                or journal.get('status') != 'complete'
                or journal.get('cleanup_complete') is not True
                or journal.get('result_sha256') != reference['sha256']
                or worker.get('source_sha256') != artifact['source_sha256']
                or ('source_sha256' in journal and journal['source_sha256'] != artifact['source_sha256'])
                or any(key not in artifact or artifact[key] != value
                       for key, value in worker.items() if key != 'result_path')):
            raise ValueError('Linked worker, journal and derived semantics do not agree.')
    except (ValueError, OSError, KeyError, TypeError, UnicodeError) as error:
        raise ProvenanceChanged('Linked supervised publication changed: '+str(error)) from error


def analyze_automatic(path, *, output_root, budget, remaining_tracks, adapters=None):
    """Return a validated partial music map; raise on source/global-budget failure.

    A single SharedJobBudget must be reused for the entire collection. The
    caller must retain outer supervision during baseline/registries/attachment.
    Missing/failed/deferred branches remain explicit and are never absence.
    """
    if not isinstance(budget, SharedJobBudget):
        raise ValueError('Automatic analysis requires the shared supervised job budget.')
    adapters = LocalAdapters() if adapters is None else adapters
    path, output_root = Path(path).resolve(), Path(output_root).resolve()
    if str(path).startswith('\\\\') or not path.is_file():
        raise ValueError('Automatic analysis needs a regular local source file.')
    folder = output_root/('automatic-map-'+uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    record = {'policy_version': POLICY, 'status': 'running', 'source_path': str(path),
              'manifest_path': str(folder/'result.json'), 'branches': [],
              'limits': {'deadline_monotonic': budget.deadline, 'memory_mib': budget.memory_mib,
                         'available_floor_mib': 256, 'render_reserve_seconds': budget.reserve_render,
                         'remaining_tracks': remaining_tracks, 'hard_preemption': 'enclosing_supervisor_required'},
              'network_used': False, 'full_music_understanding': False,
              'limitations': list(LIMITATIONS), 'orchestrator_sha256': file_digest(__file__)}
    report = None
    def save():
        if report is not None and report.get('processing', {}).get('linked_evidence_policy') is not None:
            record['linked_dependency_indexes'] = deepcopy(report['processing']['linked_dependency_indexes'])
        write_json(folder/'result.json', record)
    def verify_source():
        budget.guard_analysis()
        try:
            actual = file_digest(path)
        except OSError as error:
            raise SourceChanged('Original source became unavailable during automatic analysis.') from error
        if actual != record['source_sha256']:
            raise SourceChanged('Original source changed during automatic analysis.')
    outputs = {}
    def verify_snapshots():
        # This final pass has no adapter or supervisor callbacks. Registry and
        # resource observation callbacks run before it; they cannot mutate an
        # earlier checked artifact/code/map unnoticed before returning success.
        try:
            if file_digest(path) != record['source_sha256']:
                raise SourceChanged('Original source changed during automatic analysis.')
        except OSError as error:
            raise SourceChanged('Original source became unavailable during automatic analysis.') from error
        try:
            if file_digest(__file__) != record['orchestrator_sha256']:
                raise ProvenanceChanged('Automatic orchestrator changed during analysis.')
            for implementation in record.get('recurrence_implementations', []):
                implementation_path = Path(implementation['path'])
                if (implementation_path.is_symlink() or not implementation_path.is_file()
                        or implementation_path.stat().st_size != implementation['bytes']
                        or file_digest(implementation_path) != implementation['sha256']):
                    raise ProvenanceChanged('Recurrence implementation changed during analysis.')
            rows = {row['name']: row for row in record['branches']}
            for branch in BRANCHES:
                if branch.name not in outputs:
                    continue
                row, artifact = rows[branch.name], outputs[branch.name]
                _bound_artifact(artifact, report, folder, row['selection'], branch)
                if (file_digest(artifact['result_path']) != row['artifact_sha256']
                        or digest(artifact) != row['artifact_semantic_sha256']
                        or digest(row['selection']) != row['selection_sha256']):
                    raise ProvenanceChanged('Completed '+branch.name+' artifact/model identity changed.')
                if row.get('publication_reference') is not None:
                    from . import producer_contract as producer_api
                    producer_api.verify_publication_links(row['publication_reference'], owned_root=output_root,
                        expected_source_sha256=record['source_sha256'])
                for asset in row['selection'].get('local_assets', []):
                    model_path = Path(asset['path'])
                    if (model_path.is_symlink() or not model_path.is_file()
                            or model_path.stat().st_size != asset['bytes']
                            or file_digest(model_path) != asset['sha256']):
                        raise ProvenanceChanged('Completed '+branch.name+' model asset identity changed.')
            if 'map_path' in record:
                saved_map = Path(record['map_path'])
                if (file_digest(saved_map) != record['map_sha256']
                        or digest(report) != record['map_semantic_sha256']
                        or json.loads(saved_map.read_text(encoding='utf-8')) != report):
                    raise ProvenanceChanged('Saved automatic map changed before publication.')
            if json.loads((folder/'result.json').read_text(encoding='utf-8')) != record:
                raise ProvenanceChanged('Saved automatic manifest differs from the validated record.')
        except FatalAnalysisError:
            raise
        except (ValueError, OSError, KeyError, TypeError) as error:
            raise ProvenanceChanged('Automatic final artifact identity check failed: '+str(error)) from error
        # Pure clock check after all authority reads; no observation callback can
        # mutate a previously checked identity during this final deadline check.
        now = budget.clock()
        if now >= budget.deadline:
            raise BudgetExceeded('The whole mix-job deadline expired.')
        if now >= budget.deadline-budget.reserve_render:
            raise BudgetExceeded('Analysis consumed the time reserved for rendering.')
    def verify_completed():
        verify_source()
        _guard_resources(budget, adapters)
        if file_digest(__file__) != record['orchestrator_sha256']:
            raise ProvenanceChanged('Automatic orchestrator changed during analysis.')
        rows = {row['name']: row for row in record['branches']}
        for branch in BRANCHES:
            if branch.name not in outputs:
                continue
            row, artifact = rows[branch.name], outputs[branch.name]
            try:
                _bound_artifact(artifact, report, folder, row['selection'], branch)
                if (file_digest(artifact['result_path']) != row['artifact_sha256']
                        or digest(artifact) != row['artifact_semantic_sha256']
                        or digest(row['selection']) != row['selection_sha256']
                        or adapters.discover(branch) != row['selection']):
                    raise ValueError('Previously completed artifact/model identity changed.')
            except FatalAnalysisError:
                raise
            except (ValueError, OSError, ImportError, KeyError, TypeError) as error:
                raise ProvenanceChanged('Completed '+branch.name+' provenance changed: '+str(error)) from error
            _guard_resources(budget, adapters)
        verify_source()
        verify_snapshots()
    save()
    try:
        _guard_resources(budget, adapters)
        # Validate fairness before baseline; invalid caller state cannot consume
        # an expensive source run. The actual optional window starts after it.
        budget.optional_deadline(remaining_tracks)
        record['source_sha256'] = file_digest(path)
        report = adapters.baseline(path, folder/'cache')
        verify_source()
        adapters.validate(report)
        if report['source']['sha256'] != record['source_sha256']:
            raise SourceChanged('Baseline map belongs to a different source.')
        _guard_resources(budget, adapters)
        deadline = budget.optional_deadline(remaining_tracks)
        bind_folder = getattr(adapters, 'bind_analysis_folder', None)
        if bind_folder is not None: bind_folder(folder, output_root)
        for index, branch in enumerate(BRANCHES):
            row = {'name': branch.name, 'argument': branch.argument, 'status': 'pending',
                   'uncertainty': 'unavailable', 'network_used': False}
            record['branches'].append(row)
            save()
            if branch.dependency and branch.dependency not in outputs:
                row.update(status='dependency_unavailable', reason='No verified '+branch.dependency+' artifact.')
                continue
            resources = _guard_resources(budget, adapters)
            allowance = budget.allowance(deadline, len(BRANCHES)-index)
            if allowance < 1:
                row.update(status='deferred_budget', reason='Shared job reserves remaining sources and rendering.')
                continue
            if resources['available_mib'] < branch.minimum_available_mib:
                row.update(status='deferred_memory', reason='Optional branch admission headroom is unavailable.')
                continue
            started = budget.clock()
            try:
                admission = getattr(adapters, 'startup_admission', None)
                if admission is not None:
                    decision = admission(branch, allowance)
                    if decision['admitted'] is not True:
                        row.update(status='deferred_budget', reason=decision['reason'])
                        continue
                selected = adapters.discover(branch)
                verify_source()
                resources = _guard_resources(budget, adapters)
                if selected is None:
                    row.update(status='unavailable', reason='No verified local checkpoint; no download attempted.')
                    continue
                row['selection'] = deepcopy(selected)
                row['selection_sha256'] = digest(selected)
                resources = _guard_resources(budget, adapters)
                if resources['available_mib'] < branch.minimum_available_mib:
                    row.update(status='deferred_memory', reason='Checkpoint verification consumed admission headroom.')
                    continue
                # Resource observers can consume time. Compute the actual grant
                # after the last observer, immediately before worker execution.
                allowance = budget.allowance(deadline, len(BRANCHES)-index)
                if allowance < branch.minimum_startup_seconds:
                    row.update(status='deferred_budget',
                               reason='Optional worker startup allowance is unavailable after checkpoint verification.',
                               required_startup_allowance_seconds=branch.minimum_startup_seconds,
                               available_startup_allowance_seconds=max(0., allowance))
                    continue
                if admission is not None:
                    decision = admission(branch, allowance)
                    if decision['admitted'] is not True:
                        row.update(status='deferred_budget', reason=decision['reason'])
                        continue
                row['timeout_seconds'] = min(600., allowance)
                artifact = adapters.execute(branch, path, folder, selected, outputs,
                                            row['timeout_seconds'], budget.memory_mib)
                verify_source()
                _guard_resources(budget, adapters)
                _bound_artifact(artifact, report, folder, selected, branch)
                if adapters.discover(branch) != selected:
                    raise ValueError('Selected local checkpoint changed during analysis.')
                attached = adapters.attach(report, branch, artifact)
                adapters.validate(attached)
                report = attached
                outputs[branch.name] = deepcopy(artifact)
                if branch.name == 'stems' and hasattr(adapters, 'publication_reference'):
                    row['publication_reference'] = adapters.publication_reference(artifact)
                row.update(status='complete', uncertainty='uncalibrated_model',
                           capability_status=artifact.get('capability_status', 'candidate_output'),
                           coverage_status='unvalidated',
                           result_path=artifact['result_path'], artifact_sha256=file_digest(artifact['result_path']),
                           artifact_semantic_sha256=digest(artifact), resources=artifact.get('resources'))
            except FatalAnalysisError:
                raise
            except (ValueError, RuntimeError, OSError, ImportError, KeyError, TypeError) as error:
                row.update(status='failed', error={'type': type(error).__name__, 'message': str(error)[:2000]})
            finally:
                row['elapsed_seconds'] = max(0., budget.clock()-started)
                save()
        save()
        verify_completed()
        # Pure saved-evidence fusion shares the existing analysis reserve. Bind
        # each executed policy module before computation and recheck on every
        # final snapshot; importing these modules never loads model assets.
        budget.guard_analysis()
        from djai import fusion, lyric_recurrence, voice_activity_query
        record['recurrence_implementations'] = [
            {'path': str(Path(module.__file__).resolve()), 'sha256': file_digest(module.__file__),
             'bytes': Path(module.__file__).stat().st_size}
            for module in (lyric_recurrence, fusion, voice_activity_query)]
        save()
        report = fusion.attach_recurrence(report)
        budget.guard_analysis()
        verify_completed()
        report = deepcopy(report)
        report['processing'].update(status='partial', music_understanding_status='partial',
                                    automatic_policy=POLICY, automatic_branches=deepcopy(record['branches']),
                                    automatic_manifest_path=str(folder/'result.json'), full_music_understanding=False)
        for row in record['branches']:
            if row['status'] != 'complete':
                report['warnings'].append('Automatic '+row['name']+': '+row['status']+'. '+row.get('reason', ''))
                report['capabilities'].append({'name': 'Automatic '+row['name'],
                    'status': 'failed' if row['status'] == 'failed' else 'unavailable',
                    'detail': row.get('reason', row.get('error', {}).get('message', 'Unavailable evidence.'))})
        adapters.validate(report)
        map_path = folder/'analysis.json'
        write_json(map_path, report)
        verify_completed()
        if json.loads(map_path.read_text(encoding='utf-8')) != report:
            raise ProvenanceChanged('Saved automatic map changed before publication.')
        record.update(status='partial', map_path=str(map_path), map_sha256=file_digest(map_path),
                      map_semantic_sha256=digest(report))
        save()
        verify_completed()
        return report
    except BaseException as error:
        record.update(status='failed', error={'type': type(error).__name__, 'message': str(error)[:2000]})
        try:
            save()
        except BaseException as persistence_error:
            secondary = {'stage': 'failure_journal', 'type': type(persistence_error).__name__,
                         'message': str(persistence_error)[:2000]}
            existing = getattr(error, 'secondary_errors', [])
            error.secondary_errors = (existing if isinstance(existing, list) else [])+[secondary]
            error.add_note('Failed-state journal could not be persisted: '+str(persistence_error)[:2000])
        raise


def capture_dependency_closure(report, *, source_path, owned_root):
    """Bind returned automatic evidence for later tracks/planning/publication.

    Execution and coverage remain partial. References preserve every completed
    branch, physical model file, and linked original worker/journal; this function
    performs no registry, model, resource or supervisor callback.
    """
    from .jobs import WorkerIntegrityError
    try:
        source_path, owned_root = Path(source_path).resolve(), Path(owned_root).resolve()
        processing = report['processing']
        manifest_path = Path(processing['automatic_manifest_path'])
        if (not manifest_path.is_absolute() or manifest_path.is_symlink()
                or manifest_path.resolve() != manifest_path or not manifest_path.is_relative_to(owned_root)
                or processing.get('automatic_policy') != POLICY
                or processing.get('full_music_understanding') is not False):
            raise ValueError('Automatic map scope/policy/uncertainty is invalid.')
        dependencies = {}
        def add(path, role, expected=None, finite_json=False):
            path = Path(path)
            if not path.is_absolute() or path.is_symlink() or path.resolve() != path or not path.is_file():
                raise ValueError('Automatic dependency is missing or aliased.')
            size = path.stat().st_size
            if finite_json and size > 16*1024**2:
                raise ValueError('Automatic dependency exceeds its JSON budget.')
            if finite_json:
                with path.open('rb') as stream:
                    payload = stream.read(16*1024**2+1)
                if len(payload) > 16*1024**2:
                    raise ValueError('Automatic JSON grew beyond its 16 MiB budget.')
                identity = hashlib.sha256(payload).hexdigest()
            else:
                identity = file_digest(path)
            if expected is not None and identity != expected:
                raise ValueError('Automatic dependency differs from its recorded identity.')
            row = {'path': str(path), 'sha256': identity, 'bytes': size, 'role': role}
            previous = dependencies.get(str(path))
            if previous and (previous['sha256'] != identity or previous['bytes'] != size):
                raise ValueError('Contradictory automatic dependency identities.')
            dependencies[str(path)] = row
            if finite_json:
                value = json.loads(payload.decode('utf-8'))
                digest(value)
                if file_digest(path) != identity:
                    raise ValueError('Automatic JSON changed during its bound read.')
                return value
        record = add(manifest_path, 'automatic_manifest', finite_json=True)
        folder = manifest_path.parent
        if (record.get('status') != 'partial' or record.get('policy_version') != POLICY
                or record.get('source_path') != str(source_path)
                or record.get('source_sha256') != report['source']['sha256']
                or record.get('full_music_understanding') is not False
                or record.get('manifest_path') != str(manifest_path)
                or record.get('branches') != processing.get('automatic_branches')):
            raise ValueError('Automatic receipt disagrees with the returned partial source map.')
        map_path = Path(record['map_path'])
        if map_path != folder/'analysis.json':
            raise ValueError('Automatic map escaped its owned receipt folder.')
        saved_map = add(map_path, 'automatic_map', record['map_sha256'], True)
        if saved_map != report or digest(report) != record['map_semantic_sha256']:
            raise ValueError('Automatic map semantic identity changed.')
        linked_policy = processing.get('linked_evidence_policy')
        indexes = processing.get('linked_dependency_indexes')
        views = []
        if linked_policy is not None or indexes is not None:
            from . import linked_evidence as linked_api
            if (linked_policy != linked_api.POLICY or not isinstance(indexes, list) or not indexes
                    or record.get('linked_dependency_indexes') != indexes):
                raise ValueError('Linked dependency policy/index receipt correspondence changed.')
            view = report.get('analysis', {}).get('sources')
            linked_api.verify_source_view(view, owned_root=owned_root,
                                      expected_source_sha256=report['source']['sha256'])
            views.append(deepcopy(view))
            for index in indexes:
                for reference in linked_api.index_references(index, owned_root=owned_root):
                    linked_api.read_reference(reference, owned_root=owned_root)
                    add(reference['path'], 'linked_index_metadata', reference['sha256'], True)
            for reference in (view['artifact_reference'], view['selection_reference']):
                linked_api.read_reference(reference, owned_root=owned_root)
                add(reference['path'], 'linked_original_metadata', reference['sha256'], True)
            add(source_path, 'linked_original_source', report['source']['sha256'])
        if 'lyric_recurrence' in report['analysis']:
            implementations = record.get('recurrence_implementations')
            expected_paths = {str(Path(__file__).resolve().parent/name)
                              for name in ('lyric_recurrence.py', 'fusion.py', 'voice_activity_query.py')}
            if (not isinstance(implementations, list) or len(implementations) != 3
                    or {item.get('path') for item in implementations if isinstance(item, dict)} != expected_paths):
                raise ValueError('Recurrence executable policy closure is incomplete.')
            for implementation in implementations:
                add(implementation['path'], 'recurrence_implementation', implementation['sha256'])
                if dependencies[implementation['path']]['bytes'] != implementation['bytes']:
                    raise ValueError('Recurrence executable policy size changed.')
        known = {branch.name: branch for branch in BRANCHES}
        seen = set()
        linked_branch_bound = False
        for row in record['branches']:
            name = row['name']
            if name not in known or name in seen:
                raise ValueError('Unknown/duplicate automatic branch identity.')
            seen.add(name)
            if row['status'] != 'complete':
                if row['status'] not in {'failed', 'unavailable', 'dependency_unavailable', 'deferred_budget', 'deferred_memory'}:
                    raise ValueError('Automatic receipt retains an unfinished branch.')
                continue
            selected = row['selection']
            if digest(selected) != row['selection_sha256']:
                raise ValueError('Selected automatic model identity changed.')
            artifact = add(row['result_path'], 'branch_'+name, row['artifact_sha256'], True)
            _bound_artifact(artifact, report, folder, selected, known[name])
            if digest(artifact) != row['artifact_semantic_sha256']:
                raise ValueError('Automatic artifact semantic identity changed.')
            if views and name == 'stems':
                view = views[0]
                if (view['artifact_reference']['path'] != row['result_path']
                        or view['artifact_reference']['sha256'] != row['artifact_sha256']
                        or view['artifact_reference']['semantic_sha256'] != row['artifact_semantic_sha256']
                        or selected.get('selection_reference') != view['selection_reference']):
                    raise ValueError('Linked source view does not retain its completed original branch.')
                if row.get('publication_reference') is not None:
                    from . import producer_contract as producer_api
                    publication = producer_api.verify_publication_links(row['publication_reference'], owned_root=owned_root,
                        expected_source_sha256=report['source']['sha256'])
                    if (publication['artifact_reference'] != view['artifact_reference']
                            or publication['selection_reference'] != view['selection_reference']
                            or publication['dependency_index_reference'] not in indexes):
                        raise ValueError('Linked native publication differs from the original source view.')
                    add(row['publication_reference']['path'], 'linked_publication_metadata', row['publication_reference']['sha256'], True)
                    for reference in linked_api.index_references(publication['publication_dependency_index'], owned_root=owned_root):
                        add(reference['path'], 'linked_publication_metadata', reference['sha256'], True)
                linked_branch_bound = True
            linked = artifact.get('supervised_worker_artifact')
            if linked is not None:
                add(linked['path'], 'original_worker_'+name, linked['sha256'], True)
                add(linked['status_path'], 'worker_journal_'+name, linked['status_sha256'], True)
            for asset in selected.get('local_assets', []):
                add(asset['path'], 'model_asset_'+name, asset['sha256'])
                if dependencies[asset['path']]['bytes'] != asset['bytes']:
                    raise ValueError('Selected automatic model/support size changed.')
        closure = {'policy_version': POLICY, 'source_sha256': report['source']['sha256'],
                   'manifest_path': str(manifest_path), 'map_path': str(map_path),
                   'full_music_understanding': False, 'dependencies': list(dependencies.values())}
        if views:
            if not linked_branch_bound:
                raise ValueError('Linked source attachment lacks a completed original stems branch.')
            closure.update(linked_evidence_policy=linked_api.POLICY, linked_owned_root=str(owned_root),
                           dependency_indexes=deepcopy(indexes), source_views=views)
            publications = [row['publication_reference'] for row in record['branches']
                            if row['name'] == 'stems' and row['status'] == 'complete' and row.get('publication_reference') is not None]
            if publications:
                closure['publication_references'] = deepcopy(publications)
        verify_dependency_closure(closure)
        return closure
    except WorkerIntegrityError:
        raise
    except (OSError, ValueError, KeyError, TypeError, UnicodeError) as error:
        raise WorkerIntegrityError('Automatic whole-job dependency closure is invalid: '+str(error)) from error


def verify_dependency_closure(closure):
    """Callback-free check of frozen exact dependency bytes; no promotion."""
    from .jobs import WorkerIntegrityError
    try:
        if (not isinstance(closure, dict) or closure.get('policy_version') != POLICY
                or closure.get('full_music_understanding') is not False
                or not isinstance(closure.get('dependencies'), list) or not closure['dependencies']):
            raise ValueError('Invalid automatic dependency closure.')
        seen = set()
        for row in closure['dependencies']:
            path = Path(row['path'])
            if (not path.is_absolute() or path.is_symlink() or path.resolve() != path or not path.is_file()
                    or str(path) in seen or type(row['bytes']) is not int or row['bytes'] < 0
                    or path.stat().st_size != row['bytes'] or file_digest(path) != row['sha256']):
                raise ValueError('Automatic dependency changed: '+str(path))
            seen.add(str(path))
        maps = [row for row in closure['dependencies'] if row.get('role') == 'automatic_map']
        hint = ('linked_evidence_policy' in closure or 'dependency_indexes' in closure or 'source_views' in closure
                or any(row.get('role', '').startswith('linked_') for row in closure['dependencies']))
        if len(maps) != 1:
            if hint:
                raise ValueError('Linked closure must retain exactly one original map.')
            return
        # A bound saved map detects removed closure markers. Unlinked maps keep
        # the original physical-byte route and never import the new helper.
        map_path = Path(maps[0]['path'])
        with map_path.open('rb') as stream:
            raw = stream.read(16*1024**2+1)
        if len(raw) > 16*1024**2 or hashlib.sha256(raw).hexdigest() != maps[0]['sha256']:
            raise ValueError('Automatic original map changed or exceeded its JSON budget.')
        saved = json.loads(raw.decode('utf-8'))
        digest(saved)
        if file_digest(map_path) != maps[0]['sha256']:
            raise ValueError('Automatic original map changed during its bound policy read.')
        processing = saved.get('processing', {})
        if hint or processing.get('linked_evidence_policy') is not None or 'linked_dependency_indexes' in processing:
            _verify_linked_closure(closure, saved)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise WorkerIntegrityError('Automatic whole-job dependency changed: '+str(error)) from error


def _verify_linked_closure(closure, saved):
    """Pure full original linked bytes; no registry/resource/model callback."""
    from . import linked_evidence as linked
    root = Path(closure['linked_owned_root'])
    processing = saved['processing']
    indexes, views = closure.get('dependency_indexes'), closure.get('source_views')
    if (closure.get('linked_evidence_policy') != linked.POLICY
            or processing.get('linked_evidence_policy') != linked.POLICY
            or not isinstance(indexes, list) or not indexes
            or indexes != processing.get('linked_dependency_indexes')
            or not isinstance(views, list) or len(views) != 1
            or views[0] != saved.get('analysis', {}).get('sources')):
        raise ValueError('Linked dependency collection/source attachment was removed or changed.')
    view = views[0]
    linked.verify_source_view(view, owned_root=root, expected_source_sha256=closure['source_sha256'])
    artifact = linked.read_reference(view['artifact_reference'], owned_root=root)
    selected = linked.read_reference(view['selection_reference'], owned_root=root)
    rows = [row for index in indexes for row in linked.read_dependency_rows(index, owned_root=root)]
    if rows != selected.get('local_assets'):
        raise ValueError('Linked index omitted/reordered original selected dependency rows.')
    linked.verify_dependency_leaves(rows)
    expected = {row['path']: (row['bytes'], row['sha256']) for row in rows}
    original_source = Path(artifact['source'])
    linked.verify_dependency_leaves([{'path': str(original_source), 'bytes': artifact['source_geometry']['bytes'],
                                     'sha256': closure['source_sha256']}])
    dependencies = artifact.get('isolated_execution', {}).get('dependencies')
    if not isinstance(dependencies, list) or not dependencies:
        raise ValueError('Linked source full isolated dependency closure is missing.')
    declared = {row['path']: row['sha256'] for row in dependencies}
    derivatives = {artifact['canonical_path']: artifact['canonical_sha256']}
    derivatives.update({row['path']: row['sha256'] for row in artifact['stems']})
    if len(derivatives) != 5 or any(declared.get(path) != identity for path, identity in derivatives.items()):
        raise ValueError('Linked isolated closure omitted or contradicted original canonical/stem identities.')
    for row in dependencies:
        pair = (row.get('bytes'), row.get('sha256'))
        path = Path(row['path'])
        if path.is_relative_to(root):
            pass
        elif str(path) in expected and expected[str(path)] == pair:
            pass
        elif path == original_source and row.get('sha256') == closure['source_sha256']:
            pass
        else:
            raise ValueError('Linked full isolated dependency escaped original selected/source/owned scope.')
    linked.verify_dependency_leaves(dependencies)
    publications = closure.get('publication_references', [])
    branches = [row for row in processing['automatic_branches'] if row['name'] == 'stems' and row['status'] == 'complete']
    declared_publications = [row['publication_reference'] for row in branches if 'publication_reference' in row]
    if publications != declared_publications:
        raise ValueError('Linked original publication references were removed or changed.')
    for reference in publications:
        from . import producer_contract as producer_api
        publication = producer_api.verify_publication_links(reference, owned_root=root,
            expected_source_sha256=closure['source_sha256'])
        if (publication['artifact_reference'] != view['artifact_reference']
                or publication['selection_reference'] != view['selection_reference']
                or publication['dependency_index_reference'] not in indexes):
            raise ValueError('Linked final native publication differs from the original map/index.')
