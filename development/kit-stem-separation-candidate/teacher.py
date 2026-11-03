"""Recorded CC0 reference mixture; supervised cloud execution only.

No training, fitted delay/gain, detector tuning, or acceptance thresholds.
Model provisioning/source checks reuse the immutable pilot runner.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time
import urllib.request

import numpy as np

import runner as C

RATE = 44100
FRAMES = 30 * RATE
GAIN = .125
SOURCES = (
    {'role':'kick','repository':'sgossner/VCSL','revision':'c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e',
     'path':'Membranophones/Struck Membranophones/Bass Drum 1/BDrumNew_hit_v3_rr1_Sum.wav',
     'url':'https://raw.githubusercontent.com/sgossner/VCSL/c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e/Membranophones/Struck%20Membranophones/Bass%20Drum%201/BDrumNew_hit_v3_rr1_Sum.wav',
     'bytes':367124,'git_blob_sha1':'5f068b40b13f887c170d574b916dd21927f545ca'},
    {'role':'snare','repository':'sgossner/VCSL','revision':'c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e',
     'path':'Membranophones/Struck Membranophones/Snare Drum, Modern 1/Snare2_HitSN_v3_rr1_Mid.wav',
     'url':'https://raw.githubusercontent.com/sgossner/VCSL/c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e/Membranophones/Struck%20Membranophones/Snare%20Drum%2C%20Modern%201/Snare2_HitSN_v3_rr1_Mid.wav',
     'bytes':305304,'git_blob_sha1':'3dac9ffaeb90b28e98f45b36d52022ddc6415d94'},
    {'role':'pizz','repository':'sfzinstruments/karoryfer.meatbass','revision':'ac9e859564bda286ab5ec672d00ff1aa2fef2895',
     'path':'Samples/pizz/a0_vl1_rr1.wav',
     'url':'https://raw.githubusercontent.com/sfzinstruments/karoryfer.meatbass/ac9e859564bda286ab5ec672d00ff1aa2fef2895/Samples/pizz/a0_vl1_rr1.wav',
     'bytes':664302,'git_blob_sha1':'83e735d3d36dc49331595b4040167ed57765b9d6'},
    {'role':'arco','repository':'sfzinstruments/karoryfer.meatbass','revision':'ac9e859564bda286ab5ec672d00ff1aa2fef2895',
     'path':'Samples/arco/a0_vl1_down.wav',
     'url':'https://raw.githubusercontent.com/sfzinstruments/karoryfer.meatbass/ac9e859564bda286ab5ec672d00ff1aa2fef2895/Samples/arco/a0_vl1_down.wav',
     'bytes':729750,'git_blob_sha1':'7b87a1f7fffb897c7e09a90435eb2ba70edf0550'},
)
PLACEMENTS = {'kick':list(range(2,25,2)), 'snare':[3,7,11,15,19,23],
              'pizz':[0,8,16], 'arco':[4,12,20]}
PROTOCOL = {'schema':'recorded-cc0-teacher-protocol-v1','sample_rate_hz':RATE,
            'frames':FRAMES,'channels':2,'event_starts_seconds':PLACEMENTS,
            'fixed_source_gain':GAIN,'source_offset_frames':0,
            'gain_or_latency_fitting':False,'training':False,
            'metric_attack_threshold_fraction_of_reference_window_peak':.1,
            'metric_attack_margin_seconds':.02,'metric_attack_window_seconds':.2,
            'metric_tail_window_seconds':.2,'metric_envelope_window_seconds':.01,
            'quality_pass_thresholds':None,
            'scope':'Recorded acoustic Bass Drum1, snare, plucked/bowed double bass; controlled overlap, not commercial-song generalization'}


def blob_sha1(body):
    return hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()


def _physical(path):
    s=path.stat()
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink,s.st_mode]


def _verify_raw(row):
    path=Path(row['local_path'])
    if (_physical(path)!=row['physical'] or C.sha(path)!=row['raw_sha256']
            or _physical(path)!=row['physical']):
        raise ValueError('Original recorded teacher owner/content changed')


def acquire_sources(work):
    """Acquire four exact public Git blobs, freeze bytes/headers before DSP."""
    import soundfile as sf
    work=Path(work)
    C.record(work/'TEACHER-PROTOCOL.json',PROTOCOL)
    rows=[]
    for source in SOURCES:
        path=work/'recorded-sources'/(source['role']+'.wav')
        path.parent.mkdir(parents=True,exist_ok=True)
        count=0
        deadline=time.monotonic()+120
        with urllib.request.urlopen(source['url'],timeout=30) as response, path.open('xb') as stream:
            while block:=response.read(65536):
                count+=len(block)
                if count>source['bytes'] or time.monotonic()>deadline:
                    raise ValueError('Fixed teacher download size/deadline exceeded')
                stream.write(block)
        if count!=source['bytes']:
            raise ValueError('Fixed recorded source length differs')
        physical=_physical(path)
        body=path.read_bytes()
        if blob_sha1(body)!=source['git_blob_sha1']:
            raise ValueError('Recorded source differs from pinned Git blob')
        header=sf.info(path)
        if header.frames<=0 or header.channels not in (1,2) or not 8000<=header.samplerate<=192000:
            raise ValueError('Recorded native header is outside declared geometry')
        if _physical(path)!=physical:
            raise ValueError('Recorded source changed during header admission')
        row={**source,'local_path':str(path),'physical':physical,'raw_sha256':C.sha(path),
             'native':{'frames':header.frames,'channels':header.channels,
                       'sample_rate_hz':header.samplerate,'format':header.format,'subtype':header.subtype},
             'license':'CC0-1.0','declared_license_witness_sha256':'a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499',
             'declared_source_research_sha256':'7e8d7c5da6a615593c84db353af14da64061171083cd5b0f1b2fd874d7c9774b'}
        _verify_raw(row)
        rows.append(row)
    C.record(work/'TEACHER-SOURCE-FREEZE.json',{'schema':'teacher-original-raw-native-freeze-v1',
             'all_four_raw_sources_frozen_before_resampling_or_mixing':True,'sources':rows})
    return rows


def mix_events(sample, starts, *, frames, gain):
    """Place complete recorded samples; never crop tails or normalize."""
    if (not isinstance(sample,np.ndarray) or sample.ndim!=2 or sample.shape[1]!=2
            or len(sample)==0 or not np.issubdtype(sample.dtype,np.floating)
            or not np.isfinite(sample).all() or type(frames) is not int or frames<=0
            or not isinstance(gain,(int,float)) or isinstance(gain,bool)
            or not math.isfinite(gain) or not 0<gain<=1):
        raise ValueError('Invalid recorded event geometry/gain')
    if (not isinstance(starts,list) or any(type(x) is not int for x in starts)
            or starts!=sorted(set(starts))):
        raise ValueError('Event starts must be ordered unique integer frames')
    result=np.zeros((frames,2),dtype=np.float64)
    support=[]
    for start in starts:
        end=start+len(sample)
        if start<0 or end>frames:
            raise ValueError('Complete recorded event would exceed fixture; no trimming')
        result[start:end]+=sample.astype(np.float64)*gain
        support.append([start,end])
    return result,support


def _save_float(path, audio):
    import soundfile as sf
    saved_expected=audio.astype(np.float32)
    if not np.isfinite(saved_expected).all():
        raise ValueError('Recorded fixture FLOAT cast is nonfinite')
    with sf.SoundFile(path,mode='x',samplerate=RATE,channels=2,subtype='FLOAT') as output:
        output.write(saved_expected)
    actual,rate=sf.read(path,dtype='float32',always_2d=True)
    if rate!=RATE or not np.array_equal(actual,saved_expected):
        raise ValueError('Saved teacher/reference PCM differs')
    return actual,{'path':str(path),'sha256':C.sha(path),'frames':len(actual),
                  'channels':2,'sample_rate_hz':rate,'FLOAT_rounding_declared':True}


def build_fixture(work):
    """Return frozen saved 30s original and named GT, before model inference."""
    import soundfile as sf
    from scipy.signal import resample_poly
    work=Path(work)
    if json.loads((work/'TEACHER-PROTOCOL.json').read_bytes())!=PROTOCOL:
        raise ValueError('Predeclared teacher protocol changed')
    frozen=json.loads((work/'TEACHER-SOURCE-FREEZE.json').read_bytes())
    rows=frozen['sources']
    if len(rows)!=4 or [{k:r[k] for k in s} for r,s in zip(rows,SOURCES)]!=list(SOURCES):
        raise ValueError('Exact teacher source catalogue changed')
    lanes={}; supports={}; transformations=[]
    for row in rows:
        _verify_raw(row)
        native,rate=sf.read(row['local_path'],dtype='float32',always_2d=True)
        if native.shape!=(row['native']['frames'],row['native']['channels']) or rate!=row['native']['sample_rate_hz'] or not np.isfinite(native).all():
            raise ValueError('Native decoded teacher geometry changed/nonfinite')
        g=math.gcd(rate,RATE)
        sample=resample_poly(native,RATE//g,rate//g,axis=0) if rate!=RATE else native.copy()
        if len(sample)!=(len(native)*RATE+rate-1)//rate:
            raise ValueError('Declared rational resampling frame count differs')
        if sample.shape[1]==1:
            sample=np.repeat(sample,2,axis=1)
        starts=[x*RATE for x in PLACEMENTS[row['role']]]
        lane,support=mix_events(sample,starts,frames=FRAMES,gain=GAIN)
        lanes[row['role']]=lane; supports[row['role']]=support
        transformations.append({'role':row['role'],'native_rate':rate,'native_frames':len(native),
             'canonical_rate':RATE,'canonical_sample_frames':len(sample),
             'rational_resample':[RATE//g,rate//g],'resampler':'scipy.signal.resample_poly default zero-phase FIR' if rate!=RATE else 'identity',
             'mono_duplicate_to_stereo':native.shape[1]==1,'event_support_frames':support,
             'native_to_canonical_coordinate_scale':[RATE,rate],'fitted_delay_frames':0,
             'original_recorded_files_retained_unmodified':True})
        _verify_raw(row)
    target_arrays={'kick':lanes['kick'],'snare':lanes['snare'],'bass':lanes['pizz']+lanes['arco']}
    target_support={'kick':supports['kick'],'snare':supports['snare'],
                    'bass':sorted(supports['pizz']+supports['arco'])}
    refs={}; records={}
    root=work/'reference'; root.mkdir()
    for name,array in target_arrays.items():
        refs[name],records[name]=_save_float(root/(name+'.wav'),array)
    # Sum the actually saved GT arrays; all component rounding is explicit.
    original,original_record=_save_float(work/'teacher-30s.wav',sum((a.astype(np.float64) for a in refs.values()),np.zeros((FRAMES,2))))
    C.record(work/'TEACHER-REFERENCE-FREEZE.json',{'schema':'teacher-saved-references-before-inference-v1',
          'protocol':PROTOCOL,'original':original_record,'references':records,'support':target_support,
          'input_mix_energy':float(np.sum(original.astype(np.float64)**2)),
          'transformations':transformations,'all_reference_PCM_saved_before_model_inference':True,
          'raw_source_rows':rows,'canonical_mix_FLOAT_rounding_declared':True})
    return original,refs,target_support


def measure_named(reference, estimate, support, *, rate=RATE):
    """Unshifted/unscaled named error and declared energy/attack diagnostics."""
    if (not isinstance(reference,np.ndarray) or reference.ndim!=2 or reference.shape[1]!=2
            or len(reference)==0 or not isinstance(estimate,np.ndarray)
            or estimate.shape!=reference.shape or not np.isfinite(reference).all()
            or not np.isfinite(estimate).all() or type(rate) is not int or rate<=0):
        raise ValueError('Named estimate/reference geometry or finite check failed')
    r=reference.astype(np.float64); e=estimate.astype(np.float64)
    active=np.zeros(len(r),dtype=bool)
    for interval in support:
        if len(interval)!=2 or any(type(x) is not int for x in interval) or not 0<=interval[0]<interval[1]<=len(r):
            raise ValueError('Invalid full recorded event support')
        active[interval[0]:interval[1]]=True
    ref_energy=float(np.sum(r*r)); err_energy=float(np.sum((e-r)**2))
    if ref_energy==0:
        status='zero_reference_energy'; snr=None
    elif err_energy==0:
        status='exact_zero_error'; snr=None
    else:
        status='finite'; snr=float(10*np.log10(ref_energy/err_energy))
    margin=max(1,round(.02*rate)); width=max(1,round(.2*rate))
    events=[]
    for start,end in support:
        lo=max(0,start-margin); hi=min(len(r),start+width)
        rlevel=np.sqrt(np.mean(r[lo:hi]**2,axis=1))
        elevel=np.sqrt(np.mean(e[lo:hi]**2,axis=1))
        threshold=float(np.max(rlevel,initial=0))*.1
        ra=np.flatnonzero(rlevel>=threshold) if threshold>0 else np.array([],dtype=int)
        ea=np.flatnonzero(elevel>=threshold) if threshold>0 else np.array([],dtype=int)
        delay=int(ea[0]-ra[0]) if len(ra) and len(ea) else None
        tail=max(start,end-width)
        events.append({'source_event_start_frame':start,'source_event_end_frame':end,
             'reference_attack_crossing_frame':int(lo+ra[0]) if len(ra) else None,
             'estimate_attack_crossing_frame':int(lo+ea[0]) if len(ea) else None,
             'attack_delay_frames':delay,'attack_delay_seconds':delay/rate if delay is not None else None,
             'reference_threshold':threshold,'tail_reference_energy':float(np.sum(r[tail:end]**2)),
             'tail_estimate_energy':float(np.sum(e[tail:end]**2)),
             'tail_error_energy':float(np.sum((e[tail:end]-r[tail:end])**2))})
    window=max(1,round(.01*rate)); window=min(window,len(r))
    kernel=np.ones(window)/window
    re=np.sqrt(np.convolve(np.mean(r*r,axis=1),kernel,mode='same'))
    ee=np.sqrt(np.convolve(np.mean(e*e,axis=1),kernel,mode='same'))
    return {'reference_energy':ref_energy,'error_energy':err_energy,'snr_db':snr,'snr_status':status,
            'target_absent_frames':int(np.sum(~active)),
            'target_absent_energy':float(np.sum(e[~active]**2)),
            'envelope_rmse':float(np.sqrt(np.mean((ee-re)**2))),'events':events,
            'latency_or_gain_fitted':False,'sample_rate_hz':rate,
            'attack_scope':'Fixed reference-relative energy crossing, not fitted latency or semantic onset; overlapping tails may make crossing ambiguous'}


def compare_outputs(references,support,*,baseline_drums,baseline_bass,drum_heads,
                    direct_drum_heads=None,baseline_vocals=None,baseline_other=None,rate=RATE):
    comparisons=(('hdemucs_drums_as_kick_proxy','kick',baseline_drums),
                 ('mdx_kick','kick',drum_heads['kick']),('mdx_snare','snare',drum_heads['snare']),
                 ('hdemucs_bass','bass',baseline_bass))
    result={name:measure_named(references[target],estimate,support[target],rate=rate)
            for name,target,estimate in comparisons}
    result['hdemucs_drums_as_kick_proxy']['estimate_is_isolated_kick']=False
    if direct_drum_heads is not None:
        for name in ('kick','snare'):
            result['direct_known_drums_mdx_'+name]=measure_named(
                references[name],direct_drum_heads[name],support[name],rate=rate)
    empty=np.zeros_like(references['kick'])
    for name,audio in (('vocals',baseline_vocals),('other',baseline_other)):
        if audio is not None:
            result['empty_target_'+name]=measure_named(empty,audio,[],rate=rate)
    return result


def measure(work):
    """One HDEMUCS + one MDX call on the saved controlled recorded mixture."""
    import gc
    import soundfile as sf
    import torch
    from djai.stems_worker import work as separate_broad
    from adapter import separate_drum_kit
    work=Path(work)
    before=C.upstream_inventory()
    admission=json.loads((work/'asset-admission.json').read_bytes())
    if admission['upstream']!=before:
        raise ValueError('Original upstream model admission changed')
    for name,(size,digest) in C.ASSETS.items():
        path=work/'assets'/name
        if path.stat().st_size!=size or C.sha(path)!=digest:
            raise ValueError('Original pinned model/config changed')
    original,refs,support=build_fixture(work)
    root=work/'broad'; root.mkdir()
    broad=separate_broad({'destination':str(root),'source':str(work/'teacher-30s.wav'),
                         'source_sha256':C.sha(work/'teacher-30s.wav'),'segment_seconds':5.,'overlap':.25})
    canonical,rate=sf.read(root/'canonical.wav',dtype='float32',always_2d=True)
    if rate!=RATE or not np.array_equal(canonical,original):
        raise ValueError('Model input differs from the sealed reference mixture')
    values={}
    for row in broad['stems']:
        audio,rate=sf.read(row['path'],dtype='float32',always_2d=True)
        if rate!=RATE or audio.shape!=original.shape or not np.isfinite(audio).all() or C.sha(Path(row['path']))!=row['sha256']:
            raise ValueError('Broad stem receipt/PCM geometry changed')
        values[row['name']]=audio
    torch.set_num_threads(2)
    from mdxnet_infer import MDX23CInference,MDXNetSession
    engine=MDX23CInference(config_path=work/'assets'/C.CONFIG,device='cpu',model_name='drumsep-6stem')
    checkpoint=torch.load(work/'assets'/C.CKPT,map_location='cpu',weights_only=True,mmap=True)
    if isinstance(checkpoint,dict) and 'state_dict' in checkpoint: checkpoint=checkpoint['state_dict']
    elif isinstance(checkpoint,dict) and 'model_state_dict' in checkpoint: checkpoint=checkpoint['model_state_dict']
    if not isinstance(checkpoint,dict) or not checkpoint or not all(isinstance(k,str) and isinstance(v,torch.Tensor) for k,v in checkpoint.items()):
        raise ValueError('Unsupported safe tensor-only checkpoint; no pickle fallback')
    engine.model.load_state_dict(checkpoint,strict=True)
    del checkpoint; gc.collect()
    session=MDXNetSession(model=engine,model_name='drumsep-6stem',device='cpu',progress=False)
    try:
        session.load()
        outputs=separate_drum_kit(canonical,values,session=session,sample_rate=RATE)
    finally:
        session.close()
    metrics=compare_outputs(refs,support,baseline_drums=values['drums'],baseline_bass=values['bass'],
                            drum_heads=outputs['drum_heads'],baseline_vocals=values['vocals'],baseline_other=values['other'])
    saved={}; output_root=work/'measured-output'; output_root.mkdir()
    for name,audio in {**outputs['drum_heads'],'bass':values['bass'],'baseline-drums-proxy':values['drums'],
                       **{name+'-residual':audio for name,audio in outputs['residuals'].items()}}.items():
        _,saved[name]=_save_float(output_root/(name+'.wav'),audio)
    frozen=json.loads((work/'TEACHER-REFERENCE-FREEZE.json').read_bytes())
    for row in frozen['raw_source_rows']: _verify_raw(row)
    for row in [frozen['original'],*frozen['references'].values()]:
        if C.sha(Path(row['path']))!=row['sha256']:
            raise ValueError('Original saved reference changed during model inference')
    if C.upstream_inventory()!=before:
        raise ValueError('Pinned upstream implementation changed during inference')
    C.record(work/'TEACHER-RESULT.json',{'schema':'recorded-cc0-teacher-measurement-v1','status':'measured',
             'protocol':PROTOCOL,'metrics':metrics,'baseline_receipt':broad,'adapter_metadata':outputs['metadata'],
             'input_mix_energy':frozen['input_mix_energy'],
             'reference_freeze_sha256':C.sha(work/'TEACHER-REFERENCE-FREEZE.json'),'output_files':saved,
             'model_inference_calls':{'hdemucs':1,'drumsep':1},'trained_or_fitted':False,
             'quality_acceptance_claimed':False,'ground_truth_scope':'Controlled remix of four publisher-labelled acoustic recordings; source noise and transfer uncertainty retained'})


PRIOR_TEACHER_HEAD = "dabb8ad71ce72632922750f235152539e8503a12"
PRIOR_REFERENCE_FREEZE_SHA256 = 'a4ed0c77ade7e9dfff79d2c5bc469b34ec7764c08f098c7df2982d367a45454e'
PRIOR_BUILD_FIXTURE_SOURCE_SHA256 = 'eab1259857afdef79801f5a02224d5e466c9694a8bbba565c9301db65357481e'
PRIOR_REFERENCE_PINS = {'raw_sources': {'arco': {'native': {'channels': 1,
                                     'format': 'WAV',
                                     'frames': 242316,
                                     'sample_rate_hz': 44100,
                                     'subtype': 'PCM_24'},
                          'raw_sha256': 'cf2fc440a253ce87d27f6cacf2ed109c6ba31aecafc9ef92a3e225ac445b71c8'},
                 'kick': {'native': {'channels': 2,
                                     'format': 'WAV',
                                     'frames': 91770,
                                     'sample_rate_hz': 44100,
                                     'subtype': 'PCM_16'},
                          'raw_sha256': 'a2d8829e8b2b59e8afb12fa396b01758827059339c2a84ad066d17b36c82d1ff'},
                 'pizz': {'native': {'channels': 1,
                                     'format': 'WAV',
                                     'frames': 220500,
                                     'sample_rate_hz': 44100,
                                     'subtype': 'PCM_24'},
                          'raw_sha256': 'baae694da7437e2aa2fbf13c2b4e9a6ce13fe48a88ee301ca7a972ff2cce3a5b'},
                 'snare': {'native': {'channels': 2,
                                      'format': 'WAV',
                                      'frames': 76315,
                                      'sample_rate_hz': 44100,
                                      'subtype': 'PCM_16'},
                           'raw_sha256': '3d71765aa0d1e13260abeb003720aef0841432df601883177bf70e97d9af6c99'}}}
PRIOR_WAV_HASHES_METADATA_ONLY = {'original': '9f7c9f416d88e7ac010f0c282eba4c2033df40111d576f720070887d697543c9',
 'references': {'bass': '42a5e5fb8533c73621deac9baf27c1baef2b49d6b77a0543b6ee2ade19629b20',
                'kick': '8648c9e92fae58a29d2f59df8ceb244f7ccb96060302bdbcbd40a246af7319e9',
                'snare': '3edd1d376ff339320856eafec96d3833ca31672a1e1df71d7fd71c912c49937b'}}


def _check_direct_reference_identity(pins,protocol):
    if pins!=PRIOR_REFERENCE_PINS or protocol!=PROTOCOL:
        raise ValueError('Original teacher reference raw identity/native geometry/protocol differs')


def _direct_input(references):
    if not isinstance(references,dict) or set(references)!={'kick','snare','bass'}:
        raise ValueError('Direct input requires the three saved reference lanes')
    if not isinstance(references['kick'],np.ndarray):
        raise ValueError('Direct kick reference must be an array')
    shape=references['kick'].shape
    for value in references.values():
        if (not isinstance(value,np.ndarray) or value.dtype!=np.dtype('float32')
                or value.ndim!=2 or value.shape[1]!=2 or value.shape!=shape
                or len(value)==0 or not np.isfinite(value).all()):
            raise ValueError('Direct saved reference geometry/nonfinite input differs')
    return references['kick'].astype(np.float64)+references['snare'].astype(np.float64)


def _infer_direct_heads(audio,session):
    from adapter import DRUM_HEADS
    if (not isinstance(audio,np.ndarray) or audio.dtype!=np.dtype('float32')
            or audio.ndim!=2 or audio.shape[1]!=2 or len(audio)==0 or not np.isfinite(audio).all()
            or getattr(session,'status',None)!='ready'
            or getattr(session,'model_name',None)!='drumsep-6stem'):
        raise ValueError('Direct drum input/session contract differs')
    heads=session.infer(audio.copy(),sample_rate=RATE,batch_size=1,overlap=4,progress=False)
    if not isinstance(heads,dict) or set(heads)!=set(DRUM_HEADS):
        raise ValueError('Exact six direct drum heads required')
    for value in heads.values():
        if (not isinstance(value,np.ndarray) or value.dtype!=np.dtype('float32')
                or value.shape!=audio.shape or not np.isfinite(value).all()):
            raise ValueError('Invalid direct drum head geometry/finite samples')
    return {name:heads[name].copy() for name in DRUM_HEADS}


def measure_direct(work):
    """One direct MDX call on true recorded drums; no HDEMUCS execution."""
    import gc
    import inspect
    import torch
    work=Path(work)
    upstream=C.upstream_inventory()
    admission=json.loads((work/'asset-admission.json').read_bytes())
    if admission['upstream']!=upstream:
        raise ValueError('Original upstream model admission changed')
    for name,(size,digest) in C.ASSETS.items():
        path=work/'assets'/name
        if path.stat().st_size!=size or C.sha(path)!=digest:
            raise ValueError('Original pinned model/config changed')
    constructor=hashlib.sha256(inspect.getsource(build_fixture).encode()).hexdigest()
    if constructor!=PRIOR_BUILD_FIXTURE_SOURCE_SHA256:
        raise ValueError('Original recorded fixture construction source changed')
    original,refs,support=build_fixture(work)
    frozen_path=work/'TEACHER-REFERENCE-FREEZE.json'
    frozen=json.loads(frozen_path.read_bytes())
    pins={'raw_sources':{r['role']:{'raw_sha256':r['raw_sha256'],'native':r['native']}
                         for r in frozen['raw_source_rows']}}
    if len(frozen['raw_source_rows'])!=4:
        raise ValueError('Original teacher reference source membership differs')
    _check_direct_reference_identity(pins,frozen['protocol'])
    expected=_direct_input(refs)
    direct,input_record=_save_float(work/'true-kick-plus-snare.wav',expected)
    if not np.array_equal(direct,expected.astype(np.float32)):
        raise ValueError('Saved direct input differs from exact reference sum')
    def pcm_sha(value):
        return hashlib.sha256(value.astype('<f4',copy=False).tobytes(order='C')).hexdigest()
    input_record['decoded_pcm_sha256']=pcm_sha(direct)
    input_record['input_mix_energy']=float(np.sum(direct.astype(np.float64)**2))
    current_refs={name:{**frozen['references'][name],'decoded_pcm_sha256':pcm_sha(refs[name])}
                  for name in ('kick','snare','bass')}
    freeze_record={'schema':'true-recorded-drums-direct-input-v1','original_reference_freeze_sha256':C.sha(frozen_path),
          'input':input_record,'references':current_refs,'current_original_decoded_pcm_sha256':pcm_sha(original),
          'prior_teacher_head':PRIOR_TEACHER_HEAD,'prior_reference_freeze_sha256':PRIOR_REFERENCE_FREEZE_SHA256,
          'prior_WAV_hashes_metadata_only':PRIOR_WAV_HASHES_METADATA_ONLY,
          'prior_container_and_PCM_equality':'UNVERIFIED: prior WAVs/PCM hashes unavailable; FLOAT WAV PEAK timestamp can change whole-file hashes',
          'raw_source_native_protocol_and_constructor_match':True,'constructor_source_sha256':constructor,
          'new_current_owner_not_historical_physical_continuity':True,
          'model_input':'Actual saved kick+snare reference sum; bass excluded; no gain/latency fitting',
          'protocol':PROTOCOL}
    C.record(work/'TEACHER-DIRECT-INPUT-FREEZE.json',freeze_record)
    input_freeze_sha=C.sha(work/'TEACHER-DIRECT-INPUT-FREEZE.json')
    rows=[frozen['original'],*frozen['references'].values(),input_record]
    rows.extend([{'path':str(frozen_path),'sha256':freeze_record['original_reference_freeze_sha256']},
                 {'path':str(work/'TEACHER-DIRECT-INPUT-FREEZE.json'),'sha256':input_freeze_sha}])
    held=[]
    for row in rows:
        path=Path(row['path']); physical=_physical(path)
        if C.sha(path)!=row['sha256'] or _physical(path)!=physical:
            raise ValueError('Current saved direct/reference file changed before inference')
        held.append((path,physical,row['sha256']))
    torch.set_num_threads(2)
    from mdxnet_infer import MDX23CInference,MDXNetSession
    engine=MDX23CInference(config_path=work/'assets'/C.CONFIG,device='cpu',model_name='drumsep-6stem')
    checkpoint=torch.load(work/'assets'/C.CKPT,map_location='cpu',weights_only=True,mmap=True)
    if isinstance(checkpoint,dict) and 'state_dict' in checkpoint: checkpoint=checkpoint['state_dict']
    elif isinstance(checkpoint,dict) and 'model_state_dict' in checkpoint: checkpoint=checkpoint['model_state_dict']
    if not isinstance(checkpoint,dict) or not checkpoint or not all(isinstance(k,str) and isinstance(v,torch.Tensor) for k,v in checkpoint.items()):
        raise ValueError('Unsupported safe tensor-only checkpoint; no pickle fallback')
    engine.model.load_state_dict(checkpoint,strict=True)
    del checkpoint; gc.collect()
    session=MDXNetSession(model=engine,model_name='drumsep-6stem',device='cpu',progress=False)
    try:
        session.load()
        heads=_infer_direct_heads(direct,session)
    finally:
        session.close()
    metrics={'direct_mdx_'+name:measure_named(refs[name],heads[name],support[name])
             for name in ('kick','snare')}
    output_root=work/'direct-measured-output'; output_root.mkdir()
    saved={}
    for name,value in heads.items():
        actual,saved[name]=_save_float(output_root/(name+'.wav'),value)
        saved[name]['decoded_pcm_sha256']=pcm_sha(actual)
    for path,physical,digest in held:
        if _physical(path)!=physical or C.sha(path)!=digest or _physical(path)!=physical:
            raise ValueError('Current saved direct/reference owner/content changed')
    for row in frozen['raw_source_rows']: _verify_raw(row)
    if C.sha(frozen_path)!=freeze_record['original_reference_freeze_sha256'] or C.upstream_inventory()!=upstream:
        raise ValueError('Current reference freeze or upstream changed during inference')
    C.record(work/'TEACHER-DIRECT-RESULT.json',{'schema':'recorded-direct-mdx-teacher-v1','status':'measured',
          'metrics':metrics,'model_inference_calls':{'hdemucs':0,'drumsep':1},
          'quality_acceptance_claimed':False,'trained_or_fitted':False,
          'direct_input':input_record,'input_mix_energy':input_record['input_mix_energy'],
          'direct_input_freeze_sha256':input_freeze_sha,
          'reference_identity':freeze_record,'output_files':saved,'upstream':upstream,
          'not_measured':['HDEMUCS bass','HDEMUCS vocals/other allocation','new cascade baseline'],
          'limitations':['Same fixed acoustic recorded sources, not full-song quality.',
                         'Kick tail diagnostic windows overlap subsequent attacks; not isolated-decay judgments.',
                         'Prior WAV/PCM equality unavailable; exact prior raw sources/native/protocol/constructor bound.',
                         'No filter/EQ, fitted gain/delay, new metric or changed acceptance threshold.',
                         'Upstream nonfinite sanitization remains a limitation.']})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=['sources','measure','measure-direct'],required=True)
    parser.add_argument('--work-root',type=Path,required=True)
    args=parser.parse_args()
    if args.mode=='sources': acquire_sources(args.work_root)
    elif args.mode=='measure': measure(args.work_root)
    else: measure_direct(args.work_root)
