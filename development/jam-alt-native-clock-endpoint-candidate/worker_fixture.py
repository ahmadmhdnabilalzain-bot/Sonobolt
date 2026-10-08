"""Actual small gapless decoding; learned execution only is substituted.

No acquired recording, reference lyric, checkpoint or quality claim. All source
and canonical checks, existing lyric policies, JSON writer and baseline decoder
remain genuine. Optional staged common helper is the other owner's literal
module, not a reimplemented clock oracle; RED old workers never call it.
"""
import importlib.util
import json
import logging
import math
import struct
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import uuid
import wave

import numpy as np
import pytest
import soundfile as sf

from djai import audio
from djai.cache import atomic_json, file_hash

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RATE = 44100
FRAMES = 44117
BACKENDS = ['base', 'small-int8', 'turbo-int8']


def load(name):
    spec = importlib.util.spec_from_file_location('djai._native_clock_' + uuid.uuid4().hex, HERE / name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def source_case(tmp_path, monkeypatch, name, *, gapless=True):
    # Staged helper may become available after its separate actual RED/repair.
    # Its fixed root and all actual original decode/hash functions remain intact.
    common = ROOT / '.runtime/staged-native-clock-contract/audio_candidate.py'
    if common.exists():
        spec = importlib.util.spec_from_file_location('djai._native_clock_shared_' + uuid.uuid4().hex, common)
        shared = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = shared
        spec.loader.exec_module(shared)
        shared.ROOT = audio.ROOT
        if hasattr(shared, 'native_decoded_timeline'):
            monkeypatch.setattr(audio, 'native_decoded_timeline', shared.native_decoded_timeline, raising=False)
    source = tmp_path / 'native.wav'
    with wave.open(str(source), 'wb') as writer:
        writer.setnchannels(1); writer.setsampwidth(2); writer.setframerate(RATE)
        writer.writeframes(b''.join(struct.pack('<h', round(4096 * math.sin(2 * math.pi * 440 * index / RATE))) for index in range(FRAMES)))
    encoded = tmp_path / 'gapless.mp3'
    import subprocess
    subprocess.run([audio.executable('ffmpeg'), '-nostdin', '-v', 'error', '-n',
        '-i', str(source), '-map', '0:a:0', '-c:a', 'libmp3lame', '-b:a', '128k',
        '-write_xing', '1', str(encoded)], capture_output=True, timeout=15,
        check=True, **audio._hidden())
    if not gapless:
        encoded = source
    baseline, _, _, _ = audio.load_audio(encoded)
    assert baseline['duration_seconds'] == round(FRAMES / RATE, 6)
    header = audio.probe(encoded)
    if gapless:
        assert header['duration_seconds'] - baseline['duration_seconds'] > .02
    destination = tmp_path / 'worker'; destination.mkdir()
    worker = load(name)
    return worker, encoded, destination, baseline, header, {
        'source': str(encoded), 'source_sha256': file_hash(encoded), 'destination': str(destination)}


def lyric_case(tmp_path, monkeypatch, backend, *, gapless=True):
    worker, source, destination, baseline, header, job = source_case(tmp_path, monkeypatch, 'lyrics_worker.py', gapless=gapless)
    manifest = {'sha256': 'a' * 64, 'language_vocabulary': ['en'],
        'assets': {'model.bin': {'sha256': 'a' * 64}}, 'semantics': {'language_codes': ['en']}}
    calls = []
    class Model:
        model = SimpleNamespace(compute_type='int8')
        dims = SimpleNamespace(n_mels=80)
        logger = logging.getLogger('_native_clock_asr_' + uuid.uuid4().hex)
        def detect_language(self, mel): return None, {'en': 1.}
        def transcribe(self, y, **kwargs):
            calls.append((len(y), kwargs))
            if backend == 'base': return {'segments': []}
            return iter([]), SimpleNamespace(language='en', language_probability=1., all_language_probs=[('en', 1.)])
    model = Model()
    monkeypatch.setattr(worker, '_backend', lambda name: (lambda: manifest, lambda: (model, manifest)))
    whisper = ModuleType('whisper')
    whisper.pad_or_trim = lambda y: y
    whisper.log_mel_spectrogram = lambda y, **kw: y
    monkeypatch.setitem(sys.modules, 'whisper', whisper)
    vocal = destination / 'sound-evidence.json'
    atomic_json(vocal, {'status': 'complete', 'source_sha256': job['source_sha256'],
        'duration_seconds': baseline['duration_seconds'], 'analysis': {'model': {'assets': {}},
        'intervals': [{'start_seconds': 0., 'end_seconds': baseline['duration_seconds'], 'vocal_score': .8}]}})
    job.update(backend=backend, vocal_evidence_path=str(vocal))
    return worker, source, destination, baseline, header, job, calls


@pytest.mark.parametrize('backend', BACKENDS)
def test_all_lyric_backends_accept_gapless_native_clock_and_keep_uncertain_empty_text(tmp_path, monkeypatch, backend):
    worker, source, out, baseline, header, job, calls = lyric_case(tmp_path, monkeypatch, backend)
    original = source.read_bytes()
    result = worker.work(job)
    assert calls and source.read_bytes() == original
    assert result['status'] == 'complete' and result['duration_seconds'] == baseline['duration_seconds']
    assert result['source_timeline']['frames'] == FRAMES and result['source_timeline']['sample_rate_hz'] == RATE
    assert result['source_timeline']['container_duration_seconds'] == header['duration_seconds']
    assert all(row['segments'] == [] and row['status'] == 'unintelligible_or_uncertain' for row in result['windows'])
    assert json.loads((out / 'lyrics.json').read_bytes()) == result


@pytest.mark.parametrize('backend', BACKENDS)
def test_lyric_canonical_shortfall_beyond_original20ms_bound_still_rejected(tmp_path, monkeypatch, backend):
    worker, _, out, _, _, job, calls = lyric_case(tmp_path, monkeypatch, backend)
    decode = worker.decode_file
    def shorter(*args, **kwargs):
        decode(*args, **kwargs)
        y, rate = sf.read(args[1], dtype='float32')
        sf.write(args[1], y[:-1000], rate, subtype='FLOAT')
    monkeypatch.setattr(worker, 'decode_file', shorter)
    with pytest.raises(ValueError, match='canonical|timeline'): worker.work(job)
    assert calls == [] and not (out / 'lyrics.json').exists()


@pytest.mark.parametrize('backend', BACKENDS)
def test_lyric_source_mutation_during_actual_decode_cannot_publish(tmp_path, monkeypatch, backend):
    worker, source, out, _, _, job, calls = lyric_case(tmp_path, monkeypatch, backend, gapless=False)
    decode = worker.decode_file
    def changed(*args, **kwargs):
        decode(*args, **kwargs)
        with source.open('ab') as stream: stream.write(b'changed-original-source')
    monkeypatch.setattr(worker, 'decode_file', changed)
    with pytest.raises(ValueError, match='source.*changed|Source.*changed'): worker.work(job)
    assert file_hash(source) != job['source_sha256']
    assert calls == [] and not (out / 'lyrics.json').exists()


def test_small_lyric_canonical_shortfall_retains_native_source_and_uncovered_tail(tmp_path, monkeypatch):
    worker, _, _, baseline, _, job, calls = lyric_case(tmp_path, monkeypatch, 'base')
    decode = worker.decode_file
    def shorter(*args, **kwargs):
        decode(*args, **kwargs)
        y, rate = sf.read(args[1], dtype='float32')
        sf.write(args[1], y[:-2], rate, subtype='FLOAT')
    monkeypatch.setattr(worker, 'decode_file', shorter)
    result = worker.work(job)
    assert calls and result['duration_seconds'] == baseline['duration_seconds']
    assert result['windows'][-1]['end_seconds'] < result['duration_seconds']
    assert result['windows'][-1]['segments'] == []


def test_sound_worker_passes_native_clock_to_classifier_and_publishes_original_clock(tmp_path, monkeypatch):
    worker, _, out, baseline, header, job = source_case(tmp_path, monkeypatch, 'vocal_worker.py')
    calls = []
    def classify(source, duration, **kw):
        calls.append(duration)
        return {'model': {'assets': {}}, 'window_seconds': 2, 'decision_policy': 'controlled-learned-boundary',
            'intervals': [{'start_seconds': 0., 'end_seconds': duration, 'vocal_score': .8}]}
    monkeypatch.setattr(worker, 'analyze_sounds', classify)
    result = worker.work(job)
    assert calls == [baseline['duration_seconds']]
    assert result['duration_seconds'] == baseline['duration_seconds']
    assert result['source_timeline']['frames'] == FRAMES
    assert result['source_timeline']['container_duration_seconds'] == header['duration_seconds']
    assert json.loads((out / 'sound-evidence.json').read_bytes()) == result


def test_sound_original_source_change_still_rejected_after_classifier(tmp_path, monkeypatch):
    worker, source, out, _, _, job = source_case(tmp_path, monkeypatch, 'vocal_worker.py')
    calls = []
    def changed(source, duration, **kw):
        calls.append(duration)
        with Path(source).open('ab') as stream: stream.write(b'changed')
        return {'model': {}, 'window_seconds': 2, 'decision_policy': 'controlled'}
    monkeypatch.setattr(worker, 'analyze_sounds', changed)
    with pytest.raises(ValueError, match='changed'): worker.work(job)
    assert len(calls) == 1 and not (out / 'sound-evidence.json').exists()


def turbo_case(tmp_path, monkeypatch):
    worker, source, out, baseline, header, job = source_case(tmp_path, monkeypatch, 'turbo_probe_worker.py')
    manifest = {'identity': 'controlled-checkpoint-boundary'}
    calls = []
    class Model:
        model = SimpleNamespace(compute_type='int8')
        logger = logging.getLogger('_native_clock_turbo_' + uuid.uuid4().hex)
        def transcribe(self, y, **kwargs):
            calls.append(len(y))
            return iter([]), SimpleNamespace(language='en', language_probability=1., all_language_probs=[('en', 1.)])
    monkeypatch.setattr(worker, 'load_turbo_model', lambda: (Model(), manifest))
    monkeypatch.setattr(worker, 'installed_turbo_model', lambda: manifest)
    return worker, source, out, baseline, header, job, calls


def test_forced_turbo_probe_accepts_native_clock_without_changing_decoder_policy(tmp_path, monkeypatch):
    worker, _, out, baseline, header, job, calls = turbo_case(tmp_path, monkeypatch)
    result = worker.work(job)
    assert calls and result['duration_seconds'] == baseline['duration_seconds']
    assert result['source_header_duration_seconds'] == header['duration_seconds']
    assert result['source_timeline']['frames'] == FRAMES
    assert result['accepted_segments'] == [] and result['transcription_status'] == 'unintelligible_or_uncertain'
    assert result['configuration']['outer_vocal_gate_bypassed'] is True
    assert json.loads((out / 'turbo-probe.json').read_bytes()) == result


def test_forced_turbo_probe_keeps_original20ms_canonical_bound(tmp_path, monkeypatch):
    worker, _, out, _, _, job, calls = turbo_case(tmp_path, monkeypatch)
    decode = worker.decode_file
    def shorter(*args, **kwargs):
        decode(*args, **kwargs)
        y, rate = sf.read(args[1], dtype='float32'); sf.write(args[1], y[:-1000], rate, subtype='FLOAT')
    monkeypatch.setattr(worker, 'decode_file', shorter)
    with pytest.raises(ValueError): worker.work(job)
    assert calls == [] and not (out / 'turbo-probe.json').exists()


def probe_case(tmp_path, monkeypatch):
    worker, source, out, baseline, header, job = source_case(tmp_path, monkeypatch, 'veracity_probe_worker.py')
    from djai import veracity_network as network
    calls = []
    manifest = {'identity': 'controlled-voice-probe-checkpoint'}
    class Model:
        def load_tensor_state(self, state): return self
        def eval(self): return self
    monkeypatch.setattr(network, 'build_network', Model)
    def logits(model, y, **kw):
        calls.append(len(y)); return np.zeros(1 + len(y) // 315, dtype='float32')
    monkeypatch.setattr(network, 'predict_logits', logits)
    monkeypatch.setattr(worker, 'load_veracity_state', lambda: ({}, manifest))
    monkeypatch.setattr(worker, 'installed_veracity_model', lambda: manifest)
    return worker, source, out, baseline, header, job, calls


def test_voice_probe_accepts_same_native_clock_and_retains_canonical_geometry(tmp_path, monkeypatch):
    worker, _, out, baseline, header, job, calls = probe_case(tmp_path, monkeypatch)
    result = worker.work(job)
    assert calls and result['source_duration_seconds'] == baseline['duration_seconds']
    assert result['source_timeline']['frames'] == FRAMES
    assert result['source_timeline']['container_duration_seconds'] == header['duration_seconds']
    assert result['canonical']['frames'] == (FRAMES + 1) // 2
    assert json.loads((out / 'veracity-probe.json').read_bytes()) == result


def test_voice_probe_keeps_original20ms_canonical_bound(tmp_path, monkeypatch):
    worker, _, out, _, _, job, calls = probe_case(tmp_path, monkeypatch)
    decode = worker.decode_file
    def shorter(*args, **kwargs):
        decode(*args, **kwargs)
        y, rate = sf.read(args[1], dtype='float32'); sf.write(args[1], y[:-1000], rate, subtype='FLOAT')
    monkeypatch.setattr(worker, 'decode_file', shorter)
    with pytest.raises(ValueError): worker.work(job)
    assert calls == [] and not (out / 'veracity-probe.json').exists()
