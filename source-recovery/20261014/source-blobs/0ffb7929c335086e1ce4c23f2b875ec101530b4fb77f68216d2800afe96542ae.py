import hashlib
import json
import os
from pathlib import Path
import shutil
rows=[]
for name in ('ffmpeg','ffprobe','rubberband'):
    path=Path(shutil.which(name)).resolve(strict=True)
    rows.append({'name':name,'path':str(path),'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
proc=Path('/proc/430')
process={}
if proc.exists():
    process={'pid':430,'cwd':os.readlink(proc/'cwd'),'executable':os.readlink(proc/'exe')}
    argv=(proc/'cmdline').read_bytes().split(b'\0')
    process['module_or_script']=[a.decode(errors='replace') for a in argv if a.endswith(b'.py') or a in (b'jupyter',b'jupyter-lab',b'ipykernel_launcher')]
print(json.dumps({'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'tools':rows,'python_process':process},indent=2))
