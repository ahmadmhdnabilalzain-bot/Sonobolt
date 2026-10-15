"""Prospective cloud-only controls; synthetic bytes and fake HTTP, no media GET."""
import importlib.util
import io
import json
import struct
import zipfile
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location('fixed_vocadito_fetcher', Path(__file__).with_name('fetcher.py'))
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)


def archive(names=('Audio/vocadito_2.wav',), raw=None, compression=zipfile.ZIP_DEFLATED):
    raw = b'x' * D.MEMBER_BYTES if raw is None else raw
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=compression) as z:
        for name in names:
            z.writestr(name, raw)
    return output.getvalue()


def directory_and_row(data, monkeypatch):
    monkeypatch.setattr(D, 'ARCHIVE_BYTES', len(data))
    start = max(0, len(data) - 65557)
    directory = D.eocd(data[start:], start)
    central = data[directory['offset']:directory['offset'] + directory['bytes']]
    return directory, D.central_member(central, directory), central


def record():
    return {'id': 5578807, 'metadata': {'license': {'id': 'cc-by-4.0'}},
            'files': [{'key': 'vocadito.zip', 'size': D.ARCHIVE_BYTES,
                       'checksum': 'md5:' + D.ARCHIVE_MD5}]}


def wav():
    pcm_bytes = 1552673 * 2
    return (b'RIFF' + struct.pack('<I', pcm_bytes + 36) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 1, 44100, 88200, 2, 16)
            + b'data' + struct.pack('<I', pcm_bytes) + bytes(pcm_bytes))


def test_range_requires_exact206_extent_length_identity():
    h = {'Content-Range': f'bytes 1-3/{D.ARCHIVE_BYTES}', 'Content-Length': '3'}
    D.range_headers(206, h, 1, 3)
    for status, changed in [(200, h), (206, dict(h, **{'Content-Range': 'bytes 1-3/99'})),
                            (206, dict(h, **{'Content-Length': '4'})),
                            (206, dict(h, **{'Content-Encoding': 'gzip'}))]:
        with pytest.raises(ValueError):
            D.range_headers(status, changed, 1, 3)


def test_eocd_links_exact_directory_and_extent(monkeypatch):
    data = archive()
    directory, row, _ = directory_and_row(data, monkeypatch)
    assert directory['entries'] == 1 and row['bytes'] == D.MEMBER_BYTES


def test_eocd_rejects_missing_multidisk_zip64_and_wrong_link(monkeypatch):
    original = archive()
    monkeypatch.setattr(D, 'ARCHIVE_BYTES', len(original))
    with pytest.raises(ValueError):
        D.eocd(original[:-1], 0)
    for offset, fmt, value in [(4, '<H', 1), (10, '<H', 65535), (16, '<I', 0)]:
        data = bytearray(original)
        at = data.rfind(b'PK\x05\x06')
        struct.pack_into(fmt, data, at + offset, value)
        with pytest.raises(ValueError):
            D.eocd(data, 0)


def test_central_rejects_both_permitted_member_aliases(monkeypatch):
    data = archive(('Audio/vocadito_2.wav', 'vocadito/Audio/vocadito_2.wav'))
    with pytest.raises(ValueError, match='ambiguous'):
        directory_and_row(data, monkeypatch)


def test_central_rejects_encryption_unsupported_method_size_symlink(monkeypatch):
    data = archive()
    directory, _, central = directory_and_row(data, monkeypatch)
    for offset, fmt, value in [(8, '<H', 1), (10, '<H', 99), (24, '<I', D.MEMBER_BYTES + 1),
                               (38, '<I', 0o120777 << 16)]:
        changed = bytearray(central)
        struct.pack_into(fmt, changed, offset, value)
        with pytest.raises(ValueError):
            D.central_member(changed, directory)


def test_local_deflate_roundtrip_validates_original_crc(monkeypatch):
    data = archive()
    _, row, _ = directory_and_row(data, monkeypatch)
    assert D.local_member(data[row['offset']:], row) == b'x' * D.MEMBER_BYTES


def test_local_rejects_crc_name_method_and_header_mismatch(monkeypatch):
    data = archive()
    _, row, _ = directory_and_row(data, monkeypatch)
    for offset in [8, 14, 30]:
        changed = bytearray(data[row['offset']:])
        changed[offset] ^= 1
        with pytest.raises(ValueError):
            D.local_member(changed, row)


def test_local_rejects_truncation_extra_bound_and_expansion(monkeypatch):
    data = archive()
    _, row, _ = directory_and_row(data, monkeypatch)
    with pytest.raises(ValueError):
        D.local_member(data[:31], row)
    changed = bytearray(data)
    struct.pack_into('<H', changed, 28, D.MAX_LOCAL_EXTRA + 1)
    with pytest.raises(ValueError):
        D.local_member(changed, row)
    small = dict(row, bytes=1)
    changed = bytearray(data)
    struct.pack_into('<I', changed, 22, 1)
    with pytest.raises(ValueError):
        D.local_member(changed, small)


def test_native_header_reports_exact_full_pcm16_frames():
    assert D.native_header(wav()) == {'format': 'PCM16', 'rate': 44100, 'channels': 1,
                                    'frames': 1552673, 'data_bytes': 3105346}


def test_native_header_rejects_wrong_rate_and_truncated_data():
    data = bytearray(wav())
    struct.pack_into('<I', data, 24, 48000)
    with pytest.raises(ValueError):
        D.native_header(data)
    with pytest.raises(ValueError):
        D.native_header(wav()[:-2])


def test_publisher_requires_exact_rights_extent_and_checksum():
    assert D.publisher_record(json.dumps(record()))['full_archive_checksum_recomputed'] is False
    changed = record()
    changed['metadata']['license']['id'] = 'cc-by-nc-4.0'
    with pytest.raises(ValueError):
        D.publisher_record(json.dumps(changed))
    changed = record()
    changed['files'][0]['checksum'] = 'md5:' + '0' * 32
    with pytest.raises(ValueError):
        D.publisher_record(json.dumps(changed))


def test_client_refuses_request_and_combined_byte_budgets_before_network():
    client = D.Client()
    client.requests = [{}] * 5
    with pytest.raises(ValueError, match='five_request'):
        client.get(span=(0, 1))
    client.requests = []
    client.read_bytes = D.MAX_BYTES
    with pytest.raises(ValueError, match='4MiB'):
        client.get(span=(0, 1))


class Response:
    def __init__(self, status, headers, body):
        self.status, self.headers, self.body, self.reads = status, headers, io.BytesIO(body), 0
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass
    def read1(self, count):
        self.reads += 1
        return self.body.read(count)


class Opener:
    def __init__(self, response):
        self.response, self.calls = response, 0
    def open(self, *args, **kwargs):
        self.calls += 1
        return self.response


def test_range200_refuses_without_read_or_fullbody_fallback():
    response = Response(200, {}, b'not admitted')
    client = D.Client()
    client.opener = Opener(response)
    with pytest.raises(ValueError, match='Range_not_supported'):
        client.get(span=(0, 1))
    assert response.reads == 0 and client.opener.calls == 1 and client.read_bytes == 0


def test_partial206_retains_progress_without_retry():
    response = Response(206, {'Content-Range': f'bytes 0-3/{D.ARCHIVE_BYTES}', 'Content-Length': '4'}, b'xx')
    client = D.Client()
    client.opener = Opener(response)
    with pytest.raises(ValueError, match='partial_range'):
        client.get(span=(0, 3))
    assert client.opener.calls == 1 and client.read_bytes == 2 and client.requests[0]['read_bytes'] == 2


def test_recovery_wrong_member_sha_retains_failure_and_never_publishes(tmp_path, monkeypatch):
    data = archive(raw=wav(), compression=zipfile.ZIP_STORED)
    monkeypatch.setattr(D, 'ARCHIVE_BYTES', len(data))
    class FakeClient:
        started = D.time.monotonic()
        requests = []
        read_bytes = 0
        def remaining(self):
            return 100
        def get(self, *, span=None):
            return json.dumps(record()).encode() if span is None else data[span[0]:span[1] + 1]
    monkeypatch.setattr(D, 'Client', FakeClient)
    output = tmp_path / 'new'
    with pytest.raises(ValueError, match='fixed_member_hash'):
        D.recover(output)
    failure = json.loads((output / 'FAILED-ACQUISITION.json').read_bytes())
    assert failure['failed_stage'] == 'member_identity_and_native_header'
    assert not (output / 'vocadito_2.wav').exists() and not (output / 'ACQUISITION.json').exists()


def test_recovery_refuses_reuse_of_existing_directory(tmp_path):
    with pytest.raises(FileExistsError):
        D.recover(tmp_path)


def test_failure_after_completion_write_retracts_owned_only_and_retains_journal(tmp_path, monkeypatch):
    raw = wav()
    data = archive(raw=raw, compression=zipfile.ZIP_STORED)
    monkeypatch.setattr(D, 'ARCHIVE_BYTES', len(data))
    monkeypatch.setattr(D, 'MEMBER_SHA256', D.sha(raw))
    monkeypatch.setattr(D, 'MEMBER_MD5', D.hashlib.md5(raw).hexdigest())
    class FakeClient:
        started = D.time.monotonic()
        requests = []
        read_bytes = 0
        def remaining(self):
            return 100
        def get(self, *, span=None):
            return json.dumps(record()).encode() if span is None else data[span[0]:span[1] + 1]
    monkeypatch.setattr(D, 'Client', FakeClient)
    original_save = D.save_json
    for replace in (False, True):
        output = tmp_path / ('replacement' if replace else 'owned')
        def fail_after_write(path, value, **kwargs):
            original_save(path, value, **kwargs)
            if path.name == 'ACQUISITION.json':
                assert json.loads(path.read_bytes())['status'] == 'exact_member_admitted'
                if replace:
                    foreign = output / 'foreign.tmp'
                    foreign.write_bytes(b'foreign replacement must survive')
                    D.os.replace(foreign, path)
                raise RuntimeError('controlled_after_completion_write')
        monkeypatch.setattr(D, 'save_json', fail_after_write)
        with pytest.raises(RuntimeError, match='controlled_after_completion_write'):
            D.recover(output)
        failure = json.loads((output / 'FAILED-ACQUISITION.json').read_bytes())
        states = {r['name']: r['state'] for r in failure['owned_publication_retraction']}
        assert failure['failed_stage'] == 'completion_publication'
        assert not (output / 'vocadito_2.wav').exists()
        assert states['vocadito_2.wav'] == 'owned_file_retracted'
        if replace:
            assert (output / 'ACQUISITION.json').read_bytes() == b'foreign replacement must survive'
            assert states['ACQUISITION.json'] == 'foreign_replacement_preserved'
        else:
            assert not (output / 'ACQUISITION.json').exists()
            assert states['ACQUISITION.json'] == 'owned_file_retracted'
