"""One public recording, native 30-second five-group stem pilot on Ubicloud."""
import argparse
import gc
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import time
import urllib.request

PARENT = 'e1f901a2a7f67c8b00ada674bb73faa6d46e9b0b'
UPSTREAM = 'cb4779eedeca4f55ba498df8e234e2b5f4b90aaf'
SOURCE_URL = 'https://huggingface.co/datasets/jamendolyrics/jamendolyrics/resolve/de188c963fd4539bc769b3feb83582e5a9595e36/subsets/en/mp3/Rxbyn_-_Bad_Side.mp3'
SOURCE_BYTES = 5672448
SOURCE_SHA = '24090af9ca4886bb0551f7c1896c249af3311cce1c585092054ed5c428834d44'
CKPT = 'aufr33-jarredou_DrumSep_model_mdx23c_ep_141_sdr_10.8059.ckpt'
CONFIG = 'aufr33-jarredou_DrumSep_model_mdx23c_ep_141_sdr_10.8059.yaml'
ASSETS = {CKPT:(437652699,'d2a4aa53eb584d21eead358a4e66d1882ad182911be018f052b5da73be9096d0'), CONFIG:(2417,'17d1649a227f841165bdb4c11a42082898192a1ea3ceab7e7e0b9293d6589dd6')}
REPO = Path(__file__).resolve().parents[2]

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def record(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf8') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False)
        stream.write('\n')

def acquire(url, path, size, digest):
    path.parent.mkdir(parents=True,exist_ok=True)
    deadline = time.monotonic()+240
    count = 0
    with urllib.request.urlopen(url,timeout=60) as response, path.open('xb') as stream:
        while block := response.read(1024*1024):
            count += len(block)
            if count > size or time.monotonic() > deadline:
                raise ValueError('Exact approved asset download size/deadline exceeded')
            stream.write(block)
    if count != size or sha(path) != digest:
        raise ValueError('Downloaded bytes differ from the exact approved source')

def upstream_inventory():
    root = REPO/'.runtime/mdx-upstream'
    head = subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    if head != UPSTREAM:
        raise ValueError('Upstream checkout revision changed')
    names = subprocess.check_output(['git','-C',str(root),'ls-files'],text=True).splitlines()
    rows = {}
    for name in names:
        body = (root/name).read_bytes()
        if body != subprocess.check_output(['git','-C',str(root),'show',UPSTREAM+':'+name]):
            raise ValueError('Tracked upstream source differs from its pinned Git blob')
        rows[name] = sha(root/name)
    spec = importlib.util.find_spec('mdxnet_infer')
    if spec is None or spec.origin is None:
        raise ValueError('Pinned installed inference package is unavailable')
    installed_root = Path(spec.origin).resolve(strict=True).parent
    prefix = 'src/mdxnet_infer/'
    package_files = {name[len(prefix):]:rows[name] for name in names if name.startswith(prefix) and name.endswith(('.py','.toml'))}
    actual = {p.relative_to(installed_root).as_posix():sha(p) for p in installed_root.rglob('*') if p.is_file() and p.suffix in ('.py','.toml')}
    if actual != package_files:
        raise ValueError('Actually imported installed package source differs from exact upstream Git bytes')
    return {'head':head,'tracked_file_sha256':rows,'installed_package_file_sha256':actual,'license_sha256':sha(root/'LICENSE')}

def assets(work):
    from djai.stem_model import install_stem_model, installed_stem_model
    broad = install_stem_model()
    pin = json.loads((REPO/'development/natural-intro-corpus-current/provenance.json').read_bytes())['model_setup']['checkpoint_pins']['hdemucs-musdb']
    path, manifest = installed_stem_model()
    if path.stat().st_size != pin['bytes'] or sha(path) != pin['sha256']:
        raise ValueError('Original approved HDEMUCS checkpoint differs')
    rows = {}
    for name,(size,digest) in ASSETS.items():
        path = work/'assets'/name
        url = 'https://github.com/openmirlab/mdxnet-infer/releases/download/weights-drumsep-v1/'+name
        acquire(url,path,size,digest)
        rows[name] = {'bytes':size,'sha256':digest,'source_url':url}
    record(work/'asset-admission.json', {'hdemucs':manifest,'hdemucs_pin':pin,'mdx':rows,'upstream':upstream_inventory(),'new_model_type':'MDX23C DrumSep six heads','weights_license':'original terms undocumented; research pilot only, commercial eligibility not established','inference_performed':False})

def render(work):
    import numpy as np
    import soundfile as sf
    import torch
    from djai.stems_worker import work as separate_broad
    from djai.quality import loudness
    from adapter import separate_drum_kit
    upstream_before = upstream_inventory()
    admission = json.loads((work/'asset-admission.json').read_bytes())
    if admission['upstream'] != upstream_before:
        raise ValueError('Upstream source changed after admission')
    for name,(size,digest) in ASSETS.items():
        path = work/'assets'/name
        if path.stat().st_size != size or sha(path) != digest:
            raise ValueError('Admitted model/config changed')
    source = work/'source.mp3'
    acquire(SOURCE_URL,source,SOURCE_BYTES,SOURCE_SHA)
    native = work/'native-source.wav'
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','file,pipe','-i',str(source),'-map','0:a:0','-vn','-c:a','pcm_f32le',str(native)],check=True,capture_output=True,timeout=90)
    info = sf.info(native)
    if info.samplerate != 44100 or info.channels != 2 or info.frames < 30*44100:
        raise ValueError('This bounded native test requires the selected recording to be 44.1k stereo and at least 30s')
    with sf.SoundFile(native) as reader:
        original = reader.read(30*44100,dtype='float32',always_2d=True)
    if not np.isfinite(original).all():
        raise ValueError('Decoded original is nonfinite')
    clip = work/'native-30s.wav'
    sf.write(clip,original,44100,subtype='FLOAT')
    broad_root = work/'broad'
    broad_root.mkdir()
    broad = separate_broad({'destination':str(broad_root),'source':str(clip),'source_sha256':sha(clip),'segment_seconds':5.,'overlap':.25})
    canonical, rate = sf.read(broad_root/'canonical.wav',dtype='float32',always_2d=True)
    if rate != 44100 or not np.array_equal(canonical,original):
        raise ValueError('Broad-stage canonical PCM differs from the unchanged native clip')
    values = {r['name']:sf.read(r['path'],dtype='float32',always_2d=True)[0] for r in broad['stems']}
    record(work/'baseline-missing-kick.json',{'observed_model':broad['model'],'actual_stem_names':sorted(values),'requested_separate_kick_available':False,'observation':'Existing four-stem model has a drums stem and no kick head; this is an observed missing capability, not an isolation accuracy test'})
    gc.collect()
    torch.set_num_threads(2)
    from mdxnet_infer import MDX23CInference, MDXNetSession
    engine = MDX23CInference(config_path=work/'assets'/CONFIG,device='cpu',model_name='drumsep-6stem')
    checkpoint = torch.load(work/'assets'/CKPT,map_location='cpu',weights_only=True,mmap=True)
    if isinstance(checkpoint,dict) and 'state_dict' in checkpoint:
        checkpoint = checkpoint['state_dict']
    elif isinstance(checkpoint,dict) and 'model_state_dict' in checkpoint:
        checkpoint = checkpoint['model_state_dict']
    if not isinstance(checkpoint,dict) or not checkpoint or not all(isinstance(k,str) and isinstance(v,torch.Tensor) for k,v in checkpoint.items()):
        raise ValueError('Unsupported safe tensor-only checkpoint shape; no arbitrary-pickle fallback')
    engine.model.load_state_dict(checkpoint,strict=True)
    del checkpoint
    gc.collect()
    session = MDXNetSession(model=engine,model_name='drumsep-6stem',device='cpu',progress=False)
    try:
        session.load()
        result = separate_drum_kit(canonical,values,session=session,sample_rate=44100)
    finally:
        session.close()
    del session,engine
    gc.collect()
    if upstream_inventory() != upstream_before:
        raise ValueError('Upstream tracked source changed during inference')
    raw = work/'raw'
    raw.mkdir()
    arrays = {'reference':canonical,**result['groups'],'snare':result['drum_heads']['snare'],'hi_hat':result['drum_heads']['hh'],'toms':result['drum_heads']['toms'],'ride':result['drum_heads']['ride'],'crash':result['drum_heads']['crash'],'drum_residual':result['residuals']['drum_separation'],'broad_residual':result['residuals']['broad_separation']}
    meters = {}
    for name,value in arrays.items():
        path = raw/(name+'.wav')
        sf.write(path,value,44100,subtype='FLOAT')
        saved,saved_rate = sf.read(path,dtype='float32',always_2d=True)
        if saved_rate != 44100 or saved.shape != canonical.shape or not np.isfinite(saved).all() or not np.array_equal(saved,value.astype('float32')):
            raise ValueError('Saved raw model PCM geometry/value changed')
        sample_peak = float(np.max(np.abs(saved)))
        level = loudness(path,30.) if sample_peak else {'status':'exact_digital_silence','true_peak_dbfs':None,'measurement_performed':False}
        peak = level.get('true_peak_dbfs')
        if sample_peak > 0 and (type(peak) not in (int,float) or not math.isfinite(peak)):
            raise ValueError('Nonzero stem lacks a finite original complete-file true-peak measurement')
        meters[name] = {'raw_sha256':sha(path),'true_peak_dbfs':peak,'sample_peak':sample_peak,'rms':float(np.sqrt(np.mean(saved.astype('float64')**2))),'raw_level_report':level}
    max_peak = max(float(v['true_peak_dbfs']) for v in meters.values() if type(v['true_peak_dbfs']) in (int,float) and math.isfinite(v['true_peak_dbfs']))
    gain_db = min(0.,-3.2-max_peak)
    gain = 10**(gain_db/20)
    export = work/'export'
    export.mkdir()
    outputs = {}
    for name,value in arrays.items():
        path = export/(name+'.wav')
        target = (value.astype('float64')*gain).astype('float32')
        if not np.isfinite(target).all():
            raise ValueError('FLOAT32 output cast is nonfinite')
        sf.write(path,target,44100,subtype='FLOAT')
        saved,saved_rate = sf.read(path,dtype='float32',always_2d=True)
        if saved_rate != 44100 or not np.isfinite(saved).all() or not np.array_equal(saved,target):
            raise ValueError('Constant-gain export differs from every expected saved sample')
        meter = loudness(path,30.) if np.max(np.abs(saved)) else {'status':'exact_digital_silence','true_peak_dbfs':None,'measurement_performed':False}
        peak = meter.get('true_peak_dbfs')
        if np.max(np.abs(saved)) > 0 and (type(peak) not in (int,float) or not math.isfinite(peak)):
            raise ValueError('Nonzero saved export lacks its own finite complete-file true-peak measurement')
        if np.max(np.abs(saved)) > 10**(-3/20) or type(peak) in (int,float) and peak > -3:
            raise ValueError('Export exceeds the user minus3 peak ceiling')
        outputs[name] = {'file':path.name,'sha256':sha(path),'bytes':path.stat().st_size,'frames':len(saved),'channels':2,'sample_rate_hz':44100,'constant_common_gain_db':gain_db,'output_meter':meter,'all_saved_PCM_samples_match':True}
    reconstruction = np.zeros(canonical.shape,dtype='float64')
    for value in (*result['groups'].values(),*result['residuals'].values()):
        reconstruction += value.astype('float64')
    error = float(np.max(np.abs(reconstruction.astype('float64')-canonical.astype('float64'))))
    if error > 1e-6:
        raise ValueError('Explicit groups plus residuals do not conserve the input')
    record(export/'RESULT.json',{'schema':'real-kit-stem-pilot-v1','source':{'name':'Rxbyn - Bad Side','url':SOURCE_URL,'sha256':SOURCE_SHA,'bytes':SOURCE_BYTES,'license':'CC BY 3.0','license_url':'https://creativecommons.org/licenses/by/3.0/','publisher_url':'https://www.jamendo.com/track/1556580/bad-side','modification':'Native first30seconds; learned broad/drum separation; one common nonboosting output gain'},'parent':PARENT,'upstream':upstream_before,'asset_admission':admission,'original_geometry':{'rate':info.samplerate,'channels':info.channels,'frames':info.frames,'native_WAV_sha256':sha(native),'crop_start_frame':0,'crop_end_frame':len(original)},'baseline':broad,'baseline_missing_kick_observed':True,'adapter':result['metadata'],'raw_metrics':meters,'exports':outputs,'reconstruction_with_explicit_residual_max_error':error,'dynamics_compressed_or_limited':False,'independent_stem_gain':False,'voices_or_grid_analysis':False,'isolation_quality_qualified':False,'limits':['One known recording and30second excerpt; not whole-track or cross-genre validation.','Accompaniment is HDEMUCS other, not a pure melody line.','No dedicated clap head.','Timing geometry and additive reconstruction do not establish clean isolation.','Research model weights have undocumented original commercial terms.']})
    (export/'ATTRIBUTION.txt').write_text('Rxbyn — Bad Side. Original: https://www.jamendo.com/track/1556580/bad-side\nLicense: CC BY 3.0 https://creativecommons.org/licenses/by/3.0/\nDJAI modifications: first30seconds; model-based stem separation; one shared constant attenuation.\nMDX23C code: OpenMIRLab / ZFTurbo / KUIELab (MIT); DrumSep model: aufr33 and jarredou. Model weights are not declared commercially licensed.\n',encoding='utf8')
    print(json.dumps({'status':'actual_stems_returned_quality_unqualified','export':str(export),'five_groups':list(result['groups']),'frames':len(canonical),'common_gain_db':gain_db,'max_reconstruction_error':error}))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode',choices=('assets','render'),required=True)
    parser.add_argument('--work-root',type=Path,required=True)
    args = parser.parse_args()
    args.work_root.mkdir(parents=True,exist_ok=True)
    (assets if args.mode == 'assets' else render)(args.work_root)

if __name__ == '__main__':
    main()
