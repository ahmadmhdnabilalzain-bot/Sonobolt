import hashlib
import json
from pathlib import Path
import zipfile
root = Path.cwd()
out = root/'.runtime/el-haraka-intro-20261014'
source = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/El Haraka de.mp3')
def digest(path):
    return hashlib.file_digest(path.open('rb'), 'sha256').hexdigest()
files = {p.relative_to(root).as_posix():p for p in (root/'src/djai').glob('*.py')}
files.update({'source.mp3':source, 'cloud_render.py':out/'cloud_render.py'})
manifest = {'source_sha256': digest(source), 'files': {name:digest(path) for name,path in files.items()},
            'scope':'single-song existing-engine run; no source mutation or model installation',
            'maximum_usd':1,'maximum_seconds':3300}
(out/'INPUTS-tmp.json').write_text(json.dumps(manifest,indent=2))
with zipfile.ZipFile(out/'job-tmp.zip','x',compression=zipfile.ZIP_DEFLATED) as archive:
    for name,path in files.items(): archive.write(path,name)
    archive.write(out/'INPUTS-tmp.json','INPUTS.json')
print(json.dumps({'files':len(files),'bytes':(out/'job-tmp.zip').stat().st_size,'sha256':digest(out/'job-tmp.zip')}))
