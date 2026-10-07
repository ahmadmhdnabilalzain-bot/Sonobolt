"""SHA-locked synthetic setuptools ZIP and prefix; no installer or model imports.

The real environment producer is called. Only tiny owned fixture bytes are used.
These tests distinguish installed distributions from wheel-owned vendored files.
"""
from copy import deepcopy
import hashlib
import importlib.util
import io
from pathlib import Path
import sys
import zipfile

import pytest


SPEC = importlib.util.spec_from_file_location('vendored_metadata_original_fixtures',
    Path(__file__).with_name('test_environment_contract.py'))
fixtures = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = fixtures
SPEC.loader.exec_module(fixtures)
subject = fixtures.subject
SITE = 'lib/python3.11/site-packages/'
OWNER = 'setuptools-84.0.0-py3-none-any.whl'
VENDOR = 'setuptools/_vendor/'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def metadata(name, version):
    return f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n'.encode()


def archive(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as target:
        for name, raw in entries:
            target.writestr(name, raw)
    return buffer.getvalue()


def case(tmp_path, entries=None):
    root, _, _, assets = fixtures.runtime_fixture(tmp_path)
    report, blobs = fixtures.report_fixture()
    rows = {
        'setuptools-84.0.0.dist-info/METADATA': metadata('setuptools', '84.0.0'),
        'setuptools-84.0.0.dist-info/licenses/LICENSE': b'original synthetic owner notice',
        VENDOR+'packaging-26.0.dist-info/METADATA': metadata('packaging', '26.0'),
        VENDOR+'jaraco_context-6.1.0.dist-info/METADATA': metadata('jaraco.context', '6.1.0'),
        VENDOR+'tomli-2.4.0.dist-info/METADATA': metadata('tomli', '2.4.0'),
        VENDOR+'packaging/__init__.py': b'# original synthetic vendored module; never imported',
        VENDOR+'packaging-26.0.dist-info/licenses/LICENSE': b'original synthetic vendor notice',
    }
    raw = archive(list(rows.items()) if entries is None else entries)
    blobs[OWNER] = raw
    blobs['packaging-24.2-py3-none-any.whl'] = b'opaque synthetic top-level packaging wheel'
    for name, version, filename in [('setuptools', '84.0.0', OWNER),
            ('packaging', '24.2', 'packaging-24.2-py3-none-any.whl')]:
        report['install'].append({'metadata': {'name': name, 'version': version},
            'is_direct': False, 'is_yanked': False, 'requested': False,
            'download_info': {'url': 'https://files.pythonhosted.org/packages/fixture/'+filename,
                'archive_info': {'hashes': {'sha256': sha(blobs[filename])}}}})
    reviewed = subject.review_report(report)
    wheel_root = tmp_path/'wheelhouse'
    wheel_root.mkdir()
    for filename, content in blobs.items():
        (wheel_root/filename).write_bytes(content)
    wheels = subject.verify_wheels(wheel_root, reviewed)
    for name, content in rows.items():
        path = root/SITE/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    path = root/SITE/'packaging-24.2.dist-info/METADATA'
    path.parent.mkdir(parents=True)
    path.write_bytes(metadata('packaging', '24.2'))
    members = {SITE+name: {'wheel_member': name, 'bytes': len(content), 'sha256': sha(content)}
        for name, content in rows.items() if name.startswith(VENDOR) and name.endswith('.dist-info/METADATA')}
    context = {'schema': 'djai.spleeter-vendored-metadata.v1', 'owner': 'setuptools', 'version': '84.0.0',
        'wheel': {'path': str((wheel_root/OWNER).resolve()), 'filename': OWNER, **deepcopy(wheels['wheels'][OWNER])},
        'members': members}
    return root, reviewed, wheels, assets, wheel_root/OWNER, context


def inventory(data, context=None):
    root, reviewed, wheels, assets, _, expected = data
    return subject.inventory_runtime(root, reviewed=reviewed, wheel_receipt=wheels,
        external_assets=assets, vendored_metadata=expected if context is None else context)


def test_context_binds_original_owner_wheel_and_every_vendor_metadata_member(tmp_path):
    data = case(tmp_path)
    before = data[4].read_bytes()
    result = subject.vendored_metadata_context(data[4], wheel_receipt=data[2])
    assert result == data[5]
    assert data[4].read_bytes() == before


def test_inventory_preserves_vendor_bytes_without_installing_vendor_versions(tmp_path):
    data = case(tmp_path)
    root, reviewed, wheels, _, _, context = data
    manifest = inventory(data)
    assert manifest['packages'] == reviewed['packages'] == wheels['packages']
    assert manifest['packages']['packaging'] == '24.2'
    assert 'jaraco-context' not in manifest['packages'] and 'tomli' not in manifest['packages']
    assert manifest['vendored_metadata'] == context
    assert manifest['wheel_provenance'] == wheels
    for name, row in context['members'].items():
        assert manifest['files'][name] == {'bytes': row['bytes'], 'sha256': row['sha256']}
        assert sha((root/name).read_bytes()) == row['sha256']
    notice = SITE+VENDOR+'packaging-26.0.dist-info/licenses/LICENSE'
    assert notice in manifest['files']
    subject.verify_runtime(root, manifest)


def test_legacy_unvendored_inventory_shape_remains_unchanged(tmp_path):
    data = fixtures.runtime_fixture(tmp_path)
    assert fixtures.inventory(data) == fixtures.expected_runtime(data)


@pytest.mark.parametrize('damage', ['missing', 'changed', 'foreign-owner', 'deeper', 'top-version', 'linked'])
def test_runtime_rejects_unproven_vendor_or_changed_installed_metadata(tmp_path, damage):
    data = case(tmp_path)
    root, _, _, _, _, context = data
    path = root/next(iter(context['members']))
    if damage == 'missing':
        path.unlink()
    elif damage == 'changed':
        path.write_bytes(metadata('packaging', '999'))
    elif damage == 'foreign-owner':
        path = root/SITE/'unrelated/_vendor/foreign-1.0.dist-info/METADATA'
        path.parent.mkdir(parents=True)
        path.write_bytes(metadata('foreign', '1.0'))
    elif damage == 'deeper':
        path = root/SITE/VENDOR/'nested/deep-1.0.dist-info/METADATA'
        path.parent.mkdir(parents=True)
        path.write_bytes(metadata('deep', '1.0'))
    elif damage == 'top-version':
        (root/SITE/'setuptools-84.0.0.dist-info/METADATA').write_bytes(metadata('setuptools', '85.0.0'))
    else:
        other = tmp_path/'external-metadata'
        path.rename(other)
        path.symlink_to(other)
    with pytest.raises(ValueError):
        inventory(data)


@pytest.mark.parametrize('damage', ['owner', 'version', 'wheel-sha', 'wheel-size', 'member-sha',
    'member-size', 'missing-member', 'extra-member', 'unsafe-member', 'wheel-row', 'missing-owner'])
def test_inventory_rejects_mutated_or_incomplete_context_authority(tmp_path, damage):
    data = case(tmp_path)
    context = deepcopy(data[5])
    first = next(iter(context['members']))
    if damage == 'owner': context['owner'] = 'packaging'
    elif damage == 'version': context['version'] = '85.0.0'
    elif damage == 'wheel-sha': context['wheel']['sha256'] = '0'*64
    elif damage == 'wheel-size': context['wheel']['bytes'] += 1
    elif damage == 'member-sha': context['members'][first]['sha256'] = '0'*64
    elif damage == 'member-size': context['members'][first]['bytes'] += 1
    elif damage == 'missing-member': context['members'].pop(first)
    elif damage == 'extra-member': context['members'][SITE+VENDOR+'fake-1.0.dist-info/METADATA'] = context['members'][first].copy()
    elif damage == 'unsafe-member': context['members'][first]['wheel_member'] = '../'+context['members'][first]['wheel_member']
    elif damage == 'wheel-row': context['wheel']['url'] = 'https://files.pythonhosted.org/packages/foreign/'+OWNER
    else: del context['owner']
    with pytest.raises(ValueError):
        inventory(data, context)


@pytest.mark.parametrize('damage', ['parent', 'absolute', 'backslash', 'duplicate', 'deeper-metadata',
    'foreign-metadata', 'owner-mismatch', 'oversized-metadata'])
def test_context_rejects_unsafe_or_unsupported_original_zip_members(tmp_path, damage):
    entries = [('setuptools-84.0.0.dist-info/METADATA', metadata('setuptools', '84.0.0')),
        (VENDOR+'tomli-2.4.0.dist-info/METADATA', metadata('tomli', '2.4.0'))]
    if damage == 'parent': entries.append(('../escape', b'unsafe'))
    elif damage == 'absolute': entries.append(('/escape', b'unsafe'))
    elif damage == 'backslash': entries.append(('setuptools\\escape', b'unsafe'))
    elif damage == 'duplicate': entries.append(entries[1])
    elif damage == 'deeper-metadata': entries.append((VENDOR+'nested/deep-1.0.dist-info/METADATA', metadata('deep', '1.0')))
    elif damage == 'foreign-metadata': entries.append(('other/_vendor/foreign-1.0.dist-info/METADATA', metadata('foreign', '1.0')))
    elif damage == 'owner-mismatch': entries[0] = (entries[0][0], metadata('setuptools', '85.0.0'))
    else: entries[1] = (entries[1][0], b'x'*(1024*1024+1))
    data = case(tmp_path, entries)
    with pytest.raises(ValueError):
        subject.vendored_metadata_context(data[4], wheel_receipt=data[2])


def test_changed_wheel_is_rejected_before_any_zip_open(tmp_path, monkeypatch):
    data = case(tmp_path)
    data[4].write_bytes(b'changed untrusted nonzip')
    calls = []
    def forbidden(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError('ZIP reader opened before original wheel identity check')
    monkeypatch.setattr(zipfile, 'ZipFile', forbidden)
    with pytest.raises(ValueError):
        subject.vendored_metadata_context(data[4], wheel_receipt=data[2])
    assert calls == []


@pytest.mark.parametrize('damage', ['wheel', 'vendor', 'context', 'saved-context'])
def test_verify_rechecks_original_wheel_prefix_and_saved_context(tmp_path, damage):
    data = case(tmp_path)
    manifest = inventory(data)
    frozen = deepcopy(manifest)
    if damage == 'wheel': data[4].write_bytes(b'changed original wheel')
    elif damage == 'vendor':
        (data[0]/next(iter(data[5]['members']))).write_bytes(metadata('packaging', '999'))
    elif damage == 'context': manifest['vendored_metadata']['members'].clear()
    else:
        saved = deepcopy(manifest)
        saved['vendored_metadata']['version'] = '999'
        (data[0]/'runtime-manifest.json').write_bytes(fixtures.canonical(saved))
    with pytest.raises(ValueError):
        subject.verify_runtime(data[0], manifest)
    if damage != 'context': assert manifest == frozen


def test_context_rejects_linked_original_owner_wheel(tmp_path):
    data = case(tmp_path)
    physical = tmp_path/'original-owner.whl'
    data[4].rename(physical)
    data[4].symlink_to(physical)
    with pytest.raises(ValueError):
        subject.vendored_metadata_context(data[4], wheel_receipt=data[2])
