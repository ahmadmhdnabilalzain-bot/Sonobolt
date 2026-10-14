"""Acquire only the two frozen publisher originals; never decode or read lyrics.

Run by the parent on Linux at the fixed cloud root. Failed parts are retained.
The one setup allowance is 120 seconds; this is separate from a later pilot.
"""
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
import time
import urllib.parse
import urllib.request
import uuid

ROOT = Path('/workspaces/djai-engine')
PROTOCOL = ROOT / 'development/jam-alt-default-loader-candidate/FIXED-PROTOCOL.json'
PROTOCOL_PIN = (3956, '072ad3099df7662ba905c3db83a2577c5cdf3818281bf8a119f8c4806763aa6e')
REVISION = '28302224954ef050fe752d1628dd9bac4fc8c02b'
EXPECTED = (
    ('benchmarks/jam-alt-pilot/original/Rxbyn_-_Bad_Side.mp3', 5672448,
     '24090af9ca4886bb0551f7c1896c249af3311cce1c585092054ed5c428834d44'),
    ('benchmarks/jam-alt-pilot/original/CHRISTMAS_AVEC_TOI_-_imfreshyourepretty.mp3', 6289920,
     '618f9ce69e7703e5f0574c754f20b9899f602afd5792d832876d12b995d96fa7'),
)
MAX_TOTAL = 11962368
CHUNK = 65536
ALLOWANCE = 120.0


def physical(path, directory=False):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Expected original absolute physical path.')
    ancestors = []
    for part in [*reversed(path.parents), path]:
        row = part.lstat()
        if stat.S_ISLNK(row.st_mode) or getattr(row, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Authority contains a link/reparse point.')
        if part != path:
            if not stat.S_ISDIR(row.st_mode):
                raise ValueError('Non-directory authority ancestor.')
            ancestors.append([str(part), row.st_dev, row.st_ino])
    if directory:
        if not stat.S_ISDIR(row.st_mode):
            raise ValueError('Expected physical directory.')
        stamp = [row.st_dev, row.st_ino, row.st_mode, ancestors]
    else:
        if not stat.S_ISREG(row.st_mode) or row.st_nlink != 1:
            raise ValueError('Expected original single-link regular file.')
        stamp = [row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns, ancestors]
    return stamp


def mkdir_physical(path):
    path = Path(path)
    if not path.is_relative_to(ROOT):
        raise ValueError('Directory escaped fixed cloud root.')
    physical(ROOT, True)
    current = ROOT
    for name in path.relative_to(ROOT).parts:
        current = current / name
        try:
            current.mkdir()
        except FileExistsError:
            pass
        physical(current, True)
    return physical(path, True)


def check_time(deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError('The original 120-second acquisition allowance expired.')


def verify(path, size, sha, deadline):
    check_time(deadline)
    before = physical(path)
    if before[2] != size:
        raise ValueError('Original file size differs from the frozen publisher authority.')
    value = hashlib.sha256()
    count = 0
    with Path(path).open('rb') as stream:
        while True:
            check_time(deadline)
            block = stream.read(min(CHUNK, size + 1 - count))
            if not block:
                break
            count += len(block)
            if count > size:
                raise ValueError('Original file grew beyond the frozen bound.')
            value.update(block)
    if count != size or value.hexdigest() != sha or physical(path) != before:
        raise ValueError('Original file full hash/physical identity changed.')
    return {'path': str(path), 'bytes': size, 'sha256': sha, 'physical': before}


def read_protocol(deadline):
    before = verify(PROTOCOL, *PROTOCOL_PIN, deadline)
    with PROTOCOL.open('rb') as stream:
        raw = stream.read(PROTOCOL_PIN[0] + 1)
    if len(raw) != PROTOCOL_PIN[0] or hashlib.sha256(raw).hexdigest() != PROTOCOL_PIN[1]:
        raise ValueError('Protocol bounded buffer differs from original pin.')
    value = json.loads(raw.decode('utf-8'), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    if (value.get('schema_version') != 'jam-alt-fixed-transition-pair-v1'
            or value.get('publisher_revision') != REVISION
            or value.get('publisher') != 'jamendolyrics/jam-alt'
            or value.get('allow_pair_substitution') is not False
            or len(value.get('source_rows', [])) != 2):
        raise ValueError('Frozen fixed-pair protocol scope changed.')
    for source, expected in zip(value['source_rows'], EXPECTED):
        if (source['path_relative_to_project'], source['bytes'], source['sha256']) != expected:
            raise ValueError('Only the original fixed two publisher paths may be acquired.')
        url = ('https://huggingface.co/datasets/jamendolyrics/jam-alt/resolve/'
               + REVISION + '/' + source['publisher_repository_path'])
        if source['publisher_url'] != url:
            raise ValueError('Publisher URL differs from the frozen revision/path.')
        license = source['license']
        if (license['family'] != 'CC BY' or license['version'] != '3.0'
                or license['source_sha256'] != source['sha256']):
            raise ValueError('Original source attribution/rights record differs.')
    if verify(PROTOCOL, *PROTOCOL_PIN, deadline) != before:
        raise ValueError('Original protocol changed during admission.')
    return raw, value, before


class PublisherRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, newurl):
        parsed = urllib.parse.urlsplit(newurl)
        host = parsed.hostname or ''
        if (parsed.scheme != 'https' or parsed.username is not None or parsed.password is not None
                or parsed.port not in (None, 443)
                or not (host == 'huggingface.co' or host.endswith('.huggingface.co')
                        or host == 'hf.co' or host.endswith('.hf.co'))):
            raise ValueError('Redirect left the HTTPS publisher delivery host family.')
        return super().redirect_request(request, response, code, message, headers, newurl)


def rename_noreplace(part, final):
    """Linux atomic rename with no destination replacement; no unlink fallback."""
    native = ctypes.CDLL(None, use_errno=True)
    rename = getattr(native, 'renameat2', None)
    if rename is None:
        raise RuntimeError('Linux renameat2 is required for atomic no-overwrite publication.')
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(part), -100, os.fsencode(final), 1) != 0:
        code = ctypes.get_errno()
        if code == errno.EEXIST:
            raise FileExistsError(code, os.strerror(code), str(final))
        raise OSError(code, os.strerror(code), str(final))


def acquire(source, deadline, result):
    final = ROOT / source['path_relative_to_project']
    if final.parent != ROOT / 'benchmarks/jam-alt-pilot/original':
        raise ValueError('Acquisition escaped the two original source paths.')
    parent_stamp = mkdir_physical(final.parent)
    if os.path.lexists(final):
        row = verify(final, source['bytes'], source['sha256'], deadline)
        row['status'] = 'existing_exact_original'
        result['sources'].append(row)
        return
    part = final.with_name(final.name + '.part-' + uuid.uuid4().hex)
    attempt = {'path': str(final), 'part_path': str(part), 'bytes': 0,
               'expected_bytes': source['bytes'], 'expected_sha256': source['sha256'],
               'publisher_url': source['publisher_url'], 'status': 'exclusive_part'}
    result['attempts'].append(attempt)
    check_time(deadline)
    value = hashlib.sha256()
    with part.open('xb') as out:
        owned = physical(part)
        request = urllib.request.Request(source['publisher_url'],
            headers={'User-Agent': 'DJAI-fixed-publisher-acquisition/1.0', 'Accept-Encoding': 'identity'})
        opener = urllib.request.build_opener(PublisherRedirect())
        with opener.open(request, timeout=min(20., deadline-time.monotonic())) as response:
            if response.status != 200:
                raise ValueError('Publisher did not return a complete original file.')
            length = response.headers.get('Content-Length')
            if length is not None and int(length) != source['bytes']:
                raise ValueError('Publisher Content-Length differs from the frozen size.')
            if response.headers.get('Content-Encoding', 'identity').lower() != 'identity':
                raise ValueError('Compressed HTTP transfer cannot replace original media bytes.')
            while True:
                check_time(deadline)
                block = response.read(min(CHUNK, source['bytes'] + 1 - attempt['bytes']))
                if not block:
                    break
                attempt['bytes'] += len(block)
                if attempt['bytes'] > source['bytes']:
                    raise ValueError('Publisher stream exceeded the exact original file size.')
                if sum(x['bytes'] for x in result['attempts']) > MAX_TOTAL:
                    raise ValueError('Publisher acquisition exceeded the fixed pair total.')
                out.write(block)
                value.update(block)
        out.flush()
        os.fsync(out.fileno())
        actual = os.fstat(out.fileno())
        if (actual.st_dev, actual.st_ino) != tuple(owned[:2]) or physical(part)[:2] != owned[:2]:
            raise ValueError('Exclusive acquired part ownership changed.')
    attempt['observed_sha256'] = value.hexdigest()
    if attempt['bytes'] != source['bytes'] or value.hexdigest() != source['sha256']:
        raise ValueError('Full publisher stream SHA/size differs from the original frozen source.')
    verified = verify(part, source['bytes'], source['sha256'], deadline)
    if physical(final.parent, True) != parent_stamp:
        raise ValueError('Original destination parent ownership changed.')
    check_time(deadline)
    try:
        rename_noreplace(part, final)
    except FileExistsError:
        # Never replace a concurrently created final. Retain our validated part.
        row = verify(final, source['bytes'], source['sha256'], deadline)
        attempt['status'] = 'retained_part_existing_exact_final'
    else:
        row = verify(final, source['bytes'], source['sha256'], deadline)
        if row['physical'][:2] != verified['physical'][:2]:
            raise ValueError('Atomic final publication changed the owned original inode.')
        attempt['status'] = 'published_no_replace'
    row.update(status='acquired_exact_original', publisher_url=source['publisher_url'],
               license=source['license'])
    result['sources'].append(row)


def main():
    started = time.monotonic()
    deadline = started + ALLOWANCE
    result = {'status': 'preparing', 'scope': 'two exact original publisher MP3s; no decoding/model/lyrics',
              'setup_allowance_seconds': ALLOWANCE, 'sources': [], 'attempts': []}
    receipt = None
    prior_handler = None
    timer_owned = False
    try:
        if sys.platform != 'linux' or Path(__file__).resolve().parent != ROOT / '.runtime':
            raise ValueError('Run the fixed script only from the reviewed Linux cloud root.')
        physical(ROOT, True)
        report_root = ROOT / '.runtime/cloud-reports'
        mkdir_physical(report_root)
        receipt = report_root / ('fixed-jam-acquisition-' + uuid.uuid4().hex + '.json')
        if signal.getitimer(signal.ITIMER_REAL) != (0., 0.):
            raise ValueError('Do not replace an existing process timer.')
        prior_handler = signal.getsignal(signal.SIGALRM)
        def expired(signum, frame):
            raise TimeoutError('The one original acquisition setup allowance expired.')
        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, deadline-time.monotonic()))
        timer_owned = True
        raw, protocol, protocol_row = read_protocol(deadline)
        result['protocol'] = protocol_row
        for source in protocol['source_rows']:
            acquire(source, deadline, result)
        for source, row in zip(protocol['source_rows'], result['sources']):
            if verify(Path(row['path']), source['bytes'], source['sha256'], deadline)['physical'] != row['physical']:
                raise ValueError('Original published source changed before setup completion.')
        if verify(PROTOCOL, *PROTOCOL_PIN, deadline) != protocol_row:
            raise ValueError('Original protocol changed before setup completion.')
        check_time(deadline)
        result['status'] = 'complete_exact_publisher_sources_not_decoded'
    except BaseException as error:
        result['status'] = 'failed_parts_retained'
        result['error'] = {'type': type(error).__name__, 'message': str(error)}
    finally:
        if timer_owned:
            signal.setitimer(signal.ITIMER_REAL, 0.)
            signal.signal(signal.SIGALRM, prior_handler)
        result['elapsed_seconds'] = time.monotonic() - started
        if receipt is not None:
            physical(receipt.parent, True)
            encoded = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False).encode('utf-8')
            if len(encoded) > 32768:
                raise ValueError('Acquisition receipt exceeds its fixed small JSON bound.')
            with receipt.open('xb') as out:
                out.write(encoded)
                out.flush()
                os.fsync(out.fileno())
            print(json.dumps({'receipt': str(receipt), 'status': result['status'],
                              'sha256': hashlib.sha256(encoded).hexdigest()}))
    return 0 if result['status'] == 'complete_exact_publisher_sources_not_decoded' else 2


if __name__ == '__main__':
    raise SystemExit(main())
