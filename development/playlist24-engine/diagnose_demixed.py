"""Offline demixed-model diagnostic. No renderer, provider call or default change."""
import argparse
from collections import OrderedDict
from contextlib import contextmanager
import gc
import hashlib
import importlib.metadata
import importlib.util
import inspect
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import time
import urllib.request

RATE, FFT, HOP, MEL = 44100, 4096, 1024, 128
ORDERS = (12, 17)
STEMS = ('source', 'vocals', 'drums', 'bass', 'piano', 'guitar', 'other')
STREAMS = (('vocals',), ('piano',), ('drums',), ('bass',), ('other', 'guitar'))
CONTEXT, CORE, FEATURE_CHUNK = 2047, 1024, 256
CHECKPOINT_BYTES = 37235863
CHECKPOINT_BLOB = '51a63b49cddfd4b295982cb6d6c80454754725a0'
COMMIT = '063667fc9e4e11507f9d76dc1154d9db953a85eb'
CHECKPOINT_URL = ('https://raw.githubusercontent.com/zhaojw1998/Beat-Transformer/'
                  + COMMIT + '/checkpoint/fold_0_trf_param.pt')
VENDOR = Path(__file__).with_name('vendor') / 'beat_transformer'
VENDOR_PINS = {
    'DilatedTransformer.py': (6190, '6aa1a1fcb2cd2ffa485ec49d1b1f87cd0bfce600e99f77b27852d1f18351a087'),
    'DilatedTransformerLayer.py': (7782, '0b01df2119b9da060808f2f75bb08390b7ef8613e33a75ac9e90d331c594722c'),
    'LICENSE': (1069, '00d28f59df6ede4917be18e57a60cef4ad97a844401037b01961f94cace98cfe'),
}
SAFE_REASONS = frozenset({
    'unsupported_or_inconsistent_observed_meter', 'local_observed_supported_meter_ambiguous',
    'local_observed_no_supported_four_bar_run', 'local_observed_event_geometry_invalid',
    'no_supported_sustained_vocal_activity', 'earlier_sustained_voice_precedes_supported_local_cue',
    'no_four_bar_sustained_vocal_cue', 'rhythm_events_invalid', 'downbeat_not_observed_on_beat',
    'downbeat_indices_invalid', 'rhythm_native_event_collision',
})


def identity(path):
    path = Path(path)
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'bytes': path.stat().st_size, 'sha256': digest}


def save(path, value):
    with Path(path).open('x', encoding='utf8', newline='\n') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def local(name):
    path = Path(__file__).with_name(name + '.py')
    spec = importlib.util.spec_from_file_location('demixed_diagnostic_' + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextmanager
def offline():
    connect, connect_ex = socket.socket.connect, socket.socket.connect_ex
    def guard(method):
        def call(sock, *args, **kwargs):
            if sock.family in (socket.AF_INET, socket.AF_INET6):
                raise ValueError('demixed_network_forbidden')
            return method(sock, *args, **kwargs)
        return call
    socket.socket.connect, socket.socket.connect_ex = guard(connect), guard(connect_ex)
    try:
        yield
    finally:
        socket.socket.connect, socket.socket.connect_ex = connect, connect_ex


def checkpoint_evidence(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != CHECKPOINT_BYTES:
        raise ValueError('demixed_checkpoint_size_or_type_invalid')
    git = hashlib.sha1(b'blob ' + str(CHECKPOINT_BYTES).encode('ascii') + b'\0')
    sha = hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b''):
            git.update(part)
            sha.update(part)
    if git.hexdigest() != CHECKPOINT_BLOB:
        raise ValueError('demixed_checkpoint_Git_blob_invalid')
    return {'bytes': CHECKPOINT_BYTES, 'sha256': sha.hexdigest(), 'git_blob_sha1': git.hexdigest(),
            'publisher_SHA256_available': False, 'immutable_publisher_commit': COMMIT}


def install_checkpoint(destination):
    """Cloud-only explicit acquisition. No auth, redirect, unsafe loader or retry."""
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    destination = Path(destination).absolute()
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() or destination.is_symlink():
        raise ValueError('demixed_checkpoint_destination_exists')
    started = time.monotonic()
    try:
        request = urllib.request.Request(CHECKPOINT_URL, headers={'User-Agent': 'DJAI-demixed-diagnostic'})
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
            if (response.status != 200 or response.geturl() != CHECKPOINT_URL
                    or response.headers.get('Content-Length') != str(CHECKPOINT_BYTES)
                    or response.headers.get('Content-Encoding', 'identity') != 'identity'):
                raise ValueError('demixed_checkpoint_HTTP_contract_invalid')
            with destination.open('xb') as output:
                size = 0
                while True:
                    if time.monotonic() - started >= 600:
                        raise ValueError('demixed_checkpoint_deadline_exhausted')
                    part = response.read(min(65536, CHECKPOINT_BYTES + 1 - size))
                    if not part:
                        break
                    size += len(part)
                    if size > CHECKPOINT_BYTES:
                        raise ValueError('demixed_checkpoint_exceeds_bound')
                    output.write(part)
        evidence = checkpoint_evidence(destination)
        destination.chmod(0o400)
        return evidence
    except Exception:
        if destination.is_file() and not destination.is_symlink():
            destination.unlink()
        raise


def vendor_evidence():
    result = {}
    for name, (size, sha) in VENDOR_PINS.items():
        path = VENDOR / name
        if path.is_symlink() or identity(path) != {'bytes': size, 'sha256': sha}:
            raise ValueError('demixed_vendor_source_invalid')
        result[name] = identity(path)
    return result


def load_model(checkpoint):
    import torch
    vendor_evidence()
    name = 'DilatedTransformerLayer'
    previous = sys.modules.get(name)
    if previous is not None:
        raise ValueError('demixed_vendor_alias_already_owned')
    try:
        layer_spec = importlib.util.spec_from_file_location(name, VENDOR / (name + '.py'))
        layer = importlib.util.module_from_spec(layer_spec)
        sys.modules[name] = layer
        layer_spec.loader.exec_module(layer)
        spec = importlib.util.spec_from_file_location('demixed_official_model', VENDOR / 'DilatedTransformer.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    # Preserve all trained architecture details, including the published head6 key quirk.
    model = module.Demixed_DilatedTransformerModel(attn_len=5, instr=5, ntoken=2,
        dmodel=256, nhead=8, d_hid=1024, nlayers=9, norm_first=True, dropout=.1)
    value = torch.load(str(checkpoint), map_location='cpu', weights_only=True)
    if (type(value) not in (dict, OrderedDict) or type(value.get('state_dict')) not in (dict, OrderedDict)
            or not value['state_dict'] or any(type(k) is not str or not isinstance(v, torch.Tensor)
            or not torch.isfinite(v).all() for k, v in value['state_dict'].items())):
        raise ValueError('demixed_checkpoint_state_dictionary_invalid')
    model.load_state_dict(value['state_dict'], strict=True)
    return model.to('cpu').eval()


def measure_pcm(path, frames, remaining):
    import numpy as np
    import soundfile as sf
    digest = hashlib.sha256()
    with sf.SoundFile(path) as stream:
        if (stream.samplerate != RATE or stream.channels != 2 or len(stream) != frames
                or stream.subtype != 'FLOAT'):
            raise ValueError('demixed_native_geometry_invalid')
        count = 0
        while True:
            remaining()
            block = stream.read(65536, dtype='float32', always_2d=True)
            if not len(block):
                break
            if not np.isfinite(block).all():
                raise ValueError('demixed_nonfinite_PCM')
            count += len(block)
            digest.update(np.asarray(block, dtype='<f4').tobytes())
    if count != frames:
        raise ValueError('demixed_PCM_EOF_changed')
    return {'frames': frames, 'sample_rate_hz': RATE, 'channels': 2,
            'float32_PCM_sha256': digest.hexdigest(), 'whole_original_common_EOF_measured': True}


def stream_features(files, frames, root, remaining):
    """Spleeter-v2.3 comparator math, bounded full-track per-stem normalization."""
    import librosa
    import numpy as np
    import soundfile as sf
    root = Path(root)
    count = (frames + FFT) // HOP + 1
    power = np.lib.format.open_memmap(root / 'feature-power.npy', mode='w+', dtype='float64', shape=(5, count, MEL))
    bank = librosa.filters.mel(sr=RATE, n_fft=FFT, n_mels=MEL, fmin=30, fmax=11000,
                              htk=False, norm='slaney', dtype=np.float32)
    maxima = []
    for instrument, roles in enumerate(STREAMS):
        handles = [sf.SoundFile(files[role]) for role in roles]
        maximum = 0.
        try:
            for start in range(0, count, FEATURE_CHUNK):
                remaining()
                n = min(FEATURE_CHUNK, count - start)
                first = start * HOP - FFT
                stop = first + (n - 1) * HOP + FFT
                # Spleeter's explicit N zero pad on both sides promotes to float64.
                block = np.zeros(((n - 1) * HOP + FFT, 2), dtype=np.float64)
                lo, hi = max(0, first), min(frames, stop)
                if hi > lo:
                    for handle in handles:
                        handle.seek(lo)
                        data = handle.read(hi - lo, dtype='float32', always_2d=True)
                        if len(data) != hi - lo or not np.isfinite(data).all():
                            raise ValueError('demixed_feature_source_read_invalid')
                        block[lo - first:hi - first] += data
                left = librosa.stft(block[:, 0], n_fft=FFT, hop_length=HOP,
                                    win_length=FFT, window='hann', center=False)
                right = librosa.stft(block[:, 1], n_fft=FFT, hop_length=HOP,
                                     win_length=FFT, window='hann', center=False)
                spectrum = (left + right) / 2
                mel = (bank @ (np.abs(spectrum) ** 2)).T
                if mel.shape != (n, MEL) or not np.isfinite(mel).all() or np.any(mel < 0):
                    raise ValueError('demixed_mel_geometry_or_values_invalid')
                power[instrument, start:start + n] = mel
                maximum = max(maximum, float(np.max(mel)))
        finally:
            for handle in handles:
                handle.close()
        maxima.append(maximum)
    power.flush()
    features = np.lib.format.open_memmap(root / 'features.npy', mode='w+', dtype='float32', shape=power.shape)
    for instrument, maximum in enumerate(maxima):
        ref = 10 * np.log10(max(1e-10, maximum))
        for start in range(0, count, FEATURE_CHUNK):
            remaining()
            db = 10 * np.log10(np.maximum(1e-10, power[instrument, start:start + FEATURE_CHUNK])) - ref
            features[instrument, start:start + FEATURE_CHUNK] = np.maximum(db, -80.).astype(np.float32)
    features.flush()
    del power, features
    return {'shape': [5, count, MEL], 'sample_rate_hz': RATE, 'FFT': FFT, 'hop': HOP,
        'periodic_Hann': True, 'explicit_zero_pad_each_side': FFT, 'center_argument': False,
        'complex_stereo_mean_before_magnitude_squared': True,
        'stream_roles': [list(x) for x in STREAMS], 'per_stream_full_track_power_maxima': maxima,
        'power_to_db': {'ref': 'each_full_stem_max', 'amin': 1e-10, 'top_db': 80},
        'features_identity': identity(root / 'features.npy'),
        'clock': {'publisher_activation_native_frame': 'k*1024',
                  'physical_STFT_window_center_native_frame': 'k*1024-2048',
                  'output_offset_correction_applied': False,
                  'publisher_annotations_quantized_directly_at_fps': RATE / HOP},
        'separator_distribution_matches_training': False,
        'original_training_dependency_version_pinned_by_publisher': False}


def forward_windows(model, features, remaining):
    import numpy as np
    import torch
    if (features.dtype != np.float32 or features.ndim != 3 or features.shape[0] != 5
            or features.shape[2] != MEL or not 5 <= features.shape[1] <= (600 * RATE + FFT) // HOP + 1):
        raise ValueError('demixed_feature_tensor_invalid')
    raw = np.empty((features.shape[1], 2), dtype=np.float32)
    windows = []
    with torch.inference_mode():
        for start in range(0, len(raw), CORE):
            remaining()
            end = min(start + CORE, len(raw))
            lo, hi = max(0, start - CONTEXT), min(len(raw), end + CONTEXT)
            data = np.array(features[:, lo:hi], dtype=np.float32, copy=True)
            if not np.isfinite(data).all():
                raise ValueError('demixed_nonfinite_features')
            prediction, auxiliary_tempo = model(torch.from_numpy(data[None]))
            if (tuple(prediction.shape) != (1, hi - lo, 2)
                    or not torch.isfinite(prediction).all()):
                raise ValueError('demixed_model_output_invalid')
            raw[start:end] = prediction[0, start - lo:end - lo].cpu().numpy()
            windows.append({'core_start': start, 'core_end': end, 'input_start': lo, 'input_end': hi})
            del prediction, auxiliary_tempo, data
            remaining()
    return raw, {'forward_windows': windows, 'core_frames': CORE, 'context_frames': CONTEXT,
                 'dependency_radius_derivation': '4*(2**9-1)+CNN3=2047',
                 'inference_method_used': False, 'auxiliary_global_tempo_head_discarded': True,
                 'bitwise_full_song_forward_equivalence_verified': False}


def peak_hypothesis(probabilities, frames):
    import numpy as np
    from scipy.signal import find_peaks
    if (probabilities.dtype != np.float32 or probabilities.ndim != 2 or probabilities.shape[1] != 2
            or not np.isfinite(probabilities).all() or np.any((probabilities < 0) | (probabilities > 1))):
        raise ValueError('demixed_probabilities_invalid')
    beat = find_peaks(probabilities[:, 0], height=.5)[0]
    down = find_peaks(probabilities[:, 1], height=.5)[0]
    beat = beat[(beat * HOP >= 0) & (beat * HOP < frames)]
    ledger, associated = [], set()
    for index in down:
        if index * HOP >= frames or not len(beat):
            continue
        nearest = int(beat[int(np.argmin(np.abs(beat - index)))])
        supported = abs(nearest - int(index)) <= 2
        ledger.append({'raw_downbeat_index': int(index), 'nearest_actual_beat_peak_index': nearest,
                       'distance_frames': abs(nearest - int(index)), 'associated': supported})
        if supported:
            associated.add(nearest)
    return {'beats_seconds': (beat * HOP / RATE).tolist(),
            'downbeats_seconds': [x * HOP / RATE for x in sorted(associated)],
            'raw_downbeat_association_ledger': ledger, 'probability_threshold': .5,
            'maximum_association_feature_frames': 2,
            'method': 'demixed_independent_local_probability_peaks_with_explicit_2frame_downbeat_association',
            'meter_or_regular_spacing_enforced': False, 'musical_accuracy_established': False}


def cue_comparison(renderer, vocals, grid, root, label):
    evidence = []
    outcome = {'grid': grid, 'musical_acceptance': False}
    try:
        outcome['cue'] = renderer.select_vocal_cue(vocals, grid, diagnostic_sink=evidence.append)
        outcome['status'] = 'cue_estimate_returned_not_accepted'
    except ValueError as error:
        outcome['status'] = 'cue_estimator_refused'
        outcome['reason_code'] = error.args[0] if len(error.args) == 1 and type(error.args[0]) is str and error.args[0] in SAFE_REASONS else None
        outcome['exception_type'] = type(error).__name__
    outcome['refusal_diagnostics'] = evidence
    save(Path(root) / (label + '-CUE.json'), outcome)
    return {'status': outcome['status'], 'report_identity': identity(Path(root) / (label + '-CUE.json'))}


def cleanup_scratch(root):
    root = Path(root).absolute()
    if root.is_symlink() or (root.exists() and not root.is_dir()):
        raise ValueError('demixed_scratch_root_invalid')
    names = ('feature-power.npy', 'features.npy')
    paths = [root / name for name in names]
    for path in paths:
        if path.is_symlink() or (path.exists() and (not path.is_file() or path.resolve().parent != root.resolve())):
            raise ValueError('demixed_scratch_boundary_invalid')
    removed = []
    for path in paths:
        if path.exists():
            before = identity(path)
            path.unlink()
            removed.append({'name': path.name, **before})
    return removed


def diagnose_case(artifact_root, expected_sources, work_root, *, order, checkpoint, reference_grid=None):
    started = time.monotonic()
    root = Path(work_root).absolute()
    if any(os.environ.get(k) for k in ('GH_TOKEN', 'GITHUB_TOKEN', 'MVSEP_API_KEY')):
        raise ValueError('demixed_credentials_must_not_be_injected')
    if type(order) is not int or order not in ORDERS:
        raise ValueError('demixed_order_invalid')
    if root.is_symlink() or root.resolve().is_relative_to(Path(artifact_root).resolve(strict=True)):
        raise ValueError('demixed_output_inside_artifact')
    authority = json.loads(Path(expected_sources).read_bytes())
    rows = authority.get('files', [])
    if (authority.get('schema') != 'playlist24-original-source-pins-v1' or len(rows) != 30
            or [x.get('order') for x in rows] != list(range(1, 31))):
        raise ValueError('demixed_original_pins_invalid')
    original = {k: rows[order - 1][k] for k in ('bytes', 'sha256')}
    root.mkdir(parents=True, mode=0o700, exist_ok=False)
    L, N, B, R = (local(name) for name in ('launch', 'normalize', 'batch_render', 'runner'))
    phase, result, failure = 'admission', None, None
    def remaining():
        if time.monotonic() - started >= 600:
            raise ValueError('demixed_shared_deadline_exhausted')
    try:
        if shutil.disk_usage(root).free < 3 * 1024**3:
            raise ValueError('demixed_disk_headroom_insufficient')
        if 'diagnostic_sink' not in inspect.signature(R.select_vocal_cue).parameters:
            raise ValueError('demixed_cue_diagnostic_callback_required')
        checkpoint_before = checkpoint_evidence(checkpoint)
        code_before = {name: identity(Path(module.__file__)) for name, module in
                       (('launch', L), ('normalize', N), ('batch_render', B), ('runner', R))}
        code_before['diagnose_demixed'] = identity(Path(__file__))
        vendor_before = vendor_evidence()
        with offline():
            versions = {name: importlib.metadata.version(name) for name in
                        ('librosa', 'numpy', 'scipy', 'soundfile', 'torch')}
            manifest, recovery = L.restore_saved_stems(artifact_root, root / 'analysis', order=order,
                expected_source_sha256=original['sha256'], expected_source_bytes=original['bytes'])
            normalized = N.normalize(manifest, root / 'analysis/common')
            remaining()
            common = root / 'analysis/common'
            data = json.loads((common / 'PRIVATE-COMMON-STEMS.json').read_bytes())
            if data.get('schema') != 'playlist24-private-common-stems-v1' or data.get('order') != order or set(data.get('files', {})) != set(STEMS):
                raise ValueError('demixed_common_members_invalid')
            frames = normalized['common_frames']
            if (type(frames) is not int or not 2 * RATE <= frames <= 600 * RATE
                    or normalized['sample_rate_hz'] != RATE or normalized['channels'] != 2):
                raise ValueError('demixed_common_clock_invalid')
            files, before, pcm = {}, {}, {}
            for role in STEMS:
                record = data['files'][role]
                path = Path(record['path'])
                if (path.is_symlink() or path.resolve() != (common / (role + '.wav')).resolve()
                        or identity(path) != {k: record[k] for k in ('bytes', 'sha256')}
                        or identity(path) != normalized['files'][role]['output_identity']):
                    raise ValueError('demixed_common_input_binding_invalid')
                files[role], before[role] = path, identity(path)
                pcm[role] = measure_pcm(path, frames, remaining)
            save(root / 'INPUTS.json', {'schema': 'demixed_seven_native_common_inputs_v1', 'order': order,
                'original_source_identity': original, 'files': before, 'whole_PCM': pcm,
                'normalized_result_identity': identity(common / 'NORMALIZATION-RESULT.json'),
                'equal_frames_are_not_stem_alignment_proof': True, 'professional_qualified': False})
            phase = 'streamed_features'
            feature_report = stream_features(files, frames, root, remaining)
            save(root / 'FEATURES.json', feature_report)
            phase = 'forward_windows'
            import numpy as np
            import soundfile as sf
            import torch
            torch.set_num_threads(4)
            model = load_model(checkpoint)
            features = np.load(root / 'features.npy', mmap_mode='r', allow_pickle=False)
            raw, window_report = forward_windows(model, features, remaining)
            del features, model
            gc.collect()
            probabilities = torch.from_numpy(raw.copy()).sigmoid().numpy()
            for name, value in (('RAW-LOGITS.npy', raw), ('PROBABILITIES.npy', probabilities)):
                with (root / name).open('xb') as stream:
                    np.save(stream, value, allow_pickle=False)
                saved = np.load(root / name, allow_pickle=False)
                if saved.dtype != value.dtype or not np.array_equal(saved, value):
                    raise ValueError('demixed_saved_raw_output_not_exact')
            save(root / 'POSTERIOR.json', {'schema': 'demixed_raw_posterior_diagnostic_v1',
                'shape': list(raw.shape), 'logits_identity': identity(root / 'RAW-LOGITS.npy'),
                'probabilities_identity': identity(root / 'PROBABILITIES.npy'),
                'raw_float32_logits_sha256': hashlib.sha256(np.asarray(raw, dtype='<f4').tobytes()).hexdigest(),
                'checkpoint': checkpoint_before, 'code_provenance': code_before,
                'installed_dependency_versions': versions,
                'vendor': vendor_before, 'windows': window_report, 'clock': feature_report['clock'],
                'source_identity': before['source'], 'native_frames': frames, 'native_rate_hz': RATE,
                'nominal_output_frames_after_EOF': int(np.count_nonzero(np.arange(len(raw)) * HOP >= frames)),
                'probabilities_calibrated': False, 'professional_qualified': False})
            remaining()
            phase = 'cue_hypotheses'
            peaks = peak_hypothesis(probabilities, frames)
            save(root / 'PEAK-HYPOTHESIS.json', peaks)
            report = {'status': 'complete', 'source_sha256': before['source']['sha256'], 'analysis': {'rhythm': {'status': 'estimated', **peaks}}}
            vocals, vocal_rate = sf.read(files['vocals'], dtype='float32', always_2d=True)
            if vocal_rate != RATE:
                raise ValueError('demixed_vocal_readback_clock_invalid')
            comparisons = {}
            for policy in ('global', 'local_observed'):
                try:
                    grid = R.grid_from_rhythm(report, before['source']['sha256'], frames, grid_policy=policy)
                    comparisons['demixed_' + policy] = cue_comparison(R, vocals, grid, root, 'DEMIXED-' + policy)
                except ValueError as error:
                    comparisons['demixed_' + policy] = {'status': 'grid_refused',
                        'reason_code': error.args[0] if len(error.args) == 1 and type(error.args[0]) is str and error.args[0] in SAFE_REASONS else None,
                        'exception_type': type(error).__name__}
            if reference_grid is not None:
                path = Path(reference_grid)
                reference_id = identity(path)
                grid = json.loads(path.read_bytes())
                if (grid.get('status') != 'estimated' or type(grid.get('sample_rate_hz')) is not int
                        or grid.get('sample_rate_hz') != RATE
                        or grid.get('source_sha256') != before['source']['sha256']
                        or type(grid.get('beats_per_bar')) is not int or grid['beats_per_bar'] not in (3, 4, 6)):
                    raise ValueError('demixed_reference_grid_binding_invalid')
                for name in ('beat_frames', 'downbeat_frames'):
                    values = grid.get(name)
                    if (type(values) is not list or len(values) < 2 or any(type(x) is not int or not 0 <= x < frames for x in values)
                            or any(b <= a for a, b in zip(values, values[1:]))):
                        raise ValueError('demixed_reference_grid_clock_invalid')
                if any(x not in set(grid['beat_frames']) for x in grid['downbeat_frames']):
                    raise ValueError('demixed_reference_downbeat_binding_invalid')
                indices = grid.get('downbeat_indices')
                if (type(indices) is not list or len(indices) != len(grid['downbeat_frames'])
                        or any(type(x) is not int or not 0 <= x < len(grid['beat_frames']) for x in indices)
                        or [grid['beat_frames'][x] for x in indices] != grid['downbeat_frames']):
                    raise ValueError('demixed_reference_downbeat_indices_invalid')
                comparisons['reference_retained_final0'] = cue_comparison(R, vocals, grid, root, 'REFERENCE')
                comparisons['reference_retained_final0']['grid_file_identity'] = reference_id
                if identity(path) != reference_id:
                    raise ValueError('demixed_reference_grid_changed')
            save(root / 'CUE-COMPARISON.json', comparisons)
            phase = 'final_identity_checks'
            if (checkpoint_evidence(checkpoint) != checkpoint_before or vendor_evidence() != vendor_before
                    or any(identity(files[role]) != before[role] for role in STEMS)
                    or any(identity(Path(module.__file__)) != code_before[name] for name, module in
                           (('launch', L), ('normalize', N), ('batch_render', B), ('runner', R)))
                    or identity(Path(__file__)) != code_before['diagnose_demixed']):
                raise ValueError('demixed_dependency_or_input_changed')
            remaining()
            result = {'schema': 'playlist24_demixed_diagnostic_v1', 'status': 'demixed_diagnostic_complete',
                'order': order, 'source_identity': before['source'], 'native_frames': frames,
                'sample_rate_hz': RATE, 'checkpoint': checkpoint_before,
                'posterior_identity': identity(root / 'POSTERIOR.json'),
                'cue_comparison_identity': identity(root / 'CUE-COMPARISON.json'),
                'shared_case_allowance_seconds': 600, 'memory_mib': 3072,
                'model_downloads_during_case': 0, 'provider_requests': 0, 'audio_exports': 0,
                'renderer_activation': False, 'musical_acceptance': False, 'professional_qualified': False}
    except Exception as error:
        failure = {'schema': 'playlist24_demixed_diagnostic_v1', 'status': 'demixed_diagnostic_failed',
                   'order': order, 'failed_phase': phase, 'exception_type': type(error).__name__,
                   'private_exception_content_copied': False, 'musical_acceptance': False}
    finally:
        try:
            removed = B.cleanup_owned_intermediates(root)
            scratch = cleanup_scratch(root)
        except Exception:
            failure = {'schema': 'playlist24_demixed_diagnostic_v1', 'status': 'demixed_diagnostic_failed',
                       'order': order, 'failed_phase': 'cleanup', 'exception_type': 'CleanupFailure',
                       'private_exception_content_copied': False, 'musical_acceptance': False}
            removed, scratch = [], []
    if time.monotonic() - started >= 600:
        failure = {'schema': 'playlist24_demixed_diagnostic_v1', 'status': 'demixed_diagnostic_failed',
                   'order': order, 'failed_phase': 'shared_deadline', 'exception_type': 'DeadlineExceeded',
                   'private_exception_content_copied': False, 'musical_acceptance': False}
    result = result if failure is None else failure
    result['cleanup'] = {'removed_replayable_PCM': removed, 'removed_owned_features': scratch}
    save(root / 'DEMIXED-RESULT.json', result)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--install-checkpoint', type=Path)
    parser.add_argument('--artifact-root', type=Path)
    parser.add_argument('--expected-sources', type=Path)
    parser.add_argument('--order', type=int, choices=ORDERS)
    parser.add_argument('--work-root', type=Path)
    parser.add_argument('--checkpoint', type=Path)
    parser.add_argument('--reference-grid', type=Path)
    args = parser.parse_args()
    try:
        if args.install_checkpoint is not None:
            if any(x is not None for x in (args.artifact_root, args.expected_sources, args.order,
                    args.work_root, args.checkpoint, args.reference_grid)):
                raise ValueError('demixed_install_and_case_modes_conflict')
            result = install_checkpoint(args.install_checkpoint)
            print(json.dumps({'status': 'demixed_checkpoint_acquired', 'identity': result}))
            return 0
        if any(x is None for x in (args.artifact_root, args.expected_sources, args.order, args.work_root, args.checkpoint)):
            raise ValueError('demixed_case_arguments_missing')
        result = diagnose_case(args.artifact_root, args.expected_sources, args.work_root,
            order=args.order, checkpoint=args.checkpoint, reference_grid=args.reference_grid)
        print(json.dumps({'status': result['status'], 'order': args.order}))
        return 0 if result['status'] == 'demixed_diagnostic_complete' else 2
    except Exception as error:
        print(json.dumps({'status': 'demixed_diagnostic_failed', 'exception_type': type(error).__name__,
                          'private_exception_content_copied': False}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
