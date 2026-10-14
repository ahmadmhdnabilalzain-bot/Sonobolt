"""Private encoded-to-canonical input binding; no musical admission.

The factory accepts the original customer request, never caller-supplied
canonical files. Analysis uses its own actual WAV identity. Original encoded
identity remains in the separate bundle and is never substituted into reports.
"""
from copy import deepcopy
import math
from pathlib import Path
import time

from . import authority as a, intro_contract as C, decoded_source

_TOKEN = object()
NATIVE_CLOCK = time.monotonic


def _authority_bindings():
    return (a.verify, a.encoded, a.reference, a.prove, a.read, a.physical, a.publish, C._digest, NATIVE_CLOCK)


def _context(context):
    return (context.started, context.deadline, context.clock, context.guard,
            context._supervisor_guard, context.memory_mib,
            context.available_floor_mib, a.encoded(context._launch),
            context.check_deadline, context.verify_dependencies)


class _DecodedMixInputs:
    def __init__(self, token, customer_request, canonical_request, rows, proofs, context, *, request_reference=None):
        if token is not _TOKEN:
            raise ValueError('Only the original internal decoder factory may bind inputs.')
        self._customer = deepcopy(customer_request)
        self._request = deepcopy(canonical_request)
        self._rows = deepcopy(rows)
        self._proofs = deepcopy(proofs)
        self._request_reference = deepcopy(request_reference)
        self._context = _context(context)
        self._bindings = (_authority_bindings(), decoded_source.normalize_render_source)
        self._seal = a.encoded([self._customer, self._request, self._rows, self._proofs, self._request_reference])

    def _check_buffers(self, customer_request, context):
        if context._fatal is not None:
            raise context._fatal
        if (type(self) is not _DecodedMixInputs
                or self._bindings != (_authority_bindings(), decoded_source.normalize_render_source)
                or _context(context) != self._context
                or a.encoded(customer_request) != a.encoded(self._customer)
                or a.encoded([self._customer, self._request, self._rows, self._proofs, self._request_reference]) != self._seal):
            raise ValueError('Original decoder bundle, request, binding or grant changed.')

    def verify(self, customer_request, context):
        """Original grant plus callback-free final-proof cost, not a new budget."""
        self._check_buffers(customer_request, context)
        self._context[3]()
        self._check_buffers(customer_request, context)
        native_clock = self._bindings[0][-1]
        observed = self._context[2]()
        started = native_clock()
        self._check_buffers(customer_request, context)
        if (type(observed) not in (int, float) or not math.isfinite(observed)
                or observed < self._context[0] or observed >= self._context[1]):
            raise TimeoutError('Original decoded-input grant expired before its final proof.')
        # This pre-analysis bundle has its complete retained owner set below.
        # Outer job completion still owns the separate analysis/launch closure.
        a.verify(self._proofs)
        elapsed = native_clock() - started
        self._check_buffers(customer_request, context)
        if (not math.isfinite(elapsed) or elapsed < 0
                or observed + elapsed >= self._context[1]):
            raise TimeoutError('Original decoded-input grant expired during its final proof.')

    def analysis_request(self, customer_request, context):
        result = deepcopy(self._request)
        self.verify(customer_request, context)
        return result

    def snapshot(self, customer_request, context):
        result = {'schema': 'decoded-mix-input-binding-v1',
                'status': 'complete_physical_input_binding_only',
                'customer_request_sha256': self._customer['request_sha256'],
                'customer_request_reference': deepcopy(self._request_reference),
                'canonical_request_sha256': self._request['request_sha256'],
                'sources': deepcopy(self._rows),
                'retained_dependencies': deepcopy(self._proofs),
                'native_frame_inverse_mapping': 'not_measured',
                'frontend_origin_and_coverage_qualified': False,
                'mixing_status': 'unsupported_pending_frontend_clock_qualification',
                'application_method_admission': 'requires separate normalized-input applicability',
                'render_authorized': False, 'production_activation': False}
        self.verify(customer_request, context)
        return result


def prepare_decoded_mix_inputs(customer_request, folder, context):
    """Bind all original files and derive a separate internal analysis request.

    There is one full-source normalization per uploaded occurrence, inside the
    original whole-job grant. Each decoder reserves all outstanding baseline
    startup allowances and shares the remaining pool with later normalization
    and analysis obligations. Existing analysis independently reserves rendering.
    """
    from djai.mix_execution import ExecutionContext
    if not isinstance(context, ExecutionContext):
        raise ValueError('Original whole-job execution context is required.')
    if (type(customer_request) is not dict
            or customer_request.get('request_schema_version') != '1.0'
            or customer_request.get('all_uploaded_tracks_required') is not True
            or type(customer_request.get('tracks')) is not list
            or not 2 <= len(customer_request['tracks']) <= 20
            or C._digest({k: v for k, v in customer_request.items() if k != 'request_sha256'})
               != customer_request.get('request_sha256')):
        raise ValueError('Original complete customer request is required.')
    request = deepcopy(customer_request)
    request_seal = a.encoded(customer_request)
    inherited = _context(context)
    if context._fatal is not None:
        raise context._fatal
    authority_bindings = _authority_bindings()
    normalizer = decoded_source.normalize_render_source
    folder = Path(folder)
    if not folder.is_absolute() or folder.resolve() != folder:
        raise ValueError('Decoded inputs require a direct private job directory.')
    saved_request, request_owner = a.read(a.reference(folder.parent / 'request.json'))
    if a.encoded(saved_request) != request_seal:
        raise ValueError('Original saved customer request differs from the decoder input.')
    code_proofs = [a.reference(Path(__file__).absolute()),
                   a.reference(Path(decoded_source.__file__).absolute())]
    transport_proofs = [request_owner] + code_proofs
    original_refs = []
    original_proofs = []
    ids = set()
    for index, track in enumerate(request['tracks']):
        if (track['upload_index'] != index or track['track_id'] != f'track-{index + 1:03d}'
                or track['track_id'] in ids):
            raise ValueError('Every original upload index and logical identity is required once.')
        ids.add(track['track_id'])
        ref = {'path': track['source_path'], 'bytes': track['source_bytes'],
               'sha256': track['source_sha256']}
        original_refs.append(ref)
        original_proofs.append(a.prove(ref))

    def pure():
        if context._fatal is not None:
            raise context._fatal
        if (_context(context) != inherited or a.encoded(customer_request) != request_seal
                or _authority_bindings() != authority_bindings
                or decoded_source.normalize_render_source is not normalizer):
            raise ValueError('Original decoded-input request, callback or grant changed.')
        a.verify(original_proofs + transport_proofs)

    def guard():
        pure()
        inherited[3]()
        pure()

    guard()
    folder.mkdir(exist_ok=False)
    transport_proofs.append(a.publish(folder / 'input-binding-owner.json', {
        'schema': 'decoded-input-directory-owner-v1',
        'customer_request_sha256': request['request_sha256'],
        'scope': 'Original private derivative directory; not coordinate admission'}))
    canonical_request = deepcopy(request)
    rows = []
    proofs = list(original_proofs) + transport_proofs
    count = len(request['tracks'])
    for index, (track, reference) in enumerate(zip(request['tracks'], original_refs)):
        guard()
        # Normalizations are performed first; every analysis is still owed.
        remaining_operations = (count - index) + count
        normalized = normalizer(reference, folder / track['track_id'], context,
            remaining_operations=remaining_operations, baseline_reserve_seconds=10 * count)
        normalized_seal = a.encoded(normalized)
        guard()
        if a.encoded(normalized) != normalized_seal:
            raise ValueError('Original normalization result changed during the decoder bundle callback.')
        if normalized['encoded_source_reference'] != reference:
            raise ValueError('Normalization belongs to another original encoded recording.')
        canonical = deepcopy(normalized['canonical_source_reference'])
        path = Path(canonical['path'])
        if (not path.is_relative_to(folder) or canonical['sample_rate_hz'] != 44100
                or canonical['channels'] != 2 or type(canonical['frames']) is not int
                or not 1 <= canonical['frames'] <= 1200 * 44100
                or normalized['coordinate_scope']['musical_phase_qualified'] is not False):
            raise ValueError('Canonical normalization output scope or private ownership differs.')
        canonical_proof = a.prove(canonical)
        retained = deepcopy(normalized['retained_dependencies'])
        a.verify(retained)
        saved, normalization_owner = a.read(normalized['normalization_result_reference'])
        configuration = saved.get('configuration', {})
        deadline = configuration.get('deadline_monotonic')
        if (saved.get('status') != 'complete' or saved.get('source_sha256') != reference['sha256']
                or saved.get('source') != reference['path'] or saved.get('canonical') != canonical
                or configuration.get('full_source') is not True
                or configuration.get('duration_truncation') is not False
                or configuration.get('padding_or_trim') is not False
                or configuration.get('cpu_threads') != 2
                or isinstance(deadline, bool) or not isinstance(deadline, (int, float))
                or not math.isfinite(deadline) or not inherited[0] < deadline <= inherited[1] - 90
                or saved.get('coordinate_scope') != normalized['coordinate_scope']
                or saved.get('supervision', {}).get('cleanup_complete') is not True):
            raise ValueError('Original decoder publication does not bind this complete canonical input.')
        if not any(a.encoded(proof) == a.encoded(original_proofs[index]) for proof in retained):
            raise ValueError('Normalizer did not retain the original encoded owner.')
        if not any(a.encoded(proof) == a.encoded(canonical_proof) for proof in retained):
            raise ValueError('Normalizer did not retain the original canonical owner.')
        if not any(a.encoded(proof) == a.encoded(normalization_owner) for proof in retained):
            raise ValueError('Normalizer did not retain the original published result owner.')
        proofs.extend(retained)
        canonical_track = canonical_request['tracks'][index]
        canonical_track.update(source_path=canonical['path'], source_bytes=canonical['bytes'],
            source_sha256=canonical['sha256'], source_header={
                'name': path.name, 'path': str(path), 'sample_rate_hz': 44100, 'channels': 2,
                'duration_seconds': canonical['frames'] / 44100})
        rows.append({'track_id': track['track_id'], 'upload_index': index,
                     'encoded_source_reference': deepcopy(reference),
                     'canonical_source_reference': canonical,
                     'normalization_result_reference': deepcopy(normalized['normalization_result_reference']),
                     'coordinate_scope': deepcopy(normalized['coordinate_scope'])})
        guard()
        if a.encoded(normalized) != normalized_seal:
            raise ValueError('Original normalization semantics changed before binding.')
        a.verify(proofs)
    canonical_request['request_sha256'] = C._digest(
        {k: v for k, v in canonical_request.items() if k != 'request_sha256'})
    guard()
    a.verify(proofs)
    result = _DecodedMixInputs(_TOKEN, request, canonical_request, rows, proofs, context,
                              request_reference=request_owner)
    result.verify(customer_request, context)
    return result
