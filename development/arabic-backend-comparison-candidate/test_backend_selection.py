"""Frozen RED: actual default discovery/execution and genuine bridge closure.

Only checkpoint bytes/registry results, expensive baseline/classifier/ASR and
map fusion are tiny external fixtures. LocalAdapters.discover, _local_assets,
execute, _execute_worker (lyrics), SharedJobBudget, analyze_automatic and final
dependency closure remain genuine. The route fixture supplies a valid frozen
profile independently of the unimplemented inventory preparer so route failures
cannot pass merely because preparation is missing.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import wave

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('arabic_backend_subject', HERE/'backend_candidate.py')
subject = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = subject
spec.loader.exec_module(subject)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')


@pytest.fixture
def case(tmp_path, monkeypatch):
    from djai import automatic_analysis as bridge, fusion, lyrics

    source = tmp_path/'full-source.wav'
    with wave.open(str(source), 'wb') as stream:
        stream.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        stream.writeframes(struct.pack('<16h', *([4096]*16)))
    state = SimpleNamespace(source=source, root=tmp_path, now=100., guard_calls=0,
        registry_calls=[], worker_calls=[], classifier_calls=[], damage=None,
        lyric_hook=None, registry_hook=None, resources_hook=None, report=None,
        models={}, modules={}, unavailable=set(), available_mib=8192., rss_mib=32.)
    original_specs = deepcopy(subject.MODEL_SPECS)
    fixture_specs = deepcopy(original_specs)
    for backend, expected in fixture_specs.items():
        directory = tmp_path/'models'/backend
        directory.mkdir(parents=True)
        for name in expected['assets']:
            asset = directory/name
            asset.write_bytes(('fake checkpoint boundary '+backend+'/'+name).encode())
            expected['assets'][name] = {'bytes':asset.stat().st_size, 'sha256':sha(asset)}
        manifest = ({**deepcopy(expected['assets']['base.pt']), 'name':'Whisper base'}
                    if backend == 'base' else {
                        'repository':expected['repository'], 'revision':expected['revision'],
                        'assets':deepcopy(expected['assets']), 'license':'MIT'})
        save(directory/'manifest.json', manifest)
        module = SimpleNamespace(MODEL_ROOT=directory, ASSETS=deepcopy(expected['assets']))
        def registry(backend=backend, manifest=manifest):
            state.registry_calls.append(backend)
            if state.registry_hook:
                state.registry_hook(backend)
            return None if backend in state.unavailable else deepcopy(manifest)
        setattr(module, expected['registry'], registry)
        monkeypatch.setitem(sys.modules, expected['module'], module)
        state.models[backend] = manifest
        state.modules[backend] = module
    monkeypatch.setattr(subject, 'MODEL_SPECS', fixture_specs)
    # A valid independent profile uses the real existing physical asset binder.
    state.profile = {
        'schema_version':subject.SCHEMA, 'profile':subject.PROFILE, 'backend':'turbo-int8',
        'source':{'path':str(source.resolve()), 'bytes':source.stat().st_size, 'sha256':sha(source)},
        'selection':{'selection':'turbo-int8', 'model':deepcopy(state.models['turbo-int8']),
                     'local_assets':bridge.LocalAdapters._local_assets(
                         'djai.turbo_int8_model', state.models['turbo-int8'])},
        'configuration':deepcopy(subject.CONFIGURATION),
    }
    state.lyric_branch = next(x for x in bridge.BRANCHES if x.name == 'lyrics')
    state.bridge = bridge
    sound_asset = tmp_path/'classifier.bin'
    sound_asset.write_bytes(b'fake independent classifier checkpoint boundary')
    state.sound_selection = {'selection':'sound_candidates', 'model':{'fixture':'classifier'},
        'local_assets':[{'path':str(sound_asset), 'bytes':sound_asset.stat().st_size,
                         'sha256':sha(sound_asset)}]}

    def transcription(path, folder, **kwargs):
        state.worker_calls.append({'path':Path(path), 'folder':Path(folder), **deepcopy(kwargs)})
        backend = kwargs['backend']
        artifact = {'status':'complete', 'source_sha256':sha(path), 'duration_seconds':.001,
            'model':deepcopy(state.models[backend]),
            'configuration':dict(subject.CONFIGURATION, backend=backend),
            'windows':[{'start_seconds':0., 'end_seconds':.001,
                        'status':'transcribed_candidate', 'segments':[{'text':'كلام'}]}],
            'result_path':str((Path(folder)/'lyrics.json').resolve())}
        if state.damage == 'language': artifact['configuration']['language'] = 'ar'
        if state.damage == 'prompt': artifact['configuration']['initial_prompt'] = 'publisher reference'
        if state.damage == 'gate': artifact['configuration']['vocal_gate'] = 0
        if state.damage == 'beam': artifact['configuration']['beam_size'] = 5
        if state.damage == 'task': artifact['configuration']['task'] = 'translate'
        if state.damage == 'source': artifact['source_sha256'] = 'f'*64
        if state.damage == 'abstention':
            artifact['windows'][0].update(status='unintelligible_or_uncertain', segments=[])
        save(artifact['result_path'], artifact)
        if state.lyric_hook: state.lyric_hook()
        return artifact

    monkeypatch.setattr(lyrics, 'transcribe', transcription)
    original_worker = bridge.LocalAdapters._execute_worker

    def external_worker(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
        if branch.name != 'sound_candidates':
            return original_worker(self, branch, path, folder, selected, dependencies, timeout, memory_mib)
        state.classifier_calls.append((timeout, memory_mib))
        artifact = {'status':'complete', 'source_sha256':sha(path), 'duration_seconds':.001,
            'analysis':{'model':deepcopy(selected['model'])},
            'result_path':str((Path(folder)/'sound.json').resolve())}
        save(artifact['result_path'], artifact)
        return artifact

    monkeypatch.setattr(bridge.LocalAdapters, '_execute_worker', external_worker)
    monkeypatch.setattr(fusion, 'attach_recurrence', deepcopy)

    def run(profile=None, *, ordinary=False):
        def guard():state.guard_calls += 1
        budget = bridge.SharedJobBudget(deadline_monotonic=700., supervisor_guard=guard,
            clock=lambda:state.now, memory_mib=3072, reserve_render_seconds=90,
            reserve_baseline_seconds=10)
        state.budget = budget
        adapter = subject.adapters_for_profile(None if ordinary else
                     deepcopy(state.profile if profile is None else profile))
        original_discover = adapter.discover

        def discover(branch):
            if branch.name == 'sound_candidates':return deepcopy(state.sound_selection)
            if branch.name == 'lyrics':return original_discover(branch)
            return None

        def baseline(path, cache):
            return {'source':{'sha256':sha(path), 'duration_seconds':.001},
                    'analysis':{'rhythm':{'status':'unavailable','beats_seconds':[]}},
                    'processing':{'implementation_fingerprint':'tiny-baseline-boundary'},
                    'warnings':[], 'capabilities':[]}

        def resources():
            if state.resources_hook:state.resources_hook()
            return {'available_mib':state.available_mib, 'process_tree_mib':state.rss_mib}

        adapter.discover = discover
        adapter.baseline = baseline
        adapter.resources = resources
        adapter.attach = lambda report,branch,artifact: dict(
            deepcopy(report), analysis=dict(report['analysis'], **{branch.argument:deepcopy(artifact)}))
        adapter.validate = lambda report: None
        state.report = bridge.analyze_automatic(source, output_root=tmp_path/'runs',
            budget=budget, remaining_tracks=0, adapters=adapter)
        return state.report

    state.run = run
    state.row = lambda: next(r for r in state.report['processing']['automatic_branches'] if r['name']=='lyrics')
    return state


def test_ordinary_adapter_keeps_genuine_base_first_discovery(case):
    adapter = subject.adapters_for_profile()
    assert type(adapter) is case.bridge.LocalAdapters
    assert adapter.discover(case.lyric_branch)['selection'] == 'base'
    assert case.registry_calls == ['base']


def test_explicit_inventory_binds_full_source_and_all_seven_turbo_authorities(case):
    profile = subject.prepare_profile(case.source, backend='turbo-int8')
    assert profile == case.profile
    assert {Path(x['path']).name for x in profile['selection']['local_assets']} == {
        'README.md','config.json','preprocessor_config.json','tokenizer.json',
        'vocabulary.json','model.bin','manifest.json'}
    assert case.registry_calls and set(case.registry_calls) == {'turbo-int8'}


def test_explicit_base_inventory_uses_same_source_and_original_base_checkpoint(case):
    profile = subject.prepare_profile(case.source, backend='base')
    assert profile['source'] == case.profile['source']
    assert profile['selection']['selection'] == profile['backend'] == 'base'
    assert {Path(x['path']).name for x in profile['selection']['local_assets']} == {'base.pt','manifest.json'}
    assert profile['configuration'] == case.profile['configuration']


@pytest.mark.parametrize('backend', ['small-int8','turbo','auto',None])
def test_preparation_rejects_unregistered_comparison_backend(case, backend):
    with pytest.raises(ValueError):subject.prepare_profile(case.source, backend=backend)
    assert not case.registry_calls


def test_selected_turbo_missing_does_not_fall_back_to_installed_base(case):
    case.unavailable.add('turbo-int8')
    with pytest.raises(ValueError):subject.prepare_profile(case.source, backend='turbo-int8')
    assert 'base' not in case.registry_calls


def test_real_connected_route_selects_turbo_even_while_base_is_installed(case):
    case.run()
    assert len(case.worker_calls) == 1
    assert case.worker_calls[0]['backend'] == 'turbo-int8'
    assert case.row()['status'] == 'complete'
    assert case.row()['selection'] == case.profile['selection']


def test_ordinary_connected_route_remains_base(case):
    case.run(ordinary=True)
    assert case.worker_calls[0]['backend'] == 'base'
    assert case.row()['status'] == 'complete'


def test_selected_profile_is_copied_not_mutable_caller_authority(case):
    profile = deepcopy(case.profile)
    adapter = subject.adapters_for_profile(profile)
    profile['backend'] = 'base'
    profile['selection']['selection'] = 'base'
    selected = adapter.discover(case.lyric_branch)
    assert selected == case.profile['selection']


@pytest.mark.parametrize('damage', ['profile','schema','source','backend','revision','asset-set','configuration'])
def test_forged_explicit_profile_is_denied_before_any_worker(case, damage):
    profile = deepcopy(case.profile)
    if damage=='profile':profile['profile']='different-untrusted-purpose'
    if damage=='schema':profile['schema_version']='future-schema'
    if damage=='source':profile['source']['sha256']='f'*64
    if damage=='backend':profile['backend']='base'
    if damage=='revision':profile['selection']['model']['revision']='f'*40
    if damage=='asset-set':profile['selection']['local_assets'].pop()
    if damage=='configuration':profile['configuration']['language']='ar'
    with pytest.raises((ValueError, case.bridge.FatalAnalysisError)):
        adapter=subject.adapters_for_profile(profile)
        adapter.discover(case.lyric_branch)
    assert not case.worker_calls


@pytest.mark.parametrize('role', ['checkpoint','manifest','source'])
def test_original_profile_bytes_are_checked_before_selected_discovery(case, role):
    target = {'checkpoint':case.modules['turbo-int8'].MODEL_ROOT/'model.bin',
              'manifest':case.modules['turbo-int8'].MODEL_ROOT/'manifest.json',
              'source':case.source}[role]
    target.write_bytes(target.read_bytes()+b'changed after freeze')
    with pytest.raises((ValueError, case.bridge.FatalAnalysisError)):
        subject.adapters_for_profile(case.profile).discover(case.lyric_branch)


@pytest.mark.parametrize('damage', ['language','prompt','gate','beam','task'])
def test_actual_completed_worker_policy_change_is_denied_without_retry(case, damage):
    case.damage=damage
    case.run()
    assert len(case.worker_calls)==1, 'must reach genuine lyrics call once, not fail at discovery'
    assert case.row()['status']=='failed', 'altered decoder policy cannot become accepted evidence'
    assert 'lyrics' not in case.report['analysis']


def test_same_saved_vocal_dependency_and_actual_shared_allowance_reach_public_api(case):
    case.run()
    call=case.worker_calls[0]
    sound=next(r for r in case.report['processing']['automatic_branches'] if r['name']=='sound_candidates')
    assert call['path']==case.source
    assert call['vocal_evidence_path']==sound['result_path']
    assert call['memory_mib']==3072
    assert call['timeout_seconds']==case.row()['timeout_seconds']
    assert 0<call['timeout_seconds']<600
    assert set(call)=={'path','folder','backend','vocal_evidence_path','timeout_seconds','memory_mib'}
    assert case.budget.deadline==700. and case.guard_calls>0


def test_abstention_remains_unknown_without_reference_or_forced_language(case):
    case.damage='abstention'
    case.run()
    assert case.row()['status']=='complete'
    artifact=case.report['analysis']['lyrics']
    assert artifact['windows'][0]['status']=='unintelligible_or_uncertain'
    assert artifact['windows'][0]['segments']==[]
    assert artifact['configuration']['language'] is None


def test_source_changed_during_real_worker_aborts_whole_job(case):
    case.lyric_hook=lambda:case.source.write_bytes(case.source.read_bytes()+b'changed')
    with pytest.raises(case.bridge.SourceChanged):case.run()
    assert len(case.worker_calls)==1


def test_last_real_worker_cannot_reset_whole_job_deadline(case):
    case.lyric_hook=lambda:setattr(case,'now',701.)
    with pytest.raises(case.bridge.BudgetExceeded):case.run()
    assert len(case.worker_calls)==1
    assert case.budget.deadline==700.


def test_profile_verification_consumes_existing_deadline_before_model_launch(case):
    def spend(backend):
        if backend=='turbo-int8':case.now=701.
    case.registry_hook=spend
    with pytest.raises(case.bridge.BudgetExceeded):case.run()
    assert 'turbo-int8' in case.registry_calls
    assert not case.worker_calls
    assert case.budget.deadline==700.


def test_selected_turbo_mutation_in_worker_does_not_publish_completed_lyrics(case):
    asset=case.modules['turbo-int8'].MODEL_ROOT/'model.bin'
    case.lyric_hook=lambda:asset.write_bytes(asset.read_bytes()+b'changed')
    try:case.run()
    except case.bridge.FatalAnalysisError:pass
    else:assert case.row()['status']!='complete'
    assert len(case.worker_calls)==1


def test_completed_turbo_authorities_are_in_genuine_dependency_closure(case):
    report=case.run()
    closure=case.bridge.capture_dependency_closure(report, source_path=case.source,
                                                 owned_root=case.root/'runs')
    text=json.dumps(closure,sort_keys=True)
    values=[]
    def strings(value):
        if isinstance(value,dict):
            for item in value.values():strings(item)
        elif isinstance(value,list):
            for item in value:strings(item)
        elif isinstance(value,str):values.append(value)
    strings(closure)
    for item in case.profile['selection']['local_assets']:
        assert item['sha256'] in text
        assert str(Path(item['path'])) in values


def test_selected_memory_floor_remains_1536_mib(case):
    case.available_mib=1500.
    case.run()
    assert case.row()['status']=='deferred_memory'
    assert not case.worker_calls
