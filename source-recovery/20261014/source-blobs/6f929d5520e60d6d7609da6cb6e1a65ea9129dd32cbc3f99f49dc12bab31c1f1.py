from pathlib import Path
import hashlib,json
p=Path('.runtime/public-88087-actual-independent/QUALIFIED.json')
b=p.read_bytes()
assert len(b)==38224 and hashlib.sha256(b).hexdigest()=='4e9531579df6661d0cf0a378e9bfb72e8910ba6acc734b9c06603a9b72b3d07c'
j=json.loads(b)
print(json.dumps({'status':j.get('status'),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}))
