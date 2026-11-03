"""Prospective cloud-only acquisition controls using synthetic byte/HTTP seams."""
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
import urllib.error

import pytest

spec = importlib.util.spec_from_file_location('playlist_stem_download_control', Path(__file__).with_name('download_stems.py'))
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)
JOB = '20261015123456-0123456789-controlled.mp3'


def header():
    return {'duration_seconds': 30., 'sample_rate_hz': 44100, 'channels': 2, 'codec': 'mp3',
            'duration_authority': 'ffprobe_header_not_decoded_frame_count'}


def fixture():
    bodies = {'source': b'controlled exact original bytes'}
    bodies.update({role: ('controlled bytes ' + role).encode() for role in D.ROLES})
    outputs = {role: {'url': 'https://de2.mvsep.com/storage/processed/01/' + JOB[:-4] +
                      '_bs6stem_mt_0_' + role + '.mp3', 'bytes': len(bodies.get(role, b'auxiliary')),
                      'format': 'mp3'} for role in (*D.ROLES, 'instrum')}
    done = {'order': 1, 'source_sha256': hashlib.sha256(bodies['source']).hexdigest(),
            'source_bytes': len(bodies['source']), 'source_header': header(), 'status': 'done',
            'input_url': 'https://de2.mvsep.com/storage/temp/01/' + JOB,
            'outputs': outputs, 'media_bytes_downloaded': False, 'output_native_clock_verified': False}
    return done, bodies


def parse(done):
    return D.completed_files(done, done['source_bytes'], original_sha256=done['source_sha256'], order=1)


class Response:
    def __init__(self, body, status=200, headers=None):
        self.body = io.BytesIO(body)
        self.status = status
        self.headers = headers if headers is not None else {'Content-Length': str(len(body))}
    def read(self, size):
        return self.body.read(size)
    def __enter__(self):
        return self
    def __exit__(self, *args):
        self.body.close()


def connected(monkeypatch, tmp_path):
    done, bodies = fixture()
    original = tmp_path / 'controlled-original.mp3'; original.write_bytes(bodies['source'])
    done_path = tmp_path / 'DONE.json'; done_path.write_text(json.dumps(done), encoding='utf-8')
    urls = {row['url']: role for role, row in parse(done).items()}
    calls = []
    class Opener:
        def open(self, request, timeout):
            role = urls[request.full_url]
            calls.append(role)
            assert request.get_header('Authorization') is None
            assert request.get_header('Accept-encoding') == 'identity'
            return Response(bodies[role])
    real_download = D.download
    def fake_transport(url, path, expected_bytes, **kwargs):
        # Exercise the real byte/hash writer with only its network opener fake.
        return real_download(url, path, expected_bytes, opener=Opener(), **kwargs)
    monkeypatch.setattr(D, 'download', fake_transport)
    monkeypatch.setattr(D, 'native_header', lambda path: header())
    return done, bodies, original, done_path, calls


def test_provider_DONE_projection_maps_exact_six_roles_and_same_returned_original():
    done, _ = fixture(); result = parse(done)
    assert set(result) == {'source', *D.ROLES}
    assert result['source']['url'] == done['input_url']
    assert result['source']['bytes'] == done['source_bytes']
    assert all(result[role]['url'] == done['outputs'][role]['url'] for role in D.ROLES)
    raw = {'success': True, 'status': 'done', 'data': {'hash': JOB,
           'input_file': {'url': done['input_url']}, 'files': [
           {'type': role.upper(), 'url': row['url'], 'bytes': row['bytes']} for role, row in done['outputs'].items()]}}
    assert D.completed_files(raw, done['source_bytes']) == result


def test_private_DONE_forged_identity_flags_format_and_JSON_refuse(tmp_path):
    done, _ = fixture()
    for key, value in [('order', True), ('order', 2), ('source_sha256', '0' * 64),
                       ('source_bytes', True), ('source_header', None),
                       ('media_bytes_downloaded', True), ('output_native_clock_verified', True)]:
        bad = copy.deepcopy(done); bad[key] = value
        with pytest.raises(D.DownloadRefused):
            D.completed_files(bad, done['source_bytes'], original_sha256=done['source_sha256'], order=1)
    bad = copy.deepcopy(done); bad['outputs']['bass']['format'] = 'wav'
    with pytest.raises(D.DownloadRefused):
        parse(bad)
    for n, raw in enumerate((b'{"status":1,"status":2}', b'{"value":NaN}', b'not-json')):
        path = tmp_path / str(n); path.write_bytes(raw)
        with pytest.raises(D.DownloadRefused):
            D.read_done(path)
    path = tmp_path / 'oversized'; path.write_bytes(b'x' * (D.JSON_CAP + 1))
    with pytest.raises(D.DownloadRefused):
        D.read_done(path)


def test_exact_job_role_prefix_and_complete_set_boundaries_refuse():
    done, _ = fixture(); variants = []
    bad = copy.deepcopy(done); del bad['outputs']['guitar']; variants.append(bad)
    bad = copy.deepcopy(done); bad['outputs']['bass']['url'] = bad['outputs']['bass']['url'].replace('/01/', '/02/'); variants.append(bad)
    bad = copy.deepcopy(done); bad['outputs']['bass']['url'] = bad['outputs']['drums']['url']; variants.append(bad)
    bad = copy.deepcopy(done); bad['input_url'] = bad['input_url'].replace('/01/', '/02/'); variants.append(bad)
    for size in (True, 0, D.CAP + 1):
        bad = copy.deepcopy(done); bad['outputs']['bass']['bytes'] = size; variants.append(bad)
    for bad in variants:
        with pytest.raises(D.DownloadRefused):
            parse(bad)


def test_storage_URLs_reject_auth_redirect_origins_query_and_encoded_paths():
    done, _ = fixture(); url = done['input_url']
    assert D.approved_url(url).netloc == 'de2.mvsep.com'
    for bad in (url.replace('https:', 'http:'), url.replace('de2.mvsep.com', 'evil.invalid'),
                url.replace('de2.mvsep.com', 'user@de2.mvsep.com'),
                url.replace('de2.mvsep.com', 'de2.mvsep.com:443'), url + '?token=private',
                url + '#fragment', url.replace('/01/', '/%30%31/'), url + '\n'):
        with pytest.raises(D.DownloadRefused):
            D.approved_url(bad)
    assert D.NoRedirect().redirect_request(None, None, None, None, None, None) is None


def test_real_download_has_no_auth_and_checks_full_source_hash_and_exclusive_path(tmp_path):
    done, bodies = fixture(); calls = []
    class Opener:
        def open(self, request, timeout):
            calls.append(request)
            assert timeout == 60 and request.get_header('Authorization') is None
            assert request.get_header('Accept-encoding') == 'identity'
            return Response(bodies['source'])
    path = tmp_path / 'source.mp3'
    result = D.download(done['input_url'], path, done['source_bytes'],
                        expected_sha256=done['source_sha256'], opener=Opener())
    assert result == {'bytes': done['source_bytes'], 'sha256': done['source_sha256']}
    assert path.read_bytes() == bodies['source']
    with pytest.raises(FileExistsError):
        D.download(done['input_url'], path, done['source_bytes'], opener=Opener())
    assert path.read_bytes() == bodies['source']
    with pytest.raises(D.DownloadRefused):
        D.download(done['input_url'], tmp_path / 'wrong.mp3', done['source_bytes'],
                   expected_sha256='0' * 64, opener=Opener())


def test_download_status_encoding_lengths_deadline_and_transport_failure_no_retry(monkeypatch, tmp_path):
    done, bodies = fixture(); data = bodies['source']; url = done['input_url']
    variants = [(data, 302, {}), (data, 200, {'Content-Encoding': 'gzip'}),
                (data, 200, {'Content-Length': str(len(data) + 1)}),
                (data + b'x', 200, {}), (data[:-1], 200, {})]
    for n, (body, status, headers) in enumerate(variants):
        opener = SimpleNamespace(open=lambda *a, b=body, s=status, h=headers, **k: Response(b, s, h))
        with pytest.raises(D.DownloadRefused):
            D.download(url, tmp_path / str(n), len(data), opener=opener)
    monkeypatch.setattr(D.time, 'monotonic', lambda: 100.)
    opener = SimpleNamespace(open=lambda *a, **k: Response(data))
    with pytest.raises(D.DownloadRefused):
        D.download(url, tmp_path / 'expired', len(data), opener=opener, deadline=99.)
    calls = []
    def fail(*args, **kwargs):
        calls.append(1); raise urllib.error.URLError('private URL capability')
    with pytest.raises(D.DownloadRefused) as error:
        D.download(url, tmp_path / 'error', len(data), opener=SimpleNamespace(open=fail))
    assert calls == [1] and 'private' not in str(error.value)


def test_connected_acquisition_source_first_six_native_stems_and_private_public_projection(monkeypatch, tmp_path):
    done, bodies, original, done_path, calls = connected(monkeypatch, tmp_path)
    root = tmp_path / 'acquired'
    result = D.acquire(done_path, original, done['source_sha256'], done['source_bytes'], root, order=1)
    assert calls == ['source', *D.ROLES]
    assert result['returned_original_matches_authorized_source'] is True
    assert result['sample_clock_decoded_alignment_verified'] is False and result['musical_acceptance'] is False
    assert result['separation_POST_count'] == 0 and result['credentials_used'] is False
    for role in ('source', *D.ROLES):
        assert (root / (role + '.mp3')).read_bytes() == bodies[role]
        assert result['files'][role]['sha256'] == hashlib.sha256(bodies[role]).hexdigest()
    public = (root / 'STEMS-RESULT.json').read_text()
    assert 'https://' not in public and str(root) not in public and JOB not in public
    private = json.loads((root / 'PRIVATE-LOCAL-STEMS.json').read_text())
    assert set(private['files']) == {'source', *D.ROLES}
    assert all(Path(row['path']).is_file() for row in private['files'].values())
    assert original.read_bytes() == bodies['source']


def test_wrong_returned_original_stops_before_any_stem_or_completion(monkeypatch, tmp_path):
    done, bodies, original, done_path, calls = connected(monkeypatch, tmp_path)
    bodies['source'] = b'x' * done['source_bytes']
    root = tmp_path / 'wrong-source'
    with pytest.raises(D.DownloadRefused, match='provider_returned_original_or_stem_identity_mismatch'):
        D.acquire(done_path, original, done['source_sha256'], done['source_bytes'], root, order=1)
    assert calls == ['source']
    assert not (root / 'STEMS-RESULT.json').exists() and not (root / 'PRIVATE-LOCAL-STEMS.json').exists()


def test_native_header_mismatch_refuses_without_crop_pad_or_completion(monkeypatch, tmp_path):
    done, bodies, original, done_path, calls = connected(monkeypatch, tmp_path)
    for n, changes in enumerate(({'channels': 1}, {'duration_seconds': 30.101})):
        calls.clear()
        def fake_header(path, delta=changes):
            value = header()
            if Path(path).stem == 'vocals':
                value.update(delta)
            return value
        monkeypatch.setattr(D, 'native_header', fake_header)
        root = tmp_path / ('native-' + str(n))
        with pytest.raises(D.DownloadRefused, match='saved_stem_native_header_clock_mismatch'):
            D.acquire(done_path, original, done['source_sha256'], done['source_bytes'], root, order=1)
        assert calls == ['source', 'vocals']
        assert not (root / 'STEMS-RESULT.json').exists()
    monkeypatch.setattr(D, 'native_header', lambda path: {**header(), 'duration_seconds': 31.})
    calls.clear()
    with pytest.raises(D.DownloadRefused, match='returned_original_header_changed_from_private_DONE'):
        D.acquire(done_path, original, done['source_sha256'], done['source_bytes'], tmp_path / 'source-native', order=1)
    assert calls == ['source']
    # Real intake includes 48k originals. Saving publisher-native 44.1k stems is
    # acquisition, not common-clock alignment; do not resample or hide rates.
    done['source_header']['sample_rate_hz'] = 48000
    done_path.write_text(json.dumps(done), encoding='utf-8')
    monkeypatch.setattr(D, 'native_header', lambda path: {
        **header(), 'sample_rate_hz': 48000 if Path(path).stem == 'source' else 44100})
    calls.clear()
    root = tmp_path / 'different-native-rates'
    result = D.acquire(done_path, original, done['source_sha256'], done['source_bytes'], root, order=1)
    assert calls == ['source', *D.ROLES]
    assert result['native_sample_rates_preserved'] is True and result['source_sample_rate_hz'] == 48000
    assert result['stem_sample_rates_hz'] == {role: 44100 for role in D.ROLES}
    assert result['sample_rate_mismatch_observed'] is True
    assert result['common_sample_clock_established'] is False
    assert result['sample_clock_decoded_alignment_verified'] is False
    private = json.loads((root / 'PRIVATE-LOCAL-STEMS.json').read_text())
    assert private['files']['source']['native_header']['sample_rate_hz'] == 48000
    assert all(private['files'][role]['native_header']['sample_rate_hz'] == 44100 for role in D.ROLES)
    assert all((root / (role + '.mp3')).read_bytes() == bodies[role] for role in ('source', *D.ROLES))


def test_original_change_during_acquisition_or_bad_manifest_row_never_publishes(monkeypatch, tmp_path):
    done, bodies, original, done_path, calls = connected(monkeypatch, tmp_path)
    for order in (True, 0, 31):
        with pytest.raises(D.DownloadRefused, match='original_manifest_row_invalid'):
            D.acquire(done_path, original, done['source_sha256'], done['source_bytes'], tmp_path / str(order), order=order)
    assert calls == []
    def mutate_at_last_header(path):
        if Path(path).stem == 'other':
            original.write_bytes(b'changed local original')
        return header()
    monkeypatch.setattr(D, 'native_header', mutate_at_last_header)
    root = tmp_path / 'changed-original'
    with pytest.raises(D.DownloadRefused, match='local_original_changed_during_acquisition'):
        D.acquire(done_path, original, done['source_sha256'], done['source_bytes'], root, order=1)
    assert calls == ['source', *D.ROLES]
    assert not (root / 'STEMS-RESULT.json').exists() and not (root / 'PRIVATE-LOCAL-STEMS.json').exists()
