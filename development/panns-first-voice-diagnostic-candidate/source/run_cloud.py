"""Original supervised CPU boundary for freeze and one PANNs diagnostic run."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import uuid

ROOT = Path('/tmp/djai-panns-first-voice-diagnostic-20261014')
REPO = Path('/tmp/djai-manual-cue-dev-run-20261014/repository')
PYTHON = '/workspaces/djai-engine/.venv/bin/python'
parser = argparse.ArgumentParser(); parser.add_argument('mode', choices=('prepare', 'score')); args = parser.parse_args()

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

if args.mode == 'prepare':
    assert not ROOT.exists(); ROOT.mkdir()
    for origin, name in ((Path('/tmp/djai-panns-prepare.py'), 'prepare_cloud.py'),
                         (Path('/tmp/djai-panns-score.py'), 'score_cloud.py'), (Path(__file__), 'run_cloud.py')):
        shutil.copyfile(origin, ROOT / name); assert sha(origin) == sha(ROOT / name)
before = {name: sha(ROOT / name) for name in ('prepare_cloud.py', 'score_cloud.py', 'run_cloud.py')}
folder = ROOT / 'checks' / (args.mode + '-' + uuid.uuid4().hex); folder.mkdir(parents=True)
child = [PYTHON, '-B', str(ROOT / ('prepare_cloud.py' if args.mode == 'prepare' else 'score_cloud.py'))]
command = [PYTHON, '-B', str(REPO / 'scripts/run_guarded_check.py'), '--minimum-launch-mib', '1536', '--', *child]
env = dict(os.environ, PYTHONPATH=str(REPO / 'src'), PYTHONDONTWRITEBYTECODE='1',
           OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
actual = subprocess.run(command, cwd=REPO, env=env, capture_output=True, timeout=650, check=False)
(folder / 'stdout.txt').write_bytes(actual.stdout); (folder / 'stderr.txt').write_bytes(actual.stderr)
receipt = Path(actual.stdout.decode().strip()); assert receipt.name == 'result.json' and receipt.is_relative_to(REPO / '.runtime/verification')
guard = json.loads(receipt.read_bytes())
assert before == {name: sha(ROOT / name) for name in before}
record = {'mode': args.mode, 'exit_code': actual.returncode, 'guard_receipt': str(receipt), 'guard_receipt_sha256': sha(receipt),
          'guard_status': guard['status'], 'elapsed_seconds': guard['elapsed_seconds'], 'peak_rss_mib': guard['peak_process_tree_rss_mib'],
          'source_sha256': before, 'professional_qualified': False, 'human_ground_truth_read': False}
if (ROOT / 'PROTOCOL-FREEZE.json').exists():
    record['protocol_sha256'] = sha(ROOT / 'PROTOCOL-FREEZE.json')
if (ROOT / 'RAW-SCORES.json').exists():
    record['scores_sha256'] = sha(ROOT / 'RAW-SCORES.json')
(folder / 'CHECK.json').write_text(json.dumps(record, indent=2) + '\n')
print((receipt.parent / 'stdout.txt').read_text(errors='replace')[-10000:])
print((receipt.parent / 'stderr.txt').read_text(errors='replace')[-4000:])
print(json.dumps(record, indent=2))
raise SystemExit(actual.returncode)
