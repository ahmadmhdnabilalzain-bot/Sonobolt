"""Root-only ARTBeaT ZIP acquisition and schema inventory; no samples or labels decoded.

The receipt admits received archive bytes and member metadata only. No prediction,
event timestamp, beat count, bar reference, held-out status or musical quality is
established. Failed partial files remain isolated and cannot be replayed.
"""
from __future__ import annotations

import argparse
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path, PurePosixPath
import re
import signal
import stat
import struct
import sys
import time
import urllib.parse
import urllib.request
import zipfile

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT / 'development/artbeat-reference-acquisition-link-candidate'
PAGE = 'https://www.audiolabs-erlangen.de/resources/MIR/2024-ARTBeaT'
URL = 'https://www.audiolabs-erlangen.de/content/resources/MIR/00_2024-ARTBeaT/data/ARTBeaT_Dataset.zip'
CACHE = ROOT / '.runtime/artbeat-reference-acquisition-link'
PART = CACHE / 'ARTBeaT_Dataset.zip.part'
ARCHIVE = CACHE / 'ARTBeaT_Dataset.zip'
RECEIPT = ROOT / '.runtime/cloud-reports/artbeat-reference-acquisition-link.json'
SELECTED = ('02', '03', '04', '05', '06', '15', '16', '23')
MAX_SECONDS = 120.0
MAX_ARCHIVE = 80 * 1024 * 1024
MAX_EXPANDED = 256 * 1024 * 1024
MAX_MEMBER = 64 * 1024 * 1024
MAX_MEMBERS = 512
MAX_SCHEMA = 2 * 1024 * 1024
MAX_NOTICE = 64 * 1024
CHUNK = 256 * 1024
START = None
CANONICAL_LICENSE = 'https://creativecommons.org/licenses/by/4.0/'
OBSERVED_LICENSE_LINK = 'https://creativecommons.org/licenses/by/4.0/?ref=chooser-v1'
CACHE_ID = None


def deadline():
    if START is None or time.monotonic() - START >= MAX_SECONDS:
        raise TimeoutError('Original whole acquisition/inventory120s allowance expired')


def alarm(*unused):
    raise TimeoutError('Original whole acquisition/inventory120s alarm expired')


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def parents(path):
    rows = []
    for p in reversed(path.absolute().parents):
        s = p.lstat()
        if not stat.S_ISDIR(s.st_mode) or stat.S_ISLNK(s.st_mode):
            raise ValueError('Nonphysical original directory: ' + str(p))
        rows.append((str(p), s.st_dev, s.st_ino, s.st_mode))
    if CACHE_ID is not None and (path == CACHE or CACHE in path.parents):
        if (str(CACHE), *CACHE_ID) not in rows:
            raise ValueError('Originally created cache replaced before file access')
    return rows


def check_parents(rows):
    for p, device, inode, mode in rows:
        s = Path(p).lstat()
        if (s.st_dev, s.st_ino, s.st_mode) != (device, inode, mode):
            raise ValueError('Original directory replaced: ' + p)


def file_proof(path, limit, expected=None, collect=False):
    deadline(); ancestry = parents(path); s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_size > limit:
        raise ValueError('Original single-link bounded file required: ' + str(path))
    original = stamp(s); digest = hashlib.sha256(); size = 0; chunks = []
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if stamp(os.fstat(fd)) != original:
            raise ValueError('Opened original leaf differs')
        while True:
            deadline(); block = os.read(fd, CHUNK)
            if not block: break
            size += len(block)
            if size > limit: raise ValueError('Bounded file exceeded original cap')
            digest.update(block)
            if collect: chunks.append(block)
        if stamp(os.fstat(fd)) != original:
            raise ValueError('Original leaf changed during proof')
    finally:
        os.close(fd)
    row = {'path': str(path), 'bytes': size, 'sha256': digest.hexdigest(), 'physical': original}
    check_parents(ancestry)
    if stamp(path.lstat()) != original or size != s.st_size or (expected and row != expected):
        raise ValueError('Original bytes or physical authority changed')
    deadline()
    return row, b''.join(chunks) if collect else None


def retract_original(path, owner, ancestry):
    """Retraction is limited to the originally created leaf and directories."""
    check_parents(ancestry)
    try:
        s = path.lstat()
    except FileNotFoundError:
        return
    if (s.st_dev, s.st_ino, s.st_mode, s.st_nlink) != (*owner, 1):
        raise ValueError('Refuse to retract independently replaced output')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if stamp(os.fstat(fd)) != stamp(s): raise ValueError('Retraction opened another leaf')
        check_parents(ancestry)
        if stamp(path.lstat()) != stamp(s): raise ValueError('Retraction path changed')
        os.unlink(path)
    finally:
        os.close(fd)


def write_exclusive(path, payload, ownership=None):
    deadline(); ancestry = parents(path); owner = None
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            original = os.fstat(fd); owner = (original.st_dev, original.st_ino, original.st_mode)
            if ownership is not None:
                ownership.update(path=path, owner=owner, ancestry=ancestry)
            with os.fdopen(fd, 'wb', closefd=False) as stream:
                stream.write(payload); stream.flush(); os.fsync(stream.fileno())
            s = os.fstat(fd)
            if (s.st_dev, s.st_ino, s.st_mode, s.st_nlink) != (*owner, 1):
                raise ValueError('Original publication FD changed')
        finally:
            os.close(fd)
        check_parents(ancestry)
        if stamp(path.lstat()) != stamp(s): raise ValueError('Published leaf changed')
        row, raw = file_proof(path, len(payload), collect=True)
        if raw != payload: raise ValueError('Published payload differs')
        return row
    except BaseException:
        if owner is not None:
            try: retract_original(path, owner, ancestry)
            except Exception as secondary: print('Owned publication cleanup: ' + str(secondary), file=sys.stderr)
        raise


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Fixed official URL redirect not admitted')


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.hrefs = []; self.text = []
    def handle_starttag(self, tag, attrs):
        if tag == 'a': self.hrefs.extend(v for k, v in attrs if k == 'href' and v)
    def handle_data(self, data): self.text.append(data)


def publisher(opener, destination):
    deadline()
    with opener.open(PAGE, timeout=min(20., MAX_SECONDS - (time.monotonic() - START))) as response:
        if response.status != 200 or response.geturl() != PAGE:
            raise ValueError('Original official publisher page not received')
        transport = {'url': response.geturl(), 'http_status': response.status,
                     'content_type': response.headers.get('Content-Type'),
                     'etag': response.headers.get('ETag'), 'last_modified': response.headers.get('Last-Modified')}
        raw = response.read(512 * 1024 + 1)
    if len(raw) > 512 * 1024: raise ValueError('Publisher page bound exceeded')
    parser = Links(); parser.feed(raw.decode('utf-8'))
    hrefs = [urllib.parse.urljoin(PAGE, href) for href in parser.hrefs]
    license_links = []
    for href in hrefs:
        parsed = urllib.parse.urlsplit(href)
        if (href == OBSERVED_LICENSE_LINK and parsed.scheme == 'https'
                and parsed.netloc == 'creativecommons.org' and parsed.path == '/licenses/by/4.0/'
                and parsed.query == 'ref=chooser-v1' and parsed.fragment == ''):
            license_links.append(href)
    if URL not in hrefs or not license_links:
        raise ValueError('Archive and exact observed CC BY4.0 query link not jointly in publisher page')
    if 'ARTBeaT Dataset by Rico Rosenbusch is licensed under' not in ' '.join(' '.join(parser.text).split()):
        raise ValueError('Publisher dataset attribution relation absent')
    return write_exclusive(destination, raw), {**transport, 'archive_url_link': URL,
          'license_url_link': OBSERVED_LICENSE_LINK, 'canonical_license_authority': CANONICAL_LICENSE,
          'dataset_author_license_relation_validated': True,
          'edition_identity': 'original_response_bytes_and_headers_no_unpublished_version_invented'}


def download(opener):
    deadline(); ancestry = parents(PART); cache = CACHE.lstat()
    if (str(CACHE), cache.st_dev, cache.st_ino, cache.st_mode) not in ancestry:
        raise ValueError('Created cache is not original ancestor')
    fd = os.open(PART, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    owner = os.fstat(fd); digest = hashlib.sha256(); count = 0
    try:
        with opener.open(URL, timeout=min(20., MAX_SECONDS - (time.monotonic() - START))) as response:
            if response.status != 200 or response.geturl() != URL:
                raise ValueError('Original fixed official archive not received')
            length = response.headers.get('Content-Length')
            if length is not None and (not length.isdigit() or not 0 < int(length) <= MAX_ARCHIVE):
                raise ValueError('Archive Content-Length outside cap')
            transport = {'http_status': response.status, 'response_url': response.geturl(),
                         'content_length': length, 'content_type': response.headers.get('Content-Type'),
                         'etag': response.headers.get('ETag'), 'last_modified': response.headers.get('Last-Modified')}
            with os.fdopen(fd, 'wb', closefd=False) as stream:
                while True:
                    deadline(); block = response.read(CHUNK)
                    if not block: break
                    count += len(block)
                    if count > MAX_ARCHIVE: raise ValueError('Archive byte cap exceeded')
                    digest.update(block); stream.write(block)
                stream.flush(); os.fsync(stream.fileno())
        if not count or (length is not None and count != int(length)):
            raise ValueError('Archive byte count differs from declared length')
        s = os.fstat(fd)
        if (s.st_dev, s.st_ino, s.st_mode, s.st_nlink) != (owner.st_dev, owner.st_ino, owner.st_mode, 1):
            raise ValueError('Original archive FD replaced')
        check_parents(ancestry)
        if stamp(PART.lstat()) != stamp(s): raise ValueError('Original partial path differs')
        # Atomic no-overwrite publication of the same owned inode on Linux.
        os.link(PART, ARCHIVE, follow_symlinks=False)
        linked = os.fstat(fd)
        if linked.st_nlink != 2 or stamp(PART.lstat()) != stamp(linked) or stamp(ARCHIVE.lstat()) != stamp(linked):
            raise ValueError('Original atomic archive link differs')
        check_parents(ancestry); os.unlink(PART)
        final = os.fstat(fd)
        if final.st_nlink != 1 or stamp(ARCHIVE.lstat()) != stamp(final):
            raise ValueError('Original published archive differs')
    finally:
        os.close(fd)
    row, _ = file_proof(ARCHIVE, MAX_ARCHIVE)
    if row['bytes'] != count or row['sha256'] != digest.hexdigest() or row['physical'] != stamp(final):
        raise ValueError('Archive independent full readback differs')
    return row, transport


def schema_only(raw, suffix):
    """Inspect syntax/field names; never parse/return a numeric annotation value."""
    try: text = raw.decode('utf-8-sig')
    except UnicodeError: return {'status': 'not_utf8_field_schema_unknown'}
    if suffix == '.json':
        keys = set(); containers = set(); scalar_types = set(); i = 0
        while i < len(text):
            deadline(); c = text[i]
            if c == '"':
                start = i; i += 1
                while i < len(text):
                    if text[i] == '\\': i += 2
                    elif text[i] == '"': i += 1; break
                    else: i += 1
                else: return {'status': 'incomplete_json_syntax_schema_unknown'}
                end = i
                while i < len(text) and text[i].isspace(): i += 1
                if i < len(text) and text[i] == ':':
                    key = json.loads(text[start:end])
                    if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_. -]{0,63}', key): keys.add(key)
                    else: keys.add('<non_field_name_redacted>')
                    if len(keys) > 64: return {'status': 'field_name_bound_exceeded_schema_unknown'}
                else: scalar_types.add('string_value_not_decoded')
            elif c in '[{': containers.add('array' if c == '[' else 'object'); i += 1
            elif c in '-0123456789':
                scalar_types.add('numeric_value_not_parsed'); i += 1
                while i < len(text) and text[i] in '0123456789eE+-.': i += 1
            else: i += 1
        return {'status': 'lexical_keys_only_not_full_json_validation', 'field_names': sorted(keys),
                'container_kinds': sorted(containers), 'value_kinds': sorted(scalar_types)}
    first = text.split('\n', 1)[0].rstrip('\r')
    for delimiter in ('\t', ','):
        cells = first.split(delimiter)
        if 2 <= len(cells) <= 32 and all(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_. -]{0,63}', cell.strip()) for cell in cells):
            return {'status': 'named_table_header_only', 'delimiter': 'tab' if delimiter == '\t' else 'comma',
                    'field_names': [cell.strip() for cell in cells], 'data_values_inspected': False}
    return {'status': 'no_safe_named_header_schema_unknown', 'data_values_inspected': False}


def inventory(archive_row):
    deadline(); ancestry = parents(ARCHIVE); file_proof(ARCHIVE, MAX_ARCHIVE, archive_row)
    fd = os.open(ARCHIVE, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if stamp(os.fstat(fd)) != archive_row['physical']: raise ValueError('Opened ZIP not original')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            # Admit a bounded ordinary central directory before ZipFile allocates it.
            stream.seek(max(0, archive_row['bytes'] - 65557)); tail = stream.read(65557)
            offset = tail.rfind(b'PK\x05\x06')
            if offset < 0 or len(tail) - offset < 22:
                raise ValueError('ZIP end-of-directory record absent')
            _, disk, directory_disk, disk_count, count, directory_bytes, directory_offset, comment_bytes = struct.unpack('<4s4H2LH', tail[offset:offset+22])
            if (disk or directory_disk or disk_count != count or not 0 < count <= MAX_MEMBERS
                    or directory_bytes > 512 * 1024 or directory_offset + directory_bytes > archive_row['bytes']
                    or offset + 22 + comment_bytes != len(tail)):
                raise ValueError('Multi-disk/ZIP64/large central directory not admitted')
            stream.seek(0)
            z = zipfile.ZipFile(stream)
            try:
                return _inventory_members(z, archive_row, fd, ancestry)
            finally:
                z.close()
    finally: os.close(fd)


def _inventory_members(z, archive_row, fd, ancestry):
    members = []; notices = []; annotations = []; sources = {k: [] for k in SELECTED}
    try:
        infos = z.infolist()
        if not infos or len(infos) > MAX_MEMBERS or len({i.filename for i in infos}) != len(infos):
            raise ValueError('ZIP member count or duplicate names invalid')
        total = 0
        for info in infos:
            deadline(); name = info.filename; path = PurePosixPath(name)
            if (path.is_absolute() or '..' in path.parts or '\\' in name or '\x00' in name
                    or len(name.encode('utf-8')) > 512 or info.flag_bits & 1):
                raise ValueError('Unsafe/encrypted ZIP catalog name')
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode) or (stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)):
                raise ValueError('ZIP member is not regular metadata or directory')
            if info.is_dir():
                if info.file_size: raise ValueError('Directory member carries unexpected bytes')
                members.append({'name': name, 'kind': 'directory', 'bytes': 0}); continue
            if stat.S_ISDIR(mode): raise ValueError('Directory mode without directory name')
            if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError('Only bounded stored/deflate archive members admitted')
            total += info.file_size
            if info.file_size < 0 or info.file_size > MAX_MEMBER or total > MAX_EXPANDED:
                raise ValueError('ZIP expanded byte bound exceeded')
            suffix = path.suffix.lower(); base = path.name.lower()
            is_notice = any(s in base for s in ('license', 'licence', 'readme', 'copyright', 'attribution')) and suffix in ('', '.txt', '.md')
            is_annotation = suffix in ('.json', '.csv', '.tsv', '.txt', '.lab', '.beats', '.jams', '.xml') and not is_notice
            capture = (is_notice and info.file_size <= MAX_NOTICE) or (is_annotation and info.file_size <= MAX_SCHEMA)
            digest = hashlib.sha256(); count = 0; chunks = []
            with z.open(info) as item:
                while True:
                    deadline(); block = item.read(CHUNK)
                    if not block: break
                    count += len(block)
                    if count > info.file_size or count > MAX_MEMBER: raise ValueError('Expanded member size differs')
                    digest.update(block)
                    if capture: chunks.append(block)
            if count != info.file_size: raise ValueError('ZIP member actual size differs')
            row = {'name': name, 'kind': 'regular', 'bytes': count, 'compressed_bytes': info.compress_size,
                   'compression_type': info.compress_type, 'crc32': f'{info.CRC:08x}', 'sha256': digest.hexdigest()}
            members.append(row)
            match = re.fullmatch(r'([0-9]{2})_ARTBeaT_.+\.wav', path.name, re.IGNORECASE)
            if match and match.group(1) in sources: sources[match.group(1)].append(row)
            if is_notice:
                if len(notices) >= 8: raise ValueError('Notice count bound exceeded')
                text = b''.join(chunks).decode('utf-8-sig', errors='replace') if capture else None
                notices.append({'member_reference': row, 'text': text, 'status': 'bounded_notice_text' if text is not None else 'notice_exceeds_text_cap'})
            if is_annotation:
                if len(annotations) >= 64: raise ValueError('Annotation candidate count bound exceeded')
                shape = schema_only(b''.join(chunks), suffix) if capture else {'status': 'over_schema_cap_not_parsed'}
                annotations.append({'member_reference': row, 'field_schema': shape,
                                    'reference_qualification': 'unknown_no_numeric_labels_or_cycles_admitted'})
        if stamp(os.fstat(fd)) != archive_row['physical']: raise ValueError('ZIP authority changed during member read')
    finally:
        deadline()
    check_parents(ancestry); file_proof(ARCHIVE, MAX_ARCHIVE, archive_row)
    return {'members': members, 'expanded_regular_bytes': total, 'notice_texts': notices,
            'annotation_candidates': annotations, 'selected_original_wav_candidates': sources,
            'fixed_selection_unique': all(len(v) == 1 for v in sources.values()),
            'annotation_availability': 'candidate_files_observed_schema_only' if annotations else 'no_supported_annotation_candidate_extensions_in_archive',
            'annotation_reference_qualification': 'unknown_numeric_values_unread_not_cycle_or_phrase_truth'}


def main():
    global START, CACHE_ID
    parser = argparse.ArgumentParser(); parser.add_argument('--acquire-inventory', action='store_true', required=True); parser.parse_args()
    START = time.monotonic()
    if sys.platform != 'linux' or Path.cwd() != ROOT or Path(__file__).absolute() != HERE / 'acquire_inventory.py' or not sys.dont_write_bytecode:
        raise ValueError('Only reviewed absolute cloud source with -B at fixed root admitted')
    signal.signal(signal.SIGALRM, alarm); signal.setitimer(signal.ITIMER_REAL, MAX_SECONDS)
    receipt_ownership = {}
    try:
        declaration_row, declaration_raw = file_proof(HERE / 'FIXED-SOURCE.json', 64 * 1024, collect=True)
        declaration = json.loads(declaration_raw)
        if declaration['archive_url'] != URL or declaration['publisher_page'] != PAGE or tuple(declaration['selected_ids']) != SELECTED or declaration['publisher_sha256'] is not None or declaration['license_url'] != CANONICAL_LICENSE or declaration['observed_license_url_link'] != OBSERVED_LICENSE_LINK:
            raise ValueError('Fixed publisher/source selection changed')
        freeze_row, freeze_raw = file_proof(HERE / 'SOURCE-FREEZE.json', 64 * 1024, collect=True)
        freeze = json.loads(freeze_raw); original_sources = []
        for row in freeze['files'] + freeze['external_files']:
            full, _ = file_proof(ROOT / row['path'], row['bytes'])
            if (full['bytes'], full['sha256']) != (row['bytes'], row['sha256']): raise ValueError('Reviewed source freeze differs')
            original_sources.append(full)
        source_owner, _ = file_proof(Path(__file__).absolute(), 64 * 1024)
        if RECEIPT.exists() or CACHE.exists(): raise ValueError('Existing acquisition epoch refuses replay')
        cache_parents = parents(CACHE); CACHE.mkdir(mode=0o700); cache_owner = CACHE.lstat()
        check_parents(cache_parents)
        if not stat.S_ISDIR(cache_owner.st_mode) or stat.S_ISLNK(cache_owner.st_mode): raise ValueError('Original cache not physical')
        CACHE_ID = (cache_owner.st_dev, cache_owner.st_ino, cache_owner.st_mode)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        page_before, page_before_relation = publisher(opener, CACHE / 'publisher-before.html')
        if (str(CACHE), cache_owner.st_dev, cache_owner.st_ino, cache_owner.st_mode) not in parents(PART):
            raise ValueError('Original created cache replaced before archive')
        archive_row, transport = download(opener)
        catalog = inventory(archive_row)
        page_after, page_after_relation = publisher(opener, CACHE / 'publisher-after.html')
        record = {'schema': 'artbeat-acquisition-link-member-inventory-v1',
                  'status': 'link_successor_archive_bytes_metadata_only_not_reference_or_heldout_admitted',
                  'archive_reference': archive_row, 'publisher_before_reference': page_before,
                  'publisher_after_reference': page_after, 'source_declaration_reference': declaration_row,
                  'publisher_page_relations': {'before': page_before_relation, 'after': page_after_relation},
                  'source_freeze_reference': freeze_row, 'helper_reference': source_owner,
                  'selected_ids': list(SELECTED), 'publisher_sha256': None,
                  'sha256_kind': 'observed_received_full_archive_and_uncompressed_member_bytes',
                  'transport': {**transport, 'tls': 'stdlib_default_certificate_verification', 'proxies_used': False, 'redirects_admitted': False},
                  'publisher_rights': {'statement': 'ARTBeaT Dataset by Rico Rosenbusch licensed CC BY4.0',
                       'page': PAGE, 'license_url': CANONICAL_LICENSE, 'observed_license_url_link': OBSERVED_LICENSE_LINK,
                       'edition_member_rights': 'pending_original_notice_review_not_blanket_third_party_clearance'},
                  'inventory': catalog, 'audio_decoded': False, 'audio_extracted': False,
                  'numeric_annotation_values_parsed': False, 'predictions_made': False,
                  'training_overlap': 'unknown_not_heldout_merely_because_dataset_name_absent',
                  'bar_phrase_reference': 'unknown_human_taps_or_sonifications_not_cycle_phrase_truth',
                  'whole_operation_seconds': MAX_SECONDS, 'maximum_archive_bytes': MAX_ARCHIVE,
                  'maximum_expanded_streamed_bytes': MAX_EXPANDED,
                  'elapsed_seconds_before_receipt': time.monotonic() - START}
        payload = (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
        if len(payload) > 1024 * 1024: raise ValueError('Inventory receipt bound exceeded')
        receipt_row = write_exclusive(RECEIPT, payload, receipt_ownership)
        for row in original_sources + [declaration_row, freeze_row, source_owner, page_before, page_after]:
            file_proof(Path(row['path']), row['bytes'], row)
        file_proof(ARCHIVE, MAX_ARCHIVE, archive_row)
        file_proof(RECEIPT, len(payload), receipt_row)
        check_parents(cache_parents)
        s = CACHE.lstat()
        if (s.st_dev, s.st_ino, s.st_mode) != (cache_owner.st_dev, cache_owner.st_ino, cache_owner.st_mode):
            raise ValueError('Original cache changed at terminal proof')
        deadline()
        print(json.dumps({'terminal_artbeat_link_inventory_complete': True, 'receipt_reference': receipt_row,
                          'elapsed_seconds': time.monotonic() - START, 'numeric_annotation_values_parsed': False,
                          'audio_decoded': False, 'reference_or_heldout_admitted': False}, sort_keys=True, separators=(',', ':')))
    except BaseException:
        if receipt_ownership:
            try: retract_original(receipt_ownership['path'], receipt_ownership['owner'], receipt_ownership['ancestry'])
            except Exception as secondary: print('Terminal receipt cleanup: ' + str(secondary), file=sys.stderr)
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == '__main__': main()
