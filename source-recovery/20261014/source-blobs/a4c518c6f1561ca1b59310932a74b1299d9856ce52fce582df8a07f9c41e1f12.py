import argparse,hashlib,json,pathlib,re,zipfile
p=argparse.ArgumentParser()
p.add_argument('guard_id')
p.add_argument('guard_bytes',type=int)
p.add_argument('guard_sha256')
args=p.parse_args()
assert re.fullmatch(r'[0-9a-f]{32}',args.guard_id)
assert 0 < args.guard_bytes <= 16*1024**2 and re.fullmatch(r'[0-9a-f]{64}',args.guard_sha256)
root=pathlib.Path('/workspaces/djai-engine')
folder=root/'.runtime/natural-analysis-queue-preparation/failure-journal-successor'
raw=(folder/'SOURCE-FREEZE.json').read_bytes();assert len(raw)==46316 and hashlib.sha256(raw).hexdigest()=='cfc12466033eb3acf628db7267f617f1d93ba5142cbfb8243e6525f3d511d149'
freeze=json.loads(raw);rows=freeze['owned']+freeze['external'];assert len(rows)==272
errors=[]
for row in rows:
 b=(root/row['path']).read_bytes()
 if (len(b),hashlib.sha256(b).hexdigest())!=(row['bytes'],row['sha256']):errors.append(row['path'])
assert not errors,errors
g=root/('.runtime/verification/guarded-'+args.guard_id)
paths={'result.json':g/'result.json','stdout.txt':g/'stdout.txt','stderr.txt':g/'stderr.txt','tests.xml':root/'.runtime/cloud-reports/natural-analysis-queue-primary-green10-3230e52567c84b66939627a3ad4d406d.xml'}
payloads={n:p.read_bytes() for n,p in paths.items()}
assert (len(payloads['result.json']),hashlib.sha256(payloads['result.json']).hexdigest())==(args.guard_bytes,args.guard_sha256)
post={'scope':'separate root source postflight and original private proposed queue metadata','checked':272,'errors':errors,'source_freeze_sha256':hashlib.sha256(raw).hexdigest(),'guard':args.guard_id,'files':{n:{'remote_path':str(paths[n]),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()} for n,b in payloads.items()}}
archive=folder/'actual-metadata.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
 for n,b in payloads.items():z.writestr(n,b)
 z.writestr('ROOT-CLOUD-POSTFLIGHT.json',json.dumps(post,indent=2)+'\n')
b=archive.read_bytes();print(json.dumps({'archive':str(archive),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'source_errors':errors}))
