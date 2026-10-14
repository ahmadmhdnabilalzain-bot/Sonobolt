"""Stage only the owned repair, exact source archives and registered metadata."""
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
paths = ['src/djai/automatic_analysis.py','src/djai/mix_job.py',
         'tests/test_compact_analysis.py','tests/test_mix_job_integrity.py',
         'docs/ACTIVE-CHECKPOINT.md','docs/PROGRESS.md',
         'evidence/cloud/2026-10-07/README.md','evidence/cloud/2026-10-07/RECEIPTS.json',
         'development/COMPACT-ANALYSIS-AFFECTED-PINS.json',
         'development/COMPACT-ANALYSIS-PRODUCTION-PINS.json',
         'development/compact-integrity-initial-fixture.py.txt',
         'development/jam-alt-compact-analysis-measurement.py']
pilot = root/'development/jam-alt-compact-pilot-candidate'
release = pilot/'FAMILY-VERIFIED-RELEASE.json'
assert release.is_file(), 'Fresh actual default10/alias7 family release is required.'
for name,row in json.loads(release.read_bytes())['files'].items():
    raw = (pilot/name).read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest()) == (row['bytes'],row['sha256']),name
for folder in ['development/compact-analysis-candidate',pilot.relative_to(root).as_posix()]:
    for path in sorted((root/folder).rglob('*')):
        if path.is_dir():
            continue
        assert not path.is_symlink() and path.suffix in {'.py','.json','.md','.txt'},str(path)
        paths.append(path.relative_to(root).as_posix())
rows = json.loads((root/'evidence/cloud/2026-10-07/RECEIPTS.json').read_bytes())['files']
for row in rows:
    name = row['tracked_path']
    raw = (root/name).read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest()) == (row['bytes'],row['sha256']),name
    if name.startswith('evidence/cloud/2026-10-08/postf2f504d/'):
        assert Path(name).suffix in {'.json','.xml','.txt','.log'},name
        paths.append(name)
assert len(paths) == len(set(paths))
for name in paths:
    assert (root/name).is_file()
force = [name for name in paths if name.startswith('evidence/cloud/2026-10-08/postf2f504d/ci/') and '/verification/' in name]
assert len(force) == 5,force
ordinary = [name for name in paths if name not in force]
for offset in range(0,len(ordinary),40):
    subprocess.run(['git','add','--',*ordinary[offset:offset+40]],cwd=root,check=True)
subprocess.run(['git','add','-f','--',*force],cwd=root,check=True)
print(json.dumps({'explicit_staged':len(paths),'receipts_checked':len(rows),'force_metadata_paths':force}))
