"""Read-only literal source preflight; no project, audio or numerical imports."""
import ast
import hashlib
import json
from pathlib import Path
import sys

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('/workspaces/djai-engine')
freeze = root / 'development/artbeat-reference-acquisition-candidate/SOURCE-FREEZE.json'
raw = freeze.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (
    2189, '7795a6e7e450784762770d7f5966411b1729092591b84796ce8c4fbc7612b6e0')
record = json.loads(raw)
rows = record['files'] + record['external_files']
assert len(rows) == 7
errors = []
for row in rows:
    path = root / row['path']
    if not path.is_file():
        errors.append({'path': row['path'], 'error': 'missing'})
        continue
    data = path.read_bytes()
    if (len(data), hashlib.sha256(data).hexdigest()) != (row['bytes'], row['sha256']):
        errors.append({'path': row['path'], 'error': 'different'})
    if path.suffix == '.py':
        ast.parse(data, filename=str(path))
print(json.dumps({'checked': len(rows), 'errors': errors, 'scope': 'source_only_AST'}))
raise SystemExit(bool(errors))
