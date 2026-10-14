"""Verify the closed v4 evidence archive without discarding failed guards."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

here = Path(__file__).resolve().parent
archive = here / 'EVIDENCE-V4.zip'
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
assert digest == '0e9358aa4ff17156185184646705f06fa3c83c2c031d15c328434a11e887bc7c'
destination = here / 'final-evidence'
with zipfile.ZipFile(archive) as z:
    manifest = json.loads(z.read('EVIDENCE-MANIFEST.json'))
    names = z.namelist()
    expected = {'EVIDENCE-MANIFEST.json', 'GUARD-SUMMARY.json', *(r['name'] for r in manifest)}
    assert len(names) == len(set(names)) == len(expected) and set(names) == expected
    for name in names:
        assert not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts and '\\' not in name and ':' not in name
    for row in manifest:
        data = z.read(row['name'])
        assert len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256']
    guards = json.loads(z.read('GUARD-SUMMARY.json'))
    assert len(guards) == 12
    for identity in ('guarded-c39fc5161ff44efebcc5d26242b8df20', 'guarded-2be501457f7446009ace1b9b70dfdfb4'):
        g = next(g for g in guards if g['id'] == identity)
        assert g['status'] == 'complete' and g['returncode'] == 0
    destination.mkdir(exist_ok=False)
    for name in names:
        p = destination / name
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as output:
            output.write(z.read(name))
    for row in manifest:
        p = destination / row['name']
        assert p.stat().st_size == row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest() == row['sha256']
report = {'status': 'passed', 'archive_sha256': digest, 'members': len(names), 'guards': guards,
          'failed_guards_retained': sum(g['status'] == 'failed' for g in guards)}
(here / 'EVIDENCE-LOCAL-VERIFICATION.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: v for k, v in report.items() if k != 'guards'}))
