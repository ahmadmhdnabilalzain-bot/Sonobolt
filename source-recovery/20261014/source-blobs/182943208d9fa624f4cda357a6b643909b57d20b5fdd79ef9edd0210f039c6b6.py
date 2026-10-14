"""Retain source-clear collector, redirect only its owned ZIP to free existing tmp volume."""
from pathlib import Path
import hashlib
import ast
import json
root=Path(r'C:\Users\Opera\Projects\DJAI')
path=root/'.runtime/collect_public_eb3_metadata.py'
body=path.read_bytes()
assert len(body)==18005 and hashlib.sha256(body).hexdigest()=='d265a89d95c0ac34e5744353398ab546c5cb5fcfebce39c84e029b474a40d405'
with (root/'.runtime/collect_public_eb3_metadata_unexecuted_workspace_output.py.txt').open('xb') as stream:stream.write(body)
old="OUTPUT=ROOT/'.runtime/cloud-reports/public-eb3-actual-metadata.zip'"
new="OUTPUT=Path('/tmp/djai-public-eb3-actual-metadata.zip')"
assert body.count(old.encode())==1
after=body.replace(old.encode(),new.encode());ast.parse(after)
assert path.read_bytes()==body
path.write_bytes(after)
print(json.dumps({'bytes':len(after),'sha256':hashlib.sha256(after).hexdigest()}))
