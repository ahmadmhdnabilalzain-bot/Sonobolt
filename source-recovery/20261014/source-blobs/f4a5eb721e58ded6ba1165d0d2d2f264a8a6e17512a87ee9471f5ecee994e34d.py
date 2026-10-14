"""Capture one metadata-only cloud inventory without shell redirection."""
import subprocess,hashlib,json
from pathlib import Path
root=Path(r'C:\Users\Opera\Projects\DJAI'); assert Path.cwd()==root
argv=['gh','codespace','ssh','-c','djai-development-6v9g59vpxqjj25jg9','--','/workspaces/djai-engine/.venv/bin/python','-I','-B','/tmp/djai-jamalt-discovery-intake-10ea90b497f543729f8c0f0cc82cae09/unpack_cwd.py','/workspaces/djai-engine/.venv/bin/python','-I','-B','/tmp/djai-jamalt-prerequisite-inventory-0898ccfd55a94f13a12f401bbfcf683c/inventory.py','--operator-bytes','8805','--operator-sha256','91a59ccbc716ad9f7fe4fa995ca832e0a0d494c1aae1c84412ebecf557158da6']
result=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=root,timeout=180)
for name,body in [('JAMALT-DISCOVERY-PREREQUISITE-INVENTORY.json',result.stdout),('JAMALT-DISCOVERY-PREREQUISITE-INVENTORY-stderr.txt',result.stderr)]:
    with (root/'.runtime'/name).open('xb') as stream:stream.write(body)
print(json.dumps({'exit_code':result.returncode,'stdout_bytes':len(result.stdout),'stdout_sha256':hashlib.sha256(result.stdout).hexdigest(),'stderr_bytes':len(result.stderr)}))
raise SystemExit(result.returncode)
