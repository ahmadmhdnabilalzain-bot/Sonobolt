"""Create an isolated Git recovery branch from an exact reviewed file allowlist.

This performs source preservation only; it does not build or execute DJAI.
"""
from pathlib import Path, PurePosixPath
import hashlib, json, subprocess, time

root=Path(__file__).resolve().parent
bare=root/'github-sync.git'
allow=root/'local-preservation-audit/RECOVERY-PUBLISH-ALLOWLIST.json'
assert hashlib.sha256(allow.read_bytes()).hexdigest() == '2d5f4a4b3f2aab2dbe1d2ddddbb46bf3418bc5b1fcfe722462201dec3f966b7d'
members=json.loads(allow.read_text())['members']
assert len(members)==3037
branch='refs/heads/codex/local-source-recovery-20261014'
base='25895a79fe0328fe981e8564ac95d897c324376d'
assert subprocess.run(['git','-C',str(bare),'show-ref','--verify','--quiet',branch]).returncode==1
process=subprocess.Popen(['git','-C',str(bare),'fast-import','--quiet'],stdin=subprocess.PIPE)
stream=process.stdin
stream.write(f'commit {branch}\ncommitter DJAI source preservation <noreply@github.com> {int(time.time())} +0000\n'.encode())
message=b'Preserve unpublished local source versions; archival branch only\n'
stream.write(f'data {len(message)}\n'.encode()+message+b'\n'+f'from {base}\n'.encode())
expected={}
try:
    for row in members:
        path=Path(row['local_path']).resolve(strict=True)
        assert path.is_relative_to((root/'local-preservation-audit/recovery-tree').resolve())
        target=row['recovery_branch_path']
        assert PurePosixPath(target).as_posix()==target and target.startswith('source-recovery/20261014/')
        assert '..' not in PurePosixPath(target).parts and '\n' not in target and ' ' not in target
        assert target not in expected and 0 <= row['bytes'] <= 20*1024**2
        content=path.read_bytes()
        assert len(content)==row['bytes'] and hashlib.sha256(content).hexdigest()==row['sha256']
        expected[target]=hashlib.sha1(f'blob {len(content)}\0'.encode()+content).hexdigest()
        stream.write(f'M 100644 inline {target}\ndata {len(content)}\n'.encode())
        stream.write(content);stream.write(b'\n')
    stream.write(b'\ndone\n');stream.close()
    assert process.wait()==0
except BaseException:
    stream.close();process.wait();raise
commit=subprocess.check_output(['git','-C',str(bare),'rev-parse',branch],text=True).strip()
tree=subprocess.check_output(['git','-C',str(bare),'ls-tree','-rz',commit,'source-recovery/20261014']).split(b'\0')
observed={}
for line in tree:
    if not line:continue
    meta,target=line.split(b'\t',1)
    mode,kind,oid=meta.split()
    assert mode==b'100644' and kind==b'blob'
    observed[target.decode()]=oid.decode()
assert observed==expected
receipt={'status':'local_git_recovery_branch_verified_not_published','branch':branch,'commit':commit,
         'base':base,'members':len(expected),'bytes':sum(r['bytes'] for r in members),
         'allowlist_sha256':hashlib.sha256(allow.read_bytes()).hexdigest(),
         'source_blob_git_identities':expected,'cleanup_clearance':False}
(root/'local-preservation-audit/RECOVERY-GIT-BRANCH.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({k:receipt[k] for k in ('status','branch','commit','members','bytes','cleanup_clearance')}))
