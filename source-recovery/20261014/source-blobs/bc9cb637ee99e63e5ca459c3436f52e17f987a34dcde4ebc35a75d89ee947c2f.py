"""Reconstruct the exact unexecuted initial buffer from declared source edits."""
from pathlib import Path
import hashlib
import json

root=Path(r'C:\Users\Opera\Projects\DJAI')
body=(root/'.runtime/install_pyin_reviewed_integration.py').read_text()
def swap(new,old):
    global body
    assert body.count(new)==1,(new[:80],body.count(new))
    body=body.replace(new,old)
start=body.index('def destination_parents(path):')
end=body.index('\nreview_refs=[',start)
body=body[:start]+body[end:]
swap('original_targets={}\noriginal_parents={}\n','')
swap('def propose(name,source,new_reference,expected=None):','def propose(name,source,expected=None):')
swap("    assert identity(raw)==(new_reference['bytes'],new_reference['sha256'])\n",'')
swap('    original_parents[target]=destination_parents(target)\n','')
swap('        original_targets[target]=proof[1:]\n','')
swap("    propose(name,path,future['files'][name],base['files'].get(name))","    propose(name,path,base['files'].get(name))")
start=body.index('audio_raw,audio_proof=read(')
end=body.index('proposal_raw,proposal_proof=read(',start)
body=body[:start]+"audio=json.loads((ROOT/'development/pyin-adjacent-current-epoch-candidate/DELTA.json').read_bytes())\narchitecture=json.loads((ROOT/'development/pyin-adjacent-current-authority-candidate/METADATA-CONTRACT.json').read_bytes())\nfor value in audio['files']:propose(value['install_path'],ROOT/value['overlay']['path'],value['original'])\nfor value in architecture['source_changes']:propose(value['install_target'],ROOT/value['proposed']['path'],value['original'])\n"+body[end:]
swap("    propose(row['path'],source,row)","    propose(row['path'],source)")
start=body.index("propose('pyproject.toml'")
end=body.index('check(retained)',start)
body=body[:start]+"propose('pyproject.toml',FOLDER/'pyproject.toml',simple_ref(ROOT/'pyproject.toml',original_project))\nassert len(materials)==17 and len({str(p) for p,_,_ in materials})==17\n"+body[end:]
start=body.index('published=[]\n')
end=body.index('assert sorted(p.relative_to(ROOT).as_posix()',start)
body=body[:start]+"""for target,raw,old in materials:
    if old is None:assert not os.path.lexists(target)
    else:read(old,target)
    temporary=target.with_name(target.name+'.pyin-install-'+uuid.uuid4().hex)
    target.parent.mkdir(parents=True,exist_ok=True)
    with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    if old is None:assert not os.path.lexists(target)
    else:read(old,target)
    os.replace(temporary,target)
    assert hold(target)[0]==raw
"""+body[end:]
start=body.index('receipt_raw=')
end=body.index("print(json.dumps({'receipt':",start)
body=body[:start]+"with RECEIPT.open('x',encoding='utf-8',newline='\\n') as stream:json.dump(result,stream,indent=2,sort_keys=True);stream.write('\\n')\n"+body[end:]
raw=body.encode()
assert len(raw)==7285 and hashlib.sha256(raw).hexdigest()=='cc42d0d9ded6a08f3fd38a71b6f98709d2b6f51226413540ef63b0b0bf15272b'
folder=root/'.runtime/frozen-unexecuted-pyin-installer-v1'
folder.mkdir(exist_ok=False)
with (folder/'install_pyin_reviewed_integration.py.txt').open('xb') as stream:stream.write(raw)
with (folder/'PRESERVATION.json').open('x',encoding='utf-8') as stream:
    json.dump({'schema':'unexecuted-buffer-exact-reconstruction-v1','bytes':7285,'sha256':hashlib.sha256(raw).hexdigest(),
        'method':'Reverse declared source-only edits and require independently reviewed original literal bytes/SHA; original physical continuity is not claimed',
        'executed':False},stream,indent=2);stream.write('\n')
print(json.dumps({'bytes':7285,'sha256':hashlib.sha256(raw).hexdigest(),'executed':False}))
