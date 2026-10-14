import hashlib,json,sys,zipfile
from pathlib import Path
root=Path('/workspaces/djai-engine')
attempt,guard=sys.argv[1:3]
assert attempt.startswith(('turbo-red-','turbo-green-','turbo-full-')) and len(guard)==32 and all(c in '0123456789abcdef' for c in guard)
folder=root/'.runtime'/attempt
raw=(folder/'manifest.json').read_bytes();m=json.loads(raw);assert m['attempt']==attempt
errors=[]
for row in m['after']:
    b=(root/row['path']).read_bytes()
    if (len(b),hashlib.sha256(b).hexdigest())!=(row['bytes'],row['sha256']):errors.append(row['path'])
assert not errors,errors
g=root/'.runtime/verification'/('guarded-'+guard)
paths={'result.json':g/'result.json','stdout.txt':g/'stdout.txt','stderr.txt':g/'stderr.txt','tests.xml':root/'.runtime/cloud-reports'/(attempt+'.xml')}
payloads={n:p.read_bytes() for n,p in paths.items()}
r=json.loads(payloads['result.json']);assert r['status'] in ('failed','complete') and 'returncode' in r
post={'scope':'separate root postflight and original metadata','checked':len(m['after']),'errors':errors,'attempt':attempt,'manifest_sha256':hashlib.sha256(raw).hexdigest(),'files':{n:{'remote_path':str(paths[n]),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in payloads.items()}}
archive=folder/'actual-metadata.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for n,b in payloads.items():z.writestr(n,b)
    z.writestr('ROOT-CLOUD-POSTFLIGHT.json',json.dumps(post,indent=2)+'\n')
b=archive.read_bytes();print(json.dumps({'archive':str(archive),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'postflight_errors':errors}))
