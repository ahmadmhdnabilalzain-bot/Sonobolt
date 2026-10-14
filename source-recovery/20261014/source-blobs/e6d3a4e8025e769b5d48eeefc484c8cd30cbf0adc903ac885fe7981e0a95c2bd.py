"""Local stdlib metadata sealing only; call after all source owners hold files."""
from pathlib import Path
import hashlib
import json

root = Path.cwd()
old = root / 'development/coherent-grid-local-tempo-candidate'
new = root / 'development/constrained-coherent-grid-local-tempo-candidate'
def reference(path):
    body = path.read_bytes()
    return {'path': path.relative_to(root).as_posix(), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
old_freeze = old / 'SOURCE-HISTORICAL-ADMISSION-FREEZE.json'
assert reference(old_freeze)['sha256'] == 'df3a6849689def5df7afb350aea64f80422cdd0f88a3f0b8d9cd11deff77f7ee'
frozen = json.loads(old_freeze.read_bytes())
external = frozen['owned'] + frozen['external'] + [reference(old_freeze)]
assert len(external) == 360 and len({r['path'] for r in external}) == 360
for row in external:
    assert reference(root / row['path']) == row
members = sorted(p for p in new.rglob('*') if p.is_file())
assert len(members) == 19, 'Source owners must finish their declared 19 leaves before sealing.'
assert not (new / 'SOURCE-ORIGIN.json').exists() and not (new / 'SOURCE-FREEZE.json').exists()
owned = [reference(p) for p in members]
for p in members:
    if p.suffix == '.py': compile(p.read_bytes(), str(p), 'exec')
origin = json.loads((old / 'SOURCE-ORIGIN.json').read_bytes())
origin.update(schema='constrained-coherent-grid-source-origin-v1',
    scope='Inactive separately declared exact all-index constrained LS. Unchanged original observations, cells, solver, public waveform test and tolerances. Outcome-informed development; no natural accuracy or merge clearance.',
    status='source_ready_actual_checks_unexecuted',
    previous_source_origin=reference(old / 'SOURCE-ORIGIN.json'),
    previous_source_freeze_reference=reference(old_freeze))
origin['files'] = {r['path']: r for r in sorted(external + owned, key=lambda r: r['path'])}
origin['preserved_failed_pair_reference'] = {'path': '.runtime/coherent-grid-model-publication-actual/models-historical/RESULT.json', 'bytes': 175468, 'sha256': 'e1503d7ca22489977af4354d02d616492cd67d1b02c3daeabadfad8abeac5422'}
def save(path, value):
    body = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode('utf-8')
    path.open('xb').write(body)
    return reference(path)
owned.append(save(new / 'SOURCE-ORIGIN.json', origin))
freeze = {'schema': 'constrained-coherent-grid-source-freeze-v1', 'status': 'source_ready_unexecuted',
    'scope': origin['scope'], 'previous_source_freeze_reference': reference(old_freeze),
    'owned': sorted(owned, key=lambda r: r['path']), 'external': sorted(external, key=lambda r: r['path']),
    'rows': len(owned) + len(external)}
assert freeze['rows'] == 380
print(json.dumps({'freeze': save(new / 'SOURCE-FREEZE.json', freeze), 'origin': reference(new / 'SOURCE-ORIGIN.json'), 'owned': len(owned), 'external': len(external), 'target_imports': False, 'target_execution': False}))
