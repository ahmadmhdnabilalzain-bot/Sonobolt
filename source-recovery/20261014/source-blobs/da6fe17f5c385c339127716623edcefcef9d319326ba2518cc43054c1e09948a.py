import hashlib,json,subprocess,sys,zipfile
from pathlib import Path
root=Path('/workspaces/djai-engine')
freeze=root/'development/pyin-installed-full-suite-selection/SOURCE-FREEZE.json'
raw=freeze.read_bytes()
assert len(raw)==49683 and hashlib.sha256(raw).hexdigest()=='f6d8597ea161bc8efe74472b0b681bffed04198f9ae7044ca6f5d60a25a70154'
rows=json.loads(raw); errors=[]
for row in rows['owned']+rows['external']:
    b=(root/row['path']).read_bytes()
    if (len(b),hashlib.sha256(b).hexdigest())!=(row['bytes'],row['sha256']):errors.append(row['path'])
assert not errors,errors
folder=root/'.runtime/verification/guarded-672eb1c2cec447e4818d50920fb57b36'
names={'result.json':folder/'result.json','stdout.txt':folder/'stdout.txt','stderr.txt':folder/'stderr.txt','tests.xml':root/'.runtime/cloud-reports/installed-full-suite-a59a41ffe3ff4a84937a19f190d986b9.xml'}
payloads={name:p.read_bytes() for name,p in names.items()}
result=json.loads(payloads['result.json']); assert result['status']=='failed' and result['returncode']==1
post={'scope':'source300 postflight and four original metadata leaves only','checked':300,'errors':errors,'freeze_sha256':hashlib.sha256(raw).hexdigest(),'files':{n:{'remote_path':str(names[n]),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in payloads.items()}}
archive=root/'.runtime/full300-failure-metadata.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for n,b in payloads.items():z.writestr(n,b)
    z.writestr('ROOT-CLOUD-POSTFLIGHT.json',json.dumps(post,indent=2)+'\n')
b=archive.read_bytes(); print(json.dumps({'archive':str(archive),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'postflight_errors':errors}))
