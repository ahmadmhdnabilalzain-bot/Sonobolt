"""Portable source-recovery verification/extraction. No source activation."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

MAX_FILE = 16 * 1024**2
MAX_TOTAL = 512 * 1024**2
MAX_FILES = 10000
SHA256 = re.compile(r'^[0-9a-f]{64}$')
SHA1 = re.compile(r'^[0-9a-f]{40}$')
EMPTY_SHA = hashlib.sha256(b'').hexdigest()
RESERVED = {'con', 'prn', 'aux', 'nul', *(f'com{i}' for i in range(1, 10)),
            *(f'lpt{i}' for i in range(1, 10))}
SCHEMA = 'djai-content-addressed-source-recovery-v1'


class Refused(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Refused(reason)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def logical_path(value):
    require(type(value) is str and 0 < len(value) <= 1000, 'invalid_logical_path')
    require('\\' not in value and ':' not in value
            and all(ord(c) >= 32 and ord(c) != 127 for c in value), 'invalid_logical_path')
    parts = value.split('/')
    require(all(p and p not in ('.', '..') and not p.endswith((' ', '.')) for p in parts),
            'invalid_logical_path')
    require(all(p.split('.')[0].casefold() not in RESERVED for p in parts),
            'reserved_logical_path')
    require(not PurePosixPath(value).is_absolute(), 'absolute_logical_path')
    return parts


def no_links(path):
    """Inspect every existing component without following a link/reparse point."""
    path = Path(os.path.abspath(path))
    for item in reversed((path, *path.parents)):
        try:
            info = item.lstat()
        except FileNotFoundError:
            continue
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, 'st_reparse_tag', 0),
                'link_or_reparse_component')
    return path


def read_file(path, *, maximum=MAX_FILE):
    path = no_links(path)
    before = path.stat(follow_symlinks=False)
    require(stat.S_ISREG(before.st_mode) and before.st_size <= maximum, 'file_not_regular_or_too_large')
    with path.open('rb') as stream:
        raw = stream.read(maximum + 1)
    after = path.stat(follow_symlinks=False)
    require(len(raw) <= maximum and len(raw) == before.st_size == after.st_size
            and before.st_mtime_ns == after.st_mtime_ns, 'file_changed_during_read')
    no_links(path)
    return raw


def _json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'duplicate_JSON_key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def inspect_archive(path, expected_sha256, *, output=None):
    """Verify all members before creating a fresh extraction directory."""
    require(type(expected_sha256) is str and SHA256.fullmatch(expected_sha256), 'invalid_ZIP_SHA256')
    path = no_links(path)
    before = path.stat(follow_symlinks=False)
    require(stat.S_ISREG(before.st_mode) and before.st_size <= MAX_TOTAL + MAX_FILE,
            'ZIP_not_regular_or_too_large')
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    require(digest == expected_sha256, 'ZIP_SHA256_mismatch')
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        require(1 <= len(members) <= MAX_FILES + 1, 'ZIP_member_count')
        require(sum(x.file_size for x in members) <= MAX_TOTAL + MAX_FILE, 'ZIP_expanded_size')
        by_name = {}
        for item in members:
            logical_path(item.filename)
            require(item.filename not in by_name and not item.is_dir()
                    and not stat.S_ISLNK(item.external_attr >> 16)
                    and not item.flag_bits & 1 and item.file_size <= MAX_FILE,
                    'ZIP_duplicate_directory_link_encryption_or_size')
            by_name[item.filename] = item
        require('RECOVERY-MANIFEST.json' in by_name, 'missing_recovery_manifest')
        manifest = _json(archive.read('RECOVERY-MANIFEST.json'))
        require(type(manifest) is dict and manifest.get('schema') == SCHEMA
                and manifest.get('activation') == 'UNACTIVATED_SOURCE_RECOVERY_ONLY',
                'invalid_recovery_manifest')
        files = manifest.get('files')
        blobs = manifest.get('blobs')
        require(type(files) is list and 0 < len(files) <= MAX_FILES and type(blobs) is list,
                'invalid_recovery_file_list')
        declared = {}
        for row in blobs:
            require(type(row) is dict and set(row) == {'sha256', 'bytes'}
                    and type(row['sha256']) is str and SHA256.fullmatch(row['sha256'])
                    and type(row['bytes']) is int and 0 < row['bytes'] <= MAX_FILE,
                    'invalid_blob_record')
            require(row['sha256'] not in declared, 'duplicate_blob_record')
            declared[row['sha256']] = row['bytes']
        require(sum(declared.values()) <= MAX_TOTAL, 'blob_total_limit')
        expected = {'RECOVERY-MANIFEST.json'} | {'blobs/' + x for x in declared}
        require(set(by_name) == expected, 'undeclared_or_missing_ZIP_member')
        used, names, total = set(), set(), 0
        for row in files:
            require(type(row) is dict and type(row.get('bytes')) is int
                    and 0 <= row['bytes'] <= MAX_FILE and type(row.get('sha256')) is str
                    and SHA256.fullmatch(row['sha256']), 'invalid_logical_file_record')
            logical_path(row.get('logical_path'))
            folded = row['logical_path'].casefold()
            require(folded not in names, 'duplicate_or_case_colliding_logical_path')
            names.add(folded)
            if row['bytes'] == 0:
                require(row['sha256'] == EMPTY_SHA and row.get('storage') == 'empty', 'invalid_empty_file')
            else:
                require(row.get('storage') == 'blob' and declared.get(row['sha256']) == row['bytes'],
                        'logical_blob_reference_mismatch')
                used.add(row['sha256'])
            total += row['bytes']
        for name in names:
            pieces = name.split('/')
            require(not any('/'.join(pieces[:i]) in names for i in range(1, len(pieces))),
                    'logical_file_directory_prefix_collision')
        require(used == set(declared) and total <= MAX_TOTAL * 8, 'unused_blobs_or_logical_total_limit')
        for sha, size in declared.items():
            raw = archive.read('blobs/' + sha)
            require(len(raw) == size and hashlib.sha256(raw).hexdigest() == sha, 'blob_SHA256_or_size_mismatch')
        require(archive.testzip() is None, 'ZIP_CRC_mismatch')
        after = path.stat(follow_symlinks=False)
        require((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
                'ZIP_changed_during_verification')
        no_links(path)
        if output is not None:
            destination = no_links(output)
            require(not destination.exists() and destination.parent.is_dir(), 'output_must_be_fresh')
            destination.mkdir(exist_ok=False)
            for row in files:
                target = destination.joinpath(*logical_path(row['logical_path']))
                require(target.is_relative_to(destination), 'extraction_escape')
                target.parent.mkdir(parents=True, exist_ok=True)
                no_links(target.parent)
                raw = b'' if row['storage'] == 'empty' else archive.read('blobs/' + row['sha256'])
                with target.open('xb') as stream:
                    stream.write(raw)
                require(identity(read_file(target)) == {'bytes': row['bytes'], 'sha256': row['sha256']},
                        'extracted_readback_mismatch')
        no_links(path)
        after = path.stat(follow_symlinks=False)
        require((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
                'ZIP_changed_before_completion')
        with path.open('rb') as stream:
            require(hashlib.file_digest(stream, 'sha256').hexdigest() == digest,
                    'ZIP_changed_before_completion')
        return {'status': 'passed_source_recovery_archive_verification',
                'ZIP_sha256': digest, 'ZIP_bytes': before.st_size, 'logical_files': len(files),
                'unique_blobs': len(declared), 'extracted': output is not None,
                'source_activation': False, 'professional_or_musical_acceptance': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--extract-to')
    args = parser.parse_args()
    print(json.dumps(inspect_archive(args.zip, args.sha256, output=args.extract_to), indent=2))


if __name__ == '__main__':
    main()
