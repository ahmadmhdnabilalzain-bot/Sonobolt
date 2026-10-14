"""Controlled grant transport and genuine default delegation software fixture.

Popen/psutil/runtime identity observations are facades, not an actual process.
Default mode executes real run_child/consume_grant/from_launch/launcher/driver.
Only its invented input anchors, baseline, optional providers and resources are
controlled. This never reads authentic MP3s or publisher annotation contents.
"""
from copy import deepcopy
import hashlib
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(path, label):
    spec = importlib.util.spec_from_file_location(label + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def identity(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def copy_to(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    raw = Path(source).read_bytes()
    target.write_bytes(raw)
    assert target.read_bytes() == raw


def install_release(root):
    release = json.loads((HERE/'VERIFIED-RELEASE.json').read_bytes())
    folder = root/HERE.relative_to(ROOT)
    for name in [*release['files'], 'VERIFIED-RELEASE.json']:
        copy_to(HERE/name, folder/name)
    for key in ('loader_qualification_reference', 'word_qualification_reference'):
        row = release[key]
        copy_to(ROOT/row['path'], root/row['path'])
    return folder


class GrantCase:
    """Derivative of the original earned grant fixture, with isolated Popen."""
    def __init__(self, tmp_path, monkeypatch, *, alias=True, damage=None,
                 delegate=None, default=False):
        self.parent = load(HERE/'supervisor_candidate.py', '_current_parent_')
        self.child = load(HERE/'child_candidate.py', '_current_child_')
        self.root = tmp_path/'project'
        (self.root/'src/djai').mkdir(parents=True)
        self.source = self.root/'src/djai/__init__.py'
        self.source.write_bytes(b'# original controlled grant source\n')
        self.sources = []
        for index in range(2):
            path = self.root/('original-'+str(index)+'.mp3')
            path.write_bytes(('opaque original '+str(index)).encode())
            self.sources.append(path)
        self.runtime = self.root/'runtime-anchor'
        self.runtime.write_bytes(b'controlled physical runtime authority only')
        self.launch_alias = self.root/'python-original-alias' if alias else self.runtime
        if alias:
            self.launch_alias.symlink_to(self.runtime)
        self.calls, self.grants, self.contexts = [], [], []
        self.delegated, self.results, self.errors = [], [], []
        self.phase, self.parent_pid, self.parent_birth = 'parent', 12345, 5.5
        self.started = time.monotonic()-60.
        self.deadline = self.started+600.
        self.damage, self.delegate, self.default = damage, delegate, default
        self.output = None
        from djai import audio
        self.original_executable = audio.executable
        monkeypatch.setattr(audio, 'ROOT', self.root)
        # Isolated parent's source discovery observes opaque runtime anchors;
        # any genuine child-side source header probe keeps its real executable.
        monkeypatch.setattr(audio, 'executable', lambda name:
            str(self.runtime) if self.phase == 'parent' else self.original_executable(name))
        def process(pid=None):
            if pid is None:
                return SimpleNamespace(pid=self.parent_pid if self.phase == 'parent' else 54321,
                    ppid=lambda:self.parent_pid, parent=lambda:process(self.parent_pid),
                    create_time=lambda:self.parent_birth, is_running=lambda:True,
                    children=lambda recursive:[], memory_info=lambda:SimpleNamespace(rss=1024))
            return SimpleNamespace(pid=pid, create_time=lambda:self.parent_birth,
                is_running=lambda:True, children=lambda recursive:[],
                memory_info=lambda:SimpleNamespace(rss=1024),
                cmdline=lambda:[str(self.launch_alias),str(Path(self.parent.__file__)),'--jam-alt-launcher'])
        monkeypatch.setattr(self.child.psutil, 'Process', process)
        monkeypatch.setattr(self.child.psutil, 'virtual_memory',
            lambda:SimpleNamespace(available=4096*1024**2))
        self.parent.time = SimpleNamespace(monotonic=lambda:self.started, sleep=lambda seconds:None)
        self.parent.PROJECT_ROOT = self.root
        self.parent.CHILD_ENTRY = HERE/'child_candidate.py'
        self.parent.SOURCE_PATHS = tuple(self.sources)
        self.parent.RUNTIME_PATHS = None
        self.parent.sys = SimpleNamespace(executable=str(self.launch_alias))
        original_consume = self.child.consume_grant
        def observe_consume(path, digest):
            result = original_consume(path, digest)
            self.contexts.append(result[0])
            return result
        # Delegating observer: no grant/context construction or proof bypass.
        self.child.consume_grant = observe_consume
        case = self
        class Process:
            pid = 54321
            returncode = 0
            def __init__(self, command, **kwargs):
                case.calls.append(list(command))
                assert kwargs['cwd'] == case.root
                path = Path(command[command.index('--grant')+1])
                digest = command[command.index('--sha256')+1]
                launch = json.loads(path.read_bytes())
                case.grants.append((path,digest,deepcopy(launch)))
                assert launch['execution']['started_monotonic'] == case.started
                assert launch['execution']['deadline_monotonic'] == case.deadline
                assert launch['execution']['memory_mib'] == 3072
                assert launch['execution']['available_floor_mib'] == 256
                if case.damage is not None:
                    digest = case.damage(case,path,digest,launch)
                def operation(project, output, *, execution_context):
                    from djai.mix_execution import ExecutionContext
                    assert isinstance(execution_context, ExecutionContext)
                    assert project == case.root and output == path.parent/'worker'
                    assert execution_context.started == case.started
                    assert execution_context.deadline == case.deadline
                    assert 500. < execution_context.deadline-execution_context.clock() <= 540.
                    execution_context.guard()
                    case.delegated.append(execution_context)
                    if case.delegate is not None:
                        return case.delegate(case,project,output,execution_context)
                    return {'status':'complete_technical_diagnostic',
                            'evaluated_transitions':0,'scores':{}}
                case.phase = 'child'
                try:
                    if case.default:
                        # The genuine default branch receives no operation override.
                        result = case.child.run_child(path,digest)
                    else:
                        result = case.child.run_child(path,digest,operation=operation)
                    case.results.append(result)
                    kwargs['stdout'].write(json.dumps(result).encode())
                    kwargs['stdout'].flush()
                    if case.default and result.get('status') != 'complete_technical_diagnostic':
                        # Match child.main's existing noncomplete exit policy.
                        self.returncode = 2
                except Exception as error:
                    case.errors.append(error)
                    self.returncode = 2
                finally:
                    case.phase = 'parent'
            def poll(self): return self.returncode
            def wait(self, timeout=None): return self.returncode
        # Keep genuine child ffprobe subprocess.run separate from this facade.
        parent_subprocess = self.parent.subprocess
        self.parent.subprocess = SimpleNamespace(**vars(parent_subprocess))
        self.parent.subprocess.Popen = Process

    def run(self):
        code = self.parent.main(['--jam-alt-launcher'])
        paths = list((self.root/'.runtime/verification').glob('guarded-*/result.json'))
        assert len(paths) == 1
        self.output = json.loads(paths[0].read_bytes())
        return code


def rewrite_consistent(case, path, launch, *, physical_command=False):
    if physical_command:
        launch['jam_supervisor']['command'] = [launch['execution']['implementation']['python_path'],
                                               str(HERE/'child_candidate.py')]
    raw = json.dumps(launch,sort_keys=True,allow_nan=False).encode()
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    journal = path.parent/'result.json'
    saved = json.loads(journal.read_bytes())
    saved['command'] = [*launch['jam_supervisor']['command'],'--grant',str(path),'--sha256',digest]
    saved['supervisor_grant'] = {'path':str(path),'bytes':len(raw),'sha256':digest}
    journal.write_bytes(json.dumps(saved,sort_keys=True,allow_nan=False).encode())
    return digest


def prepare_default(case, tmp_path, monkeypatch):
    """Reuse current14 fixture and real default pipeline, only controlled data."""
    from djai import audio, engine, automatic_analysis
    tmp_path.mkdir()
    controls = load(ROOT/'development/jamalt-current-word-loader-relative-controls-successor/test_default_loader.py',
                    '_earned_current_loader_fixture_')
    controls.LAUNCH = HERE
    api, root, fixed, metadata, original_fixture, codes = controls._case(tmp_path,monkeypatch)
    harness = load(ROOT/'development/jam-alt-transition-diagnostic-candidate/harness.py', '_baseline_fixture_')
    sources = [root/row['path_relative_to_project'] for row in fixed['source_rows']]
    wave_root = tmp_path/'invented-wave-inputs'
    wave_root.mkdir()
    for path,invented,declared in zip(sources,harness.recordings(wave_root),fixed['source_rows']):
        path.write_bytes(invented.read_bytes())
        row = identity(path)
        declared.update(row)
        declared['license']['source_sha256'] = row['sha256']
        declared['retained_duration_seconds'] = 40.
    api.PROTOCOL_PATH.write_bytes(json.dumps(fixed,sort_keys=True).encode())
    protocol_pin = identity(api.PROTOCOL_PATH)
    upstream = ROOT/'development/jamalt-current-word-summary-owner-successor'
    for name in ('SOURCE-PINS.json','FIXED-PROTOCOL.json'):
        copy_to(upstream/name,root/upstream.relative_to(ROOT)/name)
    for relative,expected in json.loads((upstream/'SOURCE-PINS.json').read_bytes())['files'].items():
        assert identity(ROOT/relative) == expected
        copy_to(ROOT/relative,root/relative)
    # Full real-source membership under the genuine reconstructed grant.
    for path in sorted((ROOT/'src/djai').glob('*.py')):
        copy_to(path,root/path.relative_to(ROOT))
    source_path = install_release(root)/'launcher_candidate.py'
    state = {'baseline':[],'unsupported':True}
    measured = harness.NumericAdapters(state)
    observed = {'loaded':0,'real_adapter':[],'registry':[],'workers':0}
    original_exec = importlib.machinery.SourceFileLoader.exec_module
    def execute(loader,module):
        original_exec(loader,module)
        if Path(getattr(module,'__file__','')) == source_path:
            observed['loaded'] += 1
            # Only controlled fixture anchors; no callable loader/driver replaced.
            module.PROTOCOL_PATH = api.PROTOCOL_PATH
            module.PROTOCOL_PIN = (protocol_pin['bytes'],protocol_pin['sha256'])
            module.CODE_PINS_PATH = api.CODE_PINS_PATH
            row = identity(api.CODE_PINS_PATH)
            module.CODE_PINS_PIN = (row['bytes'],row['sha256'])
    monkeypatch.setattr(importlib.machinery.SourceFileLoader,'exec_module',execute)
    def baseline(path, **kwargs):
        report = measured.baseline(path,kwargs.get('cache_root'))
        report['source']['sample_rate_hz'] = 8000
        return report
    monkeypatch.setattr(engine,'analyze',baseline)
    original_baseline = automatic_analysis.LocalAdapters.baseline
    def default_baseline(self,*args,**kwargs):
        assert type(self) is automatic_analysis.LocalAdapters
        observed['real_adapter'].append(self)
        return original_baseline(self,*args,**kwargs)
    monkeypatch.setattr(automatic_analysis.LocalAdapters,'baseline',default_baseline)
    def no_models(module,name):
        observed['registry'].append((module,name))
        return None
    monkeypatch.setattr(automatic_analysis.LocalAdapters,'_registry',staticmethod(no_models))
    monkeypatch.setattr(automatic_analysis.LocalAdapters,'resources',
        lambda self:{'available_mib':400.,'process_tree_mib':64.})
    def no_worker(*args,**kwargs):
        observed['workers'] += 1
        raise AssertionError('Unavailable fixture must not launch a model worker.')
    monkeypatch.setattr(automatic_analysis.LocalAdapters,'_execute_worker',no_worker)
    raw_reference = metadata[api.RAW_METADATA_RELATIVE]
    original_open = Path.open
    def unopened(path,*args,**kwargs):
        assert path != raw_reference, 'Unsupported diagnostic must not open raw reference.'
        return original_open(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',unopened)
    case.root, case.sources = root, sources
    case.source = root/'src/djai/__init__.py'
    case.parent.PROJECT_ROOT = root
    case.parent.SOURCE_PATHS = tuple(sources)
    monkeypatch.setattr(audio,'ROOT',root)
    return state,observed
