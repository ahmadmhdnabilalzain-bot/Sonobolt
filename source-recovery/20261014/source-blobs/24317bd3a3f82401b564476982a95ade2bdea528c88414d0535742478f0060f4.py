"""Automatic installed-only evidence bridge; public routing requires supervision.

Hard preemption of baseline work belongs to the enclosing supervised mix job.
This module shares its deadline, reserves rendering time, admits optional work
serially and records incomplete coverage without changing model decision gates.
"""
from copy import deepcopy
from contextvars import ContextVar
from dataclasses import dataclass
import hashlib
import importlib
import importlib.metadata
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
    allocation_weight: float = 1.

    def __post_init__(self):
        if (isinstance(self.allocation_weight, bool)
                or not isinstance(self.allocation_weight, (int, float))
                or not math.isfinite(self.allocation_weight) or self.allocation_weight <= 0):
            raise ValueError('Branch allocation weight must be finite and positive.')


# Ordering is policy, not a learned artistic rank. Sound scores are reused by
# transcription; successful separation is reused by structure, avoiding repeats.
BRANCHES = (
    # Actual cold voice execution took 2.821 s; the 20-source fair share offered
    # only 2.239 s and aborted the whole job. This conservative admission floor
    # defers that optional worker without increasing any shared deadline.
    # It is not a guaranteed execution-time bound for arbitrary recordings.
    Branch('dedicated_voice', 'dedicated_voice_activity', minimum_startup_seconds=5.),
    Branch('sound_candidates', 'sound_evidence', minimum_available_mib=768, minimum_startup_seconds=10.),
    # Full-recording transcription receives three allocation units. This is a
    # fixed scheduling policy, not a recording-specific execution-time bound.
    Branch('lyrics', 'lyrics', 'sound_candidates', 1536, allocation_weight=3.),
    # One completed 14-second controlled-source observation plus a predeclared
    # 1.5x margin rounded up to five seconds yields this admission policy.
    # It is not a runtime bound for other lengths/content/load; any launched
    # worker timeout remains fatal under the unchanged whole-job budget.
    Branch('stems', 'separation', minimum_available_mib=2048, minimum_startup_seconds=25.),
    Branch('sections', 'semantic_structure', 'stems', 1536),
    # The observed 20-track cold pyin worker exceeded a 5.888 s grant.
    # Defer before launch when a conservative startup allowance is unavailable.
    Branch('pitch', 'pitch_tracking', minimum_startup_seconds=10.),
    Branch('notes', 'polyphonic_notes', minimum_available_mib=768),
    # Observation-only installed small0; preserve all seven original branches.
    # This startup floor is admission policy, not a runtime guarantee.
    Branch('rhythm_model', 'rhythm_model', minimum_available_mib=1536, minimum_startup_seconds=10.),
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
        temporary.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False), encoding='utf-8')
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

    def allowance(self, track_deadline, pending_branches, *, weight=1.):
        # Keep the existing keyword: equal-unit callers still pass a count;
        # weighted callers pass the remaining mass, including this branch.
        if (any(isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or value <= 0 for value in (pending_branches, weight))
                or weight > pending_branches):
            raise ValueError('Allocation weight and pending weight mass must be finite, positive and conserved.')
        self.guard_analysis()
        remaining = min(track_deadline, self.deadline-self.reserve_render)-self.clock()
        return max(0., remaining)*(weight/pending_branches)


# Active only during the exact built-in initial discovery. Never populated from
# selected JSON, adapter attributes, worker results, or caller-provided proofs.
_DISCOVERY_CAPTURE = ContextVar('_djai_initial_discovery_capture', default=None)


class _DiscoveryCapture:
    def __init__(self, clock, deadline):
        self.clock, self.deadline = clock, deadline
        self.proofs = {}
        self.costs = {'registry_seconds': 0., 'asset_capture_seconds': 0.}

    def sample(self):
        now = self.clock()
        if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now):
            raise ProvenanceChanged('Original discovery clock returned invalid time.')
        if now >= self.deadline:
            raise BudgetExceeded('Analysis consumed the time reserved for rendering.')
        return now

    def charge(self, name, started):
        elapsed = self.sample()-started
        if elapsed < 0:
            raise ProvenanceChanged('Original discovery clock moved backwards.')
        self.costs[name] += elapsed

    def read(self, path):
        proof = _queue_file_identity(path)
        if path in self.proofs and self.proofs[path] != proof:
            raise ProvenanceChanged('Original discovery file changed between reads.')
        self.proofs[path] = proof
        return proof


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
        'rhythm_model': ('djai.models', 'installed_model'),
    }

    @staticmethod
    def _registry(module, name):
        capture = _DISCOVERY_CAPTURE.get()
        started = capture.sample() if capture is not None else None
        try:
            value = getattr(importlib.import_module(module), name)()
        except (ValueError, OSError) as error:
            if module == 'djai.models':
                raise ProvenanceChanged('Installed rhythm model integrity failed.') from error
            raise
        result = deepcopy(value[1] if isinstance(value, tuple) else value)
        if module == 'djai.models' and result is not None:
            try:
                version = importlib.metadata.version('beat-this')
            except importlib.metadata.PackageNotFoundError:
                result, version = None, None
            if result is not None and version != result.get('code_version'):
                raise ProvenanceChanged('Installed rhythm model runtime differs from its registry.')
        if capture is not None:
            capture.charge('registry_seconds', started)
        return result

    @staticmethod
    def _local_assets(module_name, manifest):
        """Bind the known registry's physical files for a final callback-free pass."""
        capture = _DISCOVERY_CAPTURE.get()
        started = capture.sample() if capture is not None else None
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
                'djai.models': ('small0.ckpt',),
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
                raise (ProvenanceChanged if module_name == 'djai.models' else ValueError)('Selected model asset path is unavailable or outside its registry.')
            sha = file_digest(asset) if capture is None else capture.read(asset)[2]
            if sha != expected['sha256']:
                raise (ProvenanceChanged if module_name == 'djai.models' else ValueError)('Selected model asset identity changed after registry verification.')
            identities.append({'path': str(asset.resolve()), 'bytes': asset.stat().st_size, 'sha256': sha})
        saved_manifest = root/manifest_name
        if (saved_manifest.is_symlink() or not saved_manifest.is_file()
                or saved_manifest.stat().st_size > 16*1024**2):
            raise (ProvenanceChanged if module_name == 'djai.models' else ValueError)('Selected model registry manifest is unavailable or too large.')
        saved_sha = file_digest(saved_manifest) if capture is None else capture.read(saved_manifest)[2]
        if module_name == 'djai.veracity_model':
            if saved_sha != module.AUDIT_SHA256:
                raise ValueError('Selected model acquisition manifest identity changed.')
        elif json.loads(saved_manifest.read_text(encoding='utf-8')) != manifest:
            raise (ProvenanceChanged if module_name == 'djai.models' else ValueError)('Selected model registry manifest changed after verification.')
        identities.append({'path': str(saved_manifest.resolve()), 'bytes': saved_manifest.stat().st_size,
                           'sha256': saved_sha})
        if module_name == 'djai.models':
            distribution = importlib.metadata.distribution('beat-this')
            files = distribution.files
            if files is None:
                raise ProvenanceChanged('Installed rhythm runtime source inventory is unavailable.')
            names = sorted(item for item in files if item.as_posix().startswith('beat_this/') and item.suffix == '.py')
            if not names:
                raise ProvenanceChanged('Installed rhythm runtime has no Python sources.')
            package = Path(distribution.locate_file('beat_this')).absolute()
            expected = sorted(Path(distribution.locate_file(name)).absolute() for name in names)
            if sorted(package.rglob('*.py')) != expected:
                raise ProvenanceChanged('Installed rhythm runtime package membership differs from its distribution.')
            metadata = sorted(item for item in files if item.parts[0].endswith('.dist-info') and item.name in ('METADATA', 'RECORD'))
            if len(metadata) != 2:
                raise ProvenanceChanged('Installed rhythm runtime metadata is unavailable.')
            names += metadata
            if not names or len(names) != len(set(names)):
                raise ProvenanceChanged('Installed rhythm runtime source inventory is invalid.')
            for name in names:
                asset = Path(distribution.locate_file(name)).absolute()
                proof = _queue_file_identity(asset) if capture is None else capture.read(asset)
                identities.append({'path': str(asset), 'bytes': proof[0][4], 'sha256': proof[2]})
        if capture is not None:
            capture.charge('asset_capture_seconds', started)
        return identities

    def discover(self, branch):
        if _DISCOVERY_CAPTURE.get() is not None:
            return _captured_discovery(self, branch)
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
            'rhythm_model': ('djai.rhythm_worker', 'rhythm-model.json',
                             {'selection': deepcopy(selected), 'cpu_threads': 2}),
        }[branch.name]
        return run_worker(path, folder, module=module, result_name=result_name, parameters=parameters,
                          timeout_seconds=timeout, memory_mib=memory_mib)

    def attach(self, report, branch, artifact):
        if branch.name == 'rhythm_model':
            from djai.rhythm_worker import validate_observation
            from djai.contracts import AdapterEvidence
            from djai import __version__
            validate_observation(artifact, report['source'])
            result = deepcopy(report)
            observation = deepcopy(artifact['rhythm'])
            observation.update(source_sha256=artifact['source_sha256'],
                source_duration_seconds=artifact['source_duration_seconds'],
                artifact_reference={'path': artifact['result_path'], 'sha256': file_digest(artifact['result_path'])},
                dual_logits_available=False, musical_quality_verified=False)
            result['analysis']['rhythm_model'] = observation
            result.setdefault('evidence', []).append(AdapterEvidence('rhythm_model', observation['method'],
                __version__, observation['status'], artifact['source_sha256'], artifact['duration_seconds'],
                22050, 'uncalibrated_model', deepcopy(artifact['configuration']),
                observation['checkpoint_sha256']).to_dict())
            result['capabilities'].append({'name': 'Learned beat/downbeat observations',
                'status': observation['status'], 'detail': 'Installed model hypotheses only; baseline remains primary, meter and musical quality are not established.'})
            return result
        from djai.fusion import attach_derived
        return attach_derived(report, **{branch.argument: artifact})

    def validate(self, report):
        from djai.contracts import validate_report
        validate_report(report)


_ORIGINAL_LOCAL_ADAPTERS = LocalAdapters
_ORIGINAL_DISCOVERY_METHODS = tuple(getattr(LocalAdapters, name)
    for name in ('discover', '_registry', '_local_assets'))
_ORIGINAL_REGISTRIES = tuple(sorted(LocalAdapters._registries.items()))


def _builtin_discovery_eligible(adapters):
    # Subclasses and overridden discovery methods keep their original behavior.
    names = ('discover', '_registry', '_local_assets', '_registries')
    return (type(adapters) is _ORIGINAL_LOCAL_ADAPTERS
            and not any(name in vars(adapters) for name in names)
            and tuple(getattr(type(adapters), name) for name in names[:3]) == _ORIGINAL_DISCOVERY_METHODS
            and tuple(sorted(type(adapters)._registries.items())) == _ORIGINAL_REGISTRIES)


def _captured_discovery(self, branch):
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
            manifest = _ORIGINAL_DISCOVERY_METHODS[1](module, name)
            if manifest is not None:
                return {'selection': backend, 'model': manifest,
                        'local_assets': _ORIGINAL_DISCOVERY_METHODS[2](module, manifest)}
        return None
    module, name = self._registries[branch.name]
    manifest = _ORIGINAL_DISCOVERY_METHODS[1](module, name)
    return None if manifest is None else {'selection': branch.name, 'model': manifest,
                                         'local_assets': _ORIGINAL_DISCOVERY_METHODS[2](module, manifest)}


def _initial_discovery(adapters, branch, capture):
    if capture is None:
        return deepcopy(adapters.discover(branch))
    token = _DISCOVERY_CAPTURE.set(capture)
    try:
        return deepcopy(adapters.discover(branch))
    finally:
        _DISCOVERY_CAPTURE.reset(token)


def _discovery_physical_continuity(path, original):
    # No callbacks or content cache: verify the original complete leaf/ancestor
    # snapshot captured by the streaming read. Later full-byte proofs remain.
    try:
        current = path.lstat()
        fields = (current.st_dev, current.st_ino, current.st_mode, current.st_nlink,
                  current.st_size, current.st_mtime_ns, current.st_ctime_ns)
        if (fields != original[0] or path.is_symlink() or not path.is_file()
                or path.resolve() != path or _queue_parents(path) != original[1]):
            raise ProvenanceChanged('Original discovery physical authority changed.')
    except OSError as error:
        raise ProvenanceChanged('Original discovery physical authority became unavailable.') from error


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
    if branch.name == 'rhythm_model':
        from djai.rhythm_worker import validate_observation
        validate_observation(artifact, report['source'])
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
        raise (ProvenanceChanged if branch.name == 'rhythm_model' else ValueError)('Worker evidence uses a different selected local model.')
    _bound_linked_authorities(artifact, folder)
    if branch.name == 'pitch' and 'recurrence_execution' in artifact:
        from .pyin_frontend import verify_implementation_sources
        execution = artifact['recurrence_execution']
        if not isinstance(execution, dict) or not isinstance(execution.get('implementation_sources'), list):
            raise ValueError('Pitch implementation authority is missing or malformed.')
        verify_implementation_sources(execution['implementation_sources'])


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
    def save(): write_json(folder/'result.json', record)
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
        for index, branch in enumerate(BRANCHES):
            pending_weight = sum(item.allocation_weight for item in BRANCHES[index:])
            row = {'name': branch.name, 'argument': branch.argument, 'status': 'pending',
                   'uncertainty': 'unavailable', 'network_used': False,
                   'allocation_weight': branch.allocation_weight, 'pending_allocation_weight': pending_weight}
            record['branches'].append(row)
            save()
            if branch.dependency and branch.dependency not in outputs:
                row.update(status='dependency_unavailable', reason='No verified '+branch.dependency+' artifact.')
                continue
            resources = _guard_resources(budget, adapters)
            allowance = budget.allowance(deadline, pending_weight, weight=branch.allocation_weight)
            if allowance < 1:
                row.update(status='deferred_budget', reason='Shared job reserves remaining sources and rendering.')
                continue
            if resources['available_mib'] < branch.minimum_available_mib:
                row.update(status='deferred_memory', reason='Optional branch admission headroom is unavailable.')
                continue
            started = budget.clock()
            try:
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
                allowance = budget.allowance(deadline, pending_weight, weight=branch.allocation_weight)
                if allowance < branch.minimum_startup_seconds:
                    row.update(status='deferred_budget',
                               reason='Optional worker startup allowance is unavailable after checkpoint verification.',
                               required_startup_allowance_seconds=branch.minimum_startup_seconds,
                               available_startup_allowance_seconds=max(0., allowance))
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
            if previous and previous.get('role') == 'pitch_implementation':
                raise ValueError('Original pitch implementation cannot be relabeled or recaptured.')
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
            linked = artifact.get('supervised_worker_artifact')
            if linked is not None:
                add(linked['path'], 'original_worker_'+name, linked['sha256'], True)
                add(linked['status_path'], 'worker_journal_'+name, linked['status_sha256'], True)
            if name == 'pitch' and 'recurrence_execution' in artifact:
                from .pyin_frontend import verify_implementation_sources
                originals = artifact['recurrence_execution']['implementation_sources']
                verify_implementation_sources(originals)
                for original in originals:
                    add(original['path'], 'pitch_implementation', original['sha256'])
                    if dependencies[original['path']]['bytes'] != original['bytes']:
                        raise ValueError('Original installed pitch source size changed.')
                    # Preserve the producer's original physical epoch, not an add() snapshot.
                    dependencies[original['path']] = {**deepcopy(original), 'role': 'pitch_implementation'}
            for asset in selected.get('local_assets', []):
                add(asset['path'], 'model_asset_'+name, asset['sha256'])
                if dependencies[asset['path']]['bytes'] != asset['bytes']:
                    raise ValueError('Selected automatic model/support size changed.')
        closure = {'policy_version': POLICY, 'source_sha256': report['source']['sha256'],
                   'manifest_path': str(manifest_path), 'map_path': str(map_path),
                   'full_music_understanding': False, 'dependencies': list(dependencies.values())}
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
        pitch_sources = []
        for row in closure['dependencies']:
            path = Path(row['path'])
            if (not path.is_absolute() or path.is_symlink() or path.resolve() != path or not path.is_file()
                    or str(path) in seen or type(row['bytes']) is not int or row['bytes'] < 0
                    or path.stat().st_size != row['bytes'] or file_digest(path) != row['sha256']):
                raise ValueError('Automatic dependency changed: '+str(path))
            seen.add(str(path))
            if row.get('role') == 'pitch_implementation':
                original = {key:value for key,value in row.items() if key != 'role'}
                pitch_sources.append(original)
        if pitch_sources:
            from .pyin_frontend import verify_implementation_sources
            verify_implementation_sources(pitch_sources)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise WorkerIntegrityError('Automatic whole-job dependency changed: '+str(error)) from error


PAIR_QUEUE_POLICY = 'automatic-pair-obligation-queue-v1'



def _queue_parents(path):
    result = []
    for parent in Path(path).parents:
        stamp = parent.lstat()
        if parent.is_symlink() or not parent.is_dir():
            raise ProvenanceChanged('Queued authority parent is aliased or missing.')
        result.append((str(parent), stamp.st_dev, stamp.st_ino, stamp.st_mode))
    return tuple(result)


def _queue_file_identity(path):
    """Original leaf/ancestor and streaming SHA proof; no external callbacks."""
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path or path.is_symlink():
        raise ProvenanceChanged('Queued authority must be an original absolute local leaf.')
    parents = _queue_parents(path)
    before = path.lstat()
    if not path.is_file() or before.st_nlink != 1:
        raise ProvenanceChanged('Queued authority is not a single-link regular file.')
    fields = lambda v: (v.st_dev, v.st_ino, v.st_mode, v.st_nlink, v.st_size, v.st_mtime_ns, v.st_ctime_ns)
    expected = fields(before)
    value = hashlib.sha256()
    with path.open('rb') as stream:
        if fields(os.fstat(stream.fileno()))[:6] != expected[:6]:
            raise ProvenanceChanged('Queued authority descriptor changed before read.')
        for block in iter(lambda: stream.read(1024*1024), b''):
            value.update(block)
        if fields(os.fstat(stream.fileno()))[:6] != expected[:6]:
            raise ProvenanceChanged('Queued authority descriptor changed during read.')
    if fields(path.lstat()) != expected or _queue_parents(path) != parents:
        raise ProvenanceChanged('Queued original leaf or ancestors changed during read.')
    return expected, parents, value.hexdigest()


def _queue_publish(path, value, previous=None):
    """Replace only our original manifest; retain a new map's original FD owner."""
    path = Path(path)
    parents = _queue_parents(path)
    if previous is None:
        if os.path.lexists(path):
            raise ProvenanceChanged('New queued publication already exists.')
    elif _queue_file_identity(path) != previous:
        raise ProvenanceChanged('Queued publication original owner or content changed.')
    raw = json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
    temporary = path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    owner, published = None, False
    try:
        with temporary.open('xb') as stream:
            initial = os.fstat(stream.fileno())
            owner = (initial.st_dev, initial.st_ino, initial.st_mode, initial.st_nlink)
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            final = os.fstat(stream.fileno())
            expected = (final.st_dev, final.st_ino, final.st_mode, final.st_nlink,
                        final.st_size, final.st_mtime_ns)
            if expected[:4] != owner:
                raise ProvenanceChanged('Queued publication descriptor owner changed.')
        held = _queue_file_identity(temporary)
        if held[0][:6] != expected or held[2] != hashlib.sha256(raw).hexdigest():
            raise ProvenanceChanged('Queued temporary publication differs from its original descriptor.')
        if _queue_parents(path) != parents:
            raise ProvenanceChanged('Queued publication destination ancestors changed.')
        if previous is None:
            if os.path.lexists(path):
                raise ProvenanceChanged('New queued publication appeared before rename.')
        elif _queue_file_identity(path) != previous:
            raise ProvenanceChanged('Queued publication original changed before rename.')
        os.replace(temporary, path)
        published = True
        proof = _queue_file_identity(path)
        # Rename may change ctime. Every other original descriptor field and
        # all bytes/ancestors remain required; no foreign inode is adopted.
        if proof[0][:6] != expected or proof[1] != parents or proof[2] != held[2]:
            raise ProvenanceChanged('Queued publication lost its original FD or bytes.')
        return proof
    except BaseException as error:
        for candidate in (temporary, path) if published else (temporary,):
            try:
                if os.path.lexists(candidate):
                    now = candidate.lstat()
                    if owner == (now.st_dev, now.st_ino, now.st_mode, now.st_nlink) and _queue_parents(candidate) == parents:
                        candidate.unlink()
            except BaseException as cleanup_error:
                error.add_note('Queued publication cleanup also failed: '+str(cleanup_error)[:2000])
        raise


class _AutomaticAnalysisSession:
    """One upload slot; reusable queue state without source-ID special cases.

    The original single-source path remains literal. This session reuses its
    source/artifact/final-map proof and finalization bodies. Pending admission
    is different from an attempted worker; attempted workers never re-enter.
    """
    def __init__(self, path, slot, output_root, budget, adapters):
        self.path = Path(path).resolve()
        if str(self.path).startswith('\\\\') or not self.path.is_file():
            raise ValueError('Automatic analysis needs a regular local source file.')
        self.slot, self.budget, self.adapters = slot, budget, adapters
        self.file_proofs = {}
        source_proof = self.retain_file(self.path)
        self.retain_file(Path(__file__).resolve())
        self.manifest_proof = None
        self.folder = Path(output_root).resolve()/('automatic-map-'+uuid.uuid4().hex)
        self.folder.mkdir(parents=True, exist_ok=False)
        self.record = {
            'policy_version': POLICY, 'scheduling_policy': PAIR_QUEUE_POLICY,
            'status': 'running', 'source_path': str(self.path),
            'source_sha256': source_proof[2],
            'manifest_path': str(self.folder/'result.json'), 'upload_slot': slot,
            'limits': {'deadline_monotonic': budget.deadline, 'memory_mib': budget.memory_mib,
                       'available_floor_mib': 256, 'render_reserve_seconds': budget.reserve_render,
                       'collection_size': 2, 'hard_preemption': 'enclosing_supervisor_required'},
            'branches': [{'name': branch.name, 'argument': branch.argument, 'status': 'pending',
                          'uncertainty': 'unavailable', 'network_used': False,
                          'allocation_weight': branch.allocation_weight,
                          'queue_terminal': False, 'admission_attempts': 0,
                          'worker_attempts': 0} for branch in BRANCHES],
            'network_used': False, 'full_music_understanding': False,
            'limitations': list(LIMITATIONS), 'orchestrator_sha256': file_digest(__file__)}
        self.report, self.outputs = None, {}
        self.save()

    def retain_file(self, path, expected=None):
        path = Path(path)
        proof = _queue_file_identity(path)
        if path in self.file_proofs and proof != self.file_proofs[path]:
            raise ProvenanceChanged('Previously retained queued authority changed.')
        if expected is not None and (proof[0][4] != expected['bytes'] or proof[2] != expected['sha256']):
            raise ProvenanceChanged('Queued authority differs from its declared original bytes.')
        self.file_proofs.setdefault(path, proof)
        return proof

    def retain_discovery(self, selected, capture):
        assets = [] if selected is None else selected.get('local_assets', [])
        expected_paths = [Path(asset['path']) for asset in assets]
        if len(expected_paths) != len(set(expected_paths)) or set(expected_paths) != set(capture.proofs):
            raise ProvenanceChanged('Original discovery proof membership differs.')
        for asset, path in zip(assets, expected_paths):
            original = capture.proofs[path]
            _discovery_physical_continuity(path, original)
            if original[0][4] != asset['bytes'] or original[2] != asset['sha256']:
                raise ProvenanceChanged('Selected JSON differs from original discovery bytes.')
            if path in self.file_proofs and self.file_proofs[path] != original:
                raise ProvenanceChanged('Previously retained model authority changed.')
            self.file_proofs.setdefault(path, original)

    def verify_final_semantics(self):
        """Callback-free comparison with saved originals after the last clock."""
        try:
            saved_record = json.loads((self.folder/'result.json').read_text(encoding='utf-8'))
            if saved_record != self.record:
                raise ProvenanceChanged('Saved queued manifest differs from final in-memory record.')
            map_path = self.folder/'analysis.json'
            if Path(saved_record['map_path']) != map_path:
                raise ProvenanceChanged('Final queued map path changed.')
            saved_map = json.loads(map_path.read_text(encoding='utf-8'))
            if (saved_map != self.report
                    or digest(self.report) != saved_record['map_semantic_sha256']
                    or file_digest(map_path) != saved_record['map_sha256']):
                raise ProvenanceChanged('Saved queued map differs from final in-memory report.')
            rows = {row['name']: row for row in saved_record['branches']
                    if row['status'] == 'complete'}
            if set(self.outputs) != set(rows):
                raise ProvenanceChanged('Final queued artifact membership changed.')
            for name, row in rows.items():
                artifact = self.outputs[name]
                if (digest(artifact) != row['artifact_semantic_sha256']
                        or json.loads(Path(row['result_path']).read_text(encoding='utf-8')) != artifact
                        or digest(row['selection']) != row['selection_sha256']):
                    raise ProvenanceChanged('Saved queued artifact/model differs from final memory.')
        except FatalAnalysisError:
            raise
        except (OSError, ValueError, TypeError, KeyError) as error:
            raise ProvenanceChanged('Final queued semantic proof failed: '+str(error)) from error

    def verify_file_proofs(self):
        # This is the last barrier. No budget.clock or observer callback here.
        for path, original in self.file_proofs.items():
            if _queue_file_identity(path) != original:
                if path == self.path:
                    raise SourceChanged('Original upload physical identity or bytes changed.')
                raise ProvenanceChanged('Original queued artifact/model/code/map identity changed.')
        if _queue_file_identity(self.folder/'result.json') != self.manifest_proof:
            raise ProvenanceChanged('Original queued manifest identity changed.')

    def baseline(self):
        _guard_resources(self.budget, self.adapters)
        self.verify_source()
        self.report = self.adapters.baseline(self.path, self.folder/'cache')
        self.verify_source()
        self.adapters.validate(self.report)
        if self.report['source']['sha256'] != self.record['source_sha256']:
            raise SourceChanged('Baseline map belongs to a different original source.')
        _guard_resources(self.budget, self.adapters)
        self.record['baseline_complete'] = True
        self.save()

    def attempt(self, index, reserve_other, original_analysis_deadline, before_launch):
        branch, row = BRANCHES[index], self.record['branches'][index]
        if row['queue_terminal'] or row['worker_attempts']:
            raise ProvenanceChanged('A terminal or already attempted worker cannot be queued again.')
        row['admission_attempts'] += 1
        if branch.dependency and branch.dependency not in self.outputs:
            prerequisite = next(r for r in self.record['branches'] if r['name'] == branch.dependency)
            row.update(status='dependency_unavailable', reason='No verified '+branch.dependency+' artifact.')
            row['queue_terminal'] = prerequisite['queue_terminal']
            self.save()
            return row['queue_terminal']
        resources = _guard_resources(self.budget, self.adapters)
        before_launch()
        allowance = max(0., original_analysis_deadline-self.budget.clock()-reserve_other)
        if allowance < branch.minimum_startup_seconds:
            row.update(status='deferred_budget', reason='All other unfinished startup reservations and rendering remain protected.',
                       required_startup_allowance_seconds=branch.minimum_startup_seconds,
                       available_startup_allowance_seconds=allowance)
            self.save()
            return False
        if resources['available_mib'] < branch.minimum_available_mib:
            row.update(status='deferred_memory', reason='Optional branch admission headroom is unavailable.')
            self.save()
            return False
        started = self.budget.clock()
        primary_error = None
        capture = (_DiscoveryCapture(self.budget.clock, original_analysis_deadline)
                   if _builtin_discovery_eligible(self.adapters) else None)
        stage = ({'registry_seconds': None, 'asset_capture_seconds': None,
                  'discovery_seconds': None, 'pregrant_seconds': None,
                  'grant_to_artifact_retention_seconds': None, 'post_worker_seconds': None}
                 if capture is not None else None)
        worker_started = artifact_retained_at = None
        try:
            selected = _initial_discovery(self.adapters, branch, capture)
            if capture is not None:
                stage.update(capture.costs)
                stage['discovery_seconds'] = capture.sample()-started
                # Last timing callback is before this original continuity proof.
                if not _builtin_discovery_eligible(self.adapters):
                    raise ProvenanceChanged('Built-in discovery changed during capture.')
                self.retain_discovery(selected, capture)
            elif selected is not None:
                for asset in selected.get('local_assets', []):
                    self.retain_file(Path(asset['path']), asset)
            self.verify_source()
            resources = _guard_resources(self.budget, self.adapters)
            before_launch()
            if selected is None:
                if 'selection' in row:
                    raise ProvenanceChanged('An originally selected deferred checkpoint disappeared.')
                row.update(status='unavailable', queue_terminal=True,
                           reason='No verified local checkpoint; no download attempted.')
                return True
            if 'selection' in row and (selected != row['selection'] or digest(selected) != row['selection_sha256']):
                raise ProvenanceChanged('An originally selected deferred checkpoint changed.')
            if 'selection' not in row:
                row['selection'], row['selection_sha256'] = deepcopy(selected), digest(selected)
            resources = _guard_resources(self.budget, self.adapters)
            before_launch()
            if resources['available_mib'] < branch.minimum_available_mib:
                row.update(status='deferred_memory', reason='Checkpoint verification consumed admission headroom.')
                return False
            # Last observer has finished. Use the original collection boundary,
            # reserve every OTHER unfinished obligation, then sample time once.
            grant_time = self.budget.clock()
            allowance = max(0., original_analysis_deadline-grant_time-reserve_other)
            row['other_unfinished_startup_reserve_seconds'] = reserve_other
            if capture is not None:
                stage['pregrant_seconds'] = grant_time-started
                if not _builtin_discovery_eligible(self.adapters):
                    raise ProvenanceChanged('Built-in discovery changed after retention.')
                # Resource/clock observers may have changed a captured asset.
                for path, original_proof in capture.proofs.items():
                    _discovery_physical_continuity(path, original_proof)
            if allowance < branch.minimum_startup_seconds:
                row.update(status='deferred_budget', reason='Startup allowance unavailable after checkpoint verification.',
                           required_startup_allowance_seconds=branch.minimum_startup_seconds,
                           available_startup_allowance_seconds=allowance)
                return False
            row['timeout_seconds'] = min(600., allowance)
            row['worker_attempts'] = 1
            worker_started = grant_time if capture is not None else None
            artifact = self.adapters.execute(branch, self.path, self.folder, selected, self.outputs,
                                             row['timeout_seconds'], self.budget.memory_mib)
            self.retain_file(Path(artifact['result_path']))
            linked = artifact.get('supervised_worker_artifact')
            if linked is not None:
                self.retain_file(Path(linked['path']))
                self.retain_file(Path(linked['status_path']))
            if branch.name == 'pitch' and 'recurrence_execution' in artifact:
                for original in artifact['recurrence_execution']['implementation_sources']:
                    self.retain_file(Path(original['path']), original)
            if capture is not None:
                # Retain all returned originals before this observer-capable clock.
                artifact_retained_at = capture.sample()
                stage['grant_to_artifact_retention_seconds'] = artifact_retained_at-worker_started
            self.verify_source()
            _guard_resources(self.budget, self.adapters)
            before_launch()
            _bound_artifact(artifact, self.report, self.folder, selected, branch)
            if self.adapters.discover(branch) != selected:
                raise ValueError('Selected local checkpoint changed during analysis.')
            attached = self.adapters.attach(self.report, branch, artifact)
            self.adapters.validate(attached)
            self.report = attached
            self.outputs[branch.name] = deepcopy(artifact)
            row.update(status='complete', queue_terminal=True, uncertainty='uncalibrated_model',
                       capability_status=artifact.get('capability_status', 'candidate_output'),
                       coverage_status='unvalidated', result_path=artifact['result_path'],
                       artifact_sha256=file_digest(artifact['result_path']),
                       artifact_semantic_sha256=digest(artifact), resources=artifact.get('resources'))
            return True
        except FatalAnalysisError as error:
            primary_error = error
            raise
        except (ValueError, RuntimeError, OSError, ImportError, KeyError, TypeError) as error:
            row.update(status='failed', queue_terminal=True,
                       error={'type': type(error).__name__, 'message': str(error)[:2000]})
            return True
        except BaseException as error:
            primary_error = error
            raise
        finally:
            try:
                finished = self.budget.clock()
                row['elapsed_seconds'] = row.get('elapsed_seconds', 0.)+max(0., finished-started)
                if stage is not None:
                    if artifact_retained_at is not None:
                        stage['post_worker_seconds'] = max(0., finished-artifact_retained_at)
                    # One fixed-size record per finite admission, at most15.
                    row.setdefault('discovery_stage_costs', []).append(stage)
                self.save()
            except BaseException as finalization_error:
                if primary_error is None:
                    raise
                secondary = {'stage': 'attempt_finalization', 'type': type(finalization_error).__name__,
                             'message': str(finalization_error)[:2000]}
                existing = getattr(primary_error, 'secondary_errors', [])
                primary_error.secondary_errors = (existing if isinstance(existing, list) else [])+[secondary]
                primary_error.add_note('Queued attempt finalization also failed: '+str(finalization_error)[:2000])

    def fail(self, error):
        self.record.update(status='failed', error={'type': type(error).__name__, 'message': str(error)[:2000]})
        try:
            self.save()
        except BaseException as persistence_error:
            secondary = {'stage': 'failure_journal', 'type': type(persistence_error).__name__,
                         'message': str(persistence_error)[:2000]}
            existing = getattr(error, 'secondary_errors', [])
            error.secondary_errors = (existing if isinstance(existing, list) else [])+[secondary]
            error.add_note('Failed-state journal could not be persisted: '+str(persistence_error)[:2000])
    def save(self):
        self.manifest_proof = _queue_publish(self.folder/'result.json', self.record, self.manifest_proof)

    def verify_source(self):
        self.budget.guard_analysis()
        try:
            actual = file_digest(self.path)
        except OSError as error:
            raise SourceChanged('Original source became unavailable during automatic analysis.') from error
        if actual != self.record['source_sha256']:
            raise SourceChanged('Original source changed during automatic analysis.')

    def verify_snapshots(self):
        try:
            if file_digest(self.path) != self.record['source_sha256']:
                raise SourceChanged('Original source changed during automatic analysis.')
        except OSError as error:
            raise SourceChanged('Original source became unavailable during automatic analysis.') from error
        try:
            if file_digest(__file__) != self.record['orchestrator_sha256']:
                raise ProvenanceChanged('Automatic orchestrator changed during analysis.')
            for implementation in self.record.get('recurrence_implementations', []):
                implementation_path = Path(implementation['path'])
                if implementation_path.is_symlink() or not implementation_path.is_file() or implementation_path.stat().st_size != implementation['bytes'] or (file_digest(implementation_path) != implementation['sha256']):
                    raise ProvenanceChanged('Recurrence implementation changed during analysis.')
            rows = {row['name']: row for row in self.record['branches']}
            for branch in BRANCHES:
                if branch.name not in self.outputs:
                    continue
                row, artifact = (rows[branch.name], self.outputs[branch.name])
                _bound_artifact(artifact, self.report, self.folder, row['selection'], branch)
                if file_digest(artifact['result_path']) != row['artifact_sha256'] or digest(artifact) != row['artifact_semantic_sha256'] or digest(row['selection']) != row['selection_sha256']:
                    raise ProvenanceChanged('Completed ' + branch.name + ' artifact/model identity changed.')
                for asset in row['selection'].get('local_assets', []):
                    model_path = Path(asset['path'])
                    if model_path.is_symlink() or not model_path.is_file() or model_path.stat().st_size != asset['bytes'] or (file_digest(model_path) != asset['sha256']):
                        raise ProvenanceChanged('Completed ' + branch.name + ' model asset identity changed.')
            if 'map_path' in self.record:
                saved_map = Path(self.record['map_path'])
                if file_digest(saved_map) != self.record['map_sha256'] or digest(self.report) != self.record['map_semantic_sha256'] or json.loads(saved_map.read_text(encoding='utf-8')) != self.report:
                    raise ProvenanceChanged('Saved automatic map changed before publication.')
            if json.loads((self.folder / 'result.json').read_text(encoding='utf-8')) != self.record:
                raise ProvenanceChanged('Saved automatic manifest differs from the validated record.')
        except FatalAnalysisError:
            raise
        except (ValueError, OSError, KeyError, TypeError) as error:
            raise ProvenanceChanged('Automatic final artifact identity check failed: ' + str(error)) from error
        now = self.budget.clock()
        if now >= self.budget.deadline:
            raise BudgetExceeded('The whole mix-job deadline expired.')
        if now >= self.budget.deadline - self.budget.reserve_render:
            raise BudgetExceeded('Analysis consumed the time reserved for rendering.')

    def verify_completed(self):
        self.verify_source()
        _guard_resources(self.budget, self.adapters)
        if file_digest(__file__) != self.record['orchestrator_sha256']:
            raise ProvenanceChanged('Automatic orchestrator changed during analysis.')
        rows = {row['name']: row for row in self.record['branches']}
        for branch in BRANCHES:
            if branch.name not in self.outputs:
                continue
            row, artifact = (rows[branch.name], self.outputs[branch.name])
            try:
                _bound_artifact(artifact, self.report, self.folder, row['selection'], branch)
                if file_digest(artifact['result_path']) != row['artifact_sha256'] or digest(artifact) != row['artifact_semantic_sha256'] or digest(row['selection']) != row['selection_sha256'] or (self.adapters.discover(branch) != row['selection']):
                    raise ValueError('Previously completed artifact/model identity changed.')
            except FatalAnalysisError:
                raise
            except (ValueError, OSError, ImportError, KeyError, TypeError) as error:
                raise ProvenanceChanged('Completed ' + branch.name + ' provenance changed: ' + str(error)) from error
            _guard_resources(self.budget, self.adapters)
        self.verify_source()
        self.verify_snapshots()

    def finish(self):
        self.save()
        self.verify_completed()
        self.budget.guard_analysis()
        from djai import fusion, lyric_recurrence, voice_activity_query
        self.record['recurrence_implementations'] = [{'path': str(Path(module.__file__).resolve()), 'sha256': file_digest(module.__file__), 'bytes': Path(module.__file__).stat().st_size} for module in (lyric_recurrence, fusion, voice_activity_query)]
        for implementation in self.record['recurrence_implementations']:
            self.retain_file(Path(implementation['path']), implementation)
        self.save()
        self.report = fusion.attach_recurrence(self.report)
        self.budget.guard_analysis()
        self.verify_completed()
        self.report = deepcopy(self.report)
        self.report['processing'].update(status='partial', music_understanding_status='partial', automatic_policy=POLICY, automatic_branches=deepcopy(self.record['branches']), automatic_manifest_path=str(self.folder / 'result.json'), full_music_understanding=False)
        for row in self.record['branches']:
            if row['status'] != 'complete':
                self.report['warnings'].append('Automatic ' + row['name'] + ': ' + row['status'] + '. ' + row.get('reason', ''))
                self.report['capabilities'].append({'name': 'Automatic ' + row['name'], 'status': 'failed' if row['status'] == 'failed' else 'unavailable', 'detail': row.get('reason', row.get('error', {}).get('message', 'Unavailable evidence.'))})
        self.adapters.validate(self.report)
        map_path = self.folder / 'analysis.json'
        self.file_proofs[map_path] = _queue_publish(map_path, self.report)
        self.verify_completed()
        if json.loads(map_path.read_text(encoding='utf-8')) != self.report:
            raise ProvenanceChanged('Saved automatic map changed before publication.')
        self.record.update(status='partial', map_path=str(map_path), map_sha256=file_digest(map_path), map_semantic_sha256=digest(self.report))
        self.save()
        self.verify_completed()
        return self.report



def _run_obligation_queue(sessions, budget, original_analysis_deadline, before_launch):
    """Finite serial queue: branch declaration order, then upload ordinal.

    Only terminal state advances permit another admission inspection. There are
    M terminal advances and at most M+1 inspections per node. Dependencies that
    cannot currently run remain reserved; execution is never replayed. This
    mechanism is collection-generic, although its current public admission is a
    two-upload pilot. Startup reservations do not promise worker completion.
    """
    nodes = [(session, index) for index in range(len(BRANCHES)) for session in sessions]
    last_generation = [-1]*len(nodes)
    generation = 0
    while any(not session.record['branches'][index]['queue_terminal'] for session, index in nodes):
        before = generation
        for ordinal, (session, index) in enumerate(nodes):
            row = session.record['branches'][index]
            if row['queue_terminal'] or last_generation[ordinal] == generation:
                continue
            last_generation[ordinal] = generation
            reserve_other = sum(BRANCHES[j].minimum_startup_seconds for other, j in nodes
                                if (other is not session or j != index)
                                and not other.record['branches'][j]['queue_terminal'])
            reserve_other += budget.reserve_baseline*sum(not s.record.get('baseline_complete', False) for s in sessions)
            if session.attempt(index, reserve_other, original_analysis_deadline, before_launch):
                generation += 1
            if generation > len(nodes) or row['admission_attempts'] > len(nodes)+1:
                raise ProvenanceChanged('Finite queue admission bound exceeded.')
        budget.guard_analysis()
        before_launch()
        if generation == before:
            # No progress is not a worker retry or a new timer. Finish with
            # explicit unavailable/deferred evidence for every residual node.
            for session, index in nodes:
                row = session.record['branches'][index]
                if not row['queue_terminal']:
                    if row['status'] == 'pending':
                        row.update(status='deferred_budget', reason='No terminal progress in the finite queue.')
                    row.update(queue_terminal=True, queue_settlement='no_progress')
            for session in sessions:
                session.save()
            break
    return generation


def analyze_automatic_pair(paths, *, output_root, budget, adapters=None):
    """Analyze exactly two uploads with one immutable whole-job budget.

    This scheduling pilot uses existing workers and startup floors unchanged.
    It does not grant 3â€“20-source eligibility: their existing route remains in
    place. Twenty sets of all branch floors alone total 1060 seconds, exceeding
    600 before baselines/rendering; that case needs a separate declared policy.
    No claim is made that two natural songs finish within the current deadline.
    """
    if not isinstance(paths, (list, tuple)) or len(paths) != 2:
        raise ValueError('The queued analysis pilot admits exactly two upload slots.')
    if (not isinstance(budget, SharedJobBudget) or budget.reserve_render != 90.
            or budget.reserve_baseline != 10. or budget.memory_mib != 3072):
        raise ValueError('The queue requires the original shared budget and unchanged 90/10/3072 policy.')
    adapters = LocalAdapters() if adapters is None else adapters
    original = (budget.deadline, budget.reserve_render, budget.reserve_baseline,
                budget.memory_mib, budget.clock, budget.supervisor_guard)
    analysis_deadline = original[0]-original[1]
    sessions = []
    def original_sources():
        if (budget.deadline, budget.reserve_render, budget.reserve_baseline,
                budget.memory_mib, budget.clock, budget.supervisor_guard) != original:
            raise ProvenanceChanged('The original collection deadline or guard changed.')
        for session in sessions:
            try:
                if file_digest(session.path) != session.record['source_sha256']:
                    raise SourceChanged('An original upload changed during collection analysis.')
            except OSError as error:
                raise SourceChanged('An original upload became unavailable during collection analysis.') from error
        if original[4]() >= analysis_deadline:
            raise BudgetExceeded('Analysis consumed the time reserved for rendering.')
    try:
        # Capture BOTH before the first baseline, registry or resource observer.
        for slot, path in enumerate(paths):
            sessions.append(_AutomaticAnalysisSession(path, slot, output_root, budget, adapters))
        original_sources()
        for session in sessions:
            session.baseline()
            original_sources()
        _run_obligation_queue(sessions, budget, analysis_deadline, original_sources)
        reports = [session.finish() for session in sessions]
        for session in sessions:
            session.verify_completed()
        # All observer-capable checks precede this last full collection proof.
        # No later resource/registry/supervisor callback can alter an earlier map.
        original_sources()
        for session in sessions:
            session.verify_snapshots()
        original_sources()
        # The last clock invocation above is treated as an observer. Reprove
        # every original authority afterwards, with no later callbacks.
        if ((budget.deadline, budget.reserve_render, budget.reserve_baseline, budget.memory_mib) != original[:4]
                or budget.clock is not original[4] or budget.supervisor_guard is not original[5]):
            raise ProvenanceChanged('The final clock observation changed the original budget or guard.')
        for session in sessions:
            session.verify_final_semantics()
        for session in sessions:
            session.verify_file_proofs()
        return reports
    except BaseException as error:
        for session in sessions:
            session.fail(error)
        raise
