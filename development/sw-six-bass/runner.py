"""One fixed six-head SW mirror probe; only native bass index0 is scored."""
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
CASES=('V01','V03','V04','V06')
HEADS=('bass','drums','other','vocals','guitar','piano')
ADMISSION='SW-SIX-ASSET-ADMISSION.json'


def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def pin():return json.loads((HERE/'SOURCE.json').read_bytes())


def budget(started):
    now=time.monotonic()
    if type(started) not in (int,float) or not math.isfinite(started) or started>now:
        raise ValueError('Original finite monotonic start required')
    if now-started>=900:raise TimeoutError('SW_SIX_BASS900_4096 whole measurement deadline exhausted')


def exact(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    if Path(module.__file__).resolve()!=Path(path).resolve(strict=True):raise ValueError('Actual helper origin differs')
    return module


def helpers():
    for name,row in pin()['helper_files'].items():
        path=ROOT/name
        if path.stat().st_size!=row['bytes'] or sha(path)!=row['sha256']:raise ValueError('Original helper source differs')
    R=exact('_sw6_original_ownership',ROOT/'development/bsr-cascade-candidate/cascade_runner.py')
    I=exact('_sw6_original_input_binding',ROOT/'development/bsr-reusable-candidate/reusable_inference.py')
    F=exact('_sw6_original_fixture',ROOT/'development/stem-variety-candidate/fixture.py')
    P=exact('_sw6_original_bass_criteria',ROOT/'development/ft-bass-only/runner.py')
    C,T=R.helpers()
    return R,I,C,T,F,P


def inventory(R):
    current=R.inventory()
    if current['revision']!=pin()['upstream']['revision']:raise ValueError('Pinned MSST revision differs')
    for name,row in pin()['primary_source_witnesses'].items():
        if current['active_source'].get(name)!=row:raise ValueError('Inspected model/kernel source differs')
    return current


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
    class TupleSafeLoader(yaml.SafeLoader):pass
    TupleSafeLoader.add_constructor('tag:yaml.org,2002:python/tuple',
        lambda loader,node:tuple(loader.construct_sequence(node,deep=True)))
    original=yaml.load(Path(path).read_bytes(),Loader=TupleSafeLoader)
    for section,key in [('audio','sample_rate'),('audio','num_channels'),('audio','chunk_size'),
                        ('model','dim'),('model','depth'),('model','num_stems'),
                        ('inference','batch_size'),('inference','num_overlap')]:
        if not isinstance(original,dict) or type(original.get(section,{}).get(key)) is not int:
            raise ValueError('Exact six-head native/chunk/ordered recipe differs')
    if (not isinstance(original,dict) or original['audio']['sample_rate']!=44100
            or original['audio']['num_channels']!=2 or original['audio']['chunk_size']!=588800
            or original['model']['dim']!=256 or original['model']['depth']!=12
            or original['model']['num_stems']!=6 or original['model']['stereo'] is not True
            or original['model']['flash_attn'] is not True
            or original['training']['instruments']!=list(HEADS)
            or original['training']['target_instrument'] is not None
            or original['inference']['batch_size']!=1 or original['inference']['num_overlap']!=2
            or original['inference']['normalize'] is not False
            or 'chunk_size' in original['inference']):
        raise ValueError('Exact six-head native/chunk/ordered recipe differs')
    cpu=copy.deepcopy(original)
    cpu['training']['use_amp']=False
    return original,cpu


def assets(work):
    started=time.monotonic();R,I,C,T,F,P=helpers()
    source=inventory(R);proofs=code_proofs(R)
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=False)
    rows={}
    for role,expected in pin()['assets'].items():
        row=R.download(expected,work/expected['filename'])
        row['expected_digest_origin']=expected['expected_digest_origin']
        row['registry_digest_available']=True
        rows[role]=row;proofs.append(R.hold(row))
    original,cpu=parse_config(rows['config']['path'])
    if not zipfile.is_zipfile(rows['checkpoint']['path']):raise ValueError('Mmap-safe ZIP tensor container required; no pickle fallback')
    value={'schema':'fixed-sw6-owned-assets-before-load-v1','status':'assets_admitted',
        'source':source,'assets':rows,'source_pin_sha256':sha(HERE/'SOURCE.json'),
        'runner_sha256':sha(Path(__file__)),'model_inference_performed':False,
        'weight_license':'unknown','commercial_weight_rights_established':False}
    # The outer ORIGINAL600 guard owns acquisition. The900 callback is never an
    # acquisition extension: fail explicitly at600 in addition to that guard.
    if time.monotonic()-started>=600:raise TimeoutError('Original600 asset deadline exhausted')
    publish(work/ADMISSION,value,R,C,source,proofs,started)
    return value


def admit(work,R):
    path=Path(work).resolve(strict=True)/ADMISSION
    proof=R.hold({'path':str(path),'sha256':sha(path)});record=json.loads(path.read_bytes())
    source=inventory(R)
    if (set(record)!={'schema','status','source','assets','source_pin_sha256','runner_sha256',
                     'model_inference_performed','weight_license','commercial_weight_rights_established'}
            or record['schema']!='fixed-sw6-owned-assets-before-load-v1' or record['status']!='assets_admitted'
            or record['source']!=source or record['source_pin_sha256']!=sha(HERE/'SOURCE.json')
            or record['runner_sha256']!=sha(Path(__file__)) or record['model_inference_performed'] is not False
            or record['weight_license']!='unknown' or record['commercial_weight_rights_established'] is not False
            or set(record['assets'])!={'checkpoint','config'}):raise ValueError('Original SW6 asset admission differs')
    proofs=[proof,*code_proofs(R)]
    for role,row in record['assets'].items():
        expected=pin()['assets'][role];p=Path(row['path'])
        if (p.resolve(strict=True)!=p or p.name!=expected['filename'] or row['bytes']!=expected['bytes']
                or row['sha256']!=expected['sha256'] or row['url']!=expected['url']
                or row['expected_digest_origin']!=expected['expected_digest_origin']
                or row['registry_digest_available'] is not True):raise ValueError('Exact SW6 asset role/pin differs')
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
    root=Path(state['source']['root'])
    if str(root) not in sys.path:sys.path.insert(0,str(root))
    from models.bs_roformer import BSRoformer
    from utils.model_utils import demix
    if (Path(inspect.getfile(BSRoformer)).resolve()!=root/'models/bs_roformer/bs_roformer.py'
            or Path(inspect.getfile(demix)).resolve()!=root/'utils/model_utils.py'):
        raise ValueError('Actual author model/kernel import origin differs')
    if not set(state['cpu_document']['model'])<=set(inspect.signature(BSRoformer).parameters):
        raise ValueError('Paired config incompatible with exact inspected constructor')
    torch.set_num_threads(2)
    model=BSRoformer(**state['cpu_document']['model']).float().cpu().eval()
    try:
        values=torch.load(state['record']['assets']['checkpoint']['path'],map_location='cpu',weights_only=True,mmap=True)
        values=validate_state(values,model,torch)
        model.load_state_dict(values,strict=True,assign=True)
        del values;gc.collect()
        model.float().cpu().eval()
        params=list(model.parameters())
        if not params or any(p.device.type!='cpu' or p.dtype!=torch.float32 for p in params):
            raise ValueError('Actual model parameters must be CPU FP32')
        metadata={'torch_version':torch.__version__,'CPU_FP32_all_parameters':True,
            'parameter_count':sum(p.numel() for p in params),'weights_only':True,'mmap':True,
            'strict_state':True,'unsafe_fallback':False,'compiled_model_or_TTA':False}
        del params
        return model,demix,ConfigDict(copy.deepcopy(state['cpu_document'])),torch.device('cpu'),torch.inference_mode,metadata
    except BaseException:
        del model;gc.collect();raise


def validate_outputs(predicted,frames):
    import numpy as np
    if not isinstance(predicted,dict) or tuple(predicted)!=HEADS:raise ValueError('Exact six ordered author heads required')
    result={}
    for name in HEADS:
        a=predicted[name]
        if not isinstance(a,np.ndarray) or a.dtype!=np.dtype('float32') or a.shape!=(2,frames) or not np.isfinite(a).all():
            raise ValueError('All six heads require finite native stereo FLOAT32 geometry')
        result[name]=a.T.copy()
    return result


def forward(original,state,started):
    budget(started)
    model,demix,doc,device,mode,metadata=load_model(state)
    predicted=None
    try:
        budget(started)
        with mode():predicted=demix(doc,model,original.T.copy(),device,'bs_roformer',pbar=False)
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
    work=Path(work_root)/'sw-six-raw';work.mkdir(parents=True,exist_ok=False)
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
            if R.pcm_sha(outputs[name])!=pre_save[name]:raise ValueError('Raw six-head memory changed')
        if parse_config(state['record']['assets']['config']['path'])!=(state['original_document'],state['cpu_document']):
            raise ValueError('Held paired runtime recipe changed')
    provenance={'schema':'owned-six-raw-native-predictions-before-gold-v1','status':'raw_sealed',
        'input':row,'geometry':{'frames':len(original),'channels':2,'sample_rate_hz':44100,'canonical_origin_frame':0},
        'profile':pin()['profile'],'asset_admission':state['record'],'source':state['source'],
        'original_recipe':state['original_document'],'cpu_recipe':state['cpu_document'],
        'model_runtime':model_runtime,'model_inference_calls':pin()['model_inference_calls'],
        'head_order':list(HEADS),'bass_index':0,'pre_save_returned_FLOAT32_pcm_sha256':pre_save,
        'output_records':records,'gold_or_support_sent_to_inference':False,
        'normalization_gain_delay_EQ_residual_or_head_selection':False,
        'upstream_nan_to_num_present_cannot_prove_unsanitized_internal_output':True,
        'commercial_weight_rights_established':False,'quality_acceptance_claimed':False}
    path=work/'SW-SIX-RAW-SEALED.json'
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


def measure(work,case,acquisition_path,asset_work):
    if case not in CASES:raise ValueError('Exactly fixedV01/V03/V04/V06 permitted')
    started=time.monotonic();R,I,C,T,F,P=helpers();proofs=code_proofs(R)
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=False)
    ap=Path(acquisition_path).resolve(strict=True);proofs.append(R.hold({'path':str(ap),'sha256':sha(ap)}))
    acquisition=json.loads(ap.read_bytes());proofs.extend(R.hold(row) for row in [*acquisition['assets'],*acquisition['rights_witnesses']])
    data=F.build_fixture(work,case,acquisition_path=ap)
    expected=copy.deepcopy(pin()['fixed_fixture_identity'][case])
    if fixture_identity(data)!=expected:raise ValueError('Original native source/recipe/gold/support differs')
    P.prove_fixture_arrays(data,R,F)
    proofs.extend(data['frozen_file_proofs']);proofs.append(R.hold({'path':str(data['freeze_path']),'sha256':sha(data['freeze_path'])}))
    cp=ROOT/'development/stem-variety-runner-candidate/CRITERIA.json';criteria=json.loads(cp.read_bytes())
    if criteria!=pin()['original_criteria']:raise ValueError('Original unchanged bass criteria differ')
    proofs.append(R.hold({'path':str(cp),'sha256':sha(cp)}))
    for proof in proofs:R.reprove(proof)
    inferred=run_inference(data['original'],input_record=data['input_record'],input_proof=data['input_proof'],
        admitted=asset_work,work_root=work,started=started)
    def check():
        inferred['memory_check']();P.prove_fixture_arrays(data,R,F)
        if fixture_identity(data)!=expected:raise ValueError('Original fixture association changed')
        if json.loads(inferred['raw_seal'].read_bytes())!=json.loads(json.dumps(inferred['provenance'])):
            raise ValueError('All-six raw prediction seal association differs')
    check()
    metric=T.measure_named(data['group_references']['bass'],inferred['outputs']['bass'],data['group_support']['bass'],rate=44100)
    check();energy=F.energy(data['original']);assessment=P.bass_assessment(metric,energy,criteria)
    result={'schema':'fixed-four-sw-six-bass-probe-result-v1','status':'measured','case':case,'fixed_denominator':4,
        'profile':pin()['profile'],'model_inference_calls':pin()['model_inference_calls'],
        'inference':inferred['provenance'],'raw_prediction_seal_sha256':sha(inferred['raw_seal']),
        'output_records':inferred['records'],'metric':metric,'assessment':assessment,
        'original_fixture_identity':fixture_identity(data),'fixture_freeze_sha256':sha(data['freeze_path']),
        'criteria':criteria,'criteria_sha256':sha(cp),'input_mix_energy':energy,
        'prior_FT_PCM_or_metric_reproduction_claimed':False,'historical_FT_failures_retained':True,
        'elapsed_seconds':time.monotonic()-started,'quality_acceptance_claimed':False,
        'commercial_weight_rights_established':False,'limits':pin()['limitations']}
    publish(work/'SW-SIX-BASS-RESULT.json',result,R,C,inferred['source'],
        [*proofs,*inferred['original_proofs']],started,check)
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
