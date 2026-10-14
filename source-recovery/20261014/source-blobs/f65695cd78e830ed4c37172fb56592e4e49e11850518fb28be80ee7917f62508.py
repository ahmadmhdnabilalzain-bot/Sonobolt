import hashlib,json,pathlib,zipfile
root=pathlib.Path('/workspaces/djai-engine')
folder=root/'.runtime/natural-analysis-queue-preparation/semantic-successor'
raw=(folder/'SOURCE-FREEZE.json').read_bytes();assert hashlib.sha256(raw).hexdigest()=='bad438a4ff913fe34eaa473b766ce4a2aa0c7259e58cdcb61d2bc0d1fd7de619'
freeze=json.loads(raw);rows=freeze['owned']+freeze['external'];assert len(rows)==265
errors=[]
for row in rows:
 b=(root/row['path']).read_bytes()
 if (len(b),hashlib.sha256(b).hexdigest())!=(row['bytes'],row['sha256']):errors.append(row['path'])
assert not errors,errors
g=root/'.runtime/verification/guarded-d6064c4cae3b4a929a58bfd34c6c1c57'
paths={'result.json':g/'result.json','stdout.txt':g/'stdout.txt','stderr.txt':g/'stderr.txt','tests.xml':root/'.runtime/cloud-reports/natural-analysis-queue-green10-e869dd7495e041ea89f8024004242424.xml'}
payloads={n:p.read_bytes() for n,p in paths.items()}
post={'scope':'separate root source postflight and original private proposed queue metadata','checked':265,'errors':errors,'source_freeze_sha256':hashlib.sha256(raw).hexdigest(),'guard':'d6064c4cae3b4a929a58bfd34c6c1c57','files':{n:{'remote_path':str(paths[n]),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in payloads.items()}}
archive=folder/'actual-metadata.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
 for n,b in payloads.items():z.writestr(n,b)
 z.writestr('ROOT-CLOUD-POSTFLIGHT.json',json.dumps(post,indent=2)+'\n')
b=archive.read_bytes();print(json.dumps({'archive':str(archive),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'source_errors':errors}))
