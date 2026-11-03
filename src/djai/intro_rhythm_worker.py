"""Supervised intro-only rhythm estimate from an installed local checkpoint.

This worker does not install models, call APIs or run broad musical analysis.
Beat/downbeat predictions remain hypotheses for the preparation planner.
"""
from copy import deepcopy
import json
from pathlib import Path
import sys

from .audio import ANALYSIS_RATE, load_audio
from .cache import atomic_json, file_hash
from .models import installed_model, beat_this_rhythm


def _allinone_inputs(job):
    """Bind original, canonical, stems and installed checkpoint before ML."""
    import soundfile as sf
    from .intro_preparation import _read, _verify_canonical_source
    from .structure_model import installed_structure_model, DIRECTORY, FILENAME
    source = Path(job['source']).resolve(strict=True)
    separation_path = Path(job['separation_path']).resolve(strict=True)
    bindings = {str(source): job['source_sha256'],
                str(separation_path): job['separation_sha256']}
    if any(file_hash(Path(path)) != expected for path, expected in bindings.items()):
        raise ValueError('Independent rhythm source/separation identity differs.')
    separation = _read(separation_path)
    if separation.get('status') != 'complete' or separation.get('source_sha256') != job['source_sha256']:
        raise ValueError('Independent rhythm separation is not source-bound complete evidence.')
    canonical = Path(separation['canonical_path']).resolve(strict=True)
    if file_hash(canonical) != separation['canonical_sha256']:
        raise ValueError('Independent rhythm canonical identity differs.')
    info = sf.info(canonical)
    if (info.frames != separation['canonical_frames'] or info.channels != 2
            or info.samplerate != 44100 or not 2 <= info.duration <= 1200):
        raise ValueError('Independent rhythm canonical geometry differs.')
    _verify_canonical_source(source, canonical, info)
    bindings[str(canonical)] = separation['canonical_sha256']
    names = ('drums', 'bass', 'other', 'vocals')
    rows = separation.get('stems')
    if not isinstance(rows, list) or len(rows) != 4 or {row.get('name') for row in rows} != set(names):
        raise ValueError('Four distinct source-bound stems are required.')
    stems = {}
    for row in rows:
        path = Path(row['path']).resolve(strict=True)
        header = sf.info(path)
        if ((header.frames, header.samplerate, header.channels) != (info.frames, info.samplerate, 2)
                or (row.get('frames'), row.get('sample_rate_hz'), row.get('channels')) != (info.frames, info.samplerate, 2)
                or type(row.get('time_origin_seconds')) not in (int, float)
                or row.get('time_origin_seconds') != 0 or row.get('normalization_applied') is not False
                or file_hash(path) != row['sha256']):
            raise ValueError('Independent rhythm stem identity/geometry differs.')
        stems[row['name']] = path
        bindings[str(path)] = row['sha256']
    if len(set(stems.values())) != 4:
        raise ValueError('Independent rhythm stem paths must be distinct.')
    manifest = installed_structure_model()
    if manifest is None:
        raise ValueError('Installed independent rhythm checkpoint is required; no downloads.')
    for path in (DIRECTORY/FILENAME, DIRECTORY/'manifest.json'):
        bindings[str(path.resolve(strict=True))] = file_hash(path)
    return source, stems, separation, deepcopy(manifest), bindings


def _allinone_opening(job, destination):
    """Independent installed-model opening estimate, with explicit 90s coverage."""
    import gc
    import os
    import ctypes
    from types import SimpleNamespace
    import numpy as np
    from .audio import probe, native_decoded_timeline
    from .structure_model import load_structure_model, installed_structure_model
    from .structure_features import stem_spectrogram
    source, stems, separation, admitted, bindings = _allinone_inputs(job)
    native = native_decoded_timeline(source, expected_sha256=job['source_sha256'])
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
    import torch
    from allin1_infer.spectrogram import STEM_NAMES
    from allin1_infer.postprocessing.metrical import postprocess_metrical_structure
    model, manifest = load_structure_model()
    if manifest != admitted:
        raise ValueError('Independent checkpoint manifest changed before inference.')
    fps = float(model.cfg.fps)
    if not np.isfinite(fps) or fps <= 0 or fps > 200:
        raise ValueError('Independent model frame rate is unsupported.')
    spectra, features = [], {}
    for name in STEM_NAMES:
        feature, record = stem_spectrogram(stems[name])
        if record['sample_frames'] != separation['canonical_frames']:
            raise ValueError('Independent stem features use a different source clock.')
        spectra.append(feature[:, :])
        features[name] = record
    spec = np.stack(spectra)
    spec = spec[:, :min(spec.shape[1], round(90*fps)), :]
    total, window, hop = spec.shape[1], round(60*fps), round(36*fps)
    if not total:
        raise ValueError('Independent rhythm has empty coverage.')
    probabilities = np.zeros((2, total), dtype=np.float64)
    normalization = np.zeros(total, dtype=np.float64)
    windows = []
    for start in range(0, total, hop):
        end = min(total, start+window)
        with torch.inference_mode():
            output = model(torch.from_numpy(spec[:, start:end, :]).unsqueeze(0))
            predicted = np.stack([torch.sigmoid(output.logits_beat[0]).cpu().numpy(),
                                  torch.sigmoid(output.logits_downbeat[0]).cpu().numpy()])
        if predicted.shape != (2, end-start) or not np.isfinite(predicted).all():
            raise ValueError('Independent rhythm activation geometry/values differ.')
        weights = np.maximum(np.hanning(end-start), .001)
        probabilities[:, start:end] += predicted*weights
        normalization[start:end] += weights
        windows.append({'start_feature_frame': start, 'end_feature_frame': end})
        atomic_json(destination/'worker-progress.json',
                    {'stage': 'independent_rhythm', 'processed_seconds': end/fps})
        if end == total:
            break
    if not (normalization > 0).all():
        raise ValueError('Independent rhythm has uncovered activation frames.')
    probabilities /= normalization[None, :]
    config = model.cfg
    del model, spec, spectra, feature, output, predicted, weights
    gc.collect()
    if sys.platform == 'linux':
        ctypes.CDLL(None).malloc_trim(0)
    bounded = np.clip(probabilities, 1e-7, 1-1e-7)
    logits = torch.from_numpy(np.log(bounded/(1-bounded)).astype(np.float32))
    decoded = postprocess_metrical_structure(
        SimpleNamespace(logits_beat=logits[:1], logits_downbeat=logits[1:]), config)
    coverage = min(total/fps, native['source_timeline']['duration_seconds'], native['source_duration_seconds'])
    positions = decoded.get('beat_positions')
    if (not isinstance(positions, list) or len(positions) != len(decoded['beats'])
            or any(type(value) is not int or not 1 <= value <= 4 for value in positions)):
        raise ValueError('Independent decoded bar positions are invalid.')
    for values in (decoded['beats'], decoded['downbeats']):
        if (not isinstance(values, list)
                or any(type(value) not in (int, float) or not np.isfinite(value)
                       or not 0 <= value <= total/fps for value in values)
                or any(a >= b for a, b in zip(values, values[1:]))):
            raise ValueError('Independent raw decoded anchors are invalid before native clipping.')
    # Feature extraction uses ceil(samples/hop); reject estimates outside the
    # actual decoded timeline instead of extending coverage to its padded tick.
    keep = [index for index, value in enumerate(decoded['beats']) if 0 <= value <= coverage]
    decoded['beats'] = [decoded['beats'][index] for index in keep]
    decoded['beat_positions'] = [positions[index] for index in keep]
    decoded['downbeats'] = [value for value in decoded['downbeats'] if 0 <= value <= coverage]
    for values in (decoded['beats'], decoded['downbeats']):
        if (not isinstance(values, list)
                or any(type(value) not in (int, float) or not np.isfinite(value) or not 0 <= value <= coverage for value in values)
                or any(a >= b for a, b in zip(values, values[1:]))):
            raise ValueError('Independent decoded anchors exceed finite ordered coverage.')
    positions = decoded.get('beat_positions')
    if (not isinstance(positions, list) or len(positions) != len(decoded['beats'])
            or any(type(value) is not int or not 1 <= value <= 4 for value in positions)
            or decoded['downbeats'] != [beat for beat, position in zip(decoded['beats'], positions) if position == 1]):
        raise ValueError('Independent decoded bar positions disagree with observed downbeats.')
    if (any(file_hash(Path(path)) != expected for path, expected in bindings.items())
            or installed_structure_model() != admitted):
        raise ValueError('Independent rhythm dependencies changed during inference.')
    rhythm = {'status': 'estimated', 'beats_seconds': decoded['beats'],
              'downbeats_seconds': decoded['downbeats'], 'beat_positions': decoded['beat_positions'],
              'coverage_seconds': [0., coverage], 'score_kind': 'uncalibrated_model',
              'method': 'Installed All-In-One fold0 metrical heads, overlap/add probabilities and native DBN decoder'}
    return {'status': 'complete', 'source_sha256': job['source_sha256'],
            'source': dict(probe(source), sha256=job['source_sha256'], duration_seconds=native['source_duration_seconds']),
            'source_timeline': native['source_timeline'], 'producer_module': 'djai.intro_rhythm_worker',
            'analysis': {'rhythm': rhythm}, 'model': admitted, 'backend': 'allinone_opening',
            'dependencies_sha256': bindings, 'features': features,
            'decoder_configuration': {'fps': fps, 'meters': [3, 4],
                'best_threshold_downbeat': float(config.best_threshold_downbeat),
                'window_seconds': 60, 'hop_seconds': 36, 'windows': windows},
            'professional_qualified': False,
            'limitations': ['Only the explicitly covered opening has rhythm evidence; later source rhythm is unknown.',
                           'Meter/downbeat remain model hypotheses, not certified musical labels.',
                           'Windowed HDemucs preprocessing differs from publisher full-track HTDemucs inference.',
                           'Decoder constraints and a second backend do not establish universal beat truth.']}


def work(job):
    destination = Path(job['destination']).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    try:
        output = destination / 'intro-rhythm.json'
        if output.exists():
            raise ValueError('Intro rhythm publication requires a new output file.')
        backend = job.get('backend', 'beat_this')
        if backend not in {'beat_this', 'allinone_opening'}:
            raise ValueError('Unsupported intro rhythm backend.')
        if job.get('producer_module', 'djai.intro_rhythm_worker') != 'djai.intro_rhythm_worker':
            raise ValueError('Intro rhythm producer request is inconsistent.')
        checkpoint_profile = job.get('checkpoint_profile', 'small0')
        if checkpoint_profile not in ('small0', 'final0'):
            raise ValueError('Unsupported beat checkpoint profile.')
        if backend == 'allinone_opening' and 'checkpoint_profile' in job:
            raise ValueError('Checkpoint profile is unsupported for the independent backend.')
        if backend == 'allinone_opening':
            result = _allinone_opening(job, destination)
            json.dumps(result, allow_nan=False)
            atomic_json(output, result)
            return result
        # Missing runtime admission fails before any audio decoding.
        installed = installed_model() if checkpoint_profile == 'small0' else installed_model(profile=checkpoint_profile)
        if installed is None:
            raise ValueError('An installed local beat checkpoint is required; no model is downloaded.')
        checkpoint, manifest = installed
        checkpoint = Path(checkpoint).resolve(strict=True)
        manifest = deepcopy(manifest)
        checkpoint_hash = manifest.get('sha256')
        if (not isinstance(checkpoint_hash, str) or len(checkpoint_hash) != 64
                or any(character not in '0123456789abcdef' for character in checkpoint_hash)
                or file_hash(checkpoint) != checkpoint_hash):
            raise ValueError('Installed checkpoint identity differs before decoding.')
        manifest_path = checkpoint.parent/'manifest.json'
        if (not manifest_path.is_file()
                or json.loads(manifest_path.read_text(encoding='utf-8')) != manifest):
            raise ValueError('Installed beat manifest file differs before decoding.')
        model_bindings = {str(checkpoint): checkpoint_hash, str(manifest_path): file_hash(manifest_path)}
        source = Path(job['source']).resolve(strict=True)
        identity = job['source_sha256']
        if (not isinstance(identity, str) or len(identity) != 64
                or any(character not in '0123456789abcdef' for character in identity)
                or file_hash(source) != identity):
            raise ValueError('Source identity differs before decoding.')
        atomic_json(destination / 'worker-progress.json', {'stage': 'decode', 'kind': 'intro-rhythm'})
        metadata, _, signal, warnings = load_audio(source)
        if (metadata.get('sha256') != identity or file_hash(source) != identity
                or file_hash(checkpoint) != checkpoint_hash):
            raise ValueError('Source or installed checkpoint changed during decoding.')
        atomic_json(destination / 'worker-progress.json', {'stage': 'inference', 'kind': 'intro-rhythm'})
        if checkpoint_profile == 'small0':
            rhythm = beat_this_rhythm(signal, ANALYSIS_RATE, checkpoint, manifest)
        else:
            rhythm = beat_this_rhythm(signal, ANALYSIS_RATE, checkpoint, manifest, checkpoint_profile=checkpoint_profile)
        if (file_hash(source) != identity or file_hash(checkpoint) != checkpoint_hash
                or manifest.get('sha256') != checkpoint_hash):
            raise ValueError('Source or installed checkpoint changed during inference.')
        if not isinstance(rhythm, dict) or rhythm.get('status') not in ('estimated', 'unavailable'):
            raise ValueError('Installed rhythm estimator returned an unsupported result.')
        if checkpoint_profile == 'final0' and (manifest.get('checkpoint_profile') != checkpoint_profile
                or rhythm.get('checkpoint_profile') != checkpoint_profile
                or rhythm.get('checkpoint_sha256') != checkpoint_hash
                or rhythm.get('checkpoint_bytes') != checkpoint.stat().st_size
                or rhythm.get('method') != 'Beat This! final0, CPU, no DBN; local checkpoint.'):
            raise ValueError('Final0 rhythm profile and checkpoint provenance disagree.')
        result = {'status': 'complete', 'source_sha256': identity, 'source': metadata,
                  'analysis': {'rhythm': rhythm}, 'model': manifest,
                  'warnings': warnings, 'professional_qualified': False,
                  'limitations': ['Beat/downbeat estimates do not certify meter, cue placement or groove.',
                                  'An unavailable estimate is not a supported intro grid.',
                                  'No loudness, lyrics, stem separation or perceptual reviewer is run here.']}
        from .audio import native_decoded_timeline
        result.update(source_timeline=native_decoded_timeline(source, expected_sha256=identity)['source_timeline'],
                      producer_module='djai.intro_rhythm_worker', backend='beat_this')
        if checkpoint_profile == 'final0':
            result.update(checkpoint_profile=checkpoint_profile, checkpoint_identity={
                'bytes': checkpoint.stat().st_size, 'sha256': checkpoint_hash},
                checkpoint_manifest_identity={'bytes': manifest_path.stat().st_size,
                    'sha256': model_bindings[str(manifest_path)]})
        current = installed_model() if checkpoint_profile == 'small0' else installed_model(profile=checkpoint_profile)
        if (current is None or Path(current[0]).resolve(strict=True) != checkpoint or current[1] != manifest
                or any(file_hash(Path(path)) != expected for path, expected in model_bindings.items())):
            raise ValueError('Installed beat checkpoint/manifest changed during rhythm production.')
        result['dependencies_sha256'] = {str(source): identity, **model_bindings}
        # Refuse NaN and unserializable model results before success publication.
        json.dumps(result, allow_nan=False)
        atomic_json(output, result)
        return result
    except Exception as error:
        atomic_json(destination / 'worker-error.json', {'error': str(error), 'type': type(error).__name__})
        raise


if __name__ == '__main__':
    work(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))
