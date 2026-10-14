"""Read exact Git metadata and run reviewed stdlib-only whitespace checker."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
root = Path(__file__).resolve().parents[1]
head = '96c1e07c34925614801fabf9b7c168e2de0d67b8'
base = '32cf9f63360bceaa8a209e4b7f6732a0dbc125f4'
out = root / '.runtime/literal-whitespace-new-commit-association'
assert not out.exists()
def git(*args):
    r = subprocess.run(['git', *args], cwd=root, capture_output=True, check=True)
    return r.stdout
assert git('rev-parse', 'HEAD').decode().strip() == head
names = git('diff-tree', '--no-commit-id', '--name-only', '-r', '-z', head).decode().split('\0')[:-1]
assert sorted(names) == ['.github/workflows/verify.yml', 'scripts/check_literal_whitespace.py']
expected = {
    '.github/workflows/verify.yml': (37612, '96fffd95ca970d508a8b8a0b474b41405e8c429107b9278d01bfa2a24f9e0927'),
    'scripts/check_literal_whitespace.py': (6903, '2c94198ae3461a2c62fc5330b6348125c3b94dcfe8c2de4b014257d0c7e211db'),
}
identities = []
for name, pair in expected.items():
    raw = git('show', head + ':' + name)
    assert raw == (root / name).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == pair
    identities.append({'path': name, 'bytes': pair[0], 'sha256': pair[1]})
assert not git('diff', base, head, '--', 'src/djai', 'tests')
assert not git('diff', '--cached', '--name-only')
result = subprocess.run([sys.executable, '-I', '-B', 'scripts/check_literal_whitespace.py', '--expected-sha', head],
                        cwd=root, capture_output=True, timeout=60, check=False)
assert result.returncode == 0 and result.stderr == b''
assert result.stdout.endswith(b'Complete baseline-to-HEAD whitespace check: 165 byte-exact historical fixture warnings; no other warning accepted.\r\n')
out.mkdir()
rows = []
for label, raw in [('stdout.txt', result.stdout), ('stderr.txt', result.stderr)]:
    p = out / label
    with p.open('xb') as stream:
        stream.write(raw)
    rows.append({'path': p.relative_to(root).as_posix(), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
report = {'schema': 'literal-whitespace-new-commit-association-v1', 'head': head,
          'base': base, 'exact_two_committed_files': identities, 'production_and_tests_unchanged': True,
          'standalone_stdlib_git_metadata_checker_returncode': 0, 'original_streams': rows,
          'fresh_ci_run': 37937753591, 'fresh_ci_qualified': False, 'merge_clearance': False}
with (out / 'ASSOCIATION.json').open('x', encoding='utf-8') as stream:
    stream.write(json.dumps(report, indent=2, sort_keys=True) + '\n')
print(json.dumps({'exact_commit': head, 'committed_files': 2, 'checker_result': 0, 'fresh_ci_qualified': False}))
