import hashlib,json,pathlib,zipfile
root=pathlib.Path('/workspaces/djai-engine')
attempt='current-library_sixteen-f389e01cb712453f9b67cf2960d0a616'
folder=root/'.runtime'/attempt
m=json.loads((folder/'manifest.json').read_bytes())
errors=[]
for row in m['after']:
 b=(root/row['path']).read_bytes()
 if (len(b),hashlib.sha256(b).hexdigest())!=(row['bytes'],row['sha256']):errors.append(row['path'])
assert not errors,errors
g=root/'.runtime/verification/guarded-290a34050e174a8698342128290a0025'
paths={'result.json':g/'result.json','stdout.txt':g/'stdout.txt','stderr.txt':g/'stderr.txt','state.tmp':g/'state.tmp','tests.xml':root/'.runtime/cloud-reports'/(attempt+'.xml')}
payloads={name:p.read_bytes() for name,p in paths.items() if p.exists()}
post={'scope':'separate root metadata preservation after terminal save ENOSPC; producer fields unchanged','checked':len(m['after']),'errors':errors,'attempt':attempt,'guard':'290a34050e174a8698342128290a0025','ssh_exit':1,'root_observed_error':'OSError errno28 at final guard save','files':{name:{'remote_path':str(paths[name]),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for name,b in payloads.items()}}
out=pathlib.Path('/tmp/djai-library16-diskfull-actual-metadata.zip')
with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED) as z:
 for name,b in payloads.items():z.writestr(name,b)
 z.writestr('ROOT-CLOUD-POSTFLIGHT.json',json.dumps(post,indent=2)+'\n')
b=out.read_bytes();print(json.dumps({'archive':str(out),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'checked':len(m['after']),'source_errors':errors,'members':list(payloads)}))
