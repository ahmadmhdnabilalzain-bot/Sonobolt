"""Fixed two publisher ZIP members only; stdlib, cloud only, no audio decoding."""
import hashlib
import html.parser
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import time
import urllib.request
import uuid
import zipfile
import zlib

ROOT = Path('/workspaces/djai-engine')
PAGE = 'https://zenodo.org/records/3371780'
URL = PAGE + '/files/audio_mono-mic.zip'
TOTAL = 656927981
TAIL_SHA = '8953628872a283caa061b9851ad727655c50e6d5dcbb1bece3273ce2ecafd2b8'
MEMBERS = (
    ('00_BN1-129-Eb_solo_mic.wav', 495865993, 1126174, 0xd2dbc435,
     '2a6057d0485d8ee2f4a04175ee085d610c0f7a13194e083b13ce803bec091d43',
     'f4c96caf2f5428ddddfd5aecd78b9ca0d03ace741aea102cf78844ff631cea95'),
    ('01_BN1-129-Eb_solo_mic.wav', 325808071, 1097762, 0xcbbeefe8,
     '76330537c6a88df56c7e338da9dd81d84cbf7f3a5ae7cd1b32a663bded6b76b4',
     'b8bd7ce0fde0e5c683b4b87fb472a7fed03da5e8c7374f6d43ca2314b0cbc5c8'),
)
SIZE = 1969056
START = time.monotonic()
NETWORK_BYTES = 0
TRACE = {'schema': 'b03-fixed-two-publisher-recovery-v1', 'scope':
         'Two unchanged GuitarSet1.1.0 development WAV members; no decoding/model/inference.',
         'full_archive_verified': False, 'full_archive_md5_verified': False,
         'http_ranges': [], 'sources': []}
OUT = None


def remaining():
    value = 120 - (time.monotonic() - START)
    if value <= 0:
        raise TimeoutError('Whole recovery120-second bound expired.')
    return min(value, 20)


def directories(path):
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Fixed physical directory required.')
    rows = []
    for part in (path, *path.parents):
        value = part.lstat()
        if part.is_symlink() or not stat.S_ISDIR(value.st_mode):
            raise ValueError('Symlink/non-directory ancestor rejected.')
        rows.append((str(part), value.st_dev, value.st_ino, value.st_mode))
    return tuple(rows)


def prove(path, count, sha):
    parents = directories(path.parent)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or path.is_symlink():
        raise ValueError('Regular single-link original required.')
    h = hashlib.sha256(); actual = 0
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(65536), b''):
            remaining(); actual += len(block); h.update(block)
    after = path.lstat()
    fields = ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
    if tuple(getattr(before,k) for k in fields) != tuple(getattr(after,k) for k in fields) or parents != directories(path.parent) or (actual, h.hexdigest()) != (count, sha):
        raise ValueError('Original physical/full-byte proof failed.')
    return {'path': str(path), 'bytes': actual, 'sha256': h.hexdigest(),
            'physical': [before.st_dev, before.st_ino, before.st_mode, before.st_nlink,
                         before.st_size, before.st_mtime_ns, before.st_ctime_ns], 'ancestors': parents}


def save(path, data):
    parents = directories(path.parent)
    with path.open('xb') as handle:
        handle.write(data); handle.flush(); os.fsync(handle.fileno())
    if parents != directories(path.parent):
        raise ValueError('Original directory authority changed.')
    return prove(path, len(data), hashlib.sha256(data).hexdigest())


class PageParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(); self.in_ld = False; self.ld = []; self.records = []
    def handle_starttag(self, tag, attrs):
        value = dict(attrs)
        if tag == 'script' and value.get('type') == 'application/ld+json':
            self.in_ld = True
        if 'data-record' in value:
            self.records.append(json.loads(value['data-record']))
    def handle_endtag(self, tag):
        if tag == 'script': self.in_ld = False
    def handle_data(self, data):
        if self.in_ld: self.ld.append(data)


def rights():
    with urllib.request.urlopen(PAGE, timeout=remaining()) as response:
        if response.status != 200 or response.url != PAGE:
            raise ValueError('Official publisher HTML edition required.')
        raw = response.read(4000001)
    if len(raw) > 4000000:
        raise ValueError('Publisher HTML bound exceeded.')
    parser = PageParser(); parser.feed(raw.decode('utf-8'))
    rows = [json.loads(value) for value in parser.ld if value.strip()]
    expected = [r for r in rows if r.get('name') == 'GuitarSet' and r.get('version') == '1.1.0'
                and r.get('license') == 'https://creativecommons.org/licenses/by/4.0/legalcode'
                and r.get('url') == PAGE]
    if len(expected) != 1:
        raise ValueError('Exact primary CC-BY4.0 edition not established.')
    records = [r for r in parser.records if r.get('metadata', {}).get('title') == 'GuitarSet']
    if not records:
        raise ValueError('Publisher file catalog unavailable.')
    for record in records:
        entry = record['files']['entries']['audio_mono-mic.zip']
        if (entry['size'], entry['checksum']) != (TOTAL, 'md5:275966d6610ac34999b58426beb119c3'):
            raise ValueError('Publisher archive edition differs.')
    return raw, {'page': PAGE, 'html_bytes': len(raw), 'html_sha256': hashlib.sha256(raw).hexdigest(),
                 'edition': 'GuitarSet1.1.0', 'license': expected[0]['license'],
                 'publisher_archive_bytes': TOTAL, 'publisher_md5': '275966d6610ac34999b58426beb119c3',
                 'attribution': 'Xi, Bittner, Pauwels, Ye, Bello. GuitarSet. ISMIR2018. DOI10.5281/zenodo.3371780.'}


def fetch(start, end, expected_sha):
    global NETWORK_BYTES
    count = end - start + 1
    if count > 4194304 or NETWORK_BYTES + count > 8519680:
        raise ValueError('Fixed two-range transfer budget exceeded.')
    path = OUT / f'range-{start}-{end}.part'
    row = {'start': start, 'end': end, 'expected_bytes': count, 'path': str(path)}
    TRACE['http_ranges'].append(row)
    request = urllib.request.Request(URL, headers={'Range': f'bytes={start}-{end}', 'Accept-Encoding': 'identity'})
    data = bytearray(); h = hashlib.sha256()
    with urllib.request.urlopen(request, timeout=remaining()) as response:
        row.update(status=response.status, content_range=response.headers.get('Content-Range'), final_url=response.url)
        if (response.status != 206 or response.headers.get('Content-Range') != f'bytes {start}-{end}/{TOTAL}'
                or response.url != URL or response.headers.get('Content-Encoding') not in (None, 'identity')):
            raise ValueError('Exact HTTP206 publisher range required; no whole archive fallback.')
        with path.open('xb') as handle:
            while True:
                remaining(); block = response.read(min(65536, count - len(data) + 1))
                if not block: break
                NETWORK_BYTES += len(block); data.extend(block); h.update(block); handle.write(block)
                if len(data) > count: raise ValueError('HTTP range exceeded requested bytes.')
            handle.flush(); os.fsync(handle.fileno())
    row.update(bytes=len(data), sha256=h.hexdigest())
    if len(data) != count or h.hexdigest() != expected_sha:
        raise ValueError('Original recorded range bytes/SHA differ.')
    row['physical_proof'] = prove(path, count, expected_sha)
    return bytes(data)


class Tail(io.BytesIO):
    def __init__(self, value):
        super().__init__(value); self.base = TOTAL - len(value)
    def seek(self, offset, whence=0):
        if whence == 2: offset += TOTAL
        elif whence == 1: offset += self.tell()
        if offset < self.base: raise ValueError('Metadata read outside pinned central-directory tail.')
        return super().seek(offset-self.base, 0) + self.base
    def tell(self): return super().tell() + self.base


def main():
    global OUT
    if not ROOT.is_dir(): raise ValueError('Cloud repository root required.')
    base = ROOT / 'benchmarks/guitarset-pilot'
    base_identity = directories(base)
    directories(ROOT / '.runtime')
    audio = base / 'audio'
    if audio.exists() or audio.is_symlink(): directories(audio)
    retained = [prove(base/'manifest.json', 12112, '7030b9813ae825cf81d406c024093f7da92d67093e77a289a1751d937f25d089'),
                prove(base/'annotations/00_BN1-129-Eb_solo.jams', 950809, '2258ef6f5dc58437f2807dfc0c05416ad8498cd345f95d6563b13d19283e6d54'),
                prove(base/'annotations/01_BN1-129-Eb_solo.jams', 509838, 'ecdd877eaf6208cfefa47b74c1a6a5211146e12dfa0f5132345a4c456cd67fc8')]
    manifest = json.loads((base/'manifest.json').read_bytes())
    assert manifest['license'] == 'CC-BY-4.0' and manifest['dataset'] == 'GuitarSet1.1.0'
    archive = manifest['archives'][1]
    assert (archive['url'], archive['expected_full_bytes'], archive['central_directory_sha256']) == (URL, TOTAL, TAIL_SHA)
    for member in MEMBERS:
        name, offset, compressed, crc, sha, range_sha = member
        matching = [r for r in archive['ranges'] if r['start'] == offset]
        assert len(matching) == 1 and (matching[0]['end'], matching[0]['bytes'], matching[0]['sha256']) == (offset+4194303, 4194304, range_sha)
        item = next(i for i in manifest['items'] if i['audio_zip_member'] == name)
        assert (item['audio_sha256'], item['audio_zip_crc32']) == (sha, f'{crc:08x}')
    raw, license_proof = rights()  # Required official rights/edition proof BEFORE every write.
    if shutil.disk_usage(ROOT).free < 64*1024*1024: raise ValueError('Recovery disk headroom below64MiB.')
    if directories(base) != base_identity: raise ValueError('Original corpus parent changed.')
    if not audio.exists(): audio.mkdir(exist_ok=False)
    directories(audio)
    OUT = ROOT / '.runtime' / ('b03-fixed-corpus-recovery-' + uuid.uuid4().hex)
    OUT.mkdir(); TRACE['directory'] = str(OUT); TRACE['rights'] = license_proof
    save(OUT/'publisher-record.html', raw)
    tail = fetch(TOTAL-131072, TOTAL-1, TAIL_SHA)
    with zipfile.ZipFile(Tail(tail)) as directory:
        for name, offset, compressed, crc, sha, range_sha in MEMBERS:
            remaining(); target = base/'audio'/name
            if target.exists() or target.is_symlink():
                TRACE['sources'].append(prove(target, SIZE, sha)); continue
            info = directory.getinfo(name)
            if (info.filename, info.header_offset, info.compress_size, info.file_size, info.CRC, info.compress_type, info.flag_bits) != (name, offset, compressed, SIZE, crc, 8, 0):
                raise ValueError('Exact recorded ZIP member metadata differs.')
            data = fetch(offset, offset+4194303, range_sha)
            header = struct.unpack('<4s5H3I2H', data[:30])
            signature, version, flags, method, clock, date, local_crc, local_size, local_plain, name_len, extra_len = header
            begin = 30 + name_len + extra_len
            if (signature, flags, method, local_crc, local_size, local_plain, data[30:30+name_len].decode('utf-8')) != (b'PK\x03\x04', 0, 8, crc, compressed, SIZE, name):
                raise ValueError('Exact ZIP local header differs.')
            payload = data[begin:begin+compressed]
            if len(payload) != compressed: raise ValueError('Truncated selected compressed member.')
            decoder = zlib.decompressobj(-15)
            plain = decoder.decompress(payload, SIZE+1)
            if (len(plain) != SIZE or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
                    or zlib.crc32(plain) != crc or hashlib.sha256(plain).hexdigest() != sha):
                raise ValueError('Exact member CRC/fullSHA/decompression bound failed.')
            remaining(); proof = save(target, plain)
            TRACE['sources'].append(proof)
    for original in retained:
        if prove(Path(original['path']), original['bytes'], original['sha256']) != original:
            raise ValueError('Original annotation/manifest authority changed.')
    for original in TRACE['sources']:
        if prove(Path(original['path']), SIZE, original['sha256']) != original:
            raise ValueError('Recovered original source changed.')
    TRACE['retained_originals'] = retained
    TRACE['status'] = 'exact_two_original_members_recovered'


if __name__ == '__main__':
    code = 0
    try: main()
    except Exception as error:
        code = 1; TRACE['status'] = 'failed_partial_preserved'; TRACE['error'] = {'type': type(error).__name__, 'message': str(error)}
    TRACE.update(elapsed_seconds=time.monotonic()-START, network_range_bytes=NETWORK_BYTES)
    if OUT is not None:
        with (OUT/'acquisition-trace.json').open('x', encoding='utf-8') as handle:
            json.dump(TRACE, handle, indent=2, allow_nan=False); handle.write('\n')
    print(json.dumps(TRACE, allow_nan=False, sort_keys=True))
    raise SystemExit(code)
