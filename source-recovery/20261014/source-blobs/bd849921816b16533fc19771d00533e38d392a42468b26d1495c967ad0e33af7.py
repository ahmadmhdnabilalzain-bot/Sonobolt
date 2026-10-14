"""Root-only bounded extraction of eight fixed WAV members; no CSV/MIDI read.

This stdlib helper is inactive until source review and root dispatch. Original
archive stays cloud-only. Extraction hashes sample bytes but never decodes them.
"""
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import time
import zipfile

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT / 'development/artbeat-eight-assessment-candidate'
DEST = ROOT / '.runtime/artbeat-eight-sources'
PROTOCOL_PIN = (17119, '6c64e6f029861e3eba6d9519b0963534d42a1802a3df8e6b44e0057053bf46aa')


def parents(path):
    result = []
    for p in (path, *path.parents):
        s = p.lstat()
        if p.is_symlink() or p.resolve() != p or not stat.S_ISDIR(s.st_mode):
            raise ValueError('Original physical directory required')
        result.append((str(p), s.st_dev, s.st_ino, s.st_mode))
    return tuple(result)


def identity(path):
    s = path.lstat()
    if path.is_symlink() or path.resolve() != path or not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError('Original single-link regular leaf required')
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def file_row(path, expected=None):
    before, ancestry = identity(path), parents(path.parent)
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino, opened.st_mode) != before[:3]:
            raise ValueError('Opened file differs from original leaf')
        for chunk in iter(lambda: stream.read(1024**2), b''):
            digest.update(chunk)
    if before != identity(path) or ancestry != parents(path.parent):
        raise ValueError('Original file changed while read')
    row = {'path': str(path), 'bytes': before[4], 'sha256': digest.hexdigest()}
    if expected and any(row[k] != expected[k] for k in ('bytes', 'sha256')):
        raise ValueError('Original byte authority differs')
    return row, before, ancestry


def main():
    if Path.cwd() != ROOT or Path(__file__) != HERE / 'extract_sources.py':
        raise ValueError('Root-only fixed cloud entry required')
    started = time.monotonic()
    def expired(*_):
        raise TimeoutError('Extraction exceeded120 seconds')
    signal.signal(signal.SIGALRM, expired); signal.alarm(120)
    receipt, owner, ancestry = DEST / 'source-admission.json', None, None
    retained = []
    try:
        for path in (Path(__file__), HERE / 'PROTOCOL.json'):
            retained.append((path, *file_row(path)))
        raw_protocol = (HERE / 'PROTOCOL.json').read_bytes()
        if (len(raw_protocol),hashlib.sha256(raw_protocol).hexdigest()) != PROTOCOL_PIN:
            raise ValueError('Exact predeclared protocol required before extraction')
        protocol = json.loads(raw_protocol)
        original = protocol['archive_reference']
        archive = Path(original['path'])
        archive_row, archive_stamp, archive_parents = file_row(archive, original)
        if tuple(original['physical']) != archive_stamp:
            raise ValueError('Original acquired archive physical epoch changed')
        retained.append((archive, archive_row, archive_stamp, archive_parents))
        parent_before = parents(DEST.parent)
        DEST.mkdir(exist_ok=False)
        destination_owner = parents(DEST)
        if destination_owner[1:] != parent_before:
            raise ValueError('New destination ancestry changed')
        sources = []
        with zipfile.ZipFile(archive) as z:
            names = z.namelist()
            if len(names) != len(set(names)) or len(names) > 512:
                raise ValueError('Bounded unique archive catalog required')
            for case in protocol['selected_members']:
                member = case['original_audio_member']; info = z.getinfo(member['name'])
                if (info.is_dir() or info.file_size != member['bytes']
                        or info.compress_size != member['compressed_bytes']
                        or info.compress_type != member['compression_type']
                        or f'{info.CRC:08x}' != member['crc32']
                        or not 0 < info.file_size <= 8 * 1024**2):
                    raise ValueError('Original selected WAV catalog differs')
                mode = info.external_attr >> 16
                if stat.S_IFMT(mode) not in (0, stat.S_IFREG):
                    raise ValueError('Selected member is not a regular WAV')
                path = DEST / ('source-' + case['id'] + '.wav')
                if parents(DEST) != destination_owner:
                    raise ValueError('Original destination changed')
                with path.open('xb') as output, z.open(info) as source:
                    leaf = os.fstat(output.fileno()); digest = hashlib.sha256(); count = 0
                    for chunk in iter(lambda: source.read(1024**2), b''):
                        count += len(chunk)
                        if count > info.file_size:
                            raise ValueError('Member exceeds declared bytes')
                        digest.update(chunk); output.write(chunk)
                    output.flush(); os.fsync(output.fileno())
                if count != member['bytes'] or digest.hexdigest() != member['sha256']:
                    raise ValueError('Original member fullSHA/CRC extent differs')
                row, physical, chain = file_row(path, member)
                if physical[:3] != (leaf.st_dev, leaf.st_ino, leaf.st_mode) or chain != destination_owner:
                    raise ValueError('Original extraction descriptor changed')
                retained.append((path, row, physical, chain))
                sources.append({'id': case['id'], 'source_reference': row,
                                'original_member': member, 'physical': physical})
        record = {'schema': 'artbeat-eight-source-admission-v1',
                  'status': 'original_eight_wavs_extracted_not_decoded',
                  'archive_reference': original, 'sources': sources,
                  'annotation_or_midi_bodies_read': False, 'audio_decoded': False}
        raw = (json.dumps(record, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
        if len(raw) > 128 * 1024 or parents(DEST) != destination_owner:
            raise ValueError('Bounded original receipt destination required')
        ancestry = destination_owner
        with receipt.open('xb') as stream:
            s = os.fstat(stream.fileno()); owner = (s.st_dev, s.st_ino, s.st_mode)
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        ref, physical, chain = file_row(receipt)
        if physical[:3] != owner or chain != ancestry or ref['bytes'] != len(raw) or ref['sha256'] != hashlib.sha256(raw).hexdigest():
            raise ValueError('Owned receipt changed during publication')
        for path, row, stamp, chain in retained:
            current, physical, ancestry_now = file_row(path, row)
            if physical != stamp or ancestry_now != chain:
                raise ValueError('Original extraction source changed at terminal proof')
        if parents(DEST) != destination_owner or file_row(receipt, ref)[1][:3] != owner:
            raise ValueError('Original terminal publication owner changed')
        print(json.dumps({'terminal_source_extraction_complete': True,
                          'receipt_reference': ref, 'source_count': 8,
                          'elapsed_seconds': time.monotonic() - started,
                          'labels_read': False, 'audio_decoded': False}, sort_keys=True))
    except BaseException as error:
        if owner is not None:
            try:
                if identity(receipt)[:3] == owner and parents(receipt.parent) == ancestry:
                    receipt.unlink()
            except FileNotFoundError:
                pass
            except BaseException as secondary:
                error.add_note('Secondary owned receipt retraction error: ' + repr(secondary))
        raise
    finally:
        signal.alarm(0)


if __name__ == '__main__':
    main()
