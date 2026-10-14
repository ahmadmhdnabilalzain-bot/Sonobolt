"""Preflight a fresh Tamil proof from exact published corrected source."""
from pathlib import Path
import hashlib, json, shutil, subprocess
import psutil

ROOT = Path('/tmp/djai-tamil-first-voice-fresh-20261014')
BASE = Path('/tmp/djai-intro-review-evidence-git-20261014')
COMMIT = '4be4c2f3f1dde6381b10dd7e5b79ee1b38e35787'
SOURCE = Path('/tmp/djai-intro-corpus-results-development-20261014-v3/cases/archive-uyirinvali/source.mp3')
SOURCE_HASH = '6caee30b2761c604982f08deb677b4986950161622e9afecea03b0a87575e2c5'

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def git(root, *args):
    return subprocess.check_output(['git','-C',str(root),*args], text=True).strip()

assert git(BASE,'rev-parse','HEAD') == COMMIT and not git(BASE,'status','--porcelain')
assert sha(SOURCE) == SOURCE_HASH
assert shutil.disk_usage('/tmp').free >= 6*1024**3
assert psutil.virtual_memory().available >= 4*1024**3
assert not ROOT.exists()
ROOT.mkdir()
repository = ROOT/'repository'
subprocess.run(['git','clone','--no-hardlinks',str(BASE),str(repository)], check=True)
assert git(repository,'rev-parse','HEAD') == COMMIT and not git(repository,'status','--porcelain')
assert sha(repository/'src/djai/intro_selection.py') == 'a2deb75bf77f14288d15f34f74733495982ebef96b02b793f909612da7f32cf9'
assert sha(repository/'tests/test_intro_selection.py') == 'd1c8db06d28a73fa5b964939f48ef3bc096eb284b18ffe460a57052dad005175'
(repository/'models').symlink_to('/workspaces/djai-engine/models', target_is_directory=True)
freeze = {'status':'preflight_published_source_no_inference_yet','github_commit':COMMIT,
          'source_file_sha256':SOURCE_HASH,'source_file_bytes':SOURCE.stat().st_size,
          'source_files_sha256':{p.relative_to(repository).as_posix():sha(p) for p in sorted((repository/'src').rglob('*.py'))},
          'first_vocal_ground_truth':'unavailable','reuse_analysis_or_stems':False,
          'policies':{'cue':'first_vocal','headroom':'uniform_output_gain','pickup':'preserve_half_beat_pickup'},
          'professional_qualified':False,'merge_clearance':False}
(ROOT/'INPUT-FREEZE.json').write_text(json.dumps(freeze, indent=2)+'\n')
print(json.dumps({'status':freeze['status'],'github_commit':COMMIT,
                  'freeze_sha256':sha(ROOT/'INPUT-FREEZE.json'),'source_modules':len(freeze['source_files_sha256'])}))
