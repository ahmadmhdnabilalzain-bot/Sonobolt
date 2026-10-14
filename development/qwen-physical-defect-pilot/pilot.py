"""Eight frozen physical controls; blind requests and one final evaluation."""
import argparse,hashlib,importlib.metadata,json,os,shutil,subprocess,sys,time
import psutil
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from acquire import SOURCES,source_members,model_assets
from supervise import sha,save,execute
HERE=Path(__file__).resolve().parent;REPO=HERE.parents[1]
PROMPT=json.loads((HERE/'PROTOCOL.json').read_bytes())['proposed_shared_prompt']
KINDS=('clean','gap','level_jump','clipping')
def pcm_sha(x):return hashlib.sha256(np.ascontiguousarray(x,dtype=np.float32).tobytes()).hexdigest()
def make_control(clean,kind,sr=48000):
    y=clean.copy()
    if kind=='gap':bounds=(4.,4.5);y[int(bounds[0]*sr):int(bounds[1]*sr)]=0
    elif kind=='level_jump':bounds=(4.,6.);y[4*sr:6*sr]=(clean[4*sr:6*sr].astype(np.float64)*10**(9/20)).astype(np.float32)
    elif kind=='clipping':
        bounds=(3.,7.);region=clean[3*sr:7*sr].astype(np.float64);limit=float(np.abs(region).max())*.1
        clipped=np.clip(region,-limit,limit);before=float(np.sqrt(np.mean(region.astype(np.float64)**2)))
        after=float(np.sqrt(np.mean(clipped.astype(np.float64)**2)));assert after>0 and before>0
        y[3*sr:7*sr]=(clipped*(before/after)).astype(np.float32)
        assert np.mean(np.abs(region)>=limit)>=.25
    elif kind=='clean':bounds=None
    else:raise ValueError('Unknown control')
    assert y.shape==clean.shape and np.isfinite(y).all() and np.abs(y).max()<1
    if bounds:
        a,b=(int(t*sr) for t in bounds);assert np.array_equal(y[:a],clean[:a]) and np.array_equal(y[b:],clean[b:])
    return y,bounds
def prepare(out):
    out.mkdir(parents=True,exist_ok=False);source_members(out/'sources');rows=[]
    for source in SOURCES:
        path=out/'sources'/(source['name']+'.wav');assert sha(path)==source['sha256']
        pcm,sr=sf.read(path,dtype='float32',always_2d=True)
        assert sr==48000 and pcm.shape==(source['frames'],2) and pcm_sha(pcm)==source['pcm_sha256'] and np.isfinite(pcm).all()
        peak=float(np.abs(pcm).max());assert peak>0
        clean=(pcm.astype(np.float64)*(10**(-12/20)/peak)).astype(np.float32)
        for kind in KINDS:
            y,bounds=make_control(clean,kind);identifier=hashlib.sha256((source['sha256']+kind).encode()).hexdigest()[:20]
            folder=out/'cases'/identifier;folder.mkdir(parents=True);audio=folder/'audio.wav'
            sf.write(audio,y,48000,subtype='FLOAT');r,rate=sf.read(audio,dtype='float32',always_2d=True)
            assert rate==48000 and np.array_equal(r,y)
            mono=resample_poly(y.mean(axis=1,dtype=np.float32),1,3).astype(np.float32)
            assert len(mono)==source['frames']//3
            request=folder/'request.json'
            save(request,{'audio_path':str(audio),'audio_sha256':sha(audio),'frames':len(y),'model_pcm_sha256':pcm_sha(mono),'model_path':str(out/'model'),'prompt':PROMPT,'result_path':str(folder/'prediction.json')})
            rows.append({'case_id':identifier,'source':source['name'],'kind':kind,'bounds':bounds,'audio_sha256':sha(audio),'native_pcm_sha256':pcm_sha(y),'model_pcm_sha256':pcm_sha(mono),'frames':len(y),'rate':48000,'channels':2,'source_sha256':source['sha256'],'request_sha256':sha(request)})
    rows.sort(key=lambda x:x['case_id'])
    save(out/'CONTROL-TRUTH.json',{'cases':rows,'all_native_frames_retained':True,'choral_duration_seconds':479994/48000,'manual_ratings_read':False})
    sources=list(HERE.glob('*.py'))+[HERE/'requirements.txt',HERE/'MODEL-EXPECTED.json',HERE/'PROTOCOL.json',HERE/'REFERENCE-MANIFEST.json']
    sources+=list((REPO/'src/djai').glob('*.py'))+[REPO/'.github/workflows/qwen-physical-pilot.yml']
    save(out/'SOURCE-FREEZE.json',{'files':{str(p):sha(p) for p in sorted(sources)},'git_commit':subprocess.check_output(['git','-C',str(REPO),'rev-parse','HEAD'],text=True).strip(),'prompt_sha256':hashlib.sha256(PROMPT.encode()).hexdigest(),'manual_labels_read':False})
def dependency_freeze(out):
    files={};versions={}
    for distribution in importlib.metadata.distributions():
        name=distribution.metadata['Name'];versions[name]=distribution.version
        for relative in distribution.files or ():
            p=Path(distribution.locate_file(relative)).resolve()
            if p.is_file() and p.suffix not in ('.pyc',):files[str(p)]=sha(p)
    save(out/'DEPENDENCY-FREEZE.json',{'versions':versions,'files':files,'pip_report_sha256':sha(out/'pip-report.json')})
def run(out):
    freeze=json.loads((out/'SOURCE-FREEZE.json').read_bytes());assert freeze['git_commit']==os.environ['GITHUB_SHA']
    assert os.environ['DJAI_QWEN_APPROVED_SHA']==freeze['git_commit']
    assert all(sha(p)==v for p,v in freeze['files'].items())
    independent=json.loads((out/'INDEPENDENT-INPUT-AUDIT.json').read_bytes())
    assert independent.get('status')=='physical_inputs_and_blind_requests_verified' and len(independent.get('cases',[]))==8
    assert independent['source_freeze_sha256']==sha(out/'SOURCE-FREEZE.json') and independent['control_truth_sha256']==sha(out/'CONTROL-TRUTH.json')
    assert all(sha(p)==v for p,v in independent['input_hashes'].items())
    original_truth_sha=sha(out/'CONTROL-TRUTH.json')
    save(out/'ADMITTED-INPUTS.json',{'source_freeze_sha256':sha(out/'SOURCE-FREEZE.json'),'independent_audit_sha256':sha(out/'INDEPENDENT-INPUT-AUDIT.json'),'rights_witnesses_sha256':json.loads((out/'sources/acquisition.json').read_bytes())['rights_witnesses_sha256']})
    dependency_freeze(out);deps=json.loads((out/'DEPENDENCY-FREEZE.json').read_bytes())
    model=json.loads((out/'MODEL-ACTUAL.json').read_bytes());assert model['status']=='complete'
    expected=json.loads((HERE/'MODEL-EXPECTED.json').read_bytes());assert all(sha(out/'model'/r['name'])==r['sha256'] for r in expected['files'])
    rows=json.loads((out/'CONTROL-TRUTH.json').read_bytes())['cases'];results=[];started=time.monotonic();failed=False
    for row in rows:
        folder=out/'cases'/row['case_id'];request=folder/'request.json';result_path=folder/'prediction.json'
        remaining=3600-(time.monotonic()-started)
        if failed or remaining<=5:
            results.append({'case_id':row['case_id'],'status':'unattempted_after_bounded_stop'});continue
        # No type, source identity or fault boundary enters this inference request.
        assert sha(request)==row['request_sha256']
        bindings=list(freeze['files'])+list(deps['files'])+list(independent['input_hashes'])+[folder/'audio.wav',request,out/'SOURCE-FREEZE.json',out/'DEPENDENCY-FREEZE.json',out/'MODEL-ACTUAL.json',out/'INDEPENDENT-INPUT-AUDIT.json',out/'CONTROL-TRUTH.json',out/'sources/acquisition.json',out/'ADMITTED-INPUTS.json',out/'LARGE-PREFLIGHT.json']+[out/'model'/r['name'] for r in expected['files']]
        try:
            status=execute([sys.executable,'-B',str(HERE/'worker.py'),str(request)],folder/'supervision',bindings,deadline_seconds=min(900,remaining))
            output=json.loads(result_path.read_bytes());assert output['status']=='complete' and output['request_sha256']==sha(request) and output['audio_sha256']==row['audio_sha256']
            stdout=folder/'supervision/stdout.txt';produced=json.loads(stdout.read_text().splitlines()[-1]);assert produced['result_sha256']==sha(result_path)
            results.append({'case_id':row['case_id'],'status':'complete','prediction_sha256':sha(result_path),'supervision_sha256':sha(folder/'supervision/status.json')})
        except Exception as error:
            results.append({'case_id':row['case_id'],'status':'infrastructure_failure','error':repr(error)});failed=True
        save(out/'PREDICTION-LEDGER.json',{'cases':results,'elapsed_seconds':time.monotonic()-started,'no_prompt_iteration':True})
    save(out/'PREDICTION-LEDGER.json',{'cases':results,'elapsed_seconds':time.monotonic()-started,'no_prompt_iteration':True})
    assert sha(out/'CONTROL-TRUTH.json')==original_truth_sha and all(sha(p)==v for p,v in independent['input_hashes'].items())
    save(out/'PREDICTION-FREEZE.json',{'cases':results,'source_freeze_sha256':sha(out/'SOURCE-FREEZE.json'),'control_truth_sha256':sha(out/'CONTROL-TRUTH.json'),'ledger':{r['case_id']:r.get('prediction_sha256') for r in results},'no_prompt_iteration':True})
def decision(parsed,truth):
    if not isinstance(parsed,dict) or set(parsed)!={'status','events'} or not isinstance(parsed['events'],list) or len(parsed['events'])>4:return False
    if truth['kind']=='clean':return parsed=={'status':'clean','events':[]}
    if parsed['status']!='defect' or len(parsed['events'])!=1:return False
    event=parsed['events'][0]
    if not isinstance(event,dict) or set(event)!={'type','start_seconds','end_seconds'} or event['type']!=truth['kind']:return False
    a,b=event['start_seconds'],event['end_seconds']
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not np.isfinite(v) for v in (a,b)):return False
    return 0<=a<b<=truth['frames']/truth['rate'] and all(abs(v-t)<=.25 for v,t in zip((a,b),truth['bounds']))
def evaluate(out):
    frozen=json.loads((out/'PREDICTION-FREEZE.json').read_bytes());assert frozen['control_truth_sha256']==sha(out/'CONTROL-TRUTH.json')
    truths=json.loads((out/'CONTROL-TRUTH.json').read_bytes())['cases'];results=[]
    for truth in truths:
        row=next(r for r in frozen['cases'] if r['case_id']==truth['case_id']);passed=False;parsed=None
        if row['status']=='complete':
            p=out/'cases'/row['case_id']/'prediction.json';assert sha(p)==row['prediction_sha256'];prediction=json.loads(p.read_bytes());parsed=prediction['parsed'];passed=prediction['ended_with_eos'] and not prediction['budget_exhausted'] and decision(parsed,truth)
        results.append({'case_id':truth['case_id'],'source':truth['source'],'kind':truth['kind'],'truth_bounds':truth['bounds'],'parsed':parsed,'disposition':row['status'],'passed':passed})
    passed=all(r['passed'] for r in results) and len(results)==8
    save(out/'SCREEN-RESULT.json',{'status':'finite_physical_screen_passed' if passed else 'not_qualified','cases':results,'passed_cases':sum(r['passed'] for r in results),'required':8,'prediction_freeze_sha256':sha(out/'PREDICTION-FREEZE.json'),'professional_qualified':False,'intro_approved':False,'production_ready':False})
    print(json.dumps({'status':'finite_physical_screen_passed' if passed else 'not_qualified','passed_cases':sum(r['passed'] for r in results),'required':8,'result_sha256':sha(out/'SCREEN-RESULT.json')}))
def acquire_model(out):
    expected=json.loads((HERE/'MODEL-EXPECTED.json').read_bytes());model_bytes=sum(r['bytes'] for r in expected['files'])
    hardware={'cpu_logical':psutil.cpu_count(),'cpu_affinity':len(os.sched_getaffinity(0)),'available_memory_mib':psutil.virtual_memory().available/1024**2,'disk_free_bytes':shutil.disk_usage(out).free,'expected_model_bytes':model_bytes,'source_identity_sha256':sha(out/'SOURCE-FREEZE.json'),'independent_audit_sha256':sha(out/'INDEPENDENT-INPUT-AUDIT.json')}
    save(out/'LARGE-PREFLIGHT.json',hardware)
    assert hardware['cpu_affinity']>=16 and hardware['available_memory_mib']>=53248
    assert hardware['disk_free_bytes']>=model_bytes+4*1024**3
    model_assets(HERE/'MODEL-EXPECTED.json',out/'model')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=('prepare','model','run','evaluate'));p.add_argument('out');args=p.parse_args();out=Path(args.out).resolve()
    {'prepare':lambda:prepare(out),'model':lambda:acquire_model(out),'run':lambda:run(out),'evaluate':lambda:evaluate(out)}[args.action]()
