"""Preserve reviewed source and public evidence on the candidate branch."""
from pathlib import Path, PurePosixPath
import hashlib, json, subprocess

BASE = 'ac8e04fcada9ec37e2cc9d72529ab4f94fdfbb71'
ROOT = Path('/tmp/djai-intro-review-evidence-git-20261014')
PACKET = Path('/tmp/djai-intro-review-evidence-publish-20261014')
BRANCH = 'codex/intro-review-and-cue-candidates-20261014'

def git(*args):
    return subprocess.check_output(['git','-C',str(ROOT),*args], text=True).strip()

assert not ROOT.exists()
subprocess.run(['git','clone','--no-hardlinks','/tmp/djai-intro-review-candidates-git-20261014',str(ROOT)], check=True)
assert git('rev-parse','HEAD') == BASE and not git('status','--porcelain')
manifest = json.loads((PACKET/'PUBLISH-ALLOWLIST.json').read_text(encoding='utf-8-sig'))
assert manifest['base_commit'] == BASE and len(manifest['files']) == 42
names = []
for row in manifest['files']:
    name = row['destination']; relative = PurePosixPath(name)
    assert relative.as_posix() == name and not relative.is_absolute() and '..' not in relative.parts
    canonical = name in {'src/djai/intro_selection.py', 'tests/test_intro_selection.py'}
    assert (relative.parts[0] == 'development' or canonical) and relative.suffix in ('.py','.md','.json','.csv','.txt')
    source = PACKET/row['packet_path']; assert source.resolve(strict=True).is_relative_to(PACKET)
    raw = source.read_bytes()
    assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
    target = ROOT/relative
    if canonical:
        assert target.read_bytes() == subprocess.check_output(['git','-C',str(ROOT),'show',BASE+':'+name])
    else:
        assert not target.exists()
    target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw); names.append(name)
assert len(names) == len(set(names))
subprocess.run(['git','-C',str(ROOT),'add','--',*names], check=True)
assert set(git('diff','--cached','--name-only').splitlines()) == set(names)
subprocess.run(['git','-C',str(ROOT),'diff','--cached','--check'], check=True)
subprocess.run(['git','-C',str(ROOT),'commit','-m','preserve_blind_review_failures_and_first_voice_completeness_fix'], check=True)
assert not git('status','--porcelain')
head = git('rev-parse','HEAD')
subprocess.run(['git','-C',str(ROOT),'bundle','create','/tmp/djai-intro-review-evidence-20261014.bundle',BRANCH], check=True)
print(json.dumps({'status':'cloud_review_evidence_committed_not_published','commit':head,
                  'base':BASE,'source_files':len(names),'production_source_unchanged':False,
                  'canonical_paths_changed':['src/djai/intro_selection.py','tests/test_intro_selection.py'],
                  'current_source_ci_reseal_pending':True,
                  'professional_qualified':False,'merge_clearance':False}))
