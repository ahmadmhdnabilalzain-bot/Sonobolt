"""One guarded author BS-RoFormer broad-stem comparison; research only."""
import argparse
import copy
import hashlib
import importlib
import inspect
import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

REPO=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
UPSTREAM='5a3e16d1f7e6ac489bddbeb25069595527e170ce'
STEMS=('drums','bass','other','vocals')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def physical(path):
    s=Path(path).stat()
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink,s.st_mode]


def helpers():
    kit=REPO/'development/kit-stem-separation-candidate'
    if str(kit) not in sys.path: sys.path.insert(0,str(kit))
    C=importlib.import_module('runner')
    T=importlib.import_module('teacher')
    if Path(C.__file__).resolve()!=kit/'runner.py' or Path(T.__file__).resolve()!=kit/'teacher.py':
        raise ValueError('Original teacher/runner import origin differs')
    return C,T


def source_pin():
    return json.loads((HERE/'SOURCE.json').read_bytes())


def inventory():
    root=REPO/'.runtime/bsr-upstream'
    def git(*args):
        return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.PIPE)
    if git('rev-parse','HEAD').decode().strip()!=UPSTREAM:
        raise ValueError('Author BSR source revision differs')
    if git('status','--porcelain','--untracked-files=all').strip():
        raise ValueError('Author BSR checkout is not an unchanged clean source tree')
    names=git('ls-files','--','models/bs_roformer','utils/model_utils.py','LICENSE').decode().splitlines()
    rows={}
    for name in names:
        body=(root/name).read_bytes()
        if body!=git('show',UPSTREAM+':'+name):
            raise ValueError('Active author BSR source differs from exact Git blob')
        rows[name]={'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
    if 'models/bs_roformer/bs_roformer.py' not in rows or 'utils/model_utils.py' not in rows:
        raise ValueError('Required author model/demix source missing')
    return {'revision':UPSTREAM,'root':str(root),'active_source':rows}


def download(asset,path):
    """One bounded acquisition. Fresh SHA is a local witness, not publisher SHA."""
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    count=0; deadline=time.monotonic()+300
    try:
        with urllib.request.urlopen(asset['url'],timeout=60) as response, path.open('xb') as stream:
            while block:=response.read(1024*1024):
                count+=len(block)
                if count>asset['bytes'] or time.monotonic()>deadline:
                    raise ValueError('Approved BSR asset size/deadline exceeded')
                stream.write(block)
    except Exception as exc:
        raise RuntimeError('Approved BSR acquisition failed: '+type(exc).__name__) from None
    digest=sha(path)
    if count!=asset['bytes'] or (asset['sha256'] is not None and digest!=asset['sha256']):
        raise ValueError('Approved BSR asset bytes/hash differs')
    return {'path':str(path),'bytes':count,'sha256':digest,'physical':physical(path),
            'url':asset['url'],'publisher_digest_available':asset['sha256'] is not None}


def assets(work):
    C,_=helpers(); pin=source_pin(); before=inventory(); rows={}
    for name,asset in pin['assets'].items():
        rows[name]=download(asset,work/'bsr-assets'/asset['filename'])
    if inventory()!=before:
        raise ValueError('Author source changed during BSR asset acquisition')
    C.record(work/'BSR-ASSET-ADMISSION.json',{'schema':'bsr-original-assets-before-load-v1',
             'source':before,'assets':rows,'source_pin_sha256':sha(HERE/'SOURCE.json'),
             'checkpoint_integrity':'Exact release URL/size; fresh SHA256 locally frozen before safe tensor-only loading; publisher digest unavailable',
             'model_inference_performed':False,'commercial_weight_rights_established':False})


def cpu_document(doc):
    if (doc['audio']['sample_rate']!=44100 or doc['audio']['num_channels']!=2
            or doc['audio']['chunk_size']!=485100 or doc['model']['num_stems']!=4
            or doc['model']['stereo'] is not True or doc['model']['flash_attn'] is not True
            or doc['training']['instruments']!=list(STEMS) or doc['training']['target_instrument'] is not None
            or doc['inference']['num_overlap']!=2):
        raise ValueError('Paired four-stem BSR recipe differs')
    result=copy.deepcopy(doc)
    result['inference']['batch_size']=1
    result['training']['use_amp']=False
    # Preserve original flash_attn=True: Attend uses torch SDPA on CPU here.
    # This does not request a CUDA device, install flash-attn, or change weights.
    return result


def validate_predictions(predictions,*,frames):
    import numpy as np
    if not isinstance(predictions,dict) or set(predictions)!=set(STEMS):
        raise ValueError('Exact four named BSR broad stems required; no kick head exists')
    result={}
    for name in STEMS:
        value=predictions[name]
        if (not isinstance(value,np.ndarray) or value.dtype!=np.dtype('float32')
                or value.shape!=(2,frames) or not np.isfinite(value).all()):
            raise ValueError('Author broad output geometry/nonfinite data differs')
        result[name]=value.T.copy()
    return result


def score_broad(refs,drums_gold,support,outputs,*,measure):
    import numpy as np
    empty=np.zeros_like(refs['kick'])
    metrics={
        'bs_roformer_drums':measure(drums_gold,outputs['drums'],sorted(support['kick']+support['snare'])),
        'bs_roformer_bass':measure(refs['bass'],outputs['bass'],support['bass']),
        'drums_as_kick_proxy':measure(refs['kick'],outputs['drums'],support['kick']),
        'empty_target_vocals':measure(empty,outputs['vocals'],[]),
        'empty_target_other':measure(empty,outputs['other'],[]),
    }
    metrics['drums_as_kick_proxy']['estimate_is_isolated_kick']=False
    return metrics


def measure(work):
    import gc
    import numpy as np
    import torch
    import yaml
    C,T=helpers()
    pin=source_pin(); before=inventory()
    admitted=json.loads((work/'BSR-ASSET-ADMISSION.json').read_bytes())
    if admitted['source']!=before or admitted['source_pin_sha256']!=sha(HERE/'SOURCE.json'):
        raise ValueError('Original BSR source/admission changed')
    for role,row in admitted['assets'].items():
        path=Path(row['path'])
        if physical(path)!=row['physical'] or sha(path)!=row['sha256'] or physical(path)!=row['physical']:
            raise ValueError('Original admitted BSR asset owner/content changed')
        if row['bytes']!=pin['assets'][role]['bytes']:
            raise ValueError('Original BSR asset length differs')
    config_path=Path(admitted['assets']['config']['path'])
    if sha(config_path)!=pin['assets']['config']['sha256']:
        raise ValueError('Paired BSR config SHA differs')
    class TupleSafeLoader(yaml.SafeLoader):
        pass
    TupleSafeLoader.add_constructor('tag:yaml.org,2002:python/tuple',
        lambda loader,node:tuple(loader.construct_sequence(node,deep=True)))
    original_doc=yaml.load(config_path.read_bytes(),Loader=TupleSafeLoader)
    doc=cpu_document(original_doc)
    original,refs,support=T.build_fixture(work)
    frozen_path=work/'TEACHER-REFERENCE-FREEZE.json'
    frozen=json.loads(frozen_path.read_bytes())
    pins={'raw_sources':{r['role']:{'raw_sha256':r['raw_sha256'],'native':r['native']}
                         for r in frozen['raw_source_rows']}}
    T._check_direct_reference_identity(pins,frozen['protocol'])
    constructor=hashlib.sha256(inspect.getsource(T.build_fixture).encode()).hexdigest()
    if constructor!=T.PRIOR_BUILD_FIXTURE_SOURCE_SHA256:
        raise ValueError('Original teacher reference constructor changed')
    drums_gold,drums_record=T._save_float(work/'true-kick-plus-snare.wav',T._direct_input(refs))
    def pcm_sha(value):
        return hashlib.sha256(value.astype('<f4',copy=False).tobytes(order='C')).hexdigest()
    reference_files={name:{**frozen['references'][name],'decoded_pcm_sha256':pcm_sha(refs[name])}
                     for name in ('kick','snare','bass')}
    input_record={**frozen['original'],'decoded_pcm_sha256':pcm_sha(original),
                  'input_mix_energy':float(np.sum(original.astype(np.float64)**2))}
    drums_record['decoded_pcm_sha256']=pcm_sha(drums_gold)
    C.record(work/'BSR-INPUT-FREEZE.json',{'schema':'same-recorded-references-before-bsr-inference-v1',
          'input':input_record,'references':reference_files,'combined_drums_gold':drums_record,
          'teacher_reference_freeze_sha256':sha(frozen_path),'constructor_source_sha256':constructor,
          'prior_reference_freeze_sha256':T.PRIOR_REFERENCE_FREEZE_SHA256,
          'prior_container_PCM_equality':'UNVERIFIED; exact prior raw/native/protocol/constructor, fresh saved-file/PCM hashes only',
          'original_recipe':original_doc,'cpu_recipe':doc,
          'cpu_changes':{'device':'cpu','dtype':'float32','use_amp':False,'batch_size':1,
                         'flash_attn':'Original True retained; author Torch SDPA CPU path, not CUDA kernel'},
          'normalization_EQ_rescaling_fitted_gain_delay_permutation':False})
    input_freeze_sha=sha(work/'BSR-INPUT-FREEZE.json')
    held=[]
    for row in [input_record,drums_record,*reference_files.values(),
                {'path':str(frozen_path),'sha256':sha(frozen_path)},
                {'path':str(work/'BSR-INPUT-FREEZE.json'),'sha256':input_freeze_sha}]:
        path=Path(row['path']); identity=physical(path)
        if sha(path)!=row['sha256'] or physical(path)!=identity:
            raise ValueError('Current BSR input/reference changed before inference')
        held.append((path,identity,row['sha256']))
    sys.path.insert(0,before['root'])
    from models.bs_roformer import BSRoformer
    from utils.model_utils import demix
    from ml_collections import ConfigDict
    if (Path(inspect.getfile(BSRoformer)).resolve()!=Path(before['root'])/'models/bs_roformer/bs_roformer.py'
            or Path(inspect.getfile(demix)).resolve()!=Path(before['root'])/'utils/model_utils.py'):
        raise ValueError('Actually imported author model/demix origin differs')
    torch.set_num_threads(2)
    model=BSRoformer(**doc['model']).float().cpu().eval()
    state=torch.load(admitted['assets']['checkpoint']['path'],map_location='cpu',weights_only=True,mmap=True)
    if isinstance(state,dict) and 'state_dict' in state: state=state['state_dict']
    elif isinstance(state,dict) and 'model_state_dict' in state: state=state['model_state_dict']
    if not isinstance(state,dict) or not state or not all(isinstance(k,str) and isinstance(v,torch.Tensor) for k,v in state.items()):
        raise ValueError('Unsupported safe tensor-only BSR checkpoint; no arbitrary-pickle fallback')
    model.load_state_dict(state,strict=True,assign=True)
    del state; gc.collect()
    model.float().cpu().eval()
    with torch.inference_mode():
        predicted=demix(ConfigDict(doc),model,original.T.copy(),torch.device('cpu'),'bs_roformer',pbar=False)
    outputs=validate_predictions(predicted,frames=T.FRAMES)
    del predicted,model; gc.collect()
    metrics=score_broad(refs,drums_gold,support,outputs,measure=T.measure_named)
    saved={}; destination=work/'bsr-raw-output'; destination.mkdir()
    for name,audio in outputs.items():
        actual,saved[name]=T._save_float(destination/(name+'.wav'),audio)
        saved[name]['decoded_pcm_sha256']=pcm_sha(actual)
    for path,identity,digest in held:
        if physical(path)!=identity or sha(path)!=digest or physical(path)!=identity:
            raise ValueError('Current BSR input/reference owner/content changed')
    for row in frozen['raw_source_rows']: T._verify_raw(row)
    for row in admitted['assets'].values():
        path=Path(row['path'])
        if physical(path)!=row['physical'] or sha(path)!=row['sha256']:
            raise ValueError('Original BSR asset changed during inference')
    if inventory()!=before:
        raise ValueError('Author BSR source changed during inference')
    C.record(work/'BSR-RESULT.json',{'schema':'recorded-teacher-author-bsr-broad-comparison-v1',
          'status':'measured','model_inference_calls':{'bs_roformer':1,'hdemucs':0,'drumsep':0},
          'quality_acceptance_claimed':False,'metrics':metrics,'input_mix_energy':input_record['input_mix_energy'],
          'input':input_record,'references':reference_files,'combined_drums_gold':drums_record,
          'input_freeze_sha256':input_freeze_sha,'asset_admission':admitted,'source':before,
          'output_files':saved,'dedicated_kick':'NOT_MEASURED: four-stem BSR has no kick head; separate MDX stage is not run',
          'normalization_EQ_fitted_gain_latency_permutation':False,
          'limitations':['One controlled acoustic reference mixture; no commercial-song or professional qualification.',
                         'Author demix sanitizes NaN/infinities; finite outputs do not prove absence of internal sanitization.',
                         'Author STFT, zero-DC and overlap-add remain unchanged; no added waveform filter.',
                         'CPU elapsed/peak memory are actual original-guard observations, not source-level promises.',
                         'Checkpoint commercial terms undocumented; research evaluation only.',
                         'Combined-drums metric is not proof of isolated kick/snare quality.']})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=['assets','measure'],required=True)
    parser.add_argument('--work-root',type=Path,required=True)
    args=parser.parse_args()
    if args.mode=='assets': assets(args.work_root)
    else: measure(args.work_root)
