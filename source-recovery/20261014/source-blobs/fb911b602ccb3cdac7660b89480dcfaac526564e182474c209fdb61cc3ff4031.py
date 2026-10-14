"""Verify and retain the original closed v3 evidence without overwriting files."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

here = Path(__file__).resolve().parent
archive = here / 'EVIDENCE-V3.zip'
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
assert digest == 'ddf604fa973299c55921316a1c643d480f5c1ba8ceb81578226416f53ad9079e'
destination = here / 'final-evidence'
with zipfile.ZipFile(archive) as z:
    manifest = json.loads(z.read('EVIDENCE-MANIFEST.json'))
    names = z.namelist()
    expected = {'EVIDENCE-MANIFEST.json', 'GUARD-SUMMARY.json', *(r['name'] for r in manifest)}
    assert len(names) == len(set(names)) == len(expected) and set(names) == expected
    for name in names:
        parts = PurePosixPath(name)
        assert not parts.is_absolute() and '..' not in parts.parts and '\\' not in name and ':' not in name
    for row in manifest:
        data = z.read(row['name'])
        assert len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256'], row['name']
    guards = json.loads(z.read('GUARD-SUMMARY.json'))
    assert len(guards) == 5 and all(g['status'] == 'complete' and g['returncode'] == 0 for g in guards)
    destination.mkdir(exist_ok=False)
    for name in names:
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(z.read(name))
    for row in manifest:
        path = destination / row['name']
        assert path.stat().st_size == row['bytes'] and hashlib.sha256(path.read_bytes()).hexdigest() == row['sha256']
report = {'status': 'passed', 'archive_sha256': digest, 'archive_bytes': archive.stat().st_size,
          'verified_members': len(names), 'guards': guards, 'destination': str(destination)}
(here / 'EVIDENCE-LOCAL-VERIFICATION.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
