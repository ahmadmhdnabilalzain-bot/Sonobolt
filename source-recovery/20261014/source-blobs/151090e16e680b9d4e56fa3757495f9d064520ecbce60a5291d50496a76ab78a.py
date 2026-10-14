"""One caller-owned deadline and immutable evidence context for a complete mix.

Cooperative guards do not interrupt blocking work. Public callers also retain
the enclosing MixController process owner; observed PID tracking is not kernel
containment of every possible descendant.
"""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import time

from .cache import file_hash
from .jobs import WorkerFatalError, WorkerIntegrityError, WorkerResourceError, WorkerCleanupError

EXECUTION_POLICY = 'supervised-automatic-mix-v1'


class ExecutionContext:
    def __init__(self, *, started_monotonic, deadline_monotonic, supervisor_guard,
                 clock=time.monotonic, memory_mib=3072, available_floor_mib=256):
        if (any(isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
                for value in (started_monotonic, deadline_monotonic))
                or not started_monotonic < deadline_monotonic <= started_monotonic+600
                or type(memory_mib) is not int or memory_mib != 3072
                or type(available_floor_mib) is not int or available_floor_mib != 256
                or not callable(supervisor_guard) or not callable(clock)):
            raise ValueError('Use the original finite deadline and fixed 600-second/3072-MiB/256-MiB policy.')
        self.started = float(started_monotonic)
        self.deadline = float(deadline_monotonic)
        self.clock = clock
        self.memory_mib = memory_mib
        self.available_floor_mib = available_floor_mib
        self._supervisor_guard = supervisor_guard
        self._fatal = None
        self._budget = None
        self._launch = None
        self._closures = []

    def check_deadline(self):
        """No process/resource callback after the final authority hash pass."""
        if self._fatal is not None:
            raise self._fatal
        if self.clock() >= self.deadline:
            self._fatal = WorkerResourceError('The original whole mix-job deadline expired.')
            raise self._fatal

    def guard(self):
        self.check_deadline()
        try:
            self._supervisor_guard()
        except WorkerFatalError as error:
            self._fatal = error
            raise
        except Exception as error:
            self._fatal = WorkerResourceError('The enclosing supervisor stopped the mix job: '+str(error))
            raise self._fatal from error
        self.check_deadline()

    def analysis_budget(self):
        if self._budget is None:
            from .automatic_analysis import SharedJobBudget
            self._budget = SharedJobBudget(deadline_monotonic=self.deadline,
                supervisor_guard=self.guard, clock=self.clock, memory_mib=self.memory_mib)
        return self._budget

    @classmethod
    def from_launch(cls, path, expected_sha256):
        """Reconstruct a bound context inside the private worker, never reset time."""
        import psutil
        path = Path(path)
        try:
            if (not path.is_absolute() or path.is_symlink() or path.resolve() != path
                    or path.stat().st_size > 2*1024**2 or not isinstance(expected_sha256, str)
                    or len(expected_sha256) != 64):
                raise ValueError('Invalid private launch path, hash or JSON budget.')
            with path.open('rb') as stream:
                payload = stream.read(2*1024**2+1)
            if len(payload) > 2*1024**2:
                raise ValueError('Private launch grew beyond its 2 MiB JSON budget.')
            if hashlib.sha256(payload).hexdigest() != expected_sha256 or file_hash(path) != expected_sha256:
                raise ValueError('Private launch identity changed.')
            launch = json.loads(payload.decode('utf-8'), parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
            execution = launch['execution']
            if (launch.get('launch_schema_version') != '1.0' or not isinstance(execution, dict)
                    or execution.get('policy_version') != EXECUTION_POLICY
                    or not isinstance(launch.get('paths'), list) or not 2 <= len(launch['paths']) <= 20
                    or any(not isinstance(value, str) or not Path(value).is_absolute() for value in launch['paths'])
                    or not Path(launch['output_root']).is_absolute()
                    or Path(launch['output_root']).resolve() != path.parent/'worker'
                    or execution['worker_root'] != launch['output_root']):
                raise ValueError('Private launch differs from its owned source/job scope.')
            parent_pid, parent_birth = execution['supervisor_pid'], execution['supervisor_birth']
            if (type(parent_pid) is not int or parent_pid <= 0 or isinstance(parent_birth, bool)
                    or not isinstance(parent_birth, (int, float)) or not math.isfinite(parent_birth)):
                raise ValueError('Missing enclosing supervisor identity.')
            known = {}
            def live_guard():
                try:
                    parent = psutil.Process(parent_pid)
                    if parent.create_time() != parent_birth or not parent.is_running():
                        raise WorkerCleanupError('The enclosing supervisor identity exited or changed.')
                    root = psutil.Process()
                    birth = root.create_time()
                    children = root.children(recursive=True)
                    if psutil.Process(root.pid).create_time() != birth:
                        raise WorkerCleanupError('Worker resource root identity changed during discovery.')
                    for child in [root, *children]:
                        try:
                            known.setdefault(child.pid, child.create_time())
                        except psutil.NoSuchProcess:
                            pass
                    rss = 0
                    for pid, remembered in list(known.items()):
                        try:
                            current = psutil.Process(pid)
                            if current.create_time() == remembered and current.is_running():
                                rss += current.memory_info().rss
                        except psutil.NoSuchProcess:
                            pass
                    if rss > 3072*1024**2 or psutil.virtual_memory().available < 256*1024**2:
                        raise WorkerResourceError('Whole mix worker breached its memory/floor policy.')
                except (psutil.NoSuchProcess, psutil.AccessDenied) as error:
                    raise WorkerCleanupError('Cannot observe the supervised mix identities.') from error
            context = cls(started_monotonic=execution['started_monotonic'],
                deadline_monotonic=execution['deadline_monotonic'], supervisor_guard=live_guard,
                memory_mib=execution['memory_mib'], available_floor_mib=execution['available_floor_mib'])
            if context.started > context.clock():
                raise ValueError('Private launch start lies in the future on this machine.')
            context._launch = (path, expected_sha256, deepcopy(launch))
            context.guard()
            context.verify_dependencies()
            return context, launch
        except WorkerFatalError:
            raise
        except (OSError, ValueError, KeyError, TypeError, UnicodeError) as error:
            raise WorkerIntegrityError('Invalid supervised private launch: '+str(error)) from error

    def retain_analysis(self, report, *, source_path, owned_root):
        from .automatic_analysis import capture_dependency_closure
        try:
            closure = capture_dependency_closure(report, source_path=source_path, owned_root=owned_root)
        except WorkerFatalError as error:
            self._fatal = error
            raise
        self._closures.append(deepcopy(closure))
        return deepcopy(closure)

    def verify_dependencies(self):
        """Callback-free file pass, including earlier tracks and launch authority."""
        self.check_deadline()
        try:
            self._verify_dependencies_files()
        except WorkerFatalError as error:
            self._fatal = error
            raise
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            self._fatal = WorkerIntegrityError('Whole-job source/code/dependency authority failed: '+str(error))
            raise self._fatal from error

    def _verify_dependencies_files(self):
        from .automatic_analysis import verify_dependency_closure
        if self._launch is not None:
            path, identity, launch = self._launch
            if file_hash(path) != identity:
                raise WorkerIntegrityError('Private launch changed during the mix job.')
            execution = launch['execution']
            sources = execution['source_identities']
            if (not isinstance(sources, list) or len(sources) != len(launch['paths'])
                    or any(not isinstance(row, dict) for row in sources)
                    or [row.get('path') for row in sources] != launch['paths']):
                raise WorkerIntegrityError('Private launch source order/identities differ from the customer files.')
            for row in sources:
                if (type(row.get('size')) is not int or row['size'] < 0
                        or not isinstance(row.get('sha256'), str) or len(row['sha256']) != 64):
                    raise WorkerIntegrityError('Private launch source identity fields are invalid.')
                source = Path(row['path'])
                if source.stat().st_size != row['size'] or file_hash(source) != row['sha256']:
                    raise WorkerIntegrityError('Original uploaded source changed during the supervised mix.')
            implementation = execution['implementation']
            from .audio import ROOT
            inventory = implementation['source_inventory']
            if sorted(row['path'] for row in inventory) != sorted(str(p.resolve()) for p in (ROOT/'src'/'djai').rglob('*.py')):
                raise WorkerIntegrityError('Whole-job implementation inventory changed.')
            from .pyin_frontend import _read_source
            for row in inventory:
                _read_source(Path(row['path']), row['source_original'])
                _read_source(Path(row['archive_path']), row['archive_original'])
            pairs = [(row['path'], row['sha256']) for row in inventory]
            pairs += [(row['archive_path'], row['sha256']) for row in inventory]
            pairs += [(implementation['controller_path'], implementation['controller_sha256']),
                      (implementation['controller_archive'], implementation['controller_sha256'])]
            pairs += [(implementation[key+'_path'], implementation[key+'_sha256'])
                      for key in ('python', 'supervisor_python', 'ffmpeg', 'ffprobe')]
            for name, expected in pairs:
                if file_hash(Path(name)) != expected:
                    raise WorkerIntegrityError('Whole-job implementation/runtime changed: '+name)
        for closure in self._closures:
            verify_dependency_closure(closure)
        self.check_deadline()
        if self._launch is not None:
            # The final clock callback must not authorize new package members/owners.
            inventory = self._launch[2]['execution']['implementation']['source_inventory']
            if sorted(row['path'] for row in inventory) != sorted(str(p.resolve()) for p in (ROOT/'src'/'djai').rglob('*.py')):
                raise WorkerIntegrityError('Recursive implementation changed after the final clock.')
            for row in inventory:
                _read_source(Path(row['path']), row['source_original'])
                _read_source(Path(row['archive_path']), row['archive_original'])
