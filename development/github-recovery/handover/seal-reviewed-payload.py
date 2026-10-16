"""Seal exact reviewed metadata in a separate Git index without checkout changes."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
r=Path(sys.argv[1]);relay=r.parent/'intro-corpus-20261014/github-sync.git'
a=json.loads((r/'ASSEMBLED.json').read_bytes());parent=a['parent']
branch=a.get('branch','codex/mvsep-outro-loop-20261015')
canonical=a.get('canonical_source_parent',parent)
review_raw=(r/'SOURCE-REVIEW.json').read_bytes();review=json.loads(review_raw)
decision=review.get('decision',review.get('status'))
assert type(decision) is str and decision.startswith('ACCEPT_SOURCE') and review['files']==a['files']
out=r/'sealed-publication';out.mkdir(exist_ok=False)
env=dict(os.environ,GIT_INDEX_FILE=str(out/'index'))
def git(*args,data=None):return subprocess.check_output(['git','--git-dir='+str(relay),*args],input=data,env=env)
assert git('rev-parse','refs/heads/'+branch).decode().strip()==parent
git('read-tree',parent);rows=[]
for name,expected in sorted(a['files'].items()):
    b=(r/'assembled'/name).read_bytes()
    assert expected=={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    blob=git('hash-object','-w','--stdin',data=b).decode().strip()
    git('update-index','--add','--cacheinfo','100644',blob,name)
    rows.append({'path':name,**expected,'git_blob':blob})
tree=git('write-tree').decode().strip()
head=git('-c','user.name=DJAI Development','-c','user.email=djai-development@users.noreply.github.com',
    'commit-tree',tree,'-p',parent,data=(sys.argv[2]+'\n').encode()).decode().strip()
direct=set(git('diff','--name-only',parent,head).decode().splitlines())
assert direct and direct<=set(a['files'])
for scope in ('src','tests'):assert git('rev-parse',parent+':'+scope)==git('rev-parse',head+':'+scope)
git('--attr-source='+head,'diff','--check',parent,head)
git('update-ref','refs/heads/'+branch,head,parent)
git('bundle','create',str(out/'source.bundle'),parent+'..refs/heads/'+branch)
git('bundle','verify',str(out/'source.bundle'))
m={'head':head,'parent':parent,'qualified_software_ancestor':canonical,'branch':branch,
    'files':[row for row in rows if row['path'] in direct],'all_payload_files':rows,
    'review_sha256':hashlib.sha256(review_raw).hexdigest(),'git_diff_check':0,'bundle_verify':0,
    'canonical_trees_unchanged':True,'local_target_execution':False,'merge_clearance':False}
(out/'MANIFEST.json').write_text(json.dumps(m,indent=2)+'\n',encoding='utf8');print(json.dumps(m))
