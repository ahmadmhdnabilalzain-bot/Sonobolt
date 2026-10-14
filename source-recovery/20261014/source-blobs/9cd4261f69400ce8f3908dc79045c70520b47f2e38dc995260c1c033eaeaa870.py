"""Capture the reviewed two-file admission epoch; no project imports."""
from pathlib import Path
import hashlib
import json
import os
import stat

root = Path.cwd().resolve()
prior_path = root / '.runtime/SELECTOR-INTEGRATED-PINS.json'
raw = prior_path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (79193, '863fbd21e400d3b320d2ca7d5bfcbe3872351065bd88824ecefbf3fb4ed0fda4')
prior = json.loads(raw)
expected = dict(prior['files'])
del expected['.runtime/capture_selector_integrated_pins.py']
expected['src/djai/automatic_analysis.py'] = {'bytes': 43882, 'sha256': 'd1d822a0d71046917ad1361ecdf91bd22400aef7151816a80c762dbc7e2057bf'}
expected['tests/test_hdemucs_admission.py'] = {'bytes': 8598, 'sha256': '0a8a8ed2c835e6cd4ed5fe3b27a7f252e62d0940b8ca355a1adb9dc4a417e0a9'}
own_name = Path(__file__).resolve().relative_to(root).as_posix()
own = (root / own_name).read_bytes()
expected[own_name] = {'bytes': len(own), 'sha256': hashlib.sha256(own).hexdigest()}
assert len(expected) == 244

def membership():
    return {p.relative_to(root).as_posix() for family in ['src/djai', 'tests'] for p in (root / family).rglob('*.py')}

members = {n for n in expected if n.startswith(('src/djai/', 'tests/')) and n.endswith('.py')}
assert membership() == members
assert sum(n.startswith('src/djai/') for n in members) == 114
assert sum(n.startswith('tests/') for n in members) == 125

def stamp(path):
    s = path.lstat()
    assert path.resolve() == path and stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and not getattr(s, 'st_file_attributes', 0) & 0x400
    for parent in path.parents:
        row = parent.lstat()
        assert parent.resolve() == parent and stat.S_ISDIR(row.st_mode) and not getattr(row, 'st_file_attributes', 0) & 0x400
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]

physical = {}
for name, row in expected.items():
    path = root / name
    before = stamp(path)
    value = path.read_bytes()
    assert stamp(path) == before
    assert (len(value), hashlib.sha256(value).hexdigest()) == (row['bytes'], row['sha256']), name
    physical[name] = before
receipt = {'schema': 'earned-admission-integrated-literal-source-v1', 'status': 'fresh_integrated_source_not_runtime_verified', 'files': expected, 'physical': physical, 'source_python_count': 114, 'test_python_count': 125, 'identity_count': 244, 'prior_capture': {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}, 'scope': 'Current114/125, unchanged witnesses, pyproject, guard and this capture helper. Local physical observations; no runtime or quality claim.'}
payload = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
target = root / '.runtime/EARNED-ADMISSION-INTEGRATED-PINS.json'
with target.open('xb') as stream:
    stream.write(payload)
    stream.flush()
    os.fsync(stream.fileno())
assert target.read_bytes() == payload
for name in expected:
    assert stamp(root / name) == physical[name]
assert membership() == members and prior_path.read_bytes() == raw
print(json.dumps({'identity_count': 244, 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest(), 'output': str(target)}))
