"""Raw variable-frame BSR->MDX inference. No gold references or acceptance labels."""
import copy
import gc
import hashlib
import importlib
import inspect
import json
import math
from pathlib import Path
import sys
import time

REPO=Path(__file__).resolve().parents[2]
FROZEN_PARENT='2bf5b4010e0c9f86c16f8cc383f6167eb7170c80'
HELPER_FILES={
 'development/kit-stem-separation-candidate/runner.py':'df266ba6d1951d29d438239949578f45cc2aa74ed32618fdc13195d82e24b284',
 'development/kit-stem-separation-candidate/teacher.py':'4304d9874a4240a9338d9d89f51522aa6e9c7b4887a4369bb92cfc6a0facc643',
 'development/kit-stem-separation-candidate/adapter.py':'a30d3554ecf8c101682285c31f2347f1ccf8b07ea736123bbb4ddff42197c1a4'}
FROZEN_FILES={
 'cascade_runner.py':'e0cd68697b1bcc85dc693f12ab60997cd757af6d5d5da259737e386a8698a233',
 'SOURCE.json':'6f4504133984c73ef0b7c419db91ac3f5ac8adad365cbcfd04136648dc73ec90'}


def frozen():
    """Import the exact published helper once, without copying its 23k body."""
    root=REPO/'development/bsr-cascade-candidate'
    for name,digest in FROZEN_FILES.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Published cascade helper/source pin differs')
    for name,digest in HELPER_FILES.items():
        if hashlib.sha256((REPO/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Published runner/teacher/adapter helper differs')
    if str(root) not in sys.path: sys.path.insert(0,str(root))
    module=importlib.import_module('cascade_runner')
    if Path(module.__file__).resolve()!=root/'cascade_runner.py':
        raise ValueError('Actually imported cascade helper origin differs')
    return module


def proof_row(proof):
    return {'path':str(proof[0]),'physical':list(proof[1]),'sha256':proof[2]}


def load_admission(work_root):
    """Hold the original setup JSON; callers retain this object before inputs run."""
    R=frozen(); path=Path(work_root)/'CASCADE-ASSET-ADMISSION.json'
    body=path.read_bytes(); proof=R.hold({'path':str(path),'sha256':hashlib.sha256(body).hexdigest()})
    record=json.loads(body)
    R.reprove(proof)
    return {'record':record,'proof':proof}


def check_budget(R,started):
    if type(started) not in (int,float) or not math.isfinite(started) or started>time.monotonic():
        raise ValueError('An original finite monotonic start is required; no future restart')
    R.require_budget(started,clock=time.monotonic)


def bind_input(R,original,input_record,input_proof):
    import numpy as np
    import soundfile as sf
    row=copy.deepcopy(input_record)
    if (not isinstance(original,np.ndarray) or original.dtype!=np.dtype('float32')
            or original.ndim!=2 or original.shape[1]!=2 or len(original)==0
            or not np.isfinite(original).all()):
        raise ValueError('Canonical input must be nonempty finite float32(frames,2)')
    if (type(row.get('frames')) is not int or row['frames']!=len(original)
            or type(row.get('channels')) is not int or row['channels']!=2
            or type(row.get('sample_rate_hz')) is not int or row['sample_rate_hz']!=44100
            or Path(row['path'])!=Path(input_proof[0]) or row['sha256']!=input_proof[2]
            or ('physical' in row and row['physical']!=list(input_proof[1]))):
        raise ValueError('Original input record/owner/native geometry association differs')
    R.reprove(input_proof)
    saved,rate=sf.read(row['path'],dtype='float32',always_2d=True)
    if (rate!=44100 or saved.shape!=original.shape or not np.array_equal(saved,original)
            or R.pcm_sha(saved)!=row['decoded_pcm_sha256']
            or R.pcm_sha(original)!=row['decoded_pcm_sha256']):
        raise ValueError('Actually saved canonical PCM differs from supplied original')
    R.reprove(input_proof)
    # Retain a private exact copy; caller-array mutation cannot change model input.
    return original.copy(),row


def admit_assets(R,admitted):
    """Validate original declared owners, not newly adopted model files."""
    import yaml
    C,_=R.helpers(); before=R.inventory(); pin=R.source_pin()
    proof=admitted['proof']; R.reprove(proof)
    record=copy.deepcopy(admitted['record'])
    if json.loads(Path(proof[0]).read_bytes())!=record:
        raise ValueError('Original admission JSON differs from supplied record')
    if record['source']!=before or record['source_pin_sha256']!=R.sha(R.HERE/'SOURCE.json'):
        raise ValueError('Original BSR admission/source association differs')
    if set(record['assets'])!=set(pin['assets']) or set(record['mdx_assets'])!=set(C.ASSETS):
        raise ValueError('Exact BSR and MDX asset membership required')
    proofs=[proof]
    for role,row in record['assets'].items():
        expected=pin['assets'][role]
        if row['bytes']!=expected['bytes'] or row['sha256']!=expected['sha256']:
            raise ValueError('Original BSR expected asset pins differ')
        item=(Path(row['path']),row['physical'],row['sha256'])
        R.reprove(item); proofs.append(item)
    if record['assets']['checkpoint']['sha256']!=R.BSR_CHECKPOINT_SHA256:
        raise ValueError('Original observed BSR checkpoint differs')
    for name,row in record['mdx_assets'].items():
        expected=pin['mdx_assets'][name]
        if row['bytes']!=expected['bytes'] or row['sha256']!=expected['sha256']:
            raise ValueError('Original MDX expected asset pins differ')
        item=(Path(row['path']),row['physical'],row['sha256'])
        R.reprove(item); proofs.append(item)
    mdx_before=C.upstream_inventory()
    if record['mdx_source']!=mdx_before:
        raise ValueError('Original MDX source association differs')
    config_path=Path(record['assets']['config']['path'])
    class TupleSafeLoader(yaml.SafeLoader): pass
    TupleSafeLoader.add_constructor('tag:yaml.org,2002:python/tuple',
        lambda loader,node:tuple(loader.construct_sequence(node,deep=True)))
    original_doc=yaml.load(config_path.read_bytes(),Loader=TupleSafeLoader)
    document=R.cpu_document(original_doc)
    code_names=[Path(__file__),Path(R.__file__),R.HERE/'SOURCE.json',*(REPO/n for n in HELPER_FILES)]
    for path in code_names: proofs.append(R.hold({'path':str(path),'sha256':R.sha(path)}))
    for item in proofs: R.reprove(item)
    return {'record':record,'document':document,'original_document':original_doc,
            'bsr_source':before,'mdx_source':mdx_before,'proofs':proofs}


def environment_unchanged(R,state):
    C,_=R.helpers()
    if R.inventory()!=state['bsr_source'] or C.upstream_inventory()!=state['mdx_source']:
        raise ValueError('Original separator source changed during inference')


def load_bsr(R,state):
    import torch
    from ml_collections import ConfigDict
    root=Path(state['bsr_source']['root'])
    for name,digest in HELPER_FILES.items():
        if hashlib.sha256((REPO/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Published runner/teacher/adapter helper differs')
    if str(root) not in sys.path: sys.path.insert(0,str(root))
    from models.bs_roformer import BSRoformer
    from utils.model_utils import demix
    if (Path(inspect.getfile(BSRoformer)).resolve()!=root/'models/bs_roformer/bs_roformer.py'
            or Path(inspect.getfile(demix)).resolve()!=root/'utils/model_utils.py'):
        raise ValueError('Actually imported author model/demix origin differs')
    torch.set_num_threads(2)
    doc=state['document']
    model=BSRoformer(**doc['model']).float().cpu().eval()
    try:
        values=torch.load(state['record']['assets']['checkpoint']['path'],map_location='cpu',weights_only=True,mmap=True)
        if isinstance(values,dict) and 'state_dict' in values: values=values['state_dict']
        elif isinstance(values,dict) and 'model_state_dict' in values: values=values['model_state_dict']
        if not isinstance(values,dict) or not values or not all(isinstance(k,str) and isinstance(v,torch.Tensor) for k,v in values.items()):
            raise ValueError('Unsupported safe tensor-only BSR checkpoint; no pickle fallback')
        model.load_state_dict(values,strict=True,assign=True)
        del values; gc.collect()
        model.float().cpu().eval()
        return model,demix,ConfigDict(doc),torch.device('cpu'),torch.inference_mode
    except BaseException:
        del model; gc.collect()
        raise


def broad_forward(R,original,state):
    model,demix,document,device,inference_mode=load_bsr(R,state)
    predicted=None
    try:
        with inference_mode():
            predicted=demix(document,model,original.T.copy(),device,'bs_roformer',pbar=False)
        return R.validate_predictions(predicted,frames=len(original))
    finally:
        del predicted,model
        gc.collect()  # Before ANY MDX construction. Actual guard still decides peak memory.


def load_mdx(R,state):
    import torch
    from mdxnet_infer import MDX23CInference,MDXNetSession
    C,_=R.helpers(); rows=state['record']['mdx_assets']
    engine=MDX23CInference(config_path=rows[C.CONFIG]['path'],device='cpu',model_name='drumsep-6stem')
    try:
        values=torch.load(rows[C.CKPT]['path'],map_location='cpu',weights_only=True,mmap=True)
        if isinstance(values,dict) and 'state_dict' in values: values=values['state_dict']
        elif isinstance(values,dict) and 'model_state_dict' in values: values=values['model_state_dict']
        if not isinstance(values,dict) or not values or not all(isinstance(k,str) and isinstance(v,torch.Tensor) for k,v in values.items()):
            raise ValueError('Unsupported safe tensor-only MDX checkpoint; no pickle fallback')
        engine.model.load_state_dict(values,strict=True)
        del values; gc.collect()
        return engine,MDXNetSession(model=engine,model_name='drumsep-6stem',device='cpu',progress=False)
    except BaseException:
        del engine; gc.collect()
        raise


def kit_forward(R,original,broad,state,drums_record,drums_proof,started):
    check_budget(R,started)
    engine,session=load_mdx(R,state)
    try:
        return R.use_session(original,broad,session=session,drums_record=drums_record,
                             drums_proof=drums_proof,started=started,clock=time.monotonic)
    finally:
        del session,engine
        gc.collect()


def run_inference(original,*,input_record,input_proof,admitted,work_root,started):
    """Return raw arrays/provenance/retained proofs; accepts NO gold or quality flag."""
    import numpy as np
    R=frozen(); C,T=R.helpers()
    check_budget(R,started)
    original,row=bind_input(R,original,input_record,input_proof)
    state=admit_assets(R,admitted)
    root=Path(work_root)/'raw-inference'
    root.mkdir(parents=True,exist_ok=False)  # New exclusive case output; never replace a prior run.
    proofs=[input_proof,*state['proofs']]
    for proof in proofs: R.reprove(proof)
    check_budget(R,started)
    broad=broad_forward(R,original,state)
    records={}; broad_proofs={}
    for name,value in broad.items():
        actual,record=T._save_float(root/('broad-'+name+'.wav'),value)
        record['decoded_pcm_sha256']=R.pcm_sha(actual)
        proof=R.hold(record); record['physical']=list(proof[1])
        records['broad-'+name]=record; broad_proofs[name]=proof; proofs.append(proof)
    for proof in proofs: R.reprove(proof)
    environment_unchanged(R,state)
    check_budget(R,started)
    kit=kit_forward(R,original,broad,state,records['broad-drums'],broad_proofs['drums'],started)
    reconstructed=np.zeros(original.shape,dtype=np.float64)
    for value in [*kit['groups'].values(),*kit['residuals'].values()]: reconstructed+=value.astype(np.float64)
    reconstruction_error=float(np.max(np.abs(reconstructed-original.astype(np.float64))))
    if not np.isfinite(reconstructed).all() or reconstruction_error>1e-6:
        raise ValueError('Five groups plus explicit residuals fail additive reconstruction')
    for name,value in {**{'head-'+n:a for n,a in kit['drum_heads'].items()},
                       **{'group-'+n:a for n,a in kit['groups'].items()},
                       **{'residual-'+n:a for n,a in kit['residuals'].items()}}.items():
        actual,record=T._save_float(root/(name+'.wav'),value)
        record['decoded_pcm_sha256']=R.pcm_sha(actual)
        proof=R.hold(record); record['physical']=list(proof[1]); records[name]=record; proofs.append(proof)
    environment_unchanged(R,state)
    for proof in proofs: R.reprove(proof)
    check_budget(R,started)
    provenance={'schema':'variable-frame-owned-bsr-mdx-raw-inference-v1','status':'separated_raw',
        'profile':copy.deepcopy(R.PROFILE),'elapsed_seconds':time.monotonic()-started,
        'input':row,'original_input_proof':proof_row(input_proof),
        'geometry':{'sample_rate_hz':44100,'channels':2,'frames':len(original),'canonical_origin_frame':0},
        'encoded_native_clock_mapping':'NOT_ESTABLISHED by this canonical PCM function',
        'model_inference_calls':{'bs_roformer':1,'drumsep':1,'hdemucs':0},
        'source':{'bs_roformer':state['bsr_source'],'drumsep':state['mdx_source']},
        'admission':state['record'],'original_recipe':state['original_document'],'cpu_recipe':state['document'],
        'mdx_input':{'origin':'bs_roformer','original_saved_drums':records['broad-drums'],
                     'consumed_pcm_sha256':kit['metadata']['input_drum_pcm_sha256']},
        'adapter':kit['metadata'],'output_records':records,
        'groups_plus_explicit_residuals_max_error':reconstruction_error,
        'retained_original_proofs':[proof_row(p) for p in proofs],
        'normalization_EQ_fitted_gain_delay_permutation':False,'quality_acceptance_claimed':False,
        'limits':['Raw outputs/residuals are not proven clean instruments.',
                  'Caller owns original source acquisition/encoded decode association and any gold scoring.',
                  'No training, gold references, transcript, pass flag or gate bypass is accepted.',
                  'FULLCHAIN900 must wrap the entire call once; CPU resource/quality outcomes require actual guard.',
                  'Upstream nonfinite sanitization and unknown checkpoint commercial terms remain.']}
    path=root/'INFERENCE.json'; C.record(path,provenance)
    result_proof=R.hold({'path':str(path),'sha256':R.sha(path)})
    try:
        for proof in [*proofs,result_proof]: R.reprove(proof)
        environment_unchanged(R,state)
        check_budget(R,started)
    except BaseException:
        if R.physical(path)==result_proof[1]: path.unlink()
        raise
    return {'broad':broad,'kit':kit,'provenance':provenance,'provenance_path':path,
            'output_records':records,'original_proofs':tuple([*proofs,result_proof])}
