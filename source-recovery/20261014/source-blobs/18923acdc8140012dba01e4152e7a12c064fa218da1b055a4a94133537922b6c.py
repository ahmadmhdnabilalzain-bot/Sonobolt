"""Cloud-only root launch and literal guard-output preservation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

root = Path.cwd()
ap = argparse.ArgumentParser()
ap.add_argument('--capture-bytes', required=True, type=int)
ap.add_argument('--capture-sha256', required=True)
ap.add_argument('--name', required=True, choices=['full', 'effects', 'focused', 'focused-real', 'arabic', 'connected', 'connected-metadata'])
ap.add_argument('pytest_arguments', nargs=argparse.REMAINDER)
args = ap.parse_args()
assert str(root) == '/workspaces/djai-engine'
capture = root / '.runtime/EARNED-ADMISSION-INTEGRATED-PINS.json'
raw = capture.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (args.capture_bytes, args.capture_sha256)
rows = json.loads(raw)['files']

def verify():
    for name, row in rows.items():
        value = (root / name).read_bytes()
        assert (len(value), hashlib.sha256(value).hexdigest()) == (row['bytes'], row['sha256']), name
    assert {p.relative_to(root).as_posix() for d in ['src/djai', 'tests'] for p in (root / d).rglob('*.py')} == {n for n in rows if n.startswith(('src/djai/', 'tests/')) and n.endswith('.py')}

verify()
prefix = '.runtime/cloud-reports/earned-integrated-' + args.name
assert not any((root / (prefix + suffix)).exists() for suffix in ['-result.json', '-stdout.txt', '-stderr.txt', '-tests.xml', '-launch.txt'])
test_args = args.pytest_arguments
if test_args and test_args[0] == '--':
    test_args = test_args[1:]
environment = dict(os.environ, PYTHONPATH='src', PYTHONDONTWRITEBYTECODE='1')
if args.name in ['effects', 'focused-real']:
    environment['DJAI_TECHNIQUES_REAL'] = '1'
elif args.name == 'connected':
    environment['PYTHONPATH'] = 'src:development/ci-connected-stems25-current-candidate'
if args.name in ['connected', 'connected-metadata']:
    environment['DJAI_LINKED_GENUINE_METADATA'] = '1'
command = ['.venv/bin/python', '-B', 'scripts/run_guarded_check.py', '--', '.venv/bin/python', '-B', '-m', 'pytest', '-q', '--junitxml=' + prefix + '-tests.xml', *test_args]
completed = subprocess.run(command, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
with (root / (prefix + '-launch.txt')).open('xb') as output:
    output.write(completed.stdout)
print(completed.stdout.decode('utf-8', errors='replace'), end='', flush=True)
result = Path(completed.stdout.decode('utf-8').strip().splitlines()[-1])
assert result.name == 'result.json' and result.parent.parent == root / '.runtime/verification'
for leaf in ['result.json', 'stdout.txt', 'stderr.txt']:
    destination = root / (prefix + '-' + leaf)
    with destination.open('xb') as output:
        output.write((result.parent / leaf).read_bytes())
verify()
print(json.dumps({'guard_returncode': completed.returncode, 'capture_members': len(rows), 'prefix': prefix}), flush=True)
sys.exit(completed.returncode)
