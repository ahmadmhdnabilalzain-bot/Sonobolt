import json,pathlib,hashlib,zipfile
archive=pathlib.Path('/tmp/djai-el-haraka-correction-assets-20261014.zip');root=pathlib.Path('/tmp/djai-el-haraka-correction-assets-20261014')
assert not root.exists()
with archive.open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()=='6364ebdba58778131a01dc4f8a712752dfbb738b0924c4464f38ee03a82d1b8c'
with zipfile.ZipFile(archive) as bundle:
    names=bundle.namelist();assert len(names)==len(set(names))
    assert sum(i.file_size for i in bundle.infolist())<1024**3
    for i in bundle.infolist():assert (root/i.filename).resolve().is_relative_to(root) and i.file_size<128*1024**2
    bundle.extractall(root)
hashes=json.loads((root/'ASSET-HASHES.json').read_text())
for name,digest in hashes.items():
    with (root/name).open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==digest,name
sep=json.loads((root/'separation-original.json').read_text());sep['source']=str(root/'source.mp3');sep['canonical_path']=str(root/'canonical.wav')
for row in sep['stems']:row['path']=str(root/(row['name']+'.wav'))
(root/'separation.json').write_text(json.dumps(sep,indent=2));print(json.dumps({'status':'verified','assets':len(hashes),'root':str(root)}))
