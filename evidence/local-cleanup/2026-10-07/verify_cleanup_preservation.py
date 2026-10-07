"""Read-only verification after the fixed authorized cleanup."""
import hashlib
import json
from pathlib import Path

root = Path(r'C:\Users\Opera\Projects\DJAI')
manifest = json.loads((root/'evidence/TRANSFER-MANIFEST.json').read_bytes())
result = json.loads((root/'.runtime/cleanup-result-621d011518fa416a817be14103ad7ad0.json').read_bytes())
errors, original_present, original_removed = [], 0, 0
for record in manifest['records']:
    preserved = (root/record['tracked']).read_bytes()
    if len(preserved) != record['bytes'] or hashlib.sha256(preserved).hexdigest() != record['sha256']:
        errors.append('Preserved identity differs: '+record['tracked'])
    original = root/record['original']
    if original.exists():
        original_present += 1
        if original.read_bytes() != preserved:
            errors.append('Remaining original differs: '+record['original'])
    else:
        original_removed += 1
allowlist = json.loads((root/'.runtime/cleanup-allowlist-20261007.json').read_bytes())
for candidate in allowlist['candidates']:
    if Path(candidate['absolute_path']).exists():
        errors.append('Cleanup candidate remains: '+candidate['relative_path'])
protected = ['.git','models','input','benchmarks','outputs','.venv','.runtime/ffmpeg',
             '.runtime/temp','.runtime/verification','src','tests','development']
for name in protected:
    if not (root/name).is_dir():
        errors.append('Protected directory absent: '+name)
output = {'schema':'djai.cleanup-preservation-postcheck.v1',
          'cleanup_result_sha256':hashlib.sha256((root/'.runtime/cleanup-result-621d011518fa416a817be14103ad7ad0.json').read_bytes()).hexdigest(),
          'status':'complete' if not errors else 'failed',
          'preserved_records_checked':len(manifest['records']),
          'remaining_originals_checked':original_present,'removed_original_paths':original_removed,
          'absent_candidates_checked':len(allowlist['candidates']),
          'protected_directories_present':protected,'logical_deleted_bytes':result['logical_deleted_bytes'],
          'errors':errors,'limits':'Preservation hashes, selected absence and directory presence; actual free-disk change and every excluded asset byte not measured.'}
print(json.dumps(output, indent=2))
if errors:
    raise SystemExit(1)
