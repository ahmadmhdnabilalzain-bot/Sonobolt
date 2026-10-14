import json
import os
from pathlib import Path
import sys
import zipfile
root = Path(__file__).resolve().parent
previous = Path('/tmp/djai-el-haraka-intro-20261014')
sys.path.insert(0,str(root/'src'))
os.environ['PYTHONPATH'] = str(root/'src')
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
from djai.cache import file_hash
from djai.intro_preparation import grid_from_report, prepare_intro
manifest = json.loads((root/'INPUTS.json').read_text())
for name, identity in manifest.items(): assert file_hash(root/name) == identity
(root/'models').symlink_to('/workspaces/djai-engine/models',target_is_directory=True)
separation = next((previous/'output/analysis').rglob('separation.json'))
rhythm = next((previous/'output/analysis').rglob('intro-rhythm.json'))
source = previous/'source.mp3'
assert file_hash(source) == '46669279b3270d0dc1895a932b6164f898488497f488fea57e4e8167d4ceb14e'
grid = grid_from_report(json.loads(rhythm.read_text()),44100)
assert grid['status'] == 'estimated'
grid['rhythm_report_sha256'] = file_hash(rhythm)
grid_path = root/'grid.json'
grid_path.write_text(json.dumps(grid,indent=2))
result = prepare_intro(source,root/'output',separation_path=separation,grid_path=grid_path)
(root/'result.json').write_text(json.dumps(result,indent=2))
with zipfile.ZipFile(root/'return.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as bundle:
    hashes = {}
    for path in [root/'grid.json',root/'result.json',*(root/'output').rglob('*')]:
        if path.is_file():
            name = path.relative_to(root).as_posix()
            hashes[name] = file_hash(path)
            bundle.write(path,name)
    bundle.writestr('RETURN-HASHES.json',json.dumps(hashes,indent=2))
print(json.dumps({'preparation_status':result['preparation_status'],'selection':result['selection'],
                  'return_sha256':file_hash(root/'return.zip'),'return_bytes':(root/'return.zip').stat().st_size}),flush=True)
