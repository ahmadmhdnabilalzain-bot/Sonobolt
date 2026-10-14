"""Source-only RoEx one-song pilot candidate; no command-line live entry point.

Caller supplies a persistent, exclusively owned ledger and private read URLs.
No request retries, audio downloads, mastering or public raw-response output.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

PILOT_ID = 'right-now-roex-100-credit-20261014'
SOURCE_SHA256 = 'f43885a16204e153bcd95b6f83f98bbb61eb4f52a3f6b20d52964a5705fb7227'
OPERATIONS = (('analysis_baseline', 10), ('analysis_clipped_control', 10), ('separation_optional', 75))
MAX_RESERVED = 95
CLIENT_SHA256 = 'ca67d17d05f9f8a8c6cdd4d9d2aa337cee0af0f87df656fe9a16458563d928be'


class Refused(RuntimeError):
    """Safe exception: never contains credentials, paths or capability URLs."""


def client():
    path = Path(__file__).with_name('roex_client.py')
    if hashlib.sha256(path.read_bytes()).hexdigest() != CLIENT_SHA256:
        raise Refused('Client source changed.')
    spec = importlib.util.spec_from_file_location('roex_bounded_transport', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def strict_json(data):
    def pairs(rows):
        result = {}
        for name, value in rows:
            if name in result:
                raise ValueError
            result[name] = value
        return result
    try:
        return json.loads(data, object_pairs_hook=pairs,
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, UnicodeError, RecursionError):
        raise Refused('Invalid ledger JSON.') from None


def read_url(value):
    # Only provider storage, never a user-selected private-network URL.
    try:
        parsed = urlsplit(value)
        if (parsed.scheme != 'https' or parsed.hostname != 'storage.googleapis.com'
                or parsed.port not in (None, 443) or parsed.username is not None
                or parsed.password is not None or parsed.fragment or not parsed.path
                or not parsed.query or '\\' in value
                or any(ord(c) <= 32 or ord(c) > 126 for c in value)):
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise Refused('Expected a private provider-issued storage capability.') from None
    return value


def upload_approved_audio(key, path, *, timeout=120, transport=None):
    """Validate BOTH provider capabilities and success before any private PUT.

    Keep the reused transport's bytes unchanged. The narrow wrapper admits only
    provider storage and refuses missing/failed helper status before delegating.
    """
    module = client()
    actual = transport or module._transport
    def guarded(request, seconds, maximum_bytes):
        if request.get_method() == 'PUT':
            read_url(request.full_url)
            if request.get_header('X-api-key') is not None:
                raise Refused('Storage request must not carry API credentials.')
        status, data = actual(request, seconds, maximum_bytes)
        if request.get_method() == 'POST' and request.full_url == module.API_ROOT + '/upload':
            if status == 200 and isinstance(data, bytes) and len(data) <= maximum_bytes:
                decoded = module._decode(data, key)
                if decoded.get('error') is not False:
                    raise Refused('Upload helper did not establish success.')
                read_url(decoded.get('signed_url'))
                read_url(decoded.get('readable_url'))
        return status, data
    try:
        return module.upload_audio(key, path, timeout=timeout, transport=guarded)
    except module.RoexError:
        raise Refused('Approved upload refused or uncertain; no retry permitted.') from None


def append(path, row):
    data = (json.dumps(row, allow_nan=False, sort_keys=True) + '\n').encode()
    with path.open('ab') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def initialize_ledger(path, authorized_run_id):
    """Explicit operator provisioning, never automatic inside an API operation.

    The caller must preserve this file across runner destruction. Deleting it
    does not create permission for another pilot. Initial provisioning is not
    a network or audio operation.
    """
    if not isinstance(authorized_run_id, str) or not re.fullmatch('[0-9]{1,20}', authorized_run_id):
        raise Refused('Exact authorized workflow run ID required.')
    with Path(path).open('xb') as handle:
        handle.write((json.dumps({'pilot_id': PILOT_ID, 'source_sha256': SOURCE_SHA256,
            'authorized_run_id': authorized_run_id, 'approved_credits': 100,
            'maximum_reserved_credits': MAX_RESERVED}, sort_keys=True) + '\n').encode())
        handle.flush()
        os.fsync(handle.fileno())


def ledger_rows(path, run_id, run_attempt):
    if run_attempt != '1':
        raise Refused('Workflow reruns cannot submit charged operations.')
    try:
        data = path.read_bytes()
        if not data.endswith(b'\n') or len(data) > 65536:
            raise ValueError
        rows = [strict_json(line) for line in data.decode().splitlines()]
        expected = {'pilot_id': PILOT_ID, 'source_sha256': SOURCE_SHA256,
            'authorized_run_id': run_id, 'approved_credits': 100,
            'maximum_reserved_credits': MAX_RESERVED}
        if not rows or rows[0] != expected:
            raise ValueError
        reserved = []
        outcomes = set()
        for row in rows[1:]:
            if row.get('event') == 'reserved':
                index = len(reserved)
                if (index >= len(OPERATIONS) or row.get('operation') != OPERATIONS[index][0]
                        or type(row.get('credits')) is not int or row['credits'] != OPERATIONS[index][1]
                        or not re.fullmatch('[0-9a-f]{64}', row.get('media_sha256', ''))):
                    raise ValueError
                reserved.append(row['operation'])
            elif row.get('event') == 'outcome':
                if (row.get('operation') not in reserved or row['operation'] in outcomes
                        or row.get('status') not in ('received', 'unknown')):
                    raise ValueError
                outcomes.add(row['operation'])
            else:
                raise ValueError
        return rows, reserved
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        raise Refused('Persistent pilot ledger missing or invalid; no request permitted.') from None


def analyse_once(key, private_url, media_sha256, ledger_path, *, operation, run_id,
                 run_attempt='1', transport=None):
    """One reserved analysis. Return sanitized typed results; caller persists ledger.

    The workflow must preserve the reservation outside its ephemeral disk BEFORE
    invoking this function, or use an externally durable mounted ledger. The
    candidate source workflow deliberately does not provide a live execution job.
    """
    if operation not in dict(OPERATIONS) or operation == 'separation_optional':
        raise Refused('Only the two frozen analysis operations are implemented.')
    if not isinstance(media_sha256, str) or not re.fullmatch('[0-9a-f]{64}', media_sha256):
        raise Refused('Frozen approved input hash required.')
    read_url(private_url)
    module = client()
    module._key(key)
    path = Path(ledger_path)
    lock = path.with_suffix('.lock')
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        rows, reserved = ledger_rows(path, run_id, run_attempt)
        if len(reserved) >= 2 or operation != OPERATIONS[len(reserved)][0]:
            raise Refused('Operation already reserved or outside frozen order.')
        if any(row.get('event') == 'outcome' and row.get('status') != 'received' for row in rows):
            raise Refused('Earlier request uncertain; no additional charged calls permitted.')
        if len(reserved) and not any(row.get('event') == 'outcome'
                and row.get('operation') == reserved[-1] and row.get('status') == 'received' for row in rows):
            raise Refused('Earlier operation has no completed diagnosis.')
        append(path, {'event': 'reserved', 'operation': operation,
            'credits': 10, 'media_sha256': media_sha256})
        try:
            raw = module.submit_mix_analysis(key, private_url, musical_style='RNB',
                is_master=True, timeout=120, transport=transport)
            result = module.extract_mix_analysis_result(raw)
            payload = {k: v for k, v in result['payload'].items()
                if k not in ('summary', 'musical_style', 'mix_style')}
            row = {'event': 'outcome', 'operation': operation, 'status': 'received',
                'professional_qualified': False, 'payload': payload}
        except Exception:
            row = {'event': 'outcome', 'operation': operation, 'status': 'unknown',
                'professional_qualified': False}
        append(path, row)
        return row
    finally:
        lock.unlink()
