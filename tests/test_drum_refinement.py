"""Focused software controls; learned separation accuracy is not asserted here."""
from contextlib import contextmanager
import copy
import hashlib
import importlib.resources
import json
import os
from pathlib import Path
from types import ModuleType, SimpleNamespace
import sys
import time

import numpy as np
import pytest
import soundfile as sf

from djai import cli, drum_refinement as D, drum_refinement_model as M
from djai import drum_refinement_worker as W, jobs


def _recipes():
    path = importlib.resources.files('djai').joinpath('data/drum_refinement_sw_recipes.json')
    return json.loads(path.read_bytes())


def _write(path, value):
    with sf.SoundFile(path, mode='x', samplerate=44100, channels=2, subtype='FLOAT') as f:
        f.write(value)
    proof = D._hold(path)
    return {'path': '/prior/producer/'+path.name, 'sha256': proof['sha256'],
            'decoded_pcm_sha256': W.pcm_sha(value), 'frames': len(value),
            'channels': 2, 'sample_rate_hz': 44100, 'bytes': path.stat().st_size,
            'FLOAT_rounding_declared': True}


def _fixture(root, frames=31):
    root.mkdir()
    raw = root/'raw'
    raw.mkdir()
    original = np.full((frames, 2), .05, np.float32)
    canonical = root/'input.wav'
    input_row = _write(canonical, original)
    rows = {n: _write(raw/(n+'.wav'), np.full((frames, 2), (i+1)/100, np.float32))
            for i, n in enumerate(D.SW_HEADS)}
    recipe = _recipes()
    source = {'revision': recipe['source_revision'], 'active_source': recipe['active_source'],
              'root': '/prior/provider/source'}
    admission = {'schema': 'fixed-sw6-owned-assets-before-load-v1', 'status': 'assets_admitted',
                 'model_inference_performed': False, 'source': source,
                 'source_pin_sha256': W.SW_SOURCE_PIN_SHA256, 'runner_sha256': W.SW_RUNNER_SHA256,
                 'assets': {k: dict(v, path='/prior/provider/assets/'+k) for k, v in W.SW_ASSETS.items()}}
    runtime = {'CPU_FP32_all_parameters': True, 'compiled_model_or_TTA': False, 'mmap': True,
               'parameter_count': 174656564, 'strict_state': True, 'unsafe_fallback': False,
               'weights_only': True, 'torch_version': '2.8.0+cpu'}
    seal = {'original_recipe': recipe['original_recipe'], 'cpu_recipe': recipe['cpu_recipe'],
            'source': source, 'asset_admission': admission, 'model_runtime': runtime,
            'model_inference_calls': dict(W.SW_CALLS),
            'schema': 'owned-six-raw-native-predictions-before-gold-v1',
            'status': 'raw_sealed', 'head_order': list(D.SW_HEADS), 'input': input_row,
            'geometry': {'canonical_origin_frame': 0, 'channels': 2,
                         'sample_rate_hz': 44100, 'frames': frames},
            'output_records': rows,
            'pre_save_returned_FLOAT32_pcm_sha256': {n: rows[n]['decoded_pcm_sha256'] for n in D.SW_HEADS},
            'gold_or_support_sent_to_inference': False,
            'normalization_gain_delay_EQ_residual_or_head_selection': False,
            'quality_acceptance_claimed': False, 'commercial_weight_rights_established': False,
            'upstream_nan_to_num_present_cannot_prove_unsanitized_internal_output': True}
    path = root/'SW-SIX-RAW-SEALED.json'
    path.write_text(json.dumps(seal), encoding='utf8')
    destination = root/'job'
    destination.mkdir()
    job = {'schema': D.REQUEST_SCHEMA, 'raw_seal': str(path), 'raw_seal_sha256': D._sha(path),
           'raw_directory': str(raw), 'model_root': str(root/'missing-model'),
           'source': str(canonical), 'source_sha256': D._sha(canonical),
           'destination': str(destination), 'started_monotonic': time.monotonic(),
           'timeout_seconds': 600, 'memory_mib': 3072}
    return SimpleNamespace(root=root, raw=raw, original=original, seal=seal, seal_path=path,
                           canonical=canonical, destination=destination, job=job)


def _rewrite(s):
    s.seal_path.write_text(json.dumps(s.seal), encoding='utf8')
    s.job['raw_seal_sha256'] = D._sha(s.seal_path)


def _forward_seam(monkeypatch):
    events = []
    def infer(audio, **kwargs):
        events.append(('infer', audio.copy(), kwargs))
        return {n: (audio*np.float32((i+1)/15)).copy() for i, n in enumerate(D.DRUM_HEADS)}
    session = SimpleNamespace(status='ready', model_name=M.MODEL_NAME, infer=infer)
    @contextmanager
    def load(root):
        try:
            yield session, {'files': [], 'model_root': str(root)}
        finally:
            events.append(('closed',))
    monkeypatch.setattr(M, 'load_drum_refinement_model', load)
    monkeypatch.setattr(M, 'verify_model_admission', lambda admission: None)
    return events, session


def test_model_default_is_user_cache_not_package_or_checkout():
    p = M.default_model_root()
    assert p.is_relative_to(Path.home()) and not p.is_relative_to(Path(M.__file__).parent)


def test_public_api_routes_one_bounded_worker_without_install(tmp_path, monkeypatch):
    s = _fixture(tmp_path/'case')
    monkeypatch.setattr(M, 'installed_drum_refinement_model', lambda root: {'installed': True})
    monkeypatch.setattr(M, 'install_drum_refinement_model', lambda *a: pytest.fail('No install during inference'))
    calls = []
    def run(path, output, **kwargs):
        calls.append((path, output, kwargs))
        return {'status': 'complete'}
    monkeypatch.setattr(jobs, 'run_worker', run)
    assert D.refine_stems(s.canonical, s.seal_path, s.raw, tmp_path/'output',
                          model_root=tmp_path/'model')['status'] == 'complete'
    assert len(calls) == 1
    _, _, k = calls[0]
    assert k['module'] == 'djai.drum_refinement_worker' and k['result_name'] == D.RESULT_NAME
    assert k['timeout_seconds'] == 600 and k['memory_mib'] == 3072
    assert k['parameters']['raw_seal_sha256'] == D._sha(s.seal_path)
    assert k['parameters']['started_monotonic'] <= time.monotonic()


def test_missing_offline_model_never_downloads_or_launches(tmp_path, monkeypatch):
    s = _fixture(tmp_path/'case')
    monkeypatch.setattr(M.urllib.request, 'urlopen', lambda *a, **k: pytest.fail('Unexpected network'))
    monkeypatch.setattr(jobs, 'run_worker', lambda *a, **k: pytest.fail('No missing-model worker'))
    with pytest.raises(ValueError, match='model missing'):
        D.refine_stems(s.canonical, s.seal_path, s.raw, tmp_path/'output', model_root=tmp_path/'absent')
    assert M.installed_drum_refinement_model(tmp_path/'absent') is None
    def no_package(): raise ValueError('Install reviewed package administratively first')
    monkeypatch.setattr(M, 'installed_mdx_inventory', no_package)
    with pytest.raises(ValueError, match='administratively'):
        M.install_drum_refinement_model(tmp_path/'absent')
    assert not (tmp_path/'absent').exists()


def test_cli_explicit_install_and_refine_routes(tmp_path, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(M, 'install_drum_refinement_model', lambda root: calls.append(('install', root)) or {'ok': True})
    assert cli.main(['install-drum-refinement-model', '--model-root', str(tmp_path/'models')]) == 0
    monkeypatch.setattr(D, 'refine_stems', lambda *a, **k: calls.append(('refine', a, k)) or {'status': 'complete'})
    assert cli.main(['refine-stems', str(tmp_path/'input.wav'), '--raw-seal', str(tmp_path/'seal.json'),
                     '--raw-directory', str(tmp_path/'raw'), '--output', str(tmp_path/'out')]) == 0
    assert calls[0] == ('install', tmp_path/'models')
    assert calls[1][2]['timeout_seconds'] == 600 and calls[1][2]['memory_mib'] == 3072
    assert 'complete' in capsys.readouterr().out


def test_old_separate_default_and_arguments_are_unchanged(tmp_path, monkeypatch):
    from djai import separation
    calls = []
    monkeypatch.setattr(separation, 'separate', lambda *a, **k: calls.append(k) or {'status': 'complete'})
    assert cli.main(['separate', str(tmp_path/'a.wav')]) == 0
    assert calls == [{'segment_seconds': 2, 'timeout_seconds': 1800, 'memory_mib': 3072, 'model': 'hdemucs'}]


def test_exact_installed_mdx_inventory_is_package_local(tmp_path, monkeypatch):
    root = tmp_path/'site-packages/mdxnet_infer'
    root.mkdir(parents=True)
    wanted = {}
    for name in M.MDX_PACKAGE_FILES:
        p = root/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(name.encode())
        wanted[name] = D._sha(p)
    monkeypatch.setattr(M, 'MDX_PACKAGE_FILES', wanted)
    monkeypatch.setattr(M, 'importlib', SimpleNamespace(util=SimpleNamespace(
        find_spec=lambda name: SimpleNamespace(origin=str(root/'__init__.py')))))
    record = M.installed_mdx_inventory()
    assert record['root'] == str(root) and len(record['proofs']) == 14
    assert record['installed_package_file_sha256'] == wanted


def test_installed_mdx_changed_or_extra_source_refuses(tmp_path, monkeypatch):
    root = tmp_path/'mdxnet_infer'
    root.mkdir()
    (root/'__init__.py').write_bytes(b'x')
    monkeypatch.setattr(M, 'MDX_PACKAGE_FILES', {'__init__.py': hashlib.sha256(b'x').hexdigest()})
    monkeypatch.setattr(M, 'importlib', SimpleNamespace(util=SimpleNamespace(
        find_spec=lambda name: SimpleNamespace(origin=str(root/'__init__.py')))))
    before = M.installed_mdx_inventory()
    (root/'__init__.py').write_bytes(b'y')
    with pytest.raises(ValueError, match='source differs'):
        M.installed_mdx_inventory()
    with pytest.raises(ValueError, match='changed'):
        D._reprove(before['proofs'][0])
    (root/'extra.py').write_bytes(b'z')
    with pytest.raises(ValueError, match='fourteen'):
        M.installed_mdx_inventory()


def test_exact_paired_config_refuses_head_order_and_normalization():
    document = copy.deepcopy(M.FIVE_CONFIG)
    document['training'] = {'instruments': list(D.DRUM_HEADS), 'target_instrument': None}
    M.validate_config(document)
    document['training']['instruments'].reverse()
    with pytest.raises(ValueError):
        M.validate_config(document)
    document['training']['instruments'] = list(D.DRUM_HEADS)
    document['inference']['normalize'] = True
    with pytest.raises(ValueError):
        M.validate_config(document)


def test_tensor_loader_refuses_unsafe_and_non_tensor_containers():
    token = object()
    assert M.tensor_state({'state_dict': {'w': token}}, lambda x: x is token) == {'w': token}
    for value in ({}, {'w': 'not-a-tensor'}, ['bad'], {'state_dict': {'w': token}, 'ignored': 'metadata'}):
        if isinstance(value, dict) and 'state_dict' in value:
            assert M.tensor_state(value, lambda x: x is token) == {'w': token}
        else:
            with pytest.raises(ValueError):
                M.tensor_state(value, lambda x: x is token)


def test_offline_safe_loader_strict_cpu_contract_and_session_cleanup(tmp_path, monkeypatch):
    import yaml
    config = copy.deepcopy(M.FIVE_CONFIG)
    config['training'] = {'instruments': list(D.DRUM_HEADS), 'target_instrument': None}
    (tmp_path/M.FIVE_ASSETS['config']['filename']).write_text(yaml.safe_dump(config), encoding='utf8')
    admission = {'model_root': str(tmp_path), 'installed_mdx': {'root': str(tmp_path)}}
    events = []
    class Tensor:
        pass
    class Net:
        def load_state_dict(self, state, strict):
            assert strict is True and isinstance(state['w'], Tensor)
            events.append('strict')
        def float(self): return self
        def cpu(self): return self
        def eval(self): return self
        def parameters(self): return [SimpleNamespace(device=SimpleNamespace(type='cpu'), dtype='float32')]
    class Engine:
        def __init__(self, **kwargs):
            assert kwargs['device'] == 'cpu' and kwargs['model_name'] == M.MODEL_NAME
            self.model = Net()
            self.stem_names = D.DRUM_HEADS
    class Session:
        def __init__(self, **kwargs): self.status='ready'; self.model_name=kwargs['model_name']
        def load(self): events.append('load')
        def close(self): events.append('close')
    class Config:
        @staticmethod
        def from_mapping(mapping): return mapping
    def load(path, **kwargs):
        assert kwargs == {'map_location': 'cpu', 'weights_only': True, 'mmap': True}
        events.append('weights_only')
        return {'state_dict': {'w': Tensor()}}
    torch = ModuleType('torch')
    torch.Tensor=Tensor; torch.float32='float32'; torch.load=load
    torch.set_num_threads=lambda n: events.append(('threads', n))
    package = ModuleType('mdxnet_infer')
    package.MDX23CInference=Engine; package.MDXNetSession=Session
    cfg = ModuleType('mdxnet_infer.config'); cfg.MDX23CConfig=Config
    monkeypatch.setitem(sys.modules, 'torch', torch)
    monkeypatch.setitem(sys.modules, 'mdxnet_infer', package)
    monkeypatch.setitem(sys.modules, 'mdxnet_infer.config', cfg)
    monkeypatch.setattr(M, 'inspect', SimpleNamespace(getfile=lambda cls: str(tmp_path/'owned.py')))
    monkeypatch.setattr(M, 'installed_drum_refinement_model', lambda root: admission)
    monkeypatch.setattr(M, 'verify_model_admission', lambda record: events.append('reprove'))
    with pytest.raises(RuntimeError, match='controlled'):
        with M.load_drum_refinement_model(tmp_path) as (session, actual):
            assert actual is admission and session.status == 'ready'
            raise RuntimeError('controlled')
    assert events.count('weights_only') == 1 and events.count('strict') == 1
    assert events.count('load') == 1 and events.count('close') == 1 and ('threads', 2) in events


def test_raw_seal_wrong_model_recipe_and_runtime_refuse(tmp_path):
    s = _fixture(tmp_path/'case')
    assert W.validate_sw_seal(s.seal) == 31
    for mutation in ('head_order', 'cpu_recipe', 'model_runtime', 'checkpoint'):
        bad = copy.deepcopy(s.seal)
        if mutation == 'head_order': bad['head_order'].reverse()
        elif mutation == 'cpu_recipe': bad['cpu_recipe']['inference']['normalize'] = True
        elif mutation == 'model_runtime': bad['model_runtime']['weights_only'] = 1
        else: bad['asset_admission']['assets']['checkpoint']['sha256'] = '0'*64
        with pytest.raises(ValueError): W.validate_sw_seal(bad)


def test_variable_complete_native_frames_and_new_local_owners(tmp_path):
    for frames in (8, 31):
        s = _fixture(tmp_path/str(frames), frames)
        data = W.admit_inputs(s.job)
        assert data['frames'] == frames and data['arrays']['drums'].shape == (frames, 2)
        assert len(data['proofs']) == 9
        assert sum(Path(p['path']).is_relative_to(s.root) for p in data['proofs']) == 8
        assert all('/prior/' not in p['path'] for p in data['proofs'])


def test_same_geometry_head_swap_refuses_before_model(tmp_path):
    s = _fixture(tmp_path/'case')
    a = (s.raw/'bass.wav').read_bytes()
    (s.raw/'bass.wav').write_bytes((s.raw/'drums.wav').read_bytes())
    (s.raw/'drums.wav').write_bytes(a)
    with pytest.raises(ValueError, match='role/hash'):
        W.admit_inputs(s.job)


def test_different_canonical_recording_cannot_reuse_raw_seal(tmp_path):
    s = _fixture(tmp_path/'case')
    changed = s.root/'foreign.wav'
    _write(changed, s.original*np.float32(.5))
    s.job['source'] = str(changed)
    s.job['source_sha256'] = D._sha(changed)
    with pytest.raises(ValueError, match='role/hash'):
        W.admit_inputs(s.job)


def test_raw_seal_mutation_after_public_hash_refuses(tmp_path):
    s = _fixture(tmp_path/'case')
    s.seal['quality_acceptance_claimed'] = True
    s.seal_path.write_text(json.dumps(s.seal), encoding='utf8')
    with pytest.raises(ValueError, match='Raw seal changed'):
        W.admit_inputs(s.job)


def test_role_paths_aliases_and_remote_owner_reuse_refuse(tmp_path):
    s = _fixture(tmp_path/'case')
    # Producer tuples are ignored: absurd tuples must not replace fresh owners.
    for row in s.seal['output_records'].values(): row['physical'] = ['foreign']
    _rewrite(s)
    data = W.admit_inputs(s.job)
    assert all(len(p['physical']) == 7 and isinstance(p['physical'][0], int) for p in data['proofs'])
    s.seal['output_records']['bass']['path'] = '/prior/drums.wav'
    _rewrite(s)
    with pytest.raises(ValueError, match='role/basename'):
        W.admit_inputs(s.job)
    s.seal['output_records']['bass']['path'] = '/prior/bass.wav'
    _rewrite(s)
    (s.raw/'bass.wav').unlink()
    os.link(s.raw/'drums.wav', s.raw/'bass.wav')
    with pytest.raises(ValueError, match='single-owner'):
        W.admit_inputs(s.job)


def test_native_extent_format_and_rate_are_not_silently_converted(tmp_path):
    s = _fixture(tmp_path/'case')
    expected = s.seal['input']
    for rate, subtype, frames in ((48000, 'FLOAT', 31), (44100, 'PCM_16', 31), (44100, 'FLOAT', 30)):
        p = s.root/('wrong-'+str(rate)+'-'+subtype+'-'+str(frames)+'.wav')
        sf.write(p, s.original[:frames], rate, subtype=subtype)
        with pytest.raises(ValueError, match='complete native'):
            W._read_native(p, expected)


def test_one_private_drums_forward_exact_recipe_and_mutation_refusal():
    audio = np.full((31, 2), .1, np.float32)
    calls = []
    def infer(value, **kwargs):
        calls.append((value is audio, kwargs))
        return {n: value.copy() for n in D.DRUM_HEADS}
    session = SimpleNamespace(status='ready', model_name=M.MODEL_NAME, infer=infer)
    assert set(W.infer_components(audio, session)) == set(D.DRUM_HEADS)
    assert calls == [(False, {'sample_rate': 44100, 'batch_size': 1, 'overlap': 4, 'progress': False})]
    def bad(value, **kwargs):
        value[0, 0] = 1
        return {n: value.copy() for n in D.DRUM_HEADS}
    session.infer = bad
    with pytest.raises(ValueError, match='mutated'):
        W.infer_components(audio, session)


def test_fixed_group_map_preserves_bass_vocals_and_keeps_residual_separate():
    raw = {n: np.full((8, 2), (i+1)/100, np.float32) for i, n in enumerate(D.SW_HEADS)}
    raw['bass'][0, 0] = np.float32(-0.)
    raw['vocals'][0, 1] = np.float32(-0.)
    heads = {n: np.full((8, 2), (i+1)/1000, np.float32) for i, n in enumerate(D.DRUM_HEADS)}
    original = np.ones((8, 2), np.float32)
    groups, residuals = W.assemble(original, raw, heads)
    assert W.pcm_sha(groups['bass']) == W.pcm_sha(raw['bass'])
    assert W.pcm_sha(groups['vocals']) == W.pcm_sha(raw['vocals'])
    assert np.array_equal(groups['melodic'], sum(raw[n].astype('float64') for n in ('other', 'guitar', 'piano')).astype('float32'))
    assert np.array_equal(groups['nonkick_percussion'], sum(heads[n].astype('float64') for n in D.DRUM_HEADS[1:]).astype('float32'))
    assert np.any(residuals['drum']) and np.any(residuals['broad'])
    assert not np.array_equal(sum(groups.values()), original)


def test_connected_publication_has_thirteen_owned_outputs_and_parent_replay(tmp_path, monkeypatch):
    s = _fixture(tmp_path/'case')
    events, _ = _forward_seam(monkeypatch)
    result = W.work(s.job)
    assert len([e for e in events if e[0] == 'infer']) == 1 and events[-1] == ('closed',)
    assert len(result['outputs']) == 13 and len(list(s.destination.glob('*.wav'))) == 13
    assert result['clock']['encoded_original_clock_known'] is False
    assert result['quality_acceptance_claimed'] is False and result['default_activation'] is False
    assert result['compatibility_broad_stems']['drums'] != result['five_groups']['kick']
    W.verify_publication(s.job, s.destination/D.RESULT_NAME)


def test_terminal_stdout_failure_revokes_only_result_and_closes_model(tmp_path, monkeypatch):
    s = _fixture(tmp_path/'case')
    events, _ = _forward_seam(monkeypatch)
    def fail(*args, **kwargs): raise BrokenPipeError('controlled output failure')
    monkeypatch.setattr('builtins.print', fail)
    with pytest.raises(BrokenPipeError): W.work(s.job)
    assert not (s.destination/D.RESULT_NAME).exists() and len(list(s.destination.glob('*.wav'))) == 13
    assert events[-1] == ('closed',) and s.seal_path.exists()


def test_parent_replay_refuses_changed_raw_or_output_after_publication(tmp_path, monkeypatch):
    _forward_seam(monkeypatch)
    for role in ('output', 'raw'):
        s = _fixture(tmp_path/role)
        W.work(s.job)
        p = s.destination/'group-bass.wav' if role == 'output' else s.raw/'bass.wav'
        b = bytearray(p.read_bytes());b[-1] ^= 1;p.write_bytes(b)
        with pytest.raises(ValueError):
            W.verify_publication(s.job, s.destination/D.RESULT_NAME)


def test_parent_replay_refuses_clock_and_compatibility_mapping_tamper(tmp_path, monkeypatch):
    s = _fixture(tmp_path/'case')
    _forward_seam(monkeypatch)
    result = W.work(s.job)
    path = s.destination/D.RESULT_NAME
    for field in ('clock', 'compatibility_broad_stems'):
        bad = copy.deepcopy(result)
        if field == 'clock': bad['clock']['encoded_original_clock_known'] = True
        else: bad[field]['drums'] = bad['five_groups']['kick']
        path.write_text(json.dumps(bad), encoding='utf8')
        with pytest.raises(ValueError): W.verify_publication(s.job, path)


def test_missing_model_real_supervised_child_fails_and_cleans_up(tmp_path, monkeypatch):
    s = _fixture(tmp_path/'case')
    monkeypatch.setattr(jobs, 'probe', lambda path: {'duration_seconds': 31/44100})
    params = {k: v for k, v in s.job.items() if k not in ('source', 'source_sha256', 'destination')}
    output = tmp_path/'actual-worker'
    with pytest.raises(jobs.WorkerFatalError):
        jobs.run_worker(s.canonical, output, module='djai.drum_refinement_worker',
                        result_name=D.RESULT_NAME, parameters=params,
                        timeout_seconds=600, memory_mib=3072)
    folders = list(output.glob('job-*'))
    assert len(folders) == 1
    status = json.loads((folders[0]/'job-status.json').read_bytes())
    assert status['status'] == 'failed' and status['cleanup_complete'] is True
    assert status['invalid_result_cleanup_complete'] is True
    assert not (folders[0]/D.RESULT_NAME).exists() and s.canonical.exists()


def test_refinement_resource_and_shared_clock_cannot_bypass_caps(tmp_path):
    for seconds, memory in ((601, 3072), (600, 4096), (True, 3072), (600, True)):
        with pytest.raises(ValueError): D._limits(seconds, memory)
    with pytest.raises(ValueError): D._budget(time.monotonic()+100, 600)
    with pytest.raises(TimeoutError): D._budget(time.monotonic()-601, 600)
    with pytest.raises(jobs.WorkerIntegrityError, match='limits differ'):
        jobs.run_worker(tmp_path/'never-read.wav', tmp_path/'never-created',
                        module='djai.drum_refinement_worker', result_name=D.RESULT_NAME,
                        parameters={'timeout_seconds': 600, 'memory_mib': 3072,
                                    'started_monotonic': time.monotonic()},
                        timeout_seconds=599, memory_mib=3072)


def test_supervisor_inventory_freezes_actual_imported_package_modules(monkeypatch, tmp_path):
    package = Path(jobs.__file__).resolve().parent
    wanted = sorted({Path(jobs.__file__).resolve(), *package.glob('*.py')})
    assert jobs._implementation_paths() == wanted
    monkeypatch.setattr(jobs, 'ROOT', tmp_path/'unrelated-empty-root')
    assert jobs._implementation_paths() == wanted
    assert {p.name for p in wanted} >= {'drum_refinement.py', 'drum_refinement_model.py', 'drum_refinement_worker.py'}
