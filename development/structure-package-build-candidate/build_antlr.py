"""Fixed offline builder; run only with primary .venv Python under project guard."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PRIMARY = ROOT / '.venv'
PINS = {
    'wheel-0.45.1-py3-none-any.whl': (72494, '708e7481cc80179af0e556bbf0cc00b8444c7321e2700b8d8580231d13017248'),
    'antlr4-python3-runtime-4.9.3.tar.gz': (117034, 'f224469b4168294902bb1efa80a8bf7855f24c99aef99cbefc1bcd3cce77881b'),
    'builder-wheel.requirements.txt': (94, '94df4af6bdb68d75015d211f3a45b91a702fb29243d2abc0c31f8f931cdeb294'),
    'antlr-source-build.requirements.txt': (109, '5337ee15de86c33a4e119827bfa1355ad621415d6050beaf6619e112630e20e5'),
}


def stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def identity(path):
    path = Path(os.path.abspath(path))
    for item in (path, *path.parents):
        info = item.lstat()
        wanted = stat.S_ISREG(info.st_mode) if item == path else stat.S_ISDIR(info.st_mode)
        if not wanted or stat.S_ISLNK(info.st_mode):
            raise ValueError('Builder input/provider has an aliased or nonregular path.')
    before = path.stat()
    digest = hashlib.sha256()
    size = 0
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Builder authority changed before read.')
        while block := stream.read(1024 * 1024):
            size += len(block)
            if size > before.st_size:
                raise ValueError('Builder authority grew during read.')
            digest.update(block)
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Builder authority changed during read.')
    if size != before.st_size or stamp(path.stat()) != stamp(before):
        raise ValueError('Builder authority changed after read.')
    return {'path': str(path), 'bytes': size, 'sha256': digest.hexdigest(), 'stamp': stamp(before)}


def process_identity(pid):
    raw = Path(f'/proc/{pid}/stat').read_text()
    fields = raw[raw.rfind(')') + 2:].split()
    return {'pid': pid, 'ppid': int(fields[1]), 'birth_ticks': int(fields[19])}


def guard_owner():
    current = process_identity(os.getpid())
    for _ in range(64):
        if current['ppid'] <= 1:
            break
        current = process_identity(current['ppid'])
        parts = Path(f"/proc/{current['pid']}/cmdline").read_bytes().split(b'\0')
        cwd = Path(f"/proc/{current['pid']}/cwd").resolve()
        for raw in parts:
            part = Path(os.fsdecode(raw))
            if part.name == 'run_guarded_check.py':
                selected = part if part.is_absolute() else cwd / part
                if selected.resolve() == ROOT / 'scripts/run_guarded_check.py':
                    return current, identity(selected)
    raise RuntimeError('Actual project guard ancestor is required.')


def distribution(name, site):
    selected = importlib.metadata.distribution(name)
    if selected.files is None:
        raise ValueError('Builder distribution lacks a complete declared file inventory.')
    metadata = [x for x in selected.files if str(x).endswith('.dist-info/METADATA')]
    if len(metadata) != 1 or selected.locate_file(metadata[0]).resolve().parent.parent != site:
        raise ValueError('Builder provider metadata is outside the fixed primary site packages.')
    rows = {}
    for item in selected.files:
        path = Path(os.path.abspath(selected.locate_file(item)))
        if not path.is_relative_to(PRIMARY):
            raise ValueError('Declared builder provider file escaped the primary venv.')
        if str(path) in rows:
            raise ValueError('Duplicate builder provider path.')
        rows[str(path)] = identity(path)
    return {'name': name, 'version': selected.version, 'files': rows}


def main():
    started = time.monotonic()
    if sys.argv[1:] != ['--run'] or sys.platform != 'linux' or not sys.dont_write_bytecode:
        raise ValueError('Use primary Linux Python -B build_antlr.py --run under project guard.')
    if Path(sys.prefix) != PRIMARY:
        raise ValueError('Builder must start in the exact original primary venv.')
    owner, guard = guard_owner()
    owner_buffer = json.dumps(owner, sort_keys=True)
    site = PRIMARY / f'lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages'
    script = identity(Path(__file__))
    interpreter = identity(Path(sys.executable).resolve())
    providers = {name: distribution(name, site) for name in ('pip', 'setuptools')}
    if providers['setuptools']['version'] != '65.5.1':
        raise ValueError('Original setuptools must be exactly 65.5.1.')
    if any(x.metadata['Name'].lower() == 'wheel' for x in importlib.metadata.distributions(path=[str(site)])):
        raise ValueError('Primary wheel was expected absent; preserve changed environment for review.')
    inputs = {name: identity(HERE / name) for name in PINS}
    for name, wanted in PINS.items():
        row = inputs[name]
        if (row['bytes'], row['sha256']) != wanted:
            raise ValueError('Reviewed builder input differs from frozen pin.')

    def boundary():
        if time.monotonic() - started >= 600:
            raise TimeoutError('Original whole builder allowance expired.')
        if json.dumps(process_identity(owner['pid']), sort_keys=True) != owner_buffer:
            raise RuntimeError('Original builder guard identity changed.')

    def audit_primary():
        boundary()
        if identity(Path(sys.executable).resolve()) != interpreter:
            raise ValueError('Original interpreter changed.')
        if identity(Path(__file__)) != script or identity(Path(guard['path'])) != guard:
            raise ValueError('Original builder/guard code changed.')
        for name, original in providers.items():
            if distribution(name, site) != original:
                raise ValueError('Original pip/setuptools distribution changed.')
        for name, original in inputs.items():
            if identity(HERE / name) != original:
                raise ValueError('Original reviewed input changed.')
        boundary()

    audit_primary()
    folder = ROOT / '.runtime' / ('antlr-builder-' + uuid.uuid4().hex)
    folder.mkdir(exist_ok=False)
    owned_inputs = folder / 'inputs'
    owned_inputs.mkdir()
    for name, original in inputs.items():
        with (HERE / name).open('rb') as source, (owned_inputs / name).open('xb') as target:
            raw = source.read(original['bytes'] + 1)
            if (len(raw), hashlib.sha256(raw).hexdigest()) != (original['bytes'], original['sha256']):
                raise ValueError('Reviewed input changed before bounded copy.')
            target.write(raw)
        row = identity(owned_inputs / name)
        if (row['bytes'], row['sha256']) != (original['bytes'], original['sha256']):
            raise ValueError('Owned builder input copy differs.')
    env = dict(os.environ)
    env['PYTHONPATH'] = str(site)
    env['PYTHONNOUSERSITE'] = '1'
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    temporary = folder / 'tmp'
    temporary.mkdir()
    env['TMPDIR'] = str(temporary)
    phases = []
    provider_bytes = json.dumps(providers, sort_keys=True, allow_nan=False).encode('utf8')
    with (folder / 'original-providers.json').open('xb') as stream:
        stream.write(provider_bytes)
    provider_inventory = identity(folder / 'original-providers.json')

    def run(label, args):
        boundary()
        log = folder / (label + '.log')
        before = time.monotonic()
        with log.open('xb') as stream:
            process = subprocess.Popen(args, cwd=folder, env=env, stdout=stream,
                                       stderr=subprocess.STDOUT, start_new_session=True)
            try:
                result = process.wait(timeout=max(0.01, 600 - (time.monotonic() - started)))
            except BaseException:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
                raise
        phases.append({'phase': label, 'returncode': result,
                       'elapsed_seconds': time.monotonic() - before, 'log': identity(log)})
        boundary()
        if result:
            raise RuntimeError('Offline builder child failed; inspect its retained owned log.')

    receipt = {'schema': 'djai.antlr-isolated-build.v1', 'status': 'running',
               'folder': str(folder), 'source': script, 'interpreter': interpreter,
               'guard': owner, 'inputs': inputs, 'provider_versions': {
                   name: row['version'] for name, row in providers.items()},
               'provider_file_counts': {name: len(row['files']) for name, row in providers.items()},
               'provider_inventory': provider_inventory,
               'write_isolated_not_hermetic': True, 'phases': phases}
    try:
        run('create-venv', [sys.executable, '-B', '-m', 'venv', '--without-pip', str(folder / 'venv')])
        python = str(folder / 'venv/bin/python')
        run('install-wheel', [python, '-B', '-m', 'pip', '--isolated', '--no-cache-dir', 'install', '--no-index',
            '--no-deps', '--require-hashes', '--find-links', str(owned_inputs),
            '-r', str(owned_inputs / 'builder-wheel.requirements.txt')])
        check = """import importlib.metadata as m,json,pathlib,sys
expected=pathlib.Path(sys.argv[1]);primary=pathlib.Path(sys.argv[2])
import setuptools,pip,wheel
assert pathlib.Path(sys.prefix)==expected
assert m.version('wheel')=='0.45.1' and pathlib.Path(wheel.__file__).is_relative_to(expected)
assert setuptools.__version__=='65.5.1'
assert pathlib.Path(pip.__file__)==primary/'pip/__init__.py'
assert pathlib.Path(setuptools.__file__)==primary/'setuptools/__init__.py'
print(json.dumps({'prefix':sys.prefix,'pip':pip.__file__,'setuptools':setuptools.__file__,'wheel':wheel.__file__}))
"""
        run('verify-providers', [python, '-B', '-c', check, str(folder / 'venv'), str(site)])
        audit_primary()
        installed = folder / f'venv/lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages'
        wheel_files = {str(p): identity(p) for p in installed.rglob('*') if p.is_file()}
        if not wheel_files:
            raise ValueError('Owned wheel prefix file inventory is empty.')
        run('build-antlr', [python, '-B', '-m', 'pip', '--isolated', '--no-cache-dir', 'wheel', '--no-index',
            '--no-deps', '--no-build-isolation', '--require-hashes', '--find-links', str(owned_inputs),
            '-r', str(owned_inputs / 'antlr-source-build.requirements.txt'),
            '--wheel-dir', str(folder / 'built')])
        audit_primary()
        if identity(folder / 'original-providers.json') != provider_inventory:
            raise ValueError('Original saved provider inventory changed.')
        for path, original in wheel_files.items():
            if identity(path) != original:
                raise ValueError('Owned installed wheel changed during build.')
        if {str(p) for p in installed.rglob('*') if p.is_file()} != set(wheel_files):
            raise ValueError('Owned builder prefix membership changed.')
        built = list((folder / 'built').iterdir())
        if len(built) != 1 or built[0].name != 'antlr4_python3_runtime-4.9.3-py3-none-any.whl':
            raise ValueError('Build did not produce the one expected ANTLR wheel.')
        receipt.update(status='built_not_installed_or_runtime_verified',
                       result=identity(built[0]), primary_provider_files_unchanged=True,
                       owned_wheel_files=len(wheel_files), elapsed_seconds=time.monotonic() - started)
    except BaseException as error:
        receipt.update(status='failed', error_type=type(error).__name__, error=str(error),
                       elapsed_seconds=time.monotonic() - started)
        with (folder / 'receipt.json').open('x', encoding='utf8') as stream:
            json.dump(receipt, stream, indent=2, allow_nan=False)
            stream.write('\n')
        raise
    with (folder / 'receipt.json').open('x', encoding='utf8') as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write('\n')
    audit_primary()
    print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    audit_primary()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
