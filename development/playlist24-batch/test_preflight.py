"""Network/file seams are synthetic; execute only in the guarded cloud workflow."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


P = load('playlist24_preflight_controls', 'preflight.py')
U = load('playlist24_transfer_controls', 'upload_originals.py')
SENTINEL = 'SYNTHETIC-CREDENTIAL-MUST-NOT-APPEAR'


def fake_http(monkeypatch, *, body=b'{}', status=200, chunks=None, read_fails=False):
    calls = []
    class Response:
        status_code = status
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def iter_content(self, width):
            assert width == 65536
            if read_fails:
                raise AssertionError('Non200 response body must not be read')
            yield from chunks if chunks is not None else [body]
    class Session:
        trust_env = True
        def __enter__(self):
            calls.append(('session', self))
            return self
        def __exit__(self, *args):
            return False
        def mount(self, prefix, adapter):
            calls.append(('mount', prefix, adapter))
        def get(self, url, **kwargs):
            calls.append(('GET', url, kwargs))
            return Response()
        # No POST or generic request surface exists in this explicit network seam.
    fake = SimpleNamespace(Session=Session, adapters=SimpleNamespace(
        HTTPAdapter=lambda **kwargs: dict(kwargs)))
    monkeypatch.setitem(sys.modules, 'requests', fake)
    monkeypatch.setattr(P.importlib.metadata, 'version', lambda name: '2.34.2')
    return calls


def test_shape_never_copies_raw_strings_or_attacker_controlled_keys():
    payload = {'data': {'api_token': SENTINEL, 'email': SENTINEL,
                       SENTINEL: {'url': 'https://attacker.invalid/'+SENTINEL}},
               'message': SENTINEL}
    result = P.safe_shape(payload)
    assert SENTINEL not in json.dumps(result)
    assert result['fields']['data']['unknown_key_count'] == 1
    assert result['fields']['data']['fields']['api_token'] == {'type': 'string'}


def test_shape_depth_and_array_sampling_are_bounded():
    payload = {'data': {'data': {'data': {'data': {'data': SENTINEL}}}}}
    shape = P.safe_shape(payload)
    for depth in range(4):
        shape = shape['fields']['data']
    assert 'fields' not in shape and shape['type'] == 'object'
    array = P.safe_shape([SENTINEL]*100)
    assert array['count'] == 100 and len(array['sampled_items']) == 3
    assert array['sampled_item_types'] == {'string': 12}
    assert SENTINEL not in json.dumps(array)


def test_numeric_projection_rejects_booleans_nonfinite_and_numeric_injection():
    for bad in (True, False, -1, float('inf'), float('nan'), 10**13,
                '-1', '1e3', ' 3 ', '3\n', SENTINEL, '1'*33, [], {}):
        assert P.number(bad) is None
    for value, expected in ((0, 0), (10**12, 10**12), ('0', 0.), ('12.5', 12.5), (2.5, 2.5)):
        assert P.number(value) == expected


def test_user_projection_retains_owned_numeric_evidence_not_account_identity():
    result = P.project_response('/api/app/user', {'success': True, 'data': {
        'email': SENTINEL, 'name': SENTINEL, 'api_token': SENTINEL,
        'premium_enabled': False, 'premium_minutes': '15.5', 'current_queue': [SENTINEL]}})
    assert result['api_success'] is True and result['premium_enabled'] == 0
    assert result['premium_minutes'] == 15.5 and result['current_queue_count'] == 1
    assert SENTINEL not in json.dumps(result)
    invalid = P.project_response('/api/app/user', {'success': 'true', 'data': {
        'premium_enabled': 2, 'premium_minutes': True, 'current_queue': SENTINEL}})
    assert invalid['api_success'] is None and invalid['premium_enabled'] is None
    assert invalid['premium_minutes'] is None and invalid['current_queue_count'] is None


def test_model63_projection_requires_unique_numeric_identity_and_hides_option_strings():
    row = {'render_id': '63', 'orientation': 0, 'price_coefficient': '1',
           'algorithm_fields': [{'name': SENTINEL, SENTINEL: SENTINEL}]}
    result = P.project_response('/api/app/algorithms', [row, {'render_id': 1, 'name': SENTINEL}])
    assert result['model63_match_count'] == 1
    assert result['model63']['price_coefficient'] == 1
    assert SENTINEL not in json.dumps(result)
    duplicate = P.project_response('/api/app/algorithms', [row, row])
    assert duplicate['model63_match_count'] == 2 and duplicate['model63'] is None
    assert P.project_response('/api/app/algorithms', [{'render_id': True}])['model63'] is None


def test_existing_result_projection_never_copies_provider_urls_or_unapproved_status():
    result = P.project_response('/api/separation/get', {'status': SENTINEL, 'data': {
        'files': [{'url': 'https://attacker.invalid/'+SENTINEL}], 'input_file': SENTINEL,
        'output_format': True}})
    assert result['job_status'] is None and result['output_format_numeric'] is None
    assert SENTINEL not in json.dumps(result)
    assert P.project_response('/api/separation/get', {'status': 'done'})['job_status'] == 'done'
    with pytest.raises(ValueError, match='endpoint_not_allowed'):
        P.project_response('https://attacker.invalid', {})


def test_existing_saved_descriptor_accepts_only_exact_origin_job_shape_and_shard():
    filename = '20261015123456-0123456789-example.mp3'
    good = 'https://de2.mvsep.com/storage/temp/01/'+filename+'?dl=example.mp3'
    assert P.existing_hash(json.dumps({'source': good})) == filename
    bad = [good.replace('https:', 'http:'), good.replace('de2.mvsep.com', 'de2.mvsep.com.evil'),
           good.replace('de2.mvsep.com', 'user@de2.mvsep.com'), good+'#fragment',
           good.replace('/01/', '/02/'), good+'&redirect=https://attacker.invalid',
           good+'&dl=again', good.replace('example.mp3', '%2Fescape.mp3'),
           good.replace('de2.mvsep.com', 'de2.mvsep.com:443')]
    for url in bad:
        assert P.existing_hash(json.dumps({'source': url})) is None
    for descriptor in ('invalid JSON', '[]', '{}', '{"source":true}'):
        assert P.existing_hash(descriptor) is None


def test_probe_partitions_key_scope_and_reports_no_mutating_actions():
    calls = []
    def fetch(endpoint, token=None, params=None):
        calls.append((endpoint, token, params))
        return {'HTTP_status': 200, 'api_success': True, 'premium_enabled': 0,
                'queue': {'queued': 0, 'processing': 0}, 'model63_match_count': 1,
                'model63': {'orientation': 0, 'price_coefficient': 1}}
    descriptor = json.dumps({'source': 'https://de2.mvsep.com/storage/temp/01/20261015123456-0123456789-example.mp3'})
    result = P.run_probe(SENTINEL, private_inputs=descriptor, fetch=fetch)
    assert [(row[0], row[1]) for row in calls] == [('/api/app/user', SENTINEL),
        ('/api/app/queue/summary', SENTINEL), ('/api/app/algorithms', None), ('/api/separation/get', None)]
    assert calls[-1][2]['mirror'] == 0
    assert result['configuration_allows_free_serial_attempt'] is True
    assert result['daily_quota_remaining'] is None
    assert result['separation_POST_count'] == result['audio_uploads'] == result['billing_or_account_mutations'] == 0
    assert SENTINEL not in json.dumps(result)


def test_probe_invalid_credentials_fail_before_fetch_and_errors_hide_exception_payload():
    calls = []
    for token in (None, True, '', 'x'*513, 'contains space', 'x\n', '\x7f'):
        with pytest.raises(ValueError, match='key_missing_or_invalid'):
            P.run_probe(token, fetch=lambda *args: calls.append(args))
    assert calls == []
    def fail(*args):
        raise RuntimeError(SENTINEL)
    report = P.run_probe(SENTINEL, fetch=fail)
    assert report['configuration_allows_free_serial_attempt'] is False
    assert SENTINEL not in json.dumps(report)
    assert report['endpoints']['user'] == {'observation': 'request_or_schema_failed', 'exception_type': 'Exception'}


def test_http_client_is_fixed_origin_GET_without_redirect_retry_or_environment_auth(monkeypatch):
    calls = fake_http(monkeypatch, body=b'{"success":true,"data":{"premium_enabled":false}}')
    result = P.get_json('/api/app/user', SENTINEL)
    assert result['HTTP_status'] == 200 and result['api_success'] is True
    assert calls[0][0] == 'session' and calls[0][1].trust_env is False
    assert calls[1] == ('mount', 'https://', {'max_retries': 0})
    verb, url, kwargs = calls[2]
    assert verb == 'GET' and url == P.API+'/api/app/user'
    assert kwargs == dict(params={'api_token': SENTINEL}, timeout=(10, 30),
                         allow_redirects=False, stream=True, headers={'Accept': 'application/json'})
    assert SENTINEL not in json.dumps(result)


def test_http_rejects_unapproved_endpoint_query_and_key_scope_before_network(monkeypatch):
    calls = fake_http(monkeypatch)
    requests = [dict(endpoint='https://attacker.invalid', token=SENTINEL),
                dict(endpoint='/api/app/user', token=SENTINEL, params={'hash': 'x'}),
                dict(endpoint='/api/app/algorithms', token=SENTINEL),
                dict(endpoint='/api/app/queue/summary'),
                dict(endpoint='/api/separation/get', params={'hash': 'x', 'mirror': True}),
                dict(endpoint='/api/separation/get', params={'hash': 'x', 'mirror': 0, 'redirect': 'x'})]
    for kwargs in requests:
        with pytest.raises(ValueError):
            P.get_json(**kwargs)
    assert calls == []


def test_http_non200_does_not_read_response_body_or_follow_location(monkeypatch):
    calls = fake_http(monkeypatch, status=302, read_fails=True)
    assert P.get_json('/api/app/algorithms') == {'HTTP_status': 302, 'observation': 'http_not_200'}
    assert len([call for call in calls if call[0] == 'GET']) == 1


def test_http_json_bounds_duplicate_fields_and_nonfinite_values_refuse(monkeypatch):
    for body in (b'{"success":true,"success":false}', b'{"data":NaN}', b'{"data":Infinity}', b'not-json'):
        fake_http(monkeypatch, body=body)
        with pytest.raises(ValueError):
            P.get_json('/api/app/algorithms')
    fake_http(monkeypatch, chunks=[b'x'*(P.JSON_CAP+1)])
    with pytest.raises(ValueError, match='response_bound_exceeded'):
        P.get_json('/api/app/algorithms')


def test_http_total_time_bound_and_dependency_pin_refuse(monkeypatch):
    fake_http(monkeypatch)
    times = iter([0., 61.])
    monkeypatch.setattr(P.time, 'monotonic', lambda: next(times))
    with pytest.raises(ValueError, match='response_bound_exceeded'):
        P.get_json('/api/app/algorithms')
    monkeypatch.setattr(P.importlib.metadata, 'version', lambda name: 'unapproved')
    with pytest.raises(ValueError, match='requests_version_mismatch'):
        P.get_json('/api/app/algorithms')


def test_asset_names_bind_integer_order_and_lowercase_sha_without_path_injection():
    sha = 'a'*64
    assert U.asset_name(1, sha) == '01-'+sha+'.mp3'
    assert U.asset_name(30, sha) == '30-'+sha+'.mp3'
    for order in (True, False, 0, 31, 1., '1', None):
        with pytest.raises(U.TransferRefused):
            U.asset_name(order, sha)
    for bad in (None, True, 123, 'A'*64, '../'+sha, sha+'\n', 'a'*63, 'a'*65):
        with pytest.raises(U.TransferRefused):
            U.asset_name(1, bad)


def test_verified_asset_requires_exact_server_name_size_digest_and_integer_id():
    data = b'x'
    good = dict(name='01-'+hashlib.sha256(data).hexdigest()+'.mp3', size=1,
                digest='sha256:'+hashlib.sha256(data).hexdigest(), id=42, unexpected=SENTINEL)
    assert set(U.verify_asset(good, good['name'], data)) == {'id', 'name', 'size', 'digest'}
    for key, value in [('name', '../other.mp3'), ('size', 2), ('size', True), ('id', True),
                       ('id', '42'), ('id', None), ('digest', 'sha256:'+'0'*64)]:
        bad = dict(good, **{key: value})
        with pytest.raises(U.TransferRefused, match='uploaded_asset_identity_not_verified'):
            U.verify_asset(bad, good['name'], data)


def transfer_client(*, response=b'{}'):
    calls = []
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self, maximum):
            calls.append(('read', maximum))
            return response
    class Opener:
        def open(self, request, *, timeout):
            calls.append(('open', request, timeout))
            return Response()
    client = object.__new__(U.GitHub)
    client.token = SENTINEL
    client.opener = Opener()
    return client, calls


def test_transfer_client_rejects_repository_prefix_confusion_before_authorization_sink():
    client, calls = transfer_client()
    base = '/repos/'+U.REPOSITORY
    for path in (base+'-evil/releases', base+'evil', base+'/../other/releases',
                 'https://attacker.invalid'+base, '/repos/other/repository'):
        with pytest.raises(U.TransferRefused, match='github_target_outside_authorized_repository'):
            client.call(path)
    assert calls == []


def test_transfer_client_authorizes_only_fixed_api_upload_hosts_and_no_redirects():
    client, calls = transfer_client()
    base = '/repos/'+U.REPOSITORY
    client.call(base)
    request = calls[0][1]
    assert request.full_url == 'https://api.github.com'+base
    assert request.get_header('Authorization') == 'Bearer '+SENTINEL
    assert request.get_method() == 'GET' and calls[0][2] == 120
    calls.clear()
    client.call(base+'/releases/1/assets?name=owned.mp3', data=b'bytes', upload=True)
    request = calls[0][1]
    assert request.full_url == 'https://uploads.github.com'+base+'/releases/1/assets?name=owned.mp3'
    assert request.get_method() == 'POST' and request.data == b'bytes'
    assert U.NoRedirect().redirect_request(None, None, None, None, None, None) is None


def test_transfer_payload_and_response_are_bounded_without_automatic_replay():
    client, calls = transfer_client(response=b'x'*(2*1024**2+1))
    base = '/repos/'+U.REPOSITORY
    with pytest.raises(U.TransferRefused, match='github_response_limit'):
        client.call(base)
    assert len([call for call in calls if call[0] == 'open']) == 1
    calls.clear()
    for data in (None, b'', b'x'*(20*1024**2+1), 'text'):
        with pytest.raises(U.TransferRefused, match='invalid_bounded_asset_payload'):
            client.call(base+'/releases/1/assets?name=owned.mp3', data=data, upload=True)
    assert calls == []


def inventory_seam(monkeypatch, *, outside=False, wrong_digest=False):
    rows = [dict(order=i, filename=f'track{i:02d}.mp3', absolute_path=f'authorized/track{i:02d}.mp3',
                 bytes=8308278 if i==1 else 5000000, sha256=f'{i:064x}', mtime_ns=1) for i in range(1, 31)]
    if outside:
        rows[0]['absolute_path'] = 'unapproved/track01.mp3'
    raw = json.dumps(dict(counts=dict(MP3_files=30, unique_content=30), files=rows)).encode()
    resolutions = []
    class FakePath:
        def __init__(self, value):
            self.value = str(value)
        def __str__(self):
            return self.value
        def read_bytes(self):
            assert self.value == 'inventory'
            return raw
        def resolve(self, *, strict):
            assert strict is True
            resolutions.append(self.value)
            return self
        @property
        def parent(self):
            return FakePath(self.value.rsplit('/', 1)[0])
        @property
        def name(self):
            return self.value.rsplit('/', 1)[-1]
        @property
        def suffix(self):
            return '.'+self.name.rsplit('.', 1)[-1]
        def __eq__(self, other):
            return isinstance(other, FakePath) and self.value == other.value
    monkeypatch.setattr(U, 'Path', FakePath)
    monkeypatch.setattr(U, 'SOURCE_DIRECTORY', FakePath('authorized'))
    monkeypatch.setattr(U, 'INVENTORY_SHA256', '0'*64 if wrong_digest else hashlib.sha256(raw).hexdigest())
    return rows, resolutions


def test_frozen_inventory_rejects_changed_bytes_before_any_source_path_resolution(monkeypatch):
    _, resolutions = inventory_seam(monkeypatch, wrong_digest=True)
    with pytest.raises(U.TransferRefused, match='inventory_changed'):
        U.read_inventory('inventory')
    assert resolutions == []


def test_inventory_paths_are_confined_to_exact_authorized_parent_even_with_valid_digest(monkeypatch):
    rows, _ = inventory_seam(monkeypatch)
    assert U.read_inventory('inventory') == rows
    _, _ = inventory_seam(monkeypatch, outside=True)
    with pytest.raises(U.TransferRefused, match='source_not_exact_authorized_file'):
        U.read_inventory('inventory')
