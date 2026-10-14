"""Supervise one local create-mix process without blocking the desktop UI."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
import uuid

import psutil
import soundfile as sf

from . import __version__
from .audio import ROOT, _hidden, executable
from .cache import atomic_json, file_hash
from .performance_contract import SUPPORTED_SCHEMAS, verify_performance_execution
from .mix_execution import EXECUTION_POLICY

TIMEOUT_SECONDS = 600
MEMORY_MIB = 3072
AVAILABLE_FLOOR_MIB = 256
MAX_ARTIFACT_BYTES = 16*1024**2
TERMINAL = {'complete', 'complete_TEST_set', 'unsupported', 'infeasible', 'failed', 'cancelled'}


class _Cancelled(Exception):
    pass


def _source_inventory():
    return sorted((ROOT/'src'/'djai').rglob('*.py'), key=lambda p: p.relative_to(ROOT/'src'/'djai').as_posix())


def _read_json(path):
    if path.stat().st_size > MAX_ARTIFACT_BYTES:
        raise ValueError('Job JSON exceeds the 16 MiB artifact limit.')
    def invalid(value):
        raise ValueError('Nonfinite value in job JSON: '+value)
    with path.open('rb') as stream:
        payload = stream.read(MAX_ARTIFACT_BYTES+1)
    if len(payload) > MAX_ARTIFACT_BYTES:
        raise ValueError('Job JSON grew beyond the 16 MiB artifact limit.')
    return json.loads(payload.decode('utf-8'), parse_constant=invalid)


class MixController:
    """One active job with fixed pilot budgets and a durable supervisor record.

    Core-job manifests are preserved separately. A supervisor cancellation or
    resource failure does not rewrite a child manifest or claim its partial
    artifacts are a completed customer result.
    """
    def __init__(self, paths, *, duration_seconds, instructions=None, output_root=ROOT/'outputs'):
        if not isinstance(paths, (list, tuple)) or not 2 <= len(paths) <= 20:
            raise ValueError('Select 2-20 local audio files.')
        if (isinstance(duration_seconds, bool) or not isinstance(duration_seconds, (float, int))
                or not math.isfinite(duration_seconds) or not 0 < duration_seconds <= 1200):
            raise ValueError('Total duration must be positive seconds, up to 1200 for this pilot.')
        if round(duration_seconds*44100) < 2:
            raise ValueError('The requested mix must span at least two output samples.')
        if instructions is not None and (not isinstance(instructions, str) or len(instructions) > 8192):
            raise ValueError('Optional instructions must be text, at most 8192 characters.')
        if instructions is not None:
            try:
                instructions.encode('utf-8')
            except UnicodeEncodeError as error:
                raise ValueError('Optional instructions must contain valid Unicode text.') from error
        self.paths = [Path(p).resolve() for p in paths]
        if any(str(p).startswith(('\\\\', '//')) for p in self.paths):
            raise ValueError('Select local filesystem paths rather than network shares.')
        self.duration_seconds = float(duration_seconds)
        self.instructions = instructions
        self.folder = Path(output_root).resolve()/('ui-job-'+uuid.uuid4().hex)
        self.folder.mkdir(parents=True, exist_ok=False)
        self.worker_root = self.folder/'worker'
        self.worker_root.mkdir()
        self._cancel = threading.Event()
        self._lock = threading.RLock()
        self._thread = None
        self._start_attempted = False
        self._process = None
        self._root_birth = None
        self._owned = {}
        self._clock = time.monotonic
        self._cleanup_clock = time.monotonic
        self._pending_completion = None
        self._pending_authorities = {}
        self._core_receipt = None
        self._started = None
        self._sources = []
        self._inventory = []
        self._pitch_implementation_authority = None
        self._private_prepared_control = None
        self._private_test_receipt = None
        self._state = {
            'controller_schema_version': '1.0', 'status': 'queued', 'stage': 'queued',
            'manifest_path': str(self.folder/'controller-result.json'),
            'output_directory': str(self.folder),
            'stdout_path': str(self.folder/'cli-result.json'),
            'stderr_path': str(self.folder/'cli-error.log'),
            'requested_duration_seconds': self.duration_seconds,
            'cleanup_complete': True, 'cleanup_state': 'no_worker',
            'limits': {'timeout_seconds': TIMEOUT_SECONDS, 'memory_mib': MEMORY_MIB,
                       'available_memory_floor_mib': AVAILABLE_FLOOR_MIB},
            'resources': {'elapsed_seconds': 0.0, 'peak_process_tree_rss_mib': 0.0},
            'started_utc': datetime.now(timezone.utc).isoformat(),
            'limitations': ['Technical automatic-mix pilot; artistic quality remains unvalidated.',
                            'This local pilot stops jobs after 600 seconds.'],
        }
        atomic_json(Path(self._state['manifest_path']), self._state)
        atomic_json(self.folder/'ui-request.json', {
            'paths': [str(p) for p in self.paths], 'duration_seconds': self.duration_seconds,
            'instructions': self.instructions,
        })

    def snapshot(self):
        with self._lock:
            return deepcopy(self._state)

    def start(self):
        with self._lock:
            if self._start_attempted:
                raise RuntimeError('This mix controller has already started.')
            self._start_attempted = True
            try:
                self._thread = threading.Thread(target=self._run, name='DJAI mix supervisor', daemon=False)
                self._thread.start()
            except BaseException as error:
                self._thread = None
                status = 'cancelled' if isinstance(error, KeyboardInterrupt) else 'failed'
                self._set(status=status, stage=status,
                          error={'type': type(error).__name__, 'message': str(error)[:2000]})
                raise

    def join(self, timeout=None):
        thread = self._thread
        if thread is not None:
            thread.join(timeout)

    def cancel(self):
        self._cancel.set()
        with self._lock:
            if (self._state['status'] in TERMINAL and self._state.get('cleanup_complete') is False
                    and (self._thread is None or not self._thread.is_alive())):
                try:
                    self._thread = threading.Thread(target=self._retry_cleanup,
                                                    name='DJAI owned cleanup retry', daemon=False)
                    self._thread.start()
                except (RuntimeError, OSError, MemoryError) as error:
                    self._thread = None
                    self._set_safe(cleanup_error={'type': type(error).__name__, 'message': str(error)[:2000]})

    def refresh_cleanup(self):
        """Lightweight exit observation; never select an unrelated PID to kill."""
        with self._lock:
            if self._state.get('cleanup_complete') is not False:
                return True
            if self._state['status'] not in TERMINAL:
                return False
            try:
                if self._live_owned() or (self._process is not None and self._process.poll() is None):
                    return False
            except (RuntimeError, OSError):
                return False
            self._set_safe(cleanup_complete=True, cleanup_state='verified')
            return True

    def _retry_cleanup(self):
        try:
            self._set_safe(cleanup_state='retrying')
            self._stop_owned()
            self.refresh_cleanup()
        except Exception as error:
            self._set_safe(cleanup_complete=False, cleanup_state='incomplete',
                           cleanup_error={'type': type(error).__name__, 'message': str(error)[:2000]})

    def _set(self, **updates):
        with self._lock:
            self._state.update(updates)
            if self._started is not None:
                self._state['resources']['elapsed_seconds'] = self._clock()-self._started
            try:
                atomic_json(Path(self._state['manifest_path']), self._state)
            except Exception as error:
                self._state['persistence_error'] = {'type': type(error).__name__, 'message': str(error)[:2000]}
                raise

    def _set_safe(self, **updates):
        """Status I/O must never prevent owned-process termination."""
        try:
            self._set(**updates)
            return True
        except Exception:
            with self._lock:
                self._state.update(status='failed', stage='failed')
                for name in ('output_path', 'output_sha256', 'frames', 'sample_rate_hz'):
                    self._state.pop(name, None)
            return False

    def _check_cancellation_deadline(self):
        if self._cancel.is_set():
            raise _Cancelled('Mix generation cancelled.')
        if self._started is not None and self._clock()-self._started > TIMEOUT_SECONDS:
            raise ValueError('Mix job exceeded the 600-second pilot time budget.')

    def _guard(self):
        self._check_cancellation_deadline()
        if psutil.virtual_memory().available < AVAILABLE_FLOOR_MIB*1024**2:
            raise ValueError('Mix job stopped at the 256 MiB available-memory floor.')

    def _capture_provenance(self):
        self._guard()
        from .private_prepared_control import capture
        if self._private_prepared_control is not None:raise ValueError('Original TEST authority already captured.')
        self._private_prepared_control = capture([str(p) for p in self.paths])
        self._sources = []
        for path in self.paths:
            self._guard()
            if not path.is_file() or path.stat().st_size > 2*1024**3:
                raise ValueError('A selected source is missing or exceeds the 2 GiB file limit: '+str(path))
            self._sources.append({'path': str(path), 'sha256': file_hash(path), 'size': path.stat().st_size})
        archive = self.folder/'frozen-source'
        archive.mkdir()
        from .pyin_frontend import _read_source
        self._inventory = []
        for path in _source_inventory():
            self._guard()
            original = _read_source(path)
            before = original['sha256']
            relative = path.relative_to(ROOT/'src'/'djai')
            copy = archive/relative
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, copy)
            if file_hash(copy) != before or file_hash(path) != before:
                raise ValueError('Source implementation changed during its archive.')
            _read_source(path, original)
            archived = _read_source(copy)
            self._inventory.append({'path': str(path), 'name': relative.as_posix(), 'sha256': before,
                                    'archive_path': str(copy), 'source_original': original,
                                    'archive_original': archived})
        self._source_inventory_authority = json.dumps(self._inventory, sort_keys=True,
            separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')
        own = Path(__file__).resolve()
        own_hash = file_hash(own)
        copy = archive/'controller-implementation.py'
        shutil.copyfile(own, copy)
        if file_hash(copy) != own_hash:
            raise ValueError('Controller implementation archive changed.')
        ffmpeg = Path(executable('ffmpeg'))
        ffprobe = Path(executable('ffprobe'))
        from .pyin_frontend import capture_implementation_sources
        pitch_sources = capture_implementation_sources()
        self._pitch_implementation_authority = json.dumps(pitch_sources, sort_keys=True,
            separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')
        supervisor_python = Path(sys.executable).resolve()
        python = supervisor_python.with_name('python.exe') if supervisor_python.name.lower() == 'pythonw.exe' else supervisor_python
        self._set(source_identities=self._sources, implementation={
            'djai_version': __version__, 'controller_path': str(own), 'controller_sha256': own_hash,
            'controller_archive': str(copy), 'source_inventory': self._inventory,
            'pitch_implementation_sources': json.loads(self._pitch_implementation_authority),
            'python_path': str(python), 'python_sha256': file_hash(python),
            'python_version': sys.version, 'psutil_version': psutil.__version__,
            'supervisor_python_path': str(supervisor_python), 'supervisor_python_sha256': file_hash(supervisor_python),
            'ffmpeg_path': str(ffmpeg), 'ffmpeg_sha256': file_hash(ffmpeg),
            'ffprobe_path': str(ffprobe), 'ffprobe_sha256': file_hash(ffprobe),
        })

    def _verify_provenance(self):
        self._verify_provenance_files(resource_checks=True)

    def _verify_provenance_files(self, *, resource_checks=False):
        if self._private_prepared_control is not None:
            from .private_prepared_control import verify
            verify(self._private_prepared_control)
            if self._private_test_receipt is not None:
                from .private_prepared_control import verify_test_receipt
                verify_test_receipt(self._private_test_receipt,self._private_prepared_control)
        if resource_checks:
            self._guard()
        for row in self._sources:
            if resource_checks:
                self._guard()
            if file_hash(Path(row['path'])) != row['sha256']:
                raise ValueError('Original source changed during the mix job.')
        current = _source_inventory()
        if [str(p) for p in current] != [r['path'] for r in self._inventory]:
            raise ValueError('Source module inventory changed during the mix job.')
        for row in self._inventory:
            if resource_checks:
                self._guard()
            if file_hash(Path(row['path'])) != row['sha256'] or file_hash(Path(row['archive_path'])) != row['sha256']:
                raise ValueError('Source implementation changed during the mix job.')
        own = self._state['implementation']
        if file_hash(Path(own['controller_path'])) != own['controller_sha256']:
            raise ValueError('Controller implementation changed during the mix job.')
        if file_hash(Path(own['controller_archive'])) != own['controller_sha256']:
            raise ValueError('Controller implementation archive changed during the mix job.')
        for key in ('python', 'supervisor_python', 'ffmpeg', 'ffprobe'):
            if file_hash(Path(own[key+'_path'])) != own[key+'_sha256']:
                raise ValueError('Local runtime changed during the mix job.')
        if ('worker_launch_path' in self._state and
                file_hash(Path(self._state['worker_launch_path'])) != self._state['worker_launch_sha256']):
            raise ValueError('Private worker launch authority changed during the mix job.')
        self._verify_pitch_implementation_authority()
        self._verify_source_inventory()

    def _verify_source_inventory(self):
        # Reuse the existing original FD/path/ancestor helper; never adopt a replacement.
        from .pyin_frontend import _read_source
        rows = json.loads(self._source_inventory_authority)
        if (rows != self._inventory or rows != self._state['implementation']['source_inventory']
                or [str(p) for p in _source_inventory()] != [row['path'] for row in rows]):
            raise ValueError('Original recursive source inventory changed.')
        for row in rows:
            _read_source(Path(row['path']), row['source_original'])
            _read_source(Path(row['archive_path']), row['archive_original'])

    def _verify_pitch_implementation_authority(self):
        # Original installed-file proof; membership resolution precedes final leaf proofs.
        from .pyin_frontend import verify_implementation_sources
        original = self._pitch_implementation_authority
        if not isinstance(original, bytes):
            raise ValueError('Original installed pitch authority was not captured.')
        rows = json.loads(original)
        implementation = self._state.get('implementation')
        if (not isinstance(implementation, dict)
                or implementation.get('pitch_implementation_sources') != rows):
            raise ValueError('Captured parent pitch implementation authority changed.')
        verify_implementation_sources(rows)
        return rows

    def _discover_owned(self, *, strict=False):
        """Remember identities only beneath the still-identical launched root."""
        if self._process is None or self._root_birth is None:
            if strict and self._process is not None and self._process.poll() is None:
                raise RuntimeError('Cannot establish identity for process-tree resource monitoring.')
            return []
        try:
            root = psutil.Process(self._process.pid)
            if root.create_time() != self._root_birth:
                return []
            group = [root]+root.children(recursive=True)
            # Enumeration can outlive the original PID identity. Do not adopt
            # replacement-root children; previously remembered children remain.
            current_root = psutil.Process(self._process.pid)
            if current_root.create_time() != self._root_birth or not current_root.is_running():
                return []
            for process in group:
                birth = process.create_time()
                # An identity is retained once: a reused PID is not promoted to
                # ownership merely because a later snapshot encounters it.
                if process.pid not in self._owned:
                    self._owned[process.pid] = birth
            return group
        except (psutil.NoSuchProcess, psutil.AccessDenied) as error:
            if strict and self._process.poll() is None:
                raise RuntimeError('Cannot monitor the owned process-tree resources.') from error
            return []

    def _sample(self):
        self._discover_owned(strict=True)
        rss = 0
        for process in self._live_owned():
            try:
                if process.create_time() == self._owned.get(process.pid) and process.is_running():
                    rss += process.memory_info().rss
            except psutil.NoSuchProcess:
                pass
            except psutil.AccessDenied as error:
                raise RuntimeError('Cannot measure an owned process memory budget.') from error
        peak = max(self._state['resources']['peak_process_tree_rss_mib'], rss/1024**2)
        with self._lock:
            self._state['resources']['peak_process_tree_rss_mib'] = peak
        if peak > MEMORY_MIB:
            raise ValueError('Mix job exceeded its 3072 MiB process-tree memory budget.')
        for name in ('stdout_path', 'stderr_path'):
            path = Path(self._state[name])
            if path.exists() and path.stat().st_size > MAX_ARTIFACT_BYTES:
                raise ValueError('Mix job log exceeded its 16 MiB artifact budget.')

    def _live_owned(self):
        """Track remembered children even after their original parent exits."""
        group = []
        for pid, birth in list(self._owned.items()):
            try:
                current = psutil.Process(pid)
                if current.create_time() == birth and current.is_running():
                    group.append(current)
            except psutil.NoSuchProcess:
                pass
            except psutil.AccessDenied as error:
                raise RuntimeError('Cannot verify the owned process identity/exit: '+str(pid)) from error
        return group

    def _stop_owned(self):
        if self._process is None:
            return
        self._discover_owned()
        deadline = self._cleanup_clock()+5
        # Check newly instantiated psutil objects before every kill. A reused
        # PID never inherits ownership from a remembered integer.
        denied = []
        for pid, birth in reversed(list(self._owned.items())):
            try:
                current = psutil.Process(pid)
                if current.create_time() == birth and current.is_running():
                    current.kill()
            except psutil.NoSuchProcess:
                pass
            except psutil.AccessDenied:
                denied.append(pid)
        if self._process.poll() is None:
            # Popen.kill targets the original Windows process handle, unlike a
            # new process selected by PID. POSIX cleanup still checks birth.
            if os.name == 'nt':
                self._process.kill()
            else:
                try:
                    if psutil.Process(self._process.pid).create_time() == self._root_birth:
                        self._process.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        try:
            self._process.wait(timeout=max(.001, deadline-self._cleanup_clock()))
        except subprocess.TimeoutExpired:
            raise RuntimeError('The owned mix process did not stop within five seconds.')
        while True:
            alive = self._live_owned()
            if not alive:
                break
            remaining = deadline-self._cleanup_clock()
            if remaining <= 0:
                raise RuntimeError('Owned processes did not stop within five seconds: '+
                                   ', '.join(str(process.pid) for process in alive))
            time.sleep(min(.05, remaining))
        if denied:
            raise RuntimeError('Unable to stop owned process IDs: '+', '.join(str(pid) for pid in denied))

    def _progress(self):
        paths = list(self.worker_root.glob('mix-job-*/result.json'))
        if len(paths) > 1:
            raise ValueError('Worker created multiple unexpected core-job manifests.')
        if paths:
            path = paths[0].resolve()
            if not path.is_relative_to(self.worker_root):
                raise ValueError('Worker progress manifest escaped its output directory.')
            value = _read_json(path)
            if not isinstance(value, dict):
                raise ValueError('Worker progress manifest must be an object.')
            stage = value.get('stage')
            if stage in {'preparing', 'analyzing', 'planning', 'rendering'}:
                updates = {'stage': stage, 'worker_manifest_path': str(path)}
                count = value.get('completed_analyses')
                if isinstance(count, int) and not isinstance(count, bool) and 0 <= count <= len(self.paths):
                    updates['completed_analyses'] = count
                self._set(**updates)

    def _automatic_dependency_allowed(self, dependency, owned_root):
        """Admit recurrence code only against this parent's captured authority."""
        target = Path(dependency['path'])
        role = dependency['role']
        if role == 'pitch_implementation':
            original = self._verify_pitch_implementation_authority()
            self._verify_source_inventory()
            wanted = {key:value for key,value in dependency.items() if key != 'role'}
            matches = [row for row in original if row['path'] == str(target)]
            return len(matches) == 1 and matches[0] == wanted
        if role != 'recurrence_implementation':
            # Preserve the existing external model-assets/owned-output policy.
            return role.startswith('model_asset_') or target.is_relative_to(owned_root)
        expected = {Path(__file__).resolve().parent/name
                    for name in ('lyric_recurrence.py', 'fusion.py', 'voice_activity_query.py')}
        if target not in expected:
            return False
        implementation = self._state.get('implementation')
        recorded = implementation.get('source_inventory') if isinstance(implementation, dict) else None
        if not isinstance(recorded, list) or not isinstance(self._inventory, list):
            return False
        private_rows = [row for row in self._inventory
                        if isinstance(row, dict) and row.get('path') == str(target)]
        recorded_rows = [row for row in recorded
                         if isinstance(row, dict) and row.get('path') == str(target)]
        if len(private_rows) != 1 or private_rows != recorded_rows:
            return False
        captured = private_rows[0]
        archive = self.folder/'frozen-source'/target.name
        if (captured.get('name') != target.name or captured.get('sha256') != dependency['sha256']
                or captured.get('archive_path') != str(archive)
                or type(dependency['bytes']) is not int or dependency['bytes'] < 0
                or archive.is_symlink() or archive.resolve() != archive or not archive.is_file()
                or target.stat().st_size != dependency['bytes']
                or archive.stat().st_size != dependency['bytes']
                or file_hash(target) != dependency['sha256']
                or file_hash(archive) != dependency['sha256']):
            return False
        return True

    def _result(self, returncode):
        stdout_path = Path(self._state['stdout_path'])
        stdout_identity = file_hash(stdout_path)
        value = _read_json(stdout_path)
        if file_hash(stdout_path) != stdout_identity:
            raise ValueError('CLI final result changed while it was being read.')
        if not isinstance(value, dict) or value.get('status') not in {'complete', 'complete_TEST_set', 'unsupported', 'infeasible', 'failed'}:
            raise ValueError('CLI returned an invalid final job result; see the retained logs.')
        manifest = Path(value.get('manifest_path', '')).resolve()
        if (not manifest.is_relative_to(self.worker_root) or not manifest.is_file()
                or manifest.name != 'result.json' or manifest.stat().st_size > MAX_ARTIFACT_BYTES):
            raise ValueError('CLI final manifest is missing, outside its job or differs from stdout.')
        manifest_identity = file_hash(manifest)
        if _read_json(manifest) != value or file_hash(manifest) != manifest_identity:
            raise ValueError('CLI final manifest differs from stdout or changed while being read.')
        self._core_receipt = (deepcopy(value), manifest_identity, stdout_identity)
        context_authorities = self._verify_context_publication(value, manifest)
        self._pending_authorities = {manifest: manifest_identity, stdout_path: stdout_identity,
                                     **context_authorities}
        self._set(worker_manifest_path=str(manifest), returncode=returncode)
        if value['status'] == 'complete_TEST_set':
            return self._prepared_test_result(value,manifest,returncode,context_authorities)
        if value['status'] != 'complete':
            if returncode == 0:
                raise ValueError('CLI incorrectly reported success for an incomplete mix.')
            self._set(stage='stopping',
                      worker_error=value.get('error'), planning_reason=value.get('planning', {}).get('reason'))
            return value['status']
        if returncode != 0:
            raise ValueError('CLI exited unsuccessfully despite a complete manifest.')
        self._verify_child_request(value, manifest)
        rendered = value.get('render')
        if not isinstance(rendered, dict) or not isinstance(rendered.get('path'), str):
            raise ValueError('Completed mix has no usable rendered output.')
        path = Path(rendered['path']).resolve()
        if not path.is_relative_to(manifest.parent/'render') or path.name != 'mix.wav' or not path.is_file():
            raise ValueError('Completed output is missing or outside its owned render directory.')
        target = round(self.duration_seconds*44100)
        info = sf.info(path)
        if (info.frames != target or info.samplerate != 44100 or info.channels != 2
                or rendered.get('frames') != target or rendered.get('sample_rate_hz') != 44100):
            raise ValueError('Completed audio differs from the requested stereo sample timeline.')
        identity = file_hash(path)
        if identity != rendered.get('output_sha256'):
            raise ValueError('Completed audio identity differs from the worker manifest.')
        self._verify_provenance()
        # Provenance checks read multiple files. Bind the published result to
        # the final artifacts again after that work, including cancellation.
        self._guard()
        if _read_json(manifest) != value or _read_json(Path(self._state['stdout_path'])) != value:
            raise ValueError('Completed core result changed during its final verification.')
        request_path, request_identity = self._verify_child_request(value, manifest)
        if file_hash(path) != identity:
            raise ValueError('Completed audio changed during its final verification.')
        if file_hash(manifest) != manifest_identity or file_hash(stdout_path) != stdout_identity:
            raise ValueError('Completed core result identity changed during its final verification.')
        self._guard()
        self._pending_authorities = {manifest: manifest_identity, stdout_path: stdout_identity,
                                     request_path: request_identity, path: identity, **context_authorities}
        from .automatic_analysis import verify_dependency_closure
        automatic = value.get('automatic_analysis', [])
        if not isinstance(automatic, list) or len(automatic) > len(self.paths):
            raise ValueError('Invalid automatic evidence closure collection.')
        for row in automatic:
            closure = row['closure']
            verify_dependency_closure(closure)
            for dependency in closure['dependencies']:
                dependency_path = Path(dependency['path'])
                if not self._automatic_dependency_allowed(dependency, manifest.parent):
                    raise ValueError('Automatic evidence dependency escaped its owned core job.')
                previous = self._pending_authorities.get(dependency_path)
                if previous is not None and previous != dependency['sha256']:
                    raise ValueError('Contradictory whole-job dependency identities.')
                self._pending_authorities[dependency_path] = dependency['sha256']
        self._pending_completion = {'output_path': str(path), 'output_sha256': identity,
                                    'frames': target, 'sample_rate_hz': 44100}
        return 'complete'

    def _prepared_test_result(self,value,manifest,returncode,context_authorities):
        from .private_prepared_control import completed_test_receipt, verify_test_receipt
        if returncode!=0:raise ValueError('Private TEST worker did not exit successfully.')
        self._guard()
        receipt=completed_test_receipt(value,self._private_prepared_control,manifest.parent,
            [str(p) for p in self.paths],self.duration_seconds,self.instructions,context_authorities,self._private_test_receipt)
        self._private_test_receipt=receipt
        self._guard();self._verify_provenance()
        if (_read_json(manifest)!=value or _read_json(Path(self._state['stdout_path']))!=value):
            raise ValueError('Private TEST core result changed during completion checks.')
        for row in receipt['proofs']+receipt['component_proofs']:
            path=Path(row['path']);old=self._pending_authorities.get(path)
            if old is not None and old!=row['sha256']:raise ValueError('Private TEST dependency contradicts existing authority.')
            self._pending_authorities[path]=row['sha256']
        verify_test_receipt(receipt,self._private_prepared_control)
        rendered=value['render']
        self._pending_completion={'output_path':rendered['path'],'output_sha256':rendered['sha256'],
            'frames':rendered['frames'],'sample_rate_hz':rendered['sample_rate_hz']}
        return 'complete_TEST_set'

    def _verify_context_publication(self, value, manifest):
        """Require the private policy and bind original/canonical publications.

        This controller always launches the supervised private worker. Removing
        its marker cannot downgrade a receipt to context-free library behavior.
        """
        from .automatic_analysis import verify_dependency_closure
        marker = value.get('execution')
        if not isinstance(marker, dict) or marker.get('policy_version') != EXECUTION_POLICY:
            raise ValueError('Private worker omitted or changed the required execution policy.')
        maps, automatic, copies = marker.get('canonical_maps'), value.get('automatic_analysis'), value.get('map_paths')
        if (not isinstance(maps, list) or not isinstance(automatic, list) or not isinstance(copies, list)
                or len(maps) != len(copies) or len(automatic) != len(maps)
                or len(maps) > len(self._sources)
                or (value['status'] in {'complete','complete_TEST_set'} and len(maps) != len(self._sources))):
            raise ValueError('Private worker canonical map/evidence coverage differs from its uploaded sources.')
        bound = {}
        def bind(path, expected, semantic=None):
            if (not isinstance(path, str) or not isinstance(expected, str) or len(expected) != 64
                    or any(c not in '0123456789abcdef' for c in expected)
                    or not isinstance(semantic, str) or len(semantic) != 64
                    or any(c not in '0123456789abcdef' for c in semantic)):
                raise ValueError('Invalid canonical publication identity.')
            target = Path(path)
            if (not target.is_absolute() or target.is_symlink() or target.resolve() != target
                    or not target.is_relative_to(manifest.parent) or not target.is_file()
                    or file_hash(target) != expected):
                raise ValueError('Canonical publication changed or escaped its owned core job.')
            payload = _read_json(target)
            actual = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'),
                         ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()
            if (semantic is not None and actual != semantic) or file_hash(target) != expected:
                raise ValueError('Canonical publication semantic/byte identity changed.')
            previous = bound.get(target)
            if previous is not None and previous != expected:
                raise ValueError('Contradictory canonical publication identities.')
            bound[target] = expected
            return payload
        for index, (row, evidence, copied_path, source) in enumerate(zip(maps, automatic, copies, self._sources)):
            track_id = f'track-{index+1:03d}'
            if (not isinstance(row, dict) or not isinstance(evidence, dict)
                    or row.get('track_id') != track_id or evidence.get('track_id') != track_id
                    or row.get('path') != copied_path
                    or Path(copied_path) != manifest.parent/'maps'/(track_id+'.json')):
                raise ValueError('Canonical source maps changed upload order or owned paths.')
            closure = evidence.get('closure')
            verify_dependency_closure(closure)
            for dependency in closure['dependencies']:
                target = Path(dependency['path'])
                if not self._automatic_dependency_allowed(dependency, manifest.parent):
                    raise ValueError('Automatic dependency escaped its owned core job.')
                if target in bound and bound[target] != dependency['sha256']:
                    raise ValueError('Contradictory automatic publication identities.')
                bound[target] = dependency['sha256']
            originals = [item for item in closure['dependencies'] if item.get('role') == 'automatic_map']
            if (len(originals) != 1 or originals[0]['path'] != closure.get('map_path')
                    or row.get('automatic_map_path') != originals[0]['path']
                    or row.get('automatic_map_sha256') != originals[0]['sha256']
                    or closure.get('source_sha256') != source['sha256']):
                raise ValueError('Canonical map does not retain its original automatic source authority.')
            copied = bind(row['path'], row.get('sha256'), row.get('semantic_sha256'))
            original = bind(originals[0]['path'], originals[0]['sha256'], row.get('semantic_sha256'))
            if (copied != original or not isinstance(copied, dict)
                    or copied.get('source', {}).get('sha256') != source['sha256']
                    or copied.get('processing', {}).get('full_music_understanding') is not False):
                raise ValueError('Canonical source map differs from its retained partial automatic map.')
        planning = marker.get('planning')
        if planning is None:
            if value['status'] == 'complete' or 'planning_path' in value or 'planning' in value:
                raise ValueError('Private worker omitted its persisted planning authority.')
        else:
            semantic = hashlib.sha256(json.dumps(value.get('planning'), sort_keys=True, separators=(',', ':'),
                           ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()
            if (not isinstance(planning, dict) or planning.get('path') != value.get('planning_path')
                    or planning.get('semantic_sha256') != semantic
                    or Path(planning['path']) != manifest.parent/'planning.json'
                    or bind(planning['path'], planning.get('sha256'), planning.get('semantic_sha256')) != value.get('planning')):
                raise ValueError('Persisted planning differs from the chosen embedded planning object.')
        return bound

    def _verify_child_request(self, value, manifest):
        """Bind success to the unchanged customer request, not only WAV length."""
        request_path = value.get('request_path')
        if not isinstance(request_path, str):
            raise ValueError('Completed core job has no saved customer request.')
        path = Path(request_path).resolve()
        if not path.is_relative_to(manifest.parent) or path.name != 'request.json' or not path.is_file():
            raise ValueError('Completed customer request is outside its owned core job.')
        request_identity = file_hash(path)
        request = _read_json(path)
        if not isinstance(request, dict):
            raise ValueError('Saved customer request must be an object.')
        payload = dict(request)
        digest = payload.pop('request_sha256', None)
        actual = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'),
                                 ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()
        if digest != actual:
            raise ValueError('Saved customer request identity is invalid.')
        target = round(self.duration_seconds*44100)
        if (request.get('request_schema_version') != '1.0' or request.get('sample_rate_hz') != 44100
                or request.get('target_frames') != target
                or request.get('requested_duration_seconds') != self.duration_seconds
                or request.get('render_duration_seconds') != target/44100
                or request.get('all_uploaded_tracks_required') is not True):
            raise ValueError('Saved customer request differs from the UI duration/content policy.')
        tracks = request.get('tracks')
        if not isinstance(tracks, list) or len(tracks) != len(self._sources):
            raise ValueError('Saved customer request has different uploaded sources.')
        for index, (track, original) in enumerate(zip(tracks, self._sources)):
            if (not isinstance(track, dict) or track.get('upload_index') != index
                    or track.get('source_path') != original['path']
                    or track.get('source_sha256') != original['sha256']
                    or track.get('source_bytes') != original['size']):
                raise ValueError('Saved customer request differs from uploaded source order/identity.')
        instructions = request.get('instructions')
        text = self.instructions if self.instructions is not None else ''
        if not isinstance(instructions, dict) or instructions.get('text') != text:
            raise ValueError('Saved customer request changed the optional instruction text.')
        from .mix_instructions import parse_mix_instructions
        expected = parse_mix_instructions(text)
        planning = value.get('planning')
        if (expected['status'] == 'unresolved_syntax' or value.get('instructions') != expected
                or not isinstance(planning, dict) or planning.get('status') != 'planned'
                or planning.get('instructions') != expected):
            raise ValueError('Completed core job did not retain resolved instruction/planning evidence.')
        plan = planning.get('plan')
        rendered = value.get('render')
        if (planning.get('request_sha256') != digest or not isinstance(plan, dict)
                or plan.get('request_sha256') != digest
                or plan.get('plan_schema_version') not in SUPPORTED_SCHEMAS
                or plan.get('sample_rate_hz') != 44100 or plan.get('target_frames') != target):
            raise ValueError('Completed performance plan is not bound to the customer request.')
        plan_digest = hashlib.sha256(json.dumps(plan, sort_keys=True, separators=(',', ':'),
                                      ensure_ascii=False, allow_nan=False).encode('utf-8')).hexdigest()
        if (planning.get('plan_sha256') != plan_digest or not isinstance(rendered, dict)
                or rendered.get('plan_sha256') != plan_digest):
            raise ValueError('Completed audio is not bound to the verified performance plan.')
        verify_performance_execution(plan, rendered)
        self._set(worker_request_path=str(path), worker_request_sha256=digest)
        if file_hash(path) != request_identity:
            raise ValueError('Customer request changed during its final verification.')
        return path, request_identity

    def _publish_verified_complete(self):
        """Audit the actual terminal write before exposing complete to the UI."""
        self._guard()
        self._sample()
        with self._lock:
            expected = deepcopy(self._state)
        if expected.get('cleanup_complete') is not True or not self._pending_completion:
            raise ValueError('Completed output requires explicitly verified cleanup.')
        status=self._core_receipt[0]['status']
        if status not in {'complete','complete_TEST_set'}:raise ValueError('No successful original core receipt.')
        if status=='complete_TEST_set' and self._private_test_receipt is None:raise ValueError('No qualified private TEST receipt.')
        expected.update(status=status, stage=status, **self._pending_completion)
        expected['resources']['elapsed_seconds'] = self._clock()-self._started
        manifest = Path(expected['manifest_path'])
        try:
            # The write observer cannot change the expected in-memory receipt.
            atomic_json(manifest, deepcopy(expected))
        except Exception as error:
            with self._lock:
                self._state['persistence_error'] = {'type': type(error).__name__, 'message': str(error)[:2000]}
            raise
        # Resource callbacks occur before this last identity pass. No status
        # writer, decoder or process observer runs between it and UI publication.
        self._verify_provenance_files()
        for path, identity in self._pending_authorities.items():
            if file_hash(path) != identity:
                raise ValueError('Completed authority changed after terminal publication: '+str(path))
        controller_identity = file_hash(manifest)
        if _read_json(manifest) != expected or file_hash(manifest) != controller_identity:
            raise ValueError('Controller terminal manifest changed after publication.')
        self._check_cancellation_deadline()
        self._verify_pitch_implementation_authority()
        self._verify_source_inventory()
        if self._private_test_receipt is not None:
            from .private_prepared_control import verify_test_receipt
            verify_test_receipt(self._private_test_receipt,self._private_prepared_control)
        with self._lock:
            self._state = expected

    def _run(self):
        self._started = self._clock()
        final_status = None
        try:
            self._set(status='running', stage='preparing')
            self._capture_provenance()
            self._verify_provenance()
            python = Path(sys.executable)
            if python.name.lower() == 'pythonw.exe':
                python = python.with_name('python.exe')
            parent = psutil.Process(os.getpid())
            launch = {'launch_schema_version': '1.0', 'paths': [str(p) for p in self.paths],
                'duration_seconds': self.duration_seconds, 'instructions': self.instructions,
                'output_root': str(self.worker_root), 'execution': {
                'policy_version': EXECUTION_POLICY,
                'started_monotonic': self._started, 'deadline_monotonic': self._started+TIMEOUT_SECONDS,
                'memory_mib': MEMORY_MIB, 'available_floor_mib': AVAILABLE_FLOOR_MIB,
                'worker_root': str(self.worker_root), 'supervisor_pid': parent.pid,
                'supervisor_birth': parent.create_time(), 'source_identities': deepcopy(self._sources),
                'implementation': deepcopy(self._state['implementation'])},
                'private_prepared_control': deepcopy(self._private_prepared_control)}
            launch = json.loads(json.dumps(launch, ensure_ascii=False, allow_nan=False))
            launch_path = self.folder/'worker-launch.json'
            atomic_json(launch_path, launch)
            if _read_json(launch_path) != launch:
                raise ValueError('Private worker launch changed during publication.')
            launch_identity = file_hash(launch_path)
            self._set(worker_launch_path=str(launch_path), worker_launch_sha256=launch_identity)
            args = [str(python), '-m', 'djai.mix_job_worker', '--launch', str(launch_path), '--sha256', launch_identity]
            environment = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8',
                               OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2')
            self._guard()
            with Path(self._state['stdout_path']).open('wb') as out, Path(self._state['stderr_path']).open('wb') as err:
                self._verify_pitch_implementation_authority()
                self._verify_source_inventory()
                self._process = subprocess.Popen(args, cwd=ROOT, env=environment, stdin=subprocess.DEVNULL,
                                                 stdout=out, stderr=err, **_hidden())
                with self._lock:
                    self._state.update(cleanup_complete=False, cleanup_state='active')
                try:
                    self._root_birth = psutil.Process(self._process.pid).create_time()
                    self._owned[self._process.pid] = self._root_birth
                except psutil.NoSuchProcess:
                    if self._process.poll() is None:
                        raise RuntimeError('Cannot establish identity of the launched mix process.')
                self._set(cleanup_complete=False, cleanup_state='active')
                while self._process.poll() is None:
                    self._guard()
                    self._sample()
                    self._progress()
                    self._set()
                    self._cancel.wait(.2)
                returncode = self._process.poll()
                self._set(returncode=returncode)
            self._guard()
            self._sample()
            self._verify_provenance()
            final_status = self._result(returncode)
        except BaseException as error:
            final_status = 'cancelled' if isinstance(error, (_Cancelled, KeyboardInterrupt)) else 'failed'
            self._set_safe(failed_at_stage=self._state['stage'], stage='stopping',
                           error={'type': type(error).__name__, 'message': str(error)[:2000]})
        finally:
            self._set_safe(stage='stopping')
            if self._process is not None:
                try:
                    self._stop_owned()
                    self._set_safe(cleanup_complete=True, cleanup_state='verified')
                except Exception as error:
                    final_status = 'failed'
                    self._set_safe(cleanup_complete=False, cleanup_state='incomplete',
                                   cleanup_error={'type': type(error).__name__, 'message': str(error)[:2000]})
            # A terminal snapshot lets the UI close or launch another job.
            # Publish it only after owned-process termination has finished.
            if self._state.get('persistence_error'):
                final_status = 'failed'
            if final_status in {'complete','complete_TEST_set'}:
                try:
                    self._guard()
                    self._sample()
                    final_status = self._result(self._state['returncode'])
                except BaseException as error:
                    final_status = 'cancelled' if isinstance(error, (_Cancelled, KeyboardInterrupt)) else 'failed'
                    self._set_safe(error={'type': type(error).__name__, 'message': str(error)[:2000]})
            if final_status is not None:
                if final_status in {'complete','complete_TEST_set'}:
                    try:
                        self._publish_verified_complete()
                    except BaseException as error:
                        final_status = 'cancelled' if isinstance(error, (_Cancelled, KeyboardInterrupt)) else 'failed'
                        with self._lock:
                            for name in ('output_path', 'output_sha256', 'frames', 'sample_rate_hz'):
                                self._state.pop(name, None)
                        self._set_safe(status=final_status, stage=final_status,
                                       error={'type': type(error).__name__, 'message': str(error)[:2000]})
                else:
                    self._set_safe(status=final_status, stage=final_status)
            else:
                self._set_safe()

    def public_result(self):
        """Return an exact verified core receipt or an owned failed envelope."""
        state = self.snapshot()
        if state['status'] not in TERMINAL:
            raise RuntimeError('The supervised mix has not reached a terminal state.')
        if (state.get('cleanup_complete') is True and self._core_receipt is not None
                and not any(state.get(key) for key in ('error', 'cleanup_error', 'persistence_error'))):
            value, manifest_identity, stdout_identity = self._core_receipt
            manifest = Path(value['manifest_path'])
            try:
                if (value['status'] != state['status'] or file_hash(manifest) != manifest_identity
                        or file_hash(Path(state['stdout_path'])) != stdout_identity or _read_json(manifest) != value):
                    raise ValueError('Verified worker receipt changed before public return.')
                self._verify_provenance_files()
                for path, expected in self._pending_authorities.items():
                    if file_hash(path) != expected:
                        raise ValueError('Verified worker dependency changed before public return.')
                if value['status'] in {'complete','complete_TEST_set'}: self._check_cancellation_deadline()
                self._verify_pitch_implementation_authority()
                self._verify_source_inventory()
                if value['status']=='complete_TEST_set':
                    from .private_prepared_control import verify_test_receipt
                    verify_test_receipt(self._private_test_receipt,self._private_prepared_control)
                return deepcopy(value)
            except (OSError, ValueError, RuntimeError) as error:
                with self._lock:
                    for name in ('output_path', 'output_sha256', 'frames', 'sample_rate_hz'):
                        self._state.pop(name, None)
                self._set_safe(status='failed', stage='failed',
                    error={'type': type(error).__name__, 'message': str(error)[:2000]})
                state = self.snapshot()
        failure_path = self.folder/'public-failure.json'
        value = {'job_schema_version': '1.0', 'status': 'failed', 'stage': 'failed',
            'failed_at_stage': state.get('failed_at_stage', state.get('stage', 'preparing')),
            'manifest_path': str(failure_path), 'output_directory': str(self.folder), 'map_paths': [],
            'error': state.get('error') or state.get('cleanup_error') or state.get('persistence_error')
                     or {'type': 'SupervisorStopped', 'message': 'Mix output could not be verified.'},
            'supervision': {'controller_manifest_path': state['manifest_path'],
                'cleanup_complete': state.get('cleanup_complete') is True,
                'containment_mode': 'observed_pid_birth', 'unobserved_descendants_excluded': True}}
        atomic_json(failure_path, value)
        if _read_json(failure_path) != value:
            raise ValueError('Public failed envelope changed during publication.')
        return value


def run_supervised_mix(paths, *, duration_seconds, instructions=None, output_root):
    """Shared public CLI process owner; GUI uses the same controller directly."""
    controller = MixController(paths, duration_seconds=duration_seconds,
                               instructions=instructions, output_root=output_root)
    controller.start()
    try:
        while controller._thread is not None and controller._thread.is_alive():
            controller.join(.1)
    except KeyboardInterrupt:
        controller.cancel()
        controller.join(6)
    return controller.public_result()
