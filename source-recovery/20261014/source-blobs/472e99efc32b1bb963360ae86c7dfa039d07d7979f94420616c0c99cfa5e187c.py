"""Package immutable source and acquired media for the existing cloud machine."""
import hashlib
import json
from pathlib import Path
import zipfile

base=Path(__file__).resolve().parent
root=base.parents[1]
packet=root/'.runtime/prepared-mix-render-recovery-preparation/module-binding-four-successor/packet'
paths={}
for p in sorted((packet/'src').rglob('*.py')):
    paths[p.relative_to(packet).as_posix()]=p
for p in sorted((base/'inputs').glob('*.mp3')):
    paths['inputs/'+p.name]=p
paths['ACQUISITION.json']=base/'ACQUISITION.json'
paths['scripts/run_guarded_check.py']=root/'scripts/run_guarded_check.py'
rows=[{'name':name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for name,p in paths.items()]
manifest={'schema':'djai.three-song.base.v1','files':rows,'production_python_files':len(list((packet/'src').rglob('*.py'))),
    'original_media_count':3,'models_read_from_existing_cloud_root':True,'source_is_experimental_candidate':True,
    'local_git_head':'799b02783963bfb45860f9eb19f8088c885f9ec9','cloud_head_observed':'d6bd40df73700ace9a5b6f9b5a8a6617d9d4d73d'}
target=base/'CLOUD-BASE.zip'
with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for name,p in paths.items():z.write(p,name)
    z.writestr('BASE-MANIFEST.json',json.dumps(manifest,indent=2))
print(json.dumps({'path':str(target),'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'files':len(rows)},indent=2))
