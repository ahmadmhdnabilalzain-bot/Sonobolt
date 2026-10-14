"""Add the independently read final literal record without changing prior evidence."""
from pathlib import Path
import hashlib
import json

root = Path.cwd()
base = root / 'evidence/cloud/2026-10-09/earned-admission-integration'
raw = (root / '.runtime/earned-public20-review/QUALIFIED-FINAL.json').read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (41123, 'eca2e245281161f4bd1488f071dcb7ac16158b2a6bf612ef23fae9b48baf4ad8')
original = (base / 'MANIFEST.json').read_bytes()
with (base / 'qualifications/public20-final.json').open('xb') as output:
    output.write(raw)
with (base / 'FINAL-SUPPLEMENT.json').open('x', encoding='utf-8') as output:
    json.dump({'status': 'independent_final_fixed_synthetic_public20_metadata_qualification', 'original_manifest_sha256': hashlib.sha256(original).hexdigest(), 'added': {'qualifications/public20-final.json': {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}}, 'merge_permitted': False, 'GitHub_exact_head_CI': 'pending'}, output, indent=2, sort_keys=True)
    output.write('\n')
assert (base / 'MANIFEST.json').read_bytes() == original
assert (base / 'qualifications/public20-final.json').read_bytes() == raw
print('Final independent public20 qualification preserved; exact-head CI remains pending.')
