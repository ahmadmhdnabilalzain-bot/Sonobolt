"""Verify source recovery solely from fresh GitHub-fetched Git objects."""
from pathlib import Path
from collections import Counter
import json, hashlib, subprocess

root=Path(__file__).resolve().parent
git=root/'github-readback.git'
allowpath=root/'local-preservation-audit/RECOVERY-PUBLISH-ALLOWLIST.json'
assert hashlib.sha256(allowpath.read_bytes()).hexdigest()=='2d5f4a4b3f2aab2dbe1d2ddddbb46bf3418bc5b1fcfe722462201dec3f966b7d'
members=json.loads(allowpath.read_text())['members']
commit='b6c904474c9933a36b6800117818c17943f39d36'
assert subprocess.check_output(['git','-C',str(git),'rev-parse','HEAD'],text=True).strip()==commit
process=subprocess.Popen(['git','-C',str(git),'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
def blob(spec):
    assert '\n' not in spec
    process.stdin.write(spec.encode()+b'\n');process.stdin.flush()
    header=process.stdout.readline().split()
    assert len(header)==3 and header[1]==b'blob', header
    size=int(header[2]);assert 0<=size<=20*1024**2
    data=process.stdout.read(size)
    assert len(data)==size and process.stdout.read(1)==b'\n'
    return data
manifest=None
for row in members:
    data=blob(commit+':'+row['recovery_branch_path'])
    assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'],row['recovery_branch_path']
    if row['recovery_branch_path'].endswith('/RECOVERY-MANIFEST.json'):
        manifest=json.loads(data)
assert manifest is not None
canonical={}
for row in manifest['records']:
    if row['disposition']=='canonical_git_reference':
        reference=row['canonical_reference'];oid=reference['git_blob_oid']
        expected=(row['bytes'],row['sha256'])
        assert oid not in canonical or canonical[oid]==expected
        canonical[oid]=expected
for oid,(size,sha) in canonical.items():
    data=blob(oid)
    assert len(data)==size and hashlib.sha256(data).hexdigest()==sha,oid
process.stdin.close();assert process.wait()==0
commits={row['canonical_reference']['commit'] for row in manifest['records'] if row['disposition']=='canonical_git_reference'}
for ancestor in commits:
    assert subprocess.run(['git','-C',str(git),'merge-base','--is-ancestor',ancestor,commit]).returncode==0
receipt={'status':'passed_fresh_github_source_recovery','commit':commit,'members_verified':len(members),
         'member_bytes':sum(r['bytes'] for r in members),'canonical_blob_identities_verified':len(canonical),
         'canonical_commits_verified_reachable':sorted(commits),'records':len(manifest['records']),
         'dispositions':dict(Counter(row['disposition'] for row in manifest['records'])),
         'exclusions_are_not_preserved_by_this_packet':True,'cleanup_clearance':False,
         'method':'Fresh authenticated GitHub clone; byte/hash verification via Git blob readback, no application code executed'}
(root/'local-preservation-audit/GITHUB-RECOVERY-VERIFICATION.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
