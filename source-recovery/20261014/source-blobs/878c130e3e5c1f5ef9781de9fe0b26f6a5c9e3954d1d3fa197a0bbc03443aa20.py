"""Bounded workers with fatal supervision and observed PID/birth ownership.

Remembered identity cleanup does not cover unseen descendants. Pre-execution
Windows Job Object containment remains a separate required capability.
"""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
import psutil
from .audio import ROOT, probe, _hidden
from .cache import file_hash, atomic_json


class WorkerFatalError(RuntimeError):
    """An execution failure optional-model adapters must not suppress."""


class WorkerIntegrityError(WorkerFatalError):
    """Source, code, request, artifact or publication binding failed."""


class WorkerResourceError(WorkerFatalError):
    """The job exceeded a supervised memory, floor or wall-time budget."""


class WorkerCleanupError(WorkerFatalError):
    """Owned identity or bounded exit could not be verified."""


MAX_JSON_BYTES = 32*1024**2
CLEANUP_SECONDS = 5.


def _reject_constant(value):
    raise ValueError('Nonfinite JSON value: '+value)


def _read_bound(path):
    try:
        if path.is_symlink() or path.resolve() != path:
            raise ValueError('Worker artifact is aliased outside its recorded path.')
        if path.stat().st_size > MAX_JSON_BYTES:
            raise ValueError('Worker artifact exceeds its 32 MiB JSON budget.')
        with path.open('rb') as stream:
            data = stream.read(MAX_JSON_BYTES+1)
        if len(data) > MAX_JSON_BYTES:
            raise ValueError('Worker artifact exceeds its 32 MiB JSON budget.')
        identity = hashlib.sha256(data).hexdigest()
        value = json.loads(data.decode('utf-8'), parse_constant=_reject_constant)
        if not isinstance(value, dict) or file_hash(path) != identity:
            raise ValueError('Artifact changed during its bound read or is not an object.')
        return value, identity
    except (OSError, ValueError, TypeError, UnicodeError) as error:
        raise WorkerIntegrityError('Cannot bind worker artifact '+str(path)+': '+str(error)) from error


def _write_bound(path, value):
    try:
        intended = json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))
        atomic_json(path, value)
    except (OSError, ValueError, TypeError) as error:
        raise WorkerIntegrityError('Cannot publish worker artifact '+str(path)+': '+str(error)) from error
    actual, identity = _read_bound(path)
    if actual != intended:
        raise WorkerIntegrityError('Published artifact differs from its intended object: '+str(path))
    return identity


def _implementation_paths():
    return sorted({Path(__file__).resolve(), *Path(ROOT, 'src', 'djai').rglob('*.py')})


class _ObservedTree:
    """Retain known children across root exit; do not adopt a reused root PID."""
    def __init__(self, process):
        self.process = process
        self.root_birth = None
        self.owned = {}

    def discover(self, *, initial=False):
        try:
            root = psutil.Process(self.process.pid)
            birth = root.create_time()
            if self.root_birth is None:
                self.root_birth = birth
                self.owned[root.pid] = birth
            elif birth != self.root_birth:
                return
            children = root.children(recursive=True)
            # Enumeration can race with root exit/PID replacement. Inspect a
            # fresh root object after enumeration before adopting any rows;
            # keep previously remembered genuine identities if it changed.
            current_root = psutil.Process(self.process.pid)
            if current_root.create_time() != self.root_birth or not current_root.is_running():
                return
            for process in [root, *children]:
                try:
                    birth = process.create_time()
                    if process.pid not in self.owned:
                        self.owned[process.pid] = birth
                except psutil.NoSuchProcess:
                    pass
        except psutil.NoSuchProcess as error:
            if initial or self.process.poll() is None:
                raise WorkerCleanupError('Cannot establish the launched worker ownership identity.') from error
        except psutil.AccessDenied as error:
            raise WorkerCleanupError('Cannot discover owned worker identities.') from error

    def live(self):
        group = []
        for pid, birth in list(self.owned.items()):
            try:
                current = psutil.Process(pid)
                if current.create_time() == birth and current.is_running():
                    group.append(current)
            except psutil.NoSuchProcess:
                pass
            except psutil.AccessDenied as error:
                raise WorkerCleanupError('Cannot verify remembered process '+str(pid)) from error
        return group

    def rss(self):
        self.discover()
        rss = 0
        for current in self.live():
            try:
                if current.create_time() == self.owned[current.pid] and current.is_running():
                    rss += current.memory_info().rss
            except psutil.NoSuchProcess:
                pass
            except psutil.AccessDenied as error:
                raise WorkerCleanupError('Cannot measure remembered process memory.') from error
        return rss

    def stop(self):
        deadline = time.monotonic()+CLEANUP_SECONDS
        problems = []
        try:
            self.discover()
        except WorkerCleanupError as error:
            problems.append(str(error))
        # Stop retained identities independently so a denied identity cannot
        # prevent cleanup of the other remembered members.
        for pid, birth in reversed(list(self.owned.items())):
            try:
                current = psutil.Process(pid)
                if current.create_time() == birth and current.is_running():
                    current.kill()
            except psutil.NoSuchProcess:
                pass
            except psutil.AccessDenied:
                problems.append('Cannot stop remembered process '+str(pid))
        if self.process.poll() is None:
            try:
                if os.name == 'nt':
                    self.process.kill()  # Original Windows process handle.
                elif self.root_birth is not None:
                    current = psutil.Process(self.process.pid)
                    if current.create_time() == self.root_birth:
                        current.kill()
            except psutil.NoSuchProcess:
                pass
            except (psutil.AccessDenied, OSError) as error:
                problems.append('Cannot stop launched root: '+str(error))
        try:
            self.process.wait(timeout=max(.001, deadline-time.monotonic()))
        except (subprocess.TimeoutExpired, OSError) as error:
            raise WorkerCleanupError('Root did not stop within the cleanup deadline.') from error
        while self.live():
            remaining = deadline-time.monotonic()
            if remaining <= 0:
                raise WorkerCleanupError('Remembered descendants did not stop within the cleanup deadline.')
            time.sleep(min(.05, remaining))
        if self.root_birth is None or problems:
            raise WorkerCleanupError('; '.join(problems) or 'Initial ownership was not established.')


def run_worker(path: Path, output_root: Path, *, module: str, result_name: str, parameters: dict,
               timeout_seconds: float = 1800, memory_mib: int = 3072, _isolated=None) -> dict:
    expected = {'djai.stems_worker': 'separation.json', 'djai.htdemucs_worker': 'separation.json',
                'djai.lyrics_worker': 'lyrics.json', 'djai.basic_pitch_worker': 'polyphonic-notes.json',
                'djai.pitch_worker': 'pitch.json', 'djai.vocal_worker': 'sound-evidence.json',
                'djai.structure_worker': 'structure.json', 'djai.beat_frontend_worker': 'beat-frontends.json',
                'djai.clap_worker': 'similarity.json', 'djai.lyrics_policy_diagnostic_worker': 'lyrics-policy-diagnostic.json',
                'djai.turbo_probe_worker': 'turbo-probe.json', 'djai.veracity_probe_worker': 'veracity-probe.json',
                'djai.veracity_activity_worker': 'voice-activity.json',
                'djai.rhythm_worker': 'rhythm-model.json',
                'djai.pcm_normalize_worker': 'normalized-pcm.json'}
    if _isolated is not None:
        if (not isinstance(_isolated,dict) or _isolated.get('policy') != 'direct-installed-spleeter-v1'
                or module != 'djai.spleeter_worker' or result_name != 'separation.json'):
            raise WorkerIntegrityError('Invalid internal isolated launch authority.')
        expected[module] = result_name
    if expected.get(module) != result_name:
        raise ValueError('Unsupported local worker.')
    if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds) or not 1 <= timeout_seconds <= 14400
            or isinstance(memory_mib, bool) or not isinstance(memory_mib, (int, float))
            or not math.isfinite(memory_mib) or not 512 <= memory_mib <= 6144):
        raise ValueError('Invalid worker resource settings.')
    # The caller's allowance includes source/code/request preflight. Isolated
    # callers retain the earlier start captured before selected-runtime checks.
    started = time.monotonic() if _isolated is None else _isolated['started']
    path = path.resolve()
    try:
        identity = file_hash(path)
        before = path.stat()
    except OSError as error:
        raise WorkerIntegrityError('Cannot freeze source before header validation.') from error
    try:
        source = probe(path)
    except Exception as error:
        raise WorkerIntegrityError('Cannot bind the source header before launch.') from error
    try:
        after = path.stat()
        if ((before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)
                or file_hash(path) != identity):
            raise WorkerIntegrityError('Original source changed during header validation.')
        from .pyin_frontend import _read_source
        implementation_originals = {str(p): _read_source(p) for p in _implementation_paths()}
        implementation = {name: row['sha256'] for name, row in implementation_originals.items()}
    except (OSError, ValueError) as error:
        raise WorkerIntegrityError('Cannot freeze source/implementation before launch.') from error
    if _isolated is not None:
        implementation.update(_isolated['implementation_hashes'])
        for name, expected in _isolated['implementation_hashes'].items():
            original = _read_source(Path(name))
            if original['sha256'] != expected:
                raise WorkerIntegrityError('Isolated source changed before original owner capture.')
            implementation_originals.setdefault(name, original)
    destination = output_root.resolve()/('job-'+uuid.uuid4().hex)
    try:
        destination.mkdir(parents=True, exist_ok=False)
    except OSError as error:
        raise WorkerIntegrityError('Cannot create the owned worker publication directory.') from error
    job = dict(parameters, source=str(path), source_sha256=identity, destination=str(destination))
    request_path = destination/'job.json'
    request_hash = _write_bound(request_path, job)
    status_path = destination/'job-status.json'
    result_path = destination/result_name
    status = {'status': 'running', 'source_sha256': identity, 'source_header': source,
              'request_sha256': request_hash, 'implementation_hashes': implementation,
              'cleanup_complete': False, 'cleanup_state': 'not_started',
              'containment_mode': 'observed_pid_birth', 'unobserved_descendants_excluded': True,
              'limits': {'timeout_seconds': timeout_seconds, 'memory_mib': memory_mib,
                         'available_memory_floor_mib': 256, 'cleanup_seconds': CLEANUP_SECONDS}}
    _write_bound(status_path, status)
    environment = dict(os.environ, OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', PYTHONUTF8='1')
    if _isolated is not None:
        environment.update(CUDA_VISIBLE_DEVICES='-1',TF_NUM_INTRAOP_THREADS='2',TF_NUM_INTEROP_THREADS='2',
                           PYTHONDONTWRITEBYTECODE='1')
    peak = 0
    process = None
    owner = None
    result = None
    raw_result_hash = None
    primary = None
    primary_traceback = None
    secondary = []

    def verify_authorities(result_hash=None, terminal_status_hash=None):
        try:
            if destination.resolve() != destination:
                raise WorkerIntegrityError('Owned worker directory changed to an aliased path.')
            after = path.stat()
            if ((before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)
                    or file_hash(path) != identity):
                raise WorkerIntegrityError('Original source changed during inference/publication.')
            wanted = dict.fromkeys(str(p) for p in _implementation_paths())
            if _isolated is not None: wanted.update(dict.fromkeys(_isolated['implementation_hashes']))
            if list(wanted) != list(implementation):
                raise WorkerIntegrityError('Worker implementation inventory changed.')
            if any(file_hash(Path(name)) != value for name, value in implementation.items()):
                raise WorkerIntegrityError('Worker implementation changed during inference/publication.')
            request, current = _read_bound(request_path)
            if current != request_hash or request != job:
                raise WorkerIntegrityError('Worker request changed during inference/publication.')
            if result_hash is not None and file_hash(result_path) != result_hash:
                raise WorkerIntegrityError('Worker result changed during cleanup/publication.')
            if terminal_status_hash is not None:
                terminal, current = _read_bound(status_path)
                if current != terminal_status_hash or terminal != status:
                    raise WorkerIntegrityError('Terminal worker status changed after publication/observation.')
            if _isolated is not None:
                contract = _isolated['contract']
                if (contract._json(_isolated['selection']) != _isolated['selection_json']
                        or contract._json(_isolated['caller_selection']) != _isolated['selection_json']):
                    raise WorkerIntegrityError('Original isolated selection expectations changed.')
                contract.assert_frozen(_isolated['selection'])
                for dependency in _isolated.get('dependencies',[]):
                    contract._file(dependency['path'],dependency)
                if _isolated.get('execution') is not None:
                    if result.get('isolated_execution') != _isolated['execution']:
                        raise WorkerIntegrityError('Isolated execution closure changed after validation.')
            # Last observer/contract reads precede the original code-owner proof.
            current_paths = dict.fromkeys(str(p) for p in _implementation_paths())
            if _isolated is not None: current_paths.update(dict.fromkeys(_isolated['implementation_hashes']))
            if list(current_paths) != list(implementation_originals):
                raise WorkerIntegrityError('Original recursive worker inventory changed.')
            for name, original in implementation_originals.items():
                _read_source(Path(name), original)
        except (OSError,ValueError,KeyError,TypeError) as error:
            raise WorkerIntegrityError('Cannot verify worker input/code/result bindings.') from error

    def sample_and_guard():
        nonlocal peak
        peak = max(peak, owner.rss())
        if peak > memory_mib*1024**2:
            raise WorkerResourceError('Worker exceeded its process memory budget.')
        try:
            available = psutil.virtual_memory().available
        except Exception as error:
            raise WorkerResourceError('Cannot verify the available-memory floor.') from error
        if available < 256*1024**2:
            raise WorkerResourceError('Worker stopped at the available-memory floor.')
        if time.monotonic()-started > timeout_seconds:
            raise WorkerResourceError('Worker exceeded its time budget.')

    try:
        verify_authorities()
        if time.monotonic()-started > timeout_seconds:
            raise WorkerResourceError('Worker allowance exhausted during preflight before process launch.')
        with (destination/'worker.log').open('w', encoding='utf-8') as log:
            try:
                command = [sys.executable,'-m',module,str(request_path)]
                if _isolated is not None:
                    root = Path(_isolated['selection']['runtime_root'])
                    runtime = _isolated['selection']['runtime']
                    command = [str(root/runtime['interpreter']),'-I','-B',str(root/runtime['worker']),
                               '--request-sha256',request_hash,str(request_path)]
                process = subprocess.Popen(command,
                            cwd=ROOT, env=environment, stdout=log, stderr=log, **_hidden())
            except OSError as error:
                raise WorkerFatalError('Cannot launch the approved local inference worker.') from error
            owner = _ObservedTree(process)
            owner.discover(initial=True)
            status['cleanup_state'] = 'active'
            while process.poll() is None:
                sample_and_guard()
                time.sleep(.2)
            # Check remembered descendant RSS/budgets after root exit, before
            # cleaning those identities. Root success alone is insufficient.
            sample_and_guard()
            verify_authorities()
            if process.returncode:
                error_path = destination/'worker-error.json'
                detail = 'See worker.log.'
                if error_path.exists():
                    error, _ = _read_bound(error_path)
                    detail = str(error.get('error', detail))[:2000]
                raise WorkerFatalError('Unclassified inference worker failure: '+detail)
        result, raw_result_hash = _read_bound(result_path)
        if result.get('source_sha256') != identity or result.get('status') != 'complete':
            raise WorkerIntegrityError('Worker returned incomplete or mismatched results.')
        if _isolated is not None:
            try:
                geometry = _isolated['source_geometry']
                if (result.get('source_geometry') != geometry
                        or result.get('canonical_frames') != geometry['expected_canonical_frames']):
                    raise WorkerIntegrityError('Isolated derivatives differ from the independent full original source.')
                closure = _isolated['contract'].validate_publication(result,source_path=path,
                    selection=_isolated['selection'],output_root=destination,scan_audio=_isolated['scan_audio'])
                # The raw result is subsequently decorated by this supervisor.
                # Its raw hash is retained separately; never call it the final
                # physical JSON hash in the immutable derivative closure.
                dependencies = [row for row in closure['dependencies'] if Path(row['path']) != result_path]
                _isolated['dependencies'] = deepcopy_dependencies = json.loads(json.dumps(dependencies))
                execution = {'policy_version':_isolated['policy'],
                    'selection_sha256':_isolated['selection_sha256'],
                    'dependencies':deepcopy_dependencies,'source_geometry':geometry,
                    'outside_model_band':'unknown','separation_accuracy_verified':False}
                _isolated['execution'] = json.loads(json.dumps(execution))
                result['isolated_execution'] = execution
            except (OSError,ValueError,KeyError,TypeError) as error:
                raise WorkerIntegrityError('Cannot bind full isolated separation publication: '+str(error)) from error
    except BaseException as error:
        if isinstance(error, Exception) and not isinstance(error, WorkerFatalError):
            primary = WorkerFatalError('Worker supervision failed: '+str(error))
            primary.__cause__ = error
            primary_traceback = None
        else:
            primary, primary_traceback = error, error.__traceback__
    finally:
        try:
            if owner is not None:
                owner.stop()
            elif process is not None:
                raise WorkerCleanupError('Launched worker ownership was not initialized.')
            status.update(cleanup_complete=True, cleanup_state='verified_observed_identities' if owner else 'no_worker')
        except BaseException as error:
            if isinstance(error, Exception) and not isinstance(error, WorkerFatalError):
                wrapped = WorkerCleanupError('Owned cleanup could not be verified: '+str(error))
                wrapped.__cause__ = error
                error = wrapped
            status.update(cleanup_complete=False, cleanup_state='incomplete')
            secondary.append({'stage': 'cleanup', 'type': type(error).__name__, 'message': str(error)[:2000]})
            if primary is None:
                primary, primary_traceback = error, error.__traceback__

    resources = {'peak_process_tree_rss_mib': peak/1024**2, 'elapsed_seconds': time.monotonic()-started}
    status['resources'] = resources
    if raw_result_hash is not None:
        status['worker_result_sha256_before_supervisor_fields'] = raw_result_hash
    status['observed_process_identities'] = [{'pid': pid, 'creation_time': birth}
                                           for pid, birth in (owner.owned.items() if owner else [])]
    if primary is None:
        try:
            sample_and_guard()
            verify_authorities(raw_result_hash)
            result['result_path'] = str(result_path)
            result['resources'] = resources
            result['supervision'] = {'cleanup_complete': True, 'containment_mode': status['containment_mode'],
                                     'unobserved_descendants_excluded': True, 'request_sha256': request_hash,
                                     'worker_result_sha256_before_supervisor_fields': raw_result_hash,
                                     'implementation_hashes': implementation}
            final_result_hash = _write_bound(result_path, result)
            verify_authorities(final_result_hash)
            status.update(status='complete', result_sha256=final_result_hash)
            final_status_hash = _write_bound(status_path, status)
            # Resource/process observers are an executable boundary too. Run
            # them before the last source/code/request/result/status binding.
            sample_and_guard()
            verify_authorities(final_result_hash, final_status_hash)
            # Final authority reads are part of the worker allowance too.
            # Recheck only the clock: process/memory observers must remain
            # before the last input/result/status bindings.
            if time.monotonic()-started > timeout_seconds:
                raise WorkerResourceError('Worker exceeded its time budget during final authority reads.')
            verify_authorities(final_result_hash, final_status_hash)
            return result
        except BaseException as error:
            if isinstance(error, Exception) and not isinstance(error, WorkerFatalError):
                primary = WorkerIntegrityError('Final worker publication failed: '+str(error))
                primary.__cause__ = error
                primary_traceback = None
            else:
                primary, primary_traceback = error, error.__traceback__

    # Retract only this job's result. Never delete sources or retained logs.
    try:
        if destination.resolve() != destination:
            raise OSError('Cannot retract result through a changed publication directory.')
        result_path.unlink(missing_ok=True)
        status['invalid_result_cleanup_complete'] = True
    except OSError as error:
        status['invalid_result_cleanup_complete'] = False
        secondary.append({'stage': 'invalid_result_cleanup', 'type': type(error).__name__, 'message': str(error)[:2000]})
    status.update(status='cancelled' if isinstance(primary, KeyboardInterrupt) else 'failed',
                  error=str(primary)[:2000], error_type=type(primary).__name__)
    if secondary:
        status['secondary_errors'] = secondary
    for attempt in range(2):
        try:
            _write_bound(status_path, status)
            break
        except BaseException as error:
            secondary.append({'stage': 'failure_journal', 'type': type(error).__name__, 'message': str(error)[:2000]})
            status['secondary_errors'] = secondary
    if isinstance(primary, WorkerFatalError):
        primary.cleanup_complete = status['cleanup_complete']
        primary.secondary_errors = list(secondary)
    raise primary.with_traceback(primary_traceback)


def run_isolated_worker(path: Path, output_root: Path, *, selection: dict,
                        timeout_seconds: float = 600, memory_mib: int = 3072,
                        scan_audio=None) -> dict:
    """RED seam for direct selected-interpreter launch in this same supervisor.

Derive approved executable/worker/request arguments only from the frozen
installed Spleeter selection. No secondary forwarding Popen or parallel owner.
Require<=600s/3072MiB caller remaining allowance, fixedCPU2 before model imports,
one owned job request/hash, exact original full-source geometry, complete stems
and original selection/implementation/output closure through terminal callback.
Reuse run_worker resource/observedPIDbirth cleanup/journal independence. The
optional scan_audio is an explicit internal test observer, not hard supervision.
"""
    if (isinstance(timeout_seconds,bool) or not isinstance(timeout_seconds,(int,float))
            or not math.isfinite(timeout_seconds) or not 1 <= timeout_seconds <= 600
            or isinstance(memory_mib,bool) or not isinstance(memory_mib,(int,float))
            or not math.isfinite(memory_mib) or not 512 <= memory_mib <= 3072
            or (scan_audio is not None and not callable(scan_audio))):
        raise ValueError('Invalid fixed isolated supervisor allowance.')
    started = time.monotonic()
    try:
        directory = Path(ROOT)/'development/spleeter-runtime-candidate'
        code = {str(directory/name):file_hash(directory/name) for name in
                ('runtime_candidate.py','external_contract.py','isolated_worker.py',
                 'isolated_backend.py','isolated_entry.py')}
        def load(name,filename):
            location = directory/filename
            spec = importlib.util.spec_from_file_location(name,location)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
        contract = load('_djai_direct_isolated_contract','runtime_candidate.py')
        worker = load('_djai_direct_source_geometry','isolated_worker.py')
        original = contract._json(selection)
        selected = json.loads(original)
        contract.assert_frozen(selected)
        if (selected['runtime']['worker'] != 'isolated_worker.py'
                or selected['runtime']['configuration'] != '4stems.json'):
            raise WorkerIntegrityError('Isolated launch does not name the reviewed worker/configuration.')
        authority = worker.inspect_original_wav(contract._path(path))
        authority.pop('samples')
        if any(file_hash(Path(name)) != digest for name,digest in code.items()):
            raise WorkerIntegrityError('Isolated helper implementation changed during loading/source inspection.')
        if contract._json(selection) != original:
            raise WorkerIntegrityError('Caller selection changed during original source inspection.')
        contract.assert_frozen(selected)
        if time.monotonic()-started > timeout_seconds:
            raise WorkerResourceError('Isolated allowance exhausted during source/dependency preflight.')
        def actual_scan(location):
            observed = worker.inspect_original_wav(location)
            if observed['format_tag'] != 3 or observed['bits_per_sample'] != 32:
                raise WorkerIntegrityError('Isolated derivative is not actual FLOAT audio.')
            return {'frames':observed['frames'],'sample_rate_hz':observed['sample_rate_hz'],
                    'channels':observed['channels'],'subtype':'FLOAT','finite':True,
                    'sample_peak':max(abs(v) for row in observed['samples'] for v in row)}
        state = {'policy':'direct-installed-spleeter-v1','selection':selected,
                 'selection_json':original,'selection_sha256':hashlib.sha256(original).hexdigest(),
                 'caller_selection':selection,'contract':contract,'source_geometry':authority,
                 'implementation_hashes':code,'started':started,'scan_audio':scan_audio or actual_scan}
    except WorkerFatalError:
        raise
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as error:
        raise WorkerIntegrityError('Cannot bind the approved installed isolated launch: '+str(error)) from error
    return run_worker(path,output_root,module='djai.spleeter_worker',result_name='separation.json',
        parameters={'selection':json.loads(original),'configuration':json.loads(contract._json(contract.CONFIGURATION))},
        timeout_seconds=timeout_seconds,memory_mib=memory_mib,_isolated=state)
