"""Preserve first unexecuted draft, narrow scope and inherited JSON bound."""
from pathlib import Path
import hashlib
import ast
import json
root=Path(r'C:\Users\Opera\Projects\DJAI')
path=root/'.runtime/collect_public_eb3_metadata.py'
body=path.read_bytes()
assert len(body)==17883 and hashlib.sha256(body).hexdigest()=='07ef28d21df658ce78875d4dd694fcb1263d0f929626d34102f5107e999fb1bc'
backup=root/'.runtime/collect_public_eb3_metadata_unexecuted_first.py.txt'
with backup.open('xb') as stream:stream.write(body)
text=body.decode().replace('containers>1500000','containers>500000')
old='Original protocol and launch116 declarations match current retained code bytes; collection-time before/after proof only, not missing producer success proof.'
new='Protocol116 and verifier declarations match retained current bytes at collection. Launch declarations are preserved and graphed, with no separate launch116 semantic check; no missing producer fields reconstructed.'
assert text.count(old)==1
after=text.replace(old,new).encode()
ast.parse(after)
assert path.read_bytes()==body
path.write_bytes(after)
print(json.dumps({'path':path.relative_to(root).as_posix(),'bytes':len(after),'sha256':hashlib.sha256(after).hexdigest(),'original_preserved':str(backup)}))
