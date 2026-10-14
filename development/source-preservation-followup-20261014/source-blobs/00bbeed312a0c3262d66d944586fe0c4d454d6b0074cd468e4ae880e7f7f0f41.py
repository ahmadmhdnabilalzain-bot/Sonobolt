"""Commit reviewed, source-only intro candidates without touching qualified source."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import subprocess

BASE = '40f9399db8844d3a1d04e94c8c5c821d0df8d49e'
ROOT = Path('/tmp/djai-intro-review-candidates-git-20261014')
PACKET = Path('/tmp/djai-intro-review-publish-20261014')
BRANCH = 'codex/intro-review-and-cue-candidates-20261014'

def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args], text=True).strip()

assert not ROOT.exists(), 'Separate publication directory already exists; inspect before resuming.'
subprocess.run(['git', 'clone', '--no-hardlinks', '/tmp/djai-ci-current134-successor-20261014', str(ROOT)], check=True)
assert git('rev-parse', 'HEAD') == BASE
assert not git('status', '--porcelain')
subprocess.run(['git', '-C', str(ROOT), 'checkout', '-b', BRANCH], check=True)
manifest = json.loads((PACKET/'PUBLISH-ALLOWLIST.json').read_text())
assert manifest['base_commit'] == BASE
names = []
for row in manifest['files']:
    relative = PurePosixPath(row['destination'])
    assert relative.as_posix() == row['destination'] and not relative.is_absolute() and '..' not in relative.parts
    assert relative.parts[0] == 'development' and relative.suffix in ('.py', '.md', '.json')
    source = PACKET/row['packet_path']
    raw = source.read_bytes()
    assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
    target = ROOT/relative
    assert not target.exists()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    names.append(relative.as_posix())
assert len(names) == len(set(names))
subprocess.run(['git', '-C', str(ROOT), 'add', '--', *names], check=True)
assert set(git('diff', '--cached', '--name-only').splitlines()) == set(names)
subprocess.run(['git', '-C', str(ROOT), 'diff', '--cached', '--check'], check=True)
subprocess.run(['git', '-C', str(ROOT), 'commit', '-m', 'preserve_source_bound_intro_review_and_vocal_scope_candidates'], check=True)
assert not git('status', '--porcelain')
commit = git('rev-parse', 'HEAD')
subprocess.run(['git', '-C', str(ROOT), 'bundle', 'create', '/tmp/djai-intro-review-candidates-20261014.bundle', BRANCH], check=True)
print(json.dumps({'status': 'cloud_source_candidates_committed_not_published', 'commit': commit,
                  'base': BASE, 'paths_committed': len(names), 'production_source_unchanged': True,
                  'musical_qualification': False, 'merge_clearance': False}))
