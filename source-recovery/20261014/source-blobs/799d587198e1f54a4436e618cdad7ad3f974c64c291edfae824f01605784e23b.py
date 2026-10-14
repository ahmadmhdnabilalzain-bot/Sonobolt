import datetime,json,math,subprocess,time
from pathlib import Path
folder=Path(__file__).resolve().parent
repo='ahmadmhdnabilalzain-bot/djai-engine'; start=time.monotonic()
def gh(*args):
    data=subprocess.check_output(['gh',*args],text=True,timeout=30)
    return json.loads(data)
def stamp(value):return datetime.datetime.fromisoformat(value.replace('Z','+00:00'))
while time.monotonic()-start<3600:
    try:
        authority=json.loads((folder/'CI-AUTHORITY.json').read_text())
        heads=set(authority['allowed_heads']);runs=gh('api',f'repos/{repo}/actions/runs?per_page=50')['workflow_runs']
        selected=[r for r in runs if r['head_sha'] in heads and r['head_branch']=='codex/generated-intro-paired-verification' and r['path'] in ('.github/workflows/verify.yml','.github/workflows/qualify-integration.yml')]
        now=datetime.datetime.now(datetime.timezone.utc);total=0;details=[]
        for run in selected:
            jobs=gh('api',f'repos/{repo}/actions/runs/{run["id"]}/jobs?per_page=100')['jobs']
            for job in jobs:
                labels=job['labels'];rate=.002 if any(label.startswith('ubicloud-standard-2') for label in labels) else .016 if 'windows-2022' in labels else 0
                if not rate or not job['started_at']:continue
                first=stamp(job['started_at']);last=stamp(job['completed_at']) if job['completed_at'] else now
                minutes=max(1,math.ceil(max(0,(last-first).total_seconds())/60))
                estimate=minutes*rate;total+=estimate
                details.append({'run':run['id'],'job':job['id'],'labels':labels,'conservative_minutes':minutes,'estimated_usd':estimate,'status':job['status']})
        state={'status':'monitoring','maximum_usd':1,'cancel_at_estimated_usd':.8,'sampled_at':now.isoformat(),'conservative_estimated_usd':total,'jobs':details,'elapsed_seconds':time.monotonic()-start}
        if total>=.8:
            for run in selected:
                if run['status']!='completed':subprocess.run(['gh','run','cancel',str(run['id']),'--repo',repo],capture_output=True,timeout=30)
            state['status']='cancelled_at_budget_guard';(folder/'CI-BUDGET.json').write_text(json.dumps(state,indent=2));break
        (folder/'CI-BUDGET.json').write_text(json.dumps(state,indent=2))
    except Exception as error:
        (folder/'CI-GUARD-ERROR.json').write_text(json.dumps({'type':type(error).__name__,'error':str(error)}))
    time.sleep(30)
