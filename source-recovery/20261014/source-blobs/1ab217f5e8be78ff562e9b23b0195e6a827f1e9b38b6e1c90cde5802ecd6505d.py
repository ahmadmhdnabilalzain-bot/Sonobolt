"""Literal freeze inspection with stdlib hashing/AST only; never execute target code."""
import ast
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys

root = Path(sys.argv[1])
relative, size, digest, count = sys.argv[2:6]
freeze_path = root / relative
data = freeze_path.read_bytes()
assert (len(data), hashlib.sha256(data).hexdigest()) == (int(size), digest)
freeze = json.loads(data)
rows = freeze.get('owned',freeze.get('owned_files',freeze.get('files',[]))) + freeze.get('external',freeze.get('external_files',[]))
assert len(rows) == int(count) and len({row['path'] for row in rows}) == len(rows)
errors = []
for row in rows:
    spelling = PurePosixPath(row['path'])
    assert not spelling.is_absolute() and '..' not in spelling.parts and '\\' not in row['path']
    path = root / row['path']
    if not path.is_file():
        errors.append({'path': row['path'], 'error': 'missing'})
        continue
    raw = path.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != (row['bytes'], row['sha256']):
        errors.append({'path': row['path'], 'error': 'different'})
    if path.suffix == '.py':
        ast.parse(raw, filename=str(path))
print(json.dumps({'freeze': relative, 'checked': len(rows), 'errors': errors,
                  'scope': 'literal_source_only_AST_no_imports_or_execution'}))
raise SystemExit(bool(errors))
