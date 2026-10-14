"""One-use installed regression173 operator; no merge acceptance."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and Path.cwd() == ROOT
FREEZE = 'development/pyin-installed-regression-selection/SOURCE-FREEZE.json'
FREEZE_BYTES = 103782
FREEZE_SHA = '1503668b11faaef3fd6073224b683eba0f48799e06e1d98919695da410b3b909'
MANIFEST = ROOT / 'development/pyin-installed-regression-selection/CONTROL-MANIFEST.json'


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
subprocess.run([str(ROOT / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py',
    str(ROOT), FREEZE, str(FREEZE_BYTES), FREEZE_SHA, '526'], check=True)
manifest = read(MANIFEST, 43275, '6e3e0f4042d1dc73ee0b2de5ad150e6829f3e8a508bdcb2a5920bbefe77dac86')
assert manifest['schema'] == 'pyin-installed-regression-selection-v1'
assert manifest['status'] == 'held_source_only_prospective_unexecuted'
assert manifest['expected_case_count'] == 173
assert manifest['permanent_regression_case_count'] == 163 and manifest['current_ci_case_count'] == 10
assert manifest['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert manifest['activation'] is False and manifest['merge_clearance'] is False
basetemp = '/workspaces/djai-engine/.runtime/temp/pyin-installed-regressions-26dfbc876eaf45f495f697b5c10ba154'
junit = '/workspaces/djai-engine/.runtime/cloud-reports/pyin-installed-regressions-26dfbc876eaf45f495f697b5c10ba154.xml'
selected = ['tests/test_pitch_tracking.py', 'tests/test_pitch_expression.py',
            'tests/test_pitch_distribution.py', 'tests/test_source_pitch.py',
            'tests/test_automatic_analysis.py', 'tests/test_mix_controller.py',
            'tests/test_mix_automatic_job.py',
            'development/pyin-production-ci-candidate/test_current_gate_controls.py']
expected = [str(ROOT / '.venv/bin/python'), '-B', 'scripts/run_guarded_check.py',
            '--minimum-launch-mib', '1536', '--', str(ROOT / '.venv/bin/python'),
            '-B', '-m', 'pytest', '-q', '--import-mode=prepend',
            '--basetemp='+basetemp, '--junitxml='+junit, *selected]
observed = list(manifest['command'])
assert observed[0] == observed[6] == '.venv/bin/python'
observed[0] = observed[6] = str(ROOT / '.venv/bin/python')
assert observed == expected
for key, target in [('basetemp',basetemp), ('junit',junit)]:
    assert manifest['one_use_paths'][key] == target
    path = Path(target)
    assert path.is_absolute() and path.is_relative_to(ROOT / '.runtime')
    parents(path.parent)
    assert not os.path.lexists(path), 'One-use output exists; refuse replay'
assert manifest['environment'] == {'PYTHONPATH':'/workspaces/djai-engine/src',
    'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'}
assert manifest['unset_environment'] == ['PYTEST_ADDOPTS','DJAI_PYIN_CANONICAL']
environment = dict(os.environ)
for key in list(environment):
    if key.startswith(('PYTHON','PYTEST')) or key == 'DJAI_PYIN_CANONICAL':
        environment.pop(key)
environment.update(manifest['environment'])
reservation = Path(junit+'.dispatch.json')
ancestry = parents(reservation.parent)
payload = (json.dumps({'freeze':FREEZE_SHA,'expected_count':173,'argv':expected,
    'activation':False,'merge_clearance':False},sort_keys=True)+'\n').encode()
with reservation.open('xb') as stream:
    stream.write(payload);stream.flush();os.fsync(stream.fileno())
    first = os.fstat(stream.fileno())
    fields = lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stat.S_ISREG(first.st_mode) and first.st_nlink == 1
    print(json.dumps({'scope':'one installed regression173 plus CI10 run',
        'source_freeze':FREEZE_SHA,'expected_count':173,'argv':expected,
        'activation':False,'merge_clearance':False}),flush=True)
    assert fields(reservation.lstat()) == fields(first) and parents(reservation.parent) == ancestry
    assert read(reservation,len(payload),hashlib.sha256(payload).hexdigest(),decode=False) == payload
    assert fields(os.fstat(stream.fileno())) == fields(first) and fields(reservation.lstat()) == fields(first)
    os.execvpe(expected[0],expected,environment)
