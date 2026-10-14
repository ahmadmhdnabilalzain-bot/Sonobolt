from pathlib import Path
import hashlib
import json

root = Path('/workspaces/djai-engine')
inputs = json.loads((root / '.runtime/cloud-reports/b03-fixed-dbn-composition-inputs1.json').read_bytes())
refs = {}
def collect(value):
    if isinstance(value, dict):
        if all(k in value for k in ('path', 'bytes', 'sha256')):
            refs[value['path']] = (value['bytes'], value['sha256'])
        for v in value.values():
            collect(v)
    elif isinstance(value, list):
        for v in value:
            collect(v)
collect(inputs)
protocol = json.loads((root / 'development/generated-intro-tempo-candidate/musical_qualification/B03-PROTOCOL.json').read_bytes())
refs[str(root / protocol['manifest_relative_path'])] = (protocol['manifest_bytes'], protocol['manifest_sha256'])
for case in protocol['cases']:
    for role in ('audio', 'annotation'):
        refs[str(root / case[role + '_relative_path'])] = (case[role + '_bytes'], case[role + '_sha256'])
errors = []
for name, expected in refs.items():
    p = Path(name)
    if not p.is_file():
        errors.append({'path': name, 'error': 'missing'})
        continue
    data = p.read_bytes()
    actual = (len(data), hashlib.sha256(data).hexdigest())
    if actual != expected:
        errors.append({'path': name, 'actual': actual, 'expected': expected})
destination = Path(inputs['destination'])
if destination.exists():
    errors.append({'path': str(destination), 'error': 'exclusive destination already exists'})
print(json.dumps({'checked': len(refs), 'errors': errors, 'destination_absent': not destination.exists()}))
raise SystemExit(bool(errors))
