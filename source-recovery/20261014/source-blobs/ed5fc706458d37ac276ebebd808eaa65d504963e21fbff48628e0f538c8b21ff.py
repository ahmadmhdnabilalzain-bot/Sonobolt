"""Verify the exact reviewed index entries before branch publication."""
import hashlib,json,subprocess
from pathlib import Path
root=Path(r'C:\Users\Opera\Projects\DJAI'); assert Path.cwd()==root
def git(*args):return subprocess.check_output(['git',*args],cwd=root)
seal=json.loads((root/'.runtime/discovery-current-ci-publication-active-after-review/ROOT-PUBLICATION-SEAL.json').read_bytes())
rows=seal['stage_paths']; names={r['path'] for r in rows}
assert git('rev-parse','HEAD').decode().strip()==seal['head_before']
actual=set(git('diff','--cached','--name-only','-z').decode().rstrip('\0').split('\0'))
assert actual==names and len(actual)==35
for row in rows:
    p=row['path']; body=(root/p).read_bytes()
    assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256']),p
    index=git('ls-files','--stage','--',p).decode().strip().split()
    assert len(index)==4 and index[1]==row['git_blob'] and index[2]=='0',p
assert not git('diff','--name-only','-z')
subprocess.run(['git','diff','--cached','--check'],cwd=root,check=True)
receipt={'status':'exact_35_index_entries_verified','source_files':35,'head_before':seal['head_before'],'diff_cached_check_exit':0,'media_or_runtime_in_index':False,'commit_or_push':False}
with (root/'.runtime/discovery-current-ci-publication-active-after-review/ROOT-STAGE-VERIFIED.json').open('x',encoding='utf-8') as stream:json.dump(receipt,stream,indent=2)
print(json.dumps(receipt))
