"""Exclusively retain fresh exact pytest238 synthetic buffers; old235 not rebased."""
import hashlib,json
from pathlib import Path
root=Path.cwd();base=root/'.runtime/temp/pytest-of-vscode/pytest-238/variable-owned-tones0';dest=root/'.runtime/installed-beat-inputs';assert not dest.exists()
pins={'owned-0.wav':(11289688,'58d531796ecbb27a3a8866ddb97b1762b5b3e95ceef8ca55c83131ec6fc58d64'),'owned-1.wav':(11044264,'89a93439dc658960ebc2930ecfe5cf8b6e2ec4a422c1ac13e72fa9b2260c6936')}
buffers={}
for name,pin in pins.items():
    path=base/name;assert path.resolve()==path and not path.is_symlink()
    before=path.stat();raw=path.read_bytes();assert path.stat()==before
    assert (len(raw),hashlib.sha256(raw).hexdigest())==pin
    buffers[name]=(path,raw,before)
dest.mkdir(exist_ok=False);rows=[]
for name,(path,raw,before) in buffers.items():
    output=dest/name
    with output.open('xb') as stream:stream.write(raw)
    copied=output.read_bytes();assert copied==raw and path.read_bytes()==raw and path.stat()==before
    rows.append({'path':str(output),'bytes':len(copied),'sha256':hashlib.sha256(copied).hexdigest(),'copied_from':str(path),'scope':'Fresh exact original pytest238 synthetic carrier. Not a copy of missing235 buffer, no audio/model processing.'})
value=(json.dumps({'schema':'retained-fresh-owned-beat-inputs-v1','files':rows},indent=2)+'\n').encode()
with (dest/'MANIFEST.json').open('xb') as stream:stream.write(value)
print(json.dumps({'files':rows,'manifest_bytes':len(value),'manifest_sha256':hashlib.sha256(value).hexdigest()}))
