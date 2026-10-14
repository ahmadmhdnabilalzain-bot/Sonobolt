"""Fixed cloud originals: byte identity and RIFF headers only; no sample decoding."""
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import time

ROOT = Path('/workspaces/djai-engine')
BASE = ROOT/'development/natural-voice-constructed-reference-candidate'
TEMPLATE = BASE/'SOURCE-ADMISSION-TEMPLATE.json'
TEMPLATE_PIN = (1815, '1e5baa1871fbf4a9551bebb49ef7f72597b1e03ca8c78d212df7610bddd191cb')
PROTOCOL = BASE/'PROTOCOL.json'
PROTOCOL_PIN = (4374, '1f3f4d12af32ec9e918da2d4eed9d575a63192ff41f0703b780c98cf09a38cf7')
OUTPUT = ROOT/'.runtime/cloud-reports/natural-voice-constructed-source-admission.json'
NATIVE_CLOCK = time.monotonic
STARTED = NATIVE_CLOCK()
ORIGINALS = {}


def tick():
    if not 0 <= NATIVE_CLOCK()-STARTED < 30:
        raise ValueError('Fixed metadata admission exceeded its 30-second bound.')


def encoded(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode('utf-8')+b'\n'


def stamp(item):
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns)


def parents(path):
    rows = []
    for parent in path.parents:
        value = parent.lstat()
        if (not stat.S_ISDIR(value.st_mode) or parent.is_symlink()
                or parent.resolve() != parent or getattr(value, 'st_file_attributes', 0) & 1024):
            raise ValueError('Indirect or replaced original ancestor.')
        rows.append((str(parent), value.st_dev, value.st_ino, value.st_mode))
    return rows


def physical(path):
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Original path spelling must be absolute and physical.')
    value = path.lstat()
    if (not stat.S_ISREG(value.st_mode) or value.st_nlink != 1 or path.is_symlink()
            or getattr(value, 'st_file_attributes', 0) & 1024):
        raise ValueError('Original leaf must be a regular single-link physical file.')
    return {'leaf': stamp(value), 'ancestors': parents(path)}


def capture(path, expected=None, *, retain=True):
    tick()
    path = Path(path)
    original = physical(path)
    size = original['leaf'][4]
    if not 0 < size <= 4*1024**2:
        raise ValueError('Fixed admission input exceeds its 4 MiB bound.')
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != original['leaf']:
            raise ValueError('Opened file differs from original leaf.')
        count = 0
        while block := stream.read(1024*1024):
            tick(); count += len(block)
            if count > size:
                raise ValueError('Original file grew during its read.')
            digest.update(block)
        if stamp(os.fstat(stream.fileno())) != original['leaf']:
            raise ValueError('Original open file changed during full-byte read.')
    ref = {'path': str(path), 'bytes': count, 'sha256': digest.hexdigest()}
    if count != size or physical(path) != original:
        raise ValueError('Original physical/full-byte identity changed.')
    if expected is not None and (count, ref['sha256']) != tuple(expected):
        raise ValueError('Original full byte identity differs from reviewed reference.')
    if retain:
        prior = ORIGINALS.setdefault(str(path), (ref, original))
        if prior != (ref, original):
            raise ValueError('An original retained authority was rebased.')
    return ref, original


def original_json(path, pin):
    ref, original = capture(path, pin)
    if ref['bytes'] > 64*1024:
        raise ValueError('Fixed metadata exceeds its small JSON budget.')
    with Path(path).open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != original['leaf']:
            raise ValueError('Opened JSON identity changed.')
        raw = stream.read(ref['bytes']+1)
    if len(raw) != ref['bytes'] or hashlib.sha256(raw).hexdigest() != ref['sha256'] or physical(Path(path)) != original:
        raise ValueError('Original metadata changed during parsing.')
    value = json.loads(raw, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    encoded(value)
    return value


def riff_header(ref):
    path = Path(ref['path']); original = ORIGINALS[str(path)][1]
    size = ref['bytes']; chunks = []; fmt = None; data = None
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != original['leaf']:
            raise ValueError('Original RIFF descriptor identity changed.')
        header = stream.read(12)
        if len(header) != 12 or header[:4] != b'RIFF' or header[8:] != b'WAVE' or struct.unpack('<I', header[4:8])[0]+8 != size:
            raise ValueError('Original must be a complete bounded RIFF/WAVE file.')
        position = 12
        while position < size:
            tick()
            if len(chunks) >= 128 or size-position < 8:
                raise ValueError('Invalid RIFF chunk count or extent.')
            stream.seek(position)
            kind, length = struct.unpack('<4sI', stream.read(8))
            first = position+8; last = first+length
            next_position = last+(length & 1)
            if last > size or next_position > size:
                raise ValueError('RIFF chunk extends past the original physical file.')
            chunks.append({'kind_hex': kind.hex(), 'offset': first, 'bytes': length})
            if kind == b'fmt ':
                if fmt is not None or not 16 <= length <= 64:
                    raise ValueError('Invalid or duplicate original format chunk.')
                fmt = stream.read(length)
            elif kind == b'data':
                if data is not None or length == 0:
                    raise ValueError('Invalid or duplicate original data chunk.')
                data = {'offset': first, 'bytes': length}
            # Audio bytes are skipped, never interpreted or decoded.
            position = next_position
        if stamp(os.fstat(stream.fileno())) != original['leaf']:
            raise ValueError('Original RIFF file changed during bounded header reads.')
    if physical(path) != original or fmt is None or data is None:
        raise ValueError('Missing format/data or changed original RIFF.')
    code, channels, rate, byte_rate, align, bits = struct.unpack('<HHIIHH', fmt[:16])
    if code == 65534:
        if len(fmt) < 40 or struct.unpack('<H', fmt[16:18])[0] < 22 or fmt[28:40] != bytes.fromhex('00001000800000aa00389b71'):
            raise ValueError('Unsupported extensible WAVE format.')
        code = struct.unpack('<I', fmt[24:28])[0]
    if (code not in (1, 3) or channels != 1 or rate != 44100
            or bits not in ((8, 16, 24, 32) if code == 1 else (32, 64))
            or align != channels*(bits//8) or byte_rate != rate*align
            or data['bytes'] % align):
        raise ValueError('Native source format contradicts the fixed mono 44.1 kHz recipe.')
    frames = data['bytes']//align
    if not 352800 <= frames <= 1200*44100:
        raise ValueError('Original native frame capacity does not cover the fixed excerpt.')
    return {'format': 'WAVE', 'format_code': code, 'channels': channels,
            'sample_rate_hz': rate, 'frames': frames, 'bits_per_sample': bits,
            'block_align': align, 'data': data, 'chunks': chunks,
            'sample_decoding_performed': False}


def verify_originals():
    for path, (ref, expected_physical) in tuple(ORIGINALS.items()):
        got, observed = capture(path, (ref['bytes'], ref['sha256']), retain=False)
        if got != ref or observed != expected_physical:
            raise ValueError('Original retained input differs on complete second pass.')


def main():
    if os.name != 'posix' or ROOT.resolve() != ROOT:
        raise ValueError('This fixed metadata operation requires the admitted cloud workspace.')
    helper_ref, _ = capture(Path(__file__).absolute())
    template = original_json(TEMPLATE, TEMPLATE_PIN)
    protocol = original_json(PROTOCOL, PROTOCOL_PIN)
    sources = template['sources']; metadata = template['metadata_references']
    if len(sources) != 2 or len(metadata) != 4 or sources != [{k: row[k] for k in ('path', 'bytes', 'sha256')} for row in protocol['source_rows']]:
        raise ValueError('Fixed source or metadata association differs from frozen recipe.')
    for ref in sources+metadata:
        capture(ref['path'], (ref['bytes'], ref['sha256']))
    vocal = original_json(metadata[0]['path'], (metadata[0]['bytes'], metadata[0]['sha256']))
    publisher = original_json(metadata[1]['path'], (metadata[1]['bytes'], metadata[1]['sha256']))
    guitar = original_json(metadata[3]['path'], (metadata[3]['bytes'], metadata[3]['sha256']))
    first = next(row for row in vocal['items'] if row['id'] == 'female1-long_tones')
    second = next(row for row in guitar['items'] if row['id'] == '00_BN1-129-Eb_solo')
    if (first['audio_sha256'] != sources[0]['sha256'] or first['bytes'] != sources[0]['bytes']
            or first['zip_member'] != protocol['source_rows'][0]['original_member']
            or second['audio_sha256'] != sources[1]['sha256']
            or second['audio_zip_member'] != protocol['source_rows'][1]['original_member']
            or publisher['id'] != 1193957 or publisher['metadata']['version'] != '1.0'
            or publisher['metadata']['license']['id'] != 'cc-by-4.0'
            or guitar['dataset'] != 'GuitarSet1.1.0' or guitar['license'] != 'CC-BY-4.0'):
        raise ValueError('Original dataset role, edition, member or license evidence differs.')
    headers = [riff_header(ref) for ref in sources]
    if (headers[0]['frames'], headers[0]['sample_rate_hz'], headers[0]['channels']) != (first['frames'], first['sample_rate'], first['channels']):
        raise ValueError('VocalSet native clock differs from retained original metadata.')
    output_ancestors = parents(OUTPUT)
    if OUTPUT.exists() or OUTPUT.is_symlink():
        raise ValueError('Source receipt destination must be newly owned and absent.')
    verify_originals()
    receipt = {'schema': 'constructed-natural-original-source-admission-v1',
        'status': 'original_sources_byte_admitted', 'sources': sources,
        'metadata_references': metadata, 'native_headers': headers,
        'helper_reference': helper_ref,
        'retained_originals': [{'reference': ref, 'physical': identity} for ref, identity in ORIGINALS.values()],
        'physical_fields': ['dev', 'ino', 'mode', 'nlink', 'size', 'mtime_ns', 'ctime_ns'],
        'historical_transfer_note': 'The initial local preflight compared full stat including atime and failed after reading. Root later verified exact local/cloud bytes and unchanged dev/ino/mode/nlink/size/mtime/ctime; only atime differed. No overwrite, retry or decoding is represented as that earlier check passing.',
        'qualification': {'samples_decoded': False, 'activity_or_bleed': False,
            'model_inference': False, 'vocal_absence': False, 'musical_quality': False,
            'intro_eligibility': False},
        'completion_rule': 'Root must associate this receipt with successful process exit and terminal stdout digest; mere file presence is not completion.'}
    payload = encoded(receipt)
    if len(payload) > 128*1024 or parents(OUTPUT) != output_ancestors:
        raise ValueError('Receipt bound or original output ancestry changed.')
    with OUTPUT.open('xb') as stream:
        written = stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        owned = stamp(os.fstat(stream.fileno()))
    if written != len(payload):
        raise ValueError('Incomplete exclusive source admission receipt.')
    ref, observed = capture(OUTPUT, (len(payload), hashlib.sha256(payload).hexdigest()), retain=False)
    if observed['leaf'] != owned or parents(OUTPUT) != output_ancestors:
        raise ValueError('Published source receipt or ancestry changed.')
    verify_originals()
    final_ref, final_physical = capture(OUTPUT, (ref['bytes'], ref['sha256']), retain=False)
    if final_ref != ref or final_physical != observed:
        raise ValueError('Source receipt changed during final proof.')
    tick()
    print(json.dumps({'source_admission_complete': True, 'receipt': ref,
        'original_source_count': 2, 'metadata_count': 4,
        'two_complete_original_byte_passes': True, 'sample_decoding_performed': False,
        'elapsed_seconds': NATIVE_CLOCK()-STARTED}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
