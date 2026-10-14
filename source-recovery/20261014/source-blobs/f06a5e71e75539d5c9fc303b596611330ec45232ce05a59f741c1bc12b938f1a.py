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
import os
from pathlib import Path
import stat
import time
import uuid

HERE = Path(__file__).resolve().parent
REVISION = '28302224954ef050fe752d1628dd9bac4fc8c02b'
PROTOCOL_PATH = HERE / 'FIXED-PROTOCOL.json'
PROTOCOL_PIN = (3956, '072ad3099df7662ba905c3db83a2577c5cdf3818281bf8a119f8c4806763aa6e')
CODE_PINS_PATH = HERE / 'CODE-PINS.json'
CODE_PINS_PIN = (48580, 'f3f54ca17d21f247bf844eefa91b870b2a5fcaa4efe2b8350b5d81139a3e8c58')
RAW_METADATA_RELATIVE = 'benchmarks/jam-alt-pilot/metadata/metadata.jsonl'
METADATA_ROW_COUNT = 79
FIXED_TMP_SOURCE_PATHS = ('/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd/driver_candidate.py', '/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd/publisher_reference.py', '/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd/scorer_candidate.py')
DRIVER_RELATIVE = '/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd/driver_candidate.py'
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
    if relative in FIXED_TMP_SOURCE_PATHS:
        path = Path(relative)
        if root != Path('/workspaces/djai-engine') or path.resolve() != path:
            raise ValueError('Exact relocated source or canonical workspace differs.')
        _physical(path)
        return path
    fragment = Path(relative)
    if fragment.is_absolute() or any(x in ('.', '..') for x in relative.split('/')):
        raise ValueError('Fixed authority path escapes the original project.')
    path = root / fragment
    if path.resolve() != path or not path.is_relative_to(root):
        raise ValueError('Fixed authority path escapes through a physical alias.')
    return path


def _pin(value, *, allow_empty=False):
    size, sha = value
    if (type(size) is not int or size < 0 or (size == 0 and not allow_empty) or size > 2 * 1024**3
            or not isinstance(sha, str) or len(sha) != 64
            or any(x not in '0123456789abcdef' for x in sha)):
        raise ValueError('Original authority byte/SHA pin is malformed.')
    return size, sha


def _verify(path, expected, *, buffer=False, allow_empty=False, buffer_limit=JSON_LIMIT):
    size, sha = _pin(expected, allow_empty=allow_empty)
    before = _physical(path)
    if before[2] != size: raise ValueError('Original source/metadata/code identity size changed.')
    if buffer and size > buffer_limit: raise ValueError('Protocol/code JSON exceeds its bounded limit.')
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
        'clock_metadata_reference': {k: authorities[str(root / 'benchmarks/jam-alt-pilot/prepared.json')][k]
                                     for k in ('path', 'bytes', 'sha256')},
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
    """Load the queued derivative and unchanged parser/scorer; old17 remains historical."""
    codes, code_row = _json_authority(CODE_PINS_PATH, CODE_PINS_PIN)
    if codes.get('publisher_reference_status') != 'earned_actual_publisher20_green':
        raise ValueError('Publisher20 reference source epoch is required; default activation refused.')
    root = _DRIVER_ROOT.get()
    if root is None: raise ValueError('Deferred driver requires an admitted original project root.')

    if codes.get('word_driver_status') != 'reviewed_queued_pair_derivative_not_original_word17_body':
        raise ValueError('Current word-driver software qualification is required.')
    prerequisite = codes.get('word_driver_prerequisite', {})
    expected_driver = {'path': DRIVER_RELATIVE, **codes['files'][DRIVER_RELATIVE]}
    historical_driver = prerequisite.get('historical_driver_reference')
    if (prerequisite.get('driver_reference') != expected_driver
            or not isinstance(historical_driver, dict)
            or set(historical_driver) != {'path', 'bytes', 'sha256'}
            or historical_driver.get('path') != 'development/jamalt-current-word-summary-owner-successor/driver_candidate.py'
            or (expected_driver['bytes'], expected_driver['sha256']) !=
                (29846, 'd436e68c0efb075f76d482c8d8c42201a43a9a592ca79c760ec68920717eb9a0')):
        raise ValueError('Queued callable differs from its explicitly declared derivative body.')
    historical_path = _confined(root, historical_driver['path'])
    historical_row, _ = _verify(historical_path,
        (historical_driver['bytes'], historical_driver['sha256']))
    declared = prerequisite.get('qualification_reference', {})
    if set(declared) != {'path', 'bytes', 'sha256'}:
        raise ValueError('Current word-driver qualification reference is malformed.')
    qualification_path = _confined(root, declared['path'])
    qualification_row, qualification_raw = _verify(qualification_path,
        (declared['bytes'], declared['sha256']), buffer=True, buffer_limit=512*1024)
    qualified = json.loads(qualification_raw.decode('utf-8'))
    if (qualified.get('schema') != 'jamalt-valid-fade-seventeen-controls-actual-independent-qualification-v1'
            or qualified.get('status') != 'qualified_actual_seventeen_software_controls'
            or qualified.get('counts') != {'passed': 17, 'failed': 0, 'errors': 0, 'skipped': 0}
            or qualified.get('driver_reference') != historical_driver
            or qualified.get('natural_activation') is not False
            or qualified.get('merge_clearance') is not False):
        raise ValueError('Current word-driver software qualification scope/source differs.')

    selected = {}
    parent = Path(DRIVER_RELATIVE).parent.as_posix()
    for name in ('driver_candidate.py', 'publisher_reference.py', 'scorer_candidate.py'):
        relative = parent + '/' + name
        path = _confined(root, relative)
        expected = codes['files'][relative]
        row, _ = _verify(path, (expected['bytes'], expected['sha256']))
        selected[str(path)] = row
    path = _confined(root, DRIVER_RELATIVE)
    spec = importlib.util.spec_from_file_location('_jam_admitted_driver_' + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after_codes, after_code_row = _json_authority(CODE_PINS_PATH, CODE_PINS_PIN)
    if after_codes != codes or after_code_row != code_row:
        raise ValueError('Original default source inventory changed during loading.')
    for name, expected in selected.items():
        after, _ = _verify(Path(name), (expected['bytes'], expected['sha256']))
        if after != expected:
            raise ValueError('Original publisher20 code changed during default loading.')
    after_qualification, _ = _verify(qualification_path,
        (declared['bytes'], declared['sha256']), buffer_limit=512*1024)
    if after_qualification != qualification_row:
        raise ValueError('Original word-driver qualification changed during default loading.')
    if _verify(historical_path, (historical_driver['bytes'], historical_driver['sha256']))[0] != historical_row:
        raise ValueError('Original historical driver changed during relocated loading.')
    return module



def _owned_tree(folder):
    root = _physical(folder, directory=True)
    entries = {}
    for base, directories, files in os.walk(folder, followlinks=False,
            onerror=lambda error: (_ for _ in ()).throw(error)):
        for name in sorted([*directories, *files]):
            path = Path(base) / name
            item = path.lstat()
            directory = stat.S_ISDIR(item.st_mode)
            physical = _physical(path, directory=directory)
            entries[str(path)] = {'directory': directory, 'physical': physical[:2] + [physical[5]]}
    return {'root': root[:2] + [root[5]], 'entries': entries}


def _context_launch_buffer(context):
    if context._launch is None: return _canonical(None)
    path, identity, launch = context._launch
    return _canonical({'path': str(path), 'sha256': identity, 'launch': launch})


def _budget_tuple(context):
    budget = context._budget
    if budget is None: return None
    return (budget, budget.deadline, budget.memory_mib, budget.reserve_render,
            budget.reserve_baseline, budget.clock, budget.supervisor_guard)


def _capture_context_leaves(context):
    """Retain every declared context leaf before any launcher observer.

    Expected SHA/declared sizes come from the producer's original closure and
    launch buffers. Legacy launch runtime rows declare SHA only; their original
    physical size is observed before callbacks and verified against that SHA.
    No digest from a later callback becomes an expected identity.
    """
    pending = {}
    def add(path, sha, size=None):
        path = str(path)
        row = {'path': path, 'sha256': sha, 'bytes': size}
        previous = pending.get(path)
        if previous is not None:
            if previous['sha256'] != sha or (previous['bytes'] is not None
                    and size is not None and previous['bytes'] != size):
                raise ValueError('Original context repeats contradictory dependency identities.')
            if previous['bytes'] is None: previous['bytes'] = size
        else:
            pending[path] = row
    for closure in context._closures:
        for row in closure['dependencies']:
            add(row['path'], row['sha256'], row['bytes'])
    source_membership = None
    if context._launch is not None:
        launch_path, launch_sha, launch = context._launch
        add(launch_path, launch_sha)
        execution = launch['execution']
        for row in execution['source_identities']:
            add(row['path'], row['sha256'], row['size'])
        implementation = execution['implementation']
        inventory = implementation['source_inventory']
        for row in inventory:
            add(row['path'], row['sha256'])
            add(row['archive_path'], row['sha256'])
        add(implementation['controller_path'], implementation['controller_sha256'])
        add(implementation['controller_archive'], implementation['controller_sha256'])
        for key in ('python', 'supervisor_python', 'ffmpeg', 'ffprobe'):
            add(implementation[key + '_path'], implementation[key + '_sha256'])
        # This is the same original implementation membership requirement as
        # the genuine context verifier; keep it after the last caller clock too.
        from djai.audio import ROOT
        source_membership = {'folder': str(ROOT / 'src' / 'djai'),
                             'paths': sorted(row['path'] for row in inventory)}
        if sorted(str(path.resolve()) for path in Path(source_membership['folder']).glob('*.py')) != source_membership['paths']:
            raise ValueError('Original implementation membership changed before observers.')
    retained = {}
    for name, declared in pending.items():
        physical = _physical(Path(name))
        size = physical[2] if declared['bytes'] is None else declared['bytes']
        row, _ = _verify(Path(name), (size, declared['sha256']), allow_empty=True)
        if row['physical'] != physical:
            raise ValueError('Original context leaf changed at producer return.')
        retained[name] = row
    return {'files': retained, 'source_membership': source_membership}


def _proof_context_leaves(retained):
    """Pure final full-byte proof; no context clock or supervisor invocation."""
    membership = retained['source_membership']
    if membership is not None:
        if sorted(str(path.resolve()) for path in Path(membership['folder']).glob('*.py')) != membership['paths']:
            raise ValueError('Original implementation membership changed after observers.')
    for name, expected in retained['files'].items():
        row, _ = _verify(Path(name), (expected['bytes'], expected['sha256']), allow_empty=True)
        if row != expected:
            raise ValueError('Original external/context leaf changed after its last callback.')
    if membership is not None:
        if sorted(str(path.resolve()) for path in Path(membership['folder']).glob('*.py')) != membership['paths']:
            raise ValueError('Original implementation membership changed during pure leaf proof.')


def _capture_produced(result, output_root, context):
    """One trusted producer-return boundary, before any launcher observers."""
    frozen = json.loads(_canonical(result))
    folder = Path(output_root).absolute()
    summary = Path(frozen['summary_path'])
    if summary != folder / 'summary.json':
        raise ValueError('Original produced summary escaped the fresh owned output root.')
    tree = _owned_tree(folder)
    files = {}
    for name, entry in tree['entries'].items():
        if entry['directory']: continue
        path = Path(name); physical = _physical(path)
        digest = hashlib.sha256(); count = 0
        with path.open('rb') as stream:
            while True:
                block = stream.read(min(1024**2, physical[2] + 1 - count))
                if not block: break
                count += len(block)
                if count > physical[2]: raise ValueError('Owned produced file grew at its original boundary.')
                digest.update(block)
        row, _ = _verify(path, (physical[2], digest.hexdigest()), allow_empty=True)
        if count != physical[2] or row['physical'] != physical:
            raise ValueError('Owned produced authority changed before observers.')
        files[name] = row
    # The runner binds intended indent2 platform-newline serialization before
    # publication. Reconstruct that original intended buffer from its returned
    # dictionary; never bless a different summary after a late observer.
    raw = json.dumps(frozen, ensure_ascii=False, allow_nan=False, indent=2).replace('\n', os.linesep).encode('utf-8')
    expected = (len(raw), hashlib.sha256(raw).hexdigest())
    summary_row, _ = _verify(summary, expected)
    if files.get(str(summary)) != summary_row:
        raise ValueError('Original returned result differs from its intended saved summary.')
    for label, reference in frozen.get('prediction_references', {}).items():
        path = Path(reference['path'])
        if path != folder / 'predictions' / (label + '.json'):
            raise ValueError('Original prediction escaped its owned output root.')
        row, payload = _verify(path, (reference['bytes'], reference['sha256']),
                               buffer=True, buffer_limit=16*1024**2)
        prediction = json.loads(payload.decode('utf-8'),
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
        if (files.get(str(path)) != row or prediction['label'] != label
                or hashlib.sha256(_canonical(prediction['plan'])).hexdigest() != prediction['plan_sha256']):
            raise ValueError('Original prediction/plan authority changed before observers.')
        rendered = prediction['rendered']; render_path = Path(rendered['path'])
        if not render_path.is_relative_to(folder / 'renders' / label):
            raise ValueError('Original rendered authority escaped its owned root.')
        if files.get(str(render_path), {}).get('sha256') != rendered['output_sha256']:
            raise ValueError('Original rendered output differs from its frozen prediction.')
    if _owned_tree(folder) != tree:
        raise ValueError('Original fresh output membership changed at producer return.')
    return {'folder': str(folder), 'tree': tree, 'files': files,
            'summary_row': summary_row, 'result_buffer': _canonical(frozen),
            'context_closures_buffer': _canonical(context._closures),
            'context_launch_buffer': _context_launch_buffer(context), 'budget_tuple': _budget_tuple(context),
            'context_leaves': _capture_context_leaves(context)}


def _proof_produced(produced, result, context):
    if (_canonical(result) != produced['result_buffer']
            or _canonical(context._closures) != produced['context_closures_buffer']
            or _context_launch_buffer(context) != produced['context_launch_buffer']
            or _budget_tuple(context) != produced['budget_tuple']):
        raise ValueError('Original producer result/context dependency closure was rebased.')
    folder = Path(produced['folder'])
    if _owned_tree(folder) != produced['tree']:
        raise ValueError('Original produced output membership/ownership changed.')
    for name, expected in produced['files'].items():
        row, _ = _verify(Path(name), (expected['bytes'], expected['sha256']), allow_empty=True)
        if row != expected: raise ValueError('Original produced file authority changed.')
    if _owned_tree(folder) != produced['tree']:
        raise ValueError('Original produced output membership changed during full proof.')
    _proof_context_leaves(produced['context_leaves'])
    if (_canonical(context._closures) != produced['context_closures_buffer']
            or _context_launch_buffer(context) != produced['context_launch_buffer']):
        raise ValueError('Original context authority buffer changed during pure terminal proof.')


def _retract_summary(produced, frozen_result, error):
    """Withdraw owned complete journal independently of fallible failure writes."""
    from djai.jobs import WorkerResourceError
    failed = deepcopy(frozen_result)
    failed.update(status='incomplete' if isinstance(error, WorkerResourceError) else 'failed',
        evaluated_transitions=0, scores={}, error={'type': type(error).__name__, 'message': str(error)[:2000]})
    path = Path(frozen_result['summary_path'])
    original = produced['summary_row']
    try:
        current = _physical(path)
        if (current[:2] != original['physical'][:2] or current[5] != original['physical'][5]
                or path != Path(produced['folder']) / 'summary.json'):
            raise ValueError('Cannot retract a foreign replacement summary authority.')
        path.unlink()  # One owned same-inode file only, never a recursive delete.
    except Exception as secondary:
        failed['persistence_error'] = {'type': type(secondary).__name__, 'message': str(secondary)[:2000]}
        return failed
    try:
        raw = json.dumps(failed, ensure_ascii=False, allow_nan=False, indent=2).replace('\n', os.linesep).encode('utf-8')
        if len(raw) > 16*1024**2: raise ValueError('Failed journal exceeds original16MiB bound.')
        with path.open('xb') as stream: stream.write(raw)
        _verify(path, (len(raw), hashlib.sha256(raw).hexdigest()))
    except Exception as secondary:
        failed['persistence_error'] = {'type': type(secondary).__name__, 'message': str(secondary)[:2000]}
    return failed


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
    # The declared order-control driver returns incomplete without output files;
    # every real earned runner publication includes its owned summary_path.
    if result.get('status') == 'complete_technical_diagnostic' and 'summary_path' not in result:
        raise ValueError('Complete diagnostic omitted its original saved summary authority.')
    produced = _capture_produced(result, output_root, context) if 'summary_path' in result else None
    frozen_result = json.loads(_canonical(result))
    try:
        guard()
        # Include the last caller-clock cost. No caller observation follows
        # final dependency/input/output proof; private closure checking invokes
        # the original clock internally, so it precedes all final byte passes.
        proof_started = trusted_monotonic()
        observed = context.clock()
        if (isinstance(observed, bool) or not isinstance(observed, (int, float))
                or not math.isfinite(observed) or observed >= context.deadline):
            from djai.jobs import WorkerResourceError
            raise WorkerResourceError('Original whole diagnostic deadline expired.')
        if (context.started, context.deadline, context.memory_mib, context.available_floor_mib,
                context.clock, context._supervisor_guard) != original:
            raise ValueError('Original context changed at its terminal clock.')
        context._verify_dependencies_files()
        if (context.started, context.deadline, context.memory_mib, context.available_floor_mib,
                context.clock, context._supervisor_guard) != original:
            raise ValueError('Original context changed during dependency observations.')
        _recheck(original_admission)
        if produced is not None: _proof_produced(produced, result, context)
        if _canonical(admitted) != admitted_buffer:
            raise ValueError('Original admitted descriptor/authority buffer was rebased.')
        elapsed = trusted_monotonic() - proof_started
        if not math.isfinite(elapsed) or elapsed < 0 or observed + elapsed >= original[1]:
            from djai.jobs import WorkerResourceError
            raise WorkerResourceError('Terminal caller-clock/proof cost exhausted the original deadline.')
        return result
    except Exception as error:
        if produced is None: raise
        return _retract_summary(produced, frozen_result, error)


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
