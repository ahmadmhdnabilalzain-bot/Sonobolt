"""Offline request-boundary tests; no provider or audio-judgment qualification."""
import importlib.util
import io
import json
from pathlib import Path
import urllib.error

import pytest


def client():
    path = Path(__file__).parents[1] / 'roex_client.py'
    if not path.exists():
        pytest.fail('Missing isolated opt-in RoEx client')
    spec = importlib.util.spec_from_file_location('roex_client', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def response(payload=None):
    return {'error': False, 'message': 'Successfully initiated a diagnosis task.',
            'mixDiagnosisResults': {'completion_time': '2025-03-17 11:05:18', 'error': False,
            'payload': payload or {'clipping': 'MINOR', 'integrated_loudness_lufs': -8.88,
                'peak_loudness_dbfs': 1.3, 'sample_rate': 44100, 'mono_compatible': True,
                'phase_issues': False, 'stereo_field': 'STEREO_UPMIX',
                'tonal_profile': {'bass_frequency': 'LOW'}, 'summary': {'clipping': 'Minor clipping.'}}}}


def test_mix_analysis_uses_documented_post_payload_and_returns_technical_result():
    module = client()
    calls = []
    def transport(request, timeout, maximum_bytes):
        calls.append(request)
        return 200, json.dumps(response()).encode()
    submitted = module.submit_mix_analysis('offline-test-key', 'https://storage.googleapis.com/b/a.wav?sig=opaque',
                                           musical_style='RNB', is_master=True, transport=transport)
    result = module.extract_mix_analysis_result(submitted)
    assert result['payload']['integrated_loudness_lufs'] == -8.88
    assert result['scope'] == 'technical_mix_analysis'
    assert result['professional_qualified'] is False
    assert len(calls) == 1
    request = calls[0]
    assert request.full_url == 'https://tonn.roexaudio.com/mixanalysis'
    assert request.get_method() == 'POST'
    assert request.get_header('X-api-key') == 'offline-test-key'
    assert json.loads(request.data) == {'mixDiagnosisData': {
        'audioFileLocation': 'https://storage.googleapis.com/b/a.wav?sig=opaque',
        'musicalStyle': 'RNB', 'isMaster': True}}


def test_upload_uses_opaque_filename_and_keeps_api_key_off_storage_request(tmp_path):
    module = client()
    source = tmp_path / 'private song title.wav'
    source.write_bytes(b'RIFF' + bytes(4) + b'WAVE' + bytes(100))
    calls = []
    def transport(request, timeout, maximum_bytes):
        calls.append(request)
        if request.full_url == 'https://tonn.roexaudio.com/upload':
            return 200, json.dumps({'error': False, 'signed_url': 'https://storage.googleapis.com/b/f?signature=upload',
                                   'readable_url': 'https://storage.googleapis.com/b/f?signature=read'}).encode()
        return 200, b''
    result = module.upload_audio('offline-test-key', source, transport=transport)
    assert result['readable_url'] == 'https://storage.googleapis.com/b/f?signature=read'
    assert result['bytes'] == 112
    assert len(calls) == 2
    payload = json.loads(calls[0].data)
    assert payload['filename'].endswith('.wav')
    assert 'private' not in payload['filename']
    assert '/' not in payload['filename']
    assert payload['contentType'] == 'audio/wav'
    assert calls[1].get_method() == 'PUT'
    assert calls[1].data == source.read_bytes()
    assert calls[1].get_header('X-api-key') is None
    assert calls[1].get_header('Authorization') is None


@pytest.mark.parametrize('key', [None, '', ' ', 'key\r\nInjected: x', 'x' * 513])
def test_absent_or_invalid_key_cannot_start_transport(key):
    module = client()
    calls = []
    with pytest.raises(module.RoexError):
        module.submit_mix_analysis(key, 'https://storage.googleapis.com/b/f.wav', transport=lambda *a: calls.append(a))
    assert calls == []


@pytest.mark.parametrize('url', ['http://storage.googleapis.com/b/f', 'https://user:secret@example.com/f',
    'https://localhost/f', 'https://127.0.0.1/f', 'https://169.254.169.254/f',
    'https://tonn.roexaudio.com/f', 'https://storage.googleapis.com/f#fragment',
    'https://storage.googleapis.com/f\nInjected'])
def test_invalid_audio_url_is_rejected_before_network(url):
    module = client()
    calls = []
    with pytest.raises(module.RoexError):
        module.submit_mix_analysis('offline-test-key', url, transport=lambda *a: calls.append(a))
    assert calls == []


@pytest.mark.parametrize('style,master', [('HIPHOP_GRIME', True), ('UNKNOWN', True), ('RNB', 1)])
def test_invalid_analysis_options_are_rejected_before_network(style, master):
    module = client()
    calls = []
    with pytest.raises(module.RoexError):
        module.submit_mix_analysis('offline-test-key', 'https://storage.googleapis.com/f.wav',
                                  musical_style=style, is_master=master, transport=lambda *a: calls.append(a))
    assert calls == []


def test_unhashable_style_has_a_safe_preflight_error():
    module = client()
    with pytest.raises(module.RoexError):
        module.submit_mix_analysis('offline-test-key', 'https://storage.googleapis.com/f.wav', musical_style={})


@pytest.mark.parametrize('kind', ['http', 'redirect', 'timeout', 'body', 'oversize', 'nan', 'duplicate'])
def test_transport_failure_is_sanitized_and_never_retried(kind):
    module = client()
    calls = []
    def transport(request, timeout, maximum_bytes):
        calls.append(request)
        if kind == 'http':
            raise urllib.error.HTTPError(request.full_url, 401, 'offline-test-key', {}, io.BytesIO(b'offline-test-key'))
        if kind == 'timeout': raise TimeoutError('offline-test-key')
        if kind == 'redirect': return 302, b'offline-test-key'
        if kind == 'body': return 500, b'offline-test-key'
        if kind == 'oversize': return 200, b'x' * (maximum_bytes + 1)
        if kind == 'nan': return 200, b'{"error":false,"value":NaN}'
        return 200, b'{"error":false,"error":true}'
    with pytest.raises(module.RoexError) as error:
        module.submit_mix_analysis('offline-test-key', 'https://storage.googleapis.com/f.wav', transport=transport)
    assert 'offline-test-key' not in str(error.value)
    assert len(calls) == 1


def test_redirect_handler_refuses_redirect_without_following_it():
    module = client()
    handler = module.NoRedirect()
    assert handler.redirect_request(None, None, 302, 'redirect', {}, 'https://other.example/x') is None


@pytest.mark.parametrize('change', ['error', 'result_error', 'no_payload', 'unknown_only', 'boolean_number', 'nan', 'bad_clipping'])
def test_results_do_not_promote_failed_or_malformed_diagnosis(change):
    module = client()
    row = response()
    if change == 'error': row['error'] = True
    if change == 'result_error': row['mixDiagnosisResults']['error'] = True
    if change == 'no_payload': row['mixDiagnosisResults'].pop('payload')
    if change == 'unknown_only': row['mixDiagnosisResults']['payload'] = {'approval': 'perfect'}
    if change == 'boolean_number': row['mixDiagnosisResults']['payload']['integrated_loudness_lufs'] = True
    if change == 'nan': row['mixDiagnosisResults']['payload']['integrated_loudness_lufs'] = float('nan')
    if change == 'bad_clipping': row['mixDiagnosisResults']['payload']['clipping'] = 'PERFECT'
    with pytest.raises(module.RoexError): module.extract_mix_analysis_result(row)


def test_task_id_without_inline_result_has_no_guessed_polling_flow():
    module = client()
    with pytest.raises(module.RoexError):
        module.extract_mix_analysis_result({'error': False, 'task_id': 'opaque'})


@pytest.mark.parametrize('kind', ['empty', 'too_large', 'wrong_extension', 'wrong_magic', 'bad_urls'])
def test_upload_preflight_and_returned_urls_fail_closed(tmp_path, kind):
    module = client()
    source = tmp_path / ('clip.txt' if kind == 'wrong_extension' else 'clip.wav')
    source.write_bytes(b'' if kind == 'empty' else b'RIFF' + bytes(4) + b'WAVE' + bytes(20))
    if kind == 'too_large':
        with source.open('r+b') as handle: handle.truncate(module.MAX_AUDIO_BYTES + 1)
    if kind == 'wrong_magic': source.write_bytes(b'not wav data')
    calls = []
    def transport(request, timeout, maximum_bytes):
        calls.append(request)
        return 200, json.dumps({'signed_url': 'http://evil.example/upload',
                               'readable_url': 'https://storage.googleapis.com/f'}).encode()
    with pytest.raises(module.RoexError): module.upload_audio('offline-test-key', source, transport=transport)
    assert len(calls) == (1 if kind == 'bad_urls' else 0)


def test_provider_credential_echo_is_redacted_before_returning_response():
    module = client()
    row = response()
    row['mixDiagnosisResults']['payload']['summary']['clipping'] = 'echo offline-test-key'
    returned = module.submit_mix_analysis('offline-test-key', 'https://storage.googleapis.com/f.wav',
                                         transport=lambda *a: (200, json.dumps(row).encode()))
    assert 'offline-test-key' not in json.dumps(returned)
