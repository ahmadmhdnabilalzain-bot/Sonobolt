import json
from pathlib import Path
import zipfile
import sys
from djai.cache import file_hash
root = Path.cwd()
out = root/'.runtime/el-haraka-intro-20261014'
files = {p.relative_to(root).as_posix():p for p in (root/'src/djai').glob('*.py')}
files['phase_render.py'] = out/'phase_render.py'
manifest = {name:file_hash(path) for name,path in files.items()}
(out/'PHASE-INPUTS.json').write_text(json.dumps(manifest,indent=2))
archive_path = out/(sys.argv[1] if len(sys.argv)>1 else 'phase-job.zip')
with zipfile.ZipFile(archive_path,'x',compression=zipfile.ZIP_DEFLATED) as archive:
    for name,path in files.items(): archive.write(path,name)
    archive.writestr('INPUTS.json',json.dumps(manifest,indent=2))
print(json.dumps({'sha256':file_hash(archive_path),'files':len(files)}))
