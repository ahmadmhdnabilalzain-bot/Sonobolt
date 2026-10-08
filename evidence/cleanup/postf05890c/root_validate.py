"""One-use validation against original physical/SHA evidence, not a rebased audit."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
COMMIT='f05890cffb55c1850bc6d6029793d196257a92d5'
FREEZE={'bytes':1073,'sha256':'a2b36d818d1c8792db03d2cd9e29679a7ab610e1aa1a9b39fa044d921c9628fc'}
raw=(HERE/'prepare_read_only_audit.py').read_bytes()
assert len(raw)==14729 and hashlib.sha256(raw).hexdigest()=='fd84d03bdafc2af2e8cc2aca0565b7cd49fa8c779faf706ba46792c1120351fc'
spec=importlib.util.spec_from_file_location('fresh_duplicate_helpers',HERE/'prepare_read_only_audit.py')
helper=importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)

def main():
    assert sys.version_info[:3]==(3,14,5)
    mode=sys.argv[1]
    assert mode in ('pre','one','post')
    raw,_=helper.read_bound(HERE/'READ-ONLY-FREEZE.json')
    assert helper.digest(raw)==FREEZE
    for name,expected in json.loads(raw)['files'].items():
        value,_=helper.read_bound(HERE/name)
        assert helper.digest(value)==expected,name
    audit=json.loads((HERE/'READ-ONLY-AUDIT.json').read_bytes())
    allow=json.loads((HERE/'DELETE-ALLOWLIST.json').read_bytes())
    assert len(audit['rows'])==allow['count']==31
    assert sum(r['source']['bytes'] for r in audit['rows'])==allow['logical_bytes']==452303
    expected=[{'path':r['source']['path'],'bytes':r['source']['bytes'],
        'sha256':r['source']['sha256'],'physical':r['source']['physical'],
        'archive_path':r['archive']['path'],'archive_relative':r['archive_relative'],
        'git':r['git']} for r in audit['rows']]
    assert allow['files']==expected
    if mode=='one':
        rows=[r for r in audit['rows'] if r['source']['path']==sys.argv[2]]
        assert len(rows)==1 and (HERE/'ROOT-PREFLIGHT.json').is_file()
        for proof in (rows[0]['source'],rows[0]['archive']):
            _,observed=helper.read_bound(Path(proof['path']))
            assert observed==proof,proof['path']
        print(json.dumps({'status':'original_physical_and_full_bytes_match','path':sys.argv[2]}))
        return
    names=[r['archive_relative'] for r in audit['rows']]
    index=helper.parse_git_rows(helper.git('ls-files','--stage','--',*names),index=True)
    commit=helper.parse_git_rows(helper.git('ls-tree','-r','--full-tree',COMMIT,'--',*names),index=False)
    assert set(index)==set(commit)==set(names)
    blobs={oid:helper.digest(helper.git('cat-file','blob',oid)) for oid in set(index.values())|set(commit.values())}
    for row in audit['rows']:
        name=row['archive_relative']
        assert index[name]==row['git']['index_blob'] and commit[name]==row['git']['commit_blob']
        expected={k:row['source'][k] for k in ('bytes','sha256')}
        assert blobs[index[name]]==blobs[commit[name]]==expected
    assert len(audit['retained_authorities'])==214
    proofs=[r['archive'] for r in audit['rows']]+audit['retained_authorities']+[audit[k] for k in ('family_manifest','production_manifest','public_manifest')]
    targets={r['source']['path'] for r in audit['rows']}
    assert not targets & {r['path'] for r in proofs}
    if mode=='pre': proofs += [r['source'] for r in audit['rows']]
    for proof in proofs:
        _,observed=helper.read_bound(Path(proof['path']))
        assert observed==proof,proof['path']
    for relative,count in audit['counts'].items():
        observed={str(p) for p in helper.files_under(ROOT/relative)}
        expected={p for p in targets if Path(p).is_relative_to(ROOT/relative)} if mode=='pre' else set()
        assert observed==expected and (len(observed)==count if mode=='pre' else not observed)
    assert helper.git('rev-parse','HEAD').decode().strip()==COMMIT
    assert helper.git('rev-parse','origin/main').decode().strip()==COMMIT
    if mode=='pre':
        assert not (HERE/'ROOT-PREFLIGHT.json').exists()
        assert helper.git('ls-remote','origin','refs/heads/main').decode().split()[0]==COMMIT
        result=subprocess.run(['gh','api','repos/ahmadmhdnabilalzain-bot/djai-engine/commits/main','--jq','.sha'],cwd=ROOT,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        assert result.stdout.decode().strip()==COMMIT
    else:
        assert (HERE/'ROOT-PREFLIGHT.json').is_file()
        assert all(not Path(p).exists() and not Path(p).is_symlink() for p in targets)
        journal=json.loads((HERE/'ROOT-DELETED-FILES.json').read_bytes().decode('utf-8-sig'))
        assert journal['files']==[{k:r['source'][k] for k in ('path','bytes','sha256')} for r in audit['rows']]
    receipt={'status':'fresh_preflight_clear_no_deletion' if mode=='pre' else '31_exact_duplicates_deleted_214_authorities_unchanged',
        'utc':datetime.now(timezone.utc).isoformat(),'python':sys.version,'published_commit':COMMIT,
        'files':31,'logical_bytes':452303,'retained_authorities':214,'production_rows':127,
        'original_physical_and_bytes':'matched without rebasing','directories_deleted':False,'physical_free_space_claim':False}
    with (HERE/('ROOT-PREFLIGHT.json' if mode=='pre' else 'ROOT-POSTFLIGHT.json')).open('x',encoding='utf-8',newline='\n') as stream:
        stream.write(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt))

if __name__=='__main__': main()
