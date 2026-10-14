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
FREEZE = 'development/jamalt-current-word-controls-candidate/SOURCE-FREEZE.json'
FREEZE_BYTES = 43644
FREEZE_SHA = 'd8e3c05843b8c4c367ca92584b4668ac10a1a11b706a2d8080fb635d0fa5fc93'
MANIFEST = ROOT / 'development/jamalt-current-word-controls-candidate/CONTROL-MANIFEST.json'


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
    str(FREEZE_BYTES), FREEZE_SHA, '259'], check=True)
manifest = read(MANIFEST, 4931, '01c48ab37cbc102896e95a9ae77912e1eec793923302b39ef8282561669ae0aa')
assert manifest['expected_case_count'] == 17
assert manifest['status'] == 'held_source_only_bounded_red_proposal_not_executed'
assert manifest['limits'] == {'deadline_seconds': 600, 'process_tree_mib': 3072,
    'available_floor_mib': 256, 'minimum_launch_mib': 1536}
assert len(manifest['expected_failures']) == 1
assert manifest['expected_failures'][0]['case'] == 'test_byte_identical_foreign_summary_survives_but_cannot_be_blessed'
expected = [str(ROOT / '.venv/bin/python'), '-B', 'scripts/run_guarded_check.py',
    '--minimum-launch-mib', '1536', '--', str(ROOT / '.venv/bin/python'), '-B', '-m',
    'pytest', '-q', 'development/jamalt-current-word-controls-candidate/test_connected_word.py',
    '--basetemp=/workspaces/djai-engine/.runtime/verification-workspaces/jamalt-word17-3de015bc43a940cf8ab6919665e5775c',
    '--junitxml=/workspaces/djai-engine/.runtime/cloud-reports/jamalt-word17-3de015bc43a940cf8ab6919665e5775c.xml']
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
print(json.dumps({'scope': 'software-only RED diagnosis; no authentic references/models',
    'source_freeze': FREEZE_SHA, 'expected_case_count': 17, 'argv': expected,
    'failure_is_green': False, 'activation': False, 'merge_clearance': False}), flush=True)
os.execvpe(expected[0], expected, environment)
