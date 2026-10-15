"""One frozen DTTNet bass specialist; six fixed cases, no production activation."""
import argparse
import copy
import gc
import hashlib
import importlib.util
import inspect
import json
import math
from pathlib import Path
import sys
import time
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CASES=('V01','V03','V04','V06','ORION','WEB_CRAWLER')
HEADS=('bass',)
ADMISSION='DTT-ASSET-ADMISSION.json'


def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def pin():return json.loads((HERE/'SOURCE.json').read_bytes())


def budget(started):
    now=time.monotonic()
    if type(started) not in (int,float) or not math.isfinite(started) or started>now:raise ValueError('Original finite monotonic start required')
    if now-started>=600:raise TimeoutError('DTT original600 whole request deadline exhausted')


def exact(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    if Path(module.__file__).resolve()!=Path(path).resolve(strict=True):raise ValueError('Actual helper origin differs')
    return module


def helpers():
    for name,row in pin()['helper_files'].items():
        path=ROOT/name
        if path.stat().st_size!=row['bytes'] or sha(path)!=row['sha256']:raise ValueError('Original helper source differs')
    kit=ROOT/'development/kit-stem-separation-candidate'
    sys.path.insert(0,str(kit))
    R=exact('_dtt_original_ownership',ROOT/'development/bsr-cascade-candidate/cascade_runner.py')
    I=exact('_dtt_original_input_binding',ROOT/'development/bsr-reusable-candidate/reusable_inference.py')
    F=exact('_dtt_original_fixture',ROOT/'development/stem-variety-candidate/fixture.py')
    P=exact('_dtt_original_bass_criteria',ROOT/'development/ft-bass-only/runner.py')
    C,T=R.helpers()
    return R,I,C,T,F,P


def inventory(R=None):
    import subprocess
    root=ROOT/'.runtime/dtt-upstream';revision=pin()['upstream']['revision']
    def git(*args):return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.PIPE)
    if git('rev-parse','HEAD').decode().strip()!=revision or git('status','--porcelain','--untracked-files=all').strip():raise ValueError('Exact clean DTT upstream source required')
    rows={}
    for name,expected in pin()['primary_source_witnesses'].items():
        body=(root/name).read_bytes();actual={'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
        if actual!=expected or body!=git('show',revision+':'+name):raise ValueError('Actual author DTT source differs')
        rows[name]=actual
    return {'revision':revision,'root':str(root),'active_source':rows}


def code_proofs(R):
    paths=[Path(__file__),HERE/'SOURCE.json',*(ROOT/n for n in pin()['helper_files'])]
    return [R.hold({'path':str(p),'sha256':sha(p)}) for p in paths]


def unchanged(R,source,proofs,started,check=None):
    if check is not None:check()
    for proof in proofs:R.reprove(proof)
    if inventory(R)!=source:raise ValueError('Actual pinned MSST source changed')
    budget(started)


def publish(path,value,R,C,source,proofs,started,check=None):
    """Original physical ownership pattern; revoke only this owned completion."""
    path=Path(path)
    if path.exists():raise FileExistsError('Refuse overwriting an original publication')
    unchanged(R,source,proofs,started,check)
    C.record(path,value)
    owner=R.hold({'path':str(path),'sha256':sha(path)})
    try:
        print(json.dumps({'status':value['status'],'path':str(path),'sha256':owner[2]}),flush=True)
        unchanged(R,source,[*proofs,owner],started,check)
    except BaseException:
        if path.exists() and R.physical(path)==owner[1]:path.unlink()
        raise
    return owner


def parse_config(path):
    import yaml
    original=yaml.safe_load(Path(path).read_bytes())
    if json.dumps(original,sort_keys=True,allow_nan=False)!=json.dumps(pin()['published_config'],sort_keys=True,allow_nan=False):raise ValueError('Exact published DTT recipe differs')
    cpu=copy.deepcopy(original);cpu['training']['use_amp']=False
    return original,cpu


def assets(work):
    started=time.monotonic();R,I,C,T,F,P=helpers()
    source=inventory(R);proofs=code_proofs(R)
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=False)
    rows={}
    for role,expected in pin()['assets'].items():
        row=R.download(expected,work/expected['filename'])
        row['expected_digest_origin']=expected['expected_digest_origin']
        row['publisher_digest_available']=True
        rows[role]=row;proofs.append(R.hold(row))
    original,cpu=parse_config(rows['config']['path'])
    if not zipfile.is_zipfile(rows['checkpoint']['path']):raise ValueError('Mmap-safe ZIP tensor container required; no pickle fallback')
    value={'schema':'fixed-DTT-owned-assets-before-load-v1','status':'assets_admitted',
        'source':source,'assets':rows,'source_pin_sha256':sha(HERE/'SOURCE.json'),
        'runner_sha256':sha(Path(__file__)),'model_inference_performed':False,
        'weight_license':'unknown','commercial_weight_rights_established':False}
    # The original600 outer guard and this same600 callback both own acquisition.
    if time.monotonic()-started>=600:raise TimeoutError('Original600 asset deadline exhausted')
    publish(work/ADMISSION,value,R,C,source,proofs,started)
    return value


def admit(work,R):
    path=Path(work).resolve(strict=True)/ADMISSION
    proof=R.hold({'path':str(path),'sha256':sha(path)});record=json.loads(path.read_bytes())
    source=inventory(R)
    if (set(record)!={'schema','status','source','assets','source_pin_sha256','runner_sha256',
                     'model_inference_performed','weight_license','commercial_weight_rights_established'}
            or record['schema']!='fixed-DTT-owned-assets-before-load-v1' or record['status']!='assets_admitted'
            or record['source']!=source or record['source_pin_sha256']!=sha(HERE/'SOURCE.json')
            or record['runner_sha256']!=sha(Path(__file__)) or record['model_inference_performed'] is not False
            or record['weight_license']!='unknown' or record['commercial_weight_rights_established'] is not False
            or set(record['assets'])!={'checkpoint','config'}):raise ValueError('Original DTT asset admission differs')
    proofs=[proof,*code_proofs(R)]
    for role,row in record['assets'].items():
        expected=pin()['assets'][role];p=Path(row['path'])
        if (p.resolve(strict=True)!=p or p.name!=expected['filename'] or row['bytes']!=expected['bytes']
                or row['sha256']!=expected['sha256'] or row['url']!=expected['url']
                or row['expected_digest_origin']!=expected['expected_digest_origin']
                or row['publisher_digest_available'] is not True):raise ValueError('Exact DTT asset role/pin differs')
        owner=(p,row['physical'],row['sha256']);R.reprove(owner);proofs.append(owner)
    for name,row in source['active_source'].items():
        proofs.append(R.hold({'path':str(Path(source['root'])/name),'sha256':row['sha256']}))
    original,cpu=parse_config(record['assets']['config']['path'])
    if not zipfile.is_zipfile(record['assets']['checkpoint']['path']):raise ValueError('No legacy-pickle/mmap fallback')
    R.reprove(proof)
    return {'record':copy.deepcopy(record),'source':source,'proofs':proofs,'original_document':original,'cpu_document':cpu}


def validate_state(values,model,torch):
    if isinstance(values,dict) and 'state_dict' in values:values=values['state_dict']
    elif isinstance(values,dict) and 'model_state_dict' in values:values=values['model_state_dict']
    if not isinstance(values,dict) or not values or not all(type(k) is str and type(v) is torch.Tensor for k,v in values.items()):
        raise ValueError('Safe Tensor-only state required; no unsafe fallback')
    expected=model.state_dict()
    if set(values)!=set(expected):raise ValueError('Strict complete tensor namespace differs')
    for name,value in values.items():
        if value.shape!=expected[name].shape or value.dtype!=expected[name].dtype or not torch.isfinite(value).all():
            raise ValueError('Tensor shape/dtype/finite values differ')
    return values


def load_model(state):
    import torch
    from ml_collections import ConfigDict
    root=Path(state['source']['root']);sys.path.insert(0,str(root))
    from models.DTTNet import DPTDFNet
    from utils.model_utils import demix
    if Path(inspect.getfile(DPTDFNet)).resolve()!=root/'models/DTTNet.py' or Path(inspect.getfile(demix)).resolve()!=root/'utils/model_utils.py':raise ValueError('Actual DTT author model/kernel origin differs')
    torch.set_num_threads(2);config=ConfigDict(copy.deepcopy(state['cpu_document']))
    model=DPTDFNet(config).float().cpu().eval()
    try:
        if model.num_target_instruments!=1:raise ValueError('Published target bass must construct exactly one output')
        values=torch.load(state['record']['assets']['checkpoint']['path'],map_location='cpu',weights_only=True,mmap=True)
        values=validate_state(values,model,torch);model.load_state_dict(values,strict=True,assign=True)
        del values;gc.collect();model.float().cpu().eval();params=list(model.parameters())
        if not params or any(p.device.type!='cpu' or p.dtype!=torch.float32 for p in params):raise ValueError('Actual model parameters must be CPU FP32')
        metadata={'torch_version':torch.__version__,'CPU_FP32_all_parameters':True,'parameter_count':sum(p.numel() for p in params),'weights_only':True,'mmap':True,'strict_state':True,'unsafe_fallback':False,'compiled_model_or_TTA':False,'target':'bass','constructed_output_heads':1}
        del params
        return model,demix,config,torch.device('cpu'),torch.inference_mode,metadata
    except BaseException:
        del model;gc.collect();raise


def validate_outputs(predicted,frames):
    import numpy as np
    if not isinstance(predicted,dict) or tuple(predicted)!=HEADS:raise ValueError('Exactly one ordered author bass head required')
    a=predicted['bass']
    if not isinstance(a,np.ndarray) or a.dtype!=np.dtype('float32') or a.shape!=(2,frames) or not np.isfinite(a).all():raise ValueError('Bass requires finite native stereo FLOAT32 geometry')
    return {'bass':a.T.copy()}


def forward(original,state,started):
    budget(started)
    model,demix,doc,device,mode,metadata=load_model(state)
    predicted=None
    try:
        budget(started)
        with mode():predicted=demix(doc,model,original.T.copy(),device,'dttnet',pbar=False)
        budget(started)
        return validate_outputs(predicted,len(original)),metadata
    finally:
        del predicted,model;gc.collect()


def run_inference(original,*,input_record,input_proof,admitted,work_root,started):
    """No gold, support, case, grade, gain, delay or output-selection inputs."""
    R,I,C,T,F,P=helpers();budget(started)
    original,row=I.bind_input(R,original,input_record,input_proof)
    state=admit(admitted,R)
    proofs=[input_proof,*state['proofs']]
    work=Path(work_root)/'dtt-bass-raw';work.mkdir(parents=True,exist_ok=False)
    unchanged(R,state['source'],proofs,started)
    outputs,model_runtime=forward(original,state,started)
    records={};pre_save={}
    for name in HEADS:
        pre_save[name]=R.pcm_sha(outputs[name])
        outputs[name],record=T._save_float(work/(name+'.wav'),outputs[name])
        record['decoded_pcm_sha256']=R.pcm_sha(outputs[name])
        if record['decoded_pcm_sha256']!=pre_save[name]:raise ValueError('Saved FLOAT32 head differs from unsaved returned PCM')
        owner=R.hold(record);record['physical']=list(owner[1]);records[name]=record;proofs.append(owner)
    def check():
        if R.pcm_sha(original)!=row['decoded_pcm_sha256']:raise ValueError('Held model input memory changed')
        validate_outputs({n:a.T for n,a in outputs.items()},len(original))
        for name in HEADS:
            if R.pcm_sha(outputs[name])!=pre_save[name]:raise ValueError('Raw bass memory changed')
        if parse_config(state['record']['assets']['config']['path'])!=(state['original_document'],state['cpu_document']):
            raise ValueError('Held paired runtime recipe changed')
    provenance={'schema':'owned-DTT-bass-native-prediction-before-gold-v1','status':'raw_sealed',
        'input':row,'geometry':{'frames':len(original),'channels':2,'sample_rate_hz':44100,'canonical_origin_frame':0},
        'profile':pin()['profile'],'asset_admission':state['record'],'source':state['source'],
        'original_recipe':state['original_document'],'cpu_recipe':state['cpu_document'],
        'model_runtime':model_runtime,'model_inference_calls':pin()['model_inference_calls'],
        'head_order':list(HEADS),'bass_index':0,'external_input_normalization_or_conditioning':False,'published_inference_normalize':'ABSENT_EFFECTIVELY_DISABLED','pre_save_returned_FLOAT32_pcm_sha256':pre_save,
        'output_records':records,'gold_or_support_sent_to_inference':False,
        'normalization_gain_delay_EQ_residual_or_head_selection':False,
        'upstream_nan_to_num_present_cannot_prove_unsanitized_internal_output':True,
        'commercial_weight_rights_established':False,'quality_acceptance_claimed':False}
    path=work/'DTT-BASS-RAW-SEALED.json'
    proof=publish(path,provenance,R,C,state['source'],proofs,started,check)
    return {'outputs':outputs,'provenance':provenance,'raw_seal':path,'source':state['source'],
            'records':records,'original_proofs':[*proofs,proof],'memory_check':check}


def fixture_identity(data):
    frozen=data['freeze'];required=set(frozen['native_frame_mapping'])
    return {'input':{k:data['input_record'][k] for k in ('decoded_pcm_sha256','frames','channels','sample_rate_hz')},
        'bass_reference':{k:frozen['group_references']['bass'][k] for k in ('decoded_pcm_sha256','frames','channels','sample_rate_hz')},
        'bass_support':frozen['group_support']['bass'],
        'source_inventory_before':{k:v for k,v in frozen['source_inventory_before'].items() if k in required},
        'source_inventory_after':{k:v for k,v in frozen['source_inventory_after'].items() if k in required},
        'native_frame_mapping':frozen['native_frame_mapping'],'group_source_membership':frozen['group_source_membership'],
        'input_mix_energy':frozen['input_mix_energy']}


def bass_assessment(metric,mix_energy,criteria):
    if criteria!=pin()['original_criteria'] or type(mix_energy) not in (int,float) or not math.isfinite(mix_energy) or mix_energy<=0:raise ValueError('Original criteria and positive finite original mixture required')
    if metric['latency_or_gain_fitted'] is not False or any(type(metric[k]) not in (int,float) or not math.isfinite(metric[k]) or metric[k]<0 for k in ('reference_energy','error_energy','target_absent_energy')):raise ValueError('Unfitted finite original metric required')
    ref=metric['reference_energy'];checks={}
    if ref==0:
        if metric['snr_status']!='zero_reference_energy' or metric['snr_db'] is not None:raise ValueError('Zero target cannot acquire positive SNR')
        checks['zero_target_allocation']=metric['target_absent_energy']<=mix_energy*criteria['combined_zero_target_energy_fraction_of_actual_mixture_max']
        off={'applicable':False,'passed':None,'reason':'Zero bass reference; allocation uses actual mixture denominator'}
    else:
        if metric['snr_status']=='exact_zero_error' and metric['error_energy']==0:checks['bass_snr']=True
        elif metric['snr_status']=='finite' and type(metric['snr_db']) in (int,float) and math.isfinite(metric['snr_db']):checks['bass_snr']=metric['snr_db']>=criteria['positive_group_raw_snr_db_min']
        else:raise ValueError('Positive target requires finite or exact-zero-error SNR')
        applicable=metric['target_absent_frames']>0
        passed=metric['target_absent_energy']<=ref*criteria['positive_group_absent_energy_fraction_of_reference_max'] if applicable else None
        off={'applicable':applicable,'passed':passed,'reason':'Actual reference-absent native frames' if applicable else 'Full support; off-support test is vacuous and NOT passed'}
        if applicable:checks['bass_outside_support']=passed
    return {'checks':checks,'bass_engineering_screen_pass':all(checks.values()),'off_support':off,'full_five_group_screen_evaluated':False,'professional_or_general_music_quality_accepted':False}


def measure(work,case,acquisition_path,asset_work):
    if case not in CASES:raise ValueError('Exactly six fixed cases permitted')
    started=time.monotonic();R,I,C,T,F,P=helpers();proofs=code_proofs(R)
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=False)
    ap=Path(acquisition_path).resolve(strict=True);proofs.append(R.hold({'path':str(ap),'sha256':sha(ap)}));acquisition=json.loads(ap.read_bytes())
    if case.startswith('V'):
        data=F.build_fixture(work/'fixture',case,acquisition_path=ap);expected=pin()['fixed_fixture_identity'][case]
        def fixture_check():
            P.prove_fixture_arrays(data,R,F)
            if fixture_identity(data)!=expected:raise ValueError('Original native source/recipe/gold/support differs')
        observed=fixture_identity(data)
    else:
        K=exact('_dtt_original_coherent_comparison',ROOT/'development/coherent-bass-comparison/runner.py')
        CF=exact('_dtt_original_coherent_fixture',ROOT/'development/coherent-cc0-preview-candidate/fixture.py')
        data=CF.build_fixture(work/'fixture',case,acquisition_path=ap);expected=pin()['fixed_fixture_identity'][case]
        def fixture_check():
            K.prove_fixture(data,R)
            if K.fixture_observation(data,acquisition)!=expected:raise ValueError('Original coherent media/native/recipe/gold/support differs')
        observed=K.fixture_observation(data,acquisition)
    fixture_check();proofs.extend(data['frozen_file_proofs']);proofs.append(R.hold({'path':str(data['freeze_path']),'sha256':sha(data['freeze_path'])}))
    cp=ROOT/'development/stem-variety-runner-candidate/CRITERIA.json';criteria=json.loads(cp.read_bytes())
    if criteria!=pin()['original_criteria']:raise ValueError('Original unchanged bass criteria differ')
    proofs.append(R.hold({'path':str(cp),'sha256':sha(cp)}))
    inferred=run_inference(data['original'],input_record=data['input_record'],input_proof=data['input_proof'],admitted=asset_work,work_root=work,started=started)
    def check():
        fixture_check();inferred['memory_check']()
        if json.loads(inferred['raw_seal'].read_bytes())!=json.loads(json.dumps(inferred['provenance'])):raise ValueError('Raw bass seal association differs')
    check();metric=T.measure_named(data['group_references']['bass'],inferred['outputs']['bass'],data['group_support']['bass'],rate=44100);check()
    if metric['reference_energy']!=data['freeze']['group_references']['bass']['energy']:raise ValueError('Original gold energy changed')
    energy=float(data['freeze']['input_mix_energy']);assessment=bass_assessment(metric,energy,criteria)
    result={'schema':'fixed-six-DTT-bass-probe-result-v1','status':'measured','case':case,'fixed_denominator':6,'profile':pin()['profile'],'model_inference_calls':pin()['model_inference_calls'],'inference':inferred['provenance'],'raw_prediction_seal_sha256':sha(inferred['raw_seal']),'output_records':inferred['records'],'metric':metric,'assessment':assessment,'original_fixture_identity':observed,'fixture_freeze_sha256':sha(data['freeze_path']),'criteria':criteria,'criteria_sha256':sha(cp),'input_mix_energy':energy,'previous_FT_SW_outcomes':pin()['retained_previous_outcomes'][case],'historical_failures_retained':True,'elapsed_seconds':time.monotonic()-started,'quality_acceptance_claimed':False,'commercial_weight_rights_established':False,'default_activation_or_provider_selection':False}
    publish(work/'DTT-BASS-RESULT.json',result,R,C,inferred['source'],[*proofs,*inferred['original_proofs']],started,check)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=('assets','measure'),required=True)
    p.add_argument('--work-root',type=Path,required=True);p.add_argument('--case',choices=CASES)
    p.add_argument('--asset-work',type=Path);p.add_argument('--acquisition-path',type=Path)
    a=p.parse_args()
    if a.mode=='assets':
        if any(v is not None for v in (a.case,a.asset_work,a.acquisition_path)):p.error('Assets takes only exclusive work root')
        assets(a.work_root)
    else:
        if any(v is None for v in (a.case,a.asset_work,a.acquisition_path)):p.error('Measure requires fixed case/assets/scoped acquisition')
        measure(a.work_root,a.case,a.acquisition_path,a.asset_work)


if __name__=='__main__':main()
