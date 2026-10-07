"""Production evaluator import copy, retaining all30 original test assertions.

Keep real main, automatic orchestration, shared budget, files, source/model
identities and dependency closure. Tiny baseline/worker/fusion and machine
observations are the expensive external boundaries. Reference and scorer use
the already implemented helper with its existing trusted tiny-fixture spec.
"""
from copy import deepcopy
import argparse
import hashlib
import importlib.util
import inspect as stack_inspect
import io
import json
from pathlib import Path
import shutil
import struct
import sys
from types import SimpleNamespace
import wave

import pytest


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PRODUCTION = ROOT/'development/optional-adapter-evaluation'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


REFERENCE_FIXTURES = load('arabic_driver_reference_fixtures',
    ROOT/'development/arabic-diagnostic-candidate/test_arabic_contract.py')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def document(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def pcm(path, channels=1):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as stream:
        stream.setparams((channels, 2, 16000, 0, 'NONE', 'not compressed'))
        stream.writeframes(struct.pack('<'+'h'*(16*channels), *([4096]*(16*channels))))


@pytest.fixture
def harness(tmp_path, monkeypatch):
    import psutil
    from djai import automatic_analysis as bridge, fusion

    root, spec = REFERENCE_FIXTURES.fixture(tmp_path/'project')
    candidate = root/'development/arabic-driver-integration-candidate'
    candidate.mkdir(parents=True)
    for original, filename in (('evaluate.py', 'evaluate_candidate.py'), ('inventory.py', 'inventory.py')):
        shutil.copyfile(PRODUCTION/original, candidate/filename)
    helper_path = root/'development/arabic-diagnostic-candidate/arabic_candidate.py'
    helper_path.parent.mkdir(parents=True)
    shutil.copyfile(ROOT/'development/arabic-diagnostic-candidate/arabic_candidate.py', helper_path)
    text_path = root/'src/djai/text_evaluation.py'
    text_path.parent.mkdir(parents=True)
    shutil.copyfile(ROOT/'src/djai/text_evaluation.py', text_path)
    inventory = load('arabic_driver_fixture_inventory', candidate/'inventory.py')
    monkeypatch.setitem(sys.modules, 'inventory', inventory)
    driver = load('arabic_driver_connected_subject', candidate/'evaluate_candidate.py')
    reference = REFERENCE_FIXTURES.protocol((root, spec))
    state = SimpleNamespace(root=root, spec=spec, driver=driver, bridge=bridge,
        source=root/spec['source']['relative_path'], helper_path=helper_path,
        reference=reference, now=100., events=[], calls=[], budgets=[], worker_calls=[],
        artifacts={}, profile='notes-sound-lyrics', recording_profile='fleurs-ar-eg-0',
        lyric_state='transcribed_candidate', policy_damage=None, terminal_hook=None,
        after_analysis=None, after_score=None, hook_fired=False, after_analysis_done=False,
        folder=None, report=None, terminal_count=0)

    def prepare(project_root):
        state.events.append('prepare')
        return REFERENCE_FIXTURES.subject.prepare_reference(project_root, spec=spec)

    def verify(protocol):
        state.events.append('verify')
        return REFERENCE_FIXTURES.subject.verify_reference(protocol, spec=spec)

    def score(protocol, artifact):
        state.events.append('score')
        result = REFERENCE_FIXTURES.subject.score_lyrics(protocol, artifact)
        if state.after_score:
            state.hook_fired = True
            state.after_score()
        return result

    # Only fixture selection/loader is injected. All three contracts are real.
    seam = SimpleNamespace(prepare_reference=prepare, verify_reference=verify,
                           score_lyrics=score, FLEURS=spec, __file__=str(helper_path))
    monkeypatch.setattr(driver, 'load_arabic_reference', lambda: seam, raising=False)
    monkeypatch.setattr(driver.time, 'monotonic', lambda: state.now)
    monkeypatch.setattr(psutil, 'Process', lambda: SimpleNamespace(parents=lambda: [
        SimpleNamespace(cmdline=lambda: ['python', 'scripts/run_guarded_check.py', '--'])]))
    monkeypatch.setattr(psutil, 'virtual_memory', lambda: SimpleNamespace(available=8*1024**3))
    for name in ('HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'HF_HUB_DISABLE_TELEMETRY', 'DO_NOT_TRACK'):
        monkeypatch.setenv(name, '1')

    original_budget_init = bridge.SharedJobBudget.__init__

    def budget_init(self, **kwargs):
        kwargs['clock'] = lambda: state.now
        original_budget_init(self, **kwargs)
        state.budgets.append(self)

    monkeypatch.setattr(bridge.SharedJobBudget, '__init__', budget_init)
    assets = {}
    for name in ('sound_candidates', 'lyrics', 'notes'):
        path = root/'models'/name/'fixture.bin'
        path.parent.mkdir(parents=True)
        path.write_bytes(('invented model boundary '+name).encode())
        assets[name] = {'path': str(path.resolve()), 'bytes': path.stat().st_size, 'sha256': sha(path)}

    def asset_inventory(project_root, profile, *, hash_assets):
        assert project_root == root and hash_assets is True
        return {'profile': profile, 'assets': [
            {'branch': name, 'status': 'verified_bytes', 'files': [
                dict(assets[name], observed_sha256=sha(assets[name]['path']))]}
            for name in driver.PROFILES[profile]],
            'packages': {name:'fixture-version' for name in
                ('onnxruntime', 'soxr', 'torch', 'openai-whisper', 'tiktoken')}}

    monkeypatch.setattr(driver, 'inspect', asset_inventory)
    monkeypatch.setattr(driver, 'fixture', lambda path: pcm(path, channels=2))
    monkeypatch.setattr(fusion, 'attach_recurrence', deepcopy)

    class TinyAdapters:
        def baseline(self, path, cache_root):
            state.events.append('baseline')
            return {'source': {'sha256': bridge.file_digest(path), 'duration_seconds': 16/16000},
                    'analysis': {'rhythm': {'status':'unavailable', 'beats_seconds':[]}},
                    'processing': {'implementation_fingerprint':'invented-baseline'},
                    'warnings':[], 'capabilities':[]}

        def resources(self):
            return {'available_mib':8192., 'process_tree_mib':32.}

        def discover(self, branch):
            return {'selection':branch.name, 'model':{'identity':branch.name},
                    'local_assets':[deepcopy(assets[branch.name])]}

        def execute(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
            state.worker_calls.append(branch.name)
            assert 0 < timeout <= 600 and memory_mib == 3072
            artifact = {'status':'complete', 'source_sha256':bridge.file_digest(path),
                        'duration_seconds':16/16000, 'model':deepcopy(selected['model'])}
            if branch.name == 'sound_candidates':
                artifact['analysis'] = {'model':deepcopy(selected['model'])}
            if branch.name == 'lyrics':
                assert 'sound_candidates' in dependencies
                fixture_reference = deepcopy(reference)
                fixture_reference['source']['sha256'] = bridge.file_digest(path)
                artifact.update(REFERENCE_FIXTURES.artifact(fixture_reference, state=state.lyric_state))
                if state.policy_damage == 'language': artifact['configuration']['language'] = 'ar'
                if state.policy_damage == 'prompt': artifact['configuration']['initial_prompt'] = REFERENCE_FIXTURES.RAW
                if state.policy_damage == 'vocal-gate': artifact['configuration']['vocal_gate'] = 0
            artifact['result_path'] = str((folder/(branch.name+'.json')).resolve())
            bridge.write_json(Path(artifact['result_path']), artifact)
            state.artifacts[branch.name] = Path(artifact['result_path'])
            return artifact

        def attach(self, report, branch, artifact):
            attached = deepcopy(report)
            attached['analysis'][branch.argument] = deepcopy(artifact)
            return attached

        def validate(self, report):
            assert report['source']['duration_seconds'] == 16/16000
            assert len(report['source']['sha256']) == 64

    monkeypatch.setattr(bridge, 'LocalAdapters', TinyAdapters)
    original_analyze = bridge.analyze_automatic

    def analyze(path, **kwargs):
        state.events.append('analysis')
        state.calls.append((Path(path), kwargs))
        state.folder = Path(kwargs['output_root'])
        report = original_analyze(path, **kwargs)
        state.report = report
        state.after_analysis_done = True
        if state.after_analysis:
            state.hook_fired = True
            state.after_analysis()
        return report

    monkeypatch.setattr(bridge, 'analyze_automatic', analyze)
    original_save = driver.save

    def save(path, value):
        original_save(path, value)
        if path.name == 'results.json' and value.get('status') == 'complete_technical_execution_only':
            state.events.append('terminal-write')
            state.terminal_count += 1
            if state.terminal_hook:
                hook, state.terminal_hook = state.terminal_hook, None
                state.hook_fired = True
                hook(path)

    monkeypatch.setattr(driver, 'save', save)
    original_parse = argparse.ArgumentParser.parse_args

    def run(*, actual_parser=False):
        if actual_parser:
            monkeypatch.setattr(argparse.ArgumentParser, 'parse_args', original_parse)
            monkeypatch.setattr(sys, 'argv', [str(driver.__file__), '--run', '--profile',state.profile,
                                            '--recording-profile',state.recording_profile])
        else:
            # Main-route negatives cannot pass only because the new CLI choice
            # is absent. Its actual argparse behavior has a separate test.
            monkeypatch.setattr(argparse.ArgumentParser, 'parse_args', lambda *a, **k: SimpleNamespace(
                run=True, profile=state.profile, recording_profile=state.recording_profile))
        return driver.main()

    state.run = run
    state.result = lambda: document(state.folder/'results.json')
    state.assets = assets
    return state


def assert_complete(state):
    assert state.run() == 0
    result = state.result()
    assert result['status'] == 'complete_technical_execution_only'
    return result


def assert_failed(state):
    error = None
    try:
        state.run()
    except (ValueError, RuntimeError, OSError) as observed:
        error = observed
    assert error is not None, 'Changed or ineligible evidence was published as a completed diagnostic.'
    if state.folder:
        assert state.result()['status'] == 'failed', 'Terminal completion remained published after invalidation.'
    return error


@pytest.mark.parametrize('recording', ['synthetic', 'pjs100'])
def test_existing_profiles_retain_genuine_orchestration_and_dependency_closure(harness, recording):
    state = harness
    state.recording_profile = recording
    if recording == 'pjs100':
        source = state.root/state.driver.PJS100['relative_path']
        pcm(source)
        state.driver.PJS100.update(bytes=source.stat().st_size, sha256=sha(source), frames=16,
            sample_rate=16000, channels=1, sample_width_bytes=2, duration_seconds=16/16000)
    result = assert_complete(state)
    assert set(result['selected_branch_status'].values()) == {'complete'}
    assert state.worker_calls == ['sound_candidates', 'lyrics', 'notes']
    closure = document(state.folder/'dependency-closure.json')
    state.bridge.verify_dependency_closure(closure)
    assert {'automatic_manifest','automatic_map','branch_lyrics','model_asset_lyrics'} <= {
        row['role'] for row in closure['dependencies']}


def test_new_recording_choice_is_accepted_by_actual_cli_parser(harness):
    assert harness.run(actual_parser=True) == 0
    assert harness.calls[0][0] == harness.source


def test_full_original_arabic_route_scores_accepted_text_with_one_shared_budget(harness):
    state = harness
    result = assert_complete(state)
    assert len(state.calls) == len(state.budgets) == 1
    source, kwargs = state.calls[0]
    assert source == state.source, 'Arabic choice fell through to a generated synthetic source.'
    assert set(kwargs) == {'output_root','budget','remaining_tracks','adapters'}
    assert kwargs['budget'] is state.budgets[0] and kwargs['budget'].deadline == 700.
    assert kwargs['remaining_tracks'] == 0 and kwargs['budget'].memory_mib == 3072
    assert state.worker_calls == ['sound_candidates','lyrics','notes']
    diagnostic = result['arabic_read_speech_diagnostic']
    assert diagnostic['accepted_text'] == REFERENCE_FIXTURES.TEXT
    assert diagnostic['metrics']['normalized_characters']['cer'] == 0
    assert diagnostic['metrics']['raw_characters']['errors'] == 2
    assert diagnostic['scope']['development_reuse'] is True
    assert diagnostic['scope']['training_overlap'] == 'unknown'
    assert diagnostic['scope']['arabic_music_accuracy_measured'] is False
    assert diagnostic['scope']['word_timing_reference'] is False
    assert result['full_music_understanding'] is False and result['music_accuracy_measured'] is False
    assert {'dedicated_voice','stems','sections','pitch'} <= set(result['excluded_by_evaluation_scope'])


def test_reference_protocol_and_helper_are_frozen_before_inference_and_verified_after_publication(harness):
    state = harness
    assert_complete(state)
    protocol = document(state.folder/'protocol.json')
    assert protocol['recording'] == state.reference
    assert protocol['code'][str(state.helper_path)] == sha(state.helper_path)
    assert state.events.index('prepare') < state.events.index('analysis') < state.events.index('score')
    assert 'verify' in state.events[state.events.index('terminal-write')+1:]
    assert protocol['recording']['decoder'] == {
        'forced_language':None,'reference_prompt':None,'vocal_gate_override':False}


@pytest.mark.parametrize('state_name', ['not_attempted_low_vocal_evidence','unintelligible_or_uncertain'])
def test_connected_abstention_and_rejected_decoding_keep_empty_text_without_fabricated_scores(harness, state_name):
    harness.lyric_state = state_name
    result = assert_complete(harness)
    diagnostic = result['arabic_read_speech_diagnostic']
    assert diagnostic['status'] == 'not_scored_no_accepted_text'
    assert diagnostic['accepted_text'] == '' and diagnostic['metrics'] is None
    assert diagnostic['decoding_attempted'] is (state_name == 'unintelligible_or_uncertain')
    assert diagnostic['rejected_candidate_diagnostics']


def test_arabic_diagnostic_requires_existing_lyrics_profile_without_silent_scope_expansion(harness):
    harness.profile = 'notes'
    assert_failed(harness)
    assert not harness.calls and not harness.worker_calls


@pytest.mark.parametrize('role', ['source','manifest','metadata'])
def test_original_source_or_reference_damage_prevents_any_analysis(harness, role):
    (harness.root/harness.spec[role]['relative_path']).write_bytes(b'changed before preflight')
    assert_failed(harness)
    assert not harness.calls and not harness.worker_calls


@pytest.mark.parametrize('role', ['source','manifest','metadata'])
def test_original_authorities_are_rechecked_after_genuine_analysis_returns(harness, role):
    path = harness.root/harness.spec[role]['relative_path']
    harness.after_analysis = lambda: path.write_bytes(b'changed after real orchestration')
    assert_failed(harness)
    assert harness.hook_fired and len(harness.calls) == 1


@pytest.mark.parametrize('role', ['source','manifest','metadata'])
def test_scoring_observer_cannot_change_an_original_authority_unnoticed(harness, role):
    path = harness.root/harness.spec[role]['relative_path']
    harness.after_score = lambda: path.write_bytes(b'changed after genuine scoring')
    error = None
    try:
        harness.run()
    except (ValueError, RuntimeError, OSError) as observed:
        error = observed
    assert harness.hook_fired, 'Connected scoring observer was never reached.'
    assert error is not None and harness.result()['status'] == 'failed'


@pytest.mark.parametrize('damage', ['language','prompt','vocal-gate'])
def test_connected_scoring_refuses_changed_production_decoding_policy(harness, damage):
    harness.policy_damage = damage
    assert_failed(harness)
    assert harness.report is not None
    assert all(row['status'] == 'complete' for row in harness.report['processing']['automatic_branches']
               if row['name'] in harness.driver.PROFILES[harness.profile])


def test_lyrics_metrics_cannot_use_payload_different_from_the_retained_artifact(harness, monkeypatch):
    original_open = Path.open

    def substituted_open(path, mode='r', *args, **kwargs):
        cursor = stack_inspect.currentframe().f_back
        # Path.read_text/read_bytes frames belong to pathlib, while direct
        # driver/helper reads belong to the candidate. Core closure reads stay
        # unchanged and see the authentic original bytes on disk.
        while cursor and cursor.f_globals.get('__name__') == 'pathlib':
            cursor = cursor.f_back
        from_driver = cursor is not None and cursor.f_code.co_filename == harness.driver.__file__
        if (harness.after_analysis_done and from_driver and Path(path) == harness.artifacts.get('lyrics')
                and 'r' in mode and not harness.hook_fired):
            harness.hook_fired = True
            with original_open(path, 'rb') as stream:
                payload = json.loads(stream.read())
            payload['windows'][0]['segments'][0]['text'] = 'نص لم ينتجه العامل'
            raw = json.dumps(payload, ensure_ascii=False).encode('utf-8')
            return io.BytesIO(raw) if 'b' in mode else io.StringIO(raw.decode('utf-8'))
        return original_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', substituted_open)
    error = None
    try:
        harness.run()
    except (ValueError, RuntimeError, OSError) as observed:
        error = observed
    assert harness.hook_fired, 'The direct driver artifact read was never exercised.'
    assert error is not None and harness.result()['status'] == 'failed'


@pytest.mark.parametrize('role', ['source','manifest','metadata','lyrics','automatic-map',
                                  'protocol','dependency-closure','terminal-result'])
def test_terminal_writer_cannot_mutate_retained_authorities_and_publish_completion(harness, role):
    def mutate(result_path):
        if role in {'source','manifest','metadata'}:
            path = harness.root/harness.spec[role]['relative_path']
        elif role == 'lyrics':
            path = harness.artifacts['lyrics']
        elif role == 'automatic-map':
            path = Path(harness.report['processing']['automatic_manifest_path']).with_name('analysis.json')
        elif role == 'terminal-result':
            path = result_path
        else:
            path = harness.folder/(role+'.json')
        if role == 'source':
            path.write_bytes(b'changed at terminal publication')
        else:
            value = document(path)
            value['terminal_observer_mutation'] = True
            harness.bridge.write_json(path, value)

    harness.terminal_hook = mutate
    assert_failed(harness)
    assert harness.hook_fired and harness.terminal_count == 1


def test_terminal_publication_must_not_overrun_the_original_deadline(harness):
    harness.terminal_hook = lambda path: setattr(harness, 'now', 701.)
    assert_failed(harness)
    assert harness.hook_fired
    assert len(harness.budgets) == 1 and harness.budgets[0].deadline == 700.
