from pathlib import Path
import subprocess,json,hashlib,zipfile,io
r=Path('C:/Users/Opera/Projects/DJAI/.runtime/intro-corpus-20261014/CI-FBF519-independent-review');r.mkdir()
repo='ahmadmhdnabilalzain-bot/djai-engine';run=38517797518
metadata=json.loads(subprocess.check_output(['gh','api',f'repos/{repo}/actions/runs/{run}/artifacts']));(r/'ARTIFACT-API.json').write_text(json.dumps(metadata,indent=2)+'\n');rows=[]
for item in metadata['artifacts']:
 assert item['workflow_run']['head_sha']=='fbf5196b8a94f608cdf43379aabd6dd386dba2b8' and not item['expired']
 raw=subprocess.check_output(['gh','api',f'repos/{repo}/actions/artifacts/{item["id"]}/zip']);assert raw[:2]==b'PK' and len(raw)<16*1024*1024
 digest=hashlib.sha256(raw).hexdigest();assert len(raw)==item['size_in_bytes'] and 'sha256:'+digest==item['digest'],item['name']
 zpath=r/(item['name']+'.zip');zpath.write_bytes(raw);out=r/item['name'];out.mkdir()
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  assert sum(i.file_size for i in z.infolist())<96*1024*1024
  for info in z.infolist():
   assert not info.filename.startswith('/') and '..' not in Path(info.filename).parts and '\\' not in info.filename
   z.extract(info,out)
 rows.append({'name':item['name'],'id':item['id'],'bytes':len(raw),'sha256':digest,'github_digest_verified':True})
(r/'DOWNLOAD-CHECKS.json').write_text(json.dumps({'run_id':run,'artifacts':rows},indent=2)+'\n');print(json.dumps(rows,indent=2))