"""One-use, exact two-file local installation; stdlib file/Git metadata only."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
HEAD = '32cf9f63360bceaa8a209e4b7f6732a0dbc125f4'
OUTPUT = ROOT / '.runtime/literal-whitespace-installation.json'
MAPPINGS = [
    ('development/ci-literal-fixture-whitespace-candidate/check_literal_whitespace.py',
     'scripts/check_literal_whitespace.py', 6903,
     '2c94198ae3461a2c62fc5330b6348125c3b94dcfe8c2de4b014257d0c7e211db'),
    ('development/ci-literal-fixture-whitespace-candidate/verify.proposed.yml',
     '.github/workflows/verify.yml', 37612,
     '96fffd95ca970d508a8b8a0b474b41405e8c429107b9278d01bfa2a24f9e0927'),
]

def identity(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()

def git(*args):
    result = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, check=True)
    return result.stdout

assert not OUTPUT.exists()
assert git('rev-parse', 'HEAD').decode().strip() == HEAD
assert not git('diff', '--cached', '--name-only')
assert not git('diff', '--name-only')
old = (ROOT / '.github/workflows/verify.yml').read_bytes()
assert identity(old) == (37540, 'ae90ecfe601f1102670f45dd742a3cb4478abcb9d8f374ab6bf2b0b83eed8352')
assert not (ROOT / 'scripts/check_literal_whitespace.py').exists()
held = []
for source, target, size, digest in MAPPINGS:
    raw = (ROOT / source).read_bytes()
    assert identity(raw) == (size, digest)
    held.append((source, target, raw))
for source, target, raw in held:
    path = ROOT / target
    if target.startswith('scripts/'):
        with path.open('xb') as stream:
            stream.write(raw)
    else:
        path.write_bytes(raw)
for source, target, raw in held:
    assert (ROOT / source).read_bytes() == raw == (ROOT / target).read_bytes()
assert git('rev-parse', 'HEAD').decode().strip() == HEAD
report = {
    'schema': 'ci-literal-whitespace-installation-v1',
    'status': 'installed_exact_reviewed_two_files_not_committed',
    'base_head': HEAD, 'actual_controls': 10, 'merge_clearance': False,
    'mappings': [{'source': s, 'target': t, 'bytes': n, 'sha256': h}
                 for s, t, n, h in MAPPINGS],
    'source_qualification': '.runtime/ci-literal-whitespace10-actual/QUALIFIED.json',
    'ci_required': 'fresh_all_nine_selected_jobs_and_independent_exact_new_head_qualification',
    'historical_freezes_modified': False,
}
with OUTPUT.open('x', encoding='utf-8', newline='\n') as stream:
    stream.write(json.dumps(report, indent=2, sort_keys=True) + '\n')
print(json.dumps({'installed': len(MAPPINGS), 'receipt': str(OUTPUT), 'merge_clearance': False}))
