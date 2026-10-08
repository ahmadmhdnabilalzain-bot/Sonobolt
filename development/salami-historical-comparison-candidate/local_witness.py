"""Standard-library local original-file witnesses; never import DJAI/numerics."""
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import stat

LIMIT = 2 * 1024 * 1024
PACKET_SCHEMA = 'djai.historical-structure-packet.v1'
WITNESS_SCHEMA = 'djai.historical-local-witness.v1'


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON authority key.')
        result[key] = value
    return result


def _decode(data):
    try:
        return json.loads(data, object_pairs_hook=_pairs,
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite JSON authority.')))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('Invalid JSON authority.') from exc


def _stamp(details):
    return {key: getattr(details, 'st_' + key) for key in
            ('dev', 'ino', 'mode', 'nlink', 'size', 'mtime_ns', 'ctime_ns')}


def _physical(path):
    path = Path(os.path.abspath(path))
    for item in (path, *path.parents):
        details = item.lstat()
        wanted = stat.S_ISREG(details.st_mode) if item == path else stat.S_ISDIR(details.st_mode)
        if not wanted or stat.S_ISLNK(details.st_mode) or getattr(details, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Authority path is linked, reparse, or nonregular.')
        if item == path and details.st_nlink != 1:
            raise ValueError('Authority file has aliases.')
    return path, path.lstat()


def _identity(path, expected=None):
    try:
        path, before = _physical(path)
        if expected is not None and (before.st_size != expected.get('bytes')
                or ('stamp' in expected and _stamp(before) != expected['stamp'])):
            raise ValueError('Original authority size or physical identity changed before hashing.')
        digest = hashlib.sha256(); size = 0
        with path.open('rb') as stream:
            if _stamp(os.fstat(stream.fileno())) != _stamp(before):
                raise ValueError('Authority changed before read.')
            while block := stream.read(64 * 1024):
                size += len(block)
                if size > before.st_size:
                    raise ValueError('Authority grew during read.')
                digest.update(block)
            if _stamp(os.fstat(stream.fileno())) != _stamp(before):
                raise ValueError('Authority changed during read.')
        _, after = _physical(path)
        if size != before.st_size or _stamp(after) != _stamp(before):
            raise ValueError('Authority changed after read.')
        result = {'path': str(path), 'bytes': size, 'sha256': digest.hexdigest(), 'stamp': _stamp(before)}
        if expected is not None:
            if result['bytes'] != expected.get('bytes') or result['sha256'] != expected.get('sha256'):
                raise ValueError('Original authority bytes changed.')
            if 'stamp' in expected and result['stamp'] != expected['stamp']:
                raise ValueError('Original authority physical identity changed.')
        return result
    except (OSError, KeyError, TypeError) as exc:
        raise ValueError('Original authority is unavailable or malformed.') from exc


def _read(path, expected_sha256=None):
    before = _identity(path)
    if before['bytes'] > LIMIT:
        raise ValueError('JSON authority exceeds bounded buffer.')
    with Path(path).open('rb') as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT or _hash(data) != before['sha256']:
        raise ValueError('JSON authority changed or exceeds bound.')
    _identity(path, before)
    if expected_sha256 is not None and before['sha256'] != expected_sha256:
        raise ValueError('JSON authority differs from original supplied digest.')
    return _decode(data), before


def _valid_meta(row):
    if not isinstance(row, dict) or not isinstance(row.get('path'), str) or not row['path']:
        raise ValueError('Missing original authority path.')
    if type(row.get('bytes')) is not int or row['bytes'] < 0:
        raise ValueError('Invalid original authority byte count.')
    digest = row.get('sha256')
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
        raise ValueError('Invalid original SHA256.')
    return row


def _embedded(row):
    _valid_meta(row)
    if row['bytes'] > 1024 * 1024 or not isinstance(row.get('data_b64'), str) or len(row['data_b64']) > 1400000:
        raise ValueError('Embedded metadata is unavailable or over bound.')
    try:
        raw = base64.b64decode(row['data_b64'], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError('Invalid embedded original buffer.') from exc
    if len(raw) != row['bytes'] or _hash(raw) != row['sha256']:
        raise ValueError('Embedded buffer differs from original digest.')
    return raw


def _associated(packet, witness):
    if not isinstance(packet, dict) or packet.get('schema_version') != PACKET_SCHEMA or packet.get('source_bytes_included') is not False or packet.get('scope') != 'historical_metadata_comparison':
        raise ValueError('Expected historical metadata-only packet.')
    if not isinstance(witness, dict) or witness.get('schema_version') != WITNESS_SCHEMA or witness.get('status') != 'preflight_verified':
        raise ValueError('Expected original local preflight witness.')
    originals = witness.get('originals')
    if not isinstance(originals, list) or not originals:
        raise ValueError('Missing original witness authorities.')
    lookup = {}
    for row in originals:
        _valid_meta(row)
        if row['path'] in lookup:
            raise ValueError('Duplicate original authority.')
        lookup[row['path']] = row
    samples = packet.get('samples')
    if not isinstance(samples, list) or not samples or len(samples) > 20:
        raise ValueError('Invalid historical sample list.')
    ids = set(); prediction_ids = set(); expected = []
    for sample in samples:
        if not isinstance(sample, dict) or not isinstance(sample.get('reference_id'), str) or not sample['reference_id'] or sample['reference_id'] in ids:
            raise ValueError('Invalid or duplicate reference identity.')
        ids.add(sample['reference_id'])
        source = _valid_meta(sample.get('source'))
        if 'data_b64' in source:
            raise ValueError('Source media must not be embedded.')
        manifest = _decode(_embedded(sample.get('manifest')))
        if not isinstance(manifest, dict) or manifest.get('path') != source['path'] or manifest.get('sha256') != source['sha256'] or manifest.get('bytes') != source['bytes']:
            raise ValueError('Original source/manifest association mismatch.')
        annotations = sample.get('annotations'); declared = manifest.get('annotations')
        if not isinstance(annotations, list) or not annotations or not isinstance(declared, list) or len(annotations) != len(declared):
            raise ValueError('Missing independent annotation authorities.')
        seen = set()
        for item, ref in zip(annotations, declared):
            _embedded(item)
            if type(item.get('annotator')) is not int or item['annotator'] < 1 or not isinstance(ref, dict) or item.get('annotator') in seen or item.get('annotator') != ref.get('annotator') or item['path'] != ref.get('path') or item['sha256'] != ref.get('sha256'):
                raise ValueError('Original annotation pairing mismatch.')
            seen.add(item['annotator'])
        predictions = sample.get('predictions')
        if not isinstance(predictions, list) or not predictions or len(predictions) > 20:
            raise ValueError('Missing historical predictions.')
        for pred in predictions:
            _embedded(pred)
            pid = pred.get('prediction_id')
            if not isinstance(pid, str) or not pid or pid in prediction_ids:
                raise ValueError('Invalid or duplicate prediction identity.')
            prediction_ids.add(pid)
            data = _decode(_embedded(pred)); legacy = pred.get('legacy_producer')
            if not isinstance(data, dict) or data.get('status') != 'complete' or data.get('capability_status') != 'estimated' or data.get('source_sha256') != source['sha256']:
                raise ValueError('Prediction is not a complete source-bound historical estimate.')
            if not isinstance(legacy, dict) or legacy.get('status') != 'complete' or legacy.get('capability_status') != 'estimated':
                raise ValueError('Historical producer state is invalid.')
            duration = data.get('duration_seconds')
            if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
                raise ValueError('Invalid historical prediction duration.')
            for policy in ('guarded', 'raw'):
                expected.append((sample, manifest, pred, data, policy))
        required = [source, sample['manifest'], *annotations, *predictions]
        for row in required:
            original = lookup.get(row['path'])
            if original is None or any(original.get(key) != row.get(key) for key in ('bytes', 'sha256', 'role')):
                raise ValueError('Packet lacks the original local witness association.')
    return expected


def _reserve(path):
    path = Path(os.path.abspath(path))
    if os.path.lexists(path):
        raise ValueError('Choose a fresh output; previous results are preserved.')
    for ancestor in path.parents:
        details = ancestor.lstat()
        if not stat.S_ISDIR(details.st_mode) or getattr(details, 'st_file_attributes', 0) & 0x400 or stat.S_ISLNK(details.st_mode):
            raise ValueError('Output ancestor is linked or non-directory.')
    with path.open('xb') as stream:
        details = os.fstat(stream.fileno())
    return path, (details.st_dev, details.st_ino)


def _owned(path, ownership):
    details = path.lstat()
    return stat.S_ISREG(details.st_mode) and not stat.S_ISLNK(details.st_mode) and details.st_nlink == 1 and (details.st_dev, details.st_ino) == ownership


def _remove(path, ownership):
    try:
        if _owned(path, ownership):
            path.unlink()
    except OSError:
        pass


def _write(path, record):
    data = _json(record)
    if len(data) > LIMIT:
        raise ValueError('Published diagnostic exceeds JSON bound.')
    with path.open('r+b') as stream:
        stream.write(data); stream.truncate(); stream.flush(); os.fsync(stream.fileno())


def _saved(path, ownership, intended):
    if not _owned(path, ownership):
        raise ValueError('Published output ownership changed.')
    record, identity = _read(path)
    if _json(record) != intended:
        raise ValueError('Published output differs from immutable intended record.')
    return identity


def _originals(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError('Expected original file identities.')
    paths = set(); inodes = set(); result = []
    for row in rows:
        _valid_meta(row)
        current = _identity(row['path'], row)
        inode = (current['stamp']['dev'], current['stamp']['ino'])
        if current['path'] in paths or inode in inodes:
            raise ValueError('Original authority aliases or duplicates.')
        paths.add(current['path']); inodes.add(inode)
        current['role'] = row.get('role'); result.append(current)
    return result


def make_witness(packet_path, original_rows, output_path, *, code_paths=()):
    """Bind real original files and packet using only standard library."""
    packet, packet_id = _read(packet_path)
    rows = _originals(original_rows)
    code = []
    for path in code_paths:
        identity = _identity(path)
        identity['role'] = {'cloud_scorer.py': 'scorer_code', 'local_witness.py': 'witness_code'}.get(Path(path).name)
        if identity['role'] is None:
            raise ValueError('Unexpected witness/scorer code authority.')
        code.append(identity)
    if len(code) != 2 or {item['role'] for item in code} != {'scorer_code', 'witness_code'}:
        raise ValueError('Both original diagnostic source files must be bound.')
    record = {'schema_version': WITNESS_SCHEMA, 'status': 'preflight_verified',
              'packet_sha256': packet_id['sha256'], 'originals': rows, 'code': code,
              'scope': 'Original-host byte/stamp witness only; no audio decoding or producer acceptance.'}
    _associated(packet, record)
    intended = _json(record); path, ownership = _reserve(output_path)
    try:
        _write(path, record); saved = _saved(path, ownership, intended)
        _originals(rows)
        for item in code: _identity(item['path'], item)
        _identity(packet_path, packet_id); _identity(path, saved)
        return _decode(intended)
    except BaseException:
        _remove(path, ownership); raise


def _result(record, packet, witness, witness_hash, packet_hash):
    if not isinstance(record, dict) or record.get('status') != 'historical_metadata_comparison' or record.get('packet_sha256') != packet_hash or record.get('witness_sha256') != witness_hash:
        raise ValueError('Result belongs to another original witness or packet.')
    if any(record.get(key) is not False for key in ('source_read_in_cloud', 'current_producer_verified', 'local_postflight_verified')):
        raise ValueError('Result invents source execution or producer acceptance.')
    expected = _associated(packet, witness); actual = record.get('comparisons')
    if not isinstance(actual, list) or len(actual) != len(expected):
        raise ValueError('Incomplete historical comparison result.')
    for item, (sample, manifest, pred, data, policy) in zip(actual, expected):
        if not isinstance(item, dict) or any(item.get(key) != value for key, value in (
                ('reference_id', sample['reference_id']), ('prediction_id', pred['prediction_id']),
                ('source_sha256', sample['source']['sha256']), ('prediction_sha256', pred['sha256']), ('label_policy', policy))):
            raise ValueError('Comparison original identity or label policy changed.')
        if item.get('legacy_producer') != pred['legacy_producer']:
            raise ValueError('Historical producer scope changed.')
        results = item.get('results')
        if not isinstance(results, list) or len(results) != len(sample['annotations']):
            raise ValueError('Independent annotator results are incomplete.')
        for row, annotation in zip(results, sample['annotations']):
            if not isinstance(row, dict) or row.get('annotator') != annotation['annotator'] or row.get('reference_sha256') != annotation['sha256'] or not isinstance(row.get('scores'), dict) or not isinstance(row.get('occurrence_evaluation'), dict):
                raise ValueError('Independent annotator result identity changed.')


def _guard(record, api_pins, invocation, packet_hash, witness_hash):
    if not isinstance(record, dict) or record.get('status') != 'complete' or type(record.get('returncode')) is not int or record['returncode'] != 0 or record.get('source_inventory_unchanged') is not True:
        raise ValueError('Actual outer guard did not finish successfully with unchanged source.')
    keys = {'working_directory', 'path_flavor', 'scorer_path', 'packet_path', 'witness_path',
            'output_path', 'packet_sha256', 'witness_sha256'}
    if not isinstance(invocation, dict) or invocation.keys() != keys or any(not isinstance(v, str) or not v for v in invocation.values()):
        raise ValueError('Missing original controlled scoring invocation.')
    if invocation['packet_sha256'] != packet_hash or invocation['witness_sha256'] != witness_hash:
        raise ValueError('Scoring invocation belongs to another packet or witness.')
    flavor = invocation['path_flavor']
    if flavor not in {'windows', 'posix'}:
        raise ValueError('Unknown foreign invocation path flavor.')
    pure = PureWindowsPath if flavor == 'windows' else PurePosixPath
    cwd = pure(invocation['working_directory'])
    if not cwd.is_absolute() or '..' in cwd.parts:
        raise ValueError('Invocation working directory is not an original absolute path.')
    def normalized(value, *, absolute=False):
        path = pure(value)
        if '..' in path.parts or (absolute and not path.is_absolute()):
            raise ValueError('Invocation path is traversing or nonabsolute.')
        if not path.is_absolute(): path = cwd / path
        text = str(path)
        return text.casefold() if flavor == 'windows' else text
    expected_paths = [normalized(invocation[key], absolute=True) for key in
                      ('scorer_path', 'packet_path', 'witness_path', 'output_path')]
    if pure(invocation['scorer_path']).name != 'cloud_scorer.py':
        raise ValueError('Invocation does not name the actual scorer entry.')
    command = record.get('command')
    if not isinstance(command, list) or len(command) != 10 or any(not isinstance(x, str) or not x for x in command):
        raise ValueError('Outer guard lacks the complete supported scorer CLI invocation.')
    if command[1] != '-B' or command[6] != '--packet-sha256' or command[8] != '--witness-sha256':
        raise ValueError('Outer scorer argument vector differs from the supported CLI.')
    if [normalized(value) for value in command[2:6]] != expected_paths or command[7] != packet_hash or command[9] != witness_hash:
        raise ValueError('Outer guard belongs to another scorer packet, witness, output or input digest.')
    for field in ('source_hashes_at_launch', 'source_hashes_after'):
        mapping = record.get(field)
        if field == 'source_hashes_after' and mapping is None: continue
        if not isinstance(mapping, dict): raise ValueError('Missing guarded evaluator source identity.')
        for relative, expected in api_pins.items():
            values = [v for key, v in mapping.items() if isinstance(key, str) and key.replace('\\', '/').endswith('/' + relative)]
            if not values or any(v != expected for v in values):
                raise ValueError('Guarded evaluator source differs from original API pin.')


def postflight(witness_path, packet_path, result_path, guard_path, output_path, *,
               expected_witness_sha256, expected_packet_sha256, expected_result_sha256,
               expected_guard_sha256, publish=None):
    """Rehash every real original after cloud scoring; publish historical scope."""
    witness, wid = _read(witness_path, expected_witness_sha256)
    packet, pid = _read(packet_path, expected_packet_sha256)
    result, rid = _read(result_path, expected_result_sha256)
    guard, gid = _read(guard_path, expected_guard_sha256)
    if witness.get('packet_sha256') != pid['sha256']:
        raise ValueError('Witness belongs to another original packet.')
    _result(result, packet, witness, wid['sha256'], pid['sha256'])
    api_pins = result.get('api_pins')
    expected_api = {'src/djai/structure_evaluation.py': '9cf1014a1ebb3df5d762664192a6f4622ef1e974834240b831c42922e4c6c093',
                    'src/djai/evaluation.py': '8fd0e54a782b669c62d4cddc64aa14532585b5175f1a8ca7240d2ad039f1aa5f'}
    if api_pins != expected_api:
        raise ValueError('Result evaluator authority changed.')
    _guard(guard, expected_api, result.get('scoring_invocation'), pid['sha256'], wid['sha256'])
    original_buffer = _json({'originals': witness['originals'], 'code': witness.get('code', [])})
    def originals():
        authorities = _decode(original_buffer)
        _originals(authorities['originals'])
        for code in authorities['code']: _identity(code['path'], code)
    originals()
    record = {'schema_version': 'djai.historical-local-postflight.v1',
              'status': 'historical_metadata_comparison_witnessed', 'current_producer_verified': False,
              'source_read_in_cloud': False, 'local_postflight_verified': True,
              'result_sha256': rid['sha256'], 'witness_sha256': wid['sha256'],
              'packet_sha256': pid['sha256'], 'guard_sha256': gid['sha256'],
              'original_count': len(witness['originals']), 'api_pins': expected_api,
              'promotion_decision': 'No promotion: historical development metadata; edition/training/producer acceptance unresolved.'}
    intended = _json(record); path, ownership = _reserve(output_path)
    try:
        (publish or _write)(path, _decode(intended)); saved = _saved(path, ownership, intended)
        originals()
        for source, identity in ((witness_path, wid), (packet_path, pid), (result_path, rid), (guard_path, gid)):
            _identity(source, identity)
        _identity(path, saved)
        return _decode(intended)
    except BaseException:
        _remove(path, ownership); raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='operation', required=True)
    pre = commands.add_parser('preflight')
    pre.add_argument('packet', type=Path); pre.add_argument('originals', type=Path); pre.add_argument('output', type=Path)
    post = commands.add_parser('postflight')
    for name in ('witness', 'packet', 'result', 'guard', 'output'): post.add_argument(name, type=Path)
    for name in ('witness', 'packet', 'result', 'guard'): post.add_argument('--' + name + '-sha256', required=True)
    args = parser.parse_args(argv)
    if args.operation == 'preflight':
        data, identity = _read(args.originals)
        if not isinstance(data, dict) or data.get('schema_version') != 'djai.historical-originals.v1':
            raise ValueError('Expected exact original-host authority list.')
        # The supplied original-list file itself is retained through preflight completion.
        rows = list(data['originals']) + [dict(identity, role='original_authority_list')]
        return make_witness(args.packet, rows, args.output, code_paths=data.get('code_paths', []))
    return postflight(args.witness, args.packet, args.result, args.guard, args.output,
        expected_witness_sha256=args.witness_sha256, expected_packet_sha256=args.packet_sha256,
        expected_result_sha256=args.result_sha256, expected_guard_sha256=args.guard_sha256)


if __name__ == '__main__':
    main()
