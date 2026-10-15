"""One fixed public ZIP member, bounded HTTP ranges; run only on approved cloud."""
import argparse
import hashlib
import json
import os
import signal
import struct
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

ARCHIVE_BYTES = 58492257
ARCHIVE_MD5 = 'dea40fd18f14d899643c4ba221b33a46'
MEMBER_BYTES = 3105390
MEMBER_SHA256 = '8dcc99c3b08a9a5800b793e3d65cccfb4464961f15cf8ccde25bd4c8b853d519'
MEMBER_MD5 = '81c978f8c22d8155633417dda7490dc5'
MEMBER_NAMES = {'Audio/vocadito_2.wav', 'vocadito/Audio/vocadito_2.wav'}
RECORD_URL = 'https://zenodo.org/api/records/5578807'
CONTENT_URL = 'https://zenodo.org/api/records/5578807/files/vocadito.zip/content'
CONTENT_URLS = {CONTENT_URL, 'https://zenodo.org/records/5578807/files/vocadito.zip?download=1',
                'https://zenodo.org/record/5578807/files/vocadito.zip?download=1'}
MAX_BYTES = 4 * 1024 * 1024
MAX_REQUESTS = 5
MAX_SECONDS = 300
MAX_CENTRAL = 512 * 1024
MAX_LOCAL_EXTRA = 4096
ATTRIBUTION = ('Rachel M. Bittner, Katherine Pasalo, Juan Jose Bosch, Gabriel Meseguer Brocal, '
               'David Rubinstein (2021), vocadito, doi:10.5281/zenodo.5578807; '
               'https://zenodo.org/records/5578807; CC-BY-4.0 '
               'https://creativecommons.org/licenses/by/4.0/. '
               'Unchanged Audio/vocadito_2.wav extracted from the publisher ZIP; no audio processing.\n')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def eocd(tail, start):
    matches = []
    for at in range(max(0, len(tail) - 65557), len(tail) - 21):
        if tail[at:at + 4] != b'PK\x05\x06':
            continue
        fields = struct.unpack_from('<4s4H2IH', tail, at)
        if at + 22 + fields[7] == len(tail):
            matches.append((at, fields))
    require(len(matches) == 1, 'ambiguous_or_missing_EOCD')
    at, f = matches[0]
    require(start + len(tail) == ARCHIVE_BYTES, 'tail_extent')
    require(f[1] == f[2] == 0 and f[3] == f[4], 'multidisk_refused')
    require(0 < f[4] < 65535 and f[4] <= 2000, 'ZIP64_or_entry_bound')
    require(0 < f[5] <= MAX_CENTRAL and f[6] != 0xffffffff, 'central_bound')
    require(f[6] + f[5] == start + at, 'central_EOCD_link')
    return {'entries': f[4], 'bytes': f[5], 'offset': f[6]}


def central_member(data, directory):
    require(len(data) == directory['bytes'], 'central_length')
    at, names, found = 0, set(), []
    for _ in range(directory['entries']):
        require(at + 46 <= len(data), 'central_header_truncated')
        f = struct.unpack_from('<4s6H3I5H2I', data, at)
        require(f[0] == b'PK\x01\x02', 'central_signature')
        end = at + 46 + f[10] + f[11] + f[12]
        require(end <= len(data) and f[10] > 0 and f[13] == 0, 'central_entry_extent')
        name_bytes = data[at + 46:at + 46 + f[10]]
        name = name_bytes.decode('utf-8' if f[3] & 0x800 else 'cp437')
        require('\x00' not in name and '\\' not in name and not name.startswith('/')
                and all(p not in ('.', '..') for p in name.split('/')), 'unsafe_ZIP_name')
        require(name not in names, 'duplicate_central_name')
        names.add(name)
        if name in MEMBER_NAMES:
            require(f[3] & ~0x80e == 0 and f[4] in (0, 8)
                    and (f[4] == 8 or f[3] & 6 == 0), 'member_flags_or_method')
            require(f[8] > 0 and f[8] <= MEMBER_BYTES and f[9] == MEMBER_BYTES, 'member_sizes')
            require((f[15] >> 16) & 0o170000 != 0o120000, 'symlink_member')
            require(f[16] + 30 + f[10] + f[8] <= directory['offset'], 'member_central_overlap')
            found.append({'name': name, 'name_bytes': name_bytes, 'flags': f[3], 'method': f[4],
                          'crc32': f[7], 'compressed': f[8], 'bytes': f[9], 'offset': f[16]})
        at = end
    require(at == len(data) and len(found) == 1, 'central_count_or_ambiguous_member')
    return found[0]


def local_member(block, row):
    require(len(block) >= 30, 'local_header_truncated')
    f = struct.unpack_from('<4s5H3I2H', block)
    require(f[0] == b'PK\x03\x04' and f[2] == row['flags'] and f[3] == row['method'], 'local_central_type')
    require(f[9] == len(row['name_bytes']) and f[10] <= MAX_LOCAL_EXTRA, 'local_name_extra_bound')
    require(block[30:30 + f[9]] == row['name_bytes'], 'local_central_name')
    for actual, expected in zip(f[6:9], (row['crc32'], row['compressed'], row['bytes'])):
        require(actual == expected or (row['flags'] & 8 and actual == 0), 'local_central_sizes_crc')
    begin = 30 + f[9] + f[10]
    end = begin + row['compressed']
    require(end <= len(block), 'member_payload_truncated')
    compressed = block[begin:end]
    if row['method'] == 0:
        require(row['compressed'] == row['bytes'], 'stored_size')
        raw = compressed
    else:
        decoder = zlib.decompressobj(-15)
        raw = decoder.decompress(compressed, row['bytes'] + 1)
        require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail, 'deflate_extent_or_bomb')
    require(len(raw) == row['bytes'] and zlib.crc32(raw) & 0xffffffff == row['crc32'], 'member_length_crc')
    return raw


def native_header(raw):
    require(len(raw) >= 44 and raw[:4] == b'RIFF' and raw[8:12] == b'WAVE', 'native_RIFF')
    require(struct.unpack_from('<I', raw, 4)[0] + 8 == len(raw), 'native_RIFF_extent')
    at, fmt, data = 12, None, None
    while at < len(raw):
        require(at + 8 <= len(raw), 'native_chunk_header')
        name, size = struct.unpack_from('<4sI', raw, at)
        begin, end = at + 8, at + 8 + size
        require(end <= len(raw), 'native_chunk_extent')
        if name == b'fmt ':
            require(fmt is None and size == 16, 'native_format')
            fmt = struct.unpack_from('<HHIIHH', raw, begin)
        if name == b'data':
            require(data is None, 'duplicate_data')
            data = size
        at = end + size % 2
    require(at == len(raw) and fmt == (1, 1, 44100, 88200, 2, 16)
            and data == 1552673 * 2, 'native_geometry')
    return {'format': 'PCM16', 'rate': 44100, 'channels': 1, 'frames': 1552673, 'data_bytes': data}


def publisher_record(raw):
    record = json.loads(raw)
    require(str(record['id']) == '5578807' and record['metadata']['license']['id'] == 'cc-by-4.0', 'publisher_rights')
    entries = [f for f in record['files'] if f['key'] == 'vocadito.zip']
    require(len(entries) == 1 and entries[0]['size'] == ARCHIVE_BYTES
            and entries[0]['checksum'] == 'md5:' + ARCHIVE_MD5, 'publisher_archive_identity')
    return {'record_id': 5578807, 'license': 'CC-BY-4.0', 'archive_bytes': ARCHIVE_BYTES,
            'publisher_full_archive_md5': ARCHIVE_MD5, 'full_archive_checksum_recomputed': False}


def range_headers(status, headers, start, end):
    require(status == 206, 'Range_not_supported_no_fallback')
    require(headers.get('Content-Range') == f'bytes {start}-{end}/{ARCHIVE_BYTES}', 'Content_Range')
    require(headers.get('Content-Length') == str(end - start + 1), 'Content_Length')
    require(headers.get('Content-Encoding', 'identity').lower() == 'identity', 'Content_Encoding')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Client:
    def __init__(self):
        self.started = time.monotonic()
        self.requests = []
        self.read_bytes = 0
        self.url = CONTENT_URL
        self.opener = urllib.request.build_opener(NoRedirect)

    def remaining(self):
        left = MAX_SECONDS - (time.monotonic() - self.started)
        require(left > 0, 'shared_300s_exhausted')
        return left

    def get(self, *, span=None):
        url = RECORD_URL if span is None else self.url
        bound = 131072 if span is None else span[1] - span[0] + 1
        require(bound > 0 and self.read_bytes + bound <= MAX_BYTES, 'combined_4MiB_budget')
        while True:
            require(len(self.requests) < MAX_REQUESTS, 'five_request_budget')
            headers = {'Accept-Encoding': 'identity', 'User-Agent': 'DJAI-fixed-public-member-recovery/1'}
            if span is not None:
                require(0 <= span[0] <= span[1] < ARCHIVE_BYTES, 'request_extent')
                headers['Range'] = f'bytes={span[0]}-{span[1]}'
            receipt = {'kind': 'publisher_metadata' if span is None else 'archive_range',
                       'span': list(span) if span else None, 'read_bytes': 0, 'status': None}
            self.requests.append(receipt)
            try:
                response = self.opener.open(urllib.request.Request(url, headers=headers), timeout=min(30, self.remaining()))
            except urllib.error.HTTPError as error:
                receipt['status'] = error.code
                location = error.headers.get('Location', '')
                error.close()
                require(span is not None and error.code in (301, 302, 303, 307, 308), 'HTTP_refusal')
                resolved = urllib.parse.urljoin(url, location)
                require(resolved in CONTENT_URLS and resolved != url, 'unapproved_redirect')
                url = self.url = resolved
                continue
            with response:
                receipt['status'] = response.status
                if span is not None:
                    range_headers(response.status, response.headers, *span)
                else:
                    require(response.status == 200 and response.headers.get('Content-Encoding', 'identity').lower() == 'identity', 'metadata_HTTP')
                chunks = []
                while receipt['read_bytes'] < bound:
                    self.remaining()
                    # read1 permits progress/deadline checks without waiting to fill a 64KiB buffer.
                    chunk = response.read1(min(65536, bound - receipt['read_bytes']))
                    if not chunk:
                        break
                    receipt['read_bytes'] += len(chunk)
                    self.read_bytes += len(chunk)
                    require(receipt['read_bytes'] <= bound and self.read_bytes <= MAX_BYTES, 'response_byte_bound')
                    chunks.append(chunk)
                raw = b''.join(chunks)
                if span is not None:
                    require(len(raw) == bound, 'partial_range_response')
                else:
                    require(len(raw) < bound, 'metadata_byte_bound')
                receipt['sha256'] = sha(raw)
                return raw


def save_json(path, value, *, owned=None):
    mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGALRM}) if owned is not None else None
    try:
        with path.open('x', encoding='utf-8', newline='\n') as handle:
            if owned is not None:
                info = os.fstat(handle.fileno())
                owned[path] = (info.st_dev, info.st_ino)
                signal.pthread_sigmask(signal.SIG_SETMASK, mask)
                mask = None
            json.dump(value, handle, indent=2)
            handle.write('\n')
    finally:
        if mask is not None:
            signal.pthread_sigmask(signal.SIG_SETMASK, mask)


def retract_owned(owned):
    receipts = []
    for path, identity in owned.items():
        state = 'foreign_replacement_preserved'
        try:
            info = path.lstat()
            if (info.st_dev, info.st_ino) == identity:
                path.unlink()
                state = 'owned_file_retracted'
        except FileNotFoundError:
            state = 'already_absent'
        except OSError:
            state = 'cleanup_failed'
        receipts.append({'name': path.name, 'state': state})
    return receipts


def recover(output):
    require(hasattr(signal, 'setitimer'), 'cloud_POSIX_timer_required')
    require(signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0), 'preexisting_timer_refused')
    output = Path(output).absolute()
    output.mkdir(parents=True, exist_ok=False)
    client, stage, owned = Client(), 'publisher_rights', {}
    previous_handler = signal.getsignal(signal.SIGALRM)
    def expired(signum, frame):
        raise TimeoutError('fixed_300s_wall_budget')
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, client.remaining())
    try:
        metadata = client.get()
        rights = publisher_record(metadata)
        (output / 'publisher-record.json').write_bytes(metadata)
        (output / 'ATTRIBUTION.txt').write_text(ATTRIBUTION, encoding='utf-8')
        stage = 'EOCD'
        tail_start = ARCHIVE_BYTES - 65557
        tail = client.get(span=(tail_start, ARCHIVE_BYTES - 1))
        directory = eocd(tail, tail_start)
        stage = 'central_directory'
        if directory['offset'] >= tail_start:
            offset = directory['offset'] - tail_start
            central = tail[offset:offset + directory['bytes']]
        else:
            central = client.get(span=(directory['offset'], directory['offset'] + directory['bytes'] - 1))
        member = central_member(central, directory)
        stage = 'local_header_and_member'
        end = min(directory['offset'], member['offset'] + 30 + len(member['name_bytes'])
                  + MAX_LOCAL_EXTRA + member['compressed']) - 1
        block = client.get(span=(member['offset'], end))
        raw = local_member(block, member)
        stage = 'member_identity_and_native_header'
        require(len(raw) == MEMBER_BYTES and sha(raw) == MEMBER_SHA256
                and hashlib.md5(raw).hexdigest() == MEMBER_MD5, 'fixed_member_hash')
        geometry = native_header(raw)
        client.remaining()
        with (output / 'vocadito_2.wav').open('xb') as handle:
            info = os.fstat(handle.fileno())
            owned[output / 'vocadito_2.wav'] = (info.st_dev, info.st_ino)
            handle.write(raw)
        result = {'schema': 'fixed-vocadito-V2-range-member-v1', 'status': 'exact_member_admitted',
                  'source': CONTENT_URL, 'rights': rights, 'member': member['name'],
                  'bytes': len(raw), 'sha256': sha(raw), 'md5': MEMBER_MD5, 'native': geometry,
                  'central_sha256': sha(central), 'central': directory, 'requests': client.requests,
                  'response_bytes_read': client.read_bytes, 'elapsed_seconds': time.monotonic() - client.started,
                  'limits': {'requests': MAX_REQUESTS, 'read_bytes': MAX_BYTES, 'seconds': MAX_SECONDS},
                  'full_archive_acquired': False, 'models_DSP_or_annotations_read': False,
                  'musical_phonation_bar_or_studio_clean_truth': False}
        stage = 'completion_publication'
        save_json(output / 'ACQUISITION.json', result, owned=owned)
        client.remaining()
        signal.setitimer(signal.ITIMER_REAL, 0)
        return result
    except Exception as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        retraction = retract_owned(owned)
        save_json(output / 'FAILED-ACQUISITION.json', {'status': 'not_admitted', 'failed_stage': stage,
                  'error_type': type(error).__name__, 'requests': client.requests,
                  'response_bytes_read': client.read_bytes, 'elapsed_seconds': time.monotonic() - client.started,
                  'owned_publication_retraction': retraction,
                  'retry_or_full_archive_fallback': False})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    arguments = parser.parse_args()
    recover(arguments.output)
