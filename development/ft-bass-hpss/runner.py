"""One fixed harmonic-mask diagnostic on unchanged official FT raw bass; inactive."""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import math
from pathlib import Path
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
CASES=('V01','V03','V04','V06')
RATE=44100

def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def pin():return json.loads((HERE/'SOURCE.json').read_bytes())

def canonical_json_sha(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def bound(path,row):
    path=Path(path)
    if path.stat().st_size!=row['bytes'] or digest(path)!=row['sha256']:
        raise ValueError('Pinned source/dependency bytes changed')

def helpers():
    source=pin()
    for name,row in source['helper_files'].items():bound(ROOT/name,row)
    path=ROOT/source['raw_provider']['path']
    spec=importlib.util.spec_from_file_location('exact_49ff_official_ft_bass_raw_provider',path)
    P=importlib.util.module_from_spec(spec);spec.loader.exec_module(P)
    if Path(P.__file__).resolve()!=path.resolve(strict=True):raise ValueError('Original raw-provider origin differs')
    R,_,_,T,_,F=P.helpers()
    return P,R,T,F

def runtime_dependencies():
    source=pin()
    for name,version in source['runtime_versions'].items():
        if importlib.metadata.version(name)!=version:raise ValueError('Declared installed dependency version differs')
    spec=importlib.util.find_spec('librosa')
    if spec is None or spec.origin is None:raise ValueError('Pinned librosa package is absent')
    root=Path(spec.origin).resolve(strict=True).parent
    files={}
    for name,row in source['librosa_source_files'].items():
        path=root/name;bound(path,row);files[str(path)]={'bytes':row['bytes'],'sha256':row['sha256']}
    return {'librosa_version':source['librosa_version'],'versions':source['runtime_versions'],'source_files':files}

def code_proofs(R,dependencies):
    source=pin()
    paths=[Path(__file__),HERE/'SOURCE.json',*(ROOT/n for n in source['helper_files']),
           *(Path(n) for n in dependencies['source_files'])]
    return tuple(R.hold({'path':str(p),'sha256':digest(p)}) for p in paths)

def require_native(value,rate=RATE):
    import numpy as np
    if (type(rate) is not int or rate!=RATE or not isinstance(value,np.ndarray)
            or value.dtype!=np.dtype('float32') or value.ndim!=2 or value.shape[1]!=2
            or len(value)==0 or not np.isfinite(value).all()):
        raise ValueError('Finite native44100 stereo FLOAT32 bass is required')
    return value

def harmonic_candidate(bass,*,rate=RATE):
    """No gold, supports, case, metric, gain or quality inputs; one fixed method."""
    import numpy as np
    import librosa
    bass=require_native(bass,rate)
    before=hashlib.sha256(bass.astype('<f4',copy=False).tobytes(order='C')).hexdigest()
    spectra=np.stack([librosa.stft(bass[:,ch],n_fft=2048,hop_length=512,win_length=2048,
        window='hann',center=True,pad_mode='constant') for ch in range(2)])
    shared=np.sqrt(np.mean(np.abs(spectra).astype(np.float64)**2,axis=0))
    harmonic,percussive=librosa.decompose.hpss(shared,kernel_size=(31,31),power=2.0,
        mask=True,margin=(1.0,1.0))
    if (harmonic.shape!=shared.shape or percussive.shape!=shared.shape
            or not np.isfinite(harmonic).all() or not np.isfinite(percussive).all()
            or np.any(harmonic<0) or np.any(harmonic>1)):
        raise ValueError('Fixed HPSS returned an invalid harmonic mask')
    output64=np.column_stack([librosa.istft(spectra[ch].astype(np.complex128)*harmonic,
        hop_length=512,win_length=2048,n_fft=2048,window='hann',center=True,
        length=len(bass),dtype=np.float64) for ch in range(2)])
    if output64.shape!=bass.shape or not np.isfinite(output64).all():raise ValueError('HPSS inverse changed finite native geometry')
    candidate=output64.astype(np.float32)
    require_native(candidate)
    if hashlib.sha256(bass.astype('<f4',copy=False).tobytes(order='C')).hexdigest()!=before:
        raise ValueError('Harmonic-mask processing changed original raw bass')
    metadata={'schema':'fixed-shared-stereo-harmonic-softmask-v1','input_pcm_sha256':before,
        'output_unrounded_float64_sha256':hashlib.sha256(output64.astype('<f8',copy=False).tobytes(order='C')).hexdigest(),
        'output_FLOAT32_pcm_sha256':hashlib.sha256(candidate.astype('<f4',copy=False).tobytes(order='C')).hexdigest(),
        'frames':len(bass),'channels':2,'sample_rate_hz':RATE,'method':pin()['candidate'],
        'mask_shape':list(harmonic.shape),'mask_min':float(harmonic.min()),'mask_max':float(harmonic.max()),
        'algorithm_uses_same_real_mask_on_original_channel_complex_spectra':True,
        'time_domain_phase_transient_or_tone_preservation_qualified':False,
        'gold_or_support_inputs':False,'additional_normalization_gain_delay_EQ_or_addback':False}
    return candidate,metadata

def fixture_identity(data):
    frozen=data['freeze'];required=set(frozen['native_frame_mapping'])
    return {'input':{k:data['input_record'][k] for k in ('decoded_pcm_sha256','frames','channels','sample_rate_hz')},
        'bass_reference':{k:frozen['group_references']['bass'][k] for k in ('decoded_pcm_sha256','frames','channels','sample_rate_hz')},
        'bass_support':frozen['group_support']['bass'],
        'source_inventory_before':{k:v for k,v in frozen['source_inventory_before'].items() if k in required},
        'source_inventory_after':{k:v for k,v in frozen['source_inventory_after'].items() if k in required},
        'native_frame_mapping':frozen['native_frame_mapping'],
        'group_source_membership':frozen['group_source_membership'],'input_mix_energy':frozen['input_mix_energy']}

def raw_reproduction(case,data,inferred,metric):
    expected=pin()['raw_baselines'][case]
    checks={'full_fixture_identity':fixture_identity(data)==expected['fixture_identity'],
        'raw_bass_pcm':inferred['output_record']['decoded_pcm_sha256']==expected['raw_bass_pcm_sha256'],
        'normalized_input_pcm':inferred['provenance']['normalization']['normalized_input']['decoded_pcm_sha256']==expected['normalized_input_pcm_sha256'],
        'every_unfitted_metric_and_event_field':canonical_json_sha(metric)==expected['metric_canonical_json_sha256']}
    return {'required':True,'passed':all(checks.values()),'checks':checks,
            'prior_run':expected['prior_run'],'prior_result':expected['prior_result'],
            'original_quality_outcome_retained':expected['original_bass_screen_pass']}

def comparison(raw,candidate,raw_metric,candidate_metric):
    import numpy as np
    a=raw.astype(np.float64);b=candidate.astype(np.float64);removed=a-b
    return {'raw_energy':float(np.sum(a*a)),'candidate_energy':float(np.sum(b*b)),
        'removed_component_energy':float(np.sum(removed*removed)),
        'twice_candidate_removed_cross_term':float(2*np.sum(b*removed)),
        'raw_minus_candidate_error_energy':raw_metric['error_energy']-candidate_metric['error_energy'],
        'snr_change_db':None if raw_metric['snr_db'] is None or candidate_metric['snr_db'] is None else candidate_metric['snr_db']-raw_metric['snr_db'],
        'raw_events':raw_metric['events'],'candidate_events':candidate_metric['events'],
        'attack_tail_and_envelope_are_diagnostics_not_new_gates':True,
        'removed_component_is_not_established_as_kick_or_nonbass':True}

def measure(work,case,acquisition_path,asset_work):
    import numpy as np
    if case not in CASES:raise ValueError('Exactly fixedV01/V03/V04/V06 are permitted')
    started=time.monotonic()
    P,R,T,F=helpers();dependencies=runtime_dependencies();proofs=list(code_proofs(R,dependencies))
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=False)
    acquisition_path=Path(acquisition_path).resolve(strict=True)
    proofs.append(R.hold({'path':str(acquisition_path),'sha256':digest(acquisition_path)}))
    acquisition=json.loads(acquisition_path.read_bytes())
    proofs.extend(R.hold(row) for row in [*acquisition['assets'],*acquisition['rights_witnesses']])
    data=F.build_fixture(work,case,acquisition_path=acquisition_path)
    if fixture_identity(data)!=pin()['raw_baselines'][case]['fixture_identity']:
        raise ValueError('Original fixed native source/recipe/gold/support differs')
    P.prove_fixture_arrays(data,R,F)
    proofs.extend(data['frozen_file_proofs']);proofs.append(R.hold({'path':str(data['freeze_path']),'sha256':digest(data['freeze_path'])}))
    criteria_path=ROOT/'development/stem-variety-runner-candidate/CRITERIA.json'
    criteria=json.loads(criteria_path.read_bytes())
    if criteria!=pin()['original_criteria']:raise ValueError('Original unchanged criteria differ')
    proofs.append(R.hold({'path':str(criteria_path),'sha256':digest(criteria_path)}))
    for proof in proofs:R.reprove(proof)
    P.check_budget(started)
    inferred=P.run_inference(data['original'],input_record=data['input_record'],input_proof=data['input_proof'],
        admitted=P.load_admission(asset_work),work_root=work,started=started)
    P.reprove_raw(inferred,R)
    # The existing raw native prediction is sealed before this one candidate or any scoring.
    candidate,method=harmonic_candidate(inferred['bass'])
    P.check_budget(started)
    folder=work/'harmonic-candidate';folder.mkdir(exist_ok=False)
    candidate,record=T._save_float(folder/'bass-harmonic.wav',candidate)
    record['decoded_pcm_sha256']=R.pcm_sha(candidate)
    if record['decoded_pcm_sha256']!=method['output_FLOAT32_pcm_sha256']:raise ValueError('Saved candidate differs from declared single FLOAT32 rounding')
    owner=R.hold(record);proofs.append(owner);proofs.extend(inferred['original_proofs'])
    sealed={'schema':'fixed-hpss-candidate-before-gold-v1','status':'candidate_sealed',
        'raw_seal_sha256':digest(inferred['raw_seal']),'raw_bass_pcm_sha256':inferred['output_record']['decoded_pcm_sha256'],
        'candidate':record,'method':method,'dependencies':dependencies,'gold_scoring_started':False,
        'quality_qualified':False}
    sealpath=folder/'HPSS-CANDIDATE-SEALED.json'
    def memory_check():
        P.reprove_raw(inferred,R);P.prove_fixture_arrays(data,R,F);require_native(candidate)
        if R.pcm_sha(candidate)!=record['decoded_pcm_sha256']:raise ValueError('Saved candidate memory changed')
        if fixture_identity(data)!=pin()['raw_baselines'][case]['fixture_identity']:raise ValueError('Fixed fixture association changed')
    memory_check()
    sealproof=P.owned_publication(sealpath,sealed,R,proofs,started,inferred['state'],memory_check)
    proofs.append(sealproof)
    # Both seals exist before either raw or candidate gold metric is evaluated.
    raw_metric=T.measure_named(data['group_references']['bass'],inferred['bass'],data['group_support']['bass'],rate=RATE)
    candidate_metric=T.measure_named(data['group_references']['bass'],candidate,data['group_support']['bass'],rate=RATE)
    memory_check()
    baseline=raw_reproduction(case,data,inferred,raw_metric)
    energy=F.energy(data['original'])
    raw_assessment=P.bass_assessment(raw_metric,energy,criteria)
    candidate_assessment=P.bass_assessment(candidate_metric,energy,criteria)
    result={'schema':'fixed-four-raw-ft-versus-one-hpss-diagnostic-v1','status':'measured','case':case,
        'fixed_denominator':4,'profile':pin()['profile'],'model_inference_calls':inferred['provenance']['model_inference_calls'],
        'raw_inference':inferred['provenance'],'raw_seal_sha256':digest(inferred['raw_seal']),
        'candidate_seal_sha256':digest(sealpath),'candidate':record,'candidate_method':method,
        'raw_metric':raw_metric,'candidate_metric':candidate_metric,'raw_assessment':raw_assessment,
        'candidate_assessment':candidate_assessment,'raw_baseline_reproduction':baseline,
        'fixture_identity':fixture_identity(data),'fixture_freeze_sha256':digest(data['freeze_path']),
        'criteria':criteria,'criteria_sha256':digest(criteria_path),'input_mix_energy':energy,
        'comparison':comparison(inferred['bass'],candidate,raw_metric,candidate_metric),
        'dependencies':dependencies,'elapsed_seconds':time.monotonic()-started,
        'original_failures_retained':True,'parameter_sweep_or_gain_delay_fit':False,
        'full_five_group_or_professional_quality_accepted':False,
        'limits':['One known-structure postfilter diagnostic, not instrument identity or default activation.',
                  'Bass attacks can move to the rejected component; shared mask does not qualify time-domain transient preservation.',
                  'RawV01/V04 failures and all4knownfixture outcomes remain; no source substitution or threshold change.']}
    P.owned_publication(work/'HPSS-BASS-RESULT.json',result,R,proofs,started,inferred['state'],memory_check)
    if not baseline['passed']:raise ValueError('Original raw FT PCM/allmetrics failed exact replay; measured comparison is not admitted')
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-root',type=Path,required=True);parser.add_argument('--case',choices=CASES,required=True)
    parser.add_argument('--asset-work',type=Path,required=True);parser.add_argument('--acquisition-path',type=Path,required=True)
    args=parser.parse_args();measure(args.work_root,args.case,args.acquisition_path,args.asset_work)

if __name__=='__main__':main()
