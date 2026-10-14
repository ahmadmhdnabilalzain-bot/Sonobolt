"""Run independent ODAQ report audit under the unchanged DJAI supervisor."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid

ROOT = Path('/tmp/djai-odaq-quality-reference-20261014')
ENGINE = Path('/tmp/djai-ci-current134-successor-20261014')
PYTHON = '/workspaces/djai-engine/.venv/bin/python'
out = ROOT / 'checks' / ('independent-audit-' + uuid.uuid4().hex)
out.mkdir(parents=True)
child = [PYTHON, '-B', '/tmp/djai-odaq-audit-evaluation.py']
command = [PYTHON, '-B', str(ENGINE / 'scripts/run_guarded_check.py'), '--minimum-launch-mib', '1536', '--', *child]
env = dict(os.environ, PYTHONPATH=str(ENGINE / 'src'), PYTHONDONTWRITEBYTECODE='1',
           OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
result = subprocess.run(command, cwd=ENGINE, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=650, check=False)
(out / 'stdout.txt').write_bytes(result.stdout); (out / 'stderr.txt').write_bytes(result.stderr)
receipt = Path(result.stdout.decode().strip())
assert receipt.is_relative_to(ENGINE / '.runtime/verification') and receipt.name == 'result.json'
raw = receipt.read_bytes(); guard = json.loads(raw)
record = {'exit_code': result.returncode, 'command': command, 'guard_receipt': str(receipt),
          'guard_receipt_sha256': hashlib.sha256(raw).hexdigest(), 'guard_status': guard['status'],
          'elapsed_seconds': guard['elapsed_seconds'], 'peak_rss_mib': guard['peak_process_tree_rss_mib'],
          'professional_qualified': False}
(out / 'CHECK.json').write_text(json.dumps(record, indent=2) + '\n')
print((receipt.parent / 'stdout.txt').read_text(errors='replace')[-16000:])
print((receipt.parent / 'stderr.txt').read_text(errors='replace')[-4000:])
print(json.dumps(record, indent=2))
raise SystemExit(result.returncode)
