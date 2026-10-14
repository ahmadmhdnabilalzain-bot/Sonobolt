"""Offline, bounded independent PQ diagnostic; no installs or pickle loading."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import threading
import time

MODEL_SHA = 'a5a3c2412649cc2384ec525ffd5180ce6c4778f43bed6108e0a1303de04d014e'
CONFIG_SHA = '0b8eabc5ced92cefed116a3aca8f1e59d2a33dc4d376b9e86dfb9c072e1d280d'
SOURCE_REVISION = '2618e9d451b456e9328b39495b5e6234678aa550'
MODEL_REVISION = '9b1dd8e5df9af7216e836a98974fe3b82c56ded6'
MAX_RSS_BYTES, MAX_SECONDS = 3072 * 1024**2, 600


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_json(path, maximum=2 * 1024**2):
    path = Path(path)
    if path.stat().st_size > maximum:
        raise ValueError('JSON exceeds bounded size.')
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError('Duplicate JSON key.')
            result[key] = value
        return result
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite JSON.')))


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + '.tmp')
    with temporary.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')
    os.replace(temporary, path)


def verify_installation(root, manifest):
    if (manifest.get('status') != 'installed_for_diagnostic_pilot'
            or manifest.get('source_revision') != SOURCE_REVISION
            or manifest.get('model_revision') != MODEL_REVISION
            or manifest.get('model_sha256') != MODEL_SHA
            or manifest.get('config_sha256') != CONFIG_SHA
            or manifest.get('root') != str(root)):
        raise ValueError('Installation identity is not admitted.')
    rows = manifest.get('files')
    if not isinstance(rows, list) or not rows or len(rows) > 10000:
        raise ValueError('Installation inventory is unavailable.')
    names = set()
    for row in rows:
        relative = row['path']
        path = root / relative
        if relative in names or path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError('Invalid installation inventory path.')
        names.add(relative)
        if path.stat().st_size != row['bytes'] or digest(path) != row['sha256']:
            raise ValueError('Installation file identity changed: ' + relative)
    if any(path.is_symlink() or '__pycache__' in path.parts or path.suffix == '.pyc'
           for path in root.rglob('*')):
        raise ValueError('Unadmitted symlink or bytecode cache inside isolated installation.')
    actual = {path.relative_to(root).as_posix() for path in root.rglob('*')
              if path.is_file() and path != root/'INSTALLATION.json'}
    if actual != names:
        raise ValueError('Installation inventory membership changed.')
    if digest(root / 'model/model.safetensors') != MODEL_SHA or digest(root / 'model/config.json') != CONFIG_SHA:
        raise ValueError('Pinned model/config differs.')


def validate_request(request):
    if not isinstance(request, dict) or set(request) != {'source', 'source_sha256', 'segments'}:
        raise ValueError('Request must contain source, source_sha256 and segments only.')
    sha = request['source_sha256']
    if not isinstance(sha, str) or len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha):
        raise ValueError('Source requires exact lowercase SHA-256.')
    rows = request['segments']
    if not isinstance(rows, list) or not 1 <= len(rows) <= 8:
        raise ValueError('One through eight bounded segments are required.')
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'id', 'start_seconds', 'end_seconds'}:
            raise ValueError('Segment needs id/start_seconds/end_seconds only.')
        if not isinstance(row['id'], str) or not 1 <= len(row['id']) <= 64 or row['id'] in ids:
            raise ValueError('Unique bounded segment ids are required.')
        ids.add(row['id'])
        start, end = row['start_seconds'], row['end_seconds']
        if any(type(value) not in (float, int) or not math.isfinite(value) for value in (start, end)):
            raise ValueError('Segment times must be finite numbers.')
        if not 0 <= start < end or not .25 <= end - start <= 10:
            raise ValueError('Segments must be 0.25 through 10 seconds, on the source clock.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--installation', required=True)
    parser.add_argument('--request', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    if sys.platform != 'linux':
        raise ValueError('Score only on the authorized cloud Linux machine.')
    output = Path(args.output).resolve()
    if output.exists():
        raise ValueError('A fresh result output is required.')
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    implementation_hash = digest(__file__)
    import psutil
    process = psutil.Process()
    peak = {'rss_bytes': process.memory_info().rss}
    finished = threading.Event()
    def watchdog():
        while not finished.wait(.1):
            rss = process.memory_info().rss
            peak['rss_bytes'] = max(peak['rss_bytes'], rss)
            if rss > MAX_RSS_BYTES or time.monotonic() - started > MAX_SECONDS:
                try:
                    atomic_json(output, {'status': 'failed_resource_guard',
                                'professional_qualified': False, 'observed_rss_bytes': rss,
                                'elapsed_seconds': time.monotonic() - started,
                                'limits': {'rss_bytes': MAX_RSS_BYTES, 'wall_seconds': MAX_SECONDS}})
                finally:
                    os._exit(124)
    threading.Thread(target=watchdog, daemon=True).start()
    try:
        os.environ.update(HF_HUB_OFFLINE='1', HF_DATASETS_OFFLINE='1',
                          PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')
        sys.dont_write_bytecode = True
        root = Path(args.installation).resolve(strict=True)
        if root == Path('/tmp') or not root.is_relative_to('/tmp'):
            raise ValueError('Expected isolated /tmp installation.')
        if output.is_relative_to(root):
            raise ValueError('Reviewer result must be outside the immutable installation.')
        manifest_path = root / 'INSTALLATION.json'
        installation_hash = digest(manifest_path)
        manifest = read_json(manifest_path, 8 * 1024**2)
        verify_installation(root, manifest)
        request_path = Path(args.request).resolve(strict=True)
        request_hash = digest(request_path)
        request = read_json(request_path)
        validate_request(request)
        source = Path(request['source']).resolve(strict=True)
        source_hash = digest(source)
        if source_hash != request['source_sha256']:
            raise ValueError('Audio identity differs from request.')
        sys.path[:0] = [str(root / 'tiny-dependencies'), str(root / 'upstream/src')]
        import numpy as np
        import soundfile as sf
        import torch
        import torchaudio
        from safetensors.torch import load_file
        from audiobox_aesthetics.model.aes import AesMultiOutput
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        config = read_json(root / 'model/config.json')
        if config.get('precision') != '32' or set(config['target_transform']) != {'CE', 'CU', 'PC', 'PQ'}:
            raise ValueError('Admitted float32/four-axis config is unavailable.')
        # Fixed local construction: no torch.load, from_pretrained, or Hub call.
        model = AesMultiOutput(**config).to('cpu').eval()
        state = load_file(str(root / 'model/model.safetensors'), device='cpu')
        model.load_state_dict(state, strict=True)
        del state
        rows = []
        with sf.SoundFile(source) as reader:
            if (not 8000 <= reader.samplerate <= 192000 or reader.channels not in (1, 2)
                    or not 0 < reader.frames / reader.samplerate <= 1800):
                raise ValueError('Unsupported source geometry.')
            source_geometry = {'sample_rate_hz': reader.samplerate, 'channels': reader.channels,
                               'frames': reader.frames, 'format': reader.format, 'subtype': reader.subtype}
            for segment in request['segments']:
                first = round(segment['start_seconds'] * reader.samplerate)
                last = round(segment['end_seconds'] * reader.samplerate)
                if not 0 <= first < last <= reader.frames:
                    raise ValueError('Segment extends beyond source.')
                reader.seek(first)
                pcm = reader.read(last - first, dtype='float32', always_2d=True)
                if len(pcm) != last - first or not np.isfinite(pcm).all():
                    raise ValueError('Incomplete/nonfinite source PCM.')
                native_hash = hashlib.sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest()
                wav = torch.from_numpy(pcm.mean(axis=1)).unsqueeze(0)
                wav = torchaudio.functional.resample(wav, orig_freq=reader.samplerate, new_freq=16000)
                if wav.shape[-1] > 160000 or not torch.isfinite(wav).all():
                    raise ValueError('Resampled segment exceeds ten-second bound.')
                with torch.inference_mode():
                    predicted = model({'wav': wav.unsqueeze(0), 'mask': torch.ones_like(wav.unsqueeze(0), dtype=torch.bool)})
                scores = {}
                for axis in ('CE', 'CU', 'PC', 'PQ'):
                    value = float(predicted[axis].item())
                    transform = config['target_transform'][axis]
                    value = value * transform['std'] + transform['mean']
                    if not math.isfinite(value):
                        raise ValueError('Nonfinite reviewer prediction.')
                    scores[axis] = value
                rows.append({'id': segment['id'], 'source_start_frame': first, 'source_end_frame': last,
                             'native_pcm_sha256': native_hash, 'resampled_frames': wav.shape[-1],
                             'scores': scores, 'status': 'diagnostic_scored'})
        verify_installation(root, manifest)
        if (digest(source) != source_hash or digest(request_path) != request_hash
                or digest(manifest_path) != installation_hash or digest(__file__) != implementation_hash):
            raise ValueError('Audio/request/installation changed during scoring.')
        atomic_json(output, {
            'status': 'diagnostic_scored', 'professional_qualified': False,
            'musical_acceptance_claimed': False, 'source': str(source), 'source_sha256': source_hash,
            'source_geometry': source_geometry, 'request_sha256': request_hash,
            'installation_sha256': installation_hash, 'installation': manifest,
            'implementation_sha256': implementation_hash, 'model_sha256': MODEL_SHA,
            'config_sha256': CONFIG_SHA, 'model_revision': MODEL_REVISION, 'source_revision': SOURCE_REVISION,
            'segments': rows, 'elapsed_seconds': time.monotonic() - started,
            'peak_rss_bytes_sampled': peak['rss_bytes'], 'process_pid': process.pid,
            'process_birth_unix': process.create_time(),
            'limits': {'rss_bytes': MAX_RSS_BYTES, 'wall_seconds': MAX_SECONDS, 'torch_threads': 2},
            'limitations': ['Music-trained prediction is diagnostic; not certified professional judgment.',
                           'Mono 16 kHz representation cannot certify stereo or full-band fidelity.',
                           'Scores do not certify beat/bar, cue, residual-vocal absence or musical taste.',
                           'No universal score threshold or independent DJ-edit calibration is established.',
                           'Peak RSS is sampled; parent supervised guard remains required.',
                           'Publisher partial windows use zero padding; this bounded loader masks unpadded audio.']})
        print(json.dumps({'status': 'diagnostic_scored', 'output': str(output), 'segments': len(rows)}))
    except Exception as error:
        if not output.exists():
            atomic_json(output, {'status': 'failed', 'professional_qualified': False,
                                 'error_type': type(error).__name__, 'error': str(error)})
        raise
    finally:
        finished.set()


if __name__ == '__main__':
    main()
