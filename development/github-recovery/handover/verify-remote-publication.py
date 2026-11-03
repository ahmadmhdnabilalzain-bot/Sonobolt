"""Read-only source/package verification. No application imports or execution."""
import ast, base64, hashlib, json, pathlib, subprocess, sys, zipfile

p = pathlib.Path(sys.argv[1])
m = json.loads((p/'MANIFEST.json').read_bytes())
repo = 'ahmadmhdnabilalzain-bot/djai-engine'
relay = pathlib.Path('C:/Users/Opera/Projects/DJAI/.runtime/intro-corpus-20261014/github-sync.git')
def sha(b): return hashlib.sha256(b).hexdigest()
def gh(path):
    return json.loads(subprocess.check_output(['gh','api','repos/'+repo+'/'+path]))
def git(*args):
    return subprocess.check_output(['git','--git-dir='+str(relay),*args])
head, parent = m['head'], m.get('parent',m.get('parent_commit'))
files = m.get('files') or ({row['path']:row for row in m['paths']} if 'paths' in m else {row['path']:row['after'] for row in m['changed_files']})
if isinstance(files, list):
    files = {row['path']:row for row in files}
canonical_changed = m.get('canonical_changed_bodies', [])
if m.get('test_membership_unchanged_one_reviewed_body'):
    assert head == 'ba6c8dd3e13ee9153d719fe876646cdd2c43a99a'
    assert sha(git('show', head+':tests/test_separation.py')) == '41926a15b5ea5e4d9bfead3e3e47b4137d9f943834de765630d2767defff3dd5'
    canonical_changed = ['tests/test_separation.py']
canonical_base = m.get('qualified_software_ancestor', parent)
branch = m['branch'].removeprefix('refs/heads/')
assert git('rev-parse',head+'^').decode().strip()==parent
assert set(git('diff','--name-only',parent,head).decode().splitlines())==set(files)
assert set(git('diff','--name-only',canonical_base,head,'--','src','tests').decode().splitlines())==set(canonical_changed)
subprocess.run(['git','--git-dir='+str(relay),'--attr-source='+head,'diff','--check',parent,head],check=True)
assert gh('git/ref/heads/'+branch)['object']['sha']==head
commit=gh('git/commits/'+head)
assert [r['sha'] for r in commit['parents']]==[parent]
rows={}
for name, expected in files.items():
    raw=git('show',head+':'+name)
    assert len(raw)==expected['bytes'] and sha(raw)==expected['sha256']
    if name.endswith('.py'): ast.parse(raw)
    published=gh('contents/'+name+'?ref='+head)
    b=base64.b64decode(published['content'])
    expected_blob = expected.get('git_blob') or git('rev-parse',head+':'+name).decode().strip()
    assert b==raw and published['sha']==expected_blob
    rows[name]={'bytes':len(b),'sha256':sha(b),'git_blob':published['sha']}
receipt={'schema':'root-exact-remote-source-readback-v1','head':head,'parent':parent,
         'branch':branch,'files':rows,'git_diff_check_exit':0,
         'source_and_test_trees_unchanged':not canonical_changed,
         'canonical_unchanged_relative_to':canonical_base,
         'canonical_changed_bodies':canonical_changed,'functional_execution':False,
         'musical_or_merge_qualified':False}
(p/'ROOT-REMOTE-READBACK.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8')
print(json.dumps({**{k:v for k,v in receipt.items() if k!='files'},'published_file_count':len(rows)}))
