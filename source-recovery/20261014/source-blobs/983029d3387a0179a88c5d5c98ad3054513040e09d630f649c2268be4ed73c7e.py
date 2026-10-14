from pathlib import Path
import hashlib,json,ast
root=Path.cwd();base=root/'.runtime/full-repair-tmp-diagnostic-preparation'
mb=(base/'COMMAND-MANIFEST.json').read_bytes();sb=(base/'SOURCE-SCOPE.json').read_bytes();fb=(base/'SOURCE-FREEZE.json').read_bytes()
assert (len(mb),hashlib.sha256(mb).hexdigest())==(14195,'22febb29feace85b49615df74137ff37a8a426a096734696b735093dd105ce2e')
m=json.loads(mb);s=json.loads(sb);f=json.loads(fb)
for row in f['external_files']:
 p=root/row['path'];b=p.read_bytes();assert (len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256']),row['path']
for row in f['owned_files']:
 p=root/row['path'];b=p.read_bytes();assert (len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256']),row['path']
workflow=(root/'.github/workflows/verify.yml').read_text(encoding='utf-8').replace('\r\n','\n')
step=workflow.split('      - name: Verify repair candidates\n',1)[1].split('      - name: Verify direct publication and original stdout authority\n',1)[0]
selections=[line.strip() for line in step.splitlines() if line.strip().startswith('development/')]
assert selections==s['selected_paths_in_exact_workflow_order']==m['child_command'][12:] and len(selections)==69
assert m['limits']=={'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536,'process_tree_mib':3072,'wait_headroom_seconds':0}
assert m['environment']['TMPDIR']=='/tmp/djai-guarded-temp'
body='''from pathlib import Path
import hashlib,json,os,stat,subprocess,sys,time
ROOT=Path('/workspaces/djai-engine')
DATA=json.loads(%r)
assert Path.cwd().resolve()==ROOT and sys.version_info[:2]==(3,11)
manifest=DATA['manifest'];scope=DATA['scope']
held={}
def hold(path,row):
 first=path.lstat()
 assert stat.S_ISREG(first.st_mode) and first.st_nlink==1 and not path.is_symlink() and path.resolve(strict=True)==path
 parents=[(str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in path.parents]
 assert all(stat.S_ISDIR(p.lstat().st_mode) and not p.is_symlink() for p in path.parents)
 with path.open('rb') as stream:
  fd=os.fstat(stream.fileno());assert (fd.st_dev,fd.st_ino,fd.st_mode,fd.st_nlink,fd.st_size,fd.st_mtime_ns)==(first.st_dev,first.st_ino,first.st_mode,first.st_nlink,first.st_size,first.st_mtime_ns)
  raw=stream.read(first.st_size+1);end=os.fstat(stream.fileno());assert end==fd
 assert path.lstat()==first and parents==[(str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in path.parents]
 assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256'],row['path']
 return first,parents,raw
for row in scope['source_rows']:
 held[row['path']]=hold(ROOT/row['path'],row)
def check_members():
 assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))==scope['production_members']
 assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==scope['permanent_python_members']
 assert sorted({p.relative_to(ROOT).as_posix() for name in scope['candidate_source_scopes'] for p in (ROOT/name).rglob('*.py')})==scope['candidate_python_members']
check_members()
for path in manifest['one_use_paths'].values():
 if isinstance(path,str) and path.startswith('/tmp/'):
  assert not os.path.lexists(path),'One-use output already exists: '+path
for row in scope['source_rows']:assert hold(ROOT/row['path'],row)==held[row['path']]
env=dict(os.environ,**manifest['environment'],PYTHONDONTWRITEBYTECODE='1')
print('Full Repair exact69 preflight complete; launching original600 guard.',flush=True)
finished=subprocess.run(manifest['outer_command'],cwd=ROOT,env=env,stdin=subprocess.DEVNULL)
check_members()
for row in scope['source_rows']:assert hold(ROOT/row['path'],row)==held[row['path']]
print(json.dumps({'outer_returncode':finished.returncode,'source494_unchanged':True,'manifest_sha256':DATA['manifest_sha256']}),flush=True)
raise SystemExit(finished.returncode)
''' % json.dumps({'manifest':m,'scope':s,'manifest_sha256':hashlib.sha256(mb).hexdigest()},sort_keys=True)
ast.parse(body)
p=base/'root_launch_once.py';p.write_text(body,encoding='utf-8')
q={'status':'root_source_review_clear_not_executed','manifest_sha256':hashlib.sha256(mb).hexdigest(),'exact_selections':69,'source_rows':len(s['source_rows']),'launcher':{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()},'scope':'Full selection bounded failfast diagnostic; no CI green or expected test count claim.'}
(base/'ROOT-SOURCE-REVIEW.json').write_text(json.dumps(q,sort_keys=True,indent=2)+'\n',encoding='utf-8');print(json.dumps(q))
