"""Retain original metadata archives from the failed exact-head CI run."""
import concurrent.futures,hashlib,json,pathlib,subprocess,zipfile
root=pathlib.Path(__file__).absolute().parent.parent
repo='repos/ahmadmhdnabilalzain-bot/djai-engine'
def api(path):return json.loads(subprocess.run(['gh','api',repo+path],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout)
run=api('/actions/runs/38017228956')
assert run['head_sha']=='0d85cb43811025c25a652d27e90c8fb9450e1176' and run['run_attempt']==1 and run['status']=='completed' and run['conclusion']=='failure'
artifacts=api('/actions/runs/38017228956/artifacts')['artifacts'];assert len(artifacts)==9
folder=root/'.runtime/ci-0d85-original-archives';folder.mkdir(exist_ok=False)
with (folder/'RUN.json').open('x',encoding='utf-8') as f:f.write(json.dumps(run,indent=2)+'\n')
with (folder/'ARTIFACTS.json').open('x',encoding='utf-8') as f:f.write(json.dumps(artifacts,indent=2)+'\n')
allowed={'.json','.xml','.txt','.log','.md','.toml','.yml','.yaml','.py','.ini','.tmp','.csv'}
def retain(a):
 assert not a['expired'] and type(a['id']) is int and 0<a['size_in_bytes']<16*1024**2
 path=folder/(str(a['id'])+'.zip')
 with path.open('xb') as f:subprocess.run(['gh','api',repo+'/actions/artifacts/'+str(a['id'])+'/zip'],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.PIPE,check=True)
 b=path.read_bytes();digest=hashlib.sha256(b).hexdigest()
 assert len(b)==a['size_in_bytes'] and 'sha256:'+digest==a['digest']
 with zipfile.ZipFile(path) as z:
  infos=z.infolist();assert len(infos)==len(set(z.namelist())) and len(infos)<=2000
  assert sum(i.file_size for i in infos)<=64*1024**2
  for i in infos:
   p=pathlib.PurePosixPath(i.filename)
   assert not p.is_absolute() and '..' not in p.parts
   if not i.is_dir():assert p.suffix in allowed and i.file_size<=16*1024**2
 return {'artifact_id':a['id'],'name':a['name'],'path':str(path),'bytes':len(b),'sha256':digest,'members':len(infos),'expanded_bytes':sum(i.file_size for i in infos),'extracted':False}
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(retain,artifacts))
value={'scope':'original exact-head failed CI metadata archives, no acceptance reclassification','run_id':38017228956,'head':run['head_sha'],'status':'failure','archives':rows,'all_original_archive_digests_match':True,'archive_count':9,'extracted':False}
with (folder/'RETAINED.json').open('x',encoding='utf-8') as f:f.write(json.dumps(value,indent=2)+'\n')
print(json.dumps({'folder':str(folder),'archives':9,'all_original_archive_digests_match':True,'status':'failure','bytes':sum(r['bytes'] for r in rows)}))
