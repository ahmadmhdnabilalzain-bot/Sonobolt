"""Opt-in RoEx technical analysis transport, isolated from normal DJAI analysis.

Verified against https://tonn-portal.roexaudio.com/openapi.json on 2026-10-13.
POST /mixanalysis returns diagnosis inline; no analysis polling endpoint is
documented. Header authentication follows the official mix-analysis tutorial,
while Swagger lists query authentication. Header-only live compatibility has
not been verified. No credentials, retries, spending policy or approval lives
in this module. The caller owns authorization and request accounting.
"""
import ipaddress
import json
import math
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid

API_ROOT = 'https://tonn.roexaudio.com'
MAX_JSON_BYTES = 1024 * 1024
MAX_AUDIO_BYTES = 64 * 1024 * 1024
STYLES = frozenset(('ROCK', 'METAL', 'INSTRUMENTAL', 'ELECTRONIC', 'DANCE',
    'HIP_HOP_GRIME', 'POP', 'ACOUSTIC', 'BLUES', 'JAZZ', 'SOUL', 'FOLK', 'PUNK',
    'AMBIENT', 'EXPERIMENTAL', 'COUNTRY', 'FUNK', 'RNB', 'INDIE_POP', 'INDIE_ROCK',
    'HOUSE', 'TRAP', 'TECHNO', 'ORCHESTRAL', 'AFROBEAT', 'DRUM_N_BASS', 'TRANCE',
    'LO_FI', 'REGGAE', 'LATIN'))


class RoexError(RuntimeError):
    """Credential-safe local failure; remote bodies and URLs are not included."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _key(api_key):
    if (not isinstance(api_key, str) or not 1 <= len(api_key) <= 512
            or any(not 33 <= ord(character) <= 126 for character in api_key)):
        raise RoexError('A nonempty valid API key is required before network access.')
    return api_key


def _https_url(value):
    if (not isinstance(value, str) or not 1 <= len(value) <= 8192
            or any(ord(character) <= 32 or ord(character) > 126 for character in value)):
        raise RoexError('A valid HTTPS audio URL is required.')
    try:
        parsed = urllib.parse.urlsplit(value)
        hostname, port = parsed.hostname, parsed.port
        if (parsed.scheme != 'https' or not hostname or parsed.username is not None
                or parsed.password is not None or parsed.fragment or port not in (None, 443)
                or not parsed.path or '\\' in value
                or hostname == 'tonn.roexaudio.com'
                or hostname == 'localhost' or hostname.endswith(('.localhost', '.local'))):
            raise ValueError
        try:
            ipaddress.ip_address(hostname)
        except ValueError:
            if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', hostname) or '.' not in hostname:
                raise ValueError
        else:
            # Storage URLs use names, not arbitrary literal network addresses.
            raise ValueError
    except (ValueError, TypeError):
        raise RoexError('A valid public HTTPS audio URL without user credentials is required.') from None
    return value


def _finite_json(value, depth=0):
    if depth > 32:
        raise RoexError('Provider JSON nesting exceeds the client limit.')
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise RoexError('Provider JSON contains a nonfinite number.')
        return
    if isinstance(value, list):
        for child in value:
            _finite_json(child, depth + 1)
        return
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise RoexError('Provider JSON object keys must be strings.')
            _finite_json(child, depth + 1)
        return
    raise RoexError('Provider data must be finite JSON.')


def _redact(value, secret):
    if isinstance(value, str):
        return value.replace(secret, '[redacted]')
    if isinstance(value, list):
        return [_redact(child, secret) for child in value]
    if isinstance(value, dict):
        return {_redact(key, secret): _redact(child, secret) for key, child in value.items()}
    return value


def _decode(data, api_key):
    def pairs(rows):
        result = {}
        for name, value in rows:
            if name in result:
                raise ValueError('Duplicate JSON key.')
            result[name] = value
        return result
    try:
        value = json.loads(data.decode('utf-8'), object_pairs_hook=pairs,
                           parse_constant=lambda token: (_ for _ in ()).throw(ValueError()))
        _finite_json(value)
        if not isinstance(value, dict):
            raise ValueError
    except (ValueError, UnicodeError, RecursionError):
        raise RoexError('Provider response is not a valid finite JSON object.') from None
    return _redact(value, api_key)


def _transport(request, timeout, maximum_bytes):
    # One request only. Redirects cannot forward credentials or upload media.
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(request, timeout=timeout) as reply:
        data = reply.read(maximum_bytes + 1)
        return reply.status, data


def _send(request, *, timeout, maximum_bytes, accepted, transport):
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout) or not 1 <= timeout <= 300):
        raise RoexError('Request timeout must be between 1 and 300 seconds.')
    try:
        status, data = (transport or _transport)(request, timeout, maximum_bytes)
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
        raise RoexError(f'Provider HTTP failure ({status}).') from None
    except Exception:
        raise RoexError('Provider request failed; no retry was attempted.') from None
    if type(status) is not int or status not in accepted:
        raise RoexError('Provider returned an unsupported HTTP status; no retry was attempted.')
    if not isinstance(data, bytes) or len(data) > maximum_bytes:
        raise RoexError('Provider response exceeds the allowed byte limit or has an invalid type.')
    return data


def _api_request(api_key, endpoint, payload, *, timeout, transport):
    _key(api_key)
    if endpoint not in ('/upload', '/mixanalysis'):
        raise RoexError('Undocumented API action is not supported.')
    _finite_json(payload)
    body = json.dumps(payload, allow_nan=False, separators=(',', ':')).encode('utf-8')
    if len(body) > MAX_JSON_BYTES:
        raise RoexError('Request JSON exceeds the allowed byte limit.')
    request = urllib.request.Request(API_ROOT + endpoint, data=body, method='POST',
                                     headers={'X-API-Key': api_key, 'Content-Type': 'application/json'})
    data = _send(request, timeout=timeout, maximum_bytes=MAX_JSON_BYTES,
                 accepted=(200,), transport=transport)
    return _decode(data, api_key)


def upload_audio(api_key, path, *, timeout=120, transport=None):
    """Upload one bounded file using an opaque filename; return a sensitive read URL.

    Signed URLs are provider-issued capabilities. The caller must keep them out
    of public output. Only the /upload request carries X-API-Key; the storage
    PUT carries Content-Type only. File types follow the upload schema.
    """
    _key(api_key)
    try:
        source = Path(path)
        extension = source.suffix.lower()
        content_type = {'.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.flac': 'audio/flac'}.get(extension)
        if content_type is None or not source.is_file() or not 1 <= source.stat().st_size <= MAX_AUDIO_BYTES:
            raise ValueError
        with source.open('rb') as handle:
            data = handle.read(MAX_AUDIO_BYTES + 1)
        if not 1 <= len(data) <= MAX_AUDIO_BYTES:
            raise ValueError
        valid = ((extension == '.wav' and data[:4] in (b'RIFF', b'RF64') and data[8:12] == b'WAVE')
                 or (extension == '.flac' and data[:4] == b'fLaC')
                 or (extension == '.mp3' and (data[:3] == b'ID3'
                     or (len(data) >= 2 and data[0] == 255 and data[1] & 224 == 224))))
        if not valid:
            raise ValueError
    except (ValueError, TypeError, OSError):
        raise RoexError('Upload requires one bounded WAV, MP3 or FLAC file with matching header.') from None
    upload = _api_request(api_key, '/upload', {'filename': uuid.uuid4().hex + extension,
                          'contentType': content_type}, timeout=timeout, transport=transport)
    if upload.get('error') is True:
        raise RoexError('Provider refused upload preparation.')
    signed, readable = _https_url(upload.get('signed_url')), _https_url(upload.get('readable_url'))
    request = urllib.request.Request(signed, data=data, method='PUT', headers={'Content-Type': content_type})
    _send(request, timeout=timeout, maximum_bytes=MAX_JSON_BYTES, accepted=(200, 201, 204), transport=transport)
    return {'readable_url': readable, 'bytes': len(data), 'content_type': content_type}


def submit_mix_analysis(api_key, audio_url, *, musical_style='RNB', is_master=True,
                        timeout=120, transport=None):
    """One documented /mixanalysis call; diagnosis is expected inline in response."""
    _key(api_key)
    _https_url(audio_url)
    if not isinstance(musical_style, str) or musical_style not in STYLES or type(is_master) is not bool:
        raise RoexError('Analysis requires a documented musical style and boolean isMaster.')
    return _api_request(api_key, '/mixanalysis', {'mixDiagnosisData': {
        'audioFileLocation': audio_url, 'musicalStyle': musical_style, 'isMaster': is_master}},
        timeout=timeout, transport=transport)


def extract_mix_analysis_result(response):
    """Extract technical findings locally; performs no network result retrieval.

    A task ID without inline diagnosis is unsupported by this schema. No
    guessed polling endpoint is used. Provider recommendations are untrusted
    observations, not certified DJ taste or permission to alter audio.
    """
    _finite_json(response)
    if not isinstance(response, dict) or response.get('error') is not False:
        raise RoexError('Provider did not establish a successful diagnosis response.')
    result = response.get('mixDiagnosisResults')
    if not isinstance(result, dict) or result.get('error') is not False or not isinstance(result.get('payload'), dict):
        raise RoexError('Inline mix diagnosis is unavailable; no polling endpoint is documented.')
    payload = result['payload']
    numbers = ('bit_depth', 'sample_rate', 'integrated_loudness_lufs', 'peak_loudness_dbfs')
    booleans = ('mono_compatible', 'phase_issues')
    enums = {'clipping': ('NONE', 'MINOR', 'MAJOR'),
             'if_master_drc': ('LESS', 'MORE', 'OPTIMAL'),
             'if_mix_drc': ('LESS', 'MORE', 'OPTIMAL'),
             'if_master_loudness': ('LESS', 'LESS_APPLE', 'MORE', 'OPTIMAL'),
             'if_mix_loudness': ('LESS', 'MORE', 'OPTIMAL'),
             'stereo_field': ('WIDE', 'NARROW', 'BALANCED', 'MONO', 'STEREO_UPMIX')}
    allowed = set(numbers + booleans + ('musical_style', 'mix_style', 'tonal_profile', 'summary')) | set(enums)
    if not set(payload) & (set(numbers) | set(booleans) | set(enums) | {'tonal_profile'}):
        raise RoexError('Diagnosis has no documented technical observations.')
    for name in numbers:
        if name in payload and (type(payload[name]) not in (int, float) or not math.isfinite(payload[name])):
            raise RoexError('Technical measurements must be finite numbers.')
    for name in booleans:
        if name in payload and type(payload[name]) is not bool:
            raise RoexError('Technical flags must be boolean.')
    for name, choices in enums.items():
        if name in payload and payload[name] not in choices:
            raise RoexError('Technical assessment contains an undocumented category.')
    for name in ('musical_style', 'mix_style'):
        if name in payload and not isinstance(payload[name], str):
            raise RoexError('Style metadata must be a string.')
    if 'tonal_profile' in payload:
        profile = payload['tonal_profile']
        if (not isinstance(profile, dict) or not profile
                or any(key not in ('bass_frequency', 'low_mid_frequency', 'high_mid_frequency', 'high_frequency')
                       or value not in ('LOW', 'MEDIUM', 'HIGH') for key, value in profile.items())):
            raise RoexError('Tonal profile does not match documented frequency categories.')
    if 'summary' in payload and (not isinstance(payload['summary'], dict)
                                or any(not isinstance(value, str) for value in payload['summary'].values())):
        raise RoexError('Provider commentary must be a string-valued object.')
    return {'status': 'received', 'scope': 'technical_mix_analysis',
            'professional_qualified': False,
            'payload': {name: value for name, value in payload.items() if name in allowed},
            'limitations': ['Provider technical findings are not independently verified.',
                            'No localized rhythm, phrase, vocal-collision or DJ-taste assessment is established.']}
