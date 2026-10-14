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
FREEZE = 'development/jamalt-current-word-child-delegation-candidate/SOURCE-FREEZE.json'
FREEZE_BYTES = 66956
FREEZE_SHA = '3d4bf1ad82cdb3d92555352302d74f854e899eb40cd9d6ff570576cace74ac48'
MANIFEST = ROOT / 'development/jamalt-current-word-child-delegation-candidate/CONTROL-MANIFEST.json'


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

subprocess.run([str(ROOT / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py', str(ROOT), FREEZE, str(FREEZE_BYTES), FREEZE_SHA, '331'], check=True)
manifest = read(MANIFEST, 7451, 'f993b64ff3367741bc4f4fcb375193299dd2bd73ef23f8afcda217eedbd44668')
assert manifest['status'] == 'held_source_only_unexecuted'
assert manifest['expected_counts'] == {'passed': 12, 'failed': 0, 'errors': 0, 'skipped': 0}
assert len(manifest['expected_cases']) == 12
assert manifest['limits'] == {'seconds': 600, 'memory_mib': 3072, 'available_floor_mib': 256, 'minimum_launch_mib': 1536}
expected = ['/workspaces/djai-engine/.venv/bin/python', '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', '/workspaces/djai-engine/.venv/bin/python', '-B', '-m', 'pytest', '-q', 'development/jamalt-current-word-child-delegation-candidate/test_child_delegation.py', '--basetemp=/workspaces/djai-engine/.runtime/verification-workspaces/jamalt-current-word-child12-2173b2dd9f8f48e08ddee365d209aea3', '--junitxml=/workspaces/djai-engine/.runtime/cloud-reports/jamalt-current-word-child12-2173b2dd9f8f48e08ddee365d209aea3.xml']
observed = list(manifest['guard_command'])
assert observed[0] == observed[6] == '.venv/bin/python'
observed[0] = observed[6] = str(ROOT / '.venv/bin/python')
assert observed == expected
for key in ('fresh_basetemp', 'junit_path'):
    path = Path(manifest[key])
    parents(path.parent)
    assert not os.path.lexists(path), 'One-use output already exists; refuse replay'
assert manifest['environment'] == {'PYTHONPATH': '/workspaces/djai-engine/src', 'PYTHONDONTWRITEBYTECODE': '1'}
environment = dict(os.environ, **manifest['environment'])
for key in ('PYTEST_ADDOPTS', 'PYTEST_PLUGINS', 'PYTEST_DEBUG', 'PYTHONSTARTUP'):
    environment.pop(key, None)
print(json.dumps({'scope': 'twelve finite child software controls; controlled process and numerical/provider inputs, no authentic score', 'source_freeze': FREEZE_SHA, 'expected_case_count': 12, 'argv': expected, 'failure_is_green': False, 'activation': False, 'merge_clearance': False}), flush=True)
os.execvpe(expected[0], expected, environment)
