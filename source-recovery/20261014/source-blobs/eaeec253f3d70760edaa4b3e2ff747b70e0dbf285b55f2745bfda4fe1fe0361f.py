"""Retain exact existing owned synthetic buffers beyond pytest rotation."""
import hashlib,json
from pathlib import Path
root=Path.cwd();dest=root/'.runtime/installed-beat-inputs';assert not dest.exists()
pins={'owned-0.wav':(11289688,'57f9563e27c031360468ac40a6257d3a7134350fb55b457a0b10ef6ee45493f8'),'owned-1.wav':(11044264,'992124d17f3228217528e06a74ae27f134a546caca0031679a756df41188f6eb')}
selected={}
for name,pin in pins.items():
    for path in sorted((root/'.runtime/temp/pytest-of-vscode').glob('pytest-*/variable-owned-tones0/'+name),reverse=True):
        if path.is_symlink() or path.resolve()!=path or path.stat().st_size!=pin[0]:continue
        before=path.stat();raw=path.read_bytes();after=path.stat()
        if before!=after:continue
        if (len(raw),hashlib.sha256(raw).hexdigest())==pin:selected[name]=(path,raw);break
    assert name in selected,name
dest.mkdir(exist_ok=False);rows=[]
for name,(path,raw) in selected.items():
    output=dest/name
    with output.open('xb') as stream:stream.write(raw)
    copied=output.read_bytes();assert copied==raw and path.read_bytes()==raw
    rows.append({'path':str(output),'bytes':len(copied),'sha256':hashlib.sha256(copied).hexdigest(),'copied_from':str(path),'scope':'Literal existing synthetic fixture buffer; no audio/model processing.'})
value=(json.dumps({'schema':'retained-owned-beat-inputs-v1','files':rows},indent=2)+'\n').encode()
with (dest/'MANIFEST.json').open('xb') as stream:stream.write(value)
print(json.dumps({'files':rows,'manifest_bytes':len(value),'manifest_sha256':hashlib.sha256(value).hexdigest()}))
