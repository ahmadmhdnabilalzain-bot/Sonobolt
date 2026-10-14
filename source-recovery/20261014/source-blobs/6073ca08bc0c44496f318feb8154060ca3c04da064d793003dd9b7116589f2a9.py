"""Freeze transport inputs while both hosts still have the baseline epoch."""
from pathlib import Path
import hashlib
import json
root=Path(r'C:\Users\Opera\Projects\DJAI')
freeze=json.loads((root/'development/pyin-production-integration-candidate/SOURCE-FREEZE.json').read_bytes())
rows={r['path']:r for r in freeze['owned_files']+freeze['external_files']}
def add(name):
    raw=(root/name).read_bytes()
    row={'path':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    if name in rows:assert rows[name]==row
    rows[name]=row
names=[
    'development/pyin-production-integration-candidate/SOURCE-FREEZE.json',
    '.runtime/install_pyin_reviewed_integration.py',
    '.runtime/pyin-private28-actual/QUALIFIED.json','.runtime/pyin-private28-actual/result.json',
    '.runtime/pyin-private28-actual/stdout.txt','.runtime/pyin-private28-actual/stderr.txt','.runtime/pyin-private28-junit.xml',
    '.runtime/pyin-adjacent-current-independent/FIVE-OVERLAYS-SOURCE-REVIEW.json',
    '.runtime/pyin-current-adjacent-metadata-independent/REVIEW.json',
    '.runtime/pyin-production-independent/INSTALLER-SUCCESSOR-REVIEW.json']
for location in ('development/pyin-adjacent-current-epoch-candidate',
                 'development/pyin-adjacent-current-authority-candidate',
                 'development/pyin-current-adjacent-metadata-proposal'):
    names.extend(p.relative_to(root).as_posix() for p in sorted((root/location).rglob('*')) if p.is_file())
audio=json.loads((root/'development/pyin-adjacent-current-epoch-candidate/DELTA.json').read_bytes())
architecture=json.loads((root/'development/pyin-adjacent-current-authority-candidate/METADATA-CONTRACT.json').read_bytes())
for value in audio['files']:
    name=value['install_path'];add(name);assert rows[name]==value['original']
for value in architecture['source_changes']:
    name=value['install_target'];add(name)
    assert (rows[name]['bytes'],rows[name]['sha256'])==(value['original']['bytes'],value['original']['sha256'])
for name in names:add(name)
target=root/'.runtime/pyin-reviewed-integration-transfer-freeze.json'
value={'schema':'pyin-reviewed-integration-transport-only-v1','status':'baseline_source_transport_before_allowlist_install',
    'files':[rows[k] for k in sorted(rows)],'count':len(rows),'activation':False,'merge_clearance':False,
    'semantics':'Original baseline rows are transport preconditions and become historical after explicit reviewed installation; no old freeze postflight claim under integrated116.'}
with target.open('x',encoding='utf-8',newline='\n') as stream:json.dump(value,stream,indent=2,sort_keys=True);stream.write('\n')
raw=target.read_bytes()
print(json.dumps({'path':target.relative_to(root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'count':len(rows)}))
