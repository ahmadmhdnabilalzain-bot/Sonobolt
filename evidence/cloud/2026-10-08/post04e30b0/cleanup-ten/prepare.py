"""Prepare exactly twelve published duplicates; retain the four active full-suite leaves."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib,json,stat,subprocess,sys
from pathlib import Path
ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
OUT=ROOT/'.runtime/cleanup-post04e30b0'
COMMIT='04e30b04ed6ac9dd76db0c2f64ed79921ba8f725'
PYTHON=Path(r'C:\Users\Opera\AppData\Local\Python\pythoncore-3.14-64\python.exe')
GROUPS=('observed-word-production-29','observed-word-production-full-initial','observed-word-fixture-compatibility')
NAMES=tuple(group+'-'+suffix for group in GROUPS for suffix in ('result.json','stdout.txt','stderr.txt','tests.xml'))
REGISTRY=ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json'
def run(*args): return subprocess.run(args,cwd=ROOT,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45).stdout
def physical(path):
    assert path.is_absolute() and path.resolve(strict=True)==path
    ancestors=[]
    for parent in reversed(path.parents):
        row=parent.lstat(); attrs=getattr(row,'st_file_attributes',0)
        assert stat.S_ISDIR(row.st_mode) and not stat.S_ISLNK(row.st_mode) and not attrs&0x400
        ancestors.append([str(parent),row.st_dev,row.st_ino,attrs])
    row=path.lstat(); attrs=getattr(row,'st_file_attributes',0)
    assert stat.S_ISREG(row.st_mode) and row.st_nlink==1 and not attrs&0x400
    return {'ancestors':ancestors,'leaf':[row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,row.st_mtime_ns,row.st_ctime_ns,attrs]}
def read_bound(path):
    before=physical(path); raw=path.read_bytes(); assert physical(path)==before
    return raw,{'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'physical':before}
def verify(proof):
    raw,current=read_bound(Path(proof['path'])); assert current==proof
    return raw
def refs():
    commands={'HEAD':('git','rev-parse','HEAD'),'origin_main':('git','rev-parse','origin/main'),
        'remote_main':('git','ls-remote','origin','refs/heads/main'),
        'github_main':('gh','api','repos/ahmadmhdnabilalzain-bot/djai-engine/commits/main','--jq','.sha')}
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=dict(pool.map(lambda pair:(pair[0],run(*pair[1]).decode().strip().split()[0]),commands.items()))
    assert set(rows.values())=={COMMIT}
    return rows
def active_references():
    # Scope excludes declared archival provenance; those records identify the
    # deleted original path but are not runtime consumers.
    files={ROOT/'README.md',ROOT/'PLAN.md',ROOT/'AGENTS.md'}
    for directory in ('src','tests','scripts','docs','development'):
        files.update(p for p in (ROOT/directory).rglob('*') if p.is_file() and p.suffix in {'.py','.ps1','.sh','.json','.md','.txt'})
    hits=[]
    for path in sorted(files):
        text=path.read_text(encoding='utf-8',errors='replace')
        for leaf in NAMES:
            source=ROOT/'.runtime/cloud-reports'/leaf
            if str(source) in text or '.runtime/cloud-reports/'+leaf in text or str(source).replace('\\','\\\\') in text:
                hits.append({'path':path.relative_to(ROOT).as_posix(),'source':leaf})
    assert not hits,hits
    return {'text_files_checked':len(files),'literal_runtime_path_hits':hits,'scope':'Explicit source/tests/scripts/docs/development text; excludes archival provenance and consumed .runtime helpers. Not a universal dynamic reference claim.'}
def main():
    assert sys.version_info[:3]==(3,14,5) and Path(sys.executable)==PYTHON
    assert not (OUT/'PROPOSAL.json').exists() and not (OUT/'EXECUTION.json').exists()
    publication=refs(); registryraw,registryproof=read_bound(REGISTRY)
    assert run('git','show',COMMIT+':'+REGISTRY.relative_to(ROOT).as_posix())==registryraw
    registry=json.loads(registryraw); assert len(registry['files'])==1198
    references=active_references(); rows=[]
    for leaf in NAMES:
        path=ROOT/'.runtime/cloud-reports'/leaf
        assert path.parent==ROOT/'.runtime/cloud-reports' and path.resolve(strict=True).is_relative_to(path.parent)
        raw,proof=read_bound(path)
        found=[row for row in registry['files'] if row.get('original_local_path')==str(path)]
        assert len(found)==1; row=found[0]
        assert (row['bytes'],row['sha256'])==(len(raw),proof['sha256'])
        archive=ROOT/row['tracked_path']; assert archive.is_relative_to(ROOT/'evidence')
        archived,archiveproof=read_bound(archive); assert archived==raw
        index=run('git','ls-files','--stage','--',row['tracked_path']).decode().strip()
        mode,blob,stage=index.split('\t')[0].split(); assert mode=='100644' and stage=='0'
        assert run('git','rev-parse',COMMIT+':'+row['tracked_path']).decode().strip()==blob
        assert run('git','cat-file','blob',blob)==raw
        rows.append({'source':proof,'archive':archiveproof,'archive_relative':row['tracked_path'],'index_blob':blob,'registry_record':row})
    result={'schema':'twelve-published-receipt-cleanup-proposal-v1','status':'read_only_prepared','commit':COMMIT,
        'created_utc':datetime.now(timezone.utc).isoformat(),'publication':publication,'registry':registryproof,
        'candidate_count':len(rows),'candidate_logical_bytes':sum(r['source']['bytes'] for r in rows),'directory_count':0,
        'active_reference_check':references,'rows':rows,
        'retained_active_group':'observed-word-production-full-compatible: four literal files bound by paired-word SOURCE-PINS.json'}
    with (OUT/'PROPOSAL.json').open('x',encoding='utf-8') as stream: json.dump(result,stream,indent=2); stream.write('\n')
    raw=(OUT/'PROPOSAL.json').read_bytes()
    print(json.dumps({'prepared':12,'logical_bytes':result['candidate_logical_bytes'],'proposal_bytes':len(raw),'proposal_sha256':hashlib.sha256(raw).hexdigest(),'publication':publication,'reference_check':references}))
if __name__=='__main__': main()
