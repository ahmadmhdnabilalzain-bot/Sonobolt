import hashlib,json,subprocess
from pathlib import Path
root=Path(__file__).resolve().parent.parent
target=root/'.runtime/ci-32cf9f6-review/failed-base-jobs'
target.mkdir(exist_ok=False)
records=[]
for name,job in [('linux',113829839156),('windows',113829839049)]:
    prefix='repos/ahmadmhdnabilalzain-bot/djai-engine/actions/jobs/'+str(job)
    detail=subprocess.run(['gh','api',prefix],cwd=root,capture_output=True,timeout=60,check=True).stdout
    d=json.loads(detail)
    assert d['run_id']==37933507955 and d['head_sha']=='32cf9f63360bceaa8a209e4b7f6732a0dbc125f4'
    assert d['status']=='completed' and d['conclusion']=='failure'
    assert [s['name'] for s in d['steps'] if s['conclusion']=='failure']==['Check committed whitespace']
    result=subprocess.run(['gh','api',prefix+'/logs'],cwd=root,capture_output=True,timeout=60,check=False)
    assert result.returncode==0 and 0<len(result.stdout)<=8*1024**2
    assert b'Check committed whitespace' in result.stdout and b'trailing whitespace' in result.stdout
    for suffix,body in [('job.json',detail),('log.txt',result.stdout)]:
        path=target/(name+'-'+suffix)
        with path.open('xb') as f:f.write(body)
        records.append({'path':path.relative_to(root).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()})
with (target/'INTAKE.json').open('xb') as f:f.write((json.dumps({'status':'original_failed_base_job_metadata_collected','run':37933507955,'attempt':1,'head_sha':d['head_sha'],'records':records,'merge_clearance':False},indent=2)+'\n').encode())
print(json.dumps({'failed_jobs_collected':2,'records':records,'no_merged_or_green_claim':True}))
