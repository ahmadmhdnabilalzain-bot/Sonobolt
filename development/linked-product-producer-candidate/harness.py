"""Private product copies with genuine orchestration and real byte authorities.

Numerical model/resampling, baseline observations, section inference and rendering
are controlled. The existing process facade simulates process/clock observations;
it still calls the actual optimized supervisor, entry, worker and provider. It is
not an actual process, numerical inference, musical or resource-performance test.
"""
from copy import deepcopy
import importlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from types import ModuleType, SimpleNamespace as NS
import uuid

import numpy as np
import soundfile as sf

from djai import automatic_analysis as automatic
from djai import audio as production_audio, cache as production_cache
from djai import scheduled_render
from djai.contracts import validate_report
from djai.technique_controls import POLICY

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


connected = load('_product_original_connected_fixture',
    ROOT/'development/spleeter-optimized-connected-candidate/test_connected_verifier.py')
# Observation-only adoption: original fixture/validators stay unchanged.
_trace = load('_product_filtered_trace', HERE/'trace_candidate.py')
connected.Trace = _trace.Trace


def header(path):
    info = sf.info(path)
    return {'name': Path(path).name, 'path': str(Path(path).resolve()),
            'duration_seconds': info.duration, 'sample_rate_hz': info.samplerate,
            'channels': info.channels, 'frames': info.frames}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def identity(path):
    path = Path(path).resolve()
    return {'path': str(path), 'bytes': path.stat().st_size,
            'sha256': automatic.file_digest(path)}


class ProductCase:
    def __init__(self, parent, tmp_path, monkeypatch):
        self.parent, self.root, self.monkeypatch = parent, tmp_path, monkeypatch
        self.calls, self.sections, self.analyses, self.renders = [], [], [], []
        self.hook = False
        self.on_baseline = self.on_render = self.on_complete = None
        self.after_worker = None
        self.sources = []
        for index in range(2):
            path = tmp_path/f'whole-source-{index}.wav'
            # Real complete two-second files. Their supplied pulse observations
            # below are synthetic analysis fixtures, not estimates of this tone.
            sf.write(path, np.full((16000, 2), .125 + index*.03125, dtype=np.float32),
                     8000, subtype='FLOAT')
            self.sources.append(path.resolve())
        self.original_sources = {str(p): identity(p) for p in self.sources}
        parent.clock = 100.
        parent.available_mib = 4096

        # The inherited lifecycle facade installs an audio import stub. Restore
        # genuine modules for the product path, using real SoundFile headers at
        # the external ffprobe boundary. No source hash validator is replaced.
        monkeypatch.setitem(sys.modules, 'djai.audio', production_audio)
        monkeypatch.setitem(sys.modules, 'djai.cache', production_cache)
        monkeypatch.setattr(production_audio, 'probe', header)
        monkeypatch.setattr(parent.module, 'probe', header)
        monkeypatch.setattr(scheduled_render, 'probe', header)
        monkeypatch.setitem(sys.modules, 'djai.jobs', parent.module)

        private = tmp_path/'private-product-code'; private.mkdir()
        for name in ('mix_job.py', 'mix_execution.py', 'spleeter_product.py', 'automatic_analysis.py',
                     'mix_controller.py', 'mix_job_worker.py', 'linked_evidence.py', 'producer_contract.py',
                     'fusion.py', 'lyric_recurrence.py', 'voice_activity_query.py'):
            shutil.copyfile(HERE/name, private/name)
        package_name = 'djai._product_trial_' + uuid.uuid4().hex
        package = ModuleType(package_name); package.__path__ = [str(private)]
        package.__version__ = importlib.import_module('djai').__version__
        monkeypatch.setitem(sys.modules, package_name, package)
        aliases = ('cache','contracts','engine','mix_instructions','mix_request',
                   'scheduled_render','set_planner',
                   'performance_contract','technique_selection','audio')
        for name in aliases:
            monkeypatch.setitem(sys.modules, package_name+'.'+name,
                                importlib.import_module('djai.'+name))
        monkeypatch.setitem(sys.modules, package_name+'.jobs', parent.module)
        for policy_name in ('fusion', 'lyric_recurrence', 'voice_activity_query'):
            policy = load(package_name+'.'+policy_name, private/(policy_name+'.py'))
            monkeypatch.setitem(sys.modules, 'djai.'+policy_name, policy)
            monkeypatch.setattr(importlib.import_module('djai'), policy_name, policy, raising=False)
        self.automatic = load(package_name+'.automatic_analysis', private/'automatic_analysis.py')
        monkeypatch.setattr(sys.modules[__name__], 'automatic', self.automatic)
        monkeypatch.setitem(sys.modules, 'djai.automatic_analysis', self.automatic)
        monkeypatch.setattr(importlib.import_module('djai'), 'automatic_analysis', self.automatic)
        self.adapter = load(package_name+'.spleeter_product', private/'spleeter_product.py')
        self.execution = load(package_name+'.mix_execution', private/'mix_execution.py')
        self.job = load(package_name+'.mix_job', private/'mix_job.py')
        self.controller = load(package_name+'.mix_controller', private/'mix_controller.py')
        self.worker = load(package_name+'.mix_job_worker', private/'mix_job_worker.py')
        self.producer = load(package_name+'.producer_contract', private/'producer_contract.py')
        # Explicit synthetic readiness for numerical/process-boundary tests only.
        self.adapter.STEM_READINESS = {'readiness_schema':'stem-startup-readiness-v1',
            'status':'synthetic_admitted_boundary', 'minimum_startup_seconds':1.,
            'runtime_manifest_sha256':None, 'scope':'not authentic runtime timing'}
        self.adapter.MODEL_ROOT = parent.case.model
        self.adapter.RUNTIME_ROOT = parent.case.runtime
        self.adapter.HELPER_DIRECTORY = parent.case.code
        manifest = identity(parent.case.runtime/'runtime-manifest.json')
        # Explicit tiny installation authority: never call it the authentic
        # 19,148-file runtime or rebase the future real v3 production pin.
        self.adapter.RUNTIME_MANIFEST_PIN = (manifest['bytes'], manifest['sha256'])
        self.selected = deepcopy(parent.case.contract.installed_selection(
            parent.case.model, parent.case.runtime))
        self.context = self.execution.ExecutionContext(started_monotonic=100.,
            deadline_monotonic=700., supervisor_guard=lambda: None,
            clock=lambda: parent.clock)
        self.section_model = {'name':'synthetic numerical section boundary', 'sha256':'e'*64}
        monkeypatch.setattr(automatic.LocalAdapters, 'baseline',
                            lambda adapter, path, cache_root: self.baseline(path))
        monkeypatch.setattr(automatic.LocalAdapters, 'resources',
            lambda adapter: {'available_mib':4096., 'process_tree_mib':64.})
        # Other installed model registries are unavailable in this bounded
        # fixture, except the explicit section numerical boundary. The v3
        # registry and original installed-selection validation remain genuine.
        monkeypatch.setattr(automatic.LocalAdapters, 'discover',
            lambda adapter, branch: {'selection':'sections','model':deepcopy(self.section_model)}
            if branch.name == 'sections' else None)
        monkeypatch.setattr(self.job, 'analyze', lambda path, **kw: self.baseline(path))
        genuine_automatic = automatic.analyze_automatic
        def observed_analysis(path, **kwargs):
            self.analyses.append({'path':str(path), 'budget':kwargs['budget'],
                'remaining_tracks':kwargs['remaining_tracks'], 'started':parent.clock})
            self.last_report = genuine_automatic(path, **kwargs)
            return self.last_report
        monkeypatch.setattr(self.job, 'analyze_automatic', observed_analysis)
        monkeypatch.setattr(self.adapter, '_run_isolated_worker', self.isolated)
        genuine_run_worker = parent.module.run_worker
        def dispatch(path, output_root, **kwargs):
            if kwargs['module'] == 'djai.structure_worker':
                return self.section(path, output_root, **kwargs)
            return genuine_run_worker(path, output_root, **kwargs)
        monkeypatch.setattr(parent.module, 'run_worker', dispatch)
        monkeypatch.setattr(self.job, 'render_scheduled_plan', self.render)

    def baseline(self, path):
        if self.on_baseline is not None: self.on_baseline(path)
        report = {'schema_version':'0.2.0',
            'source':{'sha256':automatic.file_digest(path),'duration_seconds':2.},
            'analysis':{'rhythm':{'status':'estimated','bpm':360.,
                'beats_seconds':[index/6 for index in range(12)]},
                'structure':{'boundary_candidates':[],'repetition':{'pairs':[]}},
                'timbre':{'frames':[]}},
            'processing':{'implementation_fingerprint':'d'*64},
            'warnings':[],'capabilities':[],'evidence':[]}
        validate_report(report)
        return report

    def isolated(self, path, output_root, *, selection, timeout_seconds, memory_mib,
                 _verifier=None):
        h = self.parent
        call = {'source':str(path),'selection':deepcopy(selection),'context':_verifier,
                'timeout':timeout_seconds,'memory':memory_mib,'started':h.clock}
        self.calls.append(call)
        # This is the actual reviewed parent handoff and actual optimized
        # supervisor. Its original worker request, private child entry, provider,
        # full WAV output and final dependency checks all still execute.
        h.case.entry._BACKEND.bind_verifier(_verifier, selection)(selection)
        h.source = Path(path); h.original_source = h.source.read_bytes()
        h.root.alive = True; h.child.alive = True; h.handle.returncode = None
        result = h.module.run_isolated_worker(path, output_root, selection=selection,
            timeout_seconds=timeout_seconds, memory_mib=memory_mib,
            scan_audio=h.scan_audio, _verifier=_verifier)
        call['result'] = deepcopy(result)
        if self.after_worker is not None: self.after_worker(call)
        return result

    def section(self, path, output_root, *, module, result_name, parameters,
                timeout_seconds, memory_mib):
        assert module == 'djai.structure_worker' and result_name == 'structure.json'
        source = read(parameters['separation_path'])
        self.sections.append({'source':str(path),'separation':deepcopy(source),
            'parameters':deepcopy(parameters),'timeout':timeout_seconds,'memory':memory_mib})
        folder = Path(output_root)/('section-numerical-'+uuid.uuid4().hex); folder.mkdir()
        result = {'status':'complete','source_sha256':automatic.file_digest(path),
            'duration_seconds':2.,'model':deepcopy(self.section_model),
            'capability_status':'estimated','segments':[], 'vocabulary':['verse','chorus'],
            'method':'Synthetic numerical section boundary; no functional truth.',
            'decision_policy':{'score_kind':'uncalibrated_model'},
            'separation_path':parameters['separation_path'],'separation_model':source['model'],
            'implementation_fingerprint':'9'*64,'limitations':['Functional roles remain unverified.'],
            'result_path':str(folder/'structure.json')}
        production_cache.atomic_json(folder/'structure.json', result)
        return result

    def render(self, plan, output_root):
        target, tracks, edges, fades, controls = scheduled_render._validate_plan(plan)
        self.renders.append(deepcopy(plan))
        folder = Path(output_root); folder.mkdir(parents=True)
        output = folder/'mix.wav'
        sf.write(output, np.zeros((target, 2),dtype=np.float32), 44100, subtype='FLOAT')
        result = {'status':'complete','path':str(output.resolve()),'frames':target,
            'sample_rate_hz':44100,'plan_sha256':automatic.digest(plan),
            'output_sha256':automatic.file_digest(output),'transitions':edges,
            'effect_execution_policy':POLICY,
            'effect_automation':[{**control,'prepared_return_sha256':'a'*64} for control in controls]}
        if self.on_render is not None: self.on_render(result)
        return result

    def run(self, *, supervised=True, instructions=None):
        def progress(state):
            if state['stage'] == 'complete' and self.on_complete is not None:
                self.on_complete(state)
        return self.job.create_mix(self.sources, duration_seconds=2.5,
            output_root=self.root/'product-output', instructions=instructions,
            execution_context=self.context if supervised else None, progress=progress)

    def damage(self, role):
        assert self.calls and 'result' in self.calls[0], 'A completed v3 worker must precede this observer.'
        result = self.calls[0]['result']; c = self.parent.case
        if role == 'runtime-tree':
            (c.runtime/'late-unapproved.py').write_bytes(b'late extra runtime member')
        else:
            paths = {'source':self.sources[0], 'canonical':Path(result['canonical_path']),
                'stem':Path(result['stems'][0]['path']),
                'request':Path(result['result_path']).with_name('job.json'),
                'status':Path(result['result_path']).with_name('job-status.json'),
                'result':Path(result['result_path']), 'model':c.model/'model.index',
                'runtime':c.runtime/'package-code.py','external':Path(c.external[1]['path']),
                'helper':c.code/'selection_verifier_candidate.py'}
            path = paths[role]; raw = path.read_bytes()
            path.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
        self.hook = True


def branches(report):
    return {row['name']:row for row in report['processing']['automatic_branches']}


def parent_controller(product, stdout_path):
    """Actual result/context/request/output readers; only process/UI facade.

    This is not a real controller process launch or cleanup demonstration.
    Original private policy code gets genuine captured byte/archive identities.
    """
    owner = product.controller.MixController.__new__(product.controller.MixController)
    owner.paths = product.sources
    owner.duration_seconds = 2.5
    owner.instructions = None
    owner.worker_root = product.root/'product-output'
    owner.folder = product.root/'controlled-supervisor'; owner.folder.mkdir()
    owner._sources = [{'path':row['path'], 'size':row['bytes'], 'sha256':row['sha256']}
                      for row in product.original_sources.values()]
    owner._inventory = []
    code = Path(product.controller.__file__).parent
    for name in ('fusion.py', 'lyric_recurrence.py', 'voice_activity_query.py'):
        path = code/name; row = identity(path)
        archive = owner.folder/'frozen-source'/name; archive.parent.mkdir(exist_ok=True)
        shutil.copyfile(path, archive)
        owner._inventory.append({'name':name,'path':row['path'],'sha256':row['sha256'],
                                 'archive_path':str(archive)})
    owner._state = {'stdout_path':str(stdout_path),
                    'implementation':{'source_inventory':deepcopy(owner._inventory)}}
    owner._pending_authorities = {}; owner._pending_linked_closures = []
    owner._pending_completion = None
    owner._set = lambda **values: owner._state.update(values)
    owner._guard = lambda: None
    owner._verify_provenance = lambda: None
    return owner
