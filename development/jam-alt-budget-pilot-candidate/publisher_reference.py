"""Deferred source-bound publisher JSONL admission, without media/model reads."""

import hashlib
from fractions import Fraction
import json
import math
from pathlib import Path
import stat

MAPPING_POLICY = 'jam-alt-full-ordered-line-envelopes-v1'
REVISION = '28302224954ef050fe752d1628dd9bac4fc8c02b'
LIMIT = 512 * 1024
SCOPE = {'annotation_unit': 'lyric_line_envelope', 'unannotated_time': 'unknown',
         'development_reuse': True, 'pretraining_overlap': 'unknown',
         'population_acceptance': False, 'arabic': False}


def _json(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')
    if len(raw) > LIMIT:
        raise ValueError('Publisher admission metadata exceeds its bounded budget.')
    return raw


def _sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1200:
        raise ValueError('Invalid finite publisher ' + label + '.')
    return value


def _stamp(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Original publisher metadata identity needs an absolute physical path.')
    for part in [*path.parents, path]:
        item = part.lstat()
        if stat.S_ISLNK(item.st_mode) or getattr(item, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Original publisher metadata identity contains a link.')
    item = path.stat()
    if not stat.S_ISREG(item.st_mode) or item.st_nlink != 1 or item.st_size > LIMIT:
        raise ValueError('Original publisher metadata needs one bounded regular file.')
    return (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)


def _read(path, expected=None):
    path = Path(path); before = _stamp(path)
    with path.open('rb') as stream:
        raw = stream.read(LIMIT + 1)
    identity = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    if (len(raw) > LIMIT or len(raw) != before[2] or _stamp(path) != before
            or expected is not None and identity != expected):
        raise ValueError('Original publisher metadata/code identity changed.')
    return raw, identity, before


def _reject_constant(value):
    raise ValueError('Nonfinite publisher JSON constant: ' + value)


def _clock_proof(expected, sources, geometry, mappings):
    """Relate original preparation and saved analysis clocks without an epsilon.

    The integer native count is inferred from a six-decimal analysis clock,
    not observed decoder output. Stored foreign paths remain provenance only.
    """
    if (not isinstance(expected, dict) or set(expected) != {'path', 'bytes', 'sha256'}
            or not isinstance(expected['path'], str) or type(expected['bytes']) is not int
            or not 1 <= expected['bytes'] <= LIMIT or not _sha(expected['sha256'])):
        raise ValueError('Invalid original clock metadata identity.')
    raw, identity, stamp = _read(expected['path'], expected)
    try:
        prepared = json.loads(raw.decode('utf-8'), parse_constant=_reject_constant)
        _json(prepared)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError('Invalid original clock metadata buffer.') from error
    items = prepared.get('items') if isinstance(prepared, dict) else None
    if not isinstance(items, list) or not items:
        raise ValueError('Missing original source clock preparation items.')
    result = []
    for source, clock, mapping in zip(sources, geometry, mappings):
        matches = [item for item in items if isinstance(item, dict)
            and isinstance(item.get('original'), dict)
            and item['original'].get('sha256') == source['sha256']]
        if len(matches) != 1:
            raise ValueError('Original source clock association is missing or ambiguous.')
        item = matches[0]
        canonical = item.get('canonical')
        if not isinstance(canonical, dict):
            raise ValueError('Missing original canonical source clock evidence.')
        for original in (item['original'], canonical.get('original')):
            if (not isinstance(original, dict) or original.get('sha256') != source['sha256']
                    or type(original.get('bytes')) is not int or original['bytes'] != source['bytes']):
                raise ValueError('Clock metadata differs from original source byte identity.')
        header = canonical.get('container_header')
        rate = clock.get('sample_rate_hz')
        native = _number(clock.get('duration_seconds'), 'analysis clock duration')
        retained = _number(mapping.get('duration_seconds'), 'retained clock duration')
        if (type(rate) is not int or rate <= 0 or not isinstance(header, dict)
                or type(header.get('sample_rate_hz')) is not int or header['sample_rate_hz'] != rate
                or _number(header.get('duration_seconds'), 'prepared native clock') != native
                or round(native, 6) != native):
            raise ValueError('Saved source clock/rate differs from original preparation evidence.')
        # Enumerate the rounding interval, then use the same six-decimal
        # round-trip as the actual analysis report. This does not accept a
        # nearby duration merely because its floating-point distance is small.
        center = Fraction(str(native))
        low = math.floor((center-Fraction(1, 2000000))*rate)-1
        high = math.ceil((center+Fraction(1, 2000000))*rate)+1
        if high-low > 8:
            raise ValueError('Source clock cannot uniquely identify an inferred native frame count.')
        frames = [value for value in range(max(1, low), high+1) if round(value/rate, 6) == native]
        if len(frames) != 1:
            raise ValueError('Source clock cannot uniquely identify an inferred native frame count.')
        native_frames = frames[0]
        retained_frames = canonical.get('canonical_frames')
        difference = canonical.get('decoded_minus_container_seconds')
        if (type(retained_frames) is not int or retained_frames <= 0
                or type(canonical.get('canonical_sample_rate_hz')) is not int
                or canonical['canonical_sample_rate_hz'] != 16000
                or retained_frames != (native_frames*16000+rate-1)//rate
                or retained_frames/16000 != retained
                or _number(canonical.get('decoded_duration_seconds'), 'retained decoded clock') != retained
                or _number(item.get('audio_duration_seconds'), 'retained item clock') != retained
                or type(difference) not in (int, float) or not math.isfinite(difference)
                or difference not in (retained-native, round(retained-native, 6))):
            raise ValueError('Original retained clock/frame geometry is not exact source quantization.')
        result.append({'source_sha256': source['sha256'],
            'analysis_duration_seconds': native, 'analysis_sample_rate_hz': rate,
            'retained_duration_seconds': retained, 'retained_frames': retained_frames,
            'retained_sample_rate_hz': 16000, 'inferred_native_frames': native_frames,
            'frame_evidence': 'inferred_from_rounded_clock_not_decoder_observed',
            'unknown_tail': {'start_seconds': min(native, retained),
                             'end_seconds': max(native, retained), 'status': 'unknown'}})
    return result, identity, stamp


def admit_reference(descriptor, *, source_rows, source_geometry):
    """Bind original JSONL bytes and all selected full-song line envelopes.

    Return {'reference': text-free scorer reference, 'provenance': immutable
    metadata/descriptor/source-mapping/code identities}. The connected caller
    may call only after both genuine predictions have been saved and verified.
    This helper performs no media read, selection, model work or network call.
    """
    descriptor_buffer, sources_buffer, geometry_buffer = (_json(value) for value in (descriptor, source_rows, source_geometry))
    declared, sources, geometry = (json.loads(value) for value in (descriptor_buffer, sources_buffer, geometry_buffer))
    code_path = Path(__file__).resolve()
    _, code_identity, code_stamp = _read(code_path)
    if (not isinstance(declared, dict) or declared.get('schema_version') != 'jam-alt-publisher-reference-v1'
            or declared.get('publisher_revision') != REVISION or declared.get('mapping_policy') != MAPPING_POLICY
            or declared.get('scope') != SCOPE or type(declared.get('metadata_row_count')) is not int
            or not 2 <= declared['metadata_row_count'] <= 79):
        raise ValueError('Invalid original publisher reference descriptor or mapping policy.')
    metadata = declared.get('metadata_reference')
    if (not isinstance(metadata, dict) or set(metadata) != {'path', 'bytes', 'sha256'}
            or not isinstance(metadata['path'], str) or type(metadata['bytes']) is not int
            or not 1 <= metadata['bytes'] <= LIMIT or not _sha(metadata['sha256'])):
        raise ValueError('Invalid original publisher metadata identity.')
    mappings = declared.get('sources')
    if (not isinstance(sources, list) or not isinstance(geometry, list) or not isinstance(mappings, list)
            or len(sources) != 2 or len(geometry) != 2 or len(mappings) != 2):
        raise ValueError('Exactly two original ordered source mappings and clocks are required.')
    original_hashes, ids = set(), set()
    for source, clock, mapping in zip(sources, geometry, mappings):
        if (not isinstance(source, dict) or set(source) != {'path', 'bytes', 'sha256'}
                or not isinstance(source['path'], str) or not Path(source['path']).is_absolute()
                or type(source['bytes']) is not int or source['bytes'] <= 0 or not _sha(source['sha256'])
                or source['sha256'] in original_hashes or not isinstance(clock, dict)
                or clock.get('source_sha256') != source['sha256'] or not isinstance(mapping, dict)
                or mapping.get('source_sha256') != source['sha256']):
            raise ValueError('Publisher mapping differs from original source identity.')
        original_hashes.add(source['sha256'])
        duration = _number(clock.get('duration_seconds'), 'full-source duration')
        retained = _number(mapping.get('duration_seconds'), 'declared source duration')
        if duration <= 0 or retained <= 0 or ('clock_metadata_reference' not in declared and retained != duration):
            raise ValueError('Publisher source clock differs from original full-source geometry.')
        for field in ('id', 'publisher_repository_path', 'artist', 'title', 'language'):
            if not isinstance(mapping.get(field), str) or not mapping[field]:
                raise ValueError('Missing original publisher source attribution: ' + field)
        if mapping['id'] in ids:
            raise ValueError('Duplicate publisher source mapping.')
        ids.add(mapping['id'])
        licence = mapping.get('license')
        if (not isinstance(licence, dict) or licence.get('family') not in {'CC BY', 'CC BY-SA'}
                or licence.get('version') != '3.0'
                or licence.get('url') != 'http://creativecommons.org/licenses/'
                   + ('by' if licence['family'] == 'CC BY' else 'by-sa') + '/3.0/'):
            raise ValueError('Publisher source licence declaration changed.')
    clock_proof = None
    if 'clock_metadata_reference' in declared:
        clock_proof = _clock_proof(declared['clock_metadata_reference'], sources, geometry, mappings)
    raw, raw_identity, raw_stamp = _read(metadata['path'], metadata)
    try:
        lines = raw.decode('utf-8').splitlines()
        if len(lines) != declared['metadata_row_count'] or any(not line.strip() for line in lines):
            raise ValueError('Original publisher row count changed.')
        rows = [json.loads(line, parse_constant=_reject_constant) for line in lines]
        _json(rows)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError('Invalid original publisher JSONL buffer.') from error
    by_id = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('name'), str) or not row['name']:
            raise ValueError('Invalid publisher row identity.')
        if row['name'] in by_id:
            raise ValueError('Duplicate publisher row identity.')
        by_id[row['name']] = row
    projected, source_mapping = [], []
    for mapping in mappings:
        row = by_id.get(mapping['id'])
        if row is None or any(row.get(raw_key) != mapping[declared_key] for raw_key, declared_key in (
                ('file_name', 'publisher_repository_path'), ('artist', 'artist'), ('title', 'title'), ('language', 'language'))):
            raise ValueError('Publisher row does not match the original source mapping.')
        if row.get('license_type') != mapping['license']['family']:
            raise ValueError('Publisher row licence differs from original source declaration.')
        original_lines = row.get('lines')
        if not isinstance(original_lines, list) or len(original_lines) > 2000:
            raise ValueError('Invalid bounded publisher full-source lines.')
        ordered, previous = [], -1.
        for index, line in enumerate(original_lines):
            if not isinstance(line, dict) or set(line) != {'start', 'end', 'text'} or not isinstance(line['text'], str):
                raise ValueError('Invalid publisher line schema.')
            start = _number(line['start'], 'line start'); end = _number(line['end'], 'line end')
            if not previous <= start < end <= mapping['duration_seconds']:
                raise ValueError('Publisher line clock is unordered or outside original source duration.')
            previous = start
            ordered.append({'line_id': mapping['id'] + ':line-' + str(index).zfill(6),
                            'start_seconds': start, 'end_seconds': end})
        projected.append({'source_sha256': mapping['source_sha256'], 'duration_seconds': mapping['duration_seconds'], 'lines': ordered})
        source_mapping.append({'source_id': mapping['id'], 'source_sha256': mapping['source_sha256'],
            'duration_seconds': mapping['duration_seconds'], 'line_count': len(ordered),
            'publisher_repository_path': mapping['publisher_repository_path'], 'license': mapping['license']})
    reference = {'schema_version': 'jam-alt-line-envelope-reference-v1', 'sources': projected, 'scope': declared['scope']}
    result = {'reference': reference, 'provenance': {
        'schema_version': 'jam-alt-publisher-reference-admission-v1',
        'metadata_reference': raw_identity, 'descriptor_sha256': hashlib.sha256(descriptor_buffer).hexdigest(),
        'reference_sha256': hashlib.sha256(_json(reference)).hexdigest(), 'mapping_policy': MAPPING_POLICY,
        'implementation_reference': code_identity, 'source_mapping': source_mapping}}
    if clock_proof is not None:
        clocks, clock_identity, clock_stamp = clock_proof
        result['provenance'].update(clock_metadata_reference=clock_identity, source_clocks=clocks)
    _json(result)
    if clock_proof is not None and _read(clock_identity['path'], clock_identity)[2] != clock_stamp:
        raise ValueError('Original clock metadata identity changed.')
    _, _, final_raw_stamp = _read(metadata['path'], raw_identity)
    _, _, final_code_stamp = _read(code_path, code_identity)
    if (final_raw_stamp != raw_stamp or final_code_stamp != code_stamp
            or _json(descriptor) != descriptor_buffer or _json(source_rows) != sources_buffer
            or _json(source_geometry) != geometry_buffer):
        raise ValueError('Original publisher metadata/code/source mapping authority changed.')
    return result
