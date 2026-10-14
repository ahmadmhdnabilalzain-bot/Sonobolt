from pathlib import Path
import hashlib
import ast
import json
root=Path(r'C:\Users\Opera\Projects\DJAI')
path=root/'.runtime/collect_public_eb3_metadata.py'
body=path.read_bytes()
assert len(body)==17939 and hashlib.sha256(body).hexdigest()=='69480d76bfd101eca89e2ab931ded2acc5cc39bcec51403ef751116193da04ef'
with (root/'.runtime/collect_public_eb3_metadata_unexecuted_second.py.txt').open('xb') as stream:stream.write(body)
old='Protocol source hashes and launch identities compared as saved declarations; no media, frozen-code or model bodies read; external graph references not followed.'
new='Protocol source-hash shape checked; source/media and launch identity declarations retained without recomputation or separate cross-comparison. No media, frozen-code or model bodies read; external graph references not followed.'
assert body.count(old.encode())==1
after=body.replace(old.encode(),new.encode());ast.parse(after)
assert path.read_bytes()==body
path.write_bytes(after)
print(json.dumps({'bytes':len(after),'sha256':hashlib.sha256(after).hexdigest()}))
