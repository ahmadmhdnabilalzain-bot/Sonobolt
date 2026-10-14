import hashlib,json,pathlib,zipfile
root=pathlib.Path('/workspaces/djai-engine')
folder=root/'.runtime/natural-analysis-queue-preparation/current-red'
raw=(folder/'SOURCE-FREEZE.json').read_bytes();assert hashlib.sha256(raw).hexdigest()=='4001f2c8786375941c3b91515b7bbaf4c0df0c252e2716aa19d9116dbb584e56'
freeze=json.loads(raw);rows=freeze['owned']+freeze['external'];assert len(rows)==263
errors=[]
for row in rows:
 b=(root/row['path']).read_bytes()
 if (len(b),hashlib.sha256(b).hexdigest())!=(row['bytes'],row['sha256']):errors.append(row['path'])
assert not errors,errors
g=root/'.runtime/verification/guarded-b3dc81c6a2bc440585c49e858ca36c67'
paths={'result.json':g/'result.json','stdout.txt':g/'stdout.txt','stderr.txt':g/'stderr.txt','tests.xml':root/'.runtime/cloud-reports/natural-analysis-queue-red10-cf33c7caee9a405297a6612a6b672ebc.xml'}
payloads={n:p.read_bytes() for n,p in paths.items()}
post={'scope':'separate root source postflight and original RED metadata','checked':263,'errors':errors,'source_freeze_sha256':hashlib.sha256(raw).hexdigest(),'guard':'b3dc81c6a2bc440585c49e858ca36c67','files':{n:{'remote_path':str(paths[n]),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in payloads.items()}}
archive=folder/'actual-metadata.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
 for n,b in payloads.items():z.writestr(n,b)
 z.writestr('ROOT-CLOUD-POSTFLIGHT.json',json.dumps(post,indent=2)+'\n')
b=archive.read_bytes();print(json.dumps({'archive':str(archive),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'source_errors':errors}))
