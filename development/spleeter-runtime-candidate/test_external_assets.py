"""Tiny actual-file dependency tests, with synthetic executable bytes only.

These exercise the existing runtime public routes, not a substituted selector.
The external-contract seam is still an explicit stub before actual RED.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixture = load('_external_asset_fixture', 'test_runtime_contract.py')
subject = fixture.subject
extension = load('_external_asset_red_contract', 'external_contract.py')


def enlarge(model, runtime, tmp_path):
    base = tmp_path/'base'; base.mkdir()
    assets = []
    for name, role in [('python', 'base-interpreter'), ('os.py', 'stdlib'),
                       ('libpython.so', 'native-library')]:
        path = base/name
        path.write_bytes(('synthetic external '+role).encode())
        assets.append({'path': str(path.resolve()), **fixture.identity(path), 'role': role})
    receipt_path = runtime/'runtime-manifest.json'
    receipt = json.loads(receipt_path.read_text())
    receipt.update(external_assets=assets, external_scope=extension.SCOPE,
                   wheel_provenance={'schema': 'djai.spleeter-wheelhouse.v1',
                     'report_sha256': 'a'*64, 'packages': deepcopy(receipt['packages']),
                     'wheels': {'synthetic-1.0-py3-none-any.whl': {'name': 'synthetic',
                       'version': '1.0', 'url': 'https://files.pythonhosted.org/synthetic.whl',
                       'sha256': 'b'*64, 'bytes': 32}}})
    fixture.write(receipt_path,receipt)
    return receipt, assets


def installed(tmp_path):
    model,runtime = fixture.installed(tmp_path)
    receipt,assets = enlarge(model,runtime,tmp_path)
    return model,runtime,receipt,assets


def test_explicit_extension_helper_requires_actual_frozen_files(tmp_path):
    model,runtime,receipt,assets = installed(tmp_path)
    result = extension.validate_external_assets(receipt,runtime_root=runtime,model_root=model)
    assert {row['path'] for row in result} == {row['path'] for row in assets}
    assert all(row['sha256'] == fixture.sha(Path(row['path'])) for row in result)


def test_valid_enlarged_selection_retains_external_original_identities(tmp_path):
    model,runtime,receipt,assets = installed(tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    selected = subject.installed_selection(model,runtime)
    assert selected['runtime'] == receipt
    identities = {row['path']: row for row in selected['local_assets']}
    for row in assets:
        assert identities[row['path']]['bytes'] == row['bytes']
        assert identities[row['path']]['sha256'] == row['sha256']
    subject.assert_frozen(selected)
    assert before == {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}


@pytest.mark.parametrize('damage', ['missing-file', 'changed-bytes', 'wrong-hash',
    'wrong-size', 'boolean-size', 'relative-path', 'inside-runtime', 'inside-model',
    'duplicate-path', 'hardlink-alias', 'linked-path', 'missing-role', 'unknown-role',
    'nonliteral-scope', 'empty-assets', 'malformed-row', 'missing-assets', 'missing-scope',
    'missing-wheel-provenance'])
def test_existing_external_damage_is_fatal_before_model_selection(tmp_path, damage):
    model,runtime,receipt,assets = installed(tmp_path)
    row = assets[0]
    if damage == 'missing-file': Path(row['path']).unlink()
    elif damage == 'changed-bytes': Path(row['path']).write_bytes(b'changed external dependency')
    elif damage == 'wrong-hash': row['sha256'] = 'c'*64
    elif damage == 'wrong-size': row['bytes'] += 1
    elif damage == 'boolean-size': row['bytes'] = True
    elif damage == 'relative-path': row['path'] = 'base/python'
    elif damage in {'inside-runtime','inside-model'}:
        path = runtime/'python' if damage == 'inside-runtime' else model/'model.index'
        row.update(path=str(path.resolve()), **fixture.identity(path))
    elif damage == 'duplicate-path': assets.append(deepcopy(row))
    elif damage == 'hardlink-alias':
        alias = tmp_path/'base/python-alias'; alias.hardlink_to(Path(row['path']))
        assets.append({'path': str(alias.resolve()), **fixture.identity(alias), 'role': 'stdlib'})
    elif damage == 'linked-path':
        alias = tmp_path/'base/python-link'; alias.symlink_to(Path(row['path']))
        row['path'] = str(alias.absolute())
    elif damage == 'missing-role': assets.pop()
    elif damage == 'unknown-role': row['role'] = 'unverified-runtime-code'
    elif damage == 'nonliteral-scope': receipt['external_scope'] = 'all-dependencies-proven'
    elif damage == 'empty-assets': receipt['external_assets'] = []
    elif damage == 'malformed-row': assets[0] = 'not-an-identity'
    else: receipt.pop({'missing-assets':'external_assets','missing-scope':'external_scope',
                       'missing-wheel-provenance':'wheel_provenance'}[damage])
    fixture.write(runtime/'runtime-manifest.json',receipt)
    with pytest.raises(ValueError): subject.installed_selection(model,runtime)


@pytest.mark.parametrize('boundary', ['frozen-check', 'provider', 'supervisor'])
def test_selected_external_change_cannot_pass_existing_execution_boundary(tmp_path,boundary):
    model,runtime,_,assets = installed(tmp_path)
    selected = subject.installed_selection(model,runtime)
    def damage(): Path(assets[1]['path']).write_bytes(b'changed after selection')
    if boundary == 'frozen-check':
        damage()
        with pytest.raises(ValueError): subject.assert_frozen(selected)
    elif boundary == 'provider':
        provider = subject.InstalledOnlyProvider(selected); damage()
        with pytest.raises(ValueError): provider.get('4stems')
    else:
        source = tmp_path/'source'; source.write_bytes(b'synthetic untouched source')
        calls = []
        def supervisor(*args,**kwargs):
            calls.append(1); damage(); return {'status':'synthetic-boundary'}
        with pytest.raises(ValueError):
            subject.separate_installed(source,tmp_path/'output',selection=selected,
                timeout_seconds=17,memory_mib=3072,supervisor=supervisor)
        assert calls == [1]


def external_publication(tmp_path):
    selected,source,output,record,observed,scan = fixture.publication(tmp_path)
    _,assets = enlarge(Path(selected['model_root']),Path(selected['runtime_root']),tmp_path)
    selected = subject.installed_selection(selected['model_root'],selected['runtime_root'])
    record['runtime'] = selected['runtime']
    fixture.write(output/'separation.json',record)
    return selected,source,output,record,observed,scan,assets


def test_real_publication_closure_includes_declared_external_files(tmp_path):
    selected,source,output,record,_,scan,assets = external_publication(tmp_path)
    result = subject.validate_publication(record,source_path=source,selection=selected,
                                          output_root=output,scan_audio=scan)
    paths = {row['path'] for row in result['dependencies']}
    assert {row['path'] for row in assets} <= paths


def test_last_audio_observer_external_change_cannot_publish_success(tmp_path):
    selected,source,output,record,observed,scan,assets = external_publication(tmp_path)
    def mutating_scan(path):
        answer = scan(path)
        if len(observed) == 5: Path(assets[2]['path']).write_bytes(b'late native library change')
        return answer
    with pytest.raises(ValueError):
        subject.validate_publication(record,source_path=source,selection=selected,
                                     output_root=output,scan_audio=mutating_scan)
