"""Tiny JSON/file fixtures only; no model, NumPy, audio decoder or interpreter.

The injected scanner explicitly simulates independently measured audio metadata.
Actual finite audio/sum/resource acceptance is a separate real PJS experiment.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('djai_spleeter_runtime_candidate',
                                             Path(__file__).with_name('runtime_candidate.py'))
subject = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(subject)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identity(path):
    return {'bytes': path.stat().st_size, 'sha256': sha(path)}


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, allow_nan=False), encoding='utf-8')


def installed(tmp_path):
    model, runtime = tmp_path/'model', tmp_path/'runtime'
    model.mkdir(); runtime.mkdir()
    files = {'checkpoint': b'model_checkpoint_path: "model"\n',
             'model.index': b'synthetic index', 'model.data-00000-of-00001': b'synthetic weights',
             'model.meta': b'Never import this graph.'}
    for name, data in files.items():
        (model/name).write_bytes(data)
    (model/'provenance').mkdir()
    provenance = Path(__file__).parents[1]/'spleeter-evaluation-candidate'/'provenance'
    for path in provenance.iterdir():
        if path.is_file(): (model/'provenance'/path.name).write_bytes(path.read_bytes())
    acquisition = {'schema': 'djai.spleeter-acquisition.v1', 'status': 'installed',
        'official_archive_verified': True,
        'publisher_archive_url': 'https://github.com/deezer/spleeter/releases/download/v1.4.0/4stems.tar.gz',
        'archive': {'bytes': subject.ARCHIVE_BYTES, 'sha256': subject.ARCHIVE_SHA256},
        'files': {name: identity(model/name) for name in files},
        'provenance': {p.name: identity(p) for p in (model/'provenance').iterdir()}}
    write(model/'install-manifest.json', acquisition)
    for name in ('python', 'isolated_worker.py', '4stems.json', 'package-code.py', 'tensorflow-native.bin'):
        (runtime/name).write_bytes(b'explicit fake runtime; never executed')
    receipt = {'schema_version': 'spleeter-isolated-runtime-v1', 'device': 'cpu',
        'python_version': '3.11', 'interpreter': 'python', 'worker': 'isolated_worker.py',
        'configuration': '4stems.json', 'inventory_complete': True,
        'packages': {'spleeter': '2.4.2', 'tensorflow': '2.12.1', 'numpy': '1.24.3',
                     'tensorflow-io-gcs-filesystem': '0.32.0'},
        'files': {p.name: identity(p) for p in runtime.iterdir()}}
    write(runtime/'runtime-manifest.json', receipt)
    return model, runtime


def selection(tmp_path):
    model, runtime = installed(tmp_path)
    return subject.installed_selection(model, runtime)


def publication(tmp_path):
    selected = selection(tmp_path)
    source = tmp_path/'unchanged-original.dat'
    source.write_bytes(b'explicit synthetic source; no actual media decoding')
    output = tmp_path/'owned-job'; output.mkdir()
    (output/'canonical.wav').write_bytes(b'synthetic canonical audio boundary')
    frames = 4096
    stems = []
    for name in subject.NAMES:
        path = output/(name+'.wav'); path.write_bytes(b'synthetic audio boundary '+name.encode())
        stems.append({'name': name, 'path': str(path), 'sha256': sha(path), 'frames': frames,
            'sample_rate_hz': 44100, 'channels': 2, 'time_origin_seconds': 0,
            'sample_peak': .2, 'normalization_applied': False})
    record = {'status': 'complete', 'source': str(source), 'source_sha256': sha(source),
        'canonical_frames': frames, 'duration_seconds': frames/44100,
        'canonical_path': str(output/'canonical.wav'), 'canonical_sha256': sha(output/'canonical.wav'),
        'model': selected['model'], 'runtime': selected['runtime'],
        'configuration': deepcopy(subject.CONFIGURATION), 'stems': stems,
        'reconstruction_relative_rms': .2, 'outside_model_band': 'unknown',
        'implementation_fingerprint': 'a'*64, 'result_path': str(output/'separation.json')}
    write(output/'separation.json', record)
    observed = []
    def scan(path):
        observed.append(Path(path))
        return {'frames': frames, 'sample_rate_hz': 44100, 'channels': 2,
                'subtype': 'FLOAT', 'finite': True, 'sample_peak': .2}
    return selected, source, output, record, observed, scan


def validate(data, scanner=None):
    selected, source, output, record, observed, scan = data
    return subject.validate_publication(record, source_path=source, selection=selected,
                                        output_root=output, scan_audio=scanner or scan)


def test_absent_receipts_are_unavailable_without_runtime_import(tmp_path, monkeypatch):
    import builtins
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        if name.split('.')[0] in {'tensorflow', 'numpy', 'spleeter'}:
            pytest.fail('Primary discovery imported incompatible model runtime.')
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guarded)
    assert subject.installed_selection(tmp_path/'absent-model', tmp_path/'absent-runtime') is None


def test_valid_selection_binds_all_checkpoint_notices_runtime_and_receipts(tmp_path):
    model, runtime = installed(tmp_path)
    value = subject.installed_selection(model, runtime)
    assert value['selection'] == 'spleeter-4stems-isolated-cpu'
    assert value['model']['sha256'] == subject.ARCHIVE_SHA256
    assert set(value['model']['sources']) == set(subject.NAMES)
    assert value['runtime']['packages']['numpy'] == '1.24.3'
    paths = {Path(row['path']) for row in value['local_assets']}
    assert paths == {p.resolve() for root in (model, runtime) for p in root.rglob('*') if p.is_file()}
    subject.assert_frozen(value)


@pytest.mark.parametrize('damage', ['missing_weight', 'weight_hash', 'notice_hash', 'runtime_hash',
                                  'numpy2', 'gpu', 'incomplete_inventory', 'manifest_redirect',
                                  'unrecorded_runtime', 'unapproved_model_file', 'pointer_escape', 'oversized_json'])
def test_existing_damaged_install_never_becomes_available(tmp_path, damage):
    model, runtime = installed(tmp_path)
    if damage == 'missing_weight': (model/'model.index').unlink()
    elif damage == 'weight_hash': (model/'model.data-00000-of-00001').write_bytes(b'changed')
    elif damage == 'notice_hash': (model/'provenance/NOTICE.md').write_bytes(b'changed')
    elif damage == 'runtime_hash': (runtime/'tensorflow-native.bin').write_bytes(b'changed')
    elif damage == 'unrecorded_runtime': (runtime/'unrecorded-native.bin').write_bytes(b'executable dependency')
    elif damage == 'unapproved_model_file': (model/'unexpected-script.py').write_bytes(b'executable dependency')
    elif damage == 'pointer_escape':
        (model/'checkpoint').write_bytes(b'model_checkpoint_path: "../outside"\n')
        path = model/'install-manifest.json'
        receipt = json.loads(path.read_text()); receipt['files']['checkpoint'] = identity(model/'checkpoint')
        write(path, receipt)
    elif damage == 'oversized_json': (runtime/'runtime-manifest.json').write_bytes(b' '*(subject.MAX_JSON_BYTES+1))
    else:
        path = runtime/'runtime-manifest.json'
        value = json.loads(path.read_text())
        if damage == 'numpy2': value['packages']['numpy'] = '2.2.6'
        elif damage == 'gpu': value['device'] = 'cuda'
        elif damage == 'incomplete_inventory': value['inventory_complete'] = False
        else: value['interpreter'] = '../outside-python'
        write(path, value)
    with pytest.raises(ValueError): subject.installed_selection(model, runtime)


def test_provider_returns_only_frozen_directory_and_refuses_transport(tmp_path):
    selected = selection(tmp_path)
    provider = subject.InstalledOnlyProvider(selected)
    assert Path(provider.get('4stems')) == tmp_path/'model'
    with pytest.raises(ValueError): provider.get('2stems')
    with pytest.raises(RuntimeError, match='disabled|offline|installed'): provider.download('4stems', 'anywhere')
    (tmp_path/'model/model.index').write_bytes(b'changed')
    with pytest.raises(ValueError): provider.get('4stems')


def test_existing_supervisor_receives_one_remaining_allowance_and_fixed_json_boundary(tmp_path):
    selected = selection(tmp_path)
    source = tmp_path/'source'; source.write_bytes(b'unchanged')
    captured = []
    def supervisor(path, root, **kwargs):
        captured.append((path, root, kwargs)); return {'status': 'test-boundary'}
    result = subject.separate_installed(source, tmp_path/'out', selection=selected,
        timeout_seconds=37.25, memory_mib=3072, supervisor=supervisor)
    assert result == {'status': 'test-boundary'} and len(captured) == 1
    path, root, kwargs = captured[0]
    assert path == source.resolve() and root == (tmp_path/'out').resolve()
    assert kwargs['module'] == 'djai.spleeter_worker' and kwargs['result_name'] == 'separation.json'
    assert kwargs['timeout_seconds'] == 37.25 and kwargs['memory_mib'] == 3072
    assert kwargs['parameters']['selection'] == selected
    assert kwargs['parameters']['configuration'] == subject.CONFIGURATION


@pytest.mark.parametrize('target', ['source', 'runtime'])
def test_supervisor_return_cannot_hide_changed_input_identity(tmp_path, target):
    selected = selection(tmp_path)
    source = tmp_path/'source'; source.write_bytes(b'unchanged')
    def supervisor(*args, **kwargs):
        path = source if target == 'source' else tmp_path/'runtime/isolated_worker.py'
        path.write_bytes(b'changed during existing supervisor boundary')
        return {'status': 'test-boundary'}
    with pytest.raises(ValueError):
        subject.separate_installed(source, tmp_path/'out', selection=selected,
            timeout_seconds=37.25, memory_mib=3072, supervisor=supervisor)


def test_supervisor_fatal_identity_is_preserved_without_retry(tmp_path):
    class FatalSupervisorError(RuntimeError): pass
    failure = FatalSupervisorError('explicit synthetic fatal class identity')
    selected = selection(tmp_path)
    source = tmp_path/'source'; source.write_bytes(b'unchanged')
    calls = []
    def supervisor(*args, **kwargs):
        calls.append(1); raise failure
    with pytest.raises(FatalSupervisorError) as raised:
        subject.separate_installed(source, tmp_path/'out', selection=selected,
            timeout_seconds=37.25, memory_mib=3072, supervisor=supervisor)
    assert raised.value is failure and calls == [1]


@pytest.mark.parametrize('timeout,memory', [(601,3072),(float('nan'),3072),(True,3072),(30,3073)])
def test_invalid_resource_allowance_cannot_launch(tmp_path, timeout, memory):
    selected = selection(tmp_path)
    source = tmp_path/'source'; source.write_bytes(b'unchanged')
    with pytest.raises(ValueError):
        subject.separate_installed(source, tmp_path/'out', selection=selected, timeout_seconds=timeout,
            memory_mib=memory, supervisor=lambda *a, **k: pytest.fail('Invalid launch.'))


def test_finite_four_stem_publication_retains_nonzero_residual_and_unknown_band(tmp_path):
    data = publication(tmp_path)
    closure = validate(data)
    assert set(data[4]) == {data[2]/name for name in ('canonical.wav','drums.wav','bass.wav','other.wav','vocals.wav')}
    paths = {Path(row['path']) for row in closure['dependencies']}
    assert {data[1], data[2]/'separation.json', *data[4]} <= paths
    assert {Path(row['path']) for row in data[0]['local_assets']} <= paths
    assert data[3]['reconstruction_relative_rms'] == .2
    assert closure['outside_model_band'] == 'unknown'
    assert closure['separation_accuracy_verified'] is False


@pytest.mark.parametrize('damage', ['duplicate_name','outside_path','normalization','wrong_frames',
                                  'wrong_rate','wrong_channels','invented_full_band'])
def test_invalid_publication_geometry_or_claim_rejected(tmp_path, damage):
    data = publication(tmp_path); record = data[3]; row = record['stems'][0]
    if damage == 'duplicate_name': row['name'] = 'vocals'
    elif damage == 'outside_path': row['path'] = str(data[1])
    elif damage == 'normalization': row['normalization_applied'] = True
    elif damage == 'wrong_frames': row['frames'] -= 1
    elif damage == 'wrong_rate': row['sample_rate_hz'] = 48000
    elif damage == 'wrong_channels': row['channels'] = 1
    else: record['outside_model_band'] = 'verified_instrumental'
    write(Path(record['result_path']), record)
    with pytest.raises(ValueError): validate(data)


@pytest.mark.parametrize('observation', [{'finite': False}, {'frames': 4095}, {'subtype': 'PCM_16'}])
def test_actual_scanner_disagreement_rejects_metadata_success(tmp_path, observation):
    data = publication(tmp_path)
    def damaged(path): return dict(data[5](path), **observation)
    with pytest.raises(ValueError): validate(data, damaged)


@pytest.mark.parametrize('target', ['source','weights','runtime','stem','publication'])
def test_audio_observer_late_mutation_cannot_escape_final_authorities(tmp_path, target):
    data = publication(tmp_path)
    paths = {'source': data[1], 'weights': tmp_path/'model/model.index',
             'runtime': tmp_path/'runtime/isolated_worker.py', 'stem': data[2]/'drums.wav',
             'publication': Path(data[3]['result_path'])}
    def mutate(path):
        result = data[5](path)
        if len(data[4]) == 5: paths[target].write_bytes(b'late mutation by executable observer')
        return result
    with pytest.raises(ValueError): validate(data, mutate)
