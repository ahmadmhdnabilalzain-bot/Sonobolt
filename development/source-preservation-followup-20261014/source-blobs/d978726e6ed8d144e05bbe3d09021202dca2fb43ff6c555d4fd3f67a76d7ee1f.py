from pathlib import Path
import subprocess,json,hashlib,io,zipfile
repo='ahmadmhdnabilalzain-bot/djai-engine';rid=38521596225;sha='820e8837ea604e22d75b2214b9176d6096db1bf1';r=Path('C:/Users/Opera/Projects/DJAI/.runtime/intro-corpus-20261014/CI-820E-QUALIFICATION-independent-review');r.mkdir();run=json.loads(subprocess.check_output(['gh','api',f'repos/{repo}/actions/runs/{rid}']));assert run['head_sha']==sha and run['conclusion']=='success' and run['run_attempt']==1;(r/'RUN-API.json').write_text(json.dumps(run,indent=2)+'\n');meta=json.loads(subprocess.check_output(['gh','api',f'repos/{repo}/actions/runs/{rid}/artifacts']));(r/'ARTIFACT-API.json').write_text(json.dumps(meta,indent=2)+'\n')
rows=[]
for item in meta['artifacts']:
 assert item['workflow_run']['head_sha']==sha and item['workflow_run']['id']==rid and not item['expired'];raw=subprocess.check_output(['gh','api',f'repos/{repo}/actions/artifacts/{item["id"]}/zip']);assert len(raw)==item['size_in_bytes'] and len(raw)<16*1024*1024 and 'sha256:'+hashlib.sha256(raw).hexdigest()==item['digest'];(r/(item['name']+'.zip')).write_bytes(raw);out=r/item['name'];out.mkdir()
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  assert sum(x.file_size for x in z.infolist())<32*1024*1024
  for info in z.infolist():assert not info.filename.startswith('/') and '..' not in Path(info.filename).parts and '\\' not in info.filename;z.extract(info,out)
 rows.append({'name':item['name'],'id':item['id'],'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
(r/'DOWNLOAD-CHECKS.json').write_text(json.dumps({'qualification_run_id':rid,'artifacts':rows},indent=2)+'\n');print('artifacts',json.dumps(rows))
for p in r.rglob('*.json'):
 if p.name in ['merge-qualification.json','qualification-bootstrap.json','bootstrap-qualification.json']:
  value=json.loads(p.read_text());print('receipt',p.relative_to(r).as_posix());print(json.dumps({k:list(v) if isinstance(v,dict) else len(v) if isinstance(v,list) else v for k,v in value.items()},indent=2))