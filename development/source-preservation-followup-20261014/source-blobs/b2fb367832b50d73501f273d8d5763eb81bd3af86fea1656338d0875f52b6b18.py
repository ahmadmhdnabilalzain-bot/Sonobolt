"""Materialize only the GitHub-preserved vocal-scope candidate in an owned clone."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import psutil

BASE = Path('/tmp/djai-intro-review-candidates-git-20261014')
ROOT = Path('/tmp/djai-vocal-scope-execution-20261014')
COMMIT = 'ac8e04fcada9ec37e2cc9d72529ab4f94fdfbb71'
OLD = '43adf8cfdde94fb292f3eae0ddf8634095c98284960c6b70dbb7e81cb791be70'
NEW = 'c9bc972bed9f06a42fbf340ed71c8e59cc69773e8e25ac7b106adcb31462eff8'
SOURCE = Path('/tmp/djai-intro-corpus-results-development-20261014-v3/cases/archive-uyirinvali/source.mp3')
SOURCE_HASH = '6caee30b2761c604982f08deb677b4986950161622e9afecea03b0a87575e2c5'

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()

assert git(BASE, 'rev-parse', 'HEAD') == COMMIT
assert not git(BASE, 'diff', '--name-only')
assert sha(SOURCE) == SOURCE_HASH
assert shutil.disk_usage('/tmp').free >= 6*1024**3
assert psutil.virtual_memory().available >= 4*1024**3
assert not ROOT.exists(), 'Owned candidate clone already exists; inspect before resuming.'
subprocess.run(['git', 'clone', '--no-hardlinks', str(BASE), str(ROOT)], check=True)
assert git(ROOT, 'rev-parse', 'HEAD') == COMMIT
original = ROOT/'src/djai/intro_selection.py'
candidate = ROOT/'development/vocal-cue-recovery-v2/src/djai/intro_selection.py'
assert sha(original) == OLD and sha(candidate) == NEW
assert not (ROOT/'models').exists()
(ROOT/'models').symlink_to('/workspaces/djai-engine/models', target_is_directory=True)
original.write_bytes(candidate.read_bytes())
assert git(ROOT, 'diff', '--name-only').splitlines() == ['src/djai/intro_selection.py']
subprocess.run(['git', '-C', str(ROOT), 'diff', '--check'], check=True)
inventory = {p.relative_to(ROOT).as_posix(): sha(p) for p in sorted((ROOT/'src').rglob('*.py'))}
runtime = ROOT/'.runtime'
runtime.mkdir(exist_ok=False)
freeze = {'status': 'published_source_candidate_materialized_not_production',
          'github_commit': COMMIT, 'production_changed_paths': ['src/djai/intro_selection.py'],
          'candidate_git_path': candidate.relative_to(ROOT).as_posix(), 'old_sha256': OLD,
          'candidate_sha256': NEW, 'source_files_sha256': inventory,
          'recording_sha256': SOURCE_HASH, 'recording_bytes': SOURCE.stat().st_size,
          'fresh_inference_required': True, 'reuse_grid_voice_or_stems': False,
          'professional_qualified': False, 'merge_clearance': False}
(runtime/'SOURCE-FREEZE.json').write_text(json.dumps(freeze, indent=2)+'\n')
print(json.dumps({'status': freeze['status'], 'github_commit': COMMIT,
                  'source_freeze_sha256': sha(runtime/'SOURCE-FREEZE.json'),
                  'source_modules': len(inventory), 'professional_qualified': False}))
