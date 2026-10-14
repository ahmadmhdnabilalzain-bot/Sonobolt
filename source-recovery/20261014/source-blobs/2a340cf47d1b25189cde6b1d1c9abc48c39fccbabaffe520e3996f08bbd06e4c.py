"""Fresh literal source epoch; preserve all predecessor manifests."""
from pathlib import Path
import hashlib
import json
import os
import stat

root = Path.cwd().resolve()
target = root / '.runtime/SELECTOR-INTEGRATED-PINS.json'
prior_path = root / '.runtime/HDEMUCS-ADMISSION-INTEGRATED-PINS.json'
raw = prior_path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (291010, '5794857d85c19f57ef0c602822120b7237b5cdda4e38d1451d947c9b2d3cde7a')
prior = json.loads(raw)
expected = {name: row for name, row in prior['files'].items() if not name.startswith('development/')}
assert len(expected) == 242
expected['src/djai/mix_job.py'] = {'bytes': 20646, 'sha256': 'ccb7fa8c060bcca3d75eb64ec2ad40b420926196d611732aa8218913d72380e9'}
expected['tests/test_selector_word_authority.py'] = {'bytes': 3902, 'sha256': '475711349dd43fa3deaf4bb54e91a02e5d1d18567ad39588f166d48cf48b98e4'}
own_name = Path(__file__).resolve().relative_to(root).as_posix()
own = (root / own_name).read_bytes()
expected[own_name] = {'bytes': len(own), 'sha256': hashlib.sha256(own).hexdigest()}
assert len(expected) == 244

def membership():
    return {p.relative_to(root).as_posix() for family in ['src/djai', 'tests'] for p in (root / family).rglob('*.py')}

assert membership() == {name for name in expected if name.startswith(('src/djai/', 'tests/')) and name.endswith('.py')}
assert sum(name.startswith('src/djai/') for name in membership()) == 114
assert sum(name.startswith('tests/') for name in membership()) == 125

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
receipt = {'schema': 'selector-integrated-literal-source-v1', 'status': 'fresh_integrated_source_not_runtime_verified', 'files': expected, 'physical': physical, 'source_python_count': 114, 'test_python_count': 125, 'identity_count': 244, 'prior_capture': {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}, 'scope': 'Current114/125 plus two predecessor witnesses, pyproject, guard and this private capture helper; excludes runtime, models, media and quality claims.'}
payload = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
with target.open('xb') as stream:
    stream.write(payload)
    stream.flush()
    os.fsync(stream.fileno())
assert target.read_bytes() == payload
for name in expected:
    assert stamp(root / name) == physical[name]
assert prior_path.read_bytes() == raw
print(json.dumps({'identity_count': 244, 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest(), 'output': str(target)}))
