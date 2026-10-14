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
FREEZE = 'development/jamalt-current-word-loader-relative-controls-successor/SOURCE-FREEZE.json'
FREEZE_BYTES = 56270
FREEZE_SHA = '3baafb965b906e7ee371a321e9f8ff480a4c84e71de49a18f5f1cf13b870881f'
MANIFEST = ROOT / 'development/jamalt-current-word-loader-relative-controls-successor/CONTROL-MANIFEST.json'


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
    str(FREEZE_BYTES), FREEZE_SHA, '320'], check=True)
manifest = read(MANIFEST, 6048, '59a80e900478833dbae56a09e6cb437d8a281bf76339bf774f61a84ba8dadd4d')
assert manifest['expected_case_count'] == 14
assert manifest['status'] == 'held_source_only_relative_reference_control_successor_pending_actual'
assert manifest['limits'] == {'deadline_seconds': 600, 'process_tree_mib': 3072,
    'available_floor_mib': 256, 'minimum_launch_mib': 1536}
assert manifest['expected_failures'] == []
expected = [str(ROOT / '.venv/bin/python'), '-B', 'scripts/run_guarded_check.py',
    '--minimum-launch-mib', '1536', '--', str(ROOT / '.venv/bin/python'), '-B', '-m',
    'pytest', '-q', 'development/jamalt-current-word-loader-relative-controls-successor/test_default_loader.py',
    '--basetemp=/workspaces/djai-engine/.runtime/verification-workspaces/jamalt-current-word-loader-relative14-b8181df8d77546f2b053a535ab2a9c79',
    '--junitxml=/workspaces/djai-engine/.runtime/cloud-reports/jamalt-current-word-loader-relative14-b8181df8d77546f2b053a535ab2a9c79.xml']
observed = list(manifest['command'])
assert observed[0] == observed[6] == '.venv/bin/python'
observed[0] = observed[6] = str(ROOT / '.venv/bin/python')
assert observed == expected
for name in ('basetemp', 'junit'):
    path = Path(manifest['scratch'][name])
    parents(path.parent)
    assert not os.path.lexists(path), 'One-use output already exists; refuse replay'
environment = dict(os.environ, PYTHONPATH=str(ROOT / 'src'), PYTHONDONTWRITEBYTECODE='1')
for name in ('PYTEST_ADDOPTS', 'PYTEST_PLUGINS', 'PYTEST_DEBUG', 'PYTHONSTARTUP'):
    environment.pop(name, None)
print(json.dumps({'scope': 'fourteen default-loader software controls; no run_pair or authentic bodies',
    'source_freeze': FREEZE_SHA, 'expected_case_count': 14, 'argv': expected,
    'failure_is_green': False, 'activation': False, 'merge_clearance': False}), flush=True)
os.execvpe(expected[0], expected, environment)
