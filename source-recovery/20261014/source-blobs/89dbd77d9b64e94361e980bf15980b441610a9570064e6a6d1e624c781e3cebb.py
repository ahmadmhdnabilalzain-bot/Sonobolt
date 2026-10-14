"""Pure admission/orchestration boundaries; no models, audio or subprocesses."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


@pytest.fixture
def module(monkeypatch):
    spec = importlib.util.spec_from_file_location('staged_automatic_analysis', Path(__file__).resolve().parents[1]/'src'/'djai'/'automatic_analysis.py')
    value = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, value)
    spec.loader.exec_module(value)
    return value


class Clock:
    def __init__(self): self.now = 0.
    def __call__(self): return self.now


class Adapters:
    def __init__(self, module, clock):
        self.module, self.clock = module, clock
        self.calls, self.lookups = [], {}
        self.unavailable, self.failures = set(), set()
        self.available_mib, self.rss_mib = 4096., 64.
        self.baseline_calls, self.baseline_seconds = 0, 1.
        self.artifact_error, self.changed_model = None, None
        self.mutate_source = False

    def baseline(self, path, cache_root):
        self.baseline_calls += 1
        self.clock.now += self.baseline_seconds
        return {'source': {'sha256': self.module.file_digest(path), 'duration_seconds': 5.},
                'analysis': {'rhythm': {'status': 'estimated', 'beats_seconds': [1., 2., 3.]}},
                'processing': {'implementation_fingerprint': 'base-code'}, 'warnings': [], 'capabilities': []}

    def resources(self):
        return {'available_mib': self.available_mib, 'process_tree_mib': self.rss_mib}

    def discover(self, branch):
        self.lookups[branch.name] = self.lookups.get(branch.name, 0)+1
        if branch.name in self.unavailable: return None
        identity = 'changed' if branch.name == self.changed_model and self.lookups[branch.name] > 1 else branch.name
        model = {'identity': identity}
        if branch.name == 'rhythm_model':
            # Explicit synthetic eighth-branch metadata; no installed model or
            # runtime integrity coverage is claimed by this scheduler fixture.
            model.update(sha256='1'*64, code_version='controlled-runtime')
        return {'selection': branch.name, 'model': model}

    def execute(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
        self.calls.append((branch.name, timeout, memory_mib, deepcopy(dependencies)))
        self.clock.now += .5
        if branch.name in self.failures: raise ValueError('Controlled branch failure')
        artifact = {'status': 'complete', 'source_sha256': self.module.file_digest(path),
                    'duration_seconds': 5., 'source_duration_seconds': 5.,
                    'model': deepcopy(selected['model']), 'capability_status': 'estimated',
                    'resources': {'elapsed_seconds': .5, 'peak_process_tree_rss_mib': 32.}}
        if branch.name == 'sound_candidates': artifact['analysis'] = {'model': deepcopy(selected['model'])}
        if branch.name == 'rhythm_model':
            artifact.update(rhythm={'status': 'estimated', 'bpm': 120.,
                'beats_seconds': [0., .5, 1., 1.5], 'downbeats_seconds': [0.],
                'checkpoint_sha256': selected['model']['sha256'],
                'method': 'controlled rhythm observation', 'score_kind': 'uncalibrated_model'},
                configuration={'cpu_threads': 2, 'max_source_seconds': 1200,
                               'runtime_version': selected['model']['code_version']},
                runtime_and_model_assets=[], dual_logits_available=False,
                musical_quality_verified=False)
        result_path = folder/(branch.name+'.json')
        if branch.name == 'sound_candidates':
            if self.artifact_error == 'source': artifact['source_sha256'] = '0'*64
            if self.artifact_error == 'timeline': artifact['duration_seconds'] = 6.
            if self.artifact_error == 'model': artifact['analysis']['model'] = {'identity': 'wrong'}
            if self.artifact_error == 'outside': result_path = folder.parent/'outside-artifact.json'
        artifact['result_path'] = str(result_path)
        self.module.write_json(result_path, artifact)
        if branch.name == 'sound_candidates' and self.artifact_error == 'persisted':
            self.module.write_json(result_path, {'changed': True})
        if self.mutate_source: path.write_bytes(b'source changed during worker')
        return artifact

    def attach(self, report, branch, artifact):
        result = deepcopy(report)
        result['analysis'][branch.argument] = deepcopy(artifact)
        return result

    def validate(self, report):
        assert isinstance(report['source']['sha256'], str)
        assert report['source']['duration_seconds'] == 5.


@pytest.fixture
def setup(module, tmp_path):
    clock = Clock()
    budget = module.SharedJobBudget(deadline_monotonic=600., supervisor_guard=lambda: None, clock=clock)
    adapters = Adapters(module, clock)
    source = tmp_path/'Ø£ØºÙ†ÙŠØ©.dat'
    source.write_bytes(b'stable local source')
    return clock, budget, adapters, source


def run(module, setup, tmp_path, remaining_tracks=0):
    clock, budget, adapters, source = setup
    return module.analyze_automatic(source, output_root=tmp_path/'out', budget=budget,
                                    remaining_tracks=remaining_tracks, adapters=adapters)


def test_all_installed_branches_serially_reuse_dependencies_and_remain_partial(module, setup, tmp_path):
    report = run(module, setup, tmp_path)
    calls = setup[2].calls
    assert [row[0] for row in calls] == [b.name for b in module.BRANCHES]
    assert all(1 <= row[1] <= 600 and row[2] == 3072 for row in calls)
    assert calls[2][3]['sound_candidates']['result_path']
    assert calls[4][3]['stems']['result_path']
    assert report['analysis']['rhythm']['beats_seconds'] == [1., 2., 3.]
    assert report['processing']['status'] == 'partial'
    assert report['processing']['full_music_understanding'] is False
    assert all(r['coverage_status'] == 'unvalidated' for r in report['processing']['automatic_branches'])
    manifest = json.loads(Path(report['processing']['automatic_manifest_path']).read_text(encoding='utf-8'))
    assert manifest['status'] == 'partial' and not manifest['network_used']
    assert manifest['map_semantic_sha256'] == module.digest(report)


def test_missing_sound_model_skips_lyrics_without_download_or_losing_baseline(module, setup, tmp_path):
    setup[2].unavailable.add('sound_candidates')
    report = run(module, setup, tmp_path)
    states = {r['name']: r['status'] for r in report['processing']['automatic_branches']}
    assert states['sound_candidates'] == 'unavailable'
    assert states['lyrics'] == 'dependency_unavailable'
    assert 'lyrics' not in setup[2].lookups
    assert 'lyrics' not in [r[0] for r in setup[2].calls]
    assert report['analysis']['rhythm']['status'] == 'estimated'


def test_failed_stems_prevent_hidden_duplicate_separation_for_sections(module, setup, tmp_path):
    setup[2].failures.add('stems')
    report = run(module, setup, tmp_path)
    states = {r['name']: r['status'] for r in report['processing']['automatic_branches']}
    assert states['stems'] == 'failed' and states['sections'] == 'dependency_unavailable'
    assert 'sections' not in [r[0] for r in setup[2].calls]
    assert 'pitch_tracking' in report['analysis']


@pytest.mark.parametrize('error', ['source', 'timeline', 'model', 'outside', 'persisted'])
def test_bad_source_bound_artifact_is_not_attached(module, setup, tmp_path, error):
    setup[2].artifact_error = error
    report = run(module, setup, tmp_path)
    assert 'sound_evidence' not in report['analysis']
    sound = next(r for r in report['processing']['automatic_branches'] if r['name'] == 'sound_candidates')
    assert sound['status'] == 'failed'


def test_changed_model_is_not_attached(module, setup, tmp_path):
    setup[2].changed_model = 'sound_candidates'
    report = run(module, setup, tmp_path)
    assert 'sound_evidence' not in report['analysis']


def test_original_mutation_aborts_with_durable_failed_record(module, setup, tmp_path):
    setup[2].mutate_source = True
    with pytest.raises(module.SourceChanged, match='source changed'):
        run(module, setup, tmp_path)
    manifest = json.loads(next((tmp_path/'out').glob('automatic-map-*/result.json')).read_text(encoding='utf-8'))
    assert manifest['status'] == 'failed'
    assert 'map_path' not in manifest


def test_low_optional_headroom_is_explicit_and_never_becomes_instrumental(module, setup, tmp_path):
    setup[2].available_mib = 512.
    report = run(module, setup, tmp_path)
    states = {r['name']: r['status'] for r in report['processing']['automatic_branches']}
    assert states['sound_candidates'] == 'deferred_memory'
    assert states['stems'] == 'deferred_memory'
    assert 'instrumental_only' not in json.dumps(report)


@pytest.mark.parametrize('available,rss', [(255., 64.), (4096., 3073.)])
def test_job_resource_violation_prevents_baseline(module, setup, tmp_path, available, rss):
    setup[2].available_mib, setup[2].rss_mib = available, rss
    with pytest.raises(module.BudgetExceeded): run(module, setup, tmp_path)
    assert setup[2].baseline_calls == 0


def test_shared_fairness_reserves_later_tracks_and_rendering(module, setup):
    clock, budget, adapters, source = setup
    assert budget.optional_deadline(19) == pytest.approx(16.)
    assert budget.optional_deadline(0) == pytest.approx(510.)
    clock.now = 100.
    assert budget.optional_deadline(19) == pytest.approx(111.)


def test_baseline_cannot_consume_render_reserve_then_claim_deliverable_map(module, setup, tmp_path):
    setup[2].baseline_seconds = 511.
    with pytest.raises(module.BudgetExceeded, match='reserved'):
        run(module, setup, tmp_path)
    assert not setup[2].calls


def test_invalid_remaining_tracks_fails_before_expensive_work(module, setup, tmp_path):
    with pytest.raises(ValueError, match='remaining_tracks'):
        run(module, setup, tmp_path, remaining_tracks=True)
    assert setup[2].baseline_calls == 0


def test_outer_supervisor_stop_is_not_converted_to_optional_success(module, setup, tmp_path):
    def stopped(): raise KeyboardInterrupt('enclosing job cancelled')
    setup[1].supervisor_guard = stopped
    with pytest.raises(KeyboardInterrupt): run(module, setup, tmp_path)
    assert setup[2].baseline_calls == 0


def test_local_adapter_registry_calls_only_installed_functions(module, monkeypatch):
    calls = []
    class Registry:
        def __getattr__(self, name):
            assert name.startswith('installed_')
            def installed():
                calls.append(name)
                return {'sha256': '1'*64, 'code_version': 'controlled-runtime'}
            return installed
    monkeypatch.setattr(module.importlib, 'import_module', lambda name: Registry())
    monkeypatch.setattr(module.importlib.metadata, 'version', lambda name: 'controlled-runtime')
    adapters = module.LocalAdapters()
    monkeypatch.setattr(adapters, '_local_assets', lambda module_name, manifest: [])
    for branch in module.BRANCHES: assert adapters.discover(branch)
    assert calls and all(name.startswith('installed_') for name in calls)


def test_existing_base_lyric_default_is_not_promoted_by_larger_name(module, monkeypatch):
    calls = []
    def registry(name, function):
        calls.append((name, function))
        return {'sha256': '1'*64}
    adapters = module.LocalAdapters()
    monkeypatch.setattr(adapters, '_registry', registry)
    monkeypatch.setattr(adapters, '_local_assets', lambda module_name, manifest: [])
    branch = next(b for b in module.BRANCHES if b.name == 'lyrics')
    assert adapters.discover(branch)['selection'] == 'base'
    assert len(calls) == 1


def test_one_shot_supervisor_stop_is_fatal_even_if_condition_later_clears(module, setup, tmp_path):
    count = [0]
    def supervisor():
        count[0] += 1
        if count[0] == 8:
            raise ValueError('Observed enclosing job stop')
    setup[1].supervisor_guard = supervisor
    with pytest.raises(module.BudgetExceeded, match='supervisor'):
        run(module, setup, tmp_path)
    assert setup[2].calls == []


def test_unavailable_resource_observation_after_registry_is_fatal(module, setup, tmp_path):
    original_discover, original_resources = setup[2].discover, setup[2].resources
    pending = [False]
    def discover(branch):
        selected = original_discover(branch)
        if branch.name == 'dedicated_voice': pending[0] = True
        return selected
    def resources():
        if pending[0]:
            pending[0] = False
            raise RuntimeError('Resource observation denied once')
        return original_resources()
    setup[2].discover, setup[2].resources = discover, resources
    with pytest.raises(module.BudgetExceeded, match='resource observations'):
        run(module, setup, tmp_path)
    assert setup[2].calls == []


def test_changed_then_restored_source_cannot_turn_observed_mutation_into_success(module, setup, tmp_path):
    source = setup[3]
    original_bytes = source.read_bytes()
    setup[2].mutate_source = True
    original_resources = setup[2].resources
    def restore_if_continued():
        if setup[2].calls:
            source.write_bytes(original_bytes)
            setup[2].mutate_source = False
        return original_resources()
    setup[2].resources = restore_if_continued
    with pytest.raises(module.SourceChanged):
        run(module, setup, tmp_path)
    assert len(setup[2].calls) == 1


def test_admission_headroom_is_rechecked_after_checkpoint_verification(module, setup, tmp_path):
    original_discover = setup[2].discover
    def consume_headroom(branch):
        selected = original_discover(branch)
        if branch.name == 'stems': setup[2].available_mib = 1024.
        return selected
    setup[2].discover = consume_headroom
    report = run(module, setup, tmp_path)
    assert 'stems' not in [row[0] for row in setup[2].calls]
    row = next(r for r in report['processing']['automatic_branches'] if r['name'] == 'stems')
    assert row['status'] == 'deferred_memory'


def test_later_attachment_cannot_mutate_earlier_completed_artifact(module, setup, tmp_path):
    original_attach = setup[2].attach
    def mutate_previous(report, branch, artifact):
        attached = original_attach(report, branch, artifact)
        if branch.name == 'notes':
            previous = Path(attached['analysis']['dedicated_voice_activity']['result_path'])
            previous.write_text('{"changed":true}', encoding='utf-8')
        return attached
    setup[2].attach = mutate_previous
    with pytest.raises(module.ProvenanceChanged):
        run(module, setup, tmp_path)
    manifest = json.loads(next((tmp_path/'out').glob('automatic-map-*/result.json')).read_text(encoding='utf-8'))
    assert manifest['status'] == 'failed'


def test_orchestrator_identity_is_rechecked_before_map_publication(module, setup, tmp_path, monkeypatch):
    original_hash, original_attach = module.file_digest, setup[2].attach
    changed = [False]
    def hash_value(path):
        if changed[0] and Path(path).resolve() == Path(module.__file__).resolve(): return '0'*64
        return original_hash(path)
    def attach(report, branch, artifact):
        result = original_attach(report, branch, artifact)
        if branch.name == 'notes': changed[0] = True
        return result
    monkeypatch.setattr(module, 'file_digest', hash_value)
    setup[2].attach = attach
    with pytest.raises(module.ProvenanceChanged): run(module, setup, tmp_path)


@pytest.mark.parametrize('changed', ['map', 'source', 'orchestrator', 'manifest'])
def test_final_manifest_write_cannot_publish_mutated_identity(module, setup, tmp_path, monkeypatch, changed):
    original_write, original_hash = module.write_json, module.file_digest
    source, changed_code = setup[3], [False]
    def write(path, value):
        original_write(path, value)
        if Path(path).name == 'result.json' and value.get('status') == 'partial':
            if changed == 'map': Path(value['map_path']).write_text('{"changed":true}', encoding='utf-8')
            elif changed == 'source': source.write_bytes(b'late changed source')
            elif changed == 'orchestrator': changed_code[0] = True
            else: Path(path).write_text('{"status":"complete"}', encoding='utf-8')
    def hash_value(path):
        if changed_code[0] and Path(path).resolve() == Path(module.__file__).resolve(): return '0'*64
        return original_hash(path)
    monkeypatch.setattr(module, 'write_json', write)
    monkeypatch.setattr(module, 'file_digest', hash_value)
    with pytest.raises(module.FatalAnalysisError): run(module, setup, tmp_path)
    manifest = json.loads(next((tmp_path/'out').glob('automatic-map-*/result.json')).read_text(encoding='utf-8'))
    assert manifest['status'] == 'failed'


def test_last_registry_callback_cannot_mutate_orchestrator_then_publish_map(module, setup, tmp_path, monkeypatch):
    original_hash, original_discover = module.file_digest, setup[2].discover
    changed = [False]
    def hash_value(path):
        if changed[0] and Path(path).resolve() == Path(module.__file__).resolve(): return '0'*64
        return original_hash(path)
    def discover(branch):
        selected = original_discover(branch)
        # The third lookup is final rediscovery after execute/model verification.
        if branch.name == 'notes' and setup[2].lookups[branch.name] >= 3:
            changed[0] = True
        return selected
    monkeypatch.setattr(module, 'file_digest', hash_value)
    setup[2].discover = discover
    with pytest.raises(module.ProvenanceChanged): run(module, setup, tmp_path)


def test_local_selection_records_fixed_verified_asset_files(module, tmp_path, monkeypatch):
    root = tmp_path/'model'
    root.mkdir()
    asset = root/'checkpoint.pth'
    asset.write_bytes(b'verified checkpoint')
    manifest = {'assets': {'checkpoint.pth': {'sha256': module.file_digest(asset)}}}
    module.write_json(root/'manifest.json', manifest)
    registry = SimpleNamespace(MODEL_ROOT=root, ASSETS={'checkpoint.pth': 'unused URL'})
    monkeypatch.setattr(module.importlib, 'import_module', lambda name: registry)
    items = module.LocalAdapters._local_assets('djai.tag_model', manifest)
    assert {Path(item['path']).name for item in items} == {'checkpoint.pth', 'manifest.json'}
    assert all(item['sha256'] == module.file_digest(item['path']) for item in items)
    asset.write_bytes(b'changed checkpoint')
    with pytest.raises(ValueError, match='asset identity'):
        module.LocalAdapters._local_assets('djai.tag_model', manifest)


def test_last_registry_callback_cannot_mutate_earlier_selected_model_asset(module, setup, tmp_path):
    asset = tmp_path/'selected-model.dat'
    asset.write_bytes(b'verified local checkpoint')
    identity = {'path': str(asset), 'bytes': asset.stat().st_size, 'sha256': module.file_digest(asset)}
    original_discover = setup[2].discover
    def discover(branch):
        selected = original_discover(branch)
        if branch.name == 'dedicated_voice': selected['local_assets'] = [deepcopy(identity)]
        if branch.name == 'notes' and setup[2].lookups[branch.name] >= 3:
            asset.write_bytes(b'changed prior selected checkpoint')
        return selected
    setup[2].discover = discover
    with pytest.raises(module.ProvenanceChanged, match='model asset'):
        run(module, setup, tmp_path)


def test_shared_worker_fatal_type_is_not_swallowed_by_adapter(module, tmp_path, monkeypatch):
    class WorkerFatalError(RuntimeError): pass
    def stopped(*args): raise WorkerFatalError('Identity-checked worker stopped')
    adapter = module.LocalAdapters()
    monkeypatch.setattr(module.importlib, 'import_module', lambda name: SimpleNamespace(WorkerFatalError=WorkerFatalError))
    monkeypatch.setattr(adapter, '_execute_worker', stopped)
    with pytest.raises(module.FatalAnalysisError, match='WorkerFatalError'):
        adapter.execute(module.BRANCHES[0], tmp_path/'source', tmp_path, {}, {}, 10, 3072)


def test_adapter_refuses_launch_without_shared_worker_failure_schema(module, tmp_path, monkeypatch):
    calls = []
    adapter = module.LocalAdapters()
    monkeypatch.setattr(module.importlib, 'import_module', lambda name: SimpleNamespace())
    monkeypatch.setattr(adapter, '_execute_worker', lambda *args: calls.append(args))
    with pytest.raises(module.FatalAnalysisError, match='typed'):
        adapter.execute(module.BRANCHES[0], tmp_path/'source', tmp_path, {}, {}, 10, 3072)
    assert not calls


def test_final_map_identity_reads_cannot_consume_reserved_render_time(module, setup, tmp_path, monkeypatch):
    """Cross the reserve only inside the last callback-free authority pass."""
    original_write, original_digest = module.write_json, module.file_digest
    final_manifest_saved, final_read_reached = [False], [False]
    def write(path, value):
        original_write(path, value)
        if Path(path).name == 'result.json' and value.get('status') == 'partial':
            final_manifest_saved[0] = True
    def digest_file(path):
        identity = original_digest(path)
        if (final_manifest_saved[0] and not final_read_reached[0]
                and Path(path).name == 'analysis.json'):
            final_read_reached[0] = True
            setup[0].now = setup[1].deadline-setup[1].reserve_render+.1
        return identity
    monkeypatch.setattr(module, 'write_json', write)
    monkeypatch.setattr(module, 'file_digest', digest_file)
    source_bytes = setup[3].read_bytes()
    with pytest.raises(module.BudgetExceeded, match='reserved'):
        run(module, setup, tmp_path)
    assert final_read_reached[0], 'The final map hash, not an earlier callback, must consume time.'
    assert setup[3].read_bytes() == source_bytes
    manifest = json.loads(next((tmp_path/'out').glob('automatic-map-*/result.json')).read_text(encoding='utf-8'))
    assert manifest['status'] == 'failed'


@pytest.mark.parametrize('changed_authority', ['worker', 'journal'])
def test_linked_supervised_original_mutation_invalidates_unchanged_derived_artifact(
        module, setup, tmp_path, changed_authority):
    """Model/adapter boundaries are fake; all linked publications are real bytes."""
    original_execute, original_attach = setup[2].execute, setup[2].attach
    publications, changed = {}, [False]
    def execute(branch, path, folder, selected, dependencies, timeout, memory_mib):
        artifact = original_execute(branch, path, folder, selected, dependencies, timeout, memory_mib)
        if branch.name != 'lyrics':
            return artifact
        worker_path = Path(artifact['result_path'])
        artifact['supervision'] = {'cleanup_complete': True}
        module.write_json(worker_path, artifact)
        worker_sha = module.file_digest(worker_path)
        journal_path = worker_path.parent/'job-status.json'
        module.write_json(journal_path, {'status': 'complete', 'cleanup_complete': True,
            'source_sha256': artifact['source_sha256'], 'result_sha256': worker_sha})
        derived = deepcopy(artifact)
        derived_path = folder/'lyrics-pipeline.json'
        derived['result_path'] = str(derived_path)
        derived['supervised_worker_artifact'] = {
            'path': str(worker_path), 'sha256': worker_sha,
            'status_path': str(journal_path), 'status_sha256': module.file_digest(journal_path)}
        module.write_json(derived_path, derived)
        publications.update(worker=worker_path, journal=journal_path,
            derived=derived_path, derived_sha=module.file_digest(derived_path))
        return derived
    def attach(report, branch, artifact):
        attached = original_attach(report, branch, artifact)
        if branch.name == 'notes':
            publications[changed_authority].write_text('{"changed":true}', encoding='utf-8')
            changed[0] = True
        return attached
    setup[2].execute, setup[2].attach = execute, attach
    source_bytes = setup[3].read_bytes()
    with pytest.raises(module.ProvenanceChanged):
        run(module, setup, tmp_path)
    assert changed[0], 'A later attachment must alter the linked authority after successful lyrics.'
    assert module.file_digest(publications['derived']) == publications['derived_sha']
    assert setup[3].read_bytes() == source_bytes
    manifest = json.loads(next((tmp_path/'out').glob('automatic-map-*/result.json')).read_text(encoding='utf-8'))
    assert manifest['status'] == 'failed'
    assert 'map_path' not in manifest


def test_secondary_failed_journal_write_does_not_mask_primary_source_fatal(module, setup, tmp_path, monkeypatch):
    original_write = module.write_json
    failed_write_attempts = []
    def write(path, value):
        if Path(path).name == 'result.json' and value.get('status') == 'failed':
            failed_write_attempts.append(deepcopy(value['error']))
            raise OSError('Controlled failed-journal persistence denial')
        original_write(path, value)
    monkeypatch.setattr(module, 'write_json', write)
    setup[2].mutate_source = True
    with pytest.raises(module.SourceChanged, match='source changed'):
        run(module, setup, tmp_path)
    assert failed_write_attempts and failed_write_attempts[0]['type'] == 'SourceChanged'
    assert len(setup[2].calls) == 1
    manifest = json.loads(next((tmp_path/'out').glob('automatic-map-*/result.json')).read_text(encoding='utf-8'))
    assert manifest['status'] != 'partial'
    assert 'map_path' not in manifest
