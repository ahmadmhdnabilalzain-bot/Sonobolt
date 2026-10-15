"""Prospective cloud controls: real native files/owners, synthetic model seams."""
import copy
import importlib.util
import inspect
import json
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


P = load('five_head_provider_controls', Path(__file__).with_name('provider.py'))
ROOT = Path(__file__).resolve().parents[2]


def setup(tmp_path, monkeypatch, frames=24):
    """Never loads a checkpoint; all physical ownership and PCM checks are real."""
    R = load('five_real_owner_helper_'+str(frames), ROOT/'development/bsr-cascade-candidate/cascade_runner.py')
    E = load('five_real_input_helper_'+str(frames), ROOT/'development/bsr-reusable-candidate/reusable_inference.py')
    actual_pin = P.source_pin()
    config = {key: copy.deepcopy(actual_pin['five_config'][key]) for key in ('audio', 'model', 'inference')}
    config['training'] = {'instruments': list(P.FIVE), 'target_instrument': None}
    original_doc = {'synthetic_BSR_document': True}
    data = {'broad-checkpoint': b'synthetic broad weights', 'broad-config': json.dumps(original_doc).encode(),
            'five-checkpoint': b'synthetic five weights', 'five-config': json.dumps(config).encode()}
    pin = {'helper_files': {}, 'five_config': copy.deepcopy(actual_pin['five_config']),
           'bsr_assets': {}, 'five_assets': {}}
    import hashlib
    for field, prefix in [('bsr_assets', 'broad'), ('five_assets', 'five')]:
        for role in ('checkpoint', 'config'):
            key = prefix+'-'+role
            pin[field][role] = {'filename': key, 'url': 'https://synthetic.invalid/'+key,
                                'bytes': len(data[key]), 'sha256': hashlib.sha256(data[key]).hexdigest()}
    monkeypatch.setattr(P, 'source_pin', lambda: copy.deepcopy(pin))
    monkeypatch.setattr(R, 'inventory', lambda: {'revision': 'synthetic-bsr-source'})
    monkeypatch.setattr(R, 'cpu_document', lambda doc: copy.deepcopy(doc))
    counts = {'broad': 0, 'five': 0, 'download': 0, 'acquire': 0}

    def record(path, value):
        path = Path(path)
        path.write_text(json.dumps(value), encoding='utf8')

    def acquire(url, path, size, digest):
        counts['acquire'] += 1
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data[url.rsplit('/', 1)[1]])
        assert path.stat().st_size == size and R.sha(path) == digest

    def download(item, path):
        counts['download'] += 1
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data[item['filename']])
        return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': R.sha(path),
                'physical': R.physical(path), 'url': item['url']}

    monkeypatch.setattr(R, 'download', download)
    C = SimpleNamespace(upstream_inventory=lambda: {'head': 'synthetic-mdx-source'},
                        acquire=acquire, record=record)

    def save(path, value):
        value = value.astype(np.float32)
        with sf.SoundFile(path, mode='x', samplerate=44100, channels=2, subtype='FLOAT') as stream:
            stream.write(value)
        saved, rate = sf.read(path, dtype='float32', always_2d=True)
        assert rate == 44100
        return saved, {'path': str(path), 'sha256': R.sha(path), 'frames': len(saved),
                       'channels': 2, 'sample_rate_hz': rate}

    T = SimpleNamespace(_save_float=save)
    predictions = {name: np.full((frames, 2), value, np.float32)
                   for name, value in zip(P.BROAD, (.1, .02, -.03, .04))}
    predictions['bass'][0, 0] = -0.0

    def broad_forward(_R, original, state):
        counts['broad'] += 1
        return {name: value.copy() for name, value in predictions.items()}

    fakeE = SimpleNamespace(bind_input=E.bind_input, check_budget=E.check_budget,
                            proof_row=E.proof_row, broad_forward=broad_forward)
    monkeypatch.setattr(P, 'helpers', lambda: (fakeE, R, C, T))
    asset_work = tmp_path/'assets'
    admitted = P.assets(asset_work)

    class Session:
        status = 'ready'
        model_name = 'drumsep-5stem'

        def infer(self, value, **kwargs):
            assert kwargs == {'sample_rate': 44100, 'batch_size': 1, 'overlap': 4, 'progress': False}
            assert R.pcm_sha(value) == R.pcm_sha(predictions['drums'])
            counts['five'] += 1
            return {name: np.full(value.shape, .01, np.float32) for name in P.FIVE}

    def five_forward(_E, _R, _C, state, drums, row, proof, started):
        _R.reprove(proof)
        assert row['decoded_pcm_sha256'] == _R.pcm_sha(drums)
        assert row['sha256'] == proof[2]
        return P.infer_five(drums, session=Session(), R=_R)

    monkeypatch.setattr(P, 'five_forward', five_forward)
    original = np.full((frames, 2), .2, np.float32)
    original[0, 0] = -0.0
    path = tmp_path/'original.wav'
    saved, row = save(path, original)
    row['decoded_pcm_sha256'] = R.pcm_sha(saved)
    proof = R.hold(row)
    row['physical'] = list(proof[1])
    return SimpleNamespace(R=R, E=fakeE, C=C, T=T, pin=pin, counts=counts, predictions=predictions,
                           original=original, row=row, proof=proof, admitted=admitted,
                           asset_work=asset_work, work=tmp_path/'case', session=Session)


def run(s):
    return P.run_inference(s.original, input_record=s.row, input_proof=s.proof,
                           admitted=s.admitted, work_root=s.work, started=time.monotonic())


@pytest.mark.parametrize('frames', [17, 53])
def test_raw_provider_uses_one_broad_one_five_and_real_saved_native_proofs(tmp_path, monkeypatch, frames):
    s = setup(tmp_path, monkeypatch, frames)
    result = run(s)
    assert s.counts == {'broad': 1, 'five': 1, 'download': 2, 'acquire': 2}
    assert result['provenance']['model_inference_calls'] == {
        'bs_roformer': 1, 'new_five_mdx': 1, 'old_six_mdx': 0, 'htdemucs_ft': 0, 'hdemucs': 0}
    assert set(result['kit']['drum_heads']) == set(P.FIVE)
    assert len(result['output_records']) == 16
    for row in result['output_records'].values():
        saved, rate = sf.read(row['path'], dtype='float32', always_2d=True)
        assert saved.shape == (frames, 2) and rate == 44100
        assert row['decoded_pcm_sha256'] == s.R.pcm_sha(saved)
        s.R.reprove((Path(row['path']), row['physical'], row['sha256']))
    for proof in result['original_proofs']:
        s.R.reprove(proof)
    assert result['provenance']['quality_acceptance_claimed'] is False


def test_broad_voice_bass_accompaniment_are_bit_exact_and_residuals_stay_separate(tmp_path, monkeypatch):
    s = setup(tmp_path, monkeypatch)
    result = run(s)
    for group, broad in [('vocals', 'vocals'), ('bass', 'bass'), ('melodic', 'other')]:
        assert s.R.pcm_sha(result['kit']['groups'][group]) == s.R.pcm_sha(s.predictions[broad])
    nonkick = sum((result['kit']['drum_heads'][k].astype(np.float64) for k in P.FIVE[1:]),
                  np.zeros(s.original.shape, np.float64))
    assert np.array_equal(result['kit']['groups']['nonkick_percussion'], nonkick)
    assert np.any(result['kit']['residuals']['drum_separation'] != 0)
    assert result['kit']['metadata']['residuals_added_to_named_groups'] is False
    assert result['provenance']['groups_plus_explicit_residuals_max_error'] < 1e-6


def test_real_input_binding_refuses_wrong_hash_and_signedzero_substitution(tmp_path, monkeypatch):
    s = setup(tmp_path, monkeypatch)
    bad = copy.deepcopy(s.row)
    bad['sha256'] = '0'*64
    with pytest.raises(ValueError):
        P.run_inference(s.original, input_record=bad, input_proof=s.proof,
                        admitted=s.admitted, work_root=s.work, started=time.monotonic())
    substituted = s.original.copy()
    substituted[0, 0] = +0.0
    with pytest.raises(ValueError):
        P.run_inference(substituted, input_record=s.row, input_proof=s.proof,
                        admitted=s.admitted, work_root=s.work, started=time.monotonic())
    assert s.counts['broad'] == s.counts['five'] == 0


@pytest.mark.parametrize('defect', ['names', 'dtype', 'shape', 'nonfinite'])
def test_real_five_output_validator_refuses_wrong_heads_or_geometry(defect):
    x = np.zeros((9, 2), np.float32)
    R = SimpleNamespace(pcm_sha=lambda value: __import__('hashlib').sha256(value.tobytes()).hexdigest())

    class Session:
        status = 'ready'
        model_name = 'drumsep-5stem'

        def infer(self, value, **kwargs):
            result = {name: x.copy() for name in P.FIVE}
            if defect == 'names':
                result['ride'] = result.pop('cymbals')
            if defect == 'dtype':
                result['kick'] = result['kick'].astype(np.float64)
            if defect == 'shape':
                result['hh'] = result['hh'][:-1]
            if defect == 'nonfinite':
                result['snare'][1, 1] = np.nan
            return result

    with pytest.raises(ValueError):
        P.infer_five(x, session=Session(), R=R)


def test_five_session_cannot_be_old_six_and_cannot_mutate_owned_input():
    import hashlib
    R = SimpleNamespace(pcm_sha=lambda x: hashlib.sha256(x.tobytes()).hexdigest())
    x = np.zeros((5, 2), np.float32)
    old = SimpleNamespace(status='ready', model_name='drumsep-6stem')
    with pytest.raises(ValueError):
        P.infer_five(x, session=old, R=R)

    class Mutating:
        status = 'ready'
        model_name = 'drumsep-5stem'

        def infer(self, value, **kwargs):
            value[0, 0] = 1.
            return {name: np.zeros_like(value) for name in P.FIVE}

    with pytest.raises(ValueError, match='mutated'):
        P.infer_five(x, session=Mutating(), R=R)
    assert not x.any()


def test_paired_config_and_tensor_only_predicates_keep_five_order_and_no_fallback():
    expected = P.source_pin()['five_config']
    doc = {key: copy.deepcopy(expected[key]) for key in ('audio', 'model', 'inference')}
    doc['training'] = {'instruments': list(P.FIVE), 'target_instrument': None}
    assert P.five_config(doc) == doc
    bad = copy.deepcopy(doc)
    bad['training']['instruments'][-1] = 'ride'
    with pytest.raises(ValueError):
        P.five_config(bad)
    bad = copy.deepcopy(doc)
    bad['inference']['normalize'] = True
    with pytest.raises(ValueError):
        P.five_config(bad)
    array = np.zeros(1, np.float32)
    assert P.tensor_state({'state_dict': {'weight': array}}, lambda v: isinstance(v, np.ndarray))['weight'] is array
    for malformed in ({}, {'weight': object()}, {1: array}, {'state_dict': [array]}):
        with pytest.raises(ValueError):
            P.tensor_state(malformed, lambda v: isinstance(v, np.ndarray))


def test_real_asset_admission_refuses_stale_source_old_schema_extra_assets_and_physical_change(tmp_path, monkeypatch):
    s = setup(tmp_path, monkeypatch)
    assert P.admit_assets(s.R, s.C, s.admitted)['record']['schema'] == P.SCHEMA
    for change in ('source', 'schema', 'extra', 'pin'):
        record = copy.deepcopy(s.admitted['record'])
        if change == 'source':
            record['mdx_source'] = {'head': 'other-source'}
        if change == 'schema':
            record['schema'] = 'bsr-mdx-cascade-original-assets-v1'
        if change == 'extra':
            record['five_assets']['old_six'] = copy.deepcopy(record['five_assets']['checkpoint'])
        if change == 'pin':
            record['five_assets']['checkpoint']['sha256'] = '0'*64
        path = tmp_path/('forged-'+change+'.json')
        s.C.record(path, record)
        proof = s.R.hold({'path': str(path), 'sha256': s.R.sha(path)})
        with pytest.raises(ValueError):
            P.admit_assets(s.R, s.C, {'record': record, 'proof': proof})
    asset = Path(s.admitted['record']['five_assets']['checkpoint']['path'])
    asset.write_bytes(asset.read_bytes()+b'changed')
    with pytest.raises(ValueError):
        P.admit_assets(s.R, s.C, s.admitted)


def test_asset_mutation_during_broad_refuses_before_five(tmp_path, monkeypatch):
    s = setup(tmp_path, monkeypatch)
    original = s.E.broad_forward

    def changed(*args):
        value = original(*args)
        path = Path(s.admitted['record']['five_assets']['config']['path'])
        path.write_bytes(path.read_bytes()+b' ')
        return value

    s.E.broad_forward = changed
    with pytest.raises(ValueError):
        run(s)
    assert s.counts['broad'] == 1 and s.counts['five'] == 0
    assert not (s.work/'five-raw-inference/INFERENCE.json').exists()


def test_model_source_change_refuses_instead_of_claiming_raw_completion(tmp_path, monkeypatch):
    s = setup(tmp_path, monkeypatch)
    original = s.E.broad_forward

    def changed(*args):
        value = original(*args)
        s.C.upstream_inventory = lambda: {'head': 'replaced-mdx-source'}
        return value

    s.E.broad_forward = changed
    with pytest.raises(ValueError, match='source changed'):
        run(s)
    assert s.counts['five'] == 0


def test_terminal_callback_output_mutation_revokes_only_owned_inference_record(tmp_path, monkeypatch):
    s = setup(tmp_path, monkeypatch)
    original_record = s.C.record

    def record(path, value):
        original_record(path, value)
        if Path(path).name == 'INFERENCE.json':
            target = Path(value['output_records']['group-kick']['path'])
            target.write_bytes(target.read_bytes()+b'changed')

    s.C.record = record
    with pytest.raises(ValueError):
        run(s)
    assert not (s.work/'five-raw-inference/INFERENCE.json').exists()
    assert (s.work/'five-raw-inference/group-kick.wav').is_file()


def test_source_helper_mutation_is_detected_before_import_or_model_calls(tmp_path, monkeypatch):
    import hashlib
    path = tmp_path/'helper.py'
    path.write_bytes(b'changed')
    expected = b'original'
    monkeypatch.setattr(P, 'REPO', tmp_path)
    monkeypatch.setattr(P, 'source_pin', lambda: {'helper_files': {
        'helper.py': {'bytes': len(expected), 'sha256': hashlib.sha256(expected).hexdigest()}}})
    with pytest.raises(ValueError, match='helper pin'):
        P.helpers()


def test_raw_API_has_no_gold_or_pass_inputs_and_original_deadline_is_not_restarted(tmp_path, monkeypatch):
    assert list(inspect.signature(P.run_inference).parameters) == [
        'original', 'input_record', 'input_proof', 'admitted', 'work_root', 'started']
    s = setup(tmp_path, monkeypatch)
    for start, error in [(time.monotonic()-901, TimeoutError), (time.monotonic()+1000, ValueError)]:
        with pytest.raises(error):
            P.run_inference(s.original, input_record=s.row, input_proof=s.proof,
                            admitted=s.admitted, work_root=s.work, started=start)
    with pytest.raises(TypeError):
        P.run_inference(s.original, gold={}, input_record=s.row, input_proof=s.proof,
                        admitted=s.admitted, work_root=s.work, started=time.monotonic())
    assert s.counts['broad'] == s.counts['five'] == 0
