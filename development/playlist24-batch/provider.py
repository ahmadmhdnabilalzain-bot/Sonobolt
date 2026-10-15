"""Cloud-only serial MVSEP acquisition; no analysis, edits or output downloads."""
import argparse
from contextlib import contextmanager
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import time
import urllib.parse

ORIGIN = 'https://de2.mvsep.com'
CAP = 2 * 1024**2
STATES = frozenset(('waiting', 'processing', 'distributing', 'merging', 'done', 'failed', 'not_found'))
ROLES = frozenset(('vocals', 'bass', 'drums', 'guitar', 'piano', 'other'))


class Refused(Exception):
    """Static owned refusal identifiers only."""


def number(value):
    if type(value) in (int, float):
        result = value
    elif type(value) is str and len(value) <= 32 and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', value):
        result = float(value)
    else:
        raise Refused('numeric_account_field_invalid')
    if not math.isfinite(result) or not 0 <= result <= 10**9:
        raise Refused('numeric_account_field_invalid')
    return result


def decode(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise Refused('duplicate_response_field')
            value[key] = item
        return value
    def constant(_):
        raise Refused('nonfinite_response_field')
    try:
        return json.loads(raw, object_pairs_hook=unique, parse_constant=constant)
    except (ValueError, UnicodeError, RecursionError):
        raise Refused('invalid_bounded_json') from None


def save(path, value):
    """Exclusive durable record; a partial intent also prohibits another POST."""
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    descriptor = os.open(Path(path).parent, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def load(path):
    with Path(path).open('rb') as stream:
        raw = stream.read(128 * 1024 + 1)
    if len(raw) > 128 * 1024:
        raise Refused('private_record_extent_invalid')
    return decode(raw)


@contextmanager
def serial_lock(root):
    import fcntl
    root = Path(root)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor = os.open(root / 'SERIAL.lock', os.O_WRONLY | os.O_CREAT, 0o600)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused('another_serial_client_owns_work_root') from None
        yield
    finally:
        os.close(descriptor)


class Client:
    def __init__(self, token):
        if type(token) is not str:
            raise Refused('api_key_missing')
        self.token = token.strip()
        if not 1 <= len(self.token) <= 512 or any(ord(c) <= 32 or ord(c) == 127 for c in self.token):
            raise Refused('api_key_invalid')
        import requests
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.mount('https://', requests.adapters.HTTPAdapter(max_retries=0))

    def call(self, method, endpoint, *, job_hash=None, body=None, ordinal=None):
        allowed = {('GET', '/api/app/user'), ('GET', '/api/app/algorithms'),
                   ('GET', '/api/separation/get'), ('POST', '/api/separation/create')}
        if (method, endpoint) not in allowed:
            raise Refused('provider_method_endpoint_not_allowed')
        kwargs = dict(allow_redirects=False, timeout=(10, 120 if method == 'POST' else 30),
                      stream=True, headers={'Accept': 'application/json', 'User-Agent': 'DJAI-serial-intake'})
        if endpoint == '/api/app/user':
            kwargs['params'] = {'api_token': self.token}
        elif endpoint == '/api/separation/get':
            if not valid_hash(job_hash):
                raise Refused('private_job_hash_invalid')
            kwargs['params'] = {'hash': job_hash, 'mirror': '0'}
        elif method == 'POST':
            if type(body) is not bytes or not 0 < len(body) <= 20 * 1024**2 or type(ordinal) is not int or not 1 <= ordinal <= 30:
                raise Refused('provider_upload_arguments_invalid')
            kwargs['data'] = {'api_token': self.token, 'sep_type': '63', 'output_format': '0', 'is_demo': '0'}
            kwargs['files'] = {'audiofile': (f'playlist24-{ordinal:02d}.mp3', io.BytesIO(body), 'audio/mpeg')}
        try:
            with self.session.request(method, ORIGIN + endpoint, **kwargs) as response:
                if response.status_code != 200:
                    raise Refused('provider_http_not_200')
                raw = bytearray()
                for chunk in response.iter_content(65536):
                    raw.extend(chunk)
                    if len(raw) > CAP:
                        raise Refused('provider_json_body_limit')
                return decode(bytes(raw))
        except Refused:
            raise
        except Exception:
            # Do not stringify request exceptions: they can contain the key/URL.
            raise Refused('provider_transport_unknown_outcome' if method == 'POST' else 'provider_get_transport_failed') from None


def account(payload, *, require_empty):
    if type(payload) is not dict or payload.get('success') is not True or type(payload.get('data')) is not dict:
        raise Refused('account_response_not_admitted')
    data = payload['data']
    balance = number(data.get('premium_minutes'))
    if number(data.get('premium_enabled')) != 1:
        raise Refused('existing_credit_usage_not_enabled')
    queue = data.get('current_queue')
    count = len(queue) if type(queue) is list else number(queue)
    if int(count) != count or (require_empty and count != 0):
        raise Refused('account_queue_not_empty')
    return {'balance_credits': balance, 'premium_enabled': 1, 'current_queue_count': int(count)}


def model(payload):
    rows = payload if type(payload) is list else payload.get('data') if type(payload) is dict else None
    if type(rows) is not list:
        raise Refused('algorithm_list_shape_invalid')
    matches = [row for row in rows if type(row) is dict and number(row.get('render_id')) == 63]
    if len(matches) != 1 or number(matches[0].get('orientation')) != 0 or number(matches[0].get('price_coefficient')) != 1:
        raise Refused('model63_price_or_access_changed')
    return {'render_id': 63, 'orientation': 0, 'price_coefficient': 1, 'output_format': 0}


def cost_plan(duration):
    if type(duration) not in (int, float) or not math.isfinite(duration) or not 0 < duration <= 600:
        raise Refused('source_duration_not_admitted')
    credits = max(1, math.floor(duration / 60))
    if credits > 6:
        raise Refused('per_song_ten_cent_budget_exceeded')
    return {'duration_seconds': duration, 'credits': credits, 'coefficient': 1,
            'formula': 'max(1,floor(duration_seconds/60))', 'maximum_usd_at_10_for_600': credits / 60}


def valid_hash(value):
    return type(value) is str and 1 <= len(value) <= 512 and re.fullmatch(r'[A-Za-z0-9_.-]+', value) is not None


def created(payload):
    if type(payload) is not dict or payload.get('success') is not True or type(payload.get('data')) is not dict:
        raise Refused('create_outcome_not_accepted_do_not_replay')
    job_hash = payload['data'].get('hash')
    if not valid_hash(job_hash):
        raise Refused('create_hash_unavailable_do_not_replay')
    return job_hash


def output_url(value, job_hash, role):
    """Capability retained only privately, tied to the accepted job's basename."""
    if type(value) is not str or len(value) > 4096 or any(ord(c) <= 32 or ord(c) == 127 for c in value):
        raise Refused('private_output_url_invalid')
    parsed = urllib.parse.urlsplit(value)
    if (parsed.scheme != 'https' or parsed.netloc != 'de2.mvsep.com' or parsed.query
            or parsed.fragment or '%' in parsed.path or '\\' in parsed.path
            or not job_hash.endswith('.mp3')):
        raise Refused('private_output_url_invalid')
    expected = job_hash if role == 'input' else job_hash[:-4] + '_bs6stem_mt_0_' + role + '.mp3'
    folder = 'temp' if role == 'input' else 'processed'
    if re.fullmatch(r'/storage/' + folder + r'/[0-9a-f]{2}/' + re.escape(expected), parsed.path) is None:
        raise Refused('private_output_job_or_role_mismatch')
    return value


def result_projection(payload, job_hash):
    """Typed observed schema; never retain tags, messages or arbitrary strings."""
    if not valid_hash(job_hash):
        raise Refused('private_job_hash_invalid')
    if type(payload) is not dict or type(payload.get('status')) is not str or payload['status'] not in STATES:
        raise Refused('job_state_not_admitted')
    status = payload['status']
    if payload.get('success') is not True:
        raise Refused('job_not_found_or_unavailable_no_replay')
    if status == 'done':
        data = payload.get('data')
        if (type(data) is not dict or data.get('algorithm') != 'BS Roformer SW (vocals, bass, drums, guitar, piano, other)'
                or data.get('output_format') != 'mp3 (320 kbps)' or type(data.get('input_file')) is not dict
                or type(data.get('files')) is not list or len(data['files']) != 7):
            raise Refused('completed_model_format_or_files_changed')
        original = output_url(data['input_file'].get('url'), job_hash, 'input')
        prefix = urllib.parse.urlsplit(original).path.split('/')[3]
        outputs = {}
        for row in data['files']:
            if type(row) is not dict or type(row.get('type')) is not str:
                raise Refused('completed_role_schema_invalid')
            role = row['type'].lower()
            if role not in ROLES | {'instrum'} or role in outputs or type(row.get('bytes')) is not int or not 0 < row['bytes'] <= 100 * 1024**2:
                raise Refused('completed_role_or_extent_invalid')
            url = output_url(row.get('url'), job_hash, role)
            if urllib.parse.urlsplit(url).path.split('/')[3] != prefix:
                raise Refused('completed_storage_prefix_mismatch')
            outputs[role] = {'url': url, 'bytes': row['bytes'], 'format': 'mp3'}
        if set(outputs) != ROLES | {'instrum'}:
            raise Refused('completed_role_set_incomplete')
        return {'status': 'done', 'outputs': outputs, 'input_url': original,
                'media_bytes_downloaded': False, 'output_native_clock_verified': False}
    return {'status': status}


def intake_rows(local_manifest, intake_result):
    local_path, result_path = Path(local_manifest).resolve(strict=True), Path(intake_result).resolve(strict=True)
    local, result = load(local_path), load(result_path)
    if (type(local) is not dict or local.get('schema') != 'playlist24-private-local-inputs-v1'
            or type(result) is not dict or result.get('schema') != 'playlist24-cloud-private-intake-v1'
            or result.get('status') != 'all30_original_assets_hash_verified'
            or result.get('file_count') != 30 or type(local.get('files')) is not list or len(local['files']) != 30
            or type(result.get('files')) is not list or len(result['files']) != 30):
        raise Refused('verified_intake_manifest_required')
    spec = importlib.util.spec_from_file_location('playlist24_original_intake', Path(__file__).with_name('intake.py'))
    intake = importlib.util.module_from_spec(spec); spec.loader.exec_module(intake)
    records, hashes = [], set()
    for order, (private, public) in enumerate(zip(local['files'], result['files']), 1):
        if type(private) is not dict or type(public) is not dict or type(private.get('order')) is not int or type(public.get('order')) is not int or private.get('order') != order or public.get('order') != order:
            raise Refused('intake_order_mismatch')
        source = private.get('source')
        if type(source) is not dict or not intake.digest_valid(source.get('sha256')) or source['sha256'] != public.get('sha256') or source['sha256'] in hashes:
            raise Refused('intake_source_hash_binding_mismatch')
        path = Path(source.get('path', ''))
        if path.is_symlink() or not path.is_absolute() or path.resolve(strict=True).parent != local_path.parent / 'inputs':
            raise Refused('intake_local_path_outside_owned_inputs')
        if path.name != intake.asset_name(order, source['sha256']) or type(public.get('bytes')) is not int or not 0 < public['bytes'] <= 20 * 1024**2:
            raise Refused('intake_file_name_or_extent_mismatch')
        for key in ('duration_seconds', 'sample_rate_hz', 'channels', 'codec', 'duration_authority'):
            if private.get(key) != public.get(key):
                raise Refused('intake_header_binding_mismatch')
        hashes.add(source['sha256'])
        records.append({'order': order, 'path': path, 'sha256': source['sha256'], 'bytes': public['bytes'],
                        'header': {key: public[key] for key in ('duration_seconds', 'sample_rate_hz', 'channels', 'codec', 'duration_authority')}})
    return records, intake


def check_body(row, intake):
    if row['path'].is_symlink():
        raise Refused('source_replaced_or_symlinked')
    with row['path'].open('rb') as stream:
        body = stream.read(row['bytes'] + 1)
    if len(body) != row['bytes'] or hashlib.sha256(body).hexdigest() != row['sha256']:
        raise Refused('original_upload_bytes_changed')
    if intake.probe_media(row['path']) != row['header']:
        raise Refused('original_upload_header_changed')
    return body, cost_plan(row['header']['duration_seconds'])


def observed_spend(before, after, planned, *, terminal):
    spent = before['balance_credits'] - after['balance_credits']
    if not 0 <= spent <= planned or (terminal and spent != planned):
        raise Refused('observed_charge_unknown_or_above_plan')
    return {'before': before, 'after': after, 'observed_spent_credits': spent, 'planned_credits': planned}


def run(client, local_manifest, intake_result, root, *, max_new_jobs=1, max_poll_seconds=300):
    if type(max_new_jobs) is not int or not 0 <= max_new_jobs <= 30 or type(max_poll_seconds) is not int or not 1 <= max_poll_seconds <= 300:
        raise Refused('serial_budget_arguments_invalid')
    rows, intake = intake_rows(local_manifest, intake_result)
    root = Path(root).absolute()
    new_jobs, started, summary = 0, time.monotonic(), []
    with serial_lock(root):
        model(client.call('GET', '/api/app/algorithms'))
        for row in rows:
            case = root / f'{row["order"]:02d}'
            case.mkdir(mode=0o700, exist_ok=True)
            intent_path, accepted_path = case / 'INTENT.json', case / 'ACCEPTED.json'
            done_path = case / 'DONE.json'
            if done_path.exists():
                done = load(done_path)
                if done.get('source_sha256') != row['sha256'] or done.get('order') != row['order']:
                    raise Refused('previous_completion_source_binding_mismatch')
                summary.append({'order': row['order'], 'source_sha256': row['sha256'], 'status': 'done', 'new_POST': False})
                continue
            if intent_path.exists():
                if not accepted_path.exists():
                    raise Refused('existing_intent_without_known_hash_never_replay')
                intent, accepted = load(intent_path), load(accepted_path)
                if intent.get('source_sha256') != row['sha256'] or intent.get('order') != row['order'] or accepted.get('source_sha256') != row['sha256'] or accepted.get('order') != row['order'] or not valid_hash(accepted.get('hash')):
                    raise Refused('existing_job_source_binding_mismatch')
                plan = cost_plan(row['header']['duration_seconds'])
                if (intent.get('cost_plan') != plan or intent.get('source_bytes') != row['bytes']
                        or intent.get('model') != 63 or intent.get('output_format') != 0 or intent.get('is_demo') is not False):
                    raise Refused('existing_intent_plan_changed')
                before, planned = intent['account_before'], plan['credits']
                job_hash = accepted['hash']
                was_new = False
            else:
                if accepted_path.exists():
                    raise Refused('accepted_handle_without_intent')
                if new_jobs >= max_new_jobs:
                    break
                if time.monotonic() - started >= max_poll_seconds:
                    break
                body, plan = check_body(row, intake)
                before = account(client.call('GET', '/api/app/user'), require_empty=True)
                if before['balance_credits'] < plan['credits']:
                    raise Refused('existing_balance_insufficient_no_purchase')
                save(intent_path, {'schema': 'playlist24-create-intent-v1', 'order': row['order'],
                     'source_sha256': row['sha256'], 'source_bytes': row['bytes'], 'cost_plan': plan,
                     'account_before': before, 'model': 63, 'output_format': 0, 'is_demo': False,
                     'POST_may_have_happened': True, 'automatic_replay_allowed': False})
                # Any exception, malformed success, partial ACCEPTED write or kill
                # leaves the intent blocking all future POSTs for this ordinal.
                job_hash = created(client.call('POST', '/api/separation/create', body=body, ordinal=row['order']))
                save(accepted_path, {'schema': 'playlist24-accepted-handle-v1', 'order': row['order'],
                                    'source_sha256': row['sha256'], 'hash': job_hash})
                new_jobs += 1
                was_new = True
                planned = plan['credits']
                after = account(client.call('GET', '/api/app/user'), require_empty=False)
                save(case / 'ACCOUNT-AFTER-CREATE.json', after)
                charge = observed_spend(before, after, planned, terminal=False)
                save(case / 'CHARGE-AFTER-CREATE.json', charge)
            poll_index = len(list(case.glob('POLL-*.json')))
            while True:
                state = result_projection(client.call('GET', '/api/separation/get', job_hash=job_hash), job_hash)
                poll_index += 1
                save(case / f'POLL-{poll_index:04d}.json', state)
                if state['status'] in ('failed', 'not_found'):
                    raise Refused('known_job_failed_no_automatic_replay')
                if state['status'] == 'done':
                    after = account(client.call('GET', '/api/app/user'), require_empty=True)
                    save(case / f'ACCOUNT-AFTER-TERMINAL-{poll_index:04d}.json', after)
                    charge = observed_spend(before, after, planned, terminal=True)
                    save(done_path, {'order': row['order'], 'source_sha256': row['sha256'],
                                    'source_bytes': row['bytes'], 'source_header': row['header'],
                                    'status': 'done', 'outputs': state['outputs'], 'input_url': state['input_url'], 'charge': charge,
                                    'media_bytes_downloaded': False, 'output_native_clock_verified': False})
                    summary.append({'order': row['order'], 'source_sha256': row['sha256'],
                                    'status': 'done', 'credits': planned, 'new_POST': was_new})
                    break
                if time.monotonic() - started >= max_poll_seconds:
                    summary.append({'order': row['order'], 'source_sha256': row['sha256'], 'status': state['status'], 'known_handle_saved': True})
                    return {'status': 'known_job_pending_GET_resume_only', 'new_jobs': new_jobs, 'files': summary, 'musical_acceptance': False}
                remaining = max_poll_seconds - (time.monotonic() - started)
                if remaining > 0:
                    time.sleep(min(5, remaining))
    return {'status': 'selected_jobs_acquired' if len(summary) < 30 else 'all30_provider_jobs_acquired',
            'new_jobs': new_jobs, 'files': summary, 'musical_acceptance': False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--local-manifest', type=Path, required=True)
    parser.add_argument('--intake-result', type=Path, required=True)
    parser.add_argument('--work-root', type=Path, required=True)
    parser.add_argument('--max-new-jobs', type=int, default=1)
    parser.add_argument('--max-poll-seconds', type=int, default=300)
    args = parser.parse_args()
    try:
        result = run(Client(os.environ.get('MVSEP_API_KEY')), args.local_manifest, args.intake_result,
                     args.work_root, max_new_jobs=args.max_new_jobs, max_poll_seconds=args.max_poll_seconds)
        print(json.dumps(result, allow_nan=False))
        return 0
    except Refused as error:
        result = {'status': 'provider_acquisition_refused', 'reason': str(error), 'musical_acceptance': False}
    except Exception as error:
        result = {'status': 'provider_acquisition_failed', 'exception_type': type(error).__name__, 'musical_acceptance': False}
    print(json.dumps(result, allow_nan=False)); return 2


if __name__ == '__main__':
    raise SystemExit(main())
