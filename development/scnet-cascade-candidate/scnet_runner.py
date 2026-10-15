"""One controlled SCNet->MDX FULLCHAIN900 trial; no natural quality claim."""
import argparse
import copy
import gc
import hashlib
import importlib
import inspect
import json
from pathlib import Path
import subprocess
import sys
import time

REPO=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
UPSTREAM='5a3e16d1f7e6ac489bddbeb25069595527e170ce'
STEMS=('drums','bass','other','vocals')
REUSABLE_SHA='153fb8d153233dbf0aa4aa0a7cffa1cf280cec2955c97a2113a830823f8c8a0c'


def helpers():
    root=REPO/'development/bsr-reusable-candidate'
    if hashlib.sha256((root/'reusable_inference.py').read_bytes()).hexdigest()!=REUSABLE_SHA:
        raise ValueError('Original reusable helper differs')
    if str(root) not in sys.path:sys.path.insert(0,str(root))
    E=importlib.import_module('reusable_inference')
    if Path(E.__file__).resolve()!=root/'reusable_inference.py':
        raise ValueError('Actually imported reusable helper origin differs')
    R=E.frozen();C,T=R.helpers()
    return E,R,C,T


def source_pin():
    return json.loads((HERE/'SOURCE.json').read_bytes())


def inventory():
    root=REPO/'.runtime/scnet-upstream'
    def git(*args):return subprocess.check_output(['git','-C',str(root),*args],stderr=subprocess.PIPE)
    if git('rev-parse','HEAD').decode().strip()!=UPSTREAM or git('status','--porcelain','--untracked-files=all').strip():
        raise ValueError('Pinned SCNet source tree differs or is dirty')
    names=git('ls-files','--','models/scnet','utils/model_utils.py','LICENSE').decode().splitlines()
    rows={}
    for name in names:
        body=(root/name).read_bytes()
        if body!=git('show',UPSTREAM+':'+name):raise ValueError('Original SCNet source Git bytes differ')
        rows[name]={'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
    if not {'models/scnet/__init__.py','models/scnet/scnet.py','models/scnet/separation.py','utils/model_utils.py','LICENSE'}<=set(rows):
        raise ValueError('Complete required SCNet implementation missing')
    return {'revision':UPSTREAM,'root':str(root),'active_source':rows}


def assets(work):
    E,R,C,T=helpers();pin=source_pin();before=inventory();mdx_before=C.upstream_inventory()
    rows={};mdx={}
    for name,asset in pin['assets'].items():
        rows[name]=R.download(asset,work/'scnet-assets'/asset['filename'])
        rows[name]['publisher_digest_available']=True
        rows[name]['expected_digest_origin']='Official GitHub release API SHA256, not a newly invented publisher hash'
    for name,(size,digest) in C.ASSETS.items():
        expected=pin['mdx_assets'][name]
        if expected['bytes']!=size or expected['sha256']!=digest:raise ValueError('Original MDX asset pins differ')
        path=work/'assets'/name;C.acquire(expected['url'],path,size,digest)
        mdx[name]={'path':str(path),'bytes':size,'sha256':digest,'physical':R.physical(path)}
    if inventory()!=before or C.upstream_inventory()!=mdx_before:raise ValueError('Original separator source changed during acquisition')
    C.record(work/'SCNET-ASSET-ADMISSION.json',{'schema':'scnet-mdx-original-assets-before-load-v1',
        'source':before,'assets':rows,'mdx_source':mdx_before,'mdx_assets':mdx,
        'source_pin_sha256':R.sha(HERE/'SOURCE.json'),'model_inference_performed':False,
        'commercial_weight_rights_established':False})


def cpu_document(doc):
    if (doc['audio']['sample_rate']!=44100 or doc['audio']['num_channels']!=2
            or doc['audio']['chunk_size']!=485100 or doc['model']['sources']!=list(STEMS)
            or doc['model']['audio_channels']!=2 or doc['model']['normalized'] is not True
            or doc['training']['instruments']!=list(STEMS) or doc['training']['target_instrument'] is not None
            or doc['training']['normalize'] is not False or doc['inference']['normalize'] is not False
            or doc['inference']['num_overlap']!=4):
        raise ValueError('Paired four-stem SCNet recipe differs')
    result=copy.deepcopy(doc)
    result['inference']['batch_size']=1
    result['training']['use_amp']=False
    return result


def admit(work):
    import yaml
    E,R,C,T=helpers();pin=source_pin();before=inventory();mdx_before=C.upstream_inventory()
    path=work/'SCNET-ASSET-ADMISSION.json';body=path.read_bytes()
    admission_proof=R.hold({'path':str(path),'sha256':hashlib.sha256(body).hexdigest()})
    row=json.loads(body)
    if row['source']!=before or row['mdx_source']!=mdx_before or row['source_pin_sha256']!=R.sha(HERE/'SOURCE.json'):
        raise ValueError('Original SCNet/MDX admission association differs')
    if set(row['assets'])!=set(pin['assets']) or set(row['mdx_assets'])!=set(C.ASSETS):
        raise ValueError('Exact SCNet/MDX asset membership required')
    proofs=[admission_proof]
    for key,expected_rows in (('assets',pin['assets']),('mdx_assets',pin['mdx_assets'])):
        for name,item in row[key].items():
            if item['bytes']!=expected_rows[name]['bytes'] or item['sha256']!=expected_rows[name]['sha256']:
                raise ValueError('Original expected separator asset differs')
            proof=(Path(item['path']),item['physical'],item['sha256']);R.reprove(proof);proofs.append(proof)
    class TupleSafeLoader(yaml.SafeLoader):pass
    TupleSafeLoader.add_constructor('tag:yaml.org,2002:python/tuple',lambda loader,node:tuple(loader.construct_sequence(node,deep=True)))
    original_doc=yaml.load(Path(row['assets']['config']['path']).read_bytes(),Loader=TupleSafeLoader)
    document=cpu_document(original_doc)
    for path in (Path(__file__),HERE/'SOURCE.json',Path(E.__file__),Path(R.__file__),R.HERE/'SOURCE.json',
                 Path(C.__file__),Path(T.__file__),REPO/'development/kit-stem-separation-candidate/adapter.py'):
        proofs.append(R.hold({'path':str(path),'sha256':R.sha(path)}))
    for proof in proofs:R.reprove(proof)
    return {'record':row,'document':document,'original_document':original_doc,
            'source':before,'mdx_source':mdx_before,'proofs':proofs}


def load_scnet(state):
    import torch
    from ml_collections import ConfigDict
    root=Path(state['source']['root'])
    if str(root) not in sys.path:sys.path.insert(0,str(root))
    from models.scnet import SCNet
    from utils.model_utils import demix
    if (Path(inspect.getfile(SCNet)).resolve()!=root/'models/scnet/scnet.py'
            or Path(inspect.getfile(demix)).resolve()!=root/'utils/model_utils.py'):
        raise ValueError('Actually imported SCNet/demix source origin differs')
    torch.set_num_threads(2)
    model=SCNet(**state['document']['model']).float().cpu().eval()
    try:
        values=torch.load(state['record']['assets']['checkpoint']['path'],map_location='cpu',weights_only=True,mmap=True)
        if isinstance(values,dict) and 'state_dict' in values:values=values['state_dict']
        elif isinstance(values,dict) and 'model_state_dict' in values:values=values['model_state_dict']
        if not isinstance(values,dict) or not values or not all(isinstance(k,str) and isinstance(v,torch.Tensor) for k,v in values.items()):
            raise ValueError('Unsupported safe tensor-only SCNet state; no pickle fallback')
        model.load_state_dict(values,strict=True,assign=True)
        del values;gc.collect();model.float().cpu().eval()
        return model,demix,ConfigDict(state['document']),torch.device('cpu'),torch.inference_mode
    except BaseException:
        del model;gc.collect();raise


def scnet_forward(original,state):
    E,R,C,T=helpers()
    model,demix,doc,device,inference_mode=load_scnet(state);predicted=None
    try:
        with inference_mode():predicted=demix(doc,model,original.T.copy(),device,'scnet',pbar=False)
        try:return R.validate_predictions(predicted,frames=len(original))
        except ValueError:raise ValueError('Exact four finite native-frame SCNet outputs required') from None
    finally:
        del predicted,model;gc.collect()


def mdx_forward(original,broad,state,drums_record,drums_proof,started):
    E,R,C,T=helpers()
    E.check_budget(R,started)
    engine,session=E.load_mdx(R,{'record':state['record']})
    try:
        # Frozen handoff code verifies original file owner and consumed PCM;
        # its success metadata is model-neutral. This wrapper identifies SCNet.
        return R.use_session(original,broad,session=session,drums_record=drums_record,
                             drums_proof=drums_proof,started=started,clock=time.monotonic)
    finally:
        del session,engine;gc.collect()


def score(refs,drums_gold,support,broad,heads,*,measure):
    import numpy as np
    empty=np.zeros_like(refs['kick'])
    metrics={
      'scnet_drums':measure(drums_gold,broad['drums'],sorted(support['kick']+support['snare'])),
      'scnet_bass':measure(refs['bass'],broad['bass'],support['bass']),
      'scnet_drums_as_kick_proxy':measure(refs['kick'],broad['drums'],support['kick']),
      'cascade_mdx_kick':measure(refs['kick'],heads['kick'],support['kick']),
      'cascade_mdx_snare':measure(refs['snare'],heads['snare'],support['snare']),
      'empty_target_vocals':measure(empty,broad['vocals'],[]),
      'empty_target_other':measure(empty,broad['other'],[])}
    metrics['scnet_drums_as_kick_proxy']['estimate_is_isolated_kick']=False
    return metrics


def measure(work):
    import numpy as np
    started=time.monotonic();E,R,C,T=helpers();state=admit(work)
    E.check_budget(R,started)
    if hashlib.sha256(inspect.getsource(T.build_fixture).encode()).hexdigest()!=T.PRIOR_BUILD_FIXTURE_SOURCE_SHA256:
        raise ValueError('Original teacher constructor differs')
    original,refs,support=T.build_fixture(work)
    frozen_path=work/'TEACHER-REFERENCE-FREEZE.json';frozen=json.loads(frozen_path.read_bytes())
    pins={'raw_sources':{r['role']:{'raw_sha256':r['raw_sha256'],'native':r['native']} for r in frozen['raw_source_rows']}}
    T._check_direct_reference_identity(pins,frozen['protocol'])
    if len(frozen['raw_source_rows'])!=4:raise ValueError('Original teacher source membership differs')
    drums_gold,gold_record=T._save_float(work/'true-kick-plus-snare.wav',T._direct_input(refs))
    ref_records={name:{**frozen['references'][name],'decoded_pcm_sha256':R.pcm_sha(refs[name])} for name in ('kick','snare','bass')}
    original_record={**frozen['original'],'decoded_pcm_sha256':R.pcm_sha(original)}
    gold_record['decoded_pcm_sha256']=R.pcm_sha(drums_gold)
    proofs=[*state['proofs']]
    for row in [original_record,gold_record,*ref_records.values(),{'path':str(frozen_path),'sha256':R.sha(frozen_path)}]:proofs.append(R.hold(row))
    for raw in frozen['raw_source_rows']:T._verify_raw(raw)
    C.record(work/'SCNET-INPUT-FREEZE.json',{'schema':'same-recorded-teacher-before-scnet-v1','profile':R.PROFILE,
       'original':original_record,'references':ref_records,'combined_drums_gold':gold_record,
       'input_mix_energy':frozen['input_mix_energy'],'teacher_freeze_sha256':R.sha(frozen_path),
       'prior_raw_native_protocol_constructor_match':True,'prior_whole_WAV_PCM_equality':'UNVERIFIED',
       'original_recipe':state['original_document'],'cpu_recipe':state['document'],
       'source':state['source'],'model_origin':'SCNet not BSR or HDEMUCS','quality_acceptance_claimed':False})
    input_freeze=work/'SCNET-INPUT-FREEZE.json';proofs.append(R.hold({'path':str(input_freeze),'sha256':R.sha(input_freeze)}))
    E.check_budget(R,started)
    broad=scnet_forward(original,state)
    broad_records={};broad_proofs={};out=work/'scnet-raw-output';out.mkdir()
    for name,value in broad.items():
        actual,row=T._save_float(out/(name+'.wav'),value);row['decoded_pcm_sha256']=R.pcm_sha(actual)
        proof=R.hold(row);row['physical']=list(proof[1]);broad_records[name]=row;broad_proofs[name]=proof;proofs.append(proof)
    C.record(work/'SCNET-BROAD-STAGE.json',{'schema':'scnet-stage-before-mdx-v1','source':state['source'],
       'outputs':broad_records,'profile':R.PROFILE,'model_inference_calls':{'scnet':1,'drumsep':0,'bs_roformer':0,'hdemucs':0},
       'quality_acceptance_claimed':False})
    stage=work/'SCNET-BROAD-STAGE.json';stage_proof=R.hold({'path':str(stage),'sha256':R.sha(stage)});proofs.append(stage_proof)
    for proof in proofs:R.reprove(proof)
    if inventory()!=state['source'] or C.upstream_inventory()!=state['mdx_source']:raise ValueError('Original separator source changed between models')
    E.check_budget(R,started)
    kit=mdx_forward(original,broad,state,broad_records['drums'],broad_proofs['drums'],started)
    metrics=score(refs,drums_gold,support,broad,kit['drum_heads'],measure=T.measure_named)
    reconstructed=np.zeros(original.shape,dtype=np.float64)
    for value in [*kit['groups'].values(),*kit['residuals'].values()]:reconstructed+=value.astype(np.float64)
    error=float(np.max(np.abs(reconstructed-original.astype(np.float64))))
    if not np.isfinite(reconstructed).all() or error>1e-6:raise ValueError('Raw groups plus explicit residuals fail reconstruction')
    outputs={};dest=work/'scnet-cascade-raw';dest.mkdir()
    for name,value in {**{'head-'+n:a for n,a in kit['drum_heads'].items()},**{'group-'+n:a for n,a in kit['groups'].items()},**{'residual-'+n:a for n,a in kit['residuals'].items()}}.items():
        actual,row=T._save_float(dest/(name+'.wav'),value);row['decoded_pcm_sha256']=R.pcm_sha(actual)
        proof=R.hold(row);row['physical']=list(proof[1]);outputs[name]=row;proofs.append(proof)
    for raw in frozen['raw_source_rows']:T._verify_raw(raw)
    for proof in proofs:R.reprove(proof)
    if inventory()!=state['source'] or C.upstream_inventory()!=state['mdx_source']:raise ValueError('Original separator source changed during inference')
    E.check_budget(R,started)
    result=work/'SCNET-CASCADE-RESULT.json'
    C.record(result,{'schema':'recorded-scnet-mdx-total-cascade-v1','status':'measured','profile':R.PROFILE,
       'elapsed_seconds':time.monotonic()-started,'model_inference_calls':{'scnet':1,'drumsep':1,'bs_roformer':0,'hdemucs':0},
       'quality_acceptance_claimed':False,'metrics':metrics,'criteria':source_pin()['engineering_criteria'],
       'input_mix_energy':frozen['input_mix_energy'],'input':original_record,'references':ref_records,
       'combined_drums_gold':gold_record,'input_freeze_sha256':R.sha(input_freeze),
       'source':{'scnet':state['source'],'drumsep':state['mdx_source']},'asset_admission':state['record'],
       'original_recipe':state['original_document'],'cpu_recipe':state['document'],'broad_output_files':broad_records,
       'mdx_input':{'origin':'scnet','original_saved_drums':broad_records['drums'],'consumed_pcm_sha256':kit['metadata']['input_drum_pcm_sha256'],
                    'original_stage_sha256':stage_proof[2],'canonical_origin_frame':0,'sample_rate_hz':44100,'frames':len(original),'channels':2},
       'adapter':kit['metadata'],'output_files':outputs,'groups_plus_explicit_residuals_max_error':error,
       'normalization_EQ_fitted_gain_delay_permutation':False,
       'limits':['FULLCHAIN900 total profile, not600second cascade qualification.','One recorded acoustic teacher, no natural/professional or universal quality claim.',
                 'No BSR or HDEMUCS model call/receipt; imported neutral library helpers do not run them.',
                 'No listening exports; raw FLOAT peaks can exceed full scale.','Residuals can contain any instrument; not clean named targets.',
                 'Author demix sanitizes nonfinite outputs; finite saves do not prove unsanitized network values.',
                 'Kick tail diagnostic windows overlap next attacks; no isolated decay claim.',
                 'Checkpoint commercial terms unknown; codeMIT is not a weights license.']})
    result_proof=R.hold({'path':str(result),'sha256':R.sha(result)})
    try:
        for proof in [*proofs,result_proof]:R.reprove(proof)
        E.check_budget(R,started)
    except BaseException:
        if R.physical(result)==result_proof[1]:result.unlink()
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--mode',choices=('assets','measure'),required=True)
    parser.add_argument('--work-root',type=Path,required=True);args=parser.parse_args()
    if args.mode=='assets':assets(args.work_root)
    else:measure(args.work_root)
