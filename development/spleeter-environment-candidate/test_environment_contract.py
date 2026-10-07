"""Tiny synthetic report/wheel/runtime bytes; no pip, environment or imports.

The fake .whl files are opaque byte fixtures, never extracted or executed. These
tests establish inventory contracts only; actual package setup remains separate.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest


SPEC = importlib.util.spec_from_file_location('spleeter_environment_candidate',
                                             Path(__file__).with_name('environment_candidate.py'))
subject = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = subject
SPEC.loader.exec_module(subject)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def report_fixture():
    packages = {'numpy': '1.24.3', 'spleeter': '2.4.2', 'tensorflow': '2.12.1',
                'tensorflow-io-gcs-filesystem': '0.32.0', 'scipy': '1.15.3', 'synthetic-support': '1.0.0'}
    rows, blobs = [], {}
    for name, version in packages.items():
        filename = name.replace('-', '_')+'-'+version+'-py3-none-any.whl'
        data = ('synthetic opaque wheel: '+name+' '+version).encode()
        blobs[filename] = data
        rows.append({'metadata': {'name': name, 'version': version}, 'is_direct': False,
                     'is_yanked': False, 'requested': name in subject.PINNED_PACKAGES,
                     'download_info': {'url': 'https://files.pythonhosted.org/packages/fixture/'+filename,
                                       'archive_info': {'hashes': {'sha256': sha(data)}}}})
    return {'version': '1', 'pip_version': '25.0.1', 'install': rows,
            'environment': {'python_version': '3.11', 'python_full_version': '3.11.10',
                            'implementation_name': 'cpython', 'platform_system': 'Linux',
                            'platform_machine': 'x86_64', 'sys_platform': 'linux'}}, blobs


def reviewed_fixture():
    report, blobs = report_fixture()
    packages = {r['metadata']['name']: r['metadata']['version'] for r in report['install']}
    wheels = {}
    for row in report['install']:
        info = row['download_info']; filename = info['url'].rsplit('/', 1)[-1]
        wheels[filename] = {'name': row['metadata']['name'], 'version': row['metadata']['version'],
                            'url': info['url'], 'sha256': info['archive_info']['hashes']['sha256']}
    lines = [f"{w['name']}=={w['version']} --hash=sha256:{w['sha256']}" for w in wheels.values()]
    return {'schema': 'djai.spleeter-wheel-review.v1', 'report_sha256': sha(canonical(report)),
            'pip_version': report['pip_version'], 'environment': report['environment'],
            'packages': packages, 'wheels': wheels, 'requirements': '\n'.join(sorted(lines))+'\n'}, blobs


def wheel_receipt_fixture():
    reviewed, blobs = reviewed_fixture()
    return reviewed, {'schema': 'djai.spleeter-wheelhouse.v1',
                      'report_sha256': reviewed['report_sha256'], 'packages': reviewed['packages'],
                      'wheels': {name: dict(row, bytes=len(blobs[name]))
                                 for name, row in reviewed['wheels'].items()}}


def runtime_fixture(tmp_path):
    runtime = tmp_path/'isolated'
    runtime.mkdir()
    reviewed, wheels = wheel_receipt_fixture()
    files = {'bin/python': b'explicit fake copied interpreter; not executable',
             'isolated_worker.py': b'explicit fake worker; not executed',
             '4stems.json': b'{"sample_rate":44100}',
             'pyvenv.cfg': b'home = /reviewed/base/bin\ninclude-system-site-packages = false\nversion = 3.11.10\n'}
    for name, version in reviewed['packages'].items():
        prefix = 'lib/python3.11/site-packages/'+name.replace('-', '_')+'-'+version+'.dist-info/'
        files[prefix+'METADATA'] = f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n'.encode()
        files[prefix+'LICENSE'] = b'original synthetic distribution notice'
    for name, data in files.items():
        path = runtime/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
    external = tmp_path/'base'
    external.mkdir()
    assets = []
    for name, role in [('python', 'base-interpreter'), ('os.py', 'stdlib'), ('libpython.so', 'native-library')]:
        path = external/name; data = ('explicit fake external '+role).encode(); path.write_bytes(data)
        assets.append({'path': str(path.resolve()), 'bytes': len(data), 'sha256': sha(data), 'role': role})
    return runtime, reviewed, wheels, assets


def expected_runtime(data):
    root, reviewed, wheels, assets = data
    files = {p.relative_to(root).as_posix(): {'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes())}
             for p in root.rglob('*') if p.is_file()}
    return {'schema_version': 'spleeter-isolated-runtime-v1', 'device': 'cpu', 'python_version': '3.11',
            'interpreter': 'bin/python', 'worker': 'isolated_worker.py', 'configuration': '4stems.json',
            'inventory_complete': True, 'packages': reviewed['packages'], 'files': files,
            'external_assets': deepcopy(assets), 'external_scope': subject.EXTERNAL_SCOPE,
            'wheel_provenance': deepcopy(wheels)}


def inventory(data):
    root, reviewed, wheels, assets = data
    return subject.inventory_runtime(root, reviewed=reviewed, wheel_receipt=wheels, external_assets=assets)


def test_fixed_requirement_file_has_exact_isolated_core_pins():
    lines = [line for line in Path(__file__).with_name('requirements.in').read_text().splitlines()
             if line and not line.startswith('#')]
    assert set(lines) == {'numpy==1.24.3', 'scipy==1.15.3', 'spleeter==2.4.2', 'tensorflow==2.12.1',
                          'tensorflow-io-gcs-filesystem==0.32.0'}
    assert subject.PINNED_PACKAGES == dict(line.split('==') for line in lines)


def test_review_freezes_every_transitive_wheel_and_original_report():
    report, _ = report_fixture()
    before = deepcopy(report)
    result = subject.review_report(report)
    expected, _ = reviewed_fixture()
    assert result == expected
    assert 'synthetic-support==1.0.0 --hash=sha256:' in result['requirements']
    assert report == before


@pytest.mark.parametrize('damage', ['schema', 'python', 'platform', 'missing-core', 'wrong-core',
                                  'duplicate-name', 'missing-sha', 'bad-sha', 'direct', 'yanked',
                                  'source-archive', 'foreign-host', 'unsafe-name', 'gpu-package'])
def test_report_refuses_unsupported_or_unpinned_resolution(damage):
    report, _ = report_fixture()
    row = report['install'][0]
    if damage == 'schema': report['version'] = '2'
    elif damage == 'python': report['environment']['python_version'] = '3.12'
    elif damage == 'platform': report['environment']['platform_system'] = 'Windows'
    elif damage == 'missing-core': report['install'].pop(0)
    elif damage == 'wrong-core': row['metadata']['version'] = '2.2.6'
    elif damage == 'duplicate-name':
        duplicate = deepcopy(report['install'][3]); duplicate['metadata']['name'] = 'Tensorflow_Io_Gcs_Filesystem'
        report['install'].append(duplicate)
    elif damage == 'missing-sha': row['download_info']['archive_info']['hashes'].clear()
    elif damage == 'bad-sha': row['download_info']['archive_info']['hashes']['sha256'] = 'z'*64
    elif damage == 'direct': row['is_direct'] = True
    elif damage == 'yanked': row['is_yanked'] = True
    elif damage == 'source-archive': row['download_info']['url'] = row['download_info']['url'].replace('.whl', '.tar.gz')
    elif damage == 'foreign-host': row['download_info']['url'] = row['download_info']['url'].replace('files.pythonhosted.org', 'unreviewed.invalid')
    elif damage == 'unsafe-name': row['download_info']['url'] = 'https://files.pythonhosted.org/packages/%2e%2e%2fescape.whl'
    else:
        extra = deepcopy(row); extra['metadata'] = {'name': 'nvidia-cuda-runtime-cu12', 'version': '12.0'}
        extra['download_info']['url'] = 'https://files.pythonhosted.org/packages/nvidia_cuda_runtime_cu12-12.0-py3-none-any.whl'
        report['install'].append(extra)
    with pytest.raises(ValueError): subject.review_report(report)


def test_wheelhouse_binds_exact_actual_bytes_without_opening_as_code(tmp_path):
    reviewed, blobs = reviewed_fixture()
    for name, data in blobs.items(): (tmp_path/name).write_bytes(data)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    result = subject.verify_wheels(tmp_path, reviewed)
    _, expected = wheel_receipt_fixture()
    assert result == expected
    assert before == {p.name: p.read_bytes() for p in tmp_path.iterdir()}


@pytest.mark.parametrize('damage', ['missing', 'changed', 'extra', 'linked'])
def test_wheelhouse_refuses_missing_stale_extra_or_linked_wheels(tmp_path, damage):
    wheel_root = tmp_path/'wheels'; wheel_root.mkdir()
    reviewed, blobs = reviewed_fixture()
    for name, data in blobs.items(): (wheel_root/name).write_bytes(data)
    target = wheel_root/next(iter(blobs))
    if damage == 'missing': target.unlink()
    elif damage == 'changed': target.write_bytes(b'changed distribution bytes')
    elif damage == 'extra': (wheel_root/'unreviewed.whl').write_bytes(b'unreviewed')
    else:
        other = tmp_path/'external.whl'; target.rename(other); target.symlink_to(other)
    with pytest.raises(ValueError): subject.verify_wheels(wheel_root, reviewed)


def test_runtime_inventory_binds_notices_copied_interpreter_and_reviewed_externals(tmp_path):
    data = runtime_fixture(tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}
    result = inventory(data)
    assert result == expected_runtime(data)
    assert any(name.endswith('/LICENSE') for name in result['files'])
    assert {row['role'] for row in result['external_assets']} == {'base-interpreter', 'stdlib', 'native-library'}
    assert before == {p: p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}


@pytest.mark.parametrize('damage', ['interpreter', 'worker', 'configuration', 'system-packages',
                                  'wrong-metadata', 'missing-metadata', 'extra-package',
                                  'linked-member', 'stale-wheel-provenance', 'external-hash', 'missing-external-role'])
def test_runtime_inventory_refuses_incomplete_or_inconsistent_environment(tmp_path, damage):
    data = runtime_fixture(tmp_path); root, reviewed, wheels, assets = data
    if damage in {'interpreter', 'worker', 'configuration'}:
        (root/{'interpreter':'bin/python', 'worker':'isolated_worker.py', 'configuration':'4stems.json'}[damage]).unlink()
    elif damage == 'system-packages':
        cfg = root/'pyvenv.cfg'; cfg.write_bytes(cfg.read_bytes().replace(b'false', b'true'))
    elif damage == 'wrong-metadata':
        metadata = next(root.rglob('numpy-*.dist-info/METADATA'))
        metadata.write_bytes(metadata.read_bytes().replace(b'1.24.3', b'2.2.6'))
    elif damage == 'missing-metadata': next(root.rglob('numpy-*.dist-info/METADATA')).unlink()
    elif damage == 'extra-package':
        metadata = root/'lib/python3.11/site-packages/unreviewed-1.0.dist-info/METADATA'
        metadata.parent.mkdir(); metadata.write_bytes(b'Metadata-Version: 2.1\nName: unreviewed\nVersion: 1.0\n')
    elif damage == 'linked-member': (root/'linked-base').symlink_to(Path(assets[0]['path']).parent, target_is_directory=True)
    elif damage == 'stale-wheel-provenance': wheels['report_sha256'] = '0'*64
    elif damage == 'external-hash': Path(assets[1]['path']).write_bytes(b'changed original standard library')
    else: assets.pop()
    with pytest.raises(ValueError): inventory(data)


def test_runtime_recheck_accepts_unchanged_saved_original_manifest(tmp_path):
    data = runtime_fixture(tmp_path); root = data[0]; manifest = expected_runtime(data)
    (root/'runtime-manifest.json').write_bytes(canonical(manifest))
    assert subject.verify_runtime(root, manifest) is None


@pytest.mark.parametrize('damage', ['worker', 'notice', 'extra', 'external', 'saved-manifest'])
def test_runtime_recheck_refuses_stale_prefix_or_external_authority(tmp_path, damage):
    data = runtime_fixture(tmp_path); root = data[0]; manifest = expected_runtime(data)
    saved = root/'runtime-manifest.json'; saved.write_bytes(canonical(manifest))
    if damage == 'worker': (root/'isolated_worker.py').write_bytes(b'changed worker')
    elif damage == 'notice': next(root.rglob('LICENSE')).write_bytes(b'changed original notice')
    elif damage == 'extra': (root/'unexpected.py').write_bytes(b'unrecorded dependency')
    elif damage == 'external': Path(data[3][2]['path']).write_bytes(b'changed native library')
    else:
        changed = deepcopy(manifest); changed['packages']['numpy'] = '2.2.6'; saved.write_bytes(canonical(changed))
    with pytest.raises(ValueError): subject.verify_runtime(root, manifest)
