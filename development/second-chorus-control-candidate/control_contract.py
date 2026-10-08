"""Sealed owned-composition control truth; no production model qualification.

Only the pinned TEST-ONLY template is admitted. Caller JSON, candidate labels,
repetition scores and evaluation gold cannot qualify a production recording.
The first resolution occurs after analysis and freezes the complete reports.
"""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import stat

from .mix_instructions import parse_mix_instructions
from .contracts import validate_report

HERE = Path(__file__).resolve().parent
TEST_POLICY_PIN = (312, '4fbbda201b7e0ffd1bc7af4c4a6fec4783945051372cc5e38ebdb2afb49354bb')
FIXTURE_REFERENCE_PIN = (1494, '1b769ef13dc2258a9c24a25f231b950ea5b2bf0dd7f508d927701d91cc1d262b')
POLICY_ID = 'independent-owned-functional-control-v1'
CLAUSE = 'switch after the second chorus of each song'
MAX_JSON_BYTES = 2 * 1024**2


def _buffer(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(',', ':'),
                          ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, OverflowError, RecursionError) as error:
        raise ValueError('Control authorities require finite JSON.') from error


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _number(value):
    return (not isinstance(value, bool) and isinstance(value, (int, float))
            and math.isfinite(value))


def _physical(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Control authority path must be absolute and physical.')
    stamps = []
    for current in list(reversed(path.parents)) + [path]:
        item = current.lstat()
        if stat.S_ISLNK(item.st_mode) or getattr(item, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Control authority cannot traverse links or reparse points.')
        if current == path:
            if not stat.S_ISREG(item.st_mode) or item.st_nlink != 1:
                raise ValueError('Control authority must be a regular single-link file.')
            stamps.append((str(current), item.st_dev, item.st_ino, item.st_mode,
                           item.st_nlink, item.st_size, item.st_mtime_ns))
        else:
            if not stat.S_ISDIR(item.st_mode):
                raise ValueError('Control authority ancestor must be a directory.')
            # Directory timestamps may advance as siblings are published.
            stamps.append((str(current), item.st_dev, item.st_ino, item.st_mode))
    return tuple(stamps)


def _file(path, *, size=None, sha256=None, limit=None):
    path = Path(path)
    before = _physical(path)
    digest = hashlib.sha256()
    count = 0
    chunks = [] if limit is not None else None
    with path.open('rb') as stream:
        while True:
            raw = stream.read(1024**2)
            if not raw:
                break
            count += len(raw)
            if limit is not None and count > limit:
                raise ValueError('Control JSON exceeds its bounded authority budget.')
            digest.update(raw)
            if chunks is not None:
                chunks.append(raw)
    if before != _physical(path) or (size is not None and count != size) or (
            sha256 is not None and digest.hexdigest() != sha256):
        raise ValueError('Original control authority bytes or physical identity changed.')
    return (path, count, digest.hexdigest(), before), (b''.join(chunks) if chunks is not None else None)


def _json(path, *, pin=None, sha256=None):
    if pin is not None:
        if not isinstance(pin, tuple) or len(pin) != 2:
            raise ValueError('TEST-ONLY control profile is not pinned.')
        size, sha256 = pin
    else:
        size = None
    proof, raw = _file(path, size=size, sha256=sha256, limit=MAX_JSON_BYTES)
    try:
        value = json.loads(raw.decode('utf-8'))
    except (UnicodeError, ValueError) as error:
        raise ValueError('Control reference must be bounded UTF-8 JSON.') from error
    if not isinstance(value, dict):
        raise ValueError('Control reference must be an object.')
    return proof, raw, value


class ControlReferenceAuthority:
    """Private candidate TEST-ONLY authority, frozen across observable callbacks.

    Copying this fixture profile is not a calibration or artist-label accuracy
    claim. No currently installed semantic producer is eligible through it.
    """
    __slots__ = ('_proofs', '_reference_buffer', '_policy_buffer', '_template_buffer',
                 '_source_buffer', '_request_buffer', '_reports_buffer', '_resolution_buffer', '_buffer_pins')

    def __init__(self, reference_path, expected_reference_sha256, policy_path,
                 expected_policy_sha256, *, source_rows):
        if TEST_POLICY_PIN is None or FIXTURE_REFERENCE_PIN is None:
            raise ValueError('TEST-ONLY eligibility profile is unsealed.')
        policy_proof, policy_raw, policy = _json(HERE/'TEST-POLICY.json', pin=TEST_POLICY_PIN)
        if Path(policy_path) != policy_proof[0] or expected_policy_sha256 != policy_proof[2]:
            raise ValueError('Caller policy does not bind the fixed TEST-ONLY profile.')
        template_proof, template_raw, template = _json(HERE/'FIXTURE-REFERENCE.json', pin=FIXTURE_REFERENCE_PIN)
        reference_proof, reference_raw, reference = _json(reference_path, sha256=expected_reference_sha256)
        expected_policy = {'schema': 'second-chorus-control-test-policy-v1',
            'purpose': 'control_fixture_only', 'policy_id': POLICY_ID,
            'labels': ['verse', 'chorus', 'postchorus', 'instrumental', 'unknown'],
            'instruction': CLAUSE}
        if _buffer(policy) != _buffer(expected_policy):
            raise ValueError('Unsupported control profile; production candidates remain unqualified.')
        if (not isinstance(source_rows, list) or len(source_rows) != 2
                or set(template) != {'schema', 'purpose', 'policy_id', 'tracks'}
                or template.get('schema') != 'second-chorus-control-reference-v1'
                or template.get('purpose') != 'control_fixture_only'
                or template.get('policy_id') != POLICY_ID
                or not isinstance(template.get('tracks'), list) or len(template['tracks']) != 2):
            raise ValueError('Only the owned two-track control composition is supported.')
        derived = deepcopy(template)
        proofs = [policy_proof, template_proof, reference_proof]
        for index, (row, original) in enumerate(zip(source_rows, derived['tracks'])):
            if (not isinstance(row, dict) or set(row) != {'path', 'bytes', 'sha256', 'duration_seconds'}
                    or isinstance(row['bytes'], bool) or not isinstance(row['bytes'], int)
                    or not 0 < row['bytes'] <= 2*1024**3
                    or not _number(row['duration_seconds']) or not 0 < row['duration_seconds'] <= 1200
                    or not isinstance(original, dict) or set(original) != {'role', 'segments'}
                    or original['role'] != 'track_'+str(index+1)):
                raise ValueError('Invalid original control source row or template role.')
            proof, _ = _file(row['path'], size=row['bytes'], sha256=row['sha256'])
            proofs.append(proof)
            original.pop('role')
            original['source_sha256'] = row['sha256']
        if _buffer(reference) != _buffer(derived):
            raise ValueError('Caller reference differs from the independently sealed control template.')
        code_proof, _ = _file(Path(__file__).resolve())
        proofs.append(code_proof)
        self._proofs = tuple(proofs)
        self._reference_buffer = reference_raw
        self._policy_buffer = policy_raw
        self._template_buffer = template_raw
        self._source_buffer = _buffer(source_rows)
        self._request_buffer = self._reports_buffer = self._resolution_buffer = None
        self._buffer_pins = (_sha(self._source_buffer),)
        self.verify()

    def verify(self):
        # The stored bytes remain the original authorities, rather than a new
        # caller-supplied expectation after an observable operation.
        for raw, proof in ((self._policy_buffer, self._proofs[0]),
                           (self._template_buffer, self._proofs[1]),
                           (self._reference_buffer, self._proofs[2])):
            if len(raw) != proof[1] or _sha(raw) != proof[2]:
                raise ValueError('Original control authority buffer changed.')
        sources = json.loads(self._source_buffer.decode('utf-8'))
        if _sha(self._source_buffer) != self._buffer_pins[0] or len(sources) != 2 or any(
                (row['path'], row['bytes'], row['sha256']) != (str(proof[0]), proof[1], proof[2])
                for row, proof in zip(sources, self._proofs[3:5])):
            raise ValueError('Original control source buffer changed.')
        if self._request_buffer is not None and (
                len(self._buffer_pins) != 4 or tuple(_sha(raw) for raw in
                (self._request_buffer, self._reports_buffer, self._resolution_buffer)) != self._buffer_pins[1:]):
            raise ValueError('Original resolved request, reports or qualification buffer changed.')
        for path, size, identity, physical in self._proofs:
            proof, _ = _file(path, size=size, sha256=identity)
            if proof[3] != physical:
                raise ValueError('Original control authority physical epoch changed.')

    def resolve(self, request, reports):
        """Freeze the genuine post-analysis request/reports, then resolve ordinal.

        Unknown earlier coverage is never counted through. Exact contiguous
        chorus segments form one occurrence; postchorus is a different label.
        """
        self.verify()
        request_buffer, reports_buffer = _buffer(request), _buffer(reports)
        if self._request_buffer is not None:
            if request_buffer != self._request_buffer or reports_buffer != self._reports_buffer:
                raise ValueError('Control request or full report changed after original resolution.')
            return json.loads(self._resolution_buffer.decode('utf-8'))
        sources = json.loads(self._source_buffer.decode('utf-8'))
        if (not isinstance(request, dict) or request.get('request_schema_version') != '1.0'
                or request.get('sample_rate_hz') != 44100
                or request.get('all_uploaded_tracks_required') is not True
                or _sha(_buffer({k:v for k,v in request.items() if k != 'request_sha256'})) != request.get('request_sha256')
                or not isinstance(request.get('tracks'), list) or len(request['tracks']) != 2
                or not isinstance(reports, list) or len(reports) != 2):
            raise ValueError('Control qualification requires the genuine prepared two-track request.')
        parsed = parse_mix_instructions(request['instructions']['text'])
        if (request['instructions']['text'] != CLAUSE or parsed['status'] != 'syntax_parsed'
                or parsed['constraints'] != [{'kind':'exit_after_section','section':'chorus','ordinal':2,'scope':'all_tracks'}]):
            raise ValueError('Only the fixed second-chorus English control clause is admitted.')
        reference = json.loads(self._reference_buffer.decode('utf-8'))
        resolved = []
        reason = None
        for index, (source, track, report, ref) in enumerate(zip(sources, request['tracks'], reports, reference['tracks'])):
            validate_report(report)
            if (track.get('upload_index') != index or track.get('source_path') != source['path']
                    or track.get('source_bytes') != source['bytes'] or track.get('source_sha256') != source['sha256']
                    or track['source_header']['duration_seconds'] != source['duration_seconds']
                    or report['source']['sha256'] != source['sha256']
                    or report['source']['duration_seconds'] != source['duration_seconds']):
                raise ValueError('Original request/report/source identity or clock differs from the control authority.')
            segments = ref['segments']
            if not isinstance(segments, list) or not 1 <= len(segments) <= 1000:
                raise ValueError('Control functional coverage must be bounded ordered intervals.')
            occurrences = []
            cursor, unknown, previous = 0., False, None
            for segment in segments:
                if (not isinstance(segment, dict) or set(segment) != {'start_seconds','end_seconds','functional_label'}
                        or not _number(segment['start_seconds']) or not _number(segment['end_seconds'])
                        or not 0 <= segment['start_seconds'] < segment['end_seconds'] <= source['duration_seconds']
                        or segment['functional_label'] not in json.loads(self._policy_buffer)['labels']
                        or segment['start_seconds'] < cursor):
                    raise ValueError('Invalid functional control interval or ordering.')
                if segment['start_seconds'] != cursor or segment['functional_label'] == 'unknown':
                    unknown = True
                if segment['functional_label'] == 'chorus':
                    if previous == 'chorus' and segment['start_seconds'] == cursor:
                        occurrences[-1]['end_seconds'] = segment['end_seconds']
                    else:
                        occurrences.append({'start_seconds':segment['start_seconds'],'end_seconds':segment['end_seconds'],
                                            'ordinal_known':not unknown})
                cursor, previous = segment['end_seconds'], segment['functional_label']
            if len(occurrences) < 2 or not occurrences[1]['ordinal_known']:
                reason = 'Second chorus is absent or its ordinal crosses unknown earlier coverage.'
            resolved.append({'track_id':track['track_id'],'source_sha256':source['sha256'],
                'occurrences':occurrences,
                'second_chorus': ({k:v for k,v in occurrences[1].items() if k != 'ordinal_known'}
                                  if len(occurrences) >= 2 and occurrences[1]['ordinal_known'] else None)})
        result = {'status':'unsupported' if reason else 'eligible_control_fixture', 'reason':reason,
            'qualification_scope':'owned_composition_control_only_not_model_accuracy', 'policy_id':POLICY_ID,
            'request_sha256':request['request_sha256'], 'report_sha256':[_sha(_buffer(x)) for x in reports],
            'tracks':resolved, 'authority':{'reference_sha256':_sha(self._reference_buffer),
                'policy_sha256':_sha(self._policy_buffer), 'template_sha256':_sha(self._template_buffer),
                'contract_sha256':self._proofs[-1][2]}}
        self.verify()
        self._request_buffer, self._reports_buffer = request_buffer, reports_buffer
        self._resolution_buffer = _buffer(result)
        self._buffer_pins = (self._buffer_pins[0], _sha(request_buffer), _sha(reports_buffer), _sha(self._resolution_buffer))
        return deepcopy(result)
