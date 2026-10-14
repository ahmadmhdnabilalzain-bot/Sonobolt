"""One-use original-allowance stage diagnostic; failed execution remains failed."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = 'development/dedicated-voice-stage-diagnostic-candidate/SOURCE-SUCCESSOR-FREEZE.json'
FREEZE_BYTES = 30593
FREEZE_SHA = '2373ebf75c0fa0a4ea3e209b8f1933f4df3a14fabeb8c3f2599a898b0a81f43b'
MANIFEST = ROOT / 'development/dedicated-voice-stage-diagnostic-candidate/COMMAND-MANIFEST.json'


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

subprocess.run([str(ROOT / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py', str(ROOT), FREEZE, str(FREEZE_BYTES), FREEZE_SHA, '148'], check=True)
manifest = read(MANIFEST, 1439, 'b12a15b2b3f543434f9925bd434c7a9673df18f34d9eb8ad3b2a0958375c4775')
assert manifest['schema'] == 'voice-stage-diagnostic-command-proposal-v1'
assert manifest['status'] == 'held_source_only_unexecuted'
assert manifest['limits'] == {'seconds': 600, 'memory_mib': 3072, 'available_floor_mib': 256, 'minimum_launch_mib': 1536}
assert manifest['original_worker_allowance_seconds'] == 25.499387911611112
expected = ['/workspaces/djai-engine/.venv/bin/python', '-B', '/workspaces/djai-engine/scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', '/workspaces/djai-engine/.venv/bin/python', '-B', '/workspaces/djai-engine/development/dedicated-voice-stage-diagnostic-candidate/run_diagnostic.py', '--freeze-bytes', '30593', '--freeze-sha256', '2373ebf75c0fa0a4ea3e209b8f1933f4df3a14fabeb8c3f2599a898b0a81f43b']
observed = list(manifest['command_template'])
assert observed[-3] is None and observed[-1] is None
observed[-3] = str(FREEZE_BYTES)
observed[-1] = FREEZE_SHA
assert observed == expected
path = Path(manifest['fresh_output_root'])
assert path == ROOT / '.runtime/cloud-reports/voice-stage-diagnostic-7d934f3dcc8b4ca78c09759cd10ecfd5'
parents(path.parent)
assert not os.path.lexists(path), 'One-use output already exists; refuse replay'
assert manifest['environment'] == {'PYTHONPATH': '/workspaces/djai-engine/src:/workspaces/djai-engine/development/dedicated-voice-stage-diagnostic-candidate', 'PYTHONDONTWRITEBYTECODE': '1'}
environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON', 'PYTEST')):
        environment.pop(key)
environment.update(manifest['environment'])
print(json.dumps({'scope': 'one flushed-stage diagnostic; instrumentation adds overhead, no public retry or calibration', 'source_freeze': FREEZE_SHA, 'original_worker_allowance_seconds': 25.499387911611112, 'argv': expected, 'failure_is_green': False, 'activation': False, 'merge_clearance': False}), flush=True)
os.execvpe(expected[0], expected, environment)
