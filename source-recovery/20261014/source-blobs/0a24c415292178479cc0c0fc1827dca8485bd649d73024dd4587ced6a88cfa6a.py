import json
from pathlib import Path
import zipfile
import sys
from djai.cache import file_hash
root = Path.cwd()
out = root/'.runtime/el-haraka-intro-20261014'
with zipfile.ZipFile(root/'.runtime/intro-build-20261013/code-vocal.zip') as earlier:
    names = earlier.namelist()
assert len(names) == len(set(names))
hashes = {}
archive_path = out/(sys.argv[1] if len(sys.argv)>1 else 'current-full.zip')
with zipfile.ZipFile(archive_path,'x',compression=zipfile.ZIP_DEFLATED) as archive:
    for name in names:
        path = root/name
        assert path.is_file() and not path.is_symlink(), name
        hashes[name] = file_hash(path)
        archive.write(path,name)
    archive.writestr('CURRENT-FREEZE.json',json.dumps(hashes,indent=2))
(out/(archive_path.stem+'-FREEZE.json')).write_text(json.dumps(hashes,indent=2))
print(json.dumps({'sha256':file_hash(archive_path),'files':len(hashes)}))
