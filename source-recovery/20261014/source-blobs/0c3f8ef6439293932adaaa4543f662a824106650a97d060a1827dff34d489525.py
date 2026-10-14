"""Verify original listening bundle and copy only its explicit exports locally."""
import hashlib
import json
from pathlib import Path
import zipfile

base=Path(__file__).resolve().parent
archive=base/'LISTENING-EXPORTS.zip'
expected='25a557b722c0dee9342e507cf79f60721cc53f076b5e0c3271c797cb33818ade'
target=base.parents[1]/'demo-output/three-song-second-chorus'
if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:raise ValueError('Original listening archive changed')
with zipfile.ZipFile(archive) as z:
    names=z.namelist()
    manifest=json.loads(z.read('LISTENING-MANIFEST.json'))
    if len(names)!=len(set(names)) or set(names)!={'LISTENING-MANIFEST.json',*(r['name'] for r in manifest['files'])}:
        raise ValueError('Listening inventory changed')
    receipt=json.loads(z.read('EXPORT-RECEIPT.json'))
    declared={Path(r['mp3']['path']).name:r['mp3'] for r in receipt['exports']}
    for row in manifest['files']:
        if Path(row['name']).name!=row['name']:raise ValueError('Unsafe export filename')
        data=z.read(row['name'])
        if len(data)!=row['bytes'] or hashlib.sha256(data).hexdigest()!=row['sha256']:raise ValueError('Export member changed')
        if row['name'].endswith('.mp3') and any(row[k]!=declared[row['name']][k] for k in ('bytes','sha256')):
            raise ValueError('Listening member differs from completed export authority')
        with (target/row['name']).open('xb') as f:f.write(data)
        if hashlib.sha256((target/row['name']).read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Delivered copy differs')
    with (target/'LISTENING-MANIFEST.json').open('x',encoding='utf-8') as f:json.dump(manifest,f,indent=2)
print(json.dumps({'delivery_folder':str(target),'original_archive_sha256':expected,'files':manifest['files'],'all_copy_hashes_match':True},indent=2))
