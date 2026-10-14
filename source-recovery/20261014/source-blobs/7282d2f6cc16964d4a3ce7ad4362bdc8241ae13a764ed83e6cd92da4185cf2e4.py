"""Freeze actual cloud candidate identities without claiming GitHub publication."""
from pathlib import Path
import hashlib,json,subprocess
root=Path('/tmp/djai-intro-combined-candidate-20261014')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not subprocess.check_output(['git','status','--porcelain','--','src'],cwd=root,text=True).strip()
freeze={'status':'frozen_unpublished_candidate','base_commit':'0153f549fd9794feb34e17ad878e98252a030c6b',
        'candidate_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
        'published':False,'candidate_repository':str(root),
        'source_files_sha256':{p.relative_to(root).as_posix():sha(p) for p in sorted((root/'src/djai').glob('*.py'))},
        'independent_audit_sha256':sha(root/'independent_audit.py'),
        'policies':{'headroom_policy':'uniform_output_gain','vocal_pickup_policy':'preserve_half_beat_pickup'},
        'professional_qualified':False,'ci_qualified':False}
with (root/'SOURCE-FREEZE.json').open('x') as stream:json.dump(freeze,stream,indent=2)
print(json.dumps({'status':freeze['status'],'candidate_commit':freeze['candidate_commit'],'source_modules':len(freeze['source_files_sha256']),'published':False}))
