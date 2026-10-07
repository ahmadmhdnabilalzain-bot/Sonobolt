"""Original empty stdlib files remain dependencies, never invented nonempty bytes.

Use actual tiny physical fixture files and genuine selection/publication APIs.
No interpreter, audio decoder, installer, package or model runtime is executed.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


fixtures = load('_empty_stdlib_original_external_fixtures', 'test_external_assets.py')
subject = fixtures.subject
extension = fixtures.extension
helper = fixtures.fixture
EMPTY_SHA256 = 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'


def installed(tmp_path):
    model, runtime, receipt, assets = fixtures.installed(tmp_path)
    row = next(item for item in assets if item['role'] == 'stdlib')
    Path(row['path']).write_bytes(b'')
    row.update(bytes=0, sha256=EMPTY_SHA256)
    helper.write(runtime/'runtime-manifest.json', receipt)
    return model, runtime, receipt, assets, row


def test_declared_empty_stdlib_is_verified_as_original_file(tmp_path):
    model, runtime, receipt, assets, row = installed(tmp_path)
    before = deepcopy(receipt)
    actual = extension.validate_external_assets(receipt, runtime_root=runtime, model_root=model)
    assert len(actual) == len(assets)
    observed = next(item for item in actual if item['path'] == row['path'])
    assert observed == {'path': row['path'], 'bytes': 0, 'sha256': EMPTY_SHA256}
    assert receipt == before and Path(row['path']).read_bytes() == b''


def test_genuine_installed_selection_retains_empty_stdlib_original_identity(tmp_path):
    model, runtime, receipt, assets, row = installed(tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    selected = subject.installed_selection(model, runtime)
    assert selected['runtime'] == receipt
    observed = next(item for item in selected['local_assets'] if item['path'] == row['path'])
    assert observed['bytes'] == 0 and observed['sha256'] == EMPTY_SHA256
    assert {item['path'] for item in assets} <= {item['path'] for item in selected['local_assets']}
    subject.assert_frozen(selected)
    assert before == {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}


@pytest.mark.parametrize('damage', ['missing', 'wrong-hash', 'nonempty', 'negative', 'boolean',
    'float', 'wrong-role', 'duplicate-path', 'hardlink', 'symlink', 'inside-runtime', 'inside-model'])
def test_empty_stdlib_does_not_relax_identity_type_or_physical_path_rules(tmp_path, damage):
    model, runtime, receipt, assets, row = installed(tmp_path)
    path = Path(row['path'])
    if damage == 'missing': path.unlink()
    elif damage == 'wrong-hash': row['sha256'] = '0'*64
    elif damage == 'nonempty': path.write_bytes(b'not original empty bytes')
    elif damage == 'negative': row['bytes'] = -1
    elif damage == 'boolean': row['bytes'] = False
    elif damage == 'float': row['bytes'] = 0.0
    elif damage == 'wrong-role': row['role'] = 'unreviewed-empty-dependency'
    elif damage == 'duplicate-path': assets.append(deepcopy(row))
    elif damage == 'hardlink':
        alias = path.with_name('same-empty-file')
        alias.hardlink_to(path)
        assets.append(dict(row, path=str(alias.resolve())))
    elif damage == 'symlink':
        alias = path.with_name('linked-empty-file')
        alias.symlink_to(path)
        row['path'] = str(alias.absolute())
    else:
        path = (runtime if damage == 'inside-runtime' else model)/'empty-unowned-member'
        path.write_bytes(b'')
        row['path'] = str(path.resolve())
    helper.write(runtime/'runtime-manifest.json', receipt)
    with pytest.raises(ValueError):
        extension.validate_external_assets(receipt, runtime_root=runtime, model_root=model)


@pytest.mark.parametrize('role', ['base-interpreter', 'native-library'])
def test_empty_base_interpreter_or_native_library_stays_invalid(tmp_path, role):
    model, runtime, receipt, assets = fixtures.installed(tmp_path)
    row = next(item for item in assets if item['role'] == role)
    Path(row['path']).write_bytes(b'')
    row.update(bytes=0, sha256=EMPTY_SHA256)
    helper.write(runtime/'runtime-manifest.json', receipt)
    with pytest.raises(ValueError):
        subject.installed_selection(model, runtime)


def test_empty_retained_wheel_stays_invalid(tmp_path):
    model, runtime, receipt, assets = fixtures.installed(tmp_path)
    wheel = next(iter(receipt['wheel_provenance']['wheels'].values()))
    wheel.update(bytes=0, sha256=EMPTY_SHA256)
    helper.write(runtime/'runtime-manifest.json', receipt)
    with pytest.raises(ValueError):
        subject.installed_selection(model, runtime)


@pytest.mark.parametrize('member', ['model.index', 'model.data-00000-of-00001', 'model.meta'])
def test_empty_checkpoint_asset_stays_invalid_even_with_matching_empty_hash(tmp_path, member):
    model, runtime, receipt, assets = fixtures.installed(tmp_path)
    (model/member).write_bytes(b'')
    acquisition = json.loads((model/'install-manifest.json').read_text())
    acquisition['files'][member] = {'bytes': 0, 'sha256': EMPTY_SHA256}
    helper.write(model/'install-manifest.json', acquisition)
    with pytest.raises(ValueError):
        subject.installed_selection(model, runtime)


@pytest.mark.parametrize('boundary', ['frozen-check', 'provider', 'supervisor'])
def test_selected_empty_stdlib_cannot_change_after_original_selection(tmp_path, boundary):
    model, runtime, _, _, row = installed(tmp_path)
    selected = subject.installed_selection(model, runtime)
    def damage(): Path(row['path']).write_bytes(b'changed after original empty selection')
    if boundary == 'frozen-check':
        damage()
        with pytest.raises(ValueError): subject.assert_frozen(selected)
    elif boundary == 'provider':
        provider = subject.InstalledOnlyProvider(selected)
        damage()
        with pytest.raises(ValueError): provider.get('4stems')
    else:
        source = tmp_path/'source'
        source.write_bytes(b'explicit untouched source')
        calls = []
        def supervisor(*args, **kwargs):
            calls.append(1)
            damage()
            return {'status': 'synthetic-boundary'}
        with pytest.raises(ValueError):
            subject.separate_installed(source, tmp_path/'output', selection=selected,
                timeout_seconds=17, memory_mib=3072, supervisor=supervisor)
        assert calls == [1]


def publication(tmp_path):
    selected, source, output, record, observed, scan, assets = fixtures.external_publication(tmp_path)
    row = next(item for item in assets if item['role'] == 'stdlib')
    Path(row['path']).write_bytes(b'')
    row.update(bytes=0, sha256=EMPTY_SHA256)
    runtime = Path(selected['runtime_root'])
    receipt = json.loads((runtime/'runtime-manifest.json').read_text())
    receipt['external_assets'] = assets
    helper.write(runtime/'runtime-manifest.json', receipt)
    selected = subject.installed_selection(selected['model_root'], selected['runtime_root'])
    record['runtime'] = selected['runtime']
    helper.write(output/'separation.json', record)
    return selected, source, output, record, observed, scan, row


def test_real_publication_closure_preserves_empty_stdlib_dependency(tmp_path):
    selected, source, output, record, _, scan, row = publication(tmp_path)
    result = subject.validate_publication(record, source_path=source, selection=selected,
        output_root=output, scan_audio=scan)
    dependency = next(item for item in result['dependencies'] if item['path'] == row['path'])
    assert dependency['bytes'] == 0 and dependency['sha256'] == EMPTY_SHA256


def test_last_audio_observer_cannot_mutate_empty_stdlib_and_publish_success(tmp_path):
    selected, source, output, record, observed, scan, row = publication(tmp_path)
    def mutate(path):
        actual = scan(path)
        if len(observed) == 5: Path(row['path']).write_bytes(b'late change after empty dependency scan')
        return actual
    with pytest.raises(ValueError):
        subject.validate_publication(record, source_path=source, selection=selected,
            output_root=output, scan_audio=mutate)
