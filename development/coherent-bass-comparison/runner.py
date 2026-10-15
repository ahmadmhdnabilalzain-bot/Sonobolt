"""Fixed coherent-preview bass comparison; inactive until exact original pins close."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CASES=('ORION','WEB_CRAWLER')
FRAMES=1323000

def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def pin():return json.loads((HERE/'SOURCE.json').read_bytes())
def json_equivalent(a,b):return json.loads(json.dumps(a,allow_nan=False))==json.loads(json.dumps(b,allow_nan=False))
def budget(started):
    now=time.monotonic()
    if type(started) not in (int,float) or not math.isfinite(started) or started>now:raise ValueError('Original same-host finite monotonic start required')
    remaining=900-(now-started)
    if remaining<=0:raise TimeoutError('Whole coherent bass comparison900 budget exhausted')
    return remaining
def bound(path,row):
    path=Path(path)
    if path.stat().st_size!=row['bytes'] or digest(path)!=row['sha256']:raise ValueError('Exact published helper/transplant source differs')
def exact(name,relative):
    path=ROOT/relative;spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    if Path(module.__file__).resolve()!=path.resolve(strict=True):raise ValueError('Actual imported helper origin differs')
    return module
def helpers():
    source=pin()
    for name,row in {**source['helper_files'],**source['coherent_transplant']['files']}.items():bound(ROOT/name,row)
    P=exact('_coherent_original_ft_bass','development/ft-bass-only/runner.py')
    S=exact('_coherent_original_sw_six','development/sw-six-bass/runner.py')
    F=exact('_coherent_fixed_preview_fixture','development/coherent-cc0-preview-candidate/fixture.py')
    R,_,_,T,_,_=P.helpers()
    return P,S,F,R,T
def admit_source():
    source=pin()
    if source.get('dispatchable') is not True or source.get('status')!='ACTUAL_PREVIEW_PINS_AND_SW_RUNTIME_BOUND':raise ValueError('Original independently audited preview pins and SW compatibility remain required')
    if set(source.get('observed_case_pins') or {})!=set(CASES) or not source.get('independent_coherent_actual_review') or not source.get('SW_runtime_compatibility'):raise ValueError('Finite exact two-case provenance remains unbound')
    compatibility=source['SW_runtime_compatibility']
    if (compatibility.get('status')!='FOUR_STRICT_RAW_FORWARDS_COMPLETED'
            or compatibility.get('source_head')!=source['parent']
            or compatibility.get('SW_runner_sha256')!=source['helper_files']['development/sw-six-bass/runner.py']['sha256']
            or compatibility.get('technical_completed_cases')!=4 or not compatibility.get('independent_review')):raise ValueError('Exact four-case strict SW technical execution remains unbound; quality is separate')
    return source
def code_proofs(R):
    source=pin();paths=[Path(__file__),HERE/'SOURCE.json',*(ROOT/n for n in source['helper_files']),*(ROOT/n for n in source['coherent_transplant']['files'])]
    return [R.hold({'path':str(path),'sha256':digest(path)}) for path in paths]
def publish(path,value,R,proofs,started,check):
    path=Path(path)
    if path.exists() or path.with_name(path.name+'.tmp').exists():raise FileExistsError('Exclusive completion path exists')
    for proof in proofs:R.reprove(proof)
    check();budget(started);owned=None
    try:
        temporary=path.with_name(path.name+'.tmp');temporary.write_bytes((json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode());temporary.replace(path)
        owned=R.hold({'path':str(path),'sha256':digest(path)})
        print(json.dumps({'status':value['status'],'path':str(path),'sha256':owned[2]}),flush=True)
        for proof in [*proofs,owned]:R.reprove(proof)
        check();budget(started)
    except BaseException:
        if owned is not None and path.exists() and R.physical(path)==owned[1]:path.unlink()
        raise
    return owned
def row_identity(row):return {k:row[k] for k in ('decoded_pcm_sha256','frames','channels','sample_rate_hz','energy')}
def fixture_observation(data,acquisition):
    frozen=data['freeze']
    return {'case':frozen['case'],'sources_json_sha256':frozen['sources_json_sha256'],
        'raw_media':{a['role']:{'sound_id':a['member']['sound_id'],'url':a['media']['url'],'bytes':a['media']['bytes'],'sha256':a['media']['sha256']} for a in acquisition['assets']},
        'full_native':{role:{k:record[k] for k in ('source_sha256','decoded_pcm_sha256','frames','sample_rate_hz','channels')} for role,record in frozen['full_native_decoded_sources'].items()},
        'native_slice':frozen['native_slice'],'gains':frozen['gains'],'original':row_identity(frozen['original']),
        'group_references':{name:row_identity(row) for name,row in frozen['group_references'].items()},
        'group_support':frozen['group_support'],'input_mix_energy':frozen['input_mix_energy'],'roundoff':frozen['roundoff']}
def prove_fixture(data,R):
    import numpy as np
    frozen=data['freeze'];original=data['original']
    for value,row in [(original,data['input_record']),*((data['group_references'][n],r) for n,r in frozen['group_references'].items())]:
        if not isinstance(value,np.ndarray) or value.dtype!=np.dtype('float32') or value.shape!=(FRAMES,2) or not np.isfinite(value).all():raise ValueError('Actual native input/reference shape changed')
        if row['frames']!=FRAMES or row['channels']!=2 or row['sample_rate_hz']!=44100 or R.pcm_sha(value)!=row['decoded_pcm_sha256'] or float(np.sum(value.astype(np.float64)**2))!=row['energy']:raise ValueError('Actual input/reference memory differs from saved PCM/energy')
    if row_identity(data['input_record'])!=row_identity(frozen['original']) or data['group_support']!=frozen['group_support']:raise ValueError('Original group/reference association changed')
    if float(np.sum(original.astype(np.float64)**2))!=frozen['input_mix_energy']:raise ValueError('Actual mixture energy differs')
    for proof in data['frozen_file_proofs']:R.reprove(proof)
def prove_raw_bass(array,row,R):
    import numpy as np
    if (not isinstance(array,np.ndarray) or array.dtype!=np.dtype('float32') or array.shape!=(FRAMES,2)
            or row['frames']!=FRAMES or row['channels']!=2 or row['sample_rate_hz']!=44100
            or not np.isfinite(array).all() or R.pcm_sha(array)!=row['decoded_pcm_sha256']):raise ValueError('Raw native prediction memory changed')

def ft_child(request_path,request_sha,work):
    """The committed input-only child entrypoint; one real original600 guard surrounds it."""
    import soundfile as sf
    source=admit_source();P,S,F,R,T=helpers();request_path=Path(request_path).resolve(strict=True)
    if digest(request_path)!=request_sha:raise ValueError('Input-only child request hash differs')
    request=json.loads(request_path.read_bytes())
    required={'schema','status','input_record','input_proof','asset_work','started','consumer_sha256','source_sha256'}
    if set(request)!=required or request['schema']!='input-only-shared-clock-ft-request-v1' or request['status']!='input_request_frozen':raise ValueError('Only native input ownership/admission/clock fields accepted by FT child')
    if request['consumer_sha256']!=digest(Path(__file__)) or request['source_sha256']!=digest(HERE/'SOURCE.json'):raise ValueError('Child source binding differs')
    started=request['started'];budget(started);proof=request['input_proof'];proof=(Path(proof['path']),proof['physical'],proof['sha256']);R.reprove(proof)
    requestproof=R.hold({'path':str(request_path),'sha256':request_sha});row=request['input_record']
    if str(proof[0])!=row['path'] or proof[2]!=row['sha256']:raise ValueError('Child saved input owner differs')
    original,rate=sf.read(row['path'],dtype='float32',always_2d=True)
    if rate!=44100:raise ValueError('Native child source rate differs')
    prove_raw_bass(original,row,R)
    inferred=P.run_inference(original,input_record=row,input_proof=proof,admitted=P.load_admission(request['asset_work']),work_root=Path(work),started=started)
    P.reprove_raw(inferred,R);R.reprove(requestproof);R.reprove(proof);budget(started)
    return inferred['raw_seal']

def run_ft_child(original,*,input_record,input_proof,asset_work,work_root,started,P,R):
    import soundfile as sf
    budget(started);R.reprove(input_proof);prove_raw_bass(original,input_record,R)
    request={'schema':'input-only-shared-clock-ft-request-v1','status':'input_request_frozen','input_record':input_record,
        'input_proof':{'path':str(input_proof[0]),'physical':list(input_proof[1]),'sha256':input_proof[2]},
        'asset_work':str(Path(asset_work).resolve()),'started':started,'consumer_sha256':digest(Path(__file__)),'source_sha256':digest(HERE/'SOURCE.json')}
    work=Path(work_root);requestpath=work/'FT-RAW-REQUEST.json'
    requestproof=publish(requestpath,request,R,[input_proof],started,lambda:prove_raw_bass(original,input_record,R))
    guardroot=ROOT/'.runtime/verification';before={p.resolve() for p in guardroot.glob('guarded-*/result.json')}
    command=[sys.executable,'-B',str(ROOT/'scripts/run_guarded_check.py'),'--minimum-launch-mib','1536','--',sys.executable,'-B',str(Path(__file__).resolve()),'--mode','ft-raw','--work-root',str(work/'ft-child'),'--raw-request',str(requestpath),'--raw-request-sha256',requestproof[2]]
    subprocess.run(command,cwd=ROOT,check=True)
    fresh={p.resolve() for p in guardroot.glob('guarded-*/result.json')}-before
    if len(fresh)!=1:raise ValueError('Exactly one fresh original FT child guard required')
    guardpath=fresh.pop();guard=json.loads(guardpath.read_bytes())
    if guard['status']!='complete' or guard['returncode']!=0 or guard['source_inventory_unchanged'] is not True or guard['limits']!={'process_tree_mib':3072,'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536}:raise ValueError('Original FT child guard failed or changed')
    if guard['command']!=command[6:]:raise ValueError('Actually supervised FT child command differs')
    proofs=[input_proof,requestproof,R.hold({'path':str(guardpath),'sha256':digest(guardpath)})]
    if len(guard['source_hashes_at_launch'])!=121:raise ValueError('Original child guard source membership differs')
    for name,value in guard['source_hashes_at_launch'].items():
        path=Path(name).resolve(strict=True)
        if not path.is_relative_to(ROOT/'src') or digest(path)!=value:raise ValueError('Original child supervised source identity differs')
        proofs.append(R.hold({'path':str(path),'sha256':value}))
    for field,leaf in [('stdout_sha256','stdout.txt'),('stderr_sha256','stderr.txt')]:
        path=guardpath.parent/leaf
        if digest(path)!=guard[field]:raise ValueError('Original FT child stream hash differs')
        proofs.append(R.hold({'path':str(path),'sha256':digest(path)}))
    rawpath=work/'ft-child/ft-bass-raw/FT-BASS-RAW-SEALED.json';raw=json.loads(rawpath.read_bytes());row=raw['output']
    if row['path']!=str((work/'ft-child/ft-bass-raw/bass.wav').resolve()) or not json_equivalent(raw['input'],input_record):raise ValueError('Child raw saved input/output association differs')
    if raw['model_inference_calls']!=P.CALLS:raise ValueError('Child target checkpoint forward count differs')
    owner=(Path(row['path']),row['physical'],row['sha256']);R.reprove(owner);proofs.extend([owner,R.hold({'path':str(rawpath),'sha256':digest(rawpath)})])
    norm=raw['normalization']['normalized_input'];proofs.append(R.hold(norm))
    bass,rate=sf.read(row['path'],dtype='float32',always_2d=True)
    if rate!=44100:raise ValueError('Child native prediction rate differs')
    prove_raw_bass(bass,row,R);state=P.admit_assets(P.load_admission(asset_work),R);proofs.extend(state['proofs'])
    def check():
        prove_raw_bass(original,input_record,R);prove_raw_bass(bass,row,R)
        if not json_equivalent(json.loads(rawpath.read_bytes()),raw):raise ValueError('FT raw report changed')
        for proof in proofs:R.reprove(proof)
        P.environment_unchanged(state,R);budget(started)
    check()
    return {'bass':bass,'row':row,'raw':raw,'raw_path':rawpath,'guard_path':guardpath,'proofs':proofs,'check':check}

def run_inference(original,*,input_record,input_proof,ft_asset_work,sw_asset_work,work_root,started):
    """Two fixed providers, no case, references, supports, grades or head choice."""
    admit_source();P,S,F,R,T=helpers();budget(started);work=Path(work_root);work.mkdir(parents=True,exist_ok=False)
    proofs=[*code_proofs(R),input_proof]
    ft=run_ft_child(original,input_record=input_record,input_proof=input_proof,asset_work=ft_asset_work,work_root=work,started=started,P=P,R=R)
    ft['check']();proofs.extend(ft['proofs'])
    sw=S.run_inference(original,input_record=input_record,input_proof=input_proof,admitted=sw_asset_work,work_root=work,started=started)
    proofs.extend(sw['original_proofs'])
    def check():
        ft['check']();sw['memory_check']();S.unchanged(R,sw['source'],sw['original_proofs'],started,sw['memory_check'])
        if not json_equivalent(json.loads(sw['raw_seal'].read_bytes()),sw['provenance']) or not json_equivalent(sw['provenance']['input'],input_record):raise ValueError('All-six SW seal/input association differs')
        if set(sw['outputs'])!=set(S.HEADS) or set(sw['records'])!=set(S.HEADS):raise ValueError('All six native SW outputs required')
        for name in S.HEADS:prove_raw_bass(sw['outputs'][name],sw['records'][name],R)
        for proof in proofs:R.reprove(proof)
        budget(started)
    check()
    record={'schema':'two-raw-bass-providers-before-any-gold-v1','status':'both_predictions_sealed','input':input_record,'profile':pin()['profile'],
        'ft':ft['raw'],'ft_raw_sha256':digest(ft['raw_path']),'ft_actual_original600_guard_sha256':digest(ft['guard_path']),
        'sw6':sw['provenance'],'sw6_raw_sha256':digest(sw['raw_seal']),'shared_monotonic_start':started,
        'gold_scoring_started':False,'GT_case_support_or_head_choice_sent_to_raw_API':False,'provider_activation':False}
    path=work/'BOTH-RAW-PREDICTIONS-SEALED.json';proof=publish(path,record,R,proofs,started,check);proofs.append(proof)
    return {'ft':ft,'sw6':sw,'record':record,'seal':path,'proofs':proofs,'check':check}

def snr_screen(metric,threshold):
    if (metric['latency_or_gain_fitted'] is not False or threshold!=10
            or any(type(metric[k]) not in (int,float) or not math.isfinite(metric[k]) or metric[k]<0 for k in ('reference_energy','error_energy'))):raise ValueError('Unfitted finite nonnegative metric and original10dB threshold required')
    if metric['reference_energy']==0:return {'applicable':False,'passed':None,'reason':'No positive bass reference denominator'}
    if metric['snr_status']=='exact_zero_error' and metric['error_energy']==0:passed=True
    elif metric['snr_status']=='finite' and type(metric['snr_db']) in (int,float) and math.isfinite(metric['snr_db']):passed=metric['snr_db']>=threshold
    else:raise ValueError('Positive reference has invalid SNR status')
    return {'applicable':True,'passed':passed,'threshold_db':threshold,'scope':'Positive-bass unfitted reconstruction SNR only'}

def measure(work,case,acquisition_path,ft_asset_work,sw_asset_work):
    source=admit_source()
    if case not in CASES:raise ValueError('Exactly two original coherent kits permitted')
    started=time.monotonic();P,S,F,R,T=helpers();work=Path(work).resolve();work.mkdir(parents=True,exist_ok=False)
    acquisition_path=Path(acquisition_path).resolve(strict=True);acquisition=json.loads(acquisition_path.read_bytes())
    data=F.build_fixture(work/'fixture',case,acquisition_path=acquisition_path)
    expected=source['observed_case_pins'][case]
    if fixture_observation(data,acquisition)!=expected:raise ValueError('First-observed media/native input/gold/recipe identity differs; no same-URL substitution')
    prove_fixture(data,R);proofs=[*code_proofs(R),*data['frozen_file_proofs']]
    raw=run_inference(data['original'],input_record=data['input_record'],input_proof=data['input_proof'],ft_asset_work=ft_asset_work,sw_asset_work=sw_asset_work,work_root=work/'predictions',started=started)
    proofs.extend(raw['proofs'])
    def check():
        prove_fixture(data,R);raw['check']()
        if fixture_observation(data,acquisition)!=expected:raise ValueError('Held fixture/provenance projection changed')
        for proof in proofs:R.reprove(proof)
        budget(started)
    check()
    # Neither measured reference nor any metric is consumed before the joint raw seal.
    metrics={}
    for name,value in [('ft',raw['ft']['bass']),('sw6',raw['sw6']['outputs']['bass'])]:
        check();metrics[name]=T.measure_named(data['group_references']['bass'],value,data['group_support']['bass'],rate=44100);check()
    check();assessments={name:snr_screen(metric,source['original_bass_snr_threshold_db']) for name,metric in metrics.items()}
    ordering='equal_error' if metrics['ft']['error_energy']==metrics['sw6']['error_energy'] else ('ft_lower_error' if metrics['ft']['error_energy']<metrics['sw6']['error_energy'] else 'sw6_lower_error')
    result={'schema':'two-known-coherent-preview-bass-SNR-comparison-v1','status':'measured','case':case,'fixed_denominator':2,
        'original_fixture_observation':expected,'fixture_freeze_sha256':digest(data['freeze_path']),'joint_raw_seal_sha256':digest(raw['seal']),
        'profile':source['profile'],'shared_monotonic_start':started,'ft':raw['ft']['raw'],'sw6':raw['sw6']['provenance'],
        'provider_roles':{'ft':'retained_baseline','sw6':'new_candidate'},
        'metrics':metrics,'comparison_SNR_screen':assessments,'reported_error_ordering':ordering,'ordering_is_posthoc_diagnostic_not_provider_selection':True,
        'full_original_bass_screen_evaluated':False,'off_support_vacuous_not_passed':True,'kick_attack_evaluated':False,
        'global_five_group_or_professional_quality_accepted':False,'provider_default_or_percase_activation':False,
        'same_original_failure_denominators_retained':True,'gain_delay_fit_EQ_or_residual':False,'elapsed_seconds':time.monotonic()-started}
    publish(work/'COHERENT-BASS-COMPARISON-RESULT.json',result,R,proofs,started,check)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--mode',choices=('measure','ft-raw'),required=True);parser.add_argument('--work-root',type=Path,required=True)
    parser.add_argument('--case',choices=CASES);parser.add_argument('--acquisition-path',type=Path);parser.add_argument('--ft-asset-work',type=Path);parser.add_argument('--sw-asset-work',type=Path)
    parser.add_argument('--raw-request',type=Path);parser.add_argument('--raw-request-sha256')
    args=parser.parse_args()
    if args.mode=='ft-raw':
        if args.raw_request is None or args.raw_request_sha256 is None or any(v is not None for v in (args.case,args.acquisition_path,args.ft_asset_work,args.sw_asset_work)):parser.error('FT raw child accepts only exact input-only request and owned workroot')
        ft_child(args.raw_request,args.raw_request_sha256,args.work_root)
    else:
        if any(v is None for v in (args.case,args.acquisition_path,args.ft_asset_work,args.sw_asset_work)) or args.raw_request is not None or args.raw_request_sha256 is not None:parser.error('Measure requires fixedcase/source and two existing asset admissions')
        measure(args.work_root,args.case,args.acquisition_path,args.ft_asset_work,args.sw_asset_work)

if __name__=='__main__':main()
