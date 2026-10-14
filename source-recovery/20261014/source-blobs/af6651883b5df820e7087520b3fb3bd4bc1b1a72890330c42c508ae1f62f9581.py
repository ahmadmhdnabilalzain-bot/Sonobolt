"""Observation wiring and refusal controls; no model execution in these cases."""
from copy import deepcopy
import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from test_automatic_analysis import setup, run


@pytest.fixture
def module():
    # Use the actual package identity so shared typed fatal errors are identical
    # in the adapter and its worker validator; baseline setup remains controlled.
    return importlib.import_module('djai.automatic_analysis')


def rhythm_branch(module):
    branches = [branch for branch in module.BRANCHES if branch.name == 'rhythm_model']
    assert len(branches) == 1, 'The genuine automatic queue must include one learned-rhythm obligation.'
    return branches[0]


def test_learned_rhythm_adds_one_obligation_without_reordering_original_seven(module):
    branch = rhythm_branch(module)
    assert [row.name for row in module.BRANCHES] == [
        'dedicated_voice', 'sound_candidates', 'lyrics', 'stems', 'sections', 'pitch', 'notes', 'rhythm_model']
    assert branch.argument == 'rhythm_model' and branch.minimum_startup_seconds >= 10


def test_adapter_uses_full_source_worker_and_original_grant(module, monkeypatch, tmp_path):
    branch = rhythm_branch(module)
    jobs = importlib.import_module('djai.jobs')
    calls = []
    def worker(path, folder, **kwargs):
        calls.append((path, folder, kwargs))
        return {'controlled_transport': True}
    monkeypatch.setattr(jobs, 'run_worker', worker)
    selected = {'selection': 'rhythm_model', 'model': {'sha256': '1'*64}, 'local_assets': []}
    result = module.LocalAdapters().execute(branch, tmp_path/'whole-song.mp3', tmp_path/'out', selected, {}, 37., 3072)
    assert result == {'controlled_transport': True} and len(calls) == 1
    assert calls[0] == (tmp_path/'whole-song.mp3', tmp_path/'out', {
        'module': 'djai.rhythm_worker', 'result_name': 'rhythm-model.json',
        'parameters': {'selection': selected, 'cpu_threads': 2}, 'timeout_seconds': 37., 'memory_mib': 3072})


@pytest.mark.parametrize('condition', ['missing', 'memory', 'time'])
def test_unadmitted_rhythm_never_launches_and_preserves_baseline(module, setup, tmp_path, condition):
    rhythm_branch(module)
    clock, budget, adapters, source = setup
    if condition == 'missing':
        adapters.unavailable.add('rhythm_model')
        expected = 'unavailable'
    elif condition == 'memory':
        adapters.available_mib = 1024.
        expected = 'deferred_memory'
    else:
        budget.deadline = 100.
        adapters.unavailable.update(branch.name for branch in module.BRANCHES if branch.name != 'rhythm_model')
        expected = 'deferred_budget'
    report = run(module, setup, tmp_path)
    row = next(row for row in report['processing']['automatic_branches'] if row['name'] == 'rhythm_model')
    assert row['status'] == expected
    assert 'rhythm_model' not in [row[0] for row in adapters.calls]
    assert 'rhythm_model' not in report['analysis']
    assert report['analysis']['rhythm']['beats_seconds'] == [1., 2., 3.]
    assert report['processing']['full_music_understanding'] is False


def test_beat_registry_integrity_failure_is_fatal_before_any_worker(module, monkeypatch):
    branch = rhythm_branch(module)
    class BrokenRegistry:
        def installed_model(self):
            raise ValueError('Local beat model integrity check failed')
    monkeypatch.setattr(module.importlib, 'import_module', lambda name: BrokenRegistry())
    with pytest.raises(module.ProvenanceChanged, match='rhythm model'):
        module.LocalAdapters().discover(branch)


def artifact(module, source):
    return {'status': 'complete', 'source_sha256': source['sha256'],
        'source_duration_seconds': source['duration_seconds'], 'duration_seconds': source['duration_seconds'],
        'model': {'sha256': '1'*64}, 'configuration': {'cpu_threads': 2, 'max_source_seconds': 1200},
        'rhythm': {'status': 'estimated', 'bpm': 120., 'beats_seconds': [0., .5, 1., 1.5],
            'downbeats_seconds': [0.], 'checkpoint_sha256': '1'*64,
            'method': 'Beat This! small0', 'score_kind': 'uncalibrated_model'},
        'result_path': '/owned/rhythm-model.json', 'dual_logits_available': False}


def test_attached_model_observation_leaves_baseline_and_its_cycles_unchanged(module, tmp_path):
    branch = rhythm_branch(module)
    original = {'source': {'sha256': '2'*64, 'duration_seconds': 40.},
        'analysis': {'rhythm': {'status': 'estimated', 'beats_seconds': [1., 2., 3.]},
                     'pulse_cycles': {'baseline_only': True}, 'timing': {'baseline_only': True}},
        'evidence': [], 'capabilities': [], 'processing': {}, 'warnings': []}
    saved = deepcopy(original)
    value = artifact(module, original['source'])
    value['result_path'] = str(tmp_path/'rhythm-model.json')
    Path(value['result_path']).write_text(json.dumps(value), encoding='utf-8')
    result = module.LocalAdapters().attach(original, branch, value)
    assert original == saved
    assert {k:result['analysis'][k] for k in saved['analysis']} == saved['analysis']
    assert result['analysis']['rhythm_model']['checkpoint_sha256'] == '1'*64
    assert result['analysis']['rhythm_model']['dual_logits_available'] is False
    assert result['analysis']['rhythm_model']['musical_quality_verified'] is False
    assert result['evidence'][-1]['uncertainty_kind'] == 'uncalibrated_model'


@pytest.mark.parametrize('tamper', ['source', 'checkpoint', 'timeline', 'probability'])
def test_rhythm_attachment_refuses_wrong_identity_or_promoted_score(module, tamper):
    branch = rhythm_branch(module)
    source = {'sha256': '2'*64, 'duration_seconds': 40.}
    value = artifact(module, source)
    if tamper == 'source': value['source_sha256'] = '3'*64
    elif tamper == 'checkpoint': value['rhythm']['checkpoint_sha256'] = '4'*64
    elif tamper == 'timeline': value['rhythm']['beats_seconds'][-1] = 41.
    else: value['rhythm']['score_kind'] = 'calibrated_probability'
    report = {'source': source, 'analysis': {'rhythm': {}}, 'evidence': [], 'capabilities': []}
    before = deepcopy(report)
    with pytest.raises(module.ProvenanceChanged):
        module.LocalAdapters().attach(report, branch, value)
    assert report == before


def test_source_mutation_still_aborts_the_eight_branch_job(module, setup, tmp_path):
    rhythm_branch(module)
    setup[2].unavailable.update(branch.name for branch in module.BRANCHES if branch.name != 'rhythm_model')
    setup[2].mutate_source = True
    with pytest.raises(module.SourceChanged):
        run(module, setup, tmp_path)
    records = list((tmp_path/'out').glob('automatic-map-*/result.json'))
    assert len(records) == 1 and json.loads(records[0].read_bytes())['status'] == 'failed'


@pytest.mark.parametrize('replace_asset', [False, True])
def test_full_source_worker_uses_engine_two_threads_and_refuses_late_same_byte_replacement(
        module, monkeypatch, tmp_path, replace_asset):
    rhythm_branch(module)
    worker = importlib.import_module('djai.rhythm_worker')
    engine = importlib.import_module('djai.engine')
    source = tmp_path/'whole-song.mp3'; source.write_bytes(b'controlled full-source identity')
    asset = tmp_path/'small0.ckpt'; asset.write_bytes(b'controlled local checkpoint')
    selection = {'selection': 'rhythm_model', 'model': {'sha256': module.file_digest(asset), 'code_version': 'controlled'},
        'local_assets': [{'path': str(asset), 'bytes': asset.stat().st_size, 'sha256': module.file_digest(asset)}]}
    monkeypatch.setattr(worker, 'LocalAdapters', lambda: SimpleNamespace(discover=lambda branch: deepcopy(selection)))
    calls = []
    def analyze(path, **kwargs):
        calls.append((path, kwargs))
        if replace_asset:
            temporary = tmp_path/'replacement.ckpt'; temporary.write_bytes(asset.read_bytes()); temporary.replace(asset)
        rhythm = artifact(module, {'sha256': module.file_digest(source), 'duration_seconds': 40.})['rhythm']
        rhythm['checkpoint_sha256'] = selection['model']['sha256']
        return {'source': {'sha256': module.file_digest(source), 'duration_seconds': 40.},
            'analysis': {'rhythm': rhythm}, 'warnings': [],
            'processing': {'analysis_sample_rate_hz': 22050, 'implementation_fingerprint': 'controlled-engine'}}
    monkeypatch.setattr(engine, 'analyze', analyze)
    destination = tmp_path/'worker'; destination.mkdir()
    job = {'source': str(source), 'source_sha256': module.file_digest(source), 'destination': str(destination),
           'selection': selection, 'cpu_threads': 2}
    if replace_asset:
        with pytest.raises(worker.ProvenanceChanged, match='owner or content'):
            worker.work(job)
        assert not (destination/'rhythm-model.json').exists()
    else:
        result = worker.work(job)
        assert result['duration_seconds'] == 40. and result['dual_logits_available'] is False
        assert json.loads((destination/'rhythm-model.json').read_bytes()) == result
    assert calls == [(source, {'rhythm_method': 'beat-this', 'rhythm_threads': 2, 'use_cache': False,
                              'sound_tags': False, 'pitch': False, 'voice_activity': False})]
