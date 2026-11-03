"""One total FULLCHAIN900 recorded BSR-to-DrumSep measurement; research only."""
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
PROFILE={'name':'FULLCHAIN900','timeout_seconds':900,'process_tree_memory_mib':3072,
         'floor_mib':256,'minimum_launch_mib':1536,'cpu_threads':2}
BSR_CHECKPOINT_SHA256='3e9daecd70aaed5b5a0d1f861cc4d77eaa45afb3fc6301b1cf32c1be0f5868fb'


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
            'url':asset['url'],'publisher_digest_available':False,
            'expected_digest_origin':asset.get('expected_digest_origin','Pinned prior source witness')}


def assets(work):
    """Acquire exactly BSR+MDX assets; no HDEMUCS installation or inference."""
    C,_=helpers(); pin=source_pin(); before=inventory(); mdx_before=C.upstream_inventory()
    rows={}
    for name,asset in pin['assets'].items():
        rows[name]=download(asset,work/'bsr-assets'/asset['filename'])
    mdx={}
    for name,(size,digest) in C.ASSETS.items():
        expected=pin['mdx_assets'][name]
        if expected['bytes']!=size or expected['sha256']!=digest:
            raise ValueError('Original MDX asset pins differ')
        path=work/'assets'/name
        C.acquire(expected['url'],path,size,digest)
        mdx[name]={'path':str(path),'bytes':size,'sha256':digest,'physical':physical(path)}
    if inventory()!=before or C.upstream_inventory()!=mdx_before:
        raise ValueError('Original separator sources changed during acquisition')
    C.record(work/'CASCADE-ASSET-ADMISSION.json',{'schema':'bsr-mdx-cascade-original-assets-v1',
          'source':before,'assets':rows,'mdx_source':mdx_before,'mdx_assets':mdx,
          'source_pin_sha256':sha(HERE/'SOURCE.json'),'inference_performed':False,
          'checkpoint_integrity':'BSR expected digest from prior actual acquisition; not publisher checksum',
          'commercial_weight_rights_established':False})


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


def pcm_sha(value):
    return hashlib.sha256(value.astype('<f4',copy=False).tobytes(order='C')).hexdigest()


def hold(row):
    path=Path(row['path']); stamp=physical(path)
    if sha(path)!=row['sha256'] or physical(path)!=stamp:
        raise ValueError('Original cascade artifact changed before ownership hold')
    return (path,stamp,row['sha256'])


def reprove(proof):
    path,stamp,digest=proof
    if physical(path)!=stamp or sha(path)!=digest or physical(path)!=stamp:
        raise ValueError('Original cascade artifact owner/content changed')


def require_budget(started,*,clock=time.monotonic):
    if clock()-started>=PROFILE['timeout_seconds']:
        raise TimeoutError('FULLCHAIN900 total measurement deadline exhausted')


def infer_kit(original,broad,*,session,drums_record,drums_proof):
    """Exact owned BSR drums -> existing full-band trained six-head adapter."""
    import numpy as np
    from adapter import separate_drum_kit
    reprove(drums_proof)
    drums=broad['drums']
    if (not isinstance(drums,np.ndarray) or drums.dtype!=np.dtype('float32')
            or drums.shape!=original.shape or not np.isfinite(drums).all()
            or pcm_sha(drums)!=drums_record['decoded_pcm_sha256']
            or str(drums_proof[0])!=drums_record['path'] or drums_proof[2]!=drums_record['sha256']):
        raise ValueError('MDX input differs from original saved BSR drums')
    result=separate_drum_kit(original,broad,session=session,sample_rate=44100)
    reprove(drums_proof)
    if result['metadata']['input_drum_pcm_sha256']!=drums_record['decoded_pcm_sha256']:
        raise ValueError('Actually consumed MDX drums PCM differs from original BSR output')
    return result


def use_session(original,broad,*,session,drums_record,drums_proof,started,clock=time.monotonic):
    """Same total clock; close even when load, deadline or inference refuses."""
    try:
        require_budget(started,clock=clock)
        session.load()
        require_budget(started,clock=clock)
        return infer_kit(original,broad,session=session,drums_record=drums_record,drums_proof=drums_proof)
    finally:
        session.close()


def score_cascade(refs,drums_gold,support,broad,heads,*,measure):
    metrics=score_broad(refs,drums_gold,support,broad,measure=measure)
    for name in ('kick','snare'):
        metrics['cascade_mdx_'+name]=measure(refs[name],heads[name],support[name])
    return metrics


def measure(work):
    import gc
    import numpy as np
    import torch
    import yaml
    started=time.monotonic()
    C,T=helpers()
    pin=source_pin(); before=inventory()
    admitted=json.loads((work/'CASCADE-ASSET-ADMISSION.json').read_bytes())
    if admitted['source']!=before or admitted['source_pin_sha256']!=sha(HERE/'SOURCE.json'):
        raise ValueError('Original BSR source/admission changed')
    if set(admitted['assets'])!=set(pin['assets']):
        raise ValueError('Exact two original BSR assets required')
    for role,row in admitted['assets'].items():
        path=Path(row['path'])
        if physical(path)!=row['physical'] or sha(path)!=row['sha256'] or physical(path)!=row['physical']:
            raise ValueError('Original admitted BSR asset owner/content changed')
        if row['bytes']!=pin['assets'][role]['bytes'] or row['sha256']!=pin['assets'][role]['sha256']:
            raise ValueError('Original BSR asset length/digest differs')
    if admitted['assets']['checkpoint']['sha256']!=BSR_CHECKPOINT_SHA256:
        raise ValueError('BSR checkpoint differs from prior actual acquisition')
    mdx_before=C.upstream_inventory()
    if admitted['mdx_source']!=mdx_before:
        raise ValueError('Admitted MDX source changed before cascade')
    asset_proofs=[]
    for name,row in admitted['mdx_assets'].items():
        expected=pin['mdx_assets'][name]
        if row['bytes']!=expected['bytes'] or row['sha256']!=expected['sha256']:
            raise ValueError('Original MDX asset declaration differs')
        path=Path(row['path'])
        if physical(path)!=row['physical'] or sha(path)!=row['sha256'] or physical(path)!=row['physical']:
            raise ValueError('Original MDX asset owner/content changed')
        asset_proofs.append((path,row['physical'],row['sha256']))
    if set(admitted['mdx_assets'])!=set(C.ASSETS):
        raise ValueError('Exact two admitted MDX assets required')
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
    reference_files={name:{**frozen['references'][name],'decoded_pcm_sha256':pcm_sha(refs[name])}
                     for name in ('kick','snare','bass')}
    input_record={**frozen['original'],'decoded_pcm_sha256':pcm_sha(original),
                  'input_mix_energy':float(np.sum(original.astype(np.float64)**2))}
    drums_record['decoded_pcm_sha256']=pcm_sha(drums_gold)
    C.record(work/'CASCADE-INPUT-FREEZE.json',{'schema':'same-recorded-references-before-total-cascade-inference-v1','profile':PROFILE,
          'input':input_record,'references':reference_files,'combined_drums_gold':drums_record,
          'teacher_reference_freeze_sha256':sha(frozen_path),'constructor_source_sha256':constructor,
          'prior_reference_freeze_sha256':T.PRIOR_REFERENCE_FREEZE_SHA256,
          'prior_container_PCM_equality':'UNVERIFIED; exact prior raw/native/protocol/constructor, fresh saved-file/PCM hashes only',
          'original_recipe':original_doc,'cpu_recipe':doc,
          'cpu_changes':{'device':'cpu','dtype':'float32','use_amp':False,'batch_size':1,
                         'flash_attn':'Original True retained; author Torch SDPA CPU path, not CUDA kernel'},
          'normalization_EQ_rescaling_fitted_gain_delay_permutation':False})
    input_freeze_sha=sha(work/'CASCADE-INPUT-FREEZE.json')
    held=[]
    for row in [input_record,drums_record,*reference_files.values(),
                {'path':str(frozen_path),'sha256':sha(frozen_path)},
                {'path':str(work/'CASCADE-INPUT-FREEZE.json'),'sha256':input_freeze_sha}]:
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
    require_budget(started)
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
    saved={}; broad_proofs={}; destination=work/'bsr-raw-output'; destination.mkdir()
    for name,audio in outputs.items():
        actual,saved[name]=T._save_float(destination/(name+'.wav'),audio)
        saved[name]['decoded_pcm_sha256']=pcm_sha(actual)
        broad_proofs[name]=hold(saved[name])
        saved[name]['physical']=broad_proofs[name][1]
    C.record(work/'CASCADE-BSR-STAGE.json',{'schema':'original-bsr-stage-before-mdx-v1',
          'profile':PROFILE,'source':before,'asset_admission':admitted,
          'outputs':saved,'input_freeze_sha256':input_freeze_sha,
          'logical_calls_completed':{'bs_roformer':1,'drumsep':0,'hdemucs':0},
          'total_elapsed_seconds_before_mdx':time.monotonic()-started})
    stage_path=work/'CASCADE-BSR-STAGE.json'; held.append(hold({'path':str(stage_path),'sha256':sha(stage_path)}))
    for proof in [*held,*broad_proofs.values(),*asset_proofs]: reprove(proof)
    if inventory()!=before or C.upstream_inventory()!=mdx_before:
        raise ValueError('Original separator implementation changed between models')
    require_budget(started)  # No restarted clock or second inference allowance.
    from mdxnet_infer import MDX23CInference,MDXNetSession
    engine=MDX23CInference(config_path=admitted['mdx_assets'][C.CONFIG]['path'],
                           device='cpu',model_name='drumsep-6stem')
    checkpoint=torch.load(admitted['mdx_assets'][C.CKPT]['path'],map_location='cpu',weights_only=True,mmap=True)
    if isinstance(checkpoint,dict) and 'state_dict' in checkpoint: checkpoint=checkpoint['state_dict']
    elif isinstance(checkpoint,dict) and 'model_state_dict' in checkpoint: checkpoint=checkpoint['model_state_dict']
    if not isinstance(checkpoint,dict) or not checkpoint or not all(isinstance(k,str) and isinstance(v,torch.Tensor) for k,v in checkpoint.items()):
        raise ValueError('Unsupported safe tensor-only MDX checkpoint; no pickle fallback')
    engine.model.load_state_dict(checkpoint,strict=True)
    del checkpoint; gc.collect()
    session=MDXNetSession(model=engine,model_name='drumsep-6stem',device='cpu',progress=False)
    kit=use_session(original,outputs,session=session,drums_record=saved['drums'],
                    drums_proof=broad_proofs['drums'],started=started)
    del session,engine; gc.collect()
    require_budget(started)
    metrics=score_cascade(refs,drums_gold,support,outputs,kit['drum_heads'],measure=T.measure_named)
    reconstructed=np.zeros(original.shape,dtype=np.float64)
    for value in [*kit['groups'].values(),*kit['residuals'].values()]:
        reconstructed+=value.astype(np.float64)
    reconstruction_error=float(np.max(np.abs(reconstructed-original.astype(np.float64))))
    if not np.isfinite(reconstructed).all() or reconstruction_error>1e-6:
        raise ValueError('Five groups plus explicit residuals fail additive reconstruction')
    result_root=work/'cascade-raw-output'; result_root.mkdir()
    final_saved={}; output_proofs=[]
    for name,value in {**{'head-'+n:a for n,a in kit['drum_heads'].items()},
                       **{'group-'+n:a for n,a in kit['groups'].items()},
                       **{'residual-'+n:a for n,a in kit['residuals'].items()}}.items():
        actual,final_saved[name]=T._save_float(result_root/(name+'.wav'),value)
        final_saved[name]['decoded_pcm_sha256']=pcm_sha(actual)
        proof=hold(final_saved[name]); final_saved[name]['physical']=proof[1]; output_proofs.append(proof)
    for proof in [*broad_proofs.values(),*asset_proofs,*output_proofs]: reprove(proof)
    if C.upstream_inventory()!=mdx_before:
        raise ValueError('Original MDX source changed during inference')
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
    require_budget(started)
    result_path=work/'BSR-CASCADE-RESULT.json'
    C.record(result_path,{'schema':'recorded-bsr-mdx-total-cascade-v1',
          'status':'measured','profile':PROFILE,'elapsed_seconds':time.monotonic()-started,
          'model_inference_calls':{'bs_roformer':1,'hdemucs':0,'drumsep':1},
          'quality_acceptance_claimed':False,'metrics':metrics,'input_mix_energy':input_record['input_mix_energy'],
          'input':input_record,'references':reference_files,'combined_drums_gold':drums_record,
          'input_freeze_sha256':input_freeze_sha,'asset_admission':admitted,
          'source':{'bs_roformer':before,'drumsep':mdx_before},'broad_output_files':saved,
          'mdx_input':{'origin':'bs_roformer','original_saved_drums':saved['drums'],
                       'original_bsr_stage_sha256':held[-1][2],'native_origin_frame':0,
                       'rate':44100,'channels':2,'frames':T.FRAMES,'no_trim_gain_shift':True},
          'adapter':kit['metadata'],'output_files':final_saved,
          'groups_plus_explicit_residuals_max_error':reconstruction_error,
          'normalization_EQ_fitted_gain_latency_permutation':False,
          'not_measured':['Natural-song or cross-genre isolation','Professional listening acceptance'],
          'limitations':['FULLCHAIN900 is a new total profile, not inherited 600-second cascade qualification.',
                         'One controlled acoustic reference mixture; source noise remains in gold recordings.',
                         'All model heads/groups/residuals are raw; no listening delivery or gain export in this profile.',
                         'Both upstream implementations sanitize nonfinite intermediates/outputs.',
                         'Residuals may contain any instrument; never clean or named-source evidence.',
                         'Kick tail windows overlap subsequent attacks; not isolated-decay judgments.',
                         'Prior whole-WAV/decoded PCM equality unavailable; current raw/native/constructor bound.',
                         'Checkpoint commercial terms undocumented; research only.']})
    result_proof=hold({'path':str(result_path),'sha256':sha(result_path)})
    try:
        require_budget(started)
        for proof in [*held,*broad_proofs.values(),*asset_proofs,*output_proofs,result_proof]: reprove(proof)
    except BaseException:
        # Remove only this retained completed result, never a replacement owner.
        if physical(result_path)==result_proof[1]: result_path.unlink()
        raise



if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=['assets','measure'],required=True)
    parser.add_argument('--work-root',type=Path,required=True)
    args=parser.parse_args()
    if args.mode=='assets': assets(args.work_root)
    else: measure(args.work_root)
