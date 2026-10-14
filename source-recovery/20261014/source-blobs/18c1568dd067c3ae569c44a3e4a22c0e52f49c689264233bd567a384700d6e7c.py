"""Copy only the frozen pilot source packet to its configured final directory."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = root/'.runtime/staged-budget-pilot'
target = root/'development/jam-alt-budget-pilot-candidate'
assert not target.exists()
manifest = source/'GATE10-FREEZE.json'
raw = manifest.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest()) == (12861,'06cb98f28ae4c7b39eecf8a823629c503a732af9883f69915495c2a3f921e238')
rows = json.loads(raw)['files']
for name, row in rows.items():
    data = (source/name).read_bytes()
    assert (len(data),hashlib.sha256(data).hexdigest()) == (row['bytes'],row['sha256']), name
target.mkdir()
for name in [*rows,'GATE10-FREEZE.json']:
    output = target/name
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes((source/name).read_bytes())
    assert output.read_bytes() == (source/name).read_bytes()
print(json.dumps({'files':len(rows)+1,'target':str(target),'status':'exact_configuration_packet_no_activation'}))
