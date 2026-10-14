"""Preserve exact tested candidate bytes; external RED epoch stays historical."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = root/'.runtime/staged-compact-analysis'
target = root/'development/compact-analysis-candidate'
assert not target.exists()
freeze = source/'GREEN-FREEZE.json'
raw = freeze.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest()) == (20508,'94e8429c299a58a15f1db84a5ee768c7fc308199eb9560ca68f0cb08fa3fcec9')
rows = json.loads(raw)['files']
for name,row in rows.items():
    data = (source/name).read_bytes()
    assert (len(data),hashlib.sha256(data).hexdigest()) == (row['bytes'],row['sha256']), name
for name in [*rows,'GREEN-FREEZE.json']:
    output = target/name
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes((source/name).read_bytes())
    assert output.read_bytes() == (source/name).read_bytes()
(target/'ARCHIVE.md').write_text('# Compact analysis candidate archive\n\nThe 13 source/configuration files are exact copies of the earned RED and GREEN packet. The external entries in RED and GREEN freezes describe the historical pre-integration f2f504d source epoch. They do not authorize the current production checkout. Full transcripts, recording maps and model files are excluded. Candidate tests qualify formatting and metadata admission; numerical and artistic acceptance remain separate.\n',encoding='utf-8')
pin = root/'.runtime/COMPACT-ANALYSIS-AFFECTED-PINS.json'
out = root/'development/COMPACT-ANALYSIS-AFFECTED-PINS.json'
assert not out.exists()
out.write_bytes(pin.read_bytes())
print(json.dumps({'candidate_archive_files':len(rows)+2,'affected_pin_bytes':out.stat().st_size}))
