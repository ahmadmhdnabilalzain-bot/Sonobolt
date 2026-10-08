"""Fixed publisher-pair physical admission and caller-context delegation.

No acquisition/decoding/model selection. Raw reference content remains unopened
until the separately earned runner's two predictions. Authentic CLI is a stub.
"""
import argparse
from copy import deepcopy
from contextvars import ContextVar
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import stat
import time
import uuid

HERE = Path(__file__).resolve().parent
REVISION = '28302224954ef050fe752d1628dd9bac4fc8c02b'
PROTOCOL_PATH = HERE / 'FIXED-PROTOCOL.json'
PROTOCOL_PIN = (3956, '072ad3099df7662ba905c3db83a2577c5cdf3818281bf8a119f8c4806763aa6e')
CODE_PINS_PATH = HERE / 'CODE-PINS.json'
CODE_PINS_PIN = (3849, 'd73ccda00afc0d005ea09c330c1e32642723b21445a821b96219954a0bc5569e')
RAW_METADATA_RELATIVE = 'benchmarks/jam-alt-pilot/metadata/metadata.jsonl'
METADATA_ROW_COUNT = 79
DRIVER_RELATIVE = 'development/jam-alt-publisher-reference-candidate/driver_candidate.py'
SOURCE_RELATIVES = (
    'benchmarks/jam-alt-pilot/original/Rxbyn_-_Bad_Side.mp3',
    'benchmarks/jam-alt-pilot/original/CHRISTMAS_AVEC_TOI_-_imfreshyourepretty.mp3')
METADATA_RELATIVES = (
    'benchmarks/jam-alt-pilot/prepared.json',
    'benchmarks/jam-alt-pilot/replacement-selection-frozen.json',
    RAW_METADATA_RELATIVE,
    'benchmarks/jam-alt-pilot/metadata/original-song-data-LICENSE.txt')
JSON_LIMIT = 512 * 1024
_DRIVER_ROOT = ContextVar('_jam_admitted_driver_root', default=None)


def _physical(path, *, directory=False):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Authority needs an absolute original physical path without aliases.')
    ancestors = []
    for part in [*reversed(path.parents), path]:
        item = part.lstat()
        if stat.S_ISLNK(item.st_mode) or getattr(item, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Authority ancestor contains a link or alias.')
        if part != path:
            if not stat.S_ISDIR(item.st_mode):
                raise ValueError('Authority ancestor is not an original physical directory.')
            ancestors.append([str(part), item.st_dev, item.st_ino])
    item = path.lstat()
    if directory:
        if not stat.S_ISDIR(item.st_mode): raise ValueError('Project root needs a physical directory.')
    elif not stat.S_ISREG(item.st_mode) or item.st_nlink != 1:
        raise ValueError('Authority needs a single-link physical regular file.')
    return [item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns, ancestors]


def _confined(root, relative):
    if not isinstance(relative, str) or not relative or '\\' in relative:
        raise ValueError('Fixed relative authority path is malformed.')
    fragment = Path(relative)
    if fragment.is_absolute() or any(x in ('.', '..') for x in relative.split('/')):
        raise ValueError('Fixed authority path escapes the original project.')
    path = root / fragment
    if path.resolve() != path or not path.is_relative_to(root):
        raise ValueError('Fixed authority path escapes through a physical alias.')
    return path


def _pin(value):
    size, sha = value
    if (type(size) is not int or size <= 0 or size > 2 * 1024**3
            or not isinstance(sha, str) or len(sha) != 64
            or any(x not in '0123456789abcdef' for x in sha)):
        raise ValueError('Original authority byte/SHA pin is malformed.')
    return size, sha


def _verify(path, expected, *, buffer=False):
    size, sha = _pin(expected)
    before = _physical(path)
    if before[2] != size: raise ValueError('Original source/metadata/code identity size changed.')
    if buffer and size > JSON_LIMIT: raise ValueError('Protocol/code JSON exceeds its bounded limit.')
    digest = hashlib.sha256(); count = 0; blocks = []
    with path.open('rb') as stream:
        while True:
            block = stream.read(min(1024**2, size + 1 - count))
            if not block: break
            count += len(block)
            if count > size: raise ValueError('Original authority grew during verification.')
            digest.update(block)
            if buffer: blocks.append(block)
    if count != size or digest.hexdigest() != sha or _physical(path) != before:
        raise ValueError('Original source/metadata/code identity bytes changed.')
    row = {'path': str(path), 'bytes': size, 'sha256': sha, 'physical': before}
    return row, b''.join(blocks) if buffer else None


def _json_authority(path, pin):
    row, raw = _verify(path, pin, buffer=True)
    value = json.loads(raw.decode('utf-8'), parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    return value, row


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def _recheck(admitted):
    for path, expected in admitted['authorities'].items():
        row, _ = _verify(Path(path), (expected['bytes'], expected['sha256']))
        if row != expected: raise ValueError('Original physical authority changed after a callback.')
    raw = admitted['raw_reference']
    if 'path' in raw and _physical(Path(raw['path'])) != raw['physical']:
        raise ValueError('Original raw reference physical stamp changed before deferred admission.')


def admit_fixed_pair(project_root):
    """Verify media/provenance/code bytes; raw JSONL remains physical-only."""
    root = Path(project_root)
    root_stamp = _physical(root, directory=True)
    fixed, protocol_row = _json_authority(PROTOCOL_PATH, PROTOCOL_PIN)
    codes, code_row = _json_authority(CODE_PINS_PATH, CODE_PINS_PIN)
    if (fixed.get('schema_version') != 'jam-alt-fixed-transition-pair-v1'
            or fixed.get('publisher') != 'jamendolyrics/jam-alt'
            or fixed.get('publisher_revision') != REVISION
            or fixed.get('duration_seconds') != 60 or fixed.get('maximum_renders') != 2
            or fixed.get('allow_pair_substitution') is not False
            or fixed.get('limits') != {'seconds': 600, 'memory_mib': 3072, 'available_floor_mib': 256}
            or not isinstance(fixed.get('source_rows'), list) or len(fixed['source_rows']) != 2
            or tuple(x.get('path_relative_to_project') for x in fixed['source_rows']) != SOURCE_RELATIVES
            or set(fixed.get('retained_metadata', {})) != set(METADATA_RELATIVES)
            or fixed.get('references', {}).get('read_after_both_predictions_frozen') is not True):
        raise ValueError('Original fixed protocol/revision/source order changed.')
    authorities = {protocol_row['path']: protocol_row, code_row['path']: code_row}
    rows = []; mapping = []
    for source in fixed['source_rows']:
        license = source['license']
        if (license.get('family') != 'CC BY' or license.get('version') != '3.0'
                or license.get('url') != 'http://creativecommons.org/licenses/by/3.0/'
                or license.get('source_sha256') != source['sha256']
                or source['publisher_url'] != ('https://huggingface.co/datasets/jamendolyrics/jam-alt/resolve/'
                                             + REVISION + '/' + source['publisher_repository_path'])):
            raise ValueError('Original source/publisher notice binding changed.')
        duration = source['retained_duration_seconds']
        if isinstance(duration, bool) or not isinstance(duration, (float, int)) or not math.isfinite(duration) or duration <= 0:
            raise ValueError('Full original source clock is malformed.')
        path = _confined(root, source['path_relative_to_project'])
        row, _ = _verify(path, (source['bytes'], source['sha256']))
        authorities[str(path)] = row
        rows.append({key: row[key] for key in ('path', 'bytes', 'sha256')})
        repository_parts = source['publisher_repository_path'].split('/')
        if len(repository_parts) != 4 or repository_parts[0] != 'subsets' or repository_parts[2] != 'audio':
            raise ValueError('Fixed publisher source language/path binding changed.')
        mapping.append({'id': source['id'], 'publisher_repository_path': source['publisher_repository_path'],
            'artist': source['artist'], 'title': source['title'], 'language': repository_parts[1],
            'source_sha256': source['sha256'], 'duration_seconds': duration,
            'license': {key: license[key] for key in ('family', 'version', 'url')}})
    raw_reference = None
    for relative, expected in fixed['retained_metadata'].items():
        path = _confined(root, relative)
        if relative == RAW_METADATA_RELATIVE:
            size, sha = _pin((expected['bytes'], expected['sha256']))
            physical = _physical(path)
            if physical[2] != size: raise ValueError('Raw reference metadata size changed.')
            raw_reference = {'path': str(path), 'bytes': size, 'sha256': sha,
                             'physical': physical, 'hash_verified': False}
        else:
            row, _ = _verify(path, (expected['bytes'], expected['sha256']))
            authorities[str(path)] = row
    if not isinstance(codes.get('files'), dict) or DRIVER_RELATIVE not in codes['files']:
        raise ValueError('Original code authority inventory is incomplete.')
    for relative, expected in codes['files'].items():
        path = _confined(root, relative)
        row, _ = _verify(path, (expected['bytes'], expected['sha256']))
        authorities[str(path)] = row
    descriptor = {'schema_version': 'jam-alt-publisher-reference-v1', 'publisher_revision': REVISION,
        'metadata_reference': {k: raw_reference[k] for k in ('path', 'bytes', 'sha256')},
        'metadata_row_count': METADATA_ROW_COUNT, 'mapping_policy': 'jam-alt-full-ordered-line-envelopes-v1',
        'sources': mapping, 'scope': {'annotation_unit': 'lyric_line_envelope', 'unannotated_time': 'unknown',
            'development_reuse': True, 'pretraining_overlap': 'unknown', 'population_acceptance': False, 'arabic': False}}
    result = {'status': 'admitted_fixed_originals_raw_reference_deferred',
        'protocol': {'schema_version': 'jam-alt-transition-protocol-v1', 'source_rows': rows,
            'duration_seconds': 60, 'maximum_renders': 2, 'allow_pair_substitution': False,
            'limits': deepcopy(fixed['limits']), 'reference': descriptor},
        'authorities': authorities, 'raw_reference': raw_reference}
    _recheck(result)
    # Directory size/times can change when independent new files are created;
    # original directory physical ownership still must remain the same.
    current = _physical(root, directory=True)
    if current[:2] != root_stamp[:2] or current[5] != root_stamp[5]:
        raise ValueError('Original project root/ancestor identity changed.')
    return result


def _driver():
    """Fail closed until the separate deferred parser/runner source epoch earns GREEN."""
    codes, _ = _json_authority(CODE_PINS_PATH, CODE_PINS_PIN)
    if codes.get('publisher_reference_status') != 'earned_actual_publisher10_green':
        raise ValueError('Publisher reference source epoch is pending GREEN; authentic activation refused.')
    root = _DRIVER_ROOT.get()
    if root is None: raise ValueError('Deferred driver requires an admitted original project root.')
    path = _confined(root, DRIVER_RELATIVE)
    expected = codes['files'][DRIVER_RELATIVE]
    before, _ = _verify(path, (expected['bytes'], expected['sha256']))
    spec = importlib.util.spec_from_file_location('_jam_admitted_driver_' + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after, _ = _verify(path, (expected['bytes'], expected['sha256']))
    if after != before: raise ValueError('Deferred driver code changed during loading.')
    return module


def launch(project_root, output_root, *, execution_context):
    """Guard/preflight/guard before lazy import; retain original context/defaults."""
    from djai.mix_execution import ExecutionContext
    if not isinstance(execution_context, ExecutionContext):
        raise ValueError('The original supervised ExecutionContext is required.')
    context = execution_context
    trusted_monotonic = time.monotonic
    original = (context.started, context.deadline, context.memory_mib, context.available_floor_mib,
                context.clock, context._supervisor_guard)
    def guard():
        if (context.started, context.deadline, context.memory_mib, context.available_floor_mib,
                context.clock, context._supervisor_guard) != original:
            raise ValueError('Original execution context/deadline was rebased.')
        if context.deadline > context.started + 600 or context.memory_mib != 3072 or context.available_floor_mib != 256:
            raise ValueError('Original execution context limits changed.')
        context.guard()
        if (context.started, context.deadline, context.memory_mib, context.available_floor_mib,
                context.clock, context._supervisor_guard) != original:
            raise ValueError('Original execution context changed in a supervisor callback.')
    guard()
    admitted = admit_fixed_pair(project_root)
    admitted_buffer = _canonical(admitted)
    original_admission = json.loads(admitted_buffer)
    guard()
    _recheck(original_admission)
    token = _DRIVER_ROOT.set(Path(project_root))
    try:
        module = _driver()
    finally:
        _DRIVER_ROOT.reset(token)
    guard()
    _recheck(original_admission)
    result = module.run_pair(deepcopy(original_admission['protocol']), output_root,
                             execution_context=context)
    guard()
    # The last caller clock runs before full authority proof; no observer may
    # mutate source/reference/code after the terminal proof.
    observed = context.clock()
    if (isinstance(observed, bool) or not isinstance(observed, (int, float))
            or not math.isfinite(observed) or observed >= context.deadline):
        from djai.jobs import WorkerResourceError
        raise WorkerResourceError('Original whole diagnostic deadline expired.')
    if (context.started, context.deadline, context.memory_mib, context.available_floor_mib,
            context.clock, context._supervisor_guard) != original:
        raise ValueError('Original context changed at its terminal clock.')
    proof_started = trusted_monotonic()
    _recheck(original_admission)
    if _canonical(admitted) != admitted_buffer:
        raise ValueError('Original admitted descriptor/authority buffer was rebased.')
    if observed + (trusted_monotonic() - proof_started) >= original[1]:
        from djai.jobs import WorkerResourceError
        raise WorkerResourceError('Terminal authority proof exhausted the original deadline.')
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--project-root', type=Path)
    parser.add_argument('--output-root', type=Path)
    args = parser.parse_args(argv)
    if not args.run:
        parser.error('--run requires an original enclosing supervised execution context.')
    raise NotImplementedError('The guarded authentic command route is not implemented.')


if __name__ == '__main__':
    main()
