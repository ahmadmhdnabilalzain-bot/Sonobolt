"""One-use bounded software diagnosis; a failing run remains a failed run."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = 'development/rubberband-anchor-cli-waveform-controls-candidate/SOURCE-FREEZE.json'
FREEZE_BYTES = 8183
FREEZE_SHA = 'a974ca0736117b75d77dcb388c5c77083b84152a55e9f1388d431d3f995d7bcf'
MANIFEST = ROOT / 'development/rubberband-anchor-cli-waveform-controls-candidate/CONTROL-MANIFEST.json'


def parents(path):
    result = []
    for node in [path, *path.parents]:
        item = node.lstat()
        assert stat.S_ISDIR(item.st_mode) and node.resolve(strict=True) == node
        result.append((str(node), item.st_dev, item.st_ino, item.st_mode))
    return result


def read(path, size, digest, *, decode=True):
    ancestry = parents(path.parent)
    first = path.lstat()
    assert stat.S_ISREG(first.st_mode) and first.st_nlink == 1
    assert path.resolve(strict=True) == path
    fields = lambda item: (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                           item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == fields(first)
        body = stream.read(size + 1)
        assert fields(os.fstat(stream.fileno())) == fields(first)
    assert fields(path.lstat()) == fields(first) and parents(path.parent) == ancestry
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    return json.loads(body) if decode else body


read(ROOT / 'scripts/run_guarded_check.py', 5768,
    '065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e', decode=False)
read(ROOT / '.runtime/preflight_frozen_source_owned.py', 1378,
    '1ab217f5e8be78ff562e9b23b0195e6a827f1e9b38b6e1c90cde5802ecd6505d', decode=False)
subprocess.run([str(ROOT / '.venv/bin/python'), '-I', '-B',
    '.runtime/preflight_frozen_source_owned.py', str(ROOT), FREEZE,
    str(FREEZE_BYTES), FREEZE_SHA, '35'], check=True)
manifest = read(MANIFEST, 5727, '783540e81df3280c9d8d6cd831c1c3cd0ee56c1b91d30733726a7087fed24dd3')
assert manifest['expected_case_count'] == 6
assert manifest['status'] == 'held_source_only_unexecuted'
assert manifest['limits'] == {'deadline_seconds': 600, 'process_tree_mib': 3072,
    'available_floor_mib': 256, 'minimum_launch_mib': 1536}
expected = [str(ROOT / '.venv/bin/python'), '-B', str(ROOT / 'scripts/run_guarded_check.py'),
    '--minimum-launch-mib', '1536', '--', str(ROOT / '.venv/bin/python'), '-B', '-m',
    'pytest', '-q', 'development/rubberband-anchor-cli-waveform-controls-candidate/test_native_waveforms.py',
    '--basetemp=/workspaces/djai-engine/.runtime/verification-workspaces/rubberband-anchor-waveforms-d2d2c6b5c9de498d88e0fc1395904b52',
    '--junitxml=/workspaces/djai-engine/.runtime/cloud-reports/rubberband-anchor-waveforms-d2d2c6b5c9de498d88e0fc1395904b52.xml']
assert manifest['command'] == expected
for name in ('basetemp', 'junit'):
    path = Path(manifest['scratch'][name])
    parents(path.parent)
    assert not os.path.lexists(path), 'One-use output already exists; refuse replay'
environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1',
    RUBBERBAND_BUILD_QUALIFICATION_PATH=str(ROOT / '.runtime/rubberband-anchor-cli-build-actual/QUALIFIED.json'),
    RUBBERBAND_BUILD_QUALIFICATION_BYTES='35370',
    RUBBERBAND_BUILD_QUALIFICATION_SHA256='c23b0b235a8482459ac895d156b498852f22be27b379dae1e6993113499f87db')
assert all(environment[k] == v for k, v in manifest['environment'].items())
for name in ('PYTEST_ADDOPTS', 'PYTEST_PLUGINS', 'PYTEST_DEBUG', 'PYTHONSTARTUP'):
    environment.pop(name, None)
print(json.dumps({'scope': 'six synthetic native waveform controls; no complete publiccase or natural remedy',
    'source_freeze': FREEZE_SHA, 'expected_case_count': 6, 'argv': expected,
    'failure_is_green': False, 'activation': False, 'merge_clearance': False}), flush=True)
os.execvpe(expected[0], expected, environment)
