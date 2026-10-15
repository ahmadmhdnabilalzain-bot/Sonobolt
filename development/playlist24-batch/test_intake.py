"""Prospective cloud-only intake controls; all network and ffprobe are fake seams.

No provider, private media or credential is required. Do not execute locally.
"""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import urllib.error

import pytest

spec = importlib.util.spec_from_file_location('playlist24_intake_under_test', Path(__file__).with_name('intake.py'))
I = importlib.util.module_from_spec(spec)
spec.loader.exec_module(I)


class Response:
    def __init__(self, body=b'', status=200, headers=None):
        self.body = io.BytesIO(body)
        self.status = status
        self.headers = headers or {}
    def read(self, count=-1):
        return self.body.read(count)
    def __enter__(self):
        return self
    def __exit__(self, *args):
        self.body.close()


def manifest_fixture():
    bodies = {1000 + n: (f'controlled original {n}').encode() for n in range(1, 31)}
    rows = []
    for n, (asset_id, body) in enumerate(bodies.items(), 1):
        digest = hashlib.sha256(body).hexdigest()
        rows.append({'order': n, 'filename': f'private original {n}.mp3', 'bytes': len(body),
                     'sha256': digest, 'asset': {'id': asset_id, 'name': I.asset_name(n, digest),
                     'size': len(body), 'digest': 'sha256:' + digest}})
    value = {'schema': 'playlist24-private-input-assets-v1', 'repository': I.REPOSITORY,
             'release_id': I.RELEASE_ID, 'release_tag': I.TAG, 'files': rows}
    return value, bodies


def bind_fixture(monkeypatch):
    value, bodies = manifest_fixture()
    raw = json.dumps(value).encode()
    monkeypatch.setattr(I, 'TOTAL_BYTES', sum(len(b) for b in bodies.values()))
    monkeypatch.setattr(I, 'MANIFEST_BYTES', len(raw))
    monkeypatch.setattr(I, 'MANIFEST_SHA256', I.sha256(raw))
    bodies[I.MANIFEST_ASSET_ID] = raw
    return value, bodies


class Client:
    def __init__(self, value, bodies):
        self.value, self.bodies = value, bodies
        self.calls, self.downloads = [], []
        self.private, self.draft = True, True
        self.assets_override = None
    def metadata(self, path):
        self.calls.append(path)
        if path == '/repos/' + I.REPOSITORY:
            return {'full_name': I.REPOSITORY, 'private': self.private}
        if path.endswith('/assets?per_page=100'):
            if self.assets_override is not None:
                return self.assets_override
            return [copy.deepcopy(r['asset']) for r in self.value['files']] + [{
                'id': I.MANIFEST_ASSET_ID, 'name': 'playlist24-inputs.json',
                'size': I.MANIFEST_BYTES, 'digest': 'sha256:' + I.MANIFEST_SHA256}]
        return {'id': I.RELEASE_ID, 'draft': self.draft, 'published_at': None, 'tag_name': I.TAG}
    def binary_response(self, asset_id):
        self.downloads.append(asset_id)
        body = self.bodies[asset_id]
        return Response(body, headers={'Content-Length': str(len(body))})


def arguments():
    return dict(release_id=I.RELEASE_ID, manifest_asset_id=I.MANIFEST_ASSET_ID,
                manifest_bytes=I.MANIFEST_BYTES, manifest_sha256=I.MANIFEST_SHA256)


def test_manifest_exact_30_originals_and_asset_names(monkeypatch):
    value, _ = bind_fixture(monkeypatch)
    assert I.validate_manifest(value, I.RELEASE_ID, I.MANIFEST_ASSET_ID) == value['files']
    assert len({r['sha256'] for r in value['files']}) == 30
    for bad in (True, 0, 31, 1.5):
        with pytest.raises(I.IntakeRefused):
            I.asset_name(bad, 'a' * 64)


def test_manifest_count_release_repository_and_total_refuse(monkeypatch):
    value, _ = bind_fixture(monkeypatch)
    variants = []
    for key, bad in [('schema', 'other'), ('release_id', True), ('repository', 'foreign/repo'),
                     ('release_tag', 'other'), ('files', value['files'][:-1])]:
        changed = copy.deepcopy(value); changed[key] = bad; variants.append(changed)
    changed = copy.deepcopy(value); changed['unexpected'] = True; variants.append(changed)
    changed = copy.deepcopy(value); changed['files'][0]['bytes'] += 1
    changed['files'][0]['asset']['size'] += 1; variants.append(changed)
    for changed in variants:
        with pytest.raises(I.IntakeRefused):
            I.validate_manifest(changed, I.RELEASE_ID, I.MANIFEST_ASSET_ID)


def test_manifest_file_and_asset_identity_adversaries(monkeypatch):
    value, _ = bind_fixture(monkeypatch)
    for key, bad in [('order', True), ('bytes', I.ASSET_CAP + 1), ('sha256', 'x' * 64),
                     ('filename', '../secret.mp3'), ('filename', 'C:\\secret.mp3'),
                     ('filename', 'bad\n.mp3')]:
        changed = copy.deepcopy(value); changed['files'][0][key] = bad
        with pytest.raises(I.IntakeRefused):
            I.validate_manifest(changed, I.RELEASE_ID, I.MANIFEST_ASSET_ID)
    for key, bad in [('id', True), ('id', value['files'][1]['asset']['id']),
                     ('id', I.MANIFEST_ASSET_ID), ('name', 'wrong.mp3'), ('digest', 'sha256:' + 'b' * 64)]:
        changed = copy.deepcopy(value); changed['files'][0]['asset'][key] = bad
        with pytest.raises(I.IntakeRefused):
            I.validate_manifest(changed, I.RELEASE_ID, I.MANIFEST_ASSET_ID)
    changed = copy.deepcopy(value); changed['files'][0]['sha256'] = changed['files'][1]['sha256']
    with pytest.raises(I.IntakeRefused):
        I.validate_manifest(changed, I.RELEASE_ID, I.MANIFEST_ASSET_ID)


def test_json_duplicate_and_nonfinite_are_not_accepted():
    assert I.json_decode(b'{"safe":1}') == {'safe': 1}
    for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'{', b'\xff'):
        with pytest.raises(I.IntakeRefused):
            I.json_decode(raw)


def test_storage_redirect_exact_https_host_and_path_policy():
    good = 'https://release-assets.githubusercontent.com/owned/file?sig=private'
    assert I.validate_storage_url(good) == good
    for url in ('http://release-assets.githubusercontent.com/a', 'https://evil.invalid/a',
                'https://release-assets.githubusercontent.com.evil.invalid/a',
                'https://token@release-assets.githubusercontent.com/a',
                'https://release-assets.githubusercontent.com:443/a',
                'https://release-assets.githubusercontent.com/a/%2e%2e/b',
                good + '#fragment', good + '\n'):
        with pytest.raises(I.IntakeRefused):
            I.validate_storage_url(url)


def test_api_request_token_stays_on_fixed_repository_origin():
    client = I.GitHubRead('controlled-token')
    request = client.request('/repos/' + I.REPOSITORY + '/releases/assets/12', binary=True)
    assert request.full_url.startswith('https://api.github.com/repos/' + I.REPOSITORY + '/')
    assert request.get_header('Authorization') == 'Bearer controlled-token'
    assert request.get_header('Accept') == 'application/octet-stream'
    for path in ('https://evil.invalid/x', '/repos/foreign/repo',
                 '/repos/' + I.REPOSITORY + '/../other', '/repos/' + I.REPOSITORY + '/%2e%2e'):
        with pytest.raises(I.IntakeRefused):
            client.request(path)
    assert I.NoRedirect().redirect_request(None, None, None, None, None, None) is None


def test_official_redirect_makes_new_unauthenticated_storage_request():
    client = I.GitHubRead('controlled-token')
    requests = []
    location = 'https://release-assets.githubusercontent.com/owned/file?sig=capability'
    class Opener:
        def open(self, request, timeout):
            requests.append(request)
            if len(requests) == 1:
                raise urllib.error.HTTPError(request.full_url, 302, 'ignored', {'Location': location}, io.BytesIO())
            return Response(b'original')
    client.opener = Opener()
    with client.binary_response(12) as response:
        assert response.read() == b'original'
    assert len(requests) == 2
    assert requests[0].get_header('Authorization') == 'Bearer controlled-token'
    assert requests[1].full_url == location
    assert requests[1].get_header('Authorization') is None


def test_foreign_redirect_and_storage_error_have_no_retry_or_raw_error():
    for location in ('https://evil.invalid/secret', 'https://objects.githubusercontent.com/ok?secret=value'):
        client = I.GitHubRead('controlled-token'); calls = []
        class Opener:
            def open(self, request, timeout):
                calls.append(request)
                if len(calls) == 1:
                    raise urllib.error.HTTPError(request.full_url, 302, 'ignored', {'Location': location}, io.BytesIO())
                raise urllib.error.URLError('secret arbitrary transport text')
        client.opener = Opener()
        with pytest.raises(I.IntakeRefused) as error:
            client.binary_response(12)
        assert len(calls) == (1 if 'evil.invalid' in location else 2)
        assert 'secret' not in str(error.value)


def test_private_draft_destination_and_asset_metadata_required(monkeypatch):
    value, bodies = bind_fixture(monkeypatch); client = Client(value, bodies)
    assert I.verify_destination(client, I.RELEASE_ID)['draft'] is True
    for field in ('private', 'draft'):
        setattr(client, field, False)
        with pytest.raises(I.IntakeRefused):
            I.verify_destination(client, I.RELEASE_ID)
        setattr(client, field, True)
    row = value['files'][0]; asset = row['asset']
    for key, bad in [('id', True), ('size', True), ('name', 'foreign'), ('digest', 'sha256:' + '0' * 64)]:
        changed = dict(asset); changed[key] = bad
        with pytest.raises(I.IntakeRefused):
            I.verify_asset_metadata(changed, asset_id=asset['id'], name=asset['name'],
                                    size=row['bytes'], content_sha=row['sha256'])


def test_download_verified_exact_bytes_hash_and_exclusive_destination(tmp_path):
    body = b'synthetic original'; digest = I.sha256(body)
    client = SimpleNamespace(binary_response=lambda _: Response(body, headers={'Content-Length': str(len(body))}))
    path = tmp_path / 'asset.mp3'
    assert I.download_verified(client, 12, path, size=len(body), content_sha=digest, cap=100) == {
        'bytes': len(body), 'sha256': digest}
    assert path.read_bytes() == body
    with pytest.raises(FileExistsError):
        I.download_verified(client, 12, path, size=len(body), content_sha=digest, cap=100)
    assert path.read_bytes() == body


def test_download_status_encoding_length_count_and_hash_refuse(tmp_path):
    body = b'abc'; digest = I.sha256(body)
    cases = [(body, 302, {}), (body, 200, {'Content-Encoding': 'gzip'}),
             (body, 200, {'Content-Length': '4'}), (b'abcd', 200, {}), (b'ab', 200, {}), (b'xyz', 200, {})]
    for n, (returned, status, headers) in enumerate(cases):
        client = SimpleNamespace(binary_response=lambda _, b=returned, s=status, h=headers: Response(b, s, h))
        with pytest.raises(I.IntakeRefused):
            I.download_verified(client, 12, tmp_path / str(n), size=3, content_sha=digest, cap=3)


def test_native_ffprobe_projection_and_bounded_command(monkeypatch):
    calls = []
    def fake(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(stdout=json.dumps({'format': {'duration': '179.25'}, 'streams': [
            {'codec_name': 'mp3', 'sample_rate': '44100', 'channels': 2}]}).encode(), stderr=b'')
    monkeypatch.setattr(I.subprocess, 'run', fake)
    result = I.probe_media(Path('controlled.mp3'))
    assert result == {'duration_seconds': 179.25, 'sample_rate_hz': 44100, 'channels': 2, 'codec': 'mp3',
                      'duration_authority': 'ffprobe_header_not_decoded_frame_count'}
    command, kwargs = calls[0]
    assert command[:5] == ['ffprobe', '-v', 'error', '-protocol_whitelist', 'file,pipe']
    assert kwargs == {'capture_output': True, 'timeout': 30, 'check': True}


def test_native_ffprobe_malformed_schema_and_wrong_geometry_refuse(monkeypatch):
    base = {'format': {'duration': '30'}, 'streams': [{'codec_name': 'mp3', 'sample_rate': '44100', 'channels': 2}]}
    variants = []
    for duration in (True, 'nan', '-1', '600.01', None):
        changed = copy.deepcopy(base); changed['format']['duration'] = duration; variants.append(changed)
    for key, bad in [('sample_rate', True), ('sample_rate', 44100.5), ('sample_rate', '7999'),
                     ('sample_rate', '192001'), ('channels', True), ('channels', 3), ('codec_name', 'aac')]:
        changed = copy.deepcopy(base); changed['streams'][0][key] = bad; variants.append(changed)
    changed = copy.deepcopy(base); changed['streams'].append(dict(changed['streams'][0])); variants.append(changed)
    for value in variants:
        monkeypatch.setattr(I.subprocess, 'run', lambda *a, v=value, **k: SimpleNamespace(
            stdout=json.dumps(v).encode(), stderr=b''))
        with pytest.raises(I.IntakeRefused):
            I.probe_media(Path('controlled.mp3'))


def test_probe_subprocess_and_untrusted_response_failure_are_sanitized(monkeypatch):
    def fail(*args, **kwargs):
        raise subprocess.CalledProcessError(1, 'secret-path', stderr=b'private signed URL')
    monkeypatch.setattr(I.subprocess, 'run', fail)
    with pytest.raises(I.IntakeRefused) as error:
        I.probe_media(Path('controlled.mp3'))
    assert str(error.value) == 'bounded_media_probe_failed'
    monkeypatch.setattr(I.subprocess, 'run', lambda *a, **k: SimpleNamespace(stdout=b'x' * (128 * 1024 + 1), stderr=b''))
    with pytest.raises(I.IntakeRefused):
        I.probe_media(Path('controlled.mp3'))


def test_connected_all30_verified_and_public_summary_redacts_private_names(monkeypatch, tmp_path, capsys):
    value, bodies = bind_fixture(monkeypatch); client = Client(value, bodies); probes = []
    monkeypatch.setattr(I.shutil, 'disk_usage', lambda _: SimpleNamespace(free=10**9))
    def fake_probe(path):
        probes.append(path)
        assert path.read_bytes() == bodies[value['files'][len(probes) - 1]['asset']['id']]
        return {'duration_seconds': 30., 'sample_rate_hz': 44100, 'channels': 2, 'codec': 'mp3',
                'duration_authority': 'ffprobe_header_not_decoded_frame_count'}
    monkeypatch.setattr(I, 'probe_media', fake_probe)
    root = tmp_path / 'intake'
    result = I.run_intake(client, root, **arguments())
    assert result['file_count'] == 30 and result['bytes'] == I.TOTAL_BYTES
    assert result['provider_requests'] == 0 and result['musical_acceptance'] is False
    assert len(probes) == 30 and len(client.downloads) == 31
    assert client.calls.count('/repos/' + I.REPOSITORY) == 2
    public = (root / 'INTAKE-RESULT.json').read_text() + capsys.readouterr().out
    assert 'private original' not in public and 'controlled-token' not in public
    local = json.loads((root / 'PRIVATE-LOCAL-INPUTS.json').read_text())
    assert len(local['files']) == 30 and local['files'][0]['original_filename'] == 'private original 1.mp3'
    assert len(list((root / 'inputs').glob('*.mp3'))) == 30


def test_connected_incomplete_release_or_changed_asset_refuse_before_media(monkeypatch, tmp_path):
    value, bodies = bind_fixture(monkeypatch)
    monkeypatch.setattr(I.shutil, 'disk_usage', lambda _: SimpleNamespace(free=10**9))
    monkeypatch.setattr(I, 'probe_media', lambda _: pytest.fail('unadmitted media was probed'))
    for n in range(2):
        client = Client(value, bodies)
        assets = client.metadata('/assets?per_page=100')
        if n == 0:
            client.assets_override = assets[:-1]
        else:
            assets[0]['digest'] = 'sha256:' + '0' * 64; client.assets_override = assets
        root = tmp_path / str(n)
        with pytest.raises(I.IntakeRefused):
            I.run_intake(client, root, **arguments())
        assert client.downloads == ([] if n == 0 else [I.MANIFEST_ASSET_ID])
        assert not (root / 'INTAKE-RESULT.json').exists()


def test_connected_source_hash_mismatch_never_reaches_probe_or_completion(monkeypatch, tmp_path):
    value, bodies = bind_fixture(monkeypatch); bodies[value['files'][0]['asset']['id']] = b'changed original bytes'
    client = Client(value, bodies)
    monkeypatch.setattr(I.shutil, 'disk_usage', lambda _: SimpleNamespace(free=10**9))
    monkeypatch.setattr(I, 'probe_media', lambda _: pytest.fail('hash-mismatched media was probed'))
    root = tmp_path / 'intake'
    with pytest.raises(I.IntakeRefused):
        I.run_intake(client, root, **arguments())
    assert not (root / 'INTAKE-RESULT.json').exists()
    assert not (root / 'PRIVATE-LOCAL-INPUTS.json').exists()


def test_main_unknown_exception_never_prints_secret_or_paths(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv('GITHUB_TOKEN', 'controlled-token')
    monkeypatch.setattr(I, 'run_intake', lambda *a, **k: (_ for _ in ()).throw(RuntimeError('https://secret.invalid/token')))
    monkeypatch.setattr('sys.argv', ['intake.py', '--work-root', str(tmp_path / 'new')])
    assert I.main() == 2
    result = json.loads(capsys.readouterr().out)
    assert result == {'status': 'intake_failed', 'exception_type': 'RuntimeError', 'musical_acceptance': False}
