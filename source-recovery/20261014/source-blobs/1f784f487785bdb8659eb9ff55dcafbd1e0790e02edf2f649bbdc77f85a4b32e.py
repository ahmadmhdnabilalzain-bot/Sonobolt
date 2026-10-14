import hashlib,json,re,subprocess
from pathlib import Path
root=Path(__file__).resolve().parent.parent
target=root/'.runtime/ci-32cf9f6-review/failed-base-jobs'
assert target.is_dir() and not any(target.iterdir())
retained=root/'.runtime/ci-32cf9f6-review/linux-original-job-log-intake.bin'
b=retained.read_bytes();assert (len(b),hashlib.sha256(b).hexdigest())==(130087,'eb09280a55143aa10462fdfe072c4a0ae81f82b0b5dc99151dcc258f837047aa')
records=[];findings=[]
for name,job in [('linux',113829839156),('windows',113829839049)]:
    prefix='repos/ahmadmhdnabilalzain-bot/djai-engine/actions/jobs/'+str(job)
    detail=subprocess.run(['gh','api',prefix],cwd=root,capture_output=True,timeout=60,check=True).stdout
    d=json.loads(detail)
    assert d['run_id']==37933507955 and d['head_sha']=='32cf9f63360bceaa8a209e4b7f6732a0dbc125f4'
    assert d['status']=='completed' and d['conclusion']=='failure'
    assert [s['name'] for s in d['steps'] if s['conclusion']=='failure']==['Check committed whitespace']
    body=b if name=='linux' else subprocess.run(['gh','api',prefix+'/logs'],cwd=root,capture_output=True,timeout=60,check=True).stdout
    assert 0<len(body)<=8*1024**2
    for suffix,raw in [('job.json',detail),('log.txt',body)]:
        path=target/(name+'-'+suffix)
        with path.open('xb') as f:f.write(raw)
        records.append({'path':path.relative_to(root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
    text=body.decode('utf-8');assert 'git show --format= --check HEAD' in text
    warnings=[]
    for line in text.splitlines():
        m=re.search(r'Z ([^\r\n]+?):([0-9]+): trailing whitespace\.$',line)
        if m:warnings.append({'path':m.group(1),'line':int(m.group(2))})
    expected={'development/'+folder+'/fixtures/original-244-connected-tests.xml' for folder in ['adjacent-set-ci-qualification-candidate','merge-qualification-candidate','merge-qualification-controls-successor']}
    assert len(warnings)==165 and {x['path'] for x in warnings}==expected
    assert all(sum(x['path']==path for x in warnings)==55 for path in expected)
    findings.append({'platform':name,'failed_step':'Check committed whitespace','actual_command':'git show --format= --check HEAD','trailing_whitespace_warnings':165,'paths':sorted(expected),'other_failed_steps':0})
with (target/'INTAKE.json').open('xb') as f:f.write((json.dumps({'status':'original_failed_base_job_metadata_collected','run':37933507955,'attempt':1,'head_sha':d['head_sha'],'records':records,'findings':findings,'initial_intake_failure':'step-name literal was incorrectly required in log body; initial target remained empty; metadata-only recovery preserved originalLinuxbuffer and fetchedWindowslog','merge_clearance':False},indent=2)+'\n').encode())
print(json.dumps({'failed_jobs_collected':2,'same_original_whitespace_warnings_each':165,'records':records,'merge_clearance':False}))
