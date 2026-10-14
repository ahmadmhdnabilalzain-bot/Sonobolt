"""One authorized CC BY upload; cloud stdlib acquisition only, no DSP/imports."""
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import struct
import time
import urllib.request
import zipfile
import zlib

ROOT = Path('/workspaces/djai-engine')
DEST = ROOT / 'benchmarks/ccmixter-vocal-pilot'
FILES = 'https://ccmixter.org/api/query?ids=33338&f=json&dataview=files'
INFO = 'https://ccmixter.org/api/query?ids=33338&f=json&dataview=info'
URL = 'https://ccmixter.org/content/mindmapthat/mindmapthat_-_Vox_Vs._Uke.zip'
SIZE = 36292485
SHA1 = '1cab2d099f9fd4ea099cd05b592df1466a5eaf0d'
SHA1_BASE32 = 'DSVS2CM7T7KOUCM42BNVSLPRIZVF5LYN'
SELECTED = ('melody1.wav', 'melody2.wav', 'uke.wav')
AUDIO_NAMES = SELECTED + ('voxBASS.wav', 'voxDRUMS.wav', 'voxSHAKER.wav', 'whistle.wav')
MAX_MEMBER = 64 * 1024**2
MAX_TOTAL = 192 * 1024**2
_CLOCK = time.monotonic
START = _CLOCK()
TRACE = {'schema': 'ccmixter33338-acquisition-v1', 'status': 'started',
         'scope': 'Exact archive and three original WAVs only; no audio decoding, DSP, inference or quality qualification.',
         'members': [], 'source_admission': [], 'audio_model_execution': False}
OWNED = None


def remaining():
    value = 118 - (_CLOCK() - START)  # Two seconds remain for a failure receipt.
    if value <= 0:
        raise TimeoutError('Original whole acquisition120-second allowance expired.')
    return value


def expired(signum, frame):
    raise TimeoutError('Original whole acquisition120-second timer expired.')


def directories(path):
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Original physical absolute directory required.')
    out = []
    for p in (path, *path.parents):
        s = p.lstat()
        if p.is_symlink() or not stat.S_ISDIR(s.st_mode):
            raise ValueError('Directory aliases are not admitted.')
        out.append((str(p), s.st_dev, s.st_ino, s.st_mode))
    return tuple(out)


def stamp(p):
    s = p.lstat()
    if p.is_symlink() or not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError('Single-link physical regular file required.')
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def proof(p):
    remaining()
    parents, before = directories(p.parent), stamp(p)
    digest = hashlib.sha256()
    with p.open('rb') as f:
        if tuple(getattr(os.fstat(f.fileno()), k) for k in
                 ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')) != before:
            raise ValueError('Opened original file differs.')
        for b in iter(lambda: f.read(65536), b''):
            remaining(); digest.update(b)
    if before != stamp(p) or parents != directories(p.parent):
        raise ValueError('Original file/directory changed during full-byte proof.')
    return {'path': str(p), 'bytes': before[4], 'sha256': digest.hexdigest(),
            'physical': before, 'ancestors': parents}


def metadata(url):
    request = urllib.request.Request(url, headers={'Accept-Encoding': 'identity'})
    with urllib.request.urlopen(request, timeout=min(20, remaining())) as response:
        if response.status != 200 or response.url != url or response.headers.get('Content-Encoding') not in (None, 'identity'):
            raise ValueError('Exact official unencoded HTTPS metadata response required.')
        raw = response.read(262145)
    if len(raw) > 262144:
        raise ValueError('Metadata bound exceeded.')
    remaining()
    return json.loads(raw), {'url': url, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def rights():
    rows, files_ref = metadata(FILES)
    details, info_ref = metadata(INFO)
    if len(rows) != 1 or len(details) != 1:
        raise ValueError('Exactly one publisher upload required.')
    row, detail = rows[0], details[0]
    if (row.get('upload_id'), row.get('user_name'), row.get('upload_name')) != (33338, 'mindmapthat', 'Vox Vs. Uke'):
        raise ValueError('Publisher upload identity changed.')
    if (detail.get('upload_id'), detail.get('user_real_name'), detail.get('license_name'), detail.get('license_url')) != (
            33338, 'Kara Square', 'Attribution (3.0)', 'http://creativecommons.org/licenses/by/3.0/'):
        raise ValueError('Original artist/upload CC BY3 rights relation differs.')
    files = [f for f in row['files'] if f['file_id'] == 43367]
    if len(files) != 1:
        raise ValueError('Exact publisher file43367 required.')
    f = files[0]
    if (f['file_upload'], f['file_name'], f['download_url'], f['file_rawsize'], f['file_extra']['sha1'], f['file_is_remote']) != (
            33338, 'mindmapthat_-_Vox_Vs._Uke.zip', URL, SIZE, SHA1_BASE32, 0):
        raise ValueError('Original ZIP edition changed.')
    catalog = f['file_format_info']['zipdir']['files']
    if any(sum(line.startswith('/Stems/' + name + ' ') for line in catalog) != 1 for name in AUDIO_NAMES):
        raise ValueError('Original publisher seven-WAV catalog changed.')
    return {'upload_id': 33338, 'file_id': 43367, 'title': 'Vox Vs. Uke', 'artist': 'Kara Square',
            'page': 'https://ccmixter.org/files/mindmapthat/33338',
            'license': 'CC-BY-3.0', 'license_url': 'https://creativecommons.org/licenses/by/3.0/',
            'archive_url': URL, 'archive_bytes': SIZE, 'publisher_sha1_base32': SHA1_BASE32,
            'metadata_responses': [files_ref, info_ref]}


def write_archive():
    path = DEST / 'original.zip'
    before = directories(DEST)
    request = urllib.request.Request(URL, headers={'Accept-Encoding': 'identity'})
    sha1, sha256, count = hashlib.sha1(), hashlib.sha256(), 0
    with urllib.request.urlopen(request, timeout=min(20, remaining())) as response:
        if response.status != 200 or response.url != URL or response.headers.get('Content-Encoding') not in (None, 'identity'):
            raise ValueError('Exact original HTTPS archive response required.')
        size = response.headers.get('Content-Length')
        if size is not None and size != str(SIZE):
            raise ValueError('Declared archive size differs.')
        with path.open('xb') as output:
            while True:
                remaining()
                data = response.read(min(65536, SIZE-count+1))
                if not data:
                    break
                count += len(data)
                if count > SIZE:
                    raise ValueError('Archive exceeds exact authorized size.')
                sha1.update(data); sha256.update(data); output.write(data)
            output.flush(); os.fsync(output.fileno())
    if count != SIZE or sha1.hexdigest() != SHA1 or directories(DEST) != before:
        raise ValueError('Publisher archive bytes/SHA1 or original parent differ.')
    original = proof(path)
    if original['bytes'] != count or original['sha256'] != sha256.hexdigest():
        raise ValueError('Original archive write differs from streamed bytes.')
    original['publisher_sha1_verified'] = sha1.hexdigest()
    return original


def logical_name(name):
    # The publisher catalog prefixes names with '/'; never extract using it.
    if '\\' in name or '\x00' in name or name.startswith('//'):
        raise ValueError('Unsafe archive member spelling.')
    value = name[1:] if name.startswith('/') else name
    if value == 'Stems/':
        return value
    parts = value.split('/')
    allowed = set(AUDIO_NAMES) | {'.DS_Store'} | {'._1' + n for n in AUDIO_NAMES}
    if len(parts) != 2 or parts[0] != 'Stems' or parts[1] not in allowed:
        raise ValueError('Unexpected archive member; explicit publisher catalog only.')
    return value


def header_geometry(path):
    size = path.stat().st_size
    fmt, data = None, None
    with path.open('rb') as f:
        h = f.read(12)
        if len(h) != 12 or h[:4] != b'RIFF' or h[8:] != b'WAVE' or struct.unpack('<I', h[4:8])[0]+8 != size:
            raise ValueError('Bounded ordinary RIFF/WAVE header required.')
        offset = 12
        while offset < size:
            remaining(); f.seek(offset); h = f.read(8)
            if len(h) != 8:
                raise ValueError('Truncated WAV chunk header.')
            kind, count = struct.unpack('<4sI', h)
            end = offset+8+count
            if end+(count % 2) > size:
                raise ValueError('WAV chunk extends beyond original file.')
            if kind == b'fmt ':
                if fmt is not None or count < 16 or count > 128:
                    raise ValueError('Ambiguous/unsupported WAV format chunk.')
                buf = f.read(count)
                code, channels, rate, byte_rate, align, bits = struct.unpack('<HHIIHH', buf[:16])
                if code == 65534:
                    if count < 40 or buf[26:40] != bytes.fromhex('000000001000800000aa00389b71'):
                        raise ValueError('Unsupported extensible WAV subtype.')
                    code = struct.unpack('<H', buf[24:26])[0]
                if code not in (1, 3) or channels not in (1, 2) or rate <= 0 or bits not in (8, 16, 24, 32, 64):
                    raise ValueError('Unsupported selected original WAV geometry.')
                if (code == 3 and bits not in (32, 64)) or align != channels*(bits//8) or byte_rate != rate*align:
                    raise ValueError('Inconsistent WAV frame layout.')
                fmt = {'format_code': code, 'channels': channels, 'sample_rate_hz': rate,
                       'bits_per_sample': bits, 'block_align': align}
            elif kind == b'data':
                if data is not None:
                    raise ValueError('Multiple WAV data extents not admitted.')
                data = {'offset': offset+8, 'bytes': count}
            offset = end+(count % 2)
    if fmt is None or data is None or data['bytes'] % fmt['block_align']:
        raise ValueError('Missing/non-integral original sample extent.')
    return {**fmt, 'frames': data['bytes']//fmt['block_align'], 'data_extent': data,
            'scope': 'RIFF headers/counts only; samples not decoded or classified'}


def extract(archive):
    retained = []
    with zipfile.ZipFile(archive) as z, archive.open('rb') as original:
        infos = z.infolist()
        if not 1 <= len(infos) <= 32:
            raise ValueError('Archive member count exceeds fixed catalog bound.')
        seen, extents, total = set(), [], 0
        for info in infos:
            remaining(); name = logical_name(info.filename)
            if name in seen:
                raise ValueError('Duplicate logical member.')
            seen.add(name)
            mode = info.external_attr >> 16
            kind = stat.S_IFMT(mode)
            allowed_kinds = (0, stat.S_IFDIR) if info.is_dir() else (0, stat.S_IFREG)
            if kind not in allowed_kinds or bool(info.is_dir()) != (name == 'Stems/'):
                raise ValueError('Archive links or unsupported file type rejected.')
            if info.flag_bits & ~0x808 or info.compress_type not in (0, 8) or info.file_size > MAX_MEMBER:
                raise ValueError('Encrypted/unsupported/beyond-limit ZIP member.')
            total += info.file_size
            if total > MAX_TOTAL or info.header_offset < 0:
                raise ValueError('Archive uncompressed total/offset invalid.')
            original.seek(info.header_offset); header = original.read(30)
            if len(header) != 30:
                raise ValueError('Truncated local ZIP header.')
            sig, ver, flags, method, tm, day, crc, comp, plain, nl, el = struct.unpack('<4s5H3I2H', header)
            rawname = original.read(nl)
            encoding = 'utf-8' if flags & 0x800 else 'cp437'
            if (sig, flags, method, rawname.decode(encoding)) != (b'PK\x03\x04', info.flag_bits, info.compress_type, info.filename):
                raise ValueError('Local and central ZIP identities differ.')
            begin = info.header_offset+30+nl+el
            end = begin+info.compress_size
            if flags & 8:
                original.seek(end); desc = original.read(16)
                if desc[:4] == b'PK\x07\x08':
                    vals = struct.unpack('<III', desc[4:16]); end += 16
                else:
                    vals = struct.unpack('<III', desc[:12]); end += 12
                if vals != (info.CRC, info.compress_size, info.file_size):
                    raise ValueError('ZIP descriptor differs from central directory.')
            elif (crc, comp, plain) != (info.CRC, info.compress_size, info.file_size):
                raise ValueError('Local ZIP extents/CRC differ.')
            if not info.header_offset < begin <= end <= z.start_dir:
                raise ValueError('ZIP data extent overlaps central directory/outside archive.')
            extents.append((info.header_offset, end))
        ordered = sorted(extents)
        if any(a[1] > b[0] for a, b in zip(ordered, ordered[1:])):
            raise ValueError('Overlapping ZIP local extents.')
        if any('Stems/'+name not in seen for name in AUDIO_NAMES):
            raise ValueError('Original seven WAV members missing.')
        for info in infos:
            if info.is_dir():
                continue
            remaining(); name = logical_name(info.filename).split('/')[1]
            target = DEST/name if name in SELECTED else None
            output = target.open('xb') if target else None
            count, crc, digest = 0, 0, hashlib.sha256()
            try:
                with z.open(info) as member:
                    while True:
                        remaining(); b = member.read(65536)
                        if not b:
                            break
                        count += len(b)
                        if count > info.file_size or count > MAX_MEMBER:
                            raise ValueError('Inflated member exceeds admitted extent.')
                        crc = zlib.crc32(b, crc); digest.update(b)
                        if output: output.write(b)
                if output: output.flush(); os.fsync(output.fileno())
            finally:
                if output: output.close()
            if count != info.file_size or crc != info.CRC:
                raise ValueError('Original member CRC/count mismatch.')
            TRACE['members'].append({'zip_member': info.filename, 'bytes': count,
                'crc32': f'{crc:08x}', 'sha256': digest.hexdigest(), 'extracted': target is not None})
            if target:
                p = proof(target)
                if p['bytes'] != count or p['sha256'] != digest.hexdigest():
                    raise ValueError('Extracted original bytes differ.')
                retained.append(p)
                TRACE['source_admission'].append({'reference': p, 'zip_member': info.filename,
                    'header': header_geometry(target), 'semantic_role':
                    'artist_declared_ukulele_reference' if name == 'uke.wav' else 'artist_declared_melody_reference',
                    'activity_bleed_alignment_qualified': False})
    if len(retained) != 3:
        raise ValueError('Exactly three selected originals must be retained.')
    return retained


def main():
    global OWNED
    if os.name != 'posix' or not ROOT.is_dir():
        raise ValueError('Authorized cloud repository required.')
    base = directories(DEST.parent)
    if DEST.exists() or DEST.is_symlink():
        raise ValueError('Fresh exclusive pilot directory required; no overwrite/replay.')
    TRACE['rights_before'] = rights()
    if os.statvfs(DEST.parent).f_bavail * os.statvfs(DEST.parent).f_frsize < 512*1024**2:
        raise ValueError('Disk headroom below512MiB.')
    if directories(DEST.parent) != base:
        raise ValueError('Original benchmark parent changed.')
    DEST.mkdir(exist_ok=False); OWNED = directories(DEST)
    TRACE['archive'] = write_archive()
    originals = extract(DEST/'original.zip')
    TRACE['rights_after'] = rights()
    for key in ('upload_id','file_id','title','artist','page','license','license_url','archive_url','archive_bytes','publisher_sha1_base32'):
        if TRACE['rights_before'][key] != TRACE['rights_after'][key]:
            raise ValueError('Original rights/edition changed during acquisition.')
    for p in [TRACE['archive'], *originals]:
        fresh = proof(Path(p['path']))
        if any(fresh[k] != p[k] for k in fresh):
            raise ValueError('Original archive/member authority changed.')
    if directories(DEST) != OWNED or sorted(p.name for p in DEST.iterdir()) != sorted(['original.zip', *SELECTED]):
        raise ValueError('Original owned destination/membership changed.')
    remaining()
    TRACE['status'] = 'complete_original_archive_and_three_wavs'
    TRACE['quality_qualification'] = False


if __name__ == '__main__':
    code = 0
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 118-(_CLOCK()-START)))
    try:
        main()
    except Exception as error:
        code = 1; TRACE['status'] = 'failed_partial_preserved'
        TRACE['error'] = {'type': type(error).__name__, 'message': str(error)}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    TRACE['elapsed_seconds'] = _CLOCK()-START
    data = (json.dumps(TRACE, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    if OWNED is not None and directories(DEST) == OWNED:
        with (DEST/'acquisition-trace.json').open('xb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
    print(json.dumps(TRACE, sort_keys=True, allow_nan=False))
    raise SystemExit(code)
