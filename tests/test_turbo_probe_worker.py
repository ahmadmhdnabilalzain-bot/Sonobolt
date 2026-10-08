import copy
import builtins
import json
import logging
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from djai.cache import file_hash
import djai.turbo_probe_worker as worker


def segment(**changes):
    return SimpleNamespace(**dict({'start': 0., 'end': .2, 'text': ' كلمة ',
        'avg_logprob': -.5, 'no_speech_prob': .1, 'words': [], 'tokens': object()}, **changes))


class FakeModel:
    def __init__(self, segments):
        self.segments = segments
        self.calls = []
        self.skips = 0
        self.on_iterate = lambda: None
        self.logger = logging.getLogger('djai-turbo-resource-probe-test')
        self.logger.setLevel(logging.WARNING)
        self.info = SimpleNamespace(language='ar', language_probability=.9,
                                    all_language_probs=[('ar', .9), ('en', .1)])

    def transcribe(self, audio, **kwargs):
        self.calls.append({'parameters': kwargs, 'audio': audio.copy()})
        def lazy():
            self.on_iterate()
            for _ in range(self.skips):
                self.logger.debug('No speech threshold is met (%f > %f)', .9, .6)
            yield from self.segments
        return lazy(), self.info


@pytest.fixture
def setup_probe(tmp_path, monkeypatch):
    source = tmp_path / 'source.wav'
    sf.write(source, np.zeros(4000), 16000, subtype='FLOAT')
    destination = tmp_path / 'job'
    destination.mkdir()
    job = {'source': str(source), 'source_sha256': file_hash(source), 'destination': str(destination)}
    model = FakeModel([segment()])
    manifest = {'repository': 'mock/turbo', 'revision': 'fixed', 'assets': {'model.bin': {'sha256': 'b'*64}}}
    calls = {'load': 0, 'decode': 0}
    def decode(path, target, *, sample_rate, channels):
        calls['decode'] += 1
        assert sample_rate == 16000 and channels == 1
        audio, rate = sf.read(path, dtype='float32')
        sf.write(target, audio, rate, subtype='FLOAT')
    def load():
        calls['load'] += 1
        return model, manifest
    monkeypatch.setattr(worker, 'decode_file', decode)
    monkeypatch.setattr(worker, 'load_turbo_model', load)
    monkeypatch.setattr(worker, 'installed_turbo_model', lambda: copy.deepcopy(manifest))
    monkeypatch.setattr(worker, 'fingerprint', lambda config: 'c'*64)
    return SimpleNamespace(job=job, model=model, manifest=manifest, calls=calls,
        source=source, destination=destination, decode=decode)


def test_fixed_small_diagnostic_parameters_and_forced_silence_decoding(setup_probe):
    s = setup_probe
    before = s.source.read_bytes()
    result = worker.work(s.job)
    assert s.model.calls[0]['parameters'] == {'language': None, 'task': 'transcribe',
        'word_timestamps': True, 'temperature': 0, 'beam_size': 3,
        'condition_on_previous_text': False, 'vad_filter': False}
    assert np.all(s.model.calls[0]['audio'] == 0)  # Silence still reaches this explicit probe.
    assert s.calls == {'load': 1, 'decode': 1}
    assert result['configuration']['forced_decoding']
    assert result['configuration']['outer_vocal_gate_bypassed']
    assert result['configuration']['outer_silence_gate_bypassed']
    assert result['configuration']['reference_prompt'] is None
    assert result['configuration']['checkpoint_profile'] == 'published-fp16'
    assert result['configuration']['runtime_reported_compute_type'] is None
    assert result['configuration']['runtime_compute_type_status'] == 'unavailable'
    assert result['canonical']['frames'] == 4000 and result['duration_seconds'] == .25
    assert result['accepted_segments'][0]['text'] == ' كلمة '
    assert result['model'] == s.manifest
    assert s.source.read_bytes() == before
    assert json.loads((s.destination/'turbo-probe.json').read_text(encoding='utf-8')) == result
    assert json.loads((s.destination/'worker-progress.json').read_text(encoding='utf-8'))['stage'] == 'complete'


def test_accepted_and_rejected_decoder_candidates_stay_separate(setup_probe):
    s = setup_probe
    s.model.segments = [segment(text='accepted'), segment(text='raw rejected', avg_logprob=-2),
                        segment(text='high no-speech', no_speech_prob=.9)]
    result = worker.work(s.job)
    assert [row['text'] for row in result['accepted_segments']] == ['accepted']
    diagnostics = result['decoder_diagnostics']
    assert diagnostics['decoder_segment_count'] == 3
    assert [row['text'] for row in diagnostics['rejected_segments']] == ['raw rejected', 'high no-speech']
    assert diagnostics['rejection_reason_counts'] == {'low_avg_logprob': 1, 'high_no_speech_prob': 1}
    assert result['transcription_status'] == 'transcribed_candidate'


def test_lazy_upstream_skips_are_bounded_and_logger_is_restored(setup_probe):
    s = setup_probe
    s.model.segments = []
    s.model.skips = 130
    before = list(s.model.logger.handlers), s.model.logger.level
    result = worker.work(s.job)
    events = result['decoder_diagnostics']['internal_skip_events']
    assert events['count'] == 130 and len(events['events']) == 128 and events['truncated']
    assert result['accepted_segments'] == []
    assert result['transcription_status'] == 'unintelligible_or_uncertain'
    assert (list(s.model.logger.handlers), s.model.logger.level) == before


def test_raw_diagnostic_caps_do_not_truncate_accepted_text(setup_probe):
    s = setup_probe
    long_text = 'x' * 9000
    s.model.segments = [segment(text=long_text)] + [segment() for _ in range(129)]
    result = worker.work(s.job)
    diagnostic = result['decoder_diagnostics']
    assert len(result['accepted_segments']) == 130
    assert result['accepted_segments'][0]['text'] == long_text
    assert len(diagnostic['decoder_segments']) == 128 and diagnostic['diagnostic_segments_omitted'] == 2
    assert len(diagnostic['decoder_segments'][0]['text']) == 8192
    assert diagnostic['diagnostic_texts_truncated'] == 1


def test_word_dataclasses_and_invalid_finite_metadata_are_json_safe(setup_probe):
    s = setup_probe
    word = SimpleNamespace(start=.01, end=.15, word='كلمة', probability=.8)
    bad_word = SimpleNamespace(start=.01, end=.15, word='bad', probability=float('nan'))
    s.model.segments = [segment(words=[word, bad_word]), segment(avg_logprob=float('nan'))]
    s.model.info.language_probability = float('inf')
    s.model.info.all_language_probs = [('ar', float('nan')), ('en', .1)]
    result = worker.work(s.job)
    assert result['accepted_segments'][0]['words'][0]['text'] == 'كلمة'
    assert len(result['accepted_segments'][0]['words']) == 1
    assert result['decoder_diagnostics']['rejected_segments'][0]['avg_logprob'] is None
    assert result['detected_language']['score'] is None
    assert result['language_hypotheses'][0]['score'] is None
    json.dumps(result, allow_nan=False)


def test_language_hypotheses_preserve_bounded_upstream_order(setup_probe):
    s = setup_probe
    s.model.info.all_language_probs = [('ja', .2), ('ar', .7), ('en', .05), ('fr', .02), ('de', .01), ('es', .01)]
    result = worker.work(s.job)
    assert [row['code'] for row in result['language_hypotheses']] == ['ja', 'ar', 'en', 'fr', 'de']
    assert result['language_diagnostics']['omitted_count'] == 1


@pytest.mark.parametrize('duration', [0, -1, 30.000001, float('nan'), float('inf'), True])
def test_source_duration_bound_precedes_decode_or_load(setup_probe, monkeypatch, duration):
    s = setup_probe
    # This unit boundary tests the worker's native-clock envelope validation;
    # genuine decoding and header separation are covered by clock regressions.
    monkeypatch.setattr(worker, 'native_decoded_timeline', lambda path, **kw: {
        'source_sha256': s.job['source_sha256'], 'source_duration_seconds': duration,
        'source_timeline': {'method': 'native_decoded_frame_count', 'frames': 4000,
            'sample_rate_hz': 16000, 'channels': 1, 'duration_seconds': duration,
            'container_duration_seconds': .25}})
    with pytest.raises(ValueError, match='at most 30 seconds'):
        worker.work(s.job)
    assert s.calls == {'decode': 0, 'load': 0}


def test_changed_expected_source_fails_before_decode(setup_probe):
    s = setup_probe
    s.job['source_sha256'] = '0' * 64
    with pytest.raises(ValueError, match='identity mismatch'):
        worker.work(s.job)
    assert s.calls == {'decode': 0, 'load': 0}


def test_source_changed_during_preparation_prevents_model_load(setup_probe, monkeypatch):
    s = setup_probe
    def decode(*args, **kwargs):
        s.decode(*args, **kwargs)
        sf.write(s.source, np.full(4000, .1), 16000, subtype='FLOAT')
    monkeypatch.setattr(worker, 'decode_file', decode)
    with pytest.raises(ValueError, match='changed during audio preparation'):
        worker.work(s.job)
    assert s.calls['load'] == 0


def test_source_changed_during_lazy_decoding_cannot_publish_success(setup_probe):
    s = setup_probe
    s.model.on_iterate = lambda: sf.write(s.source, np.full(4000, .2), 16000, subtype='FLOAT')
    with pytest.raises(ValueError, match='source changed during model execution'):
        worker.work(s.job)
    assert not (s.destination/'turbo-probe.json').exists()


def test_canonical_changed_during_inference_is_rejected(setup_probe):
    s = setup_probe
    s.model.on_iterate = lambda: sf.write(s.destination/'canonical.wav', np.full(4000, .2), 16000, subtype='FLOAT')
    with pytest.raises(ValueError, match='canonical audio changed'):
        worker.work(s.job)


def test_model_manifest_changed_after_load_is_rejected(setup_probe):
    s = setup_probe
    s.model.on_iterate = lambda: s.manifest.update(revision='changed')
    with pytest.raises(ValueError, match='model identity changed'):
        worker.work(s.job)


@pytest.mark.parametrize('frames,rate,channels,value', [
    (480001, 16000, 1, 0), (4000, 8000, 1, 0), (4000, 16000, 2, 0),
    (4000, 16000, 1, float('nan')), (4000, 16000, 1, 1e7), (1000, 16000, 1, 0)])
def test_invalid_canonical_audio_prevents_model_load(setup_probe, monkeypatch, frames, rate, channels, value):
    s = setup_probe
    def decode(path, destination, **kwargs):
        audio = np.full((frames, channels), value, dtype=np.float32)
        sf.write(destination, audio, rate, subtype='FLOAT')
    monkeypatch.setattr(worker, 'decode_file', decode)
    with pytest.raises(ValueError):
        worker.work(s.job)
    assert s.calls['load'] == 0


def test_prompt_or_language_override_is_not_part_of_probe_interface(setup_probe):
    s = setup_probe
    s.job['language'] = 'ar'
    with pytest.raises(ValueError, match='no prompt/language overrides'):
        worker.work(s.job)


def test_lazy_decoder_failure_restores_logger(setup_probe):
    s = setup_probe
    def failure():
        s.model.logger.debug('No speech threshold is met (%f > %f)', .9, .6)
        raise RuntimeError('mock inference failure')
    s.model.on_iterate = failure
    before = list(s.model.logger.handlers), s.model.logger.level
    with pytest.raises(RuntimeError, match='mock inference failure'):
        worker.work(s.job)
    assert (list(s.model.logger.handlers), s.model.logger.level) == before
    assert not (s.destination/'turbo-probe.json').exists()


def test_decoder_caps_fail_instead_of_silently_truncating_success(monkeypatch):
    monkeypatch.setattr(worker, 'MAX_SEGMENTS', 3)
    with pytest.raises(ValueError, match='segment probe budget'):
        worker._collect_segments((segment() for _ in range(4)), lambda *a, **k: None)
    monkeypatch.setattr(worker, 'MAX_WORDS', 1)
    word = SimpleNamespace(start=0., end=.1, word='x', probability=.5)
    with pytest.raises(ValueError, match='word output'):
        worker._collect_segments([segment(words=[word, word])], lambda *a, **k: None)
    monkeypatch.setattr(worker, 'MAX_TEXT_CHARACTERS', 3)
    with pytest.raises(ValueError, match='text exceeded'):
        worker._collect_segments([segment(text='four')], lambda *a, **k: None)


def test_existing_result_is_not_overwritten(setup_probe):
    s = setup_probe
    path = s.destination/'turbo-probe.json'
    path.write_text('existing')
    with pytest.raises(ValueError, match='without a result'):
        worker.work(s.job)
    assert path.read_text() == 'existing'


def mock_prequantized_module(monkeypatch, setup):
    module = ModuleType('djai.turbo_int8_model')
    manifest = copy.deepcopy(setup.manifest)
    manifest['repository'] = 'mock/prequantized-turbo'
    calls = {'load': 0, 'verify': 0}
    def load():
        calls['load'] += 1
        return setup.model, manifest
    def verify():
        calls['verify'] += 1
        return copy.deepcopy(manifest)
    module.load_turbo_int8_model = load
    module.installed_turbo_int8_model = verify
    monkeypatch.setitem(sys.modules, module.__name__, module)
    return module, manifest, calls


@pytest.mark.parametrize('explicit', [False, True])
def test_published_profile_never_imports_optional_checkpoint_module(setup_probe, monkeypatch, explicit):
    s = setup_probe
    original_import = builtins.__import__
    def guarded_import(name, *args, **kwargs):
        if name.endswith('turbo_int8_model'):
            raise AssertionError('Default profile imported the optional checkpoint module')
        return original_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, '__import__', guarded_import)
    if explicit:
        s.job['checkpoint_profile'] = 'published-fp16'
    result = worker.work(s.job)
    assert s.calls['load'] == 1
    assert result['configuration']['checkpoint_profile'] == 'published-fp16'


def test_explicit_prequantized_dispatch_verifies_selected_manifest_and_keeps_parameters(setup_probe, monkeypatch):
    s = setup_probe
    _, manifest, calls = mock_prequantized_module(monkeypatch, s)
    s.job['checkpoint_profile'] = 'prequantized-int8'
    s.model.model = SimpleNamespace(compute_type='int8_float32')
    def wrong_verifier():
        raise AssertionError('Published checkpoint verifier must not run')
    monkeypatch.setattr(worker, 'installed_turbo_model', wrong_verifier)
    result = worker.work(s.job)
    assert s.calls['load'] == 0 and calls == {'load': 1, 'verify': 1}
    assert result['model'] == manifest
    assert result['configuration']['checkpoint_profile'] == 'prequantized-int8'
    assert result['configuration']['compute_type'] == 'int8'
    assert result['configuration']['runtime_reported_compute_type'] == 'int8_float32'
    assert result['configuration']['runtime_compute_type_status'] == 'reported'
    assert s.model.calls[0]['parameters'] == worker.TRANSCRIBE_PARAMETERS
    assert result['accepted_segments'][0]['text'] == ' كلمة '
    assert 'decoder_diagnostics' in result and (s.destination/'turbo-probe.json').is_file()


@pytest.mark.parametrize('profile', [None, True, [], {}, 'auto', 'int8'])
def test_invalid_checkpoint_profile_rejected_before_any_audio_or_model_work(setup_probe, profile):
    s = setup_probe
    s.job['checkpoint_profile'] = profile
    with pytest.raises(ValueError, match='checkpoint_profile must be'):
        worker.work(s.job)
    assert s.calls == {'load': 0, 'decode': 0}
    assert list(s.destination.iterdir()) == []


@pytest.mark.parametrize('extra', ['compute_type', 'initial_prompt', 'fallback'])
def test_other_job_overrides_rejected_for_prequantized_profile(setup_probe, extra):
    s = setup_probe
    s.job.update(checkpoint_profile='prequantized-int8', **{extra: 'override'})
    with pytest.raises(ValueError, match='optional checkpoint_profile only'):
        worker.work(s.job)
    assert s.calls == {'load': 0, 'decode': 0}


@pytest.mark.parametrize('profile', ['published-fp16', 'prequantized-int8'])
@pytest.mark.parametrize('stage', ['load', 'decode'])
def test_checkpoint_failure_propagates_without_trying_other_profile(setup_probe, monkeypatch, profile, stage):
    s = setup_probe
    module, _, prequantized_calls = mock_prequantized_module(monkeypatch, s)
    s.job['checkpoint_profile'] = profile
    attempted = []
    def failed_load():
        attempted.append(profile)
        raise RuntimeError('selected checkpoint load failed')
    if stage == 'load':
        if profile == 'published-fp16':
            monkeypatch.setattr(worker, 'load_turbo_model', failed_load)
        else:
            module.load_turbo_int8_model = failed_load
    else:
        def failed_decode():
            raise RuntimeError('selected checkpoint decode failed')
        s.model.on_iterate = failed_decode
    with pytest.raises(RuntimeError, match=f'selected checkpoint {stage} failed'):
        worker.work(s.job)
    if profile == 'published-fp16':
        assert prequantized_calls == {'load': 0, 'verify': 0}
    else:
        assert s.calls['load'] == 0
    if stage == 'load':
        assert attempted == [profile]
    assert not (s.destination/'turbo-probe.json').exists()


def test_missing_prequantized_module_is_not_replaced_by_published_checkpoint(setup_probe, monkeypatch):
    s = setup_probe
    s.job['checkpoint_profile'] = 'prequantized-int8'
    monkeypatch.setitem(sys.modules, 'djai.turbo_int8_model', None)
    with pytest.raises(ModuleNotFoundError):
        worker.work(s.job)
    assert s.calls['load'] == 0
    assert not (s.destination/'turbo-probe.json').exists()
