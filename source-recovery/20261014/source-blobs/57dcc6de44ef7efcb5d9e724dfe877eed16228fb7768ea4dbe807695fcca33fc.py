"""Read-only frozen controller/worker source inspection; imports are stdlib only."""
import ast
import hashlib
import json
from pathlib import Path
import sys

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('/workspaces/djai-engine')
path = root / 'development/generated-intro-subprocess-candidate/SOURCE-SUCCESSOR-FREEZE.json'
raw = path.read_bytes()
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (
    33446, 'd644a3f454d72048d42199b6bc3722126029eaf5a159d3b370afe8b902f45f92')
value = json.loads(raw)
rows = value['files'] + value['external_files']
assert len(rows) == 175 and value['control_cases'] == 6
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
