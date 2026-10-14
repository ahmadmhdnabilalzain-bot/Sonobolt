"""Read-only precommit check of staged byte identity, not just working files."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[2]
def staged(name):
    return subprocess.check_output(['git','show',':'+name],cwd=ROOT)

name='development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json'
assert staged(name)==(ROOT/name).read_bytes(), 'Publication manifest is not staged at current bytes.'
manifest=json.loads(staged(name))
checked={}
for field in ('code_files','test_files','published_metadata','packet_files'):
    for row in manifest[field]:
        previous=checked.get(row['path'])
        assert previous is None or previous==row, 'Contradictory staged row.'
        checked[row['path']]=row
for name,row in checked.items():
    body=staged(name)
    assert len(body)==row['bytes'] and hashlib.sha256(body).hexdigest()==row['sha256'], 'Staged blob differs: '+name
print(json.dumps({'status':'passed_exact_staged_byte_admission','unique_staged_rows':len(checked),
                  'manifest_sha256':hashlib.sha256(staged('development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json')).hexdigest(),
                  'CI_qualification':False,'merge_clearance':False}))
