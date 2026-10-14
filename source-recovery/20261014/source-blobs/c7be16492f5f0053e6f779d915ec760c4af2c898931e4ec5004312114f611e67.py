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
FREEZE = 'development/pyin-exact-viterbi-view-controls-successor/SOURCE-FREEZE.json'
FREEZE_BYTES = 4427
FREEZE_SHA = '35742e4bebde3e062c0684bed8c4a093998f193fc49d3a98398abc58c91a7154'
MANIFEST = ROOT / 'development/pyin-exact-viterbi-view-controls-successor/CONTROL-MANIFEST.json'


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

subprocess.run([str(ROOT / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py', str(ROOT), FREEZE, str(FREEZE_BYTES), FREEZE_SHA, '20'], check=True)
manifest = read(MANIFEST, 5073, '459e11769faf7c71e2bf83205caa8e5d18323e38ad47937c9b04577d00065825')
assert manifest['schema'] == 'pyin-exact-viterbi-view-controls-manifest-v1'
assert manifest['status'] == 'held_source_only_unexecuted'
assert manifest['expected_count'] == 12 and len(manifest['expected_cases']) == 12
assert manifest['limits'] == {'deadline_seconds': 600, 'process_tree_mib': 3072, 'available_floor_mib': 256, 'minimum_launch_mib': 1536}
expected = ['/workspaces/djai-engine/.venv/bin/python', '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', '/workspaces/djai-engine/.venv/bin/python', '-B', '-m', 'pytest', '-q', 'development/pyin-exact-viterbi-view-controls-successor/test_exact_viterbi.py', '--basetemp=/workspaces/djai-engine/.runtime/temp/pyin-exact-view12-0f421aed34a44576951ae1f570f2942c', '--junitxml=/workspaces/djai-engine/.runtime/cloud-reports/pyin-exact-view12-0f421aed34a44576951ae1f570f2942c.xml']
observed = list(manifest['command'])
assert observed[0] == observed[6] == '.venv/bin/python'
observed[0] = observed[6] = str(ROOT / '.venv/bin/python')
assert observed == expected
for key in ('basetemp', 'junit'):
    path = Path(manifest[key])
    parents(path.parent)
    assert not os.path.lexists(path), 'One-use output already exists; refuse replay'
assert manifest['environment'] == {'PYTHONPATH': '/workspaces/djai-engine/src', 'PYTHONDONTWRITEBYTECODE': '1'}
environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON', 'PYTEST')):
        environment.pop(key)
environment.update(manifest['environment'])
print(json.dumps({'scope': 'twelve exact original-decoder parity controls; no performance or natural accuracy claim', 'source_freeze': FREEZE_SHA, 'expected_case_count': 12, 'argv': expected, 'failure_is_green': False, 'activation': False, 'merge_clearance': False}), flush=True)
os.execvpe(expected[0], expected, environment)
