from pathlib import Path
import json,zipfile,hashlib
root=Path.cwd(); out=root/'.runtime/el-haraka-correction-20261014'
sep=json.loads((root/'.runtime/el-haraka-intro-20261014/final-local-separation.json').read_text())
files={'source.mp3':Path(sep['source']),'canonical.wav':Path(sep['canonical_path'])}
files.update({row['name']+'.wav':Path(row['path']) for row in sep['stems']})
hashes={}
with zipfile.ZipFile(out/'assets.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as bundle:
    for name,path in files.items():
        with path.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
        expected=sep['source_sha256'] if name=='source.mp3' else sep['canonical_sha256'] if name=='canonical.wav' else next(r['sha256'] for r in sep['stems'] if r['name']+'.wav'==name)
        assert digest==expected,name
        hashes[name]=digest;bundle.write(path,name)
    bundle.writestr('separation-original.json',json.dumps(sep,indent=2)); bundle.writestr('ASSET-HASHES.json',json.dumps(hashes,indent=2))
    bundle.write(root/'.runtime/el-haraka-intro-20261014/returned-final/grid.json','grid.json')
with (out/'assets.zip').open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
(out/'ASSETS.json').write_text(json.dumps({'sha256':digest,'files':hashes},indent=2))
print(json.dumps({'archive_sha256':digest,'bytes':(out/'assets.zip').stat().st_size}))
