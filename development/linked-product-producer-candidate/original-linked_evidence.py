"""Lossless bounded metadata links; actual leaf bytes require an explicit gate.

Historical metadata resolution does not claim foreign runtime leaves exist here.
No model, process, numerical scanner or authority callback runs in this module.
"""
import hashlib
import json
import math
from pathlib import Path
import stat

JSON_LIMIT = 16*1024**2
JOB_LIMIT = 2*1024**2
POLICY = 'linked-product-evidence-v1'
VIEW_FIELDS = ('source_sha256', 'source_geometry', 'duration_seconds', 'canonical_frames',
               'canonical_path', 'canonical_sha256', 'stems', 'configuration', 'model', 'outside_model_band')


def _encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def _digest(value):
    return hashlib.sha256(_encoded(value)).hexdigest()


def _sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mode, info.st_nlink, info.st_mtime_ns, info.st_ctime_ns)


def _physical(path, *, owned_root=None):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Linked authority is not an absolute physical canonical path.')
    if owned_root is not None and not path.is_relative_to(Path(owned_root).resolve()):
        raise ValueError('Linked authority escaped its owned root.')
    for parent in [*reversed(path.parents), path]:
        info = parent.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Linked authority has a linked or reparse ancestor.')
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError('Linked authority is not one physical regular file.')
    return path, info


def _file_sha(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            result.update(block)
    return result.hexdigest()


def _raw_json(path, *, owned_root, limit=JSON_LIMIT):
    path, before = _physical(path, owned_root=owned_root)
    if before.st_size > limit:
        raise ValueError('Linked JSON exceeds its existing kind budget.')
    with path.open('rb') as stream:
        raw = stream.read(limit+1)
    if len(raw) > limit or len(raw) != before.st_size:
        raise ValueError('Linked JSON grew or changed during its bounded read.')
    value = json.loads(raw.decode('utf-8'), parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    semantic = _digest(value)
    identity = hashlib.sha256(raw).hexdigest()
    if _file_sha(path) != identity or _stamp(_physical(path, owned_root=owned_root)[1]) != _stamp(before):
        raise ValueError('Linked JSON changed during its original buffer proof.')
    return value, {'reference_schema': 'bound-json-reference-v1', 'path': str(path),
                   'bytes': len(raw), 'sha256': identity, 'semantic_sha256': semantic}


def read_reference(reference, *, owned_root, limit=JSON_LIMIT):
    if (not isinstance(reference, dict) or set(reference) !=
            {'reference_schema', 'path', 'bytes', 'sha256', 'semantic_sha256'}
            or reference['reference_schema'] != 'bound-json-reference-v1'
            or type(reference['bytes']) is not int or not 0 < reference['bytes'] <= limit
            or not _sha(reference['sha256']) or not _sha(reference['semantic_sha256'])):
        raise ValueError('Invalid bound linked JSON reference.')
    try:
        value, observed = _raw_json(reference['path'], owned_root=owned_root, limit=limit)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError('Linked JSON authority is unavailable or invalid: '+str(error)) from error
    if observed != reference:
        raise ValueError('Linked JSON reference identity changed.')
    return value


def _write(path, value, *, limit=JSON_LIMIT):
    path = Path(path).absolute(); raw = _encoded(value)
    if len(raw) > limit:
        raise ValueError('Linked publication exceeds its existing kind budget.')
    with path.open('xb') as stream:
        stream.write(raw)
    return _raw_json(path, owned_root=path.parent, limit=limit)[1]


def _row(row, seen):
    if (not isinstance(row, dict) or not isinstance(row.get('path'), str)
            or not Path(row['path']).is_absolute() or type(row.get('bytes')) is not int
            or row['bytes'] < 0 or not _sha(row.get('sha256'))):
        raise ValueError('Invalid linked dependency row geometry or identity.')
    _encoded(row); pair = (row['bytes'], row['sha256'])
    if row['path'] in seen and seen[row['path']] != pair:
        raise ValueError('Contradictory same-path linked dependency identities.')
    seen[row['path']] = pair
    return row


def publish_dependency_index(rows, destination, *, maximum_chunk_bytes=1024*1024):
    if type(maximum_chunk_bytes) is not int or not 2 <= maximum_chunk_bytes <= 1024*1024:
        raise ValueError('Invalid bounded dependency chunk budget.')
    folder = Path(destination).absolute(); folder.mkdir(parents=True, exist_ok=False)
    chunks, current, seen, count, current_size = [], [], {}, 0, 2
    digest = hashlib.sha256(b'[')
    def flush():
        if current:
            chunks.append(_write(folder/('chunk-%06d.json' % len(chunks)), current, limit=maximum_chunk_bytes))
            current.clear()
    for row in rows:
        row = _row(row, seen); encoded = _encoded(row)
        if len(encoded)+2 > maximum_chunk_bytes:
            raise ValueError('One original dependency row exceeds the chunk budget.')
        if current and current_size+len(encoded)+1 > maximum_chunk_bytes:
            flush(); current_size = 2
        current_size += len(encoded)+(1 if current else 0)
        current.append(json.loads(encoded))
        digest.update((b',' if count else b'')+encoded); count += 1
    flush(); digest.update(b']')
    if not count:
        raise ValueError('Linked dependency collection cannot be empty.')
    return _write(folder/'index.json', {'index_schema': 'dependency-index-v1', 'row_count': count,
                                       'rows_sha256': digest.hexdigest(), 'chunks': chunks})


def read_dependency_rows(reference, *, owned_root):
    index = read_reference(reference, owned_root=owned_root)
    if (not isinstance(index, dict) or set(index) != {'index_schema', 'row_count', 'rows_sha256', 'chunks'}
            or index['index_schema'] != 'dependency-index-v1' or type(index['row_count']) is not int
            or index['row_count'] <= 0 or not _sha(index['rows_sha256'])
            or not isinstance(index['chunks'], list) or not index['chunks']):
        raise ValueError('Invalid ordered linked dependency index.')
    rows, seen, paths = [], {}, set()
    for chunk in index['chunks']:
        if not isinstance(chunk, dict) or chunk.get('path') in paths or chunk.get('bytes', JSON_LIMIT) > 1024*1024:
            raise ValueError('Duplicate or oversized linked dependency chunk.')
        paths.add(chunk['path'])
        values = read_reference(chunk, owned_root=owned_root, limit=1024*1024)
        if not isinstance(values, list) or not values:
            raise ValueError('Invalid empty linked dependency chunk.')
        rows.extend(_row(row, seen) for row in values)
    if len(rows) != index['row_count'] or _digest(rows) != index['rows_sha256']:
        raise ValueError('Linked dependency order/count/full collection identity changed.')
    return iter(rows)


def index_references(reference, *, owned_root):
    list(read_dependency_rows(reference, owned_root=owned_root))
    return [reference, *read_reference(reference, owned_root=owned_root)['chunks']]


def verify_dependency_leaves(rows):
    """Explicit actual-byte gate; historical metadata APIs do not invoke this."""
    seen = {}
    for row in rows:
        _row(row, seen); path, before = _physical(row['path'])
        if (before.st_size != row['bytes'] or _file_sha(path) != row['sha256']
                or _stamp(_physical(path)[1]) != _stamp(before)):
            raise ValueError('Linked dependency leaf identity changed: '+str(path))


def _projection(record, artifact_reference, selection_reference, selection):
    if not isinstance(record, dict) or record.get('status') != 'complete' or not isinstance(selection, dict):
        raise ValueError('Incomplete linked source evidence.')
    if record.get('model') != selection.get('model') or not isinstance(record.get('model'), dict):
        raise ValueError('Linked source selected model disagrees with original artifact.')
    if (not isinstance(record.get('runtime'), dict) or not record['runtime']
            or not isinstance(selection.get('runtime'), dict) or not selection['runtime']
            or record['runtime'] != selection['runtime']):
        raise ValueError('Linked source original runtime disagrees with selected runtime.')
    geometry = record.get('source_geometry'); frames = record.get('canonical_frames')
    if (not isinstance(geometry, dict) or not _sha(record.get('source_sha256'))
            or geometry.get('sha256') != record['source_sha256'] or type(frames) is not int or frames <= 0
            or any(type(geometry.get(k)) is not int or geometry[k] <= 0
                   for k in ('frames', 'channels', 'sample_rate_hz', 'bytes', 'expected_canonical_frames'))
            or geometry['expected_canonical_frames'] != frames
            or (geometry['frames']*44100+geometry['sample_rate_hz']-1)//geometry['sample_rate_hz'] != frames):
        raise ValueError('Linked source original/canonical integer geometry changed.')
    duration = record.get('duration_seconds')
    if (isinstance(duration, bool) or not isinstance(duration, (float, int)) or not math.isfinite(duration)
            or duration <= 0 or min(abs(duration-geometry['frames']/geometry['sample_rate_hz']),
                                    abs(duration-frames/44100)) > 1e-9):
        raise ValueError('Linked source duration disagrees with original geometry.')
    stems, configuration = record.get('stems'), record.get('configuration')
    if (not isinstance(stems, list) or len(stems) != 4
            or {stem.get('name') for stem in stems if isinstance(stem, dict)} != {'drums', 'bass', 'other', 'vocals'}
            or not isinstance(configuration, dict) or configuration.get('independent_normalization') is not False
            or configuration.get('sample_rate_hz') != 44100 or configuration.get('model_band_ceiling_hz') != 11025
            or configuration.get('outside_model_band') != 'unknown' or record.get('outside_model_band') != 'unknown'
            or record.get('isolated_execution', {}).get('separation_accuracy_verified') is not False):
        raise ValueError('Linked source gain/stem roles/upper-band uncertainty changed.')
    for stem in stems:
        if (stem.get('frames') != frames or stem.get('sample_rate_hz') != 44100 or stem.get('channels') != 2
                or stem.get('time_origin_seconds') != 0 or stem.get('normalization_applied') is not False
                or not _sha(stem.get('sha256')) or not isinstance(stem.get('path'), str)
                or not Path(stem['path']).is_absolute()):
            raise ValueError('Linked stem full-source geometry/gain changed.')
    if not _sha(record.get('canonical_sha256')) or not Path(record['canonical_path']).is_absolute():
        raise ValueError('Invalid linked canonical source identity.')
    result = {key: record[key] for key in VIEW_FIELDS}
    result.update(source_view_schema='linked-sources-v1', artifact_reference=artifact_reference,
                  selection_reference=selection_reference, separation_accuracy_verified=False)
    return result


def project_source_view(artifact_path, *, selection_reference, owned_root):
    record, reference = _raw_json(artifact_path, owned_root=owned_root)
    selected = read_reference(selection_reference, owned_root=owned_root)
    return _projection(record, reference, selection_reference, selected)


def verify_source_view(view, *, owned_root, expected_source_sha256):
    if not isinstance(view, dict) or view.get('source_sha256') != expected_source_sha256:
        raise ValueError('Linked source view belongs to a different original source.')
    record = read_reference(view['artifact_reference'], owned_root=owned_root)
    selected = read_reference(view['selection_reference'], owned_root=owned_root)
    expected = _projection(record, view['artifact_reference'], view['selection_reference'], selected)
    if view != expected:
        raise ValueError('Linked source projection differs from the original evidence.')


def publish_job_evidence(track_graphs, destination, *, shared_selection_reference):
    if not isinstance(track_graphs, list) or not 2 <= len(track_graphs) <= 20:
        raise ValueError('Linked whole-job graph needs every 2-20 uploaded occurrence.')
    folder = Path(destination).absolute(); folder.mkdir(parents=True, exist_ok=False)
    value = {'job_evidence_schema': POLICY, 'shared_selection_reference': shared_selection_reference,
             'tracks': track_graphs}
    identifiers = [row['track_id'] for row in track_graphs]
    _verify_job(value, owned_root=folder.parent, expected_track_ids=identifiers)
    reference = _write(folder/'job-evidence.json', value, limit=JOB_LIMIT)
    try:
        verify_job_evidence(reference, owned_root=folder.parent, expected_track_ids=identifiers)
    except BaseException:
        path = Path(reference['path'])
        if path.is_file() and _file_sha(path) == reference['sha256']:
            path.unlink()
        raise
    return reference


def verify_job_evidence(reference, *, owned_root, expected_track_ids):
    value = read_reference(reference, owned_root=owned_root, limit=JOB_LIMIT)
    return _verify_job(value, owned_root=owned_root, expected_track_ids=expected_track_ids)


def _verify_job(value, *, owned_root, expected_track_ids):
    tracks = value.get('tracks')
    if (value.get('job_evidence_schema') != POLICY or not isinstance(tracks, list) or not 2 <= len(tracks) <= 20
            or not isinstance(expected_track_ids, list) or len(set(expected_track_ids)) != len(expected_track_ids)
            or [row.get('track_id') for row in tracks] != expected_track_ids):
        raise ValueError('Linked whole-job uploaded track membership/order changed.')
    shared = value['shared_selection_reference']; read_reference(shared, owned_root=owned_root); count = 0
    for track in tracks:
        view = read_reference(track['source_view_reference'], owned_root=owned_root)
        if view.get('selection_reference') != shared:
            raise ValueError('Linked whole-job graph selected a foreign common original.')
        verify_source_view(view, owned_root=owned_root, expected_source_sha256=track['source_sha256'])
        count += sum(1 for _ in read_dependency_rows(track['dependency_index_reference'], owned_root=owned_root))
    return {'track_ids': expected_track_ids, 'shared_selection_reference': shared,
            'dependency_rows_verified': count, 'verification_scope': 'bound-original-metadata',
            'physical_leaf_bytes_verified': False}
