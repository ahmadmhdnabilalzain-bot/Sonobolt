"""Preserve byte-exact reviewed unexecuted intermediate by declared reversal."""
from pathlib import Path
import hashlib
import json
root=Path(r'C:\Users\Opera\Projects\DJAI')
body=(root/'.runtime/install_pyin_reviewed_integration.py').read_text()
def swap(new,old):
    global body
    assert body.count(new)==1
    body=body.replace(new,old)
swap("for row in origin['files'].values():\n    _,proof=read(row);retained.append(proof)\n",'')
swap("original_project,original_project_proof=read(origin['files']['development/pyin-production-integration-candidate/originals/pyproject.toml.txt'])\nretained.append(original_project_proof)","original_project=(FOLDER/'originals/pyproject.toml.txt').read_bytes()")
start=body.index("    with temporary.open('xb') as stream:\n")
end=body.index("    if old is None:assert not os.path.lexists(target)",start)
body=body[:start]+"    with temporary.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())\n    temporary_proof=hold(temporary)\n    assert temporary_proof[0]==raw\n"+body[end:]
swap("simple_ref(RECEIPT,receipt_raw),'installed':17","simple_ref(RECEIPT,RECEIPT.read_bytes()),'installed':17")
raw=body.encode();assert len(raw)==10413
assert hashlib.sha256(raw).hexdigest()=='ede4660eb208d1a36a10755dac76b7c1f9a0d084d6503a37aafb699782399d3c'
folder=root/'.runtime/frozen-unexecuted-pyin-installer-v2';folder.mkdir(exist_ok=False)
with (folder/'install_pyin_reviewed_integration.py.txt').open('xb') as stream:stream.write(raw)
with (folder/'PRESERVATION.json').open('x',encoding='utf-8') as stream:
    json.dump({'schema':'unexecuted-buffer-exact-reconstruction-v1','bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
        'method':'Reverse declared source-only edits; require reviewed exact SHA; original physical continuity not claimed',
        'executed':False},stream,indent=2);stream.write('\n')
print(json.dumps({'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'executed':False}))
