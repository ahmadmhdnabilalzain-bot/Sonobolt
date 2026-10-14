"""Add one reviewed text diff spelling to the source-only transfer allowlist."""
import ast
import hashlib
import json
from pathlib import Path
root = Path(r'C:\Users\Opera\Projects\DJAI')
source = root/'.runtime/transfer_frozen_source_named_metadata_packet_owned.py'
original = source.read_bytes()
old = original.decode()
needle = "name not in ('development/adjacent-set-ci-admission-candidate/Dockerfile', 'development/adjacent-tempo-set-performance-candidate/actual-failed212/state.tmp')"
replacement = "name not in ('development/adjacent-set-ci-admission-candidate/Dockerfile', 'development/adjacent-tempo-set-performance-candidate/actual-failed212/state.tmp', '.runtime/public-deadline-addition-successor/DELTA.patch')"
assert old.count(needle) == 1
new = old.replace(needle,replacement)
before, after = ast.parse(old),ast.parse(new)
assert len(before.body) == len(after.body)
for a,b in zip(before.body,after.body):
    if isinstance(a,ast.FunctionDef) and a.name == 'spelling':
        continue
    assert ast.dump(a,include_attributes=False) == ast.dump(b,include_attributes=False)
path = root/'.runtime/transfer_deadline_named_patch_metadata.py'
with path.open('xb') as stream:
    stream.write(new.encode())
record = {'original': {'path':str(source.relative_to(root)), 'bytes':len(original), 'sha256':hashlib.sha256(original).hexdigest()}, 'successor': {'path':str(path.relative_to(root)), 'bytes':len(new.encode()), 'sha256':hashlib.sha256(new.encode()).hexdigest()}, 'change':'Only exact reviewed text DELTA.patch spelling admitted; no general suffix expansion or other AST change', 'target_imports':False}
with (root/'.runtime/deadline-named-patch-transfer-source-association.json').open('x',encoding='utf-8') as stream:
    json.dump(record,stream,sort_keys=True,indent=2)
    stream.write('\n')
print(json.dumps(record))
