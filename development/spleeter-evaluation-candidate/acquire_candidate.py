"""Bounded acquisition of one publisher-pinned Spleeter checkpoint, no inference."""
import argparse
import ctypes
from dataclasses import dataclass
import gzip
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tarfile
import tempfile
from typing import BinaryIO
import urllib.request
import zlib


OFFICIAL_URL = 'https://github.com/deezer/spleeter/releases/download/v1.4.0/4stems.tar.gz'
OFFICIAL_BYTES = 146308147
OFFICIAL_SHA256 = '3adb4a50ad4eb18c7c4d65fcf4cf2367a07d48408a5eb7d03cd20067429dfaa8'
MAX_EXPANDED_BYTES = 512 * 1024 * 1024
READ_CHUNK_BYTES = 1024 * 1024
REQUIRED_MEMBERS = frozenset({'checkpoint', 'model.index', 'model.data-00000-of-00001'})
ALLOWED_MEMBERS = REQUIRED_MEMBERS | {'model.meta'}
OFFICIAL_SIDECAR_NAME = './._checkpoint'
OFFICIAL_SIDECAR_BYTES = 176
OFFICIAL_SIDECAR_SHA256 = '1fc5679ab90cd6e07975eed56c55571531149277999dc80158cc394ce7141bb2'
PROVENANCE_ROOT = Path(__file__).with_name('provenance')
PROVENANCE_IDENTITIES = {
    'LICENSE.MIT': (1075, 'b15e40c921ec6fe997e0d88ddab9c26fb915bebbbb9496530d3f98f317d4325a'),
    'NOTICE.md': (1889, 'aff28a05d0cc3d25fd2cf4dbb43ebaaae88c3d63bc72305cc2dcf4feed7007bf'),
    'publisher-checksum.json': (248, '61b20d91d73b7462b921cfa4838172d74849a3bece110eb0e46cdc50e7bc9935'),
    'publisher-paper.md': (8208, '32fd4a4d55bc454f9fe5340d426819436da0c9f0151b7b8ebee0a37d95759983'),
    'publisher-record.json': (1704, '54694ef119f9b57d9b176ba80232d4f958e7d8d9da7fbac1980dc25b83b61a67'),
    'publisher-release.json': (11886, '4eacc025079e4fa687ae6268995d689049740256f699fabf83edbebface52f5c'),
}


@dataclass(frozen=True)
class ArchiveSpec:
    """Trusted internal test seam; the eventual CLI exposes no policy overrides."""
    archive_bytes: int
    archive_sha256: str
    max_expanded_bytes: int = MAX_EXPANDED_BYTES


OFFICIAL_SPEC = ArchiveSpec(OFFICIAL_BYTES, OFFICIAL_SHA256)


def _linked(details) -> bool:
    return stat.S_ISLNK(details.st_mode) or bool(getattr(details, 'st_file_attributes', 0) & 0x400)


def _directory_identity(path: Path) -> tuple[int, int]:
    details = path.lstat()
    if _linked(details) or not stat.S_ISDIR(details.st_mode):
        raise ValueError('destination path is linked or is not a directory')
    return details.st_dev, details.st_ino


def _ancestor_bindings(parent: Path) -> tuple:
    try:
        return tuple((path, _directory_identity(path)) for path in (parent, *parent.parents))
    except OSError as error:
        raise ValueError('destination parent must already exist') from error


def _destination(path: Path) -> tuple[Path, tuple]:
    path = Path(os.path.abspath(path))
    if os.path.lexists(path):
        raise ValueError('destination already exists; it will not be replaced')
    return path, _ancestor_bindings(path.parent)


def _checked_spec(spec: ArchiveSpec) -> None:
    if not isinstance(spec, ArchiveSpec):
        raise ValueError('archive policy is not a trusted ArchiveSpec')
    if type(spec.archive_bytes) is not int or not 0 < spec.archive_bytes <= OFFICIAL_BYTES:
        raise ValueError('archive size must stay within the fixed compressed cap')
    if not isinstance(spec.archive_sha256, str) or re.fullmatch('[0-9a-f]{64}', spec.archive_sha256) is None:
        raise ValueError('archive SHA-256 is invalid')
    if type(spec.max_expanded_bytes) is not int or not 0 < spec.max_expanded_bytes <= MAX_EXPANDED_BYTES:
        raise ValueError('expanded archive budget exceeds the fixed maximum')


def _identity(path: Path, expected_bytes: int, *, category: str) -> dict:
    details = path.lstat()
    if _linked(details) or not stat.S_ISREG(details.st_mode) or details.st_size != expected_bytes:
        raise ValueError(f'{category} file identity or size changed: {path.name}')
    digest = hashlib.sha256()
    count = 0
    with path.open('rb') as stream:
        while True:
            data = stream.read(min(READ_CHUNK_BYTES, expected_bytes-count+1))
            if not data:
                break
            count += len(data)
            if count > expected_bytes:
                raise ValueError(f'{category} file exceeds expected size: {path.name}')
            digest.update(data)
    if count != expected_bytes:
        raise ValueError(f'{category} file size changed: {path.name}')
    return {'bytes': count, 'sha256': digest.hexdigest()}


def _provenance() -> dict[str, bytes]:
    try:
        details = PROVENANCE_ROOT.lstat()
        if _linked(details) or not stat.S_ISDIR(details.st_mode):
            raise ValueError('provenance directory is linked or invalid')
        if {p.name for p in PROVENANCE_ROOT.iterdir()} != set(PROVENANCE_IDENTITIES):
            raise ValueError('provenance file inventory differs from the frozen record')
        contents = {}
        for name, (size, sha) in PROVENANCE_IDENTITIES.items():
            path = PROVENANCE_ROOT/name
            details = path.lstat()
            if _linked(details) or not stat.S_ISREG(details.st_mode) or details.st_size != size:
                raise ValueError(f'provenance file identity changed: {name}')
            with path.open('rb') as stream:
                data = stream.read(size+1)
            if len(data) != size or not hmac.compare_digest(hashlib.sha256(data).hexdigest(), sha):
                raise ValueError(f'provenance SHA-256 mismatch: {name}')
            contents[name] = data
        return contents
    except OSError as error:
        raise ValueError('required provenance is unavailable') from error


def _receive(stream: BinaryIO, path: Path, spec: ArchiveSpec) -> None:
    digest = hashlib.sha256()
    count = 0
    with path.open('xb') as output:
        while True:
            data = stream.read(min(READ_CHUNK_BYTES, spec.archive_bytes-count+1))
            if not isinstance(data, bytes):
                raise ValueError('archive transport returned non-byte data')
            if not data:
                break
            count += len(data)
            if count > spec.archive_bytes:
                raise ValueError('compressed archive size exceeds the pinned size')
            digest.update(data)
            output.write(data)
    if count != spec.archive_bytes:
        raise ValueError('compressed archive size differs from the pinned size')
    if not hmac.compare_digest(digest.hexdigest(), spec.archive_sha256):
        raise ValueError('compressed archive SHA-256 differs from the pinned digest')


def _expand(compressed: Path, expanded: Path, limit: int) -> int:
    count = 0
    try:
        with gzip.GzipFile(filename=compressed, mode='rb') as source, expanded.open('xb') as output:
            while True:
                data = source.read(min(READ_CHUNK_BYTES, limit-count+1))
                if not data:
                    break
                count += len(data)
                if count > limit:
                    raise ValueError('expanded archive exceeds the fixed byte budget')
                output.write(data)
    except (OSError, EOFError, zlib.error) as error:
        raise ValueError('invalid gzip archive') from error
    return count


def _checkpoint_pointer(path: Path) -> None:
    if path.stat().st_size > 4096:
        raise ValueError('checkpoint pointer record is too large')
    try:
        lines = path.read_text(encoding='ascii').splitlines()
    except UnicodeError as error:
        raise ValueError('checkpoint pointer record is not ASCII') from error
    seen = set()
    for line in lines:
        if not line.strip():
            continue
        match = re.fullmatch(r'\s*(model_checkpoint_path|all_model_checkpoint_paths):\s*"model"\s*', line)
        if match is None or match[1] in seen:
            raise ValueError('checkpoint pointer must name only the relative model prefix')
        seen.add(match[1])
    if 'model_checkpoint_path' not in seen:
        raise ValueError('checkpoint pointer is missing its model prefix')


def _extract(expanded: Path, staging: Path, limit: int, *,
             official_archive_verified: bool = False, discarded_members=None) -> dict:
    files = {}
    total = 0
    member_end = 0
    sidecar_seen = False
    if discarded_members is None:
        discarded_members = []
    if not isinstance(discarded_members, list) or discarded_members:
        raise ValueError('archive discard audit must start as an empty list')
    try:
        with tarfile.open(expanded, mode='r:') as archive:
            for member in archive:
                if member.name == OFFICIAL_SIDECAR_NAME:
                    # Only the fully verified official compressed artifact may
                    # discard this exact observed payload. No path normalization.
                    if (official_archive_verified is not True or sidecar_seen
                            or member.type != tarfile.REGTYPE or member.issparse()
                            or member.size != OFFICIAL_SIDECAR_BYTES):
                        raise ValueError('archive sidecar is unverified, duplicate or has the wrong type/size')
                    source = archive.extractfile(member)
                    if source is None:
                        raise ValueError('archive sidecar has no data stream')
                    with source:
                        data = source.read(OFFICIAL_SIDECAR_BYTES+1)
                    if (len(data) != OFFICIAL_SIDECAR_BYTES or not hmac.compare_digest(
                            hashlib.sha256(data).hexdigest(), OFFICIAL_SIDECAR_SHA256)):
                        raise ValueError('archive sidecar differs from the exact observed payload')
                    total += member.size
                    if total > limit:
                        raise ValueError('archive member sizes exceed the expanded byte budget')
                    sidecar_seen = True
                    member_end = member.offset_data + ((member.size + 511) // 512) * 512
                    discarded_members.append({'name': OFFICIAL_SIDECAR_NAME, 'bytes': OFFICIAL_SIDECAR_BYTES,
                                              'sha256': OFFICIAL_SIDECAR_SHA256,
                                              'reason': 'verified_official_macos_metadata_sidecar'})
                    continue
                if member.name not in ALLOWED_MEMBERS:
                    raise ValueError(f'unapproved archive member: {member.name!r}')
                if member.name in files:
                    raise ValueError(f'duplicate archive member: {member.name}')
                if member.type not in {tarfile.REGTYPE, tarfile.AREGTYPE} or member.issparse():
                    raise ValueError(f'archive member is not an ordinary regular file: {member.name}')
                total += member.size
                if member.size < 0 or total > limit:
                    raise ValueError('archive member sizes exceed the expanded byte budget')
                if member.name == 'checkpoint' and member.size > 4096:
                    raise ValueError('checkpoint pointer record is too large')
                source = archive.extractfile(member)
                if source is None:
                    raise ValueError('archive member has no data stream')
                digest = hashlib.sha256()
                count = 0
                path = staging/member.name
                with source, path.open('xb') as output:
                    while True:
                        data = source.read(min(READ_CHUNK_BYTES, member.size-count+1))
                        if not data:
                            break
                        count += len(data)
                        if count > member.size:
                            raise ValueError('archive member exceeds its declared size')
                        output.write(data)
                        digest.update(data)
                if count != member.size:
                    raise ValueError('archive member data is truncated')
                path.chmod(0o600)
                files[member.name] = {'bytes': count, 'sha256': digest.hexdigest()}
                member_end = member.offset_data + ((member.size + 511) // 512) * 512
    except (tarfile.TarError, EOFError) as error:
        raise ValueError('invalid tar archive') from error
    if not REQUIRED_MEMBERS <= set(files):
        raise ValueError('required checkpoint members are missing')
    # tarfile stops at the first end marker. All remaining expanded bytes must
    # be padding, so a second tar stream or junk cannot hide from the allowlist.
    padding_bytes = 0
    with expanded.open('rb') as tail:
        tail.seek(member_end)
        while True:
            data = tail.read(READ_CHUNK_BYTES)
            if not data:
                break
            padding_bytes += len(data)
            if any(data):
                raise ValueError('archive has nonzero bytes after its final member')
    if padding_bytes < 1024 or padding_bytes % 512:
        raise ValueError('archive lacks complete zero end markers and padding')
    _checkpoint_pointer(staging/'checkpoint')
    return files


def _publish(staging: Path, destination: Path) -> None:
    """Atomic no-replace rename; fail closed on unsupported platforms."""
    if os.name == 'nt':
        os.rename(staging, destination)  # Windows refuses an existing destination.
        return
    if not sys.platform.startswith('linux'):
        raise ValueError('destination publication needs an atomic no-replace rename')
    library = ctypes.CDLL(None, use_errno=True)
    rename = getattr(library, 'renameat2', None)
    if rename is None:
        raise ValueError('destination publication lacks atomic no-replace support')
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(staging), -100, os.fsencode(destination), 1) != 0:
        error = ctypes.get_errno()
        raise ValueError(f'destination publication failed without replacement: {os.strerror(error)}')


def _owned_tree(path: Path, parent: Path, parent_bindings: tuple,
                owned_identity: tuple[int, int]) -> None:
    if path.parent != parent or _ancestor_bindings(parent) != parent_bindings:
        raise ValueError('destination ancestor changed; owned path operation refused')
    if _directory_identity(path) != owned_identity:
        raise ValueError('owned directory identity changed; path operation refused')


def _cleanup(path: Path, parent: Path, parent_bindings: tuple,
             owned_identity: tuple[int, int]) -> None:
    if not os.path.lexists(path):
        return
    _owned_tree(path, parent, parent_bindings, owned_identity)
    shutil.rmtree(path)


def _audit_tree(path: Path, parent_bindings: tuple, owned_identity: tuple[int, int],
                files: dict, notice_identities: dict, manifest_bytes: bytes) -> None:
    """Bind the retained tree to the identities that the receipt actually records."""
    _owned_tree(path, path.parent, parent_bindings, owned_identity)
    expected_names = set(files) | {'provenance', 'install-manifest.json'}
    if {p.name for p in path.iterdir()} != expected_names:
        raise ValueError('archive publication inventory changed')
    for name, identity in files.items():
        if _identity(path/name, identity['bytes'], category='publication checkpoint') != identity:
            raise ValueError('checkpoint SHA-256 changed during publication')
    notices = path/'provenance'
    _directory_identity(notices)
    if {p.name for p in notices.iterdir()} != set(notice_identities):
        raise ValueError('provenance publication inventory changed')
    for name, identity in notice_identities.items():
        if _identity(notices/name, identity['bytes'], category='publication provenance') != identity:
            raise ValueError('provenance SHA-256 changed during publication')
    manifest = _identity(path/'install-manifest.json', len(manifest_bytes), category='publication manifest')
    if manifest['sha256'] != hashlib.sha256(manifest_bytes).hexdigest():
        raise ValueError('manifest SHA-256 changed during publication')
    _owned_tree(path, path.parent, parent_bindings, owned_identity)


def install_archive(stream: BinaryIO, destination: Path, *, spec: ArchiveSpec = OFFICIAL_SPEC) -> dict:
    """Verify complete compressed bytes before decoding; publish a new owned tree.

    Invalid input must raise ValueError with an informative contractual category;
    source I/O errors retain their original exception. On failure remove only
    paths still bound to the originally owned directory and ancestor identities.
    If cleanup cannot safely proceed, preserve the path and attach a diagnostic
    to the original exception; never search for renamed paths or delete a replacement.
    """
    _checked_spec(spec)
    destination, parent_bindings = _destination(destination)
    provenance = _provenance()
    staging = Path(tempfile.mkdtemp(prefix='.spleeter-acquire-', dir=destination.parent))
    owned_identity = _directory_identity(staging)
    publication_attempted = False
    try:
        compressed, expanded = staging/'.download.gz', staging/'.expanded.tar'
        _receive(stream, compressed, spec)
        # No gzip or tar parsing is reached until the complete archive is verified.
        official_archive_verified = (spec.archive_bytes == OFFICIAL_BYTES and
                                     spec.archive_sha256 == OFFICIAL_SHA256)
        expanded_bytes = _expand(compressed, expanded, spec.max_expanded_bytes)
        discarded_members = []
        files = _extract(expanded, staging, spec.max_expanded_bytes,
                         official_archive_verified=official_archive_verified,
                         discarded_members=discarded_members)
        notices = staging/'provenance'
        notices.mkdir()
        for name, data in provenance.items():
            with (notices/name).open('xb') as output:
                output.write(data)
            (notices/name).chmod(0o600)
        notice_identities = {name: {'bytes': size, 'sha256': sha}
                             for name, (size, sha) in PROVENANCE_IDENTITIES.items()}
        receipt = {'schema': 'djai.spleeter-acquisition.v1', 'status': 'installed',
                   'archive': {'bytes': spec.archive_bytes, 'sha256': spec.archive_sha256},
                   'official_archive_verified': official_archive_verified,
                   'publisher_archive_url': OFFICIAL_URL, 'expanded_archive_bytes': expanded_bytes,
                   'max_expanded_bytes': spec.max_expanded_bytes,
                   'files': files, 'provenance': notice_identities, 'discarded_members': discarded_members,
                   'inference_performed': False}
        manifest_bytes = (json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False)+'\n').encode('utf-8')
        manifest = staging/'install-manifest.json'
        with manifest.open('xb') as output:
            output.write(manifest_bytes)
        manifest.chmod(0o600)
        compressed.unlink()
        expanded.unlink()
        _audit_tree(staging, parent_bindings, owned_identity, files, notice_identities, manifest_bytes)
        _, current_parent = _destination(destination)
        if current_parent != parent_bindings:
            raise ValueError('destination parent changed before publication')
        publication_attempted = True
        _publish(staging, destination)
        try:
            _audit_tree(destination, parent_bindings, owned_identity, files, notice_identities, manifest_bytes)
        except (OSError, ValueError) as error:
            raise ValueError(f'final publication verification failed: {error}') from error
        return receipt
    except BaseException as error:
        # A publication callback may fail after the actual rename. Both known
        # paths are considered, but deletion still requires the original inode.
        for path in ((staging, destination) if publication_attempted else (staging,)):
            try:
                _cleanup(path, destination.parent, parent_bindings, owned_identity)
            except BaseException as cleanup_error:
                error.add_note(f'owned cleanup could not complete for {path}: {cleanup_error}')
        raise


def acquire_official(destination: Path, *, open_url=None) -> dict:
    """Acquire only OFFICIAL_URL using OFFICIAL_SPEC; close the response always."""
    destination, _ = _destination(destination)
    _provenance()
    opener = urllib.request.urlopen if open_url is None else open_url
    with opener(OFFICIAL_URL, timeout=30) as response:
        return install_archive(response, destination, spec=OFFICIAL_SPEC)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--acquire', action='store_true', help='Explicitly acquire the one pinned official archive')
    parser.add_argument('--destination', type=Path, required=True, help='New directory under an existing unlinked parent')
    args = parser.parse_args()
    if not args.acquire:
        parser.error('--acquire is required; no model has been requested')
    receipt = acquire_official(args.destination)
    print(json.dumps(receipt, indent=2, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
