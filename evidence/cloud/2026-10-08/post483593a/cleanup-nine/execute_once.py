"""Consume exactly eight reviewed published duplicate leaves; never directories."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
OUT = ROOT/'.runtime/cleanup-post483593a-small'
PINS = {
    'READ-ONLY-FREEZE.json':(990,'9629061a320a3649045137c8dfd13169ddb2c6dd1f3daa8d809065a26f57dee5'),
    'READ-ONLY-PROPOSAL.json':(57528,'37c98ddef22b6bc96d76e2ace27e267de2f8c09bd7d625b194da52c2d17d9ae9'),
    'prepare_read_only.py':(10321,'ba82a91c87629de59a38584a3e81a26392ccfd36f8e54c386cd50fd84c6533d1'),
    'README.md':(2098,'dd7c8a27e71add6ff25dee23c95fff712d0fc1e2e6d32450549ee50ec09465e6'),
}
assert sys.version_info[:3] == (3,14,5)
assert Path(sys.executable) == Path(r'C:\Users\Opera\AppData\Local\Python\pythoncore-3.14-64\python.exe')
assert not (OUT/'EXECUTION.json').exists(), 'Consumed executor cannot be replayed.'
for name,pin in PINS.items():
    raw=(OUT/name).read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest()) == pin
spec=importlib.util.spec_from_file_location('_small_cleanup_readonly',OUT/'prepare_read_only.py')
checks=importlib.util.module_from_spec(spec); spec.loader.exec_module(checks)
proposal=json.loads((OUT/'READ-ONLY-PROPOSAL.json').read_bytes())
assert proposal['candidate_count']==8 and proposal['candidate_bytes']==308842
assert proposal['directory_count']==0 and not proposal['rejected']
before_refs=checks.refs()
checks.verify(proposal['registry']['proof'])
assert checks.run('git','show',checks.COMMIT+':evidence/cloud/2026-10-07/RECEIPTS.json') == checks.verify(proposal['registry']['proof'])
checks.verify(proposal['original_proposal'])
names=[Path(row['source']['path']).name for row in proposal['rows']]
assert len(set(names))==8
# Fresh bounded reference check: legitimate new proposal edits are permitted,
# while the eight original source physical identities may never be rebased.
for name in checks.ACTIVE:
    text=(ROOT/name).read_text(encoding='utf-8')
    assert not any(leaf in text for leaf in names), name
for directory in checks.CODE_DIRS:
    for path in (ROOT/directory).glob('*'):
        if path.is_file() and path.suffix in ('.py','.ps1','.sh'):
            text=path.read_text(encoding='utf-8',errors='replace')
            assert not any(leaf in text for leaf in names), str(path)
for row in proposal['rows']:
    path=Path(row['source']['path'])
    assert path.parent == ROOT/'.runtime/cloud-reports'
    assert path.resolve(strict=True).is_relative_to(ROOT/'.runtime/cloud-reports')
    raw=checks.verify(row['source'])
    assert checks.verify(row['archive'])==raw
    relative=row['archive_relative']
    assert Path(relative).parts[0]=='evidence'
    index=checks.run('git','ls-files','--stage','--',relative).decode().strip()
    mode,blob,stage=index.split('\t')[0].split()
    assert mode=='100644' and stage=='0' and blob==row['git']['index_blob']
    assert checks.run('git','rev-parse',checks.COMMIT+':'+relative).decode().strip()==blob
    assert checks.run('git','cat-file','blob',blob)==raw
result={'schema':'small-eight-receipt-cleanup-execution-v1','status':'preflight_complete',
        'commit':checks.COMMIT,'started_utc':datetime.now(timezone.utc).isoformat(),
        'publication_before':before_refs,'planned_files':8,'planned_logical_bytes':308842,
        'removed':[],'errors':[],'directory_count':0,
        'scope':'Only exact original single-link receipt duplicates with published byte-identical archives. No physical disk-free measurement.'}
# Reserve durable one-use receipt before the first mutation.
with (OUT/'EXECUTION.json').open('x',encoding='utf-8') as stream:
    json.dump(result,stream,indent=2);stream.write('\n')

def save():
    temp=OUT/'execution-state.tmp'
    temp.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    temp.replace(OUT/'EXECUTION.json')

try:
    for row in proposal['rows']:
        checks.verify(row['source']); checks.verify(row['archive'])
        path=Path(row['source']['path'])
        path.unlink()
        try:
            path.lstat()
        except FileNotFoundError:
            pass
        else:
            raise ValueError('Selected source remains present: '+str(path))
        result['removed'].append({'path':str(path),'bytes':row['source']['bytes'],
                                  'sha256':row['source']['sha256'],'archive_relative':row['archive_relative']})
        save()
    for row in proposal['rows']:
        checks.verify(row['archive'])
    checks.verify(proposal['registry']['proof'])
    checks.verify(proposal['original_proposal'])
    result['publication_after']=checks.refs()
    result.update(status='complete',removed_files=len(result['removed']),
                  removed_logical_bytes=sum(row['bytes'] for row in result['removed']),
                  finished_utc=datetime.now(timezone.utc).isoformat())
except BaseException as error:
    result['status']='failed_after_preflight'
    result['errors'].append(type(error).__name__+': '+str(error))
    save()
    raise
save()
print(json.dumps({'status':result['status'],'removed_files':result['removed_files'],
                  'removed_logical_bytes':result['removed_logical_bytes'],'directories':0,
                  'retained_archives_rechecked':8,'publication_after':result['publication_after']}))
