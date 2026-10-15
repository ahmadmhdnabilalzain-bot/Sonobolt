"""Experimental fixed joint-rhythm MDX reallocation; no broad-model replay or mastering."""
import argparse
import gc
import hashlib
import importlib.util
import inspect
import json
import math
import re
from pathlib import Path, PurePosixPath
import stat
import struct
import time
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
GROUPS=('vocals','melodic','bass','kick','nonkick_percussion')
SW=('bass','drums','other','vocals','guitar','piano')
FIVE=('kick','snare','toms','hh','cymbals')
FRAMES=1323000

def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def pin():return json.loads((HERE/'SOURCE.json').read_bytes())

def budget(started):
    now=time.monotonic()
    if type(started) not in (int,float) or not math.isfinite(started) or started>now:raise ValueError('Original finite monotonic clock required')
    if now-started>=600:raise TimeoutError('Original downstream600 clock exhausted')

def local(root,relative):
    if type(relative) is not str:raise ValueError('Explicit relative string required')
    p=PurePosixPath(relative)
    if (type(relative) is not str or not relative or p.is_absolute() or '\\' in relative
            or ':' in relative or any(x in ('','.', '..') for x in relative.split('/'))):raise ValueError('Explicit safe relative artifact path required')
    path=root.joinpath(*p.parts)
    if path.resolve(strict=True)!=path or not path.is_file() or path.stat().st_nlink!=1:raise ValueError('Regular owned local artifact file required')
    return path

def exact(name,relative):
    path=ROOT/relative;spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    if Path(module.__file__).resolve()!=path.resolve(strict=True):raise ValueError('Imported helper origin differs')
    return module

def dependencies():
    source=pin()
    for name,row in {**source['helpers'],**source['transplants']['files']}.items():
        p=ROOT/name
        if p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:raise ValueError('Pinned source dependency differs')
    K=exact('_coherent_five_original_comparison','development/coherent-bass-comparison/runner.py')
    _,_,F,R,T=K.helpers();C,_=R.helpers()
    M=exact('_coherent_five_original_mdx','development/five-head-reusable-candidate/provider.py')
    return K,F,R,T,C,M

def source_open(case):
    source=pin()
    if (source['dispatchable'] is not True or case not in source['cases']
            or not source['actual_raw13'].get(case) or not source['actual_raw13_review']):raise ValueError('Actual original raw13 archive and independent review not bound')
    row=source['actual_raw13'][case]
    if (set(row)!={'id','name','bytes','sha256','head','run_id','run_attempt'} or row['head']!=source['raw_parent']
            or row['run_id']!=source['raw_run_id'] or row['run_attempt']!=1
            or type(row['id']) is not int or row['id']<=0 or type(row['bytes']) is not int or row['bytes']<=0
            or not re.fullmatch('[0-9a-f]{64}',row['sha256'])
            or row['name']!=f"coherent-bass-comparison-raw13-{case}-{source['raw_run_id']}-1"):raise ValueError('Exact official raw artifact identity required')
    return source

def header(path):
    size=path.stat().st_size;fmt=None;data=None
    with path.open('rb') as f:
        head=f.read(12)
        if head[:4]!=b'RIFF' or head[8:]!=b'WAVE' or struct.unpack('<I',head[4:8])[0]+8!=size:raise ValueError('Exact RIFF extent required')
        while f.tell()+8<=size:
            tag,n=struct.unpack('<4sI',f.read(8));start=f.tell()
            if start+n>size:raise ValueError('WAV chunk exceeds file')
            if tag==b'fmt ':
                if fmt is not None or n>128:raise ValueError('One bounded format chunk required')
                fmt=f.read(n)
            elif tag==b'data':
                if data is not None:raise ValueError('One PCM data chunk required')
                data=(start,n)
            f.seek(start+n+(n&1))
        if fmt is None or len(fmt)<16 or data is None:raise ValueError('Missing WAV format/data')
        if struct.unpack('<HHIIHH',fmt[:16])!=(3,2,44100,352800,8,32) or data[1]!=FRAMES*8:raise ValueError('Native FLOAT32 stereo first30 required')
        f.seek(data[0]);left=data[1];h=hashlib.sha256()
        while left:
            b=f.read(min(left,1024*1024))
            if not b:raise ValueError('Truncated PCM')
            h.update(b);left-=len(b)
    return {'format':'IEEE_FLOAT','channels':2,'sample_rate_hz':44100,'frames':FRAMES,'bits':32,'data_bytes':FRAMES*8,'data_sha256':h.hexdigest()}

def admit_raw(root,archive,case,F,K,started):
    source=source_open(case);root=Path(root);archive=Path(archive)
    if not root.is_absolute() or root.resolve(strict=True)!=root or not archive.is_absolute() or archive.resolve(strict=True)!=archive:raise ValueError('Absolute regular original/local extraction paths required')
    expected=source['actual_raw13'][case]
    if archive.stat().st_size!=expected['bytes'] or sha(archive)!=expected['sha256']:raise ValueError('Official original archive bytes differ')
    proofs=[F.hold(archive)];budget(started)
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or sum(i.file_size for i in z.infolist())>150*1024**2:raise ValueError('Duplicate or oversized raw artifact')
        for info in z.infolist():
            if info.is_dir() or stat.S_ISLNK(info.external_attr>>16):raise ValueError('Only regular allowlisted leaves required')
            path=local(root,info.filename)
            if path.stat().st_size!=info.file_size:raise ValueError('Extracted byte count differs')
            with z.open(info) as f:
                h=hashlib.file_digest(f,'sha256').hexdigest()
            if sha(path)!=h:raise ValueError('Extracted leaf differs from original ZIP')
            proofs.append(F.hold(path));budget(started)
    manifest=json.loads(local(root,'RAW13-RETURN-MANIFEST.json').read_bytes())
    if manifest['schema']!='fixed-public-CC0-comparison-raw13-return-v1' or manifest['head']!=source['raw_parent'] or manifest['case']!=case or manifest['audio_files']!=13 or manifest['unmodified_raw_FLOAT_files'] is not True:raise ValueError('Original raw13 head/case/schema differs')
    allowed=source['raw_roles'];rows=manifest['rows']
    if set(rows)!=set(allowed) or len(rows)!=13:raise ValueError('All13 fixed input/gold/FT/SW roles required')
    for role,row in rows.items():
        if row['path']!='raw/'+allowed[role]:raise ValueError('Role path substitution refused')
        path=local(root,row['path'])
        if path.stat().st_size!=row['bytes'] or sha(path)!=row['sha256'] or header(path)!={k:row[k] for k in ('format','channels','sample_rate_hz','frames','bits','data_bytes','data_sha256')}:raise ValueError('Raw WAV role/hash/native identity differs')
    metadata=manifest['metadata']
    for row in metadata:
        path=local(root,row['path'])
        if path.stat().st_size!=row['bytes'] or sha(path)!=row['sha256']:raise ValueError('Original metadata leaf differs')
    if set(names)!={'RAW13-RETURN-MANIFEST.json',*(r['path'] for r in rows.values()),*(r['path'] for r in metadata)}:raise ValueError('Unlisted artifact leaf refused')
    frozen=json.loads(local(root,'metadata/measurement/fixture/FIXTURE-FREEZE.json').read_bytes())
    acquired=json.loads(local(root,'metadata/acquisition/ACQUISITION.json').read_bytes())
    observation=K.fixture_observation({'freeze':frozen},acquired)
    if observation!=K.pin()['observed_case_pins'][case]:raise ValueError('Original first-observed fixture identity differs')
    result=json.loads(local(root,'metadata/measurement/COHERENT-BASS-COMPARISON-RESULT.json').read_bytes())
    joint=local(root,'metadata/measurement/predictions/BOTH-RAW-PREDICTIONS-SEALED.json')
    swseal=local(root,'metadata/measurement/predictions/sw-six-raw/SW-SIX-RAW-SEALED.json')
    sw=json.loads(swseal.read_bytes())
    if result['case']!=case or result['status']!='measured' or result['original_fixture_observation']!=observation or result['joint_raw_seal_sha256']!=sha(joint) or json.loads(joint.read_bytes())['sw6_raw_sha256']!=sha(swseal) or result['sw6']!=sw:raise ValueError('Original result/raw prediction seal differs')
    old={'constructed_input':frozen['original'],**{'GT_'+k:v for k,v in frozen['group_references'].items()},'raw_FT_bass':result['ft']['output'],**{'raw_SW_'+k:v for k,v in sw['output_records'].items()}}
    for role,record in old.items():
        if rows[role]['sha256']!=record['sha256'] or rows[role]['data_sha256']!=record['decoded_pcm_sha256']:raise ValueError('Returned bytes do not match original producer record')
    for proof in proofs:F.reprove(proof)
    return {'root':root,'manifest':manifest,'rows':rows,'freeze':frozen,'proofs':proofs,'archive':expected}

def load(row,root,F):
    import numpy as np
    import soundfile as sf
    path=local(root,row['path']);value,rate=sf.read(path,dtype='float32',always_2d=True)
    if rate!=44100 or value.shape!=(FRAMES,2) or value.dtype!=np.dtype('float32') or not np.isfinite(value).all() or F.pcm_sha(value)!=row['data_sha256']:raise ValueError('Saved finite native PCM differs')
    return value

def assets(work):
    started=time.monotonic();_,F,R,_,C,M=dependencies();source=pin();work=Path(work).resolve();work.mkdir(parents=True,exist_ok=False);before=C.upstream_inventory();rows={};proofs=[F.hold(Path(__file__)),F.hold(HERE/'SOURCE.json'),*(F.hold(ROOT/n) for n in {**source['helpers'],**source['transplants']['files']})]
    for role,item in source['five_assets'].items():
        budget(started)
        path=work/item['filename'];C.acquire(item['url'],path,item['bytes'],item['sha256']);rows[role]={'path':str(path),'bytes':path.stat().st_size,'sha256':sha(path)}
        proofs.append(F.hold(path))
    import yaml
    M.five_config(yaml.safe_load(Path(rows['config']['path']).read_bytes()))
    if before!=C.upstream_inventory():raise ValueError('Pinned installed MDX source changed')
    def check():
        if before!=C.upstream_inventory():raise ValueError('Pinned installed MDX source changed')
        budget(started)
    F.publish(work/'MDX-ONLY-ASSETS.json',{'status':'assets_admitted','schema':'coherent-MDX-only-assets-v1','source_sha256':sha(HERE/'SOURCE.json'),'provider_sha256':sha(Path(__file__)),'mdx_source':before,'assets':rows,'model_inference_performed':False},proofs,started,600,check)

def joint_input(broad):
    """Fixed input-only arithmetic, no references or adaptive gain."""
    import numpy as np
    if set(broad)!=set(SW):raise ValueError('Exactly six SW raw heads required')
    for value in broad.values():
        if not isinstance(value,np.ndarray) or value.dtype!=np.dtype('float32') or value.ndim!=2 or value.shape[1]!=2 or not len(value) or value.shape!=broad['drums'].shape or not np.isfinite(value).all():raise ValueError('Finite equal native FLOAT32 broad heads required')
    joint=(broad['bass'].astype('float64')+broad['drums'].astype('float64')).astype('float32')
    if not np.isfinite(joint).all():raise ValueError('Finite joint rhythm required')
    return joint


def raw_groups(broad,*,joint,session,M,F):
    """Input-only experiment: supplied owned joint plus six raw SW heads; no GT."""
    import numpy as np
    expected=joint_input(broad)
    if not isinstance(joint,np.ndarray) or joint.dtype!=np.dtype('float32') or joint.shape!=expected.shape or F.pcm_sha(joint)!=F.pcm_sha(expected):raise ValueError('Exact fixed joint PCM required')
    before={k:F.pcm_sha(v) for k,v in broad.items()};joint_hash=F.pcm_sha(joint)
    heads=M.infer_five(joint,session=session,R=F)
    sum_five=sum((heads[n].astype('float64') for n in FIVE))
    melodic=sum((broad[n].astype('float64') for n in ('other','guitar','piano'))).astype('float32')
    nonkick=sum((heads[n].astype('float64') for n in FIVE[1:])).astype('float32')
    bass=(joint.astype('float64')-sum_five).astype('float32')
    groups={'vocals':broad['vocals'].copy(),'bass':bass,'melodic':melodic,'kick':heads['kick'].copy(),'nonkick_percussion':nonkick}
    if before!={k:F.pcm_sha(v) for k,v in broad.items()} or joint_hash!=F.pcm_sha(joint) or any(not np.isfinite(v).all() for v in groups.values()):raise ValueError('Raw input mutation or nonfinite additive group')
    return groups,heads


def forward(broad,joint,asset_work,started,F,C,M):
    import torch
    import yaml
    from mdxnet_infer import MDX23CInference,MDXNetSession
    from mdxnet_infer.config import MDX23CConfig
    source=pin();path=Path(asset_work).resolve(strict=True)/'MDX-ONLY-ASSETS.json';proofs=[F.hold(path)];a=json.loads(path.read_bytes())
    if a['schema']!='coherent-MDX-only-assets-v1' or a['status']!='assets_admitted' or a['provider_sha256']!=sha(Path(__file__)) or a['source_sha256']!=sha(HERE/'SOURCE.json') or a['mdx_source']!=C.upstream_inventory() or a['model_inference_performed'] is not False or set(a['assets'])!={'checkpoint','config'}:raise ValueError('MDX-only admission differs')
    for role,row in a['assets'].items():
        expected=source['five_assets'][role];p=Path(row['path'])
        if p.resolve(strict=True)!=p or p.name!=expected['filename'] or row['sha256']!=expected['sha256'] or row['bytes']!=expected['bytes'] or sha(p)!=row['sha256'] or p.stat().st_size!=row['bytes']:raise ValueError('Exact MDX paired assets differ')
        proofs.append(F.hold(p))
    package_root=Path(importlib.util.find_spec('mdxnet_infer').origin).resolve().parent
    if any(not Path(inspect.getfile(c)).resolve().is_relative_to(package_root) for c in (MDX23CInference,MDXNetSession,MDX23CConfig)):raise ValueError('Loaded MDX class origin differs')
    config=MDX23CConfig.from_mapping(M.five_config(yaml.safe_load(Path(a['assets']['config']['path']).read_bytes())))
    engine=MDX23CInference(config=config,device='cpu',model_name='drumsep-5stem');session=None
    try:
        torch.set_num_threads(2);package=torch.load(a['assets']['checkpoint']['path'],map_location='cpu',weights_only=True,mmap=True)
        values=M.tensor_state(package,lambda v:isinstance(v,torch.Tensor));engine.model.load_state_dict(values,strict=True);del values,package;gc.collect();engine.model.float().cpu().eval()
        if tuple(engine.stem_names)!=FIVE:raise ValueError('Exact five-head order required')
        session=MDXNetSession(model=engine,model_name='drumsep-5stem',device='cpu',progress=False);session.load();budget(started)
        result=raw_groups(broad,joint=joint,session=session,M=M,F=F)
    finally:
        if session is not None:session.close()
        del session,engine;gc.collect()
    for proof in proofs:F.reprove(proof)
    if a['mdx_source']!=C.upstream_inventory():raise ValueError('Installed MDX source drift')
    budget(started);return result,a,proofs

def screen(metrics,proxy,mix_energy,criteria):
    if criteria!=pin()['criteria']:raise ValueError('Original frozen teacher criteria required')
    checks={}
    for name,m in metrics.items():
        if m['reference_energy']>0:checks[name+'_snr']=m['snr_status']=='exact_zero_error' or (m['snr_status']=='finite' and m['snr_db']>=criteria['positive_group_raw_snr_db_min'])
    if mix_energy<=0:raise ValueError('Positive actual mixture denominator required')
    empty=sum(m['error_energy'] for m in metrics.values() if m['reference_energy']==0)
    checks['combined_zero_targets']=empty<=mix_energy*criteria['combined_zero_target_energy_fraction_of_actual_mixture_max']
    kick=metrics['kick']
    if kick['reference_energy']>0 and metrics['nonkick_percussion']['reference_energy']>0:
        if proxy.get('estimate_is_isolated_kick') is not False:raise ValueError('Saved SW drums remain a labelled proxy')
        checks['kick_improvement_vs_current_SW_drums']=proxy['snr_status']=='finite' and (kick['snr_status']=='exact_zero_error' or kick['snr_status']=='finite' and kick['snr_db']>=proxy['snr_db']+criteria['kick_improvement_vs_current_broad_drums_db_min'])
    return {'checks':checks,'applicable_screen_passed':all(checks.values()),'full_original_screen_evaluated':False,'off_support_vacuous_not_passed':True,'individual_attack_or_hat_evaluated':False,'professional_quality_accepted':False}

def measure(root,archive,case,asset_work,work):
    source_open(case);started=time.monotonic();K,F,R,T,C,M=dependencies();work=Path(work).resolve();work.mkdir(parents=True,exist_ok=False)
    data=admit_raw(root,archive,case,F,K,started);proofs=[*data['proofs'],F.hold(Path(__file__)),F.hold(HERE/'SOURCE.json'),*(F.hold(ROOT/n) for n in {**pin()['helpers'],**pin()['transplants']['files']})]
    broad={k:load(data['rows']['raw_SW_'+k],data['root'],F) for k in SW};original=load(data['rows']['constructed_input'],data['root'],F);held={k:F.pcm_sha(v) for k,v in broad.items()};original_hash=F.pcm_sha(original)
    def check():
        for proof in proofs:F.reprove(proof)
        if held!={k:F.pcm_sha(v) for k,v in broad.items()} or F.pcm_sha(original)!=original_hash:raise ValueError('Owned imported raw memory changed')
        budget(started)
    check();joint,joint_record,joint_proof=F.save_float(work/'joint-rhythm-input.wav',joint_input(broad));proofs.append(joint_proof);joint_hash=F.pcm_sha(joint)
    if joint_hash!=F.pcm_sha(joint_input(broad)):raise ValueError('Saved joint PCM differs')
    (groups,heads),admission,model_proofs=forward(broad,joint,asset_work,started,F,C,M);proofs.extend(model_proofs);rows={};group_arrays={}
    for prefix,values in [('head',heads),('group',groups)]:
        for name,value in values.items():
            actual,row,proof=F.save_float(work/(prefix+'-'+name+'.wav'),value);rows[prefix+'-'+name]=row;proofs.append(proof)
            if prefix=='group':group_arrays[name]=actual
    group_pins={n:F.pcm_sha(a) for n,a in group_arrays.items()};head_pins={n:F.pcm_sha(a) for n,a in heads.items()}
    def raw_check():
        check()
        if group_pins!={n:F.pcm_sha(a) for n,a in group_arrays.items()} or head_pins!={n:F.pcm_sha(a) for n,a in heads.items()} or F.pcm_sha(joint)!=joint_hash:raise ValueError('Sealed joint/head/group memory changed')
        if admission['mdx_source']!=C.upstream_inventory():raise ValueError('MDX source drift')
    seal=work/'JOINT-FIVE-GROUPS-BEFORE-GOLD.json';record={'status':'all_five_sealed_before_gold','input_archive':data['archive'],'case':case,'mdx_input_pcm_sha256':joint_hash,'joint_input_record':joint_record,'mdx_input_domain':'experimental_SW_bass_plus_SW_drums','model_calls':{'new_five_mdx':1,'SW6':0,'FT':0,'old_six':0},'raw_SW_bass_pcm_sha256':held['bass'],'outputs':rows,'gain_EQ_delay_adaptive_selection':False,'bass_construction':'fixed_joint_minus_sum_five_drums','residual_is_learned_bass':False,'model_admission':admission}
    F.publish(seal,record,proofs,started,600,raw_check);proofs.append(F.hold(seal))
    # Container identities were checked earlier; no numerical GT load before seal.
    references={n:load(data['rows']['GT_'+n],data['root'],F) for n in GROUPS};reference_pins={n:F.pcm_sha(v) for n,v in references.items()}
    def final_check():
        raw_check()
        if reference_pins!={n:F.pcm_sha(v) for n,v in references.items()}:raise ValueError('Gold memory changed')
    metrics={}
    for name in GROUPS:
        final_check();metrics[name]=T.measure_named(references[name],group_arrays[name],data['freeze']['group_support'][name],rate=44100);final_check()
        if metrics[name]['reference_energy']!=data['freeze']['group_references'][name]['energy']:raise ValueError('Original reference energy differs')
    baseline_bass=T.measure_named(references['bass'],broad['bass'],data['freeze']['group_support']['bass'],rate=44100);final_check()
    proxy=T.measure_named(references['kick'],broad['drums'],data['freeze']['group_support']['kick'],rate=44100);proxy['estimate_is_isolated_kick']=False;final_check()
    import numpy as np
    if float(np.sum(original.astype('float64')**2))!=data['freeze']['input_mix_energy']:raise ValueError('Actual saved input energy differs')
    criteria=data['freeze']['criteria']['value'];assessment=screen(metrics,proxy,data['freeze']['input_mix_energy'],criteria)
    result={'status':'measured','case':case,'fixed_denominator':2,'metrics':metrics,'current_SW_drums_as_kick_proxy':proxy,'raw_SW_bass_baseline_metric':baseline_bass,'bass_construction':'fixed_joint_minus_sum_five_drums','mdx_input_domain':'experimental_SW_bass_plus_SW_drums','mdx_input_pcm_sha256':joint_hash,'joint_input_record':joint_record,'gain_EQ_delay_adaptive_selection':False,'assessment':assessment,'input_mix_energy':data['freeze']['input_mix_energy'],'raw_seal_sha256':sha(seal),'raw_model_calls':record['model_calls'],'profile':pin()['profile'],'full_five_group_professional_qualified':False,'canonical_integration_or_default_activation':False}
    F.publish(work/'JOINT-RHYTHM-REALLOCATION-RESULT.json',result,proofs,started,600,final_check);return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=('assets','measure'),required=True);p.add_argument('--work-root',type=Path,required=True);p.add_argument('--case',choices=('ORION','WEB_CRAWLER'));p.add_argument('--artifact-root',type=Path);p.add_argument('--original-zip',type=Path);p.add_argument('--asset-work',type=Path);a=p.parse_args()
    if a.mode=='assets':assets(a.work_root)
    else:
        if any(v is None for v in (a.case,a.artifact_root,a.original_zip,a.asset_work)):p.error('Exact case/originalZIP/extraction/assets required')
        measure(a.artifact_root,a.original_zip,a.case,a.asset_work,a.work_root)

if __name__=='__main__':main()
