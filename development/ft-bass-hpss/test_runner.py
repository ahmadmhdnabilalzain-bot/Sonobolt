"""Prospective Ubicloud-only controls; synthetic seams are not model quality."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

spec=importlib.util.spec_from_file_location('_fixed_ft_bass_hpss_tested',Path(__file__).with_name('runner.py'))
D=importlib.util.module_from_spec(spec);spec.loader.exec_module(D)


def _signal(frames=8193):
    t=np.arange(frames,dtype=np.float64)/44100
    a=(.08*np.sin(2*np.pi*110*t)+.025*np.sin(2*np.pi*740*t)).astype(np.float32)
    return np.column_stack((a,-a))


def _old_controls():
    name='development/ft-bass-only/test_runner.py'
    D.bound(D.ROOT/name,D.pin()['helper_files'][name])
    s=importlib.util.spec_from_file_location('_exact_original_ft_bass_controls',D.ROOT/name)
    module=importlib.util.module_from_spec(s);s.loader.exec_module(module)
    return module


def test_zero_stays_zero_finite_and_exact_native_length():
    value=np.zeros((8193,2),dtype=np.float32)
    result,meta=D.harmonic_candidate(value)
    assert np.array_equal(result,value) and result.dtype==np.float32
    assert meta['frames']==8193 and meta['sample_rate_hz']==44100
    assert meta['gold_or_support_inputs'] is False


def test_antiphase_channels_do_not_cancel_shared_spectral_power():
    value=_signal();result,meta=D.harmonic_candidate(value)
    assert np.any(result) and np.array_equal(result[:,0],-result[:,1])
    assert result.shape==value.shape and np.array_equal(value[:,0],-value[:,1])
    assert meta['time_domain_phase_transient_or_tone_preservation_qualified'] is False


def test_identity_mask_preserves_geometry_without_shift_or_normalization(monkeypatch):
    import librosa
    monkeypatch.setattr(librosa.decompose,'hpss',lambda s,**kw:(np.ones_like(s),np.zeros_like(s)))
    value=_signal();before=value.copy();result,_=D.harmonic_candidate(value)
    assert np.allclose(result,value,rtol=2e-6,atol=2e-8)
    assert np.array_equal(value,before)


def test_quarter_mask_applies_same_scalar_to_both_original_complex_channels(monkeypatch):
    import librosa
    monkeypatch.setattr(librosa.decompose,'hpss',lambda s,**kw:(np.full_like(s,.25),np.full_like(s,.75)))
    value=_signal();result,_=D.harmonic_candidate(value)
    assert np.allclose(result,value*.25,rtol=2e-6,atol=2e-8)
    assert np.array_equal(result[:,0],-result[:,1])


def test_nonfinite_wrong_rate_dtype_shape_and_empty_refuse_before_stft(monkeypatch):
    import librosa
    def forbidden(*a,**kw):raise AssertionError('Invalid input reached transform')
    monkeypatch.setattr(librosa,'stft',forbidden)
    bad=[np.zeros((0,2),np.float32),np.zeros((3,1),np.float32),np.zeros((3,2),np.float64),
         np.full((3,2),np.nan,np.float32),np.full((3,2),np.inf,np.float32)]
    for value in bad:
        with pytest.raises(ValueError,match='native44100'):D.harmonic_candidate(value)
    for rate in (16000,44100.,True):
        with pytest.raises(ValueError,match='native44100'):D.harmonic_candidate(_signal(),rate=rate)


def test_fixed_default_kwargs_and_invalid_mask_refuse(monkeypatch):
    import librosa
    seen=[]
    def mask(s,**kw):
        seen.append((s.copy(),kw))
        return np.full_like(s,2),np.zeros_like(s)
    monkeypatch.setattr(librosa.decompose,'hpss',mask)
    with pytest.raises(ValueError,match='invalid harmonic mask'):D.harmonic_candidate(_signal())
    assert seen[0][1]=={'kernel_size':(31,31),'power':2.0,'mask':True,'margin':(1.0,1.0)}
    assert np.max(seen[0][0])>0


def test_changed_original_array_during_mask_refuses(monkeypatch):
    import librosa
    value=_signal()
    def mask(s,**kw):
        value[0,0]=np.float32(.8)
        return np.ones_like(s),np.zeros_like(s)
    monkeypatch.setattr(librosa.decompose,'hpss',mask)
    with pytest.raises(ValueError,match='changed original raw bass'):D.harmonic_candidate(value)


def test_all_four_raw_baselines_bind_every_metric_event_and_pcm(monkeypatch):
    source=copy.deepcopy(D.pin())
    monkeypatch.setattr(D,'pin',lambda:source)
    for case in D.CASES:
        expected=source['raw_baselines'][case]
        identity=expected['fixture_identity']
        frozen={k:copy.deepcopy(v) for k,v in identity.items() if k not in ('input','bass_reference','bass_support')}
        frozen.update(group_references={'bass':identity['bass_reference']},group_support={'bass':identity['bass_support']})
        data={'freeze':frozen,'input_record':identity['input']}
        inferred={'output_record':{'decoded_pcm_sha256':expected['raw_bass_pcm_sha256']},
                  'provenance':{'normalization':{'normalized_input':{'decoded_pcm_sha256':expected['normalized_input_pcm_sha256']}}}}
        metric={'events':[{'attack_error_frames':3}],'snr_db':11.25}
        expected['metric_canonical_json_sha256']=D.canonical_json_sha(metric)
        assert D.raw_reproduction(case,data,inferred,metric)['passed']
        changed=copy.deepcopy(metric);changed['events'][0]['attack_error_frames']=4
        assert not D.raw_reproduction(case,data,inferred,changed)['passed']
        inferred['output_record']['decoded_pcm_sha256']='0'*64
        assert not D.raw_reproduction(case,data,inferred,metric)['passed']
        inferred['output_record']['decoded_pcm_sha256']=expected['raw_bass_pcm_sha256']
        inferred['provenance']['normalization']['normalized_input']['decoded_pcm_sha256']='0'*64
        assert not D.raw_reproduction(case,data,inferred,metric)['passed']


def test_dependency_version_or_installed_source_hash_mismatch_refuses(monkeypatch,tmp_path):
    source=copy.deepcopy(D.pin());source['librosa_source_files']={'decompose.py':{'bytes':4,'sha256':hashlib.sha256(b'good').hexdigest()}}
    module=tmp_path/'librosa';module.mkdir();(module/'__init__.py').write_bytes(b'');(module/'decompose.py').write_bytes(b'bad!')
    monkeypatch.setattr(D,'pin',lambda:source)
    monkeypatch.setattr(D.importlib.metadata,'version',lambda name:source['runtime_versions'][name])
    monkeypatch.setattr(D.importlib.util,'find_spec',lambda name:SimpleNamespace(origin=str(module/'__init__.py')))
    with pytest.raises(ValueError,match='bytes changed'):D.runtime_dependencies()
    (module/'decompose.py').write_bytes(b'good')
    assert D.runtime_dependencies()['source_files']
    monkeypatch.setattr(D.importlib.metadata,'version',lambda name:'0.invalid')
    with pytest.raises(ValueError,match='version differs'):D.runtime_dependencies()


def _connected(monkeypatch,tmp_path,score_mutation=None,baseline_fault=False):
    # Reuse the exact original prospective fixture/model seam and real original
    # raw publisher/owner/revocation functions, not a copied implementation.
    old=_old_controls();teacher=old.B.helpers()[3]
    R,work,acq,calls,stored=old._measure_harness(monkeypatch,tmp_path)
    P=old.B;R,I,C,T,H,F=P.helpers()
    source=copy.deepcopy(D.pin());source['raw_baselines']['V01']={
        'prior_run':'synthetic-software-only','prior_result':{},'original_bass_screen_pass':False}
    baseline=source['raw_baselines']['V01'];events=[]
    original_build=F.build_fixture
    def build(*a,**kw):
        data=original_build(*a,**kw);baseline['fixture_identity']=D.fixture_identity(data);return data
    F.build_fixture=build
    run=P.run_inference
    def inference(*a,**kw):
        out=run(*a,**kw);stored['inferred']=out;events.append('raw_sealed')
        baseline['raw_bass_pcm_sha256']=out['output_record']['decoded_pcm_sha256']
        baseline['normalized_input_pcm_sha256']=out['provenance']['normalization']['normalized_input']['decoded_pcm_sha256']
        # The retained original teacher scorer is separately loaded here; this
        # synthetic expected value is made before candidate processing.
        baseline['metric_canonical_json_sha256']=D.canonical_json_sha(teacher.measure_named(
            stored['data']['group_references']['bass'],out['bass'],[],rate=44100))
        if baseline_fault:baseline['raw_bass_pcm_sha256']='0'*64
        return out
    def candidate(value,**kw):
        assert (work/'ft-bass-raw/FT-BASS-RAW-SEALED.json').is_file()
        events.append('candidate_processed');out=value.copy()
        return out,{'output_FLOAT32_pcm_sha256':R.pcm_sha(out),'synthetic_identity_mask_control':True}
    def save(path,value):
        out,row=teacher._save_float(path,value)
        if Path(path).name=='bass-harmonic.wav':stored['candidate']=out
        return out,row
    def score(gold,estimate,support,*,rate):
        assert (work/'harmonic-candidate/HPSS-CANDIDATE-SEALED.json').is_file()
        events.append('gold_scored')
        if score_mutation is not None:score_mutation(gold,estimate)
        return teacher.measure_named(gold,estimate,support,rate=rate)
    monkeypatch.setattr(P,'run_inference',inference)
    monkeypatch.setattr(D,'helpers',lambda:(P,R,SimpleNamespace(_save_float=save,measure_named=score),F))
    monkeypatch.setattr(D,'pin',lambda:source)
    monkeypatch.setattr(D,'runtime_dependencies',lambda:{'source_files':{},'synthetic_no_dependency_admission':True})
    monkeypatch.setattr(D,'code_proofs',lambda *a:())
    monkeypatch.setattr(D,'harmonic_candidate',candidate)
    return P,R,work,acq,events,stored


def test_connected_raw_then_candidate_seals_before_both_gold_calls(monkeypatch,tmp_path):
    P,R,work,acq,events,stored=_connected(monkeypatch,tmp_path)
    result=D.measure(work,'V01',acq,tmp_path/'fake-assets')
    assert events==['raw_sealed','candidate_processed','gold_scored','gold_scored']
    assert result['raw_baseline_reproduction']['passed'] is True
    assert result['raw_assessment']['bass_engineering_screen_pass'] is False
    assert result['candidate_assessment']['bass_engineering_screen_pass'] is False
    assert result['full_five_group_or_professional_quality_accepted'] is False


def test_changed_gold_memory_refuses_before_completion(monkeypatch,tmp_path):
    def mutate(gold,estimate):gold[0,0]=np.float32(.9)
    P,R,work,acq,events,stored=_connected(monkeypatch,tmp_path,score_mutation=mutate)
    with pytest.raises(ValueError,match='Scoring array PCM/energy'):D.measure(work,'V01',acq,tmp_path/'fake-assets')
    assert not (work/'HPSS-BASS-RESULT.json').exists()


def test_changed_raw_memory_refuses_before_completion(monkeypatch,tmp_path):
    def mutate(gold,estimate):estimate[0,0]+=np.float32(.9)
    P,R,work,acq,events,stored=_connected(monkeypatch,tmp_path,score_mutation=mutate)
    with pytest.raises(ValueError,match='Raw sealed'):D.measure(work,'V01',acq,tmp_path/'fake-assets')
    assert not (work/'HPSS-BASS-RESULT.json').exists()


def test_terminal_candidate_mutation_revokes_only_own_result(monkeypatch,tmp_path):
    P,R,work,acq,events,stored=_connected(monkeypatch,tmp_path)
    def terminal(text,**kw):
        if json.loads(text)['status']=='measured':stored['candidate'][0,0]+=np.float32(.9)
    monkeypatch.setattr(P,'print',terminal,raising=False)
    with pytest.raises(ValueError,match='candidate memory changed'):D.measure(work,'V01',acq,tmp_path/'fake-assets')
    assert not (work/'HPSS-BASS-RESULT.json').exists()
    assert (work/'harmonic-candidate/bass-harmonic.wav').is_file()
    assert (work/'ft-bass-raw/FT-BASS-RAW-SEALED.json').is_file()


def test_raw_baseline_mismatch_is_retained_then_refused(monkeypatch,tmp_path):
    P,R,work,acq,events,stored=_connected(monkeypatch,tmp_path,baseline_fault=True)
    with pytest.raises(ValueError,match='failed exact replay'):D.measure(work,'V01',acq,tmp_path/'fake-assets')
    result=json.loads((work/'HPSS-BASS-RESULT.json').read_bytes())
    assert result['raw_baseline_reproduction']['passed'] is False
    assert result['status']=='measured' and result['original_failures_retained'] is True
