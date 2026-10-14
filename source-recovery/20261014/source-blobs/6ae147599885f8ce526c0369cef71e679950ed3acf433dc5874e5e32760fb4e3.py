"""Root-executed Linux-only fixed acquisition. No torch/project/model imports.

Failed partial data stays isolated and is never admitted as a checkpoint. A
second invocation refuses existing destinations; it never retries or replaces.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
import time
import urllib.request
from datetime import datetime, timezone

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT / 'development/beat-this-final0-acquisition-candidate'
SOURCE = HERE / 'FIXED-SOURCE.json'
LICENSE = HERE / 'LICENSE.publisher.txt'
FREEZE = HERE / 'SOURCE-FREEZE.json'
URL = 'https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/final0.ckpt'
CACHE = ROOT / '.runtime/beat-this-final0-acquisition'
CHECKPOINT = CACHE / 'final0.ckpt'
RECEIPT = ROOT / '.runtime/cloud-reports/beat-this-final0-acquisition.json'
MAX_BYTES = 128 * 1024 * 1024
MAX_SECONDS = 120.0
CHUNK = 256 * 1024
START = None


def deadline():
    if START is None or time.monotonic() - START >= MAX_SECONDS:
        raise TimeoutError('Original 120-second acquisition deadline reached')


def alarm(_signal, _frame):
    raise TimeoutError('Original acquisition wall-clock alarm reached')


def identity(value):
    return [value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns]


def ancestors(path):
    rows = []
    for parent in reversed(path.absolute().parents):
        value = parent.lstat()
        if not stat.S_ISDIR(value.st_mode) or stat.S_ISLNK(value.st_mode):
            raise ValueError('Non-physical directory in authority path: ' + str(parent))
        rows.append((str(parent), value.st_dev, value.st_ino, value.st_mode))
    return rows


def check_ancestors(rows):
    for name, device, inode, mode in rows:
        value = Path(name).lstat()
        if (value.st_dev, value.st_ino, value.st_mode) != (device, inode, mode):
            raise ValueError('Original directory authority changed: ' + name)


def read_file(path, limit):
    deadline()
    parents = ancestors(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit:
        raise ValueError('Invalid physical bounded file: ' + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if identity(os.fstat(fd)) != identity(before):
            raise ValueError('Opened authority differs: ' + str(path))
        with os.fdopen(fd, 'rb', closefd=False) as handle:
            data = handle.read(limit + 1)
        if len(data) > limit or len(data) != before.st_size:
            raise ValueError('Bounded authority size changed: ' + str(path))
        if identity(os.fstat(fd)) != identity(before):
            raise ValueError('Read authority changed: ' + str(path))
    finally:
        os.close(fd)
    check_ancestors(parents)
    if identity(path.lstat()) != identity(before):
        raise ValueError('Original leaf changed: ' + str(path))
    deadline()
    return data, {'path': str(path), 'bytes': len(data),
                  'sha256': hashlib.sha256(data).hexdigest(),
                  'physical': identity(before)}, parents


def verify_row(row):
    data, current, _parents = read_file(Path(row['path']), row['bytes'])
    if current != row:
        raise ValueError('Retained input authority changed: ' + row['path'])
    return data


def verify_checkpoint(row, parents):
    deadline()
    check_ancestors(parents)
    path = Path(row['path'])
    before = path.lstat()
    if identity(before) != row['physical'] or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError('Checkpoint authority changed')
    digest = hashlib.sha256()
    count = 0
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if identity(os.fstat(fd)) != row['physical']:
            raise ValueError('Opened checkpoint is not original')
        while True:
            deadline()
            block = os.read(fd, CHUNK)
            if not block:
                break
            digest.update(block)
            count += len(block)
            if count > MAX_BYTES:
                raise ValueError('Checkpoint exceeds fixed cap')
        if identity(os.fstat(fd)) != row['physical']:
            raise ValueError('Checkpoint changed during byte proof')
    finally:
        os.close(fd)
    if count != row['bytes'] or digest.hexdigest() != row['sha256']:
        raise ValueError('Original checkpoint bytes differ')
    check_ancestors(parents)
    if identity(path.lstat()) != row['physical']:
        raise ValueError('Checkpoint changed after byte proof')
    deadline()


def exclusive_write(path, payload):
    deadline()
    parents = ancestors(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    original = os.fstat(fd)
    try:
        with os.fdopen(fd, 'wb', closefd=False) as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        current = os.fstat(fd)
        if (current.st_dev, current.st_ino, current.st_mode, current.st_nlink) != (
                original.st_dev, original.st_ino, original.st_mode, 1):
            raise ValueError('Published original FD changed')
    finally:
        os.close(fd)
    check_ancestors(parents)
    if identity(path.lstat()) != identity(current):
        raise ValueError('Published original path changed')
    data, row, _ = read_file(path, len(payload))
    if data != payload:
        raise ValueError('Published bytes differ from intended payload')
    return row


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Fixed publisher URL redirected; no alternate URL admitted')


def acquire():
    global START
    START = time.monotonic()
    if sys.platform != 'linux' or Path.cwd() != ROOT or Path(__file__).absolute() != HERE / 'acquire_final0.py':
        raise ValueError('Only the reviewed absolute cloud entry at the fixed root is admitted')
    if not sys.dont_write_bytecode:
        raise ValueError('Use original -B invocation')
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, MAX_SECONDS)
    try:
        source_bytes, source_row, _ = read_file(SOURCE, 64 * 1024)
        source = json.loads(source_bytes)
        if (source.get('schema') != 'beat-this-final0-fixed-acquisition-source-v1'
                or source.get('model') != 'final0' or source.get('source_url') != URL
                or source.get('expected_publisher_sha256') is not None
                or source.get('maximum_checkpoint_bytes') != MAX_BYTES
                or source.get('maximum_seconds') != MAX_SECONDS
                or source.get('checkpoint_path') != str(CHECKPOINT)
                or source.get('receipt_path') != str(RECEIPT)
                or source.get('candidate_cache') != str(CACHE)
                or source.get('selection_search') is not False
                or source.get('additional_seeds') is not False or source.get('tuning') is not False):
            raise ValueError('Fixed source declaration differs')
        license_data, license_row, _ = read_file(LICENSE, 16 * 1024)
        blob = hashlib.sha1(b'blob ' + str(len(license_data)).encode('ascii') + b'\0' + license_data).hexdigest()
        if len(license_data) != 1113 or blob != '741094027c09a66d7d06c45d62e5dac33a7317ad':
            raise ValueError('Original publisher MIT license differs')
        freeze_data, freeze_row, _ = read_file(FREEZE, 128 * 1024)
        freeze = json.loads(freeze_data)
        retained = [source_row, license_row, freeze_row]
        seen = set()
        for expected in freeze['files']:
            path = ROOT / expected['path']
            if path.parent != HERE or path.name in seen:
                raise ValueError('Invalid reviewed source member')
            seen.add(path.name)
            _data, row, _ = read_file(path, 128 * 1024)
            if (row['bytes'], row['sha256']) != (expected['bytes'], expected['sha256']):
                raise ValueError('Reviewed packet byte mismatch')
            retained.append(row)
        if seen != {'acquire_final0.py', 'FIXED-SOURCE.json', 'LICENSE.publisher.txt', 'README.md'}:
            raise ValueError('Reviewed source closure is not exact')
        ancestors(CACHE)
        # mkdir refuses every preexisting leaf, including dangling links.
        CACHE.mkdir(mode=0o700)
        cache_identity = CACHE.lstat()
        if not stat.S_ISDIR(cache_identity.st_mode):
            raise ValueError('Exclusive cache is not physical')
        if os.path.lexists(RECEIPT):
            raise FileExistsError('Receipt already exists; acquisition is one-use')
        checkpoint_parents = ancestors(CHECKPOINT)
        original_cache = (str(CACHE), cache_identity.st_dev, cache_identity.st_ino, cache_identity.st_mode)
        if original_cache not in checkpoint_parents:
            raise ValueError('Exclusively created cache directory was replaced')
        check_ancestors([original_cache])
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        request = urllib.request.Request(URL, headers={'Accept-Encoding': 'identity',
                                                     'User-Agent': 'DJAI-fixed-final0-acquisition/1'})
        deadline()
        with opener.open(request, timeout=min(15.0, MAX_SECONDS - (time.monotonic() - START))) as response:
            if response.status != 200 or response.geturl() != URL:
                raise ValueError('No exact successful publisher response')
            encoding = response.headers.get('Content-Encoding')
            if encoding is not None and encoding.lower() != 'identity':
                raise ValueError('Encoded transfer is not the original checkpoint entity')
            declared_length = response.headers.get('Content-Length')
            if declared_length is not None and (not declared_length.isascii() or not declared_length.isdigit()
                    or not 0 < int(declared_length) <= MAX_BYTES):
                raise ValueError('Invalid or oversized declared checkpoint length')
            transport = {'requested_url': URL, 'response_url': response.geturl(),
                         'http_status': response.status, 'content_length': declared_length,
                         'content_type': response.headers.get('Content-Type'),
                         'etag': response.headers.get('ETag'), 'last_modified': response.headers.get('Last-Modified'),
                         'tls': 'standard_library_default_certificate_verification',
                         'redirects_admitted': False, 'proxy_environment_used': False}
            check_ancestors(checkpoint_parents)
            fd = os.open(CHECKPOINT, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            original = os.fstat(fd)
            digest = hashlib.sha256()
            count = 0
            try:
                with os.fdopen(fd, 'wb', closefd=False) as handle:
                    while True:
                        deadline()
                        block = response.read(CHUNK)
                        if not block:
                            break
                        count += len(block)
                        if count > MAX_BYTES:
                            raise ValueError('Fixed 128 MiB checkpoint ceiling exceeded')
                        digest.update(block)
                        handle.write(block)
                    handle.flush()
                    os.fsync(fd)
                final = os.fstat(fd)
                if (final.st_dev, final.st_ino, final.st_mode, final.st_nlink) != (
                        original.st_dev, original.st_ino, original.st_mode, 1):
                    raise ValueError('Original checkpoint FD changed')
            finally:
                os.close(fd)
            if count == 0 or (declared_length is not None and count != int(declared_length)):
                raise ValueError('Empty or truncated publisher checkpoint')
            checkpoint = {'path': str(CHECKPOINT), 'bytes': count, 'sha256': digest.hexdigest(),
                          'physical': identity(final)}
        verify_checkpoint(checkpoint, checkpoint_parents)
        for row in retained:
            verify_row(row)
        payload = {'schema': 'beat-this-final0-acquisition-receipt-v1',
                   'status': 'acquired_bytes_not_loaded', 'model': 'final0',
                   'checkpoint_reference': checkpoint, 'source_declaration_reference': source_row,
                   'publisher_license_reference': license_row, 'source_freeze_reference': freeze_row,
                   'reviewed_source_files': retained, 'transport': transport,
                   'completed_at_utc': datetime.now(timezone.utc).isoformat(),
                   'original_timeout_seconds': MAX_SECONDS,
                   'elapsed_seconds_before_receipt': time.monotonic() - START,
                   'maximum_bytes': MAX_BYTES, 'independent_checkpoint_readback_verified': True,
                   'publisher_sha256': None, 'sha256_kind': 'observed_received_and_read_back_bytes',
                   'training_data_rights': 'Publisher cautions that some training files are copyrighted or under limited Creative Commons licenses; not independently resolved here.',
                   'model_loaded': False, 'inference_performed': False,
                   'installed_small0_modified': False, 'quality_or_heldout_qualification': False}
        receipt = exclusive_write(RECEIPT, (json.dumps(payload, sort_keys=True, indent=2,
                                  allow_nan=False) + '\n').encode('utf-8'))
        # All original authorities remain original after the receipt publication.
        verify_checkpoint(checkpoint, checkpoint_parents)
        for row in retained:
            verify_row(row)
        verify_row(receipt)
        deadline()
        print(json.dumps({'terminal_acquisition_complete': True,
                          'receipt_reference': receipt,
                          'checkpoint_reference': checkpoint,
                          'elapsed_seconds': time.monotonic() - START,
                          'model_loaded': False, 'inference_performed': False}, sort_keys=True))
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--acquire', action='store_true', required=True)
    parser.parse_args()
    acquire()
