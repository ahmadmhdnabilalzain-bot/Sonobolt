import hashlib,io,json,stat,subprocess,zipfile
from pathlib import Path,PurePosixPath
root=Path(__file__).resolve().parent.parent
dest=root/'.runtime/ci-32cf9f6-review/selected-37933507955-attempt1'
dest.mkdir(exist_ok=False);(dest/'archives').mkdir();(dest/'extracted').mkdir()
prefix='repos/ahmadmhdnabilalzain-bot/djai-engine/'
def get(path):
    r=subprocess.run(['gh','api',prefix+path],cwd=root,capture_output=True,timeout=60,check=False)
    assert r.returncode==0 and len(r.stdout)<=64*1024**2
    return r.stdout
def save(path,body):
    with path.open('xb') as f:f.write(body)
    assert path.read_bytes()==body
    return {'path':path.relative_to(root).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
runraw=get('actions/runs/37933507955');run=json.loads(runraw)
assert run['head_sha']=='32cf9f63360bceaa8a209e4b7f6732a0dbc125f4' and run['run_attempt']==1 and run['status']=='completed' and run['conclusion']=='failure'
save(dest/'run.json',runraw)
jobsraw=get('actions/runs/37933507955/attempts/1/jobs?per_page=100');jobs=json.loads(jobsraw)['jobs'];save(dest/'jobs.json',jobsraw)
artraw=get('actions/runs/37933507955/artifacts?per_page=100');artifacts=json.loads(artraw)['artifacts'];save(dest/'artifacts.json',artraw)
names=['adjacent-set-library_sixteen','adjacent-set-library_twenty','adjacent-set-process_six','adjacent-set-process_twenty','repair-candidate-verification']
reports=[]
for name in names:
    items=[a for a in artifacts if a['name']==name];assert len(items)==1
    a=items[0];assert not a['expired'] and a['workflow_run']['id']==37933507955 and a['workflow_run']['head_sha']==run['head_sha']
    label='Repair candidates (manual)' if name=='repair-candidate-verification' else 'Adjacent set ('+name.removeprefix('adjacent-set-')+')'
    selected=[j for j in jobs if j['name']==label];assert len(selected)==1 and selected[0]['conclusion']=='success'
    raw=get('actions/artifacts/'+str(a['id'])+'/zip')
    archive=save(dest/'archives'/(name+'.zip'),raw)
    assert a['digest']=='sha256:'+archive['sha256']
    folder=dest/'extracted'/name;folder.mkdir(exist_ok=False)
    leaves=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries=z.infolist();assert len({x.filename for x in entries})==len(entries)
        assert sum(x.file_size for x in entries)<=64*1024**2
        for item in entries:
            s=PurePosixPath(item.filename);assert not s.is_absolute() and '..' not in s.parts and '\\' not in item.filename and ':' not in item.filename
            if item.is_dir():continue
            assert item.file_size<=16*1024**2 and s.suffix in ('.json','.xml','.txt','.log','.py','.md','.yml','.yaml')
            mode=item.external_attr>>16;assert not stat.S_ISLNK(mode)
            p=folder.joinpath(*s.parts);p.parent.mkdir(parents=True,exist_ok=True)
            leaves.append(save(p,z.read(item)))
    assert json.loads(get('actions/artifacts/'+str(a['id'])))==a
    reports.append({'artifact_id':a['id'],'name':name,'archive':archive,'leaves':leaves,'job_id':selected[0]['id']})
assert json.loads(get('actions/runs/37933507955'))==run
save(dest/'INTAKE.json',(json.dumps({'status':'five_original_metadata_artifacts_intaken_overall_ci_failed','head_sha':run['head_sha'],'run_id':run['id'],'run_attempt':1,'reports':reports,'all_selected_ci_green':False,'verified_integration':False,'merge_clearance':False},indent=2)+'\n').encode())
print(json.dumps({'original_artifact_archives':5,'expanded_metadata_only':sum(len(r['leaves']) for r in reports),'overall_ci':'failure','independent_review':'pending','merge_clearance':False}))
