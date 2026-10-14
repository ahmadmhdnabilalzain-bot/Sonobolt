from pathlib import Path
import hashlib,json,os,stat,subprocess
root=Path.cwd();out=root/'.runtime/discovery-current-ci-publication-active-after-review'
held={};h=lambda b:hashlib.sha256(b).hexdigest()
def hold(p):
 s=p.lstat();before=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
 assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
 parents=[(str(x),x.lstat().st_dev,x.lstat().st_ino,x.lstat().st_mode) for x in p.parents]
 with p.open('rb') as f:
  z=os.fstat(f.fileno());fd=(z.st_dev,z.st_ino,z.st_mode,z.st_nlink,z.st_size,z.st_mtime_ns,z.st_ctime_ns);assert fd[:6]==before[:6]
  raw=f.read();z=os.fstat(f.fileno());assert fd==(z.st_dev,z.st_ino,z.st_mode,z.st_nlink,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 z=p.lstat();assert before==(z.st_dev,z.st_ino,z.st_mode,z.st_nlink,z.st_size,z.st_mtime_ns,z.st_ctime_ns)
 assert parents==[(str(x),x.lstat().st_dev,x.lstat().st_ino,x.lstat().st_mode) for x in p.parents]
 held[str(p)]=(raw,before,parents);return raw

def git(*args,input=None):return subprocess.run(['git','--no-optional-locks',*args],cwd=root,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
head=git('rev-parse','HEAD').decode().strip();assert head=='799b02783963bfb45860f9eb19f8088c885f9ec9'
parent=git('rev-parse','HEAD^').decode().strip();assert parent=='ccba761a9873da6a04a98e4c34831a05f66442c0'
index=hold(root/'.git/index'); assert not git('diff','--cached','--name-only');assert not git('status','--porcelain=v1','--untracked-files=no')
raw=hold(out/'ACTIVE-AFTER-PUBLICATION-INTAKE.json');assert h(raw)=='3fb95cd36e8e45f92ae136053d7715c424d14d090f1d346d55e0901a7b099204'
intake=json.loads(raw);rows=intake['rows'];assert len(rows)==646
pathraw=hold(out/'STAGE-PATHSPEC.nul');paths=[p.decode() for p in pathraw.split(b'\0') if p];assert len(paths)==35
changed=[x.decode() for x in git('diff-tree','--no-commit-id','--name-only','-r','-z','HEAD').split(b'\0') if x]
assert sorted(changed)==sorted(paths)
requests=b''.join((head+':'+r['path']+'\n').encode() for r in rows)
blobs=git('cat-file','--batch',input=requests);pos=0;committed=[];doc=None
for row in rows:
 end=blobs.index(b'\n',pos);oid,typ,size=blobs[pos:end].split();assert typ==b'blob';size=int(size);pos=end+1;blob=blobs[pos:pos+size];pos+=size;assert blobs[pos:pos+1]==b'\n';pos+=1
 p=root/row['path'];live=hold(p);assert live==blob,row['path']
 observed={'path':row['path'],'bytes':len(blob),'sha256':h(blob)}
 if row['path']=='docs/PROGRESS.md':
  prior=row['expected_after'];assert h(blob[:prior['bytes']])==prior['sha256']
  doc={'previous_reference':prior,'current_reference':observed,'change':'Exactly1387 appended bytes; entire prior body remains exact. Actual local23 installation and future exact-head CI distinction remain explicit.','appended_bytes':len(blob)-prior['bytes'],'append_sha256':h(blob[prior['bytes']:])}
 else:assert observed==row['expected_after'],row['path']
 if row['path'] in paths:committed.append({**observed,'git_blob_oid':oid.decode()})
assert pos==len(blobs)
for prefix,n in [('src/djai',116),('tests',126),('scripts',53)]:assert len(list((root/prefix).rglob('*.py')))==n
for p,(raw,stamp,parents) in list(held.items()):assert hold(Path(p))==raw and held[p][1:]==(stamp,parents)
assert git('rev-parse','HEAD').decode().strip()==head and hold(root/'.git/index')==index
assert not git('diff','--cached','--name-only') and not git('status','--porcelain=v1','--untracked-files=no')
receipt={'schema':'discovery-current-ci-published-local-commit-independent-v1','status':'CLEAR_LOCAL_COMMIT_799B_EXACT_REVIEWED_PUBLICATION_SCOPE','head':head,'parent':parent,'reviewed_intake_reference':{'path':(out/'ACTIVE-AFTER-PUBLICATION-INTAKE.json').relative_to(root).as_posix(),'bytes':len(held[str(out/'ACTIVE-AFTER-PUBLICATION-INTAKE.json')][0]),'sha256':'3fb95cd36e8e45f92ae136053d7715c424d14d090f1d346d55e0901a7b099204'},'required646_blobs_equal_current_held_worktree':True,'required645_non_doc_blobs_equal_prior_reviewed_expected_after':True,'exact35_commit_paths_equal_allowlist':True,'committed_path_references':committed,'docs':doc,'index_empty_staged_diff_and_body_stable':True,'tracked_worktree_clean':True,'counts':{'required_files':646,'changed_paths':35,'production_sources':116,'permanent_tests':126,'scripts':53,'current_closure':534,'code_files':330},'read_only_git':True,'target_imports':False,'tests_or_numerics':False,'cloud_or_github_probe':False,'remote_push_independently_verified':False,'ci_run':'38037876634 root-reported dispatch; no actual outcome qualification by this review','natural_acceptance':False,'merge_clearance':False,'findings':[]}
p=out/'COMMITTED-799B-REVIEW.json';b=(json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode()
with p.open('xb') as f:f.write(b)
print(str(p.relative_to(root)),len(b),h(b))
