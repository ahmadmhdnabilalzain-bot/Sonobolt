import hashlib
import json
from pathlib import Path
import subprocess

rows=[]
for flag in ('--version','--help'):
    r=subprocess.run(['/usr/bin/rubberband',flag],capture_output=True,timeout=10)
    payload=r.stdout+r.stderr
    rows.append({'flag':flag,'returncode':r.returncode,'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest(),
        'version_text':payload.decode().strip() if flag=='--version' else None,
        'required_capabilities':{token.decode():token in payload for token in (b'--timemap',b'--pitch',b'--fine')},
        'help_first_lines':payload.decode().splitlines()[:5] if flag=='--help' else []})
base=Path('/tmp/djai-three-song-demo-20261013/demo')
print(json.dumps({'backend_cli':rows,'output_exists':(base/'run-v1').exists(),'input_exists':(base/'run-v1-input.json').exists()},indent=2))
