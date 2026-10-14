"""Root cloud launch of the unchanged original twenty-source driver."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

root = Path.cwd()
assert str(root) == '/workspaces/djai-engine' and sys.dont_write_bytecode
capture = root / '.runtime/EARNED-ADMISSION-INTEGRATED-PINS.json'
raw = capture.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (79205, '80447af02d8f497032c1c9809199ee932923ab922418a0bd323204489d9bb234')
prefix = '.runtime/cloud-reports/earned-public20'
assert not any((root / (prefix + suffix)).exists() for suffix in ['-result.json', '-stdout.txt', '-stderr.txt', '-launch.txt'])
checker = ['.venv/bin/python', '-B', 'development/public-twenty-earned-admission-production-candidate/check_source_admission.py', '--check']
subprocess.run(checker, check=True)
environment = dict(os.environ, PYTHONPATH='src', PYTHONDONTWRITEBYTECODE='1')
for name in ['HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE', 'DJAI_TECHNIQUES_REAL']:
    environment.pop(name, None)
command = ['.venv/bin/python', '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '256', '--', '.venv/bin/python', '-B', 'development/public-twenty-earned-admission-production-candidate/verify_public_twenty.py']
completed = subprocess.run(command, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
with (root / (prefix + '-launch.txt')).open('xb') as output:
    output.write(completed.stdout)
print(completed.stdout.decode('utf-8', errors='replace'), end='', flush=True)
result = Path(completed.stdout.decode('utf-8').strip().splitlines()[-1])
assert result.name == 'result.json' and result.parent.parent == root / '.runtime/verification'
for leaf in ['result.json', 'stdout.txt', 'stderr.txt']:
    with (root / (prefix + '-' + leaf)).open('xb') as output:
        output.write((result.parent / leaf).read_bytes())
subprocess.run(checker, check=True)
assert capture.read_bytes() == raw
print(json.dumps({'guard_returncode': completed.returncode, 'prefix': prefix}), flush=True)
sys.exit(completed.returncode)
