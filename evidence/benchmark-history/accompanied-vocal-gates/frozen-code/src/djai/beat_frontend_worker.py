"""Frozen short-clip Beat This! frontend experiment; never changes engine defaults."""
import hashlib
import importlib.metadata
import inspect
import json
from pathlib import Path
import sys
import time

import numpy as np
import soundfile as sf

from .audio import load_audio, probe
from .cache import atomic_json, file_hash


def work(job):
    source, destination = Path(job['source']).resolve(), Path(job['destination']).resolve()
    mode = job.get('frontend')
    if mode not in {'native-soxr', 'ffmpeg-22050'}:
        raise ValueError('Unknown frontend experiment mode.')
    if job.get('max_source_seconds', 30) != 30:
        raise ValueError('This frozen frontend pilot is limited to 30-second sources.')
    identity = job['source_sha256']
    checkpoint = Path(job['checkpoint_path']).resolve()
    checkpoint_hash = job['checkpoint_sha256']
    if file_hash(source) != identity or file_hash(checkpoint) != checkpoint_hash:
        raise ValueError('Source or checkpoint identity mismatch.')
    metadata, info = probe(source), sf.info(source)
    if info.samplerate != 44100 or info.channels != 1 or not 0 < info.duration <= 30:
        raise ValueError('Frozen pilot requires native mono 44100 Hz audio within 30 seconds.')
    if abs(info.duration - metadata['duration_seconds']) > .001:
        raise ValueError('Native and probe source timelines differ.')
    if any((destination / name).exists() for name in
           ('beat-frontends.json', 'prepared-audio.npy', 'log-mel.npy', 'logits.npz')):
        raise ValueError('Frontend worker outputs must be new.')
    started = time.monotonic()
    atomic_json(destination / 'worker-progress.json', {'stage': 'decode', 'frontend': mode})
    if mode == 'native-soxr':
        signal, rate = sf.read(source, dtype='float64')
        decoder = 'soundfile native mono float64; same dtype as upstream load_audio fallback'
    else:
        measured_source, _, signal, _ = load_audio(source)
        if measured_source['sha256'] != identity:
            raise ValueError('FFmpeg audio identity mismatch.')
        rate = 22050
        decoder = 'DJAI load_audio FFmpeg mono float32 22050 Hz path'
    if signal.ndim != 1 or not len(signal) or len(signal) / rate > 30 or not np.isfinite(signal).all():
        raise ValueError('Invalid bounded frontend waveform.')
    if np.max(np.abs(signal)) > 1e6:
        raise ValueError('Frontend samples exceed supported absolute amplitude 1000000.')
    if file_hash(source) != identity:
        raise ValueError('Source changed while preparing frontend waveform.')
    # Prepare a diagnostic copy using the exact upstream resampling operation.
    # Audio2Beats below still receives the native-rate input in native-soxr mode.
    import soxr
    prepared = soxr.resample(signal, in_rate=rate, out_rate=22050) if rate != 22050 else signal
    prepared = np.asarray(prepared, dtype=np.float32)
    if not np.isfinite(prepared).all() or not 0 < len(prepared) <= 30 * 22050:
        raise ValueError('Invalid prepared frontend diagnostic.')
    prepared_path = destination / 'prepared-audio.npy'
    with prepared_path.open('xb') as stream:
        np.save(stream, prepared, allow_pickle=False)
    decode_seconds = time.monotonic() - started
    atomic_json(destination / 'worker-progress.json', {'stage': 'load_model', 'frontend': mode})
    import torch
    from beat_this.inference import Audio2Beats
    from beat_this.preprocessing import LogMelSpect
    from beat_this.model.postprocessor import Postprocessor, deduplicate_peaks
    torch.set_num_threads(2)
    model = Audio2Beats(checkpoint_path=str(checkpoint), device='cpu', float16=False, dbn=False)
    actual_frontend = model.signal2spect
    actual_postprocessor = model.frames2beats
    diagnostics = {}
    def capture_frontend(samples, sample_rate):
        spect = actual_frontend(samples, sample_rate)
        values = spect.detach().cpu().numpy()
        if values.ndim != 2 or values.shape[1] != 128 or not 0 < len(values) <= 1600 or not np.isfinite(values).all():
            raise ValueError('Invalid bounded frontend spectrogram.')
        with (destination / 'log-mel.npy').open('xb') as stream:
            np.save(stream, values, allow_pickle=False)
        diagnostics['log_mel_shape'] = list(values.shape)
        return spect
    def capture_postprocessor(beat_logits, downbeat_logits):
        values = [head.detach().cpu().numpy() for head in (beat_logits, downbeat_logits)]
        if any(head.ndim != 1 or not 0 < len(head) <= 1600 or not np.isfinite(head).all() for head in values):
            raise ValueError('Invalid bounded frame logits.')
        with (destination / 'logits.npz').open('xb') as stream:
            np.savez(stream, beat=values[0], downbeat=values[1])
        raw_peaks = []
        for head in (beat_logits, downbeat_logits):
            pooled = torch.nn.functional.max_pool1d(head.unsqueeze(0), 7, 1, 3)[0]
            indices = torch.nonzero((head == pooled) & (head > 0)).flatten().cpu().numpy()
            raw_peaks.append(deduplicate_peaks(indices, width=1) / actual_postprocessor.fps)
        output_beats, output_downbeats = actual_postprocessor(beat_logits, downbeat_logits)
        snaps = []
        for time_value in raw_peaks[1]:
            nearest = int(np.argmin(abs(output_beats - time_value))) if len(output_beats) else None
            target = float(output_beats[nearest]) if nearest is not None else None
            snaps.append({'raw_downbeat_seconds': float(time_value), 'target_beat_index': nearest,
                          'snapped_seconds': target,
                          'snap_offset_seconds': target - float(time_value) if target is not None else None})
        diagnostics.update(raw_beat_peak_seconds=raw_peaks[0].tolist(),
            raw_downbeat_peak_seconds=raw_peaks[1].tolist(), downbeat_snaps=snaps,
            policy='Installed minimal policy: 7-frame max pool, logits >0, adjacent-peak deduplication, nearest-beat projection without distance cap.')
        return output_beats, output_downbeats
    # Capture actual intermediate tensors while preserving the installed call chain.
    model.signal2spect = capture_frontend
    model.frames2beats = capture_postprocessor
    atomic_json(destination / 'worker-progress.json', {'stage': 'inference', 'frontend': mode})
    inference_started = time.monotonic()
    beats, downbeats = model(signal, rate)
    inference_seconds = time.monotonic() - inference_started
    output = {}
    for name, events in [('beats_seconds', beats), ('downbeats_seconds', downbeats)]:
        values = np.asarray(events, dtype=float)
        if values.ndim != 1 or len(values) > 1600 or not np.isfinite(values).all():
            raise ValueError('Invalid Beat This! event output.')
        values = np.unique(values)
        eligible = values[(values >= 0) & (values <= len(signal) / rate)]
        output[name] = [round(float(value), 6) for value in eligible]
        output['unfiltered_' + name] = values.tolist()
    if file_hash(source) != identity or file_hash(checkpoint) != checkpoint_hash:
        raise ValueError('Source or checkpoint changed during frontend inference.')
    sources = {'worker': Path(__file__).resolve(),
               'audio': Path(sys.modules[load_audio.__module__].__file__).resolve(),
               'inference': Path(inspect.getfile(Audio2Beats)).resolve(),
               'preprocessing': Path(inspect.getfile(LogMelSpect)).resolve(),
               'postprocessor': Path(inspect.getfile(Postprocessor)).resolve()}
    configuration = {'frontend': mode, 'checkpoint_sha256': checkpoint_hash,
        'device': 'cpu', 'float16': False, 'dbn': False, 'threads': 2,
        'input_sample_rate_hz': rate, 'input_samples': len(signal), 'input_dtype': str(signal.dtype),
        'decoder': decoder, 'frontend_sample_rate_hz': 22050, 'max_source_seconds': 30,
        'postprocessing': 'Installed minimal postprocessor, then DJAI-equivalent unique/range filter and six-decimal seconds',
        'code_sha256': {name: file_hash(path) for name, path in sources.items()},
        'versions': {name: importlib.metadata.version(name) for name in
                     ('beat-this', 'soxr', 'soundfile', 'torch', 'torchaudio', 'numpy')}}
    result = {'status': 'complete', 'source_sha256': identity, 'source': str(source),
        'duration_seconds': info.duration, 'frontend': mode, 'configuration': configuration,
        'implementation_fingerprint': hashlib.sha256(json.dumps(configuration, sort_keys=True).encode()).hexdigest(),
        'input_pcm_sha256': hashlib.sha256(signal.tobytes()).hexdigest(),
        'prepared_audio': {'path': str(prepared_path), 'sha256': file_hash(prepared_path),
                           'samples': len(prepared), 'sample_rate_hz': 22050,
                           'note': 'Diagnostic float32 waveform computed by the same resample operation; inference still uses specified native/FFmpeg input.'},
        'log_mel': {'path': str(destination / 'log-mel.npy'),
                    'sha256': file_hash(destination / 'log-mel.npy'), 'shape': diagnostics['log_mel_shape']},
        'raw_logits': {'path': str(destination / 'logits.npz'),
                       'sha256': file_hash(destination / 'logits.npz'), 'score_kind': 'uncalibrated_logits'},
        'peak_projection': diagnostics,
        'timing': {'decode_and_diagnostic_seconds': decode_seconds, 'inference_seconds': inference_seconds,
                   'worker_elapsed_seconds': time.monotonic() - started},
        'prediction': output,
        'limitations': ['GuitarSet overlaps model training; this is a frontend development comparison.',
            'Final downbeats are already snapped to beats by the installed minimal postprocessor.',
            'Saved logits and pre-snap peaks are diagnostic model outputs, not calibrated confidence.',
            'Native soundfile decoding plus upstream soxr differs from the FFmpeg resampling path; neither is automatically promoted.']}
    atomic_json(destination / 'beat-frontends.json', result)
    return result


if __name__ == '__main__':
    job = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination']) / 'worker-error.json',
                    {'error': str(error), 'type': type(error).__name__})
        raise
