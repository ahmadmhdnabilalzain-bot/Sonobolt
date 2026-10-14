"""One-use allowlisted publication staging; leaves ongoing word repair out."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess

root = Path.cwd()
def git(*args):
    return subprocess.check_output(['git', *args], cwd=root)
assert git('rev-parse', 'HEAD').decode().strip() == '3f82cb390244bbdb9b46a653d42b1264d72a2103'
assert not git('diff', '--cached', '--name-only')
old = json.loads(git('show', 'HEAD:evidence/cloud/2026-10-07/RECEIPTS.json'))['files']
rows = json.loads((root / 'evidence/cloud/2026-10-07/RECEIPTS.json').read_bytes())['files']
assert len(old) == 1108 and len(rows) == 1125 and rows[:1108] == old
receipts = [row['tracked_path'] for row in rows[1108:]]
assert len(receipts) == 17 and all(name.startswith('evidence/cloud/2026-10-08/post3f82cb3/') for name in receipts)
families = []
for name, count in [('second-chorus-control-candidate', 41), ('arabic-reference-research', 6)]:
    paths = sorted(path.relative_to(root).as_posix() for path in (root / 'development' / name).rglob('*') if path.is_file())
    assert len(paths) == count
    families.extend(paths)
owned = receipts + families + ['docs/ACTIVE-CHECKPOINT.md', 'docs/PROGRESS.md',
    'evidence/cloud/2026-10-07/README.md', 'evidence/cloud/2026-10-07/RECEIPTS.json']
assert len(owned) == len(set(owned)) == 68
for name in owned:
    assert Path(name).suffix in {'.py', '.md', '.json', '.txt', '.xml'}
    assert not name.startswith('development/accepted-word-projection-candidate/')
    if name.endswith('.py'):
        ast.parse((root / name).read_bytes(), filename=name)
for row in rows[1108:]:
    raw = (root / row['tracked_path']).read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == (row['bytes'], row['sha256'])
ignored = [name for name in owned if subprocess.run(['git', 'check-ignore', '-q', '--', name], cwd=root).returncode == 0]
subprocess.run(['git', 'add', '--'] + [name for name in owned if name not in ignored], cwd=root, check=True)
if ignored:
    subprocess.run(['git', 'add', '-f', '--'] + ignored, cwd=root, check=True)
assert set(filter(None, git('diff', '--cached', '--name-only', '-z').decode().split('\0'))) == set(owned)
print(json.dumps({'staged_owned': 68, 'r3_family': 41, 'arabic_metadata': 6, 'receipts': 17,
    'docs_and_registry': 4, 'forced_ignored_paths': ignored, 'ongoing_word_packet_excluded': True}))
