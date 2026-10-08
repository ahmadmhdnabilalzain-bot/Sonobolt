"""Consume the twelve reviewed published duplicates exactly once."""
from datetime import datetime,timezone
import hashlib,importlib.util,json,sys
from pathlib import Path
ROOT=Path(r'C:\Users\Opera\Projects\DJAI'); OUT=ROOT/'.runtime/cleanup-post04e30b0'
assert sys.version_info[:3]==(3,14,5)
assert Path(sys.executable)==Path(r'C:\Users\Opera\AppData\Local\Python\pythoncore-3.14-64\python.exe')
assert not (OUT/'EXECUTION.json').exists(),'Consumed executor cannot be replayed.'
helper=(OUT/'prepare.py').read_bytes()
assert hashlib.sha256(helper).hexdigest()=='e97274f4d3a259c59889ddf38595b92acde6c092f2550a276f23bd2f37cedd05'
raw=(OUT/'PROPOSAL.json').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(60512,'f697f1aec04a068e3154fd417e1583c1e9224d4028f6421e6c6947c77d9c5ab0')
spec=importlib.util.spec_from_loader('_twelve_cleanup_checks',loader=None)
checks=importlib.util.module_from_spec(spec); checks.__file__=str(OUT/'prepare.py')
exec(compile(helper,str(OUT/'prepare.py'),'exec'),checks.__dict__)
proposal=json.loads(raw)
assert proposal['candidate_count']==12 and proposal['candidate_logical_bytes']==456666 and proposal['directory_count']==0
before_refs=checks.refs(); checks.verify(proposal['registry']); checks.active_references()
protected_pins={
    'result.json':(15133,'52e43a9ade050d9e60a912fca97639ec683e068ccef6dd06dd8abc67dad5a991'),
    'stdout.txt':(2266,'6cbf4aa3e3615b32eb79bdb7047a1aefa819943dde01eb23ea058b2ae274c7f5'),
    'stderr.txt':(0,'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
    'tests.xml':(243438,'86e3986b9a41409e3ac5afd299bbeae4160ef33dc8fc2a3e9e5ac7f8fcbb1216')}
authority_raw,authority_proof=checks.read_bound(ROOT/'development/paired-word-overlap-tests/SOURCE-PINS.json')
authority=json.loads(authority_raw)['files']; protected=[]
for suffix,pin in protected_pins.items():
    relative='.runtime/cloud-reports/observed-word-production-full-compatible-'+suffix
    assert (authority[relative]['bytes'],authority[relative]['sha256'])==pin
    value,proof=checks.read_bound(ROOT/relative)
    assert (len(value),hashlib.sha256(value).hexdigest())==pin
    protected.append(proof)
for row in proposal['rows']:
    path=Path(row['source']['path'])
    assert path.parent==ROOT/'.runtime/cloud-reports'
    assert path.resolve(strict=True).is_relative_to(ROOT/'.runtime/cloud-reports')
    source=checks.verify(row['source']); assert checks.verify(row['archive'])==source
    assert checks.run('git','cat-file','blob',row['index_blob'])==source
    assert checks.run('git','rev-parse',checks.COMMIT+':'+row['archive_relative']).decode().strip()==row['index_blob']
result={'schema':'twelve-published-duplicate-cleanup-execution-v1','status':'preflight_complete',
    'commit':checks.COMMIT,'started_utc':datetime.now(timezone.utc).isoformat(),
    'publication_before':before_refs,'planned_files':12,'planned_logical_bytes':456666,'directory_count':0,
    'removed':[],'errors':[],'retained_active_group':proposal['retained_active_group'],
    'protected_original_physical_proofs':protected,'protected_authority':authority_proof,
    'scope':'Only exact published duplicate immediate files. No model, media, environment, source, directory or active full-suite receipt deletion. Logical file bytes only; no physical free-space measurement.'}
with (OUT/'EXECUTION.json').open('x',encoding='utf-8') as stream: json.dump(result,stream,indent=2); stream.write('\n')
def save():
    temp=OUT/'execution-state.tmp'; temp.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8'); temp.replace(OUT/'EXECUTION.json')
try:
    for row in proposal['rows']:
        checks.verify(row['source']); checks.verify(row['archive'])
        path=Path(row['source']['path'])
        assert path.parent==ROOT/'.runtime/cloud-reports' and path.resolve(strict=True).is_relative_to(path.parent)
        assert checks.physical(path)==row['source']['physical']
        path.unlink()
        try: path.lstat()
        except FileNotFoundError: pass
        else: raise ValueError('Selected source remains present: '+str(path))
        result['removed'].append({'path':str(path),'bytes':row['source']['bytes'],'sha256':row['source']['sha256'],'archive_relative':row['archive_relative']}); save()
    for row in proposal['rows']: checks.verify(row['archive'])
    for proof in protected: checks.verify(proof)
    checks.verify(authority_proof)
    checks.verify(proposal['registry'])
    result['publication_after']=checks.refs()
    result.update(status='complete',removed_files=len(result['removed']),removed_logical_bytes=sum(r['bytes'] for r in result['removed']),finished_utc=datetime.now(timezone.utc).isoformat()); save()
except BaseException as error:
    result['status']='failed_after_preflight'; result['errors'].append(type(error).__name__+': '+str(error)); save(); raise
print(json.dumps({'status':result['status'],'removed_files':result['removed_files'],'removed_logical_bytes':result['removed_logical_bytes'],'directories':0,'retained_archives':12,'retained_active_raw_files':4,'publication_after':result['publication_after']}))
