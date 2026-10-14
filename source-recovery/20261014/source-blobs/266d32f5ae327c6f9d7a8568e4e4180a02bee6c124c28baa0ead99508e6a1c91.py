"""Exact approved local root/name adaptation, no target imports."""
import ast
import hashlib
import json
from pathlib import Path
root = Path(r'C:\Users\Opera\Projects\DJAI')
cloud = (root/'.runtime/install_public_harness_scoped_successor_once.py').read_bytes()
assert len(cloud) == 9686 and hashlib.sha256(cloud).hexdigest() == '564b12d4621412a6b127f836a2702bbbbc3e231dd86c1adf06daafa676e20e78'
text = cloud.decode()
oldroot = "ROOT = Path('/workspaces/djai-engine')"
newroot = "ROOT = Path(r'C:\\Users\\Opera\\Projects\\DJAI')"
oldname = '.runtime/install_public_harness_scoped_successor_once.py'
newname = '.runtime/install_public_harness_local_successor_once.py'
assert text.count(oldroot) == 1 and text.count(oldname) == 1
local = text.replace(oldroot, newroot).replace(oldname, newname)
assert local.replace(newroot, oldroot).replace(newname, oldname).encode() == cloud
ast.parse(local)
path = root/newname
with path.open('xb') as stream:
    stream.write(local.encode())
folder = root/'.runtime/public-harness-scoped-payload'
folder.mkdir(exist_ok=False)
for name, source, size, digest in [
    ('verify_autonomous_mix.py', '.runtime/public-queue-validator-successor/verify_autonomous_mix.py', 29209, '6a22100f053b57bd451bc4e2b3b8df5a31bbbb1678d8d637b7cd5e82bcdca152'),
    ('harness.py', '.runtime/technique-harness-pair-successor/harness.py', 9187, '45acd5952e9b58131ab29b56fe6b3f9af9baec37cce7f4fb688fccecb36e7acd')]:
    body = (root/source).read_bytes()
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    with (folder/name).open('xb') as stream:
        stream.write(body)
print(json.dumps({'operator': str(path), 'bytes': len(local.encode()), 'sha256': hashlib.sha256(local.encode()).hexdigest(), 'reverse_substitution_exact': True, 'numeric_execution': False}))
