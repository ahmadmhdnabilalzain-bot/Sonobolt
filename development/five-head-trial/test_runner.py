"""Prospective driver controls; temporary PCM and explicitly synthetic inference."""
import copy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
from types import SimpleNamespace
import time

import numpy as np
import pytest
import soundfile as sf


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


T = load('five_fixed_trial_controls', Path(__file__).with_name('runner.py'))
ROOT = Path(__file__).resolve().parents[2]


def raw(tmp_path, amplitude=.2):
    R = load('trial_real_ownership_helpers', ROOT/'development/bsr-cascade-candidate/cascade_runner.py')
    C = SimpleNamespace(record=lambda p, value: Path(p).write_text(json.dumps(value), encoding='utf8'))

    def save(path, value):
        saved = value.astype(np.float32)
        with sf.SoundFile(path, mode='x', samplerate=44100, channels=2, subtype='FLOAT') as stream:
            stream.write(saved)
        actual, rate = sf.read(path, dtype='float32', always_2d=True)
        row = {'path': str(path), 'sha256': R.sha(path), 'decoded_pcm_sha256': R.pcm_sha(actual),
               'frames': len(actual), 'channels': 2, 'sample_rate_hz': rate, 'bytes': path.stat().st_size}
        proof = R.hold(row)
        row['physical'] = list(proof[1])
        return actual, row

    writer = SimpleNamespace(_save_float=save)
    frames = 32
    original = np.full((frames, 2), amplitude, np.float32)
    original, input_row = save(tmp_path/'original.wav', original)
    broad = {k: np.full(original.shape, v, np.float32) for k, v in
             [('drums', .1), ('bass', .02), ('other', .03), ('vocals', .04)]}
    heads = {k: np.full(original.shape, .01, np.float32) for k in ('kick', 'snare', 'toms', 'hh', 'cymbals')}
    nonkick = sum((heads[k].astype(np.float64) for k in ('snare', 'toms', 'hh', 'cymbals')),
                  np.zeros(original.shape, np.float64))
    groups = {'vocals': broad['vocals'].copy(), 'melodic': broad['other'].copy(), 'bass': broad['bass'].copy(),
              'kick': heads['kick'].copy(), 'nonkick_percussion': nonkick}
    residuals = {'drum_separation': broad['drums'].astype(np.float64)-heads['kick'].astype(np.float64)-nonkick,
                 'broad_separation': original.astype(np.float64)-sum((v.astype(np.float64) for v in broad.values()),
                                                                  np.zeros(original.shape, np.float64))}
    inferred = {'broad': broad, 'kit': {'groups': groups, 'drum_heads': heads, 'residuals': residuals},
                'provenance': {'status': 'separated_raw', 'model_inference_calls': dict(T.CALLS),
                               'quality_acceptance_claimed': False}, 'output_records': {}}
    proofs = [R.hold(input_row)]
    for name, value in T.arrays(inferred).items():
        _, row = save(tmp_path/(name+'.wav'), value)
        inferred['output_records'][name] = row
        proofs.append(R.hold(row))
    provenance = tmp_path/'INFERENCE.json'
    C.record(provenance, inferred['provenance'])
    proofs.append(R.hold({'path': str(provenance), 'sha256': R.sha(provenance)}))
    inferred.update(provenance_path=provenance, original_proofs=tuple(proofs))
    return SimpleNamespace(R=R, C=C, writer=writer, original=original, input=input_row,
                           proof=proofs[0], inference=inferred, frames=frames)


def data_for(s, tmp_path):
    refs = {name: np.full(s.original.shape, .015, np.float32) for name in T.GROUPS}
    rows, proofs = {}, [s.proof]
    for name, value in refs.items():
        _, row = s.writer._save_float(tmp_path/('gold-'+name+'.wav'), value)
        rows[name] = row
        proofs.append(s.R.hold(row))
    freeze = {'group_references': rows, 'input_mix_energy': float(np.sum(s.original.astype(np.float64)**2))}
    path = tmp_path/'FIXTURE-FREEZE.json'
    s.C.record(path, freeze)
    return {'original': s.original, 'input_record': s.input, 'input_proof': s.proof,
            'group_references': refs, 'group_support': {k: [[0, s.frames]] for k in T.GROUPS},
            'frozen_file_proofs': proofs, 'freeze': freeze, 'freeze_path': path}


def meter(path, duration):
    value, _ = sf.read(path, dtype='float32', always_2d=True)
    return {'status': 'measured', 'true_peak_dbfs': 20*math.log10(float(np.max(np.abs(value))))+.1,
            'complete_source_duration_seconds': duration}


def test_fixed_catalog_and_real_baseline_metadata_rejects_short_tails_or_other_recipe():
    pin = T.source_pin()
    assert [(r['mode'], r['frames']) for r in pin['trials']] == [('measure', 1764000), ('preview', 1323000)]
    expected = pin['prior_V08']
    identity = expected['identity']
    frozen = {key: copy.deepcopy(identity[key]) for key in
              ('case', 'duration_seconds', 'sources_json_sha256', 'native_frame_mapping', 'group_support', 'group_source_membership')}
    frozen.update(source_inventory_before=copy.deepcopy(identity['source_inventory']),
                  source_inventory_after=copy.deepcopy(identity['source_inventory']),
                  group_references={k: {'decoded_pcm_sha256': h} for k, h in identity['group_pcm'].items()})
    row = {'decoded_pcm_sha256': identity['input_pcm'], 'frames': 1764000, 'sample_rate_hz': 44100,
           'channels': 2, 'energy': expected['input_mix_energy']}
    data = {'freeze': frozen, 'input_record': row}
    assert T.fixture_baseline(data)['prior_proxy_reused'] is False
    assert frozen['native_frame_mapping']['V2']['frames_after_explicit_resampling'] == 1552673
    for defect in ('short', 'source', 'gold', 'recipe'):
        bad = copy.deepcopy(data)
        if defect == 'short':
            bad['input_record']['frames'] = 30*44100
        if defect == 'source':
            bad['freeze']['source_inventory_before']['V2'] = '0'*64
        if defect == 'gold':
            bad['freeze']['group_references']['kick']['decoded_pcm_sha256'] = '0'*64
        if defect == 'recipe':
            bad['freeze']['case']['id'] = 'V04'
        with pytest.raises(ValueError):
            T.fixture_baseline(bad)


def test_raw_seal_retains_unrounded_float64_identity_and_refuses_later_hidden_change(tmp_path):
    s = raw(tmp_path)
    sealed = T.seal_inference(s.R, s.C, s.inference, tmp_path, time.monotonic())
    T.prove_inference(s.R, s.inference, sealed)
    before = s.R.pcm_sha(s.inference['kit']['groups']['nonkick_percussion'])
    value = s.inference['kit']['groups']['nonkick_percussion']
    value[0, 0] = np.nextafter(value[0, 0], math.inf)
    assert s.R.pcm_sha(value) == before  # Saved FLOAT32 alone cannot witness this float64 change.
    with pytest.raises(ValueError, match='arrays changed'):
        T.prove_inference(s.R, s.inference, sealed)


def test_measure_calls_provider_once_without_gold_then_seals_before_metric_access(tmp_path, monkeypatch):
    s = raw(tmp_path)
    data = data_for(s, tmp_path)
    events = []
    work = tmp_path/'measure'

    def provider(original, **kwargs):
        assert set(kwargs) == {'input_record', 'input_proof', 'admitted', 'work_root', 'started'}
        assert original is data['original']
        events.append('raw')
        return s.inference

    def baseline(value):
        assert (work/'RAW-OUTPUT-SEALED.json').is_file()
        events.append('gold')
        return {'passed': True, 'prior_proxy_reused': False}

    def measure(reference, estimate, support, *, rate):
        assert (work/'RAW-OUTPUT-SEALED.json').is_file() and events[0] == 'raw'
        events.append('metric')
        return {'latency_or_gain_fitted': False}

    P = SimpleNamespace(load_admission=lambda p: {'synthetic': True}, run_inference=provider,
                        PROFILE=T.source_pin()['profile'])
    F = SimpleNamespace(build_fixture=lambda w, case, acquisition_path: data,
                        energy=lambda a: float(np.sum(a.astype(np.float64)**2)))
    V = SimpleNamespace(screen=lambda *args: {'checks': {str(i): True for i in range(13)},
                                             'engineering_screen_pass': True})
    monkeypatch.setattr(T, 'helpers', lambda: (P, s.R, s.C, SimpleNamespace(measure_named=measure), F, V, None))
    monkeypatch.setattr(T, 'code_proofs', lambda R: ())
    monkeypatch.setattr(T, 'fixture_baseline', baseline)
    result = T.measure(work, tmp_path/'assets', tmp_path/'ACQUISITION.json')
    assert events.count('raw') == 1 and events.index('gold') > events.index('raw')
    assert events.count('metric') == 6 and result['proxy_is_fresh_current_BSR'] is True
    assert result['quality_acceptance_claimed'] is False


def test_common_export_has_ten_saved_files_and_one_nonboosting_minus3_9_gain(tmp_path, monkeypatch):
    s = raw(tmp_path, amplitude=1.)
    monkeypatch.setattr(T, 'FRAMES', s.frames)  # Synthetic short control, not the fixed actual clip.
    arrays = T.candidates(s.original, s.inference)
    records = T.candidate_records(s.input, s.inference)
    outputs, proofs, _, gain_db = T.export_common(s.R, s.C, s.writer, arrays, records,
        s.inference['original_proofs'], tmp_path, meter, time.monotonic())
    assert tuple(outputs) == T.AUDIO_ORDER and len(proofs) == 10
    assert gain_db == pytest.approx(-4.) and len({r['common_gain_linear'] for r in outputs.values()}) == 1
    for name, row in outputs.items():
        actual, rate = sf.read(row['path'], dtype='float32', always_2d=True)
        expected = (arrays[name].astype(np.float64)*row['common_gain_linear']).astype(np.float32)
        assert rate == 44100 and s.R.pcm_sha(actual) == s.R.pcm_sha(expected)
        assert row['meter']['true_peak_dbfs'] <= -3
    duration = T.FRAMES/T.RATE
    gain, db = T.common_gain({'loud': {'sample_peak': 1., 'complete_file_meter': {
        'status': 'measured', 'true_peak_dbfs': 0., 'complete_source_duration_seconds': duration}}})
    assert db == -3.9 and gain == 10**(-3.9/20)


def test_saved_export_refuses_wrong_manifest_and_fresh_peak_violation(tmp_path, monkeypatch):
    s = raw(tmp_path)
    monkeypatch.setattr(T, 'FRAMES', s.frames)
    arrays = T.candidates(s.original, s.inference)
    records = T.candidate_records(s.input, s.inference)
    wrong = dict(arrays)
    wrong.pop('bass')
    with pytest.raises(ValueError, match='ten-file'):
        T.export_common(s.R, s.C, s.writer, wrong, records, s.inference['original_proofs'], tmp_path, meter, time.monotonic())

    def bad_saved(path, duration):
        result = meter(path, duration)
        if Path(path).parent.name == 'export':
            result['true_peak_dbfs'] = -2.
        return result

    with pytest.raises(ValueError, match='ceiling'):
        T.export_common(s.R, s.C, s.writer, arrays, records, s.inference['original_proofs'], tmp_path, bad_saved, time.monotonic())
    assert not (tmp_path/'export/RESULT.json').exists()


@pytest.mark.parametrize('defect', ['dependency_mutation', 'stdout_failure'])
def test_terminal_result_revokes_on_postwrite_failure(tmp_path, monkeypatch, defect):
    s = raw(tmp_path)
    path = tmp_path/'RESULT.json'
    dependency = tmp_path/'retained.txt'
    dependency.write_bytes(b'original')
    proof = s.R.hold({'path': str(dependency), 'sha256': s.R.sha(dependency)})

    def prove():
        dependency.write_bytes(b'changed')
        s.R.reprove(proof)

    if defect == 'stdout_failure':
        def fail(*args, **kwargs):
            raise OSError('Synthetic closed stdout')
        monkeypatch.setattr('builtins.print', fail)
    with pytest.raises((ValueError, OSError)):
        T.publish(s.R, s.C, path, {'status': 'controlled'}, prove, time.monotonic())
    assert not path.exists() and dependency.exists()


def test_preview_reports_technical_candidate_without_clean_or_professional_claim(tmp_path, monkeypatch):
    s = raw(tmp_path)
    monkeypatch.setattr(T, 'FRAMES', s.frames)  # Synthetic provider fixture; actual preview stays30s.
    work = tmp_path/'preview'
    provider_calls = []

    def provider(original, **kwargs):
        provider_calls.append(set(kwargs))
        return s.inference

    P = SimpleNamespace(PROFILE=T.source_pin()['profile'], load_admission=lambda p: {}, run_inference=provider)
    monkeypatch.setattr(T, 'helpers', lambda: (P, s.R, s.C, s.writer, None, None, None))
    monkeypatch.setattr(T, 'code_proofs', lambda R: ())

    def acquire(R, C, writer, directory, started):
        C.record(directory/'SOURCE-CLIP-FREEZE.json', {'synthetic': True})
        return s.original, s.input, s.proof, {'synthetic_native_clip': True}, (s.proof,)

    def export(*args):
        (work/'export').mkdir()
        return {n: {'file': n+'.wav'} for n in T.AUDIO_ORDER}, (), {}, -3.9

    monkeypatch.setattr(T, 'acquire_native_clip', acquire)
    monkeypatch.setattr(T, 'export_common', export)
    result = T.preview(work, tmp_path/'assets')
    assert len(provider_calls) == 1 and 'gold' not in provider_calls[0]
    assert result['technical_export_pass'] is True and result['audio_files'] == 10
    for field in ('isolation_quality_qualified', 'professional_listening_qualified',
                  'natural_ground_truth_available', 'engineering_screen_pass_claimed'):
        assert result[field] is False


def test_changed_trial_helper_is_refused_before_import_or_model_loading(tmp_path, monkeypatch):
    path = tmp_path/'helper.py'
    path.write_bytes(b'changed')
    monkeypatch.setattr(T, 'REPO', tmp_path)
    monkeypatch.setattr(T, 'source_pin', lambda: {'helper_files': {
        'helper.py': {'bytes': 8, 'sha256': hashlib.sha256(b'original').hexdigest()}}, 'provider_files': {}})
    with pytest.raises(ValueError, match='source pin'):
        T.helpers()


def test_original_gold_memory_is_rechecked_against_actual_frozen_PCM(tmp_path):
    s = raw(tmp_path)
    data = data_for(s, tmp_path)
    T.prove_fixture(s.R, data)
    data['group_references']['kick'][0, 0] += np.float32(.1)
    with pytest.raises(ValueError, match='gold changed'):
        T.prove_fixture(s.R, data)
