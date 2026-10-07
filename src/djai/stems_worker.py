"""Isolated CPU worker; launched only by the bounded parent job controller."""
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
import soundfile as sf
from .audio import executable, _hidden, MAX_DECODE_SECONDS, MAX_SECONDS
from .cache import atomic_json, file_hash, fingerprint
from .chunks import separate_chunks
from .stem_model import load_stem_model, SOURCES


def work(job: dict):
    destination = Path(job['destination'])
    source = Path(job['source'])
    started = time.perf_counter()
    canonical = destination / 'canonical.wav'
    subprocess.run([executable('ffmpeg'), '-nostdin', '-v', 'error', '-xerror',
                    '-protocol_whitelist', 'file,pipe', '-i', str(source), '-map', '0:a:0', '-vn',
                    '-t', str(MAX_SECONDS+1), '-ac', '2', '-ar', '44100', '-c:a', 'pcm_f32le', str(canonical)],
                   check=True, capture_output=True, timeout=MAX_DECODE_SECONDS, **_hidden())
    info = sf.info(canonical)
    if info.frames <= 0 or info.duration > MAX_SECONDS+.1:
        raise ValueError('Canonical recording exceeds supported duration or is empty.')
    model, manifest = load_stem_model()
    import torch
    def predict(chunk):
        if np.max(np.abs(chunk), initial=0) < 1e-8:
            return np.zeros((4, 2, chunk.shape[1]), dtype=np.float32)
        with torch.inference_mode():
            return model(torch.from_numpy(chunk).unsqueeze(0))[0].cpu().numpy()
    peak = np.zeros(4)
    reconstruction_error = signal_power = 0.0
    activity = []
    window = int(job['segment_seconds']*44100)
    hop = window - int(job['overlap']*window)
    with ExitStack() as stack:
        input_file = stack.enter_context(sf.SoundFile(canonical))
        outputs = [stack.enter_context(sf.SoundFile(destination/(name+'.wav'), mode='x', samplerate=44100,
                     channels=2, subtype='FLOAT')) for name in SOURCES]
        def read(start, count):
            input_file.seek(start)
            return input_file.read(count, dtype='float32', always_2d=True).T
        for start, chunk in separate_chunks(read, predict, frames=info.frames, channels=2,
                                             window=window, hop=hop, sources=4):
            original = read(start, chunk.shape[-1])
            reconstruction_error += float(np.sum((chunk.sum(axis=0)-original).astype(np.float64)**2))
            signal_power += float(np.sum(original.astype(np.float64)**2))
            peak = np.maximum(peak, np.max(np.abs(chunk), axis=(1,2)))
            for index, output in enumerate(outputs):
                output.write(chunk[index].T)
            activity.append({'start_seconds': start/44100, 'end_seconds': (start+chunk.shape[-1])/44100,
                             'stem_rms_dbfs': {name: float(20*np.log10(max(1e-8, np.sqrt(np.mean(chunk[i].astype(np.float64)**2)))))
                                               for i, name in enumerate(SOURCES)}})
            atomic_json(destination/'worker-progress.json', {'status': 'running', 'processed_seconds': (start+chunk.shape[-1])/44100,
                        'duration_seconds': info.duration, 'elapsed_seconds': time.perf_counter()-started})
    stems = []
    for index, name in enumerate(SOURCES):
        path = destination/(name+'.wav')
        details = sf.info(path)
        if details.frames != info.frames or details.channels != 2 or details.samplerate != 44100:
            raise ValueError('Output stem alignment check failed.')
        stems.append({'name': name, 'path': str(path), 'sha256': file_hash(path), 'frames': details.frames,
                      'channels': 2, 'sample_rate_hz': 44100, 'time_origin_seconds': 0,
                      'sample_peak': float(peak[index]), 'normalization_applied': False})
    result = {'version': '1.0.0', 'status': 'complete', 'source_sha256': job['source_sha256'],
              'source': str(source), 'duration_seconds': info.duration, 'canonical_frames': info.frames,
              'canonical_sha256': file_hash(canonical), 'canonical_path': str(canonical),
              'model': manifest, 'configuration': {'segment_seconds': job['segment_seconds'], 'overlap': job['overlap'],
              'device': 'cpu', 'threads': 2, 'weighting': 'Hann with 0.001 floor, normalized overlap/add'},
              'stems': stems, 'stem_energy_intervals': activity,
              'reconstruction_relative_rms': float(np.sqrt(reconstruction_error/signal_power)) if signal_power > 0 else None,
              'elapsed_seconds': time.perf_counter()-started,
              'implementation_fingerprint': fingerprint({'model': manifest['sha256'], 'job': job['segment_seconds']}),
              'limitations': ['Derived broad stems can contain leakage and artifacts.',
                             'Stem energy does not establish vocal presence or exact instrument identity.',
                             'Float WAV peaks may exceed full scale; no independent stem normalization is applied.',
                             'Chunked separation quality and Arabic coverage are not yet validated.']}
    atomic_json(destination/'separation.json', result)
    return result


if __name__ == '__main__':
    job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as exc:
        atomic_json(Path(job['destination'])/'worker-error.json', {'error': str(exc), 'type': type(exc).__name__})
        raise
