"""Six cloud-only controls. No publisher weights or private recordings required."""
from collections import OrderedDict
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf
import torch

HERE = Path(__file__).resolve().parent


def load():
    spec = importlib.util.spec_from_file_location('independent_demixed_control', HERE / 'diagnose_demixed.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_streamed_features_match_whole_publisher_math_and_complex_stereo_cancellation(tmp_path, monkeypatch):
    import librosa
    D = load()
    monkeypatch.setattr(D, 'FEATURE_CHUNK', 2)
    frames = 5 * 1024 + 123
    t = np.arange(frames) / D.RATE
    files, arrays = {}, {}
    for index, role in enumerate(D.STEMS):
        left = (.1 * np.sin(2 * np.pi * (170 + 83 * index) * t)).astype(np.float32)
        right = (-left if role == 'vocals' else .6 * left).astype(np.float32)
        data = np.column_stack((left, right))
        path = tmp_path / (role + '.wav')
        sf.write(path, data, D.RATE, subtype='FLOAT')
        files[role], arrays[role] = path, data
    root = tmp_path / 'features'
    root.mkdir()
    before = {role: D.identity(path) for role, path in files.items()}
    calls = []
    report = D.stream_features(files, frames, root, lambda: calls.append(True))
    actual = np.load(root / 'features.npy', allow_pickle=False)
    bank = librosa.filters.mel(sr=44100, n_fft=4096, n_mels=128, fmin=30, fmax=11000,
                              htk=False, norm='slaney', dtype=np.float32)
    expected = []
    maxima = []
    for roles in D.STREAMS:
        signal = sum((arrays[role].astype(np.float64) for role in roles), np.zeros((frames, 2)))
        padded = np.pad(signal, ((4096, 4096), (0, 0)), mode='constant')
        spectra = [librosa.stft(padded[:, c], n_fft=4096, hop_length=1024,
                   win_length=4096, window='hann', center=False) for c in range(2)]
        power = bank @ (np.abs((spectra[0] + spectra[1]) / 2) ** 2)
        maxima.append(float(np.max(power)))
        expected.append(librosa.power_to_db(power, ref=np.max, amin=1e-10, top_db=80).T)
    np.testing.assert_allclose(actual, np.asarray(expected, dtype=np.float32), rtol=0, atol=2e-5)
    assert report['shape'] == [5, (frames + 4096) // 1024 + 1, 128]
    np.testing.assert_allclose(report['per_stream_full_track_power_maxima'], maxima, rtol=1e-12, atol=1e-12)
    assert np.count_nonzero(actual[0]) == 0  # Anti-phase vocals cancel before magnitude.
    assert len(calls) > 5 and before == {role: D.identity(path) for role, path in files.items()}
    assert report['clock']['publisher_activation_native_frame'] == 'k*1024'
    assert report['clock']['physical_STFT_window_center_native_frame'] == 'k*1024-2048'
    assert report['clock']['output_offset_correction_applied'] is False
    assert report['separator_distribution_matches_training'] is False


def test_threshold_hypothesis_retains_raw_output_and_does_not_force_spacing_or_meter():
    D = load()
    values = np.zeros((32, 2), dtype=np.float32)
    beats = [2, 7, 13, 20, 27]
    values[beats, 0] = .9
    values[[3, 10, 20, 30], 1] = .8
    original = values.copy()
    result = D.peak_hypothesis(values, 28 * 1024)
    np.testing.assert_array_equal(original, values)
    assert result['beats_seconds'] == [x * 1024 / 44100 for x in beats]
    assert result['downbeats_seconds'] == [x * 1024 / 44100 for x in (2, 20)]
    assert result['raw_downbeat_association_ledger'] == [
        {'raw_downbeat_index': 3, 'nearest_actual_beat_peak_index': 2, 'distance_frames': 1, 'associated': True},
        {'raw_downbeat_index': 10, 'nearest_actual_beat_peak_index': 7, 'distance_frames': 3, 'associated': False},
        {'raw_downbeat_index': 20, 'nearest_actual_beat_peak_index': 20, 'distance_frames': 0, 'associated': True}]
    assert result['meter_or_regular_spacing_enforced'] is False and result['musical_accuracy_established'] is False
    for invalid in (values.astype(np.float64), values[:, :1], np.full_like(values, np.nan), values + 1.):
        with pytest.raises(ValueError, match='demixed_probabilities_invalid'):
            D.peak_hypothesis(invalid, 28 * 1024)


def test_fixed_checkpoint_download_blob_binding_and_failed_partial_cleanup(tmp_path, monkeypatch):
    D = load()
    assert D.COMMIT == '063667fc9e4e11507f9d76dc1154d9db953a85eb'
    assert D.CHECKPOINT_BYTES == 37235863 and D.CHECKPOINT_BLOB == '51a63b49cddfd4b295982cb6d6c80454754725a0'
    assert D.CHECKPOINT_URL.endswith('/063667fc9e4e11507f9d76dc1154d9db953a85eb/checkpoint/fold_0_trf_param.pt')
    content = b'bounded synthetic checkpoint only'
    monkeypatch.setattr(D, 'CHECKPOINT_BYTES', len(content))
    monkeypatch.setattr(D, 'CHECKPOINT_BLOB', hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest())
    mode = {'kind': 'valid'}
    requests = []
    class Response(io.BytesIO):
        status = 200
        def __init__(self):
            super().__init__(content if mode['kind'] != 'corrupt' else content[:-1] + b'X')
            self.headers = {'Content-Length': str(len(content)), 'Content-Encoding': 'identity'}
            if mode['kind'] == 'length': self.headers['Content-Length'] = '1'
            if mode['kind'] == 'encoding': self.headers['Content-Encoding'] = 'gzip'
            if mode['kind'] == 'status': self.status = 206
        def geturl(self): return D.CHECKPOINT_URL if mode['kind'] != 'redirect' else 'https://other.invalid/file'
    def opener(handler):
        assert handler.redirect_request(None, None, 302, '', {}, 'https://other.invalid') is None
        def open_request(request, *, timeout):
            assert request.full_url == D.CHECKPOINT_URL and request.get_method() == 'GET' and timeout == 30
            assert not any(key.lower() == 'authorization' for key in request.headers)
            requests.append(request)
            return Response()
        return SimpleNamespace(open=open_request)
    monkeypatch.setattr(D.urllib.request, 'build_opener', opener)
    valid = tmp_path / 'valid.pt'
    result = D.install_checkpoint(valid)
    assert result['sha256'] == hashlib.sha256(content).hexdigest() and valid.read_bytes() == content
    assert result['publisher_SHA256_available'] is False and len(requests) == 1
    for kind in ('corrupt', 'length', 'encoding', 'status', 'redirect'):
        mode['kind'] = kind
        path = tmp_path / (kind + '.pt')
        with pytest.raises(ValueError): D.install_checkpoint(path)
        assert not path.exists()
    before = valid.read_bytes()
    with pytest.raises(ValueError, match='destination_exists'): D.install_checkpoint(valid)
    assert valid.read_bytes() == before


def test_official_loader_requires_weights_only_strict_state_and_preserves_alias(monkeypatch):
    from collections import UserDict
    D = load()
    monkeypatch.delitem(sys.modules, 'DilatedTransformerLayer', raising=False)
    monkeypatch.setattr(D, 'vendor_evidence', lambda: {})
    calls = []
    class Model:
        def __init__(self, **kwargs): calls.append(('architecture', kwargs))
        def load_state_dict(self, state, *, strict): calls.append(('state', state, strict))
        def to(self, device): calls.append(('device', device)); return self
        def eval(self): calls.append(('eval',)); return self
    class Loader:
        def exec_module(self, module): module.Demixed_DilatedTransformerModel = Model
    spec = SimpleNamespace(loader=Loader())
    monkeypatch.setattr(D.importlib.util, 'spec_from_file_location', lambda *args, **kwargs: spec)
    monkeypatch.setattr(D.importlib.util, 'module_from_spec', lambda value: SimpleNamespace())
    value = None
    restricted_failure = False
    def safe_load(path, **kwargs):
        calls.append(('load', path, kwargs))
        assert kwargs == {'map_location': 'cpu', 'weights_only': True}
        if restricted_failure:
            raise ValueError('synthetic_restricted_loader_refusal')
        return value
    monkeypatch.setattr(torch, 'load', safe_load)
    for outer in (dict, OrderedDict):
        for inner in (dict, OrderedDict):
            state = inner([('weight', torch.zeros(1))])
            value = outer([('state_dict', state)])
            previous = len(calls)
            D.load_model('synthetic.pt')
            current = calls[previous:]
            assert current[0] == ('architecture', {'attn_len': 5, 'instr': 5, 'ntoken': 2, 'dmodel': 256,
                'nhead': 8, 'd_hid': 1024, 'nlayers': 9, 'norm_first': True, 'dropout': .1})
            assert current[1] == ('load', 'synthetic.pt', {'map_location': 'cpu', 'weights_only': True})
            assert current[2][0] == 'state' and current[2][1] is state and current[2][2] is True
            assert current[-2:] == [('device', 'cpu'), ('eval',)]
            assert 'DilatedTransformerLayer' not in sys.modules
    class DictSubclass(dict): pass
    class OrderedDictSubclass(OrderedDict): pass
    valid = OrderedDict([('weight', torch.zeros(1))])
    invalid = (
        [('state_dict', valid)], UserDict({'state_dict': valid}),
        DictSubclass(state_dict=valid), OrderedDictSubclass([('state_dict', valid)]),
        {'state_dict': UserDict(valid)}, {'state_dict': DictSubclass(valid)},
        {'state_dict': []}, {'state_dict': {}},
        {'state_dict': {'weight': 'non_tensor'}},
        OrderedDict([('state_dict', OrderedDict([('weight', torch.full((1,), float('nan')))]))]),
        {'state_dict': {1: torch.zeros(1)}},
    )
    for value in invalid:
        before_loads = sum(x[0] == 'load' for x in calls)
        before_states = sum(x[0] == 'state' for x in calls)
        with pytest.raises(ValueError, match='^demixed_checkpoint_state_dictionary_invalid$'):
            D.load_model('synthetic.pt')
        assert sum(x[0] == 'load' for x in calls) == before_loads + 1
        assert sum(x[0] == 'state' for x in calls) == before_states
        assert 'DilatedTransformerLayer' not in sys.modules
    restricted_failure = True
    before_loads = sum(x[0] == 'load' for x in calls)
    with pytest.raises(ValueError, match='^synthetic_restricted_loader_refusal$'):
        D.load_model('synthetic.pt')
    assert sum(x[0] == 'load' for x in calls) == before_loads + 1  # No unsafe retry.
    monkeypatch.setitem(sys.modules, 'DilatedTransformerLayer', SimpleNamespace())
    count = len(calls)
    with pytest.raises(ValueError, match='alias_already_owned'): D.load_model('synthetic.pt')
    assert len(calls) == count


def test_windowed_forward_uses_full_dependency_context_without_synthetic_feature_edges():
    D = load()
    total = 2 * D.CORE + D.CONTEXT + 101
    features = np.zeros((5, total, 128), dtype=np.float32)
    signal = np.linspace(-1, 1, total, dtype=np.float32)
    features[0, :, 0] = signal
    before = hashlib.sha256(features.tobytes()).hexdigest()
    calls = []
    class RelativeModel:
        def __call__(self, data):
            calls.append(data.shape)
            x = data[0, 0, :, 0]
            left = torch.nn.functional.pad(x, (D.CONTEXT, 0))[:len(x)]
            right = torch.nn.functional.pad(x, (0, D.CONTEXT))[D.CONTEXT:D.CONTEXT + len(x)]
            return torch.stack((x + left, x + right), dim=-1)[None], torch.tensor(float('nan'))
    raw, report = D.forward_windows(RelativeModel(), features, lambda: None)
    left = np.pad(signal, (D.CONTEXT, 0))[:total]
    right = np.pad(signal, (0, D.CONTEXT))[D.CONTEXT:D.CONTEXT + total]
    np.testing.assert_array_equal(raw, np.column_stack((signal + left, signal + right)))
    assert hashlib.sha256(features.tobytes()).hexdigest() == before
    assert report['forward_windows'][0]['input_start'] == 0
    assert report['forward_windows'][-1]['input_end'] == total
    assert all(shape[0] == 1 and shape[1] == 5 and shape[2] <= D.CORE + 2 * D.CONTEXT for shape in calls)
    assert report['bitwise_full_song_forward_equivalence_verified'] is False
    assert report['auxiliary_global_tempo_head_discarded'] is True
    class Broken:
        def __call__(self, data): return torch.zeros((1, 1, 2)), None
    with pytest.raises(ValueError, match='model_output_invalid'): D.forward_windows(Broken(), features, lambda: None)


def test_connected_diagnostic_source_joins_reference_refusal_retention_deadline_and_cleanup(tmp_path, monkeypatch):
    D = load()
    for name in ('GH_TOKEN', 'GITHUB_TOKEN', 'MVSEP_API_KEY'): monkeypatch.delenv(name, raising=False)
    artifact = tmp_path / 'artifact'; artifact.mkdir()
    pins = tmp_path / 'pins.json'
    pins.write_text(json.dumps({'schema': 'playlist24-original-source-pins-v1', 'files':
        [{'order': i, 'bytes': 3, 'sha256': 'a' * 64} for i in range(1, 31)]}))
    mode, now, record = {'name': 'positive'}, [0.], {'cleanup': [], 'restored': []}
    reference = tmp_path / 'reference-GRID.json'
    monkeypatch.setattr(D.time, 'monotonic', lambda: now[0])
    monkeypatch.setattr(D.shutil, 'disk_usage', lambda path: SimpleNamespace(free=4 * 1024**3))
    def restore(artifact_root, root, **kwargs):
        assert kwargs == {'order': 12, 'expected_source_sha256': 'a' * 64, 'expected_source_bytes': 3}
        record['restored'].append(True); root.mkdir(); return root / 'manifest.json', {}
    def normalize(manifest, common):
        common.mkdir(); files, rows = {}, {}
        for role in D.STEMS:
            path = common / (role + '.wav')
            rate = 48000 if mode['name'] == 'native' and role == 'drums' else 44100
            sf.write(path, np.zeros((88200, 2), dtype=np.float32), rate, subtype='FLOAT')
            file_id = D.identity(path)
            files[role] = {'path': str(path), **file_id}; rows[role] = {'output_identity': file_id}
        (common / 'PRIVATE-COMMON-STEMS.json').write_text(json.dumps({'schema': 'playlist24-private-common-stems-v1', 'order': 12, 'files': files}))
        result = {'common_frames': 88200, 'sample_rate_hz': 44100, 'channels': 2, 'files': rows}
        (common / 'NORMALIZATION-RESULT.json').write_text(json.dumps(result))
        grid = {'status': 'estimated', 'sample_rate_hz': 44100, 'source_sha256': files['source']['sha256'],
                'beats_per_bar': 4, 'beat_frames': [0, 44100], 'downbeat_frames': [0, 44100],
                'downbeat_indices': [0, 1], 'reference_marker': True}
        if mode['name'] == 'reference_sha': grid['source_sha256'] = 'f' * 64
        if mode['name'] == 'reference_rate': grid['sample_rate_hz'] = 48000
        if mode['name'] == 'reference_range': grid['beat_frames'] = [0, 88200]
        reference.write_text(json.dumps(grid))
        if mode['name'] == 'deadline': now[0] = 600.
        return result
    def cleanup(root):
        record['cleanup'].append(root)
        for path in (root / 'analysis/common').glob('*.wav'): path.unlink()
        return ['seven_owned_files']
    def select(vocals, grid, *, diagnostic_sink=None):
        record.setdefault('cue_calls', []).append(grid.get('reference_marker', False))
        if grid.get('reference_marker') and mode['name'] == 'reference_tamper':
            reference.write_bytes(reference.read_bytes() + b'\n')
        diagnostic_sink({'schema': 'playlist24-vocal-guard-refusal-diagnostics-v1', 'activity_window_runs': [[0, 3]]})
        raise ValueError('earlier_sustained_voice_precedes_supported_local_cue')
    def grid(report, sha, frames, *, grid_policy):
        return {'status': 'estimated', 'sample_rate_hz': 44100, 'source_sha256': sha,
                'beats_per_bar': 4, 'beat_frames': [0, 44100], 'downbeat_frames': [0, 44100]}
    modules = {'launch': SimpleNamespace(restore_saved_stems=restore), 'normalize': SimpleNamespace(normalize=normalize),
        'batch_render': SimpleNamespace(cleanup_owned_intermediates=cleanup),
        'runner': SimpleNamespace(select_vocal_cue=select, grid_from_rhythm=grid)}
    for module in modules.values(): module.__file__ = D.__file__
    monkeypatch.setattr(D, 'local', lambda name: modules[name])
    monkeypatch.setattr(D, 'checkpoint_evidence', lambda path: {'bytes': 1, 'sha256': 'b' * 64})
    monkeypatch.setattr(D, 'vendor_evidence', lambda: {})
    monkeypatch.setattr(D, 'load_model', lambda path: object())
    def features(files, frames, root, remaining):
        for name in ('feature-power.npy', 'features.npy'):
            with (root / name).open('xb') as stream: np.save(stream, np.zeros((5, 8, 128), dtype=np.float32), allow_pickle=False)
        return {'clock': {'publisher_activation_native_frame': 'k*1024'}}
    def forward(model, features, remaining):
        if mode['name'] == 'mutation':
            path = current[0] / 'analysis/common/other.wav'; path.write_bytes(path.read_bytes() + b'changed')
        return np.zeros((8, 2), dtype=np.float32), {'forward_windows': []}
    monkeypatch.setattr(D, 'stream_features', features)
    monkeypatch.setattr(D, 'forward_windows', forward)
    current = [None]
    scenes = (('positive', None), ('native', 'admission'), ('mutation', 'final_identity_checks'),
              ('deadline', 'shared_deadline'), ('reference_sha', 'cue_hypotheses'),
              ('reference_rate', 'cue_hypotheses'), ('reference_range', 'cue_hypotheses'),
              ('reference_tamper', 'cue_hypotheses'))
    for name, expected_phase in scenes:
        mode['name'], now[0] = name, 0.
        record['cue_calls'] = []
        root = tmp_path / name; current[0] = root
        result = D.diagnose_case(artifact, pins, root, order=12, checkpoint=tmp_path / 'no-private-weights', reference_grid=reference)
        assert root in record['cleanup'] and not list((root / 'analysis/common').glob('*.wav'))
        assert not (root / 'feature-power.npy').exists() and not (root / 'features.npy').exists()
        assert json.loads((root / 'DEMIXED-RESULT.json').read_bytes()) == result
        if expected_phase is None:
            assert result['status'] == 'demixed_diagnostic_complete' and result['audio_exports'] == 0
            cue = json.loads((root / 'DEMIXED-local_observed-CUE.json').read_bytes())
            assert cue['reason_code'] == 'earlier_sustained_voice_precedes_supported_local_cue'
            assert cue['refusal_diagnostics'][0]['activity_window_runs'] == [[0, 3]]
            assert (root / 'RAW-LOGITS.npy').exists() and (root / 'PROBABILITIES.npy').exists()
            comparison = json.loads((root / 'CUE-COMPARISON.json').read_bytes())
            assert comparison['reference_retained_final0']['grid_file_identity'] == D.identity(reference)
            assert record['cue_calls'] == [False, False, True]
            assert json.loads((root / 'REFERENCE-CUE.json').read_bytes())['reason_code'] == cue['reason_code']
            versions = json.loads((root / 'POSTERIOR.json').read_bytes())['installed_dependency_versions']
            assert set(versions) == {'librosa', 'numpy', 'scipy', 'soundfile', 'torch'}
        else:
            assert result['status'] == 'demixed_diagnostic_failed' and result['failed_phase'] == expected_phase
            assert 'reason' not in result and result['private_exception_content_copied'] is False
            if name in ('reference_sha', 'reference_rate', 'reference_range'):
                assert record['cue_calls'] == [False, False] and not (root / 'REFERENCE-CUE.json').exists()
            if name == 'reference_tamper':
                assert record['cue_calls'] == [False, False, True] and (root / 'REFERENCE-CUE.json').exists()
                assert not (root / 'CUE-COMPARISON.json').exists()
    assert len(record['restored']) == len(scenes)
    outside = tmp_path / 'unrelated'
    outside.mkdir()
    leaf = outside / 'features.npy'
    leaf.write_bytes(b'preserve unrelated scratch')
    alias = tmp_path / 'root-alias'
    alias.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match='scratch_root_invalid'): D.cleanup_scratch(alias)
    assert leaf.read_bytes() == b'preserve unrelated scratch'
