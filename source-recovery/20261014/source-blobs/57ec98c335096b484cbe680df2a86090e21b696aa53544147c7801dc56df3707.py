"""Finite orchestration controls; not installed-model, ABI, or music evidence.

Only future root-owned pytest execution imports NumPy/Torch. Source authoring
and local verification are stdlib hash/AST work. The unchanged comparator and
historical helper run against an explicit private TEST protocol and byte files.
The forward model, two decoders, audio decode, origin discovery and typed launch
are controlled boundaries. Actual retention, saved-file reads, scorer, finality,
and publication/retraction functions are never replaced with passing stubs.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'src/djai/__init__.py').is_file())
COMPARISON = HERE.parent
SUBJECT_PIN = (21100, 'ca1faf2b9b384aaf18e84927763c8dd060089695df895c9238cf121291ab4e03')
HELPER_PIN = (22832, 'd1a27921206f7ae296a0153b9adbcb73b33c6d0f1e2660b97a7bda8537e921b4')
BOOTSTRAP_PIN = (20034, '3525428446703543f000d62cc9937eafeb5e7984ff69fd6f935b6ee2fdfcc093')
REQUIREMENTS_PIN = (1673, 'd90092e6ac73fa1b48ea8daf9ab16aeec5f2b7a6dadb76c5651f21471a2f7e30')


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode()


def identity(path):
    raw = Path(path).read_bytes()
    return {'path': str(Path(path).resolve()), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else encoded(value)
    with path.open('xb') as stream:
        stream.write(raw)
    return identity(path)


def pinned(path, pin):
    raw = path.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == pin
    return raw


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module', autouse=True)
def original_source_epoch():
    authority = json.loads((HERE / 'SOURCE-ORIGIN.json').read_text())
    originals = {}
    for relative, row in authority['files'].items():
        path = ROOT / relative
        originals[relative] = pinned(path, (row['bytes'], row['sha256']))
    members = sorted(p.relative_to(ROOT).as_posix()
                     for p in (ROOT / 'src/djai').rglob('*.py'))
    assert members == authority['source_members']
    try:
        yield
    finally:
        assert sorted(p.relative_to(ROOT).as_posix()
                      for p in (ROOT / 'src/djai').rglob('*.py')) == members
        for relative, raw in originals.items():
            assert (ROOT / relative).read_bytes() == raw


class Case:
    """Explicit TEST admission. No row represents an actual model or ABI."""

    def __init__(self, tmp_path, monkeypatch):
        import numpy as np
        import torch

        self.np, self.torch = np, torch
        self.original_torch_threads = torch.get_num_threads()
        self.base = (tmp_path / 'test-repository').resolve()
        self.component_dir = self.base / 'development/temporal_comparison'
        self.source = self.base / 'src/djai/__init__.py'
        put(self.source, b'# TEST-only package origin; not a production model.\n')
        component = self.component_dir / 'compare_decoders.py'
        put(component, pinned(COMPARISON / 'compare_final0.py', SUBJECT_PIN))
        put(self.component_dir / 'original-measure_b03.py.txt',
            pinned(COMPARISON / 'original-measure_b03.py.txt', HELPER_PIN))
        self.module = load(component, '_owned_fixed_comparison')
        self.helper = self.module._helper()
        self.trace, self.inputs = [], []
        self.saved, self.annotation_reads = [], []
        self.forward_count, self.typed_count = 0, 0
        self.forward_hook = self.decode_hook = self.final_clock_hook = None
        self.publication_hook = None
        self.now = 100.0
        monkeypatch.setattr(self.module, 'NATIVE_CLOCK', lambda: self.now)
        self.outputs = self.base / 'outputs'
        self.outputs.mkdir()
        self.sources, self.annotations = [], []
        for index in range(2):
            # Deliberately not audio. Only the explicit decode boundary reads it.
            self.sources.append(put(self.base / f'inputs/source-{index}.bytes',
                                    f'owned TEST source {index}'.encode()))
            jams = {'file_metadata': {'duration': 18.0}, 'annotations': [{
                'namespace': 'beat_position', 'data': [
                    {'time': i * .5, 'value': {'position': i % 4 + 1,
                     'measure': i // 4 + 1, 'num_beats': 4, 'beat_units': 4}}
                    for i in range(36)]}]}
            self.annotations.append(put(self.base / f'inputs/source-{index}.jams', jams))
        manifest = put(self.base / 'inputs/manifest.json', {
            'purpose': 'owned_software_control_no_corpus_or_audio_claim'})
        protocol = {'schema': 'TEST-only-private-two-case-protocol',
            'manifest_relative_path': 'inputs/manifest.json',
            'manifest_bytes': manifest['bytes'], 'manifest_sha256': manifest['sha256'],
            'measurement': {'bars': 8, 'beat_tolerance_seconds': .07,
                'downbeat_tolerance_seconds': .07, 'duration_tolerance_seconds': .05},
            'cases': []}
        for index, (source, annotation) in enumerate(zip(self.sources, self.annotations)):
            row = {'id': f'owned-software-{index}'}
            for role, ref in (('audio', source), ('annotation', annotation)):
                row.update({role + '_relative_path': Path(ref['path']).relative_to(self.base).as_posix(),
                    role + '_bytes': ref['bytes'], role + '_sha256': ref['sha256']})
            protocol['cases'].append(row)
        ref = put(self.component_dir / 'B03-PROTOCOL.json', protocol)
        monkeypatch.setattr(self.module, 'PROTOCOL_PIN', (ref['bytes'], ref['sha256']))

        # Actual Tensor operations are used, but origin discovery is explicitly
        # controlled. This small inventory is not a real installed-runtime proof.
        origins = {'djai': str(self.source)}
        for name in ('psutil', 'torch', 'torchaudio', 'soxr', 'beat_this', 'madmom'):
            ref = put(self.base / 'runtime' / name / '__init__.py',
                      ('# TEST origin ' + name + '\n').encode())
            origins[name] = ref['path']
        beat_root = Path(origins['beat_this']).parent
        for relative, field in (('inference.py', 'INFERENCE_PIN'),
                                ('model/postprocessor.py', 'POSTPROCESSOR_PIN')):
            ref = put(beat_root / relative, ('# controlled boundary ' + relative).encode())
            monkeypatch.setattr(self.module, field, (ref['bytes'], ref['sha256']))
        self.checkpoint = self.base / '.runtime/beat-this-final0-acquisition/final0.ckpt'
        checkpoint = put(self.checkpoint, b'TEST checkpoint identity, no trained weights')
        self.selected_manifest = {'schema':'beat-this-final0-acquisition-receipt-v1',
            'status':'acquired_bytes_not_loaded','model':'final0','checkpoint_reference':checkpoint,
            'publisher_sha256':None,'model_loaded':False,'inference_performed':False,
            'sha256':checkpoint['sha256'],'scope':'software_control_only'}
        manifest = put(self.checkpoint.parent / 'manifest.json', self.selected_manifest)
        monkeypatch.setattr(self.module,'CHECKPOINT_PIN',(checkpoint['bytes'],checkpoint['sha256']))
        monkeypatch.setattr(self.module,'ACQUISITION_PIN',(manifest['bytes'],manifest['sha256']))
        abi = put(self.base / 'runtime/controlled-abi.json', {'scope': 'TEST boundary only'})
        build = put(self.base / 'runtime/controlled-build.json', {'scope': 'TEST boundary only'})
        native = {}
        for name in ('python', 'supervisor_python', 'ffmpeg', 'ffprobe'):
            native[name] = put(self.base / 'runtime' / (name + '.bytes'), name.encode())
        controller = put(self.base / 'runtime/controller.py', b'# TEST controller identity\n')
        archive = put(self.base / 'runtime/source-archive.py', self.source.read_bytes())
        controller_archive = put(self.base / 'runtime/controller-archive.py',
                                 Path(controller['path']).read_bytes())
        implementation = {'source_inventory': [{'path': str(self.source),
            'archive_path': archive['path'], 'sha256': archive['sha256']}],
            'controller_path': controller['path'], 'controller_archive': controller_archive['path'],
            'controller_sha256': controller['sha256']}
        for name, row in native.items():
            implementation[name + '_path'] = row['path']
            implementation[name + '_sha256'] = row['sha256']
        self.launch = {'paths': [r['path'] for r in self.sources],
            'output_root': str(self.outputs), 'execution': {'started_monotonic': 100.0,
                'deadline_monotonic': 700.0, 'memory_mib': 3072, 'available_floor_mib': 256,
                'implementation': implementation, 'source_identities': self.sources}}
        self.launch_ref = put(self.base / 'launch.json', self.launch)
        self.noncritical = self.base / 'runtime/noncritical-leaf.bytes'
        put(self.noncritical,b'original owned runtime leaf')
        files = [identity(p) for p in sorted(self.base.rglob('*')) if p.is_file()]
        self.runtime = {'schema': 'b03-final0-dbn-runtime-admission-v1',
            'madmom_source_revision': self.module.MADMOM_REVISION, 'madmom_models_included': False,
            'files': files, 'source_members': ['src/djai/__init__.py'], 'import_roots': origins,
            'compiled_import_receipt': abi, 'build_provenance_reference': build,
            'checkpoint_reference': checkpoint, 'model_manifest_reference': manifest}
        self.runtime_ref = put(self.base / 'runtime-admission.json', self.runtime)

        case = self
        class ControlledContext:
            @classmethod
            def from_launch(cls, path, sha):
                case.typed_count += 1
                assert path == case.launch_ref['path'] and sha == case.launch_ref['sha256']
                launch = case.helper['read_json'](case.launch_ref, {})
                context = cls()
                context.started, context.deadline = 100.0, 700.0
                context.memory_mib, context.available_floor_mib = 3072, 256
                context._supervisor_guard = object()
                context._launch = (path, sha, deepcopy(launch))
                context._closures, context._fatal = [], None
                context.clock = case.final_clock
                case.context = context
                return context, launch

            def guard(self):
                case.trace.append('controlled_guard')
                if case.now >= self.deadline:
                    raise TimeoutError('TEST original allowance expired')

            def verify_dependencies(self):
                case.trace.append('controlled_dependencies')

        def timeline(path, expected_sha256):
            assert identity(path)['sha256'] == expected_sha256
            return {'source_duration_seconds': 18.0, 'source_timeline': {
                'sample_rate_hz': 44100, 'frames': 793800, 'duration_seconds': 18.0}}

        def audio_load(path):
            index = next(i for i, r in enumerate(case.sources) if r['path'] == str(path))
            return {'sha256': identity(path)['sha256'], 'duration_seconds': 18.0}, None, np.array([index]), None

        class Forward:
            def __init__(self, *, checkpoint_path, device, float16):
                assert checkpoint_path == str(case.checkpoint) and device == 'cpu' and float16 is False
                case.trace.append('forward_constructor')

            def __call__(self, mono, rate):
                index = int(mono[0])
                assert rate == 22050 and index == case.forward_count
                case.forward_count += 1
                case.trace.append(('forward', index))
                if case.forward_hook:
                    case.forward_hook(index)
                return torch.tensor([index + i / 100 for i in range(40)], dtype=torch.float32), \
                    torch.tensor([index + i / 200 for i in range(40)], dtype=torch.float32)

        class Decoder:
            def __init__(self, *, type, fps):
                assert type in ('minimal', 'dbn') and fps == 50
                self.name = type

            def __call__(self, beat, down):
                index = case.forward_count - 1
                case.trace.append(('decoder', index, self.name))
                case.inputs.append((index, self.name, beat, down, beat.tolist(), down.tolist()))
                if case.decode_hook:
                    case.decode_hook(index, self.name, beat, down)
                # A minimal decoder may mutate its private reconstructed tensor;
                # the second decoder must still see the original saved values.
                if self.name == 'minimal':
                    beat[0] = 999.0
                    down[0] = 888.0
                return np.arange(36, dtype=float) * .5, np.arange(9, dtype=float) * 2

        modules = {}
        for name in ('djai', 'djai.audio', 'djai.models', 'djai.mix_execution',
                     'beat_this', 'beat_this.inference', 'beat_this.model', 'beat_this.model.postprocessor'):
            module = ModuleType(name)
            module.__path__ = []
            modules[name] = module
            monkeypatch.setitem(sys.modules, name, module)
        modules['djai'].audio = modules['djai.audio']
        modules['djai'].models = modules['djai.models']
        modules['djai.audio'].native_decoded_timeline = timeline
        modules['djai.audio'].load_audio = audio_load
        modules['djai.audio'].ANALYSIS_RATE = 22050
        modules['djai.audio'].executable = lambda role: native[role]['path']
        modules['djai.models'].installed_model = lambda: (_ for _ in ()).throw(AssertionError('Installed small0 selector must never run'))
        modules['djai.mix_execution'].ExecutionContext = ControlledContext
        modules['beat_this.inference'].Audio2Frames = Forward
        modules['beat_this.model.postprocessor'].Postprocessor = Decoder
        original_find = self.module.importlib.machinery.PathFinder.find_spec
        def find_spec(name, *args, **kwargs):
            if name in origins:
                return SimpleNamespace(origin=origins[name])
            return original_find(name, *args, **kwargs)
        monkeypatch.setattr(self.module.importlib.machinery.PathFinder, 'find_spec', find_spec)

        original_read, original_publish = self.helper['read_json'], self.helper['publish']
        original_retain = self.helper['retain']
        annotations = {r['path'] for r in self.annotations}
        def observe_read(ref, retained):
            if ref['path'] in annotations:
                # Count semantic body reads, not allowed pre-prediction byte hashing.
                preds = [r for r in self.saved if r['path'].endswith(('-minimal.json', '-dbn.json'))]
                assert case.forward_count == 2 and len(preds) == 4
                for row in preds:
                    assert identity(row['path']) == row
                self.annotation_reads.append(ref['path'])
                self.trace.append(('annotation_body', ref['path']))
            return original_read(ref, retained)
        def observe_publish(path, value, retained):
            row = original_publish(path, value, retained)
            self.saved.append(row)
            self.trace.append(('published', path.name))
            return row
        def observe_retain(path, retained, expected=None):
            row = original_retain(path, retained, expected)
            if Path(path).name == 'results.json' and self.publication_hook:
                hook, self.publication_hook = self.publication_hook, None
                hook(Path(path), row)
            return row
        helpers = dict(self.helper)
        helpers.update(read_json=observe_read, publish=observe_publish, retain=observe_retain)
        monkeypatch.setattr(self.module, '_helper', lambda: helpers)

    def final_clock(self):
        self.trace.append('final_clock')
        if self.final_clock_hook:
            self.final_clock_hook()
        return self.now

    def run(self):
        # Transparent TEST pre-import admission of owned byte files. The genuine
        # shared ledger and original retain/proof/scorer are not replaced.
        retained = {}
        for row in self.runtime['files']:
            self.helper['retain'](row['path'],retained,row)
        runtime = deepcopy(self.runtime)
        runtime['checkpoint_reference'] = identity(self.checkpoint)
        # Wrong checkpoint controls intentionally provide a third unadmitted row.
        if runtime != self.runtime:
            raw = encoded(runtime)
            Path(self.runtime_ref['path']).write_bytes(raw)
            runtime_ref = identity(self.runtime_ref['path'])
        else:
            runtime_ref = self.runtime_ref
        authority_module = load(COMPARISON/'authority.py','_owned_final0_authority')
        critical = [r['path'] for r in runtime['files'] if 'noncritical-leaf' not in r['path']]
        # Ledger construction still uses original admitted runtime rows. Runtime
        # disagreement reaches the comparator's bound metadata/model predicate.
        authority = authority_module.AuthorityLedger(self.module._helper(),retained,self.runtime,critical)
        self.authority = authority
        return self.module.run_comparison(launch_reference=self.launch_ref,
            runtime_admission_reference=runtime_ref,authority=authority)

    def failed(self):
        owned = list(self.outputs.iterdir())
        assert len(owned) == 1
        record = json.loads((owned[0] / 'failed.json').read_text())
        assert record['status'] == 'failed'
        return owned[0], record


@pytest.fixture
def case(tmp_path, monkeypatch):
    value = Case(tmp_path, monkeypatch)
    try:
        yield value
    finally:
        value.torch.set_num_threads(value.original_torch_threads)


def test_saved_shared_logits_and_all_predictions_precede_reference_bodies(case):
    result = case.run()
    assert identity(result['path']) == result
    record = json.loads(Path(result['path']).read_text())
    assert record['status'] == 'complete_development_comparison'
    assert record['confident_automatic_profiles'] == 0
    assert case.forward_count == 2 and case.typed_count == 1
    assert len(case.annotation_reads) == 2 and len(case.inputs) == 4
    assert len([r for r in case.saved if r['path'].endswith('-logits.json')]) == 2
    for index in range(2):
        first, second = case.inputs[index * 2:index * 2 + 2]
        assert first[:2] == (index, 'minimal') and second[:2] == (index, 'dbn')
        assert first[2] is not second[2] and first[3] is not second[3]
        assert first[4:] == second[4:]
        saved = json.loads(Path(record['cases'][index]['original_logits_reference']['path']).read_text())
        assert second[4] == saved['beat_logits'] and second[5] == saved['downbeat_logits']
        for name in ('minimal', 'dbn'):
            item = record['cases'][index]['decoders'][name]
            prediction = json.loads(Path(item['prediction_reference']['path']).read_text())
            assert prediction['original_logits_reference'] == record['cases'][index]['original_logits_reference']
            assert item['scores']['template_windows_passing'] == 1
            assert item['scores']['natural_phrase_no_intro_and_voice_absence'] == 'not_measured'
    first_reference = next(i for i, item in enumerate(case.trace)
                           if isinstance(item, tuple) and item[0] == 'annotation_body')
    assert sum(isinstance(item, tuple) and item[0] == 'decoder'
               for item in case.trace[:first_reference]) == 4


def test_source_mutation_after_forward_rejects_before_decoding_or_gold(case):
    def mutate(index):
        assert index == 0
        Path(case.sources[0]['path']).write_bytes(b'changed original source')
    case.forward_hook = mutate
    with pytest.raises(ValueError, match='authority|rebased'):
        case.run()
    assert case.forward_count == 1 and not case.inputs and not case.annotation_reads
    owned, record = case.failed()
    assert record['error']['type'] == 'ValueError' and not (owned / 'results.json').exists()


def test_saved_logits_mutation_rejects_second_decoder_before_reference(case):
    def mutate(index, name, beat, down):
        assert (index, name) == (0, 'minimal')
        row = next(r for r in case.saved if r['path'].endswith('0-logits.json'))
        changed = json.loads(Path(row['path']).read_text())
        changed['beat_logits'][0] = .123
        Path(row['path']).write_bytes(encoded(changed))
    case.decode_hook = mutate
    with pytest.raises(ValueError, match='authority|rebased'):
        case.run()
    assert case.forward_count == 1 and len(case.inputs) == 1 and not case.annotation_reads
    owned, _ = case.failed()
    assert (owned / '0-minimal.json').is_file() and not (owned / '0-dbn.json').exists()
    assert not (owned / 'results.json').exists()


def test_wrong_selected_checkpoint_rejects_before_forward(case):
    # Same required basename and valid real bytes: only original admitted identity differs.
    wrong = case.base / 'other-model/small0.ckpt'
    row = put(wrong, b'different TEST checkpoint')
    case.checkpoint = wrong
    case.selected_manifest['sha256'] = row['sha256']
    with pytest.raises(ValueError, match='selected model is not admitted'):
        case.run()
    # The successor binds the shared pre-import runtime before the typed/model
    # boundary; a third checkpoint field now fails even earlier.
    assert case.typed_count == 0 and case.forward_count == 0 and not case.annotation_reads
    assert not list(case.outputs.iterdir())


def test_original_allowance_expired_before_typed_or_learned_boundary(case):
    case.now = 700.0
    with pytest.raises(ValueError, match='unchanged supervisor allowance'):
        case.run()
    assert case.typed_count == 0 and case.forward_count == 0 and not case.annotation_reads
    assert not list(case.outputs.iterdir())


def test_final_clock_callback_source_mutation_cannot_publish_complete(case):
    def mutate():
        assert case.forward_count == 2 and len(case.annotation_reads) == 2
        case.source.write_bytes(b'# changed retained original\n')
    case.final_clock_hook = mutate
    with pytest.raises(ValueError, match='authority|rebased'):
        case.run()
    owned, _ = case.failed()
    assert 'final_clock' in case.trace and not (owned / 'results.json').exists()


@pytest.mark.parametrize('replacement', [False, True], ids=['owned-bytes-retracted', 'replaced-leaf-preserved'])
def test_terminal_publication_keeps_original_ownership(case, replacement):
    observed = {}
    def mutate(path, row):
        observed['complete'] = json.loads(path.read_text())
        observed['identity'] = identity(path)
        observed['owner'] = (path.stat().st_dev, path.stat().st_ino)
        assert observed['complete']['status'] == 'complete_development_comparison'
        assert observed['identity'] == row
        if replacement:
            fresh = path.with_name('replacement.json')
            put(fresh, {'owner': 'independent replacement'})
            os.replace(fresh, path)
        else:
            # Preserve the original inode; genuine final proof must detect bytes,
            # then the real owned-output retract function removes that leaf.
            with path.open('r+b') as stream:
                stream.seek(0)
                stream.write(b'!')
    case.publication_hook = mutate
    with pytest.raises(ValueError, match='authority|rebased|descriptor'):
        case.run()
    owned, record = case.failed()
    assert case.forward_count == 2 and len(case.annotation_reads) == 2
    assert observed['complete']['confident_automatic_profiles'] == 0
    assert record['error']['type'] == 'ValueError'
    path = owned / 'results.json'
    if replacement:
        assert json.loads(path.read_text()) == {'owner': 'independent replacement'}
        assert (path.stat().st_dev, path.stat().st_ino) != observed['owner']
    else:
        assert not path.exists()


def test_build_receipt_wrong_abi_rejected_after_valid_control(tmp_path):
    """Genuine admission predicate on TEST records; no compiled ABI is claimed."""
    pinned(COMPARISON / 'run_final0.py', BOOTSTRAP_PIN)
    bootstrap = load(COMPARISON / 'run_final0.py', '_test_dbn_bootstrap')
    root = (tmp_path / 'build-contract').resolve()
    requirements = root / 'ADMISSION-REQUIREMENTS.json'
    put(requirements, pinned(COMPARISON / 'ADMISSION-REQUIREMENTS.json', REQUIREMENTS_PIN))
    bootstrap.HERE = root
    admitted = {str(requirements): identity(requirements)}
    def leaf(name, value):
        row = put(root / name, value)
        admitted[row['path']] = row
        return row
    version = '0.17.dev0+djai.dbncode1'
    native_rows = {key: leaf(key + '.bytes', ('TEST ' + key).encode()) for key in
        ('compiled_hmm', 'madmom_initializer', 'official_dbn_source', 'installed_beat_this_postprocessor')}
    abi = {'schema': 'actual-code-only-dbn-abi-construction-v1',
        'status': 'actual_import_and_fixed_constructors_completed', 'version': version,
        'hypotheses': [3, 4], 'fps': 50,
        'parameters': {'min_bpm': 55, 'max_bpm': 215, 'num_tempi': 60,
            'transition_lambda': 100, 'observation_lambda': 16, 'threshold': .05,
            'correct': True, 'num_threads': 1},
        'no_audio_gold_model_or_decoder_inference': True, **native_rows}
    abi_ref = leaf('controlled-abi.json', abi)
    wheel = leaf('test-code-only.whl', b'TEST inspected wheel identity, not installable')
    wheel_ref = leaf('controlled-wheel-inspection.json', {
        'schema': 'built-code-only-wheel-inspection-v1', 'status': 'inspected_not_installed',
        'version': version, 'original_notice_retained': True,
        'models_and_test_data_absent': True, 'wheel': wheel})
    patches = [
        {'path': 'madmom/__init__.py',
         'old_statement': 'from . import audio, evaluation, features, io, ml, models, processors, utils',
         'new_statement': 'from . import audio, evaluation, features, io, ml, processors, utils'},
        {'path': 'setup.py', 'old_statement': "version = '0.17.dev0'",
         'new_statement': "version = '0.17.dev0+djai.dbncode1'"}]
    provenance = leaf('controlled-provenance.json', {
        'schema': 'fixed-madmom-code-only-tree-v1', 'publisher_revision': bootstrap.namespace['MADMOM_REVISION'],
        'package_version': version, 'archive_reference': {'bytes': 2469298,
            'sha256': '9ed8d684642891cb51b78231ee6226143f5d45aee5dcfc3ba7cfeb7c97ab8900'},
        'trained_model_material_copied': False, 'test_data_copied': False, 'packaging_patches': patches})
    streams = leaf('controlled-empty-stream.txt', b'')
    names = ['source_prepare', 'independent_written_tree', 'fixed_build_tools',
             'code_only_wheel', 'built_wheel_inspection', 'install_inspected_wheel',
             'mandatory_actual_abi_dbn']
    stages = [{'name': name, 'returncode': 0, 'stdout': streams, 'stderr': streams} for name in names]
    stages[-1]['stdout'] = abi_ref
    action = {'schema': 'offline-root-code-only-dependency-action-v1',
        'status': 'dependency_action_completed_fresh_runtime_admission_required',
        'no_new_deadline': True, 'stages': stages}
    action_ref = leaf('controlled-action.json', action)
    original = json.loads(requirements.read_text())['original_forty_versions']
    runtime = {'build_provenance_reference': provenance, 'build_action_reference': action_ref,
        'wheel_inspection_reference': wheel_ref, 'compiled_import_receipt': abi_ref,
        'import_roots': {'madmom': native_rows['madmom_initializer']['path']},
        'original_forty_versions': original,
        'distribution_closure': {name: {'version': v} for name, v in original.items()}}
    runtime['distribution_closure'].update(madmom={'version': version}, mido={'version': 'TEST'})
    retained = {}
    bootstrap.verify_build_records(runtime, admitted, retained)
    bootstrap.measure.proof(retained)
    assert abi_ref['path'] in retained and action_ref['path'] in retained
    # A distinct TEST epoch changes only constructor fps plus the necessary
    # honest file/action reference hashes. It cannot pass by a stale-byte error.
    abi['fps'] = 100
    wrong_abi = leaf('wrong-abi.json', abi)
    wrong_action = deepcopy(action)
    wrong_action['stages'][-1]['stdout'] = wrong_abi
    wrong_action_ref = leaf('wrong-action.json', wrong_action)
    wrong = dict(runtime, compiled_import_receipt=wrong_abi, build_action_reference=wrong_action_ref)
    with pytest.raises(ValueError, match='Mandatory actual ABI and unchanged DBN constructor receipt'):
        bootstrap.verify_build_records(wrong, admitted, {})


def test_noncritical_runtime_mutation_cannot_cross_full_pregold_barrier(case):
    def mutate(index,name,beat,down):
        if (index,name)==(1,'dbn'):
            case.noncritical.write_bytes(b'changed original runtime leaf')
    case.decode_hook=mutate
    with pytest.raises(ValueError,match='authority|rebased'):
        case.run()
    assert case.forward_count==2 and len(case.inputs)==4 and not case.annotation_reads
    owned,_=case.failed()
    assert not (owned/'results.json').exists()


def test_late_noncritical_runtime_mutation_cannot_publish_complete(case):
    def mutate():
        assert case.forward_count==2 and len(case.annotation_reads)==2
        case.noncritical.write_bytes(b'late changed original runtime leaf')
    case.final_clock_hook=mutate
    with pytest.raises(ValueError,match='authority|rebased'):
        case.run()
    owned,_=case.failed()
    assert not (owned/'results.json').exists()


def test_original_ledger_cannot_accept_rebased_runtime_rows(case):
    def mutate(index):
        assert index==0
        path=case.noncritical
        path.write_bytes(b'changed and coherently rehashed leaf')
        stamp=case.helper['physical'](path)
        case.authority._retained[str(path)]=(identity(path),stamp)
    case.forward_hook=mutate
    with pytest.raises(ValueError,match='silently rebased'):
        case.run()
    assert case.forward_count==1 and not case.inputs and not case.annotation_reads
    owned,_=case.failed()
    assert not (owned/'results.json').exists()


def test_publication_callback_cannot_rebase_original_context_buffer(case):
    def mutate(path,row):
        assert json.loads(path.read_text())['status']=='complete_development_comparison'
        case.context._launch[2]['execution']['deadline_monotonic']+=1
    case.publication_hook=mutate
    with pytest.raises(ValueError,match='context buffers changed after publication'):
        case.run()
    owned,record=case.failed()
    assert case.forward_count==2 and len(case.annotation_reads)==2
    assert record['error']['type']=='ValueError'
    assert not (owned/'results.json').exists()
