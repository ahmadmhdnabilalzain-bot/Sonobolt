"""Bind original development code before starting the fixed paired diagnostic."""
import hashlib
import json
from pathlib import Path
import stat
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
PIN_SHA = '4e4a518561fb1fdbb8122f8ad05b902a368396ffd264f4422376f193a75adc34'


def check(row):
    relative = Path(row['path'])
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Code authority path escaped the project.')
    path = ROOT / relative
    for parent in [path, *path.parents]:
        observed = parent.lstat()
        if stat.S_ISLNK(observed.st_mode) or getattr(observed, 'st_file_attributes', 0) & 1024:
            raise ValueError('Code authority has an alias.')
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    if (len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']
            or any(getattr(before, key) != getattr(after, key)
                   for key in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))):
        raise ValueError('Original prelaunch code differs: ' + str(relative))
    return {key: getattr(before, key) for key in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')}


def main():
    raw = (ROOT / '.runtime/arabic-comparison-code-pins.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN_SHA:
        raise ValueError('Original code-pin manifest differs.')
    rows = json.loads(raw)
    before = {row['path']: check(row) for row in rows}
    output = ROOT / ('.runtime/cloud-reports/arabic-prelaunch-' + uuid.uuid4().hex + '.json')
    result = {'status': 'bound_before_child_imports', 'manifest_sha256': PIN_SHA,
              'code': rows, 'physical_at_launch': before,
              'scope': 'Original source files before child launch; not loaded-instruction or OS attestation.'}
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
    completed = subprocess.run([sys.executable, '-B',
        'development/arabic-comparison-driver-candidate/driver_candidate.py', '--run'], cwd=ROOT)
    for row in rows:
        if check(row) != before[row['path']]:
            raise ValueError('Physical code identity changed after child launch.')
    result.update(status='child_finished_original_code_unchanged', returncode=completed.returncode)
    staging = output.with_suffix('.tmp')
    with staging.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
    staging.replace(output)
    print(str(output), flush=True)
    raise SystemExit(completed.returncode)


if __name__ == '__main__':
    main()
