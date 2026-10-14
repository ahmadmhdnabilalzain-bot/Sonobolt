"""Retain bounded actual experiment reports, excluding the audio recordings."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

base=Path('/tmp/djai-three-song-demo-20261013')
out=Path(sys.argv[1]).absolute()
if out.parent!=Path('/tmp') or out.exists() or not out.name.startswith('djai-three-song-evidence-'):
    raise ValueError('Evidence target must be a fresh named /tmp file')
files=[]
for folder in (base/'analysis',base/'.runtime/verification',base/'demo',base/'cues'):
    for p in sorted(folder.rglob('*')):
        if p.is_file() and p.suffix in {'.json','.log','.txt'}:
            if p.stat().st_size>32*1024**2:
                raise ValueError('Report exceeds bounded retention')
            files.append(p)
for name in ('BASE-MANIFEST.json','SETUP.json','ACQUISITION.json','REMAINING-QUEUE.json'):
    files.append(base/name)
rows=[]
with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for p in files:
        data=p.read_bytes()
        name=p.relative_to(base).as_posix()
        rows.append({'name':name,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
        z.writestr(name,data)
    z.writestr('EVIDENCE-MANIFEST.json',json.dumps({'files':rows,'audio_included':False,
        'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip()},indent=2))
print(json.dumps({'path':str(out),'bytes':out.stat().st_size,'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'files':len(rows)}))
