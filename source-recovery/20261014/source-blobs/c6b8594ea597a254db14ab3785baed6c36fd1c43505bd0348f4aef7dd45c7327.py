"""Extract one pinned source archive into a new experiment directory."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import zipfile

archive=Path(sys.argv[1]).resolve(strict=True)
expected=sys.argv[2]
target=Path(sys.argv[3]).absolute()
base=Path('/tmp/djai-three-song-demo-20261013')
if not target.is_relative_to(base) or target.exists():raise ValueError('Only fresh experimental source directories supported')
if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:raise ValueError('Transferred source archive differs')
with zipfile.ZipFile(archive) as z:
    names=z.namelist()
    if len(names)!=len(set(names)) or len(names)>64 or sum(i.file_size for i in z.infolist())>4*1024**2:
        raise ValueError('Unexpected source archive size or duplicate names')
    if any(n.startswith('/') or '..' in Path(n).parts for n in names):raise ValueError('Unsafe source paths')
    for name in names:
        if name.endswith('.py'):ast.parse(z.read(name).decode('utf-8'),filename=name)
    target.mkdir(parents=True)
    z.extractall(target)
print(json.dumps({'status':'source_unpacked_only','archive_sha256':expected,'files':names,'target':str(target)}))
