"""Natural observations have a separate contract and no caller qualification knob.

No application-owned natural musical/voice policy has earned admission yet.
This compiler preserves observations and builds bounded coordinate diagnostics;
it explicitly refuses playable output until those independent roles exist.
"""
from copy import deepcopy
from . import intro_contract as C
from .natural_clock import observed_cycle_prefixes

REQUIRED_ROLES = ('meter_downbeat_full_bar_coverage', 'same_source_aligned_accompaniment',
    'residual_voice_quality', 'dry_vocal_occupancy', 'full_wet_tail_occupancy',
    'word_phrase_and_duration_feasibility')
# Only a separately reviewed source change may install a concrete, earned policy
# and its exact qualification references. Requests/providers cannot choose it.
ADMITTED_NATURAL_POLICY_REFERENCE = None


def compile_natural_entry(request, reports, source_observations):
    """Compile source/report bindings, without analysis, preparation or rendering.

    The genuine from_reports caller holds original sources, saved reports, code,
    automatic closures and the observation before/after this callback-free call.
    Standalone arithmetic controls establish only semantic binding and refusal.
    """
    original = C._buffer([request, reports, source_observations])
    tracks = request.get('tracks')
    if type(tracks) is not list or not 2 <= len(tracks) <= 20 or len(reports) != len(tracks):
        raise ValueError('All uploaded sources and original reports are required.')
    if type(source_observations) is not dict:
        raise ValueError('Original natural observation object required.')
    entries = source_observations.get('source_entries')
    if type(entries) is not list or len(entries) != len(tracks):
        raise ValueError('Natural observation omitted an uploaded source.')
    sources = []; semantics = []; diagnostics = []
    for index, (track, report, entry) in enumerate(zip(tracks, reports, entries)):
        source = {'path': track['source_path'], 'bytes': track['source_bytes'],
                  'sha256': track['source_sha256']}
        C._integer(source['bytes'], 'original source bytes', 1, 2*1024**3); C._sha(source['sha256'])
        if report['source']['sha256'] != source['sha256']:
            raise ValueError('Natural report belongs to another original.')
        if type(entry) is not dict:
            raise ValueError('Natural source observation required.')
        prepared = entry.get('prepared_entry')
        binding = entry.get('source_reference')
        if binding is None and type(prepared) is dict:
            binding = prepared.get('original_source')
        if (type(binding) is not dict or binding.get('path') != source['path']
                or binding.get('sha256') != source['sha256']
                or ('bytes' in binding and binding['bytes'] != source['bytes'])):
            raise ValueError('Natural observation belongs to another original.')
        semantic = C._digest(report)
        if 'report_semantic_sha256' in entry and entry['report_semantic_sha256'] != semantic:
            raise ValueError('Natural original report semantic binding differs.')
        diagnostic = {'source_index': index, 'source_reference': deepcopy(source),
                      'status': 'no_coordinate_plan', 'render_authorized': False}
        if type(prepared) is dict:
            geometry = prepared.get('geometry')
            if type(geometry) is dict and 'canonical_boundary_frames' in geometry:
                # Never reinterpret an observed cycle as a meter-qualified bar.
                diagnostic.update(status='conditional_observed_cycles_only',
                    prefixes=observed_cycle_prefixes(geometry['canonical_boundary_frames'],
                        start_frame=prepared['canonical_start_frame'], end_frame=prepared['canonical_end_frame']))
        sources.append(source); semantics.append(semantic); diagnostics.append(diagnostic)
    if ADMITTED_NATURAL_POLICY_REFERENCE is not None:
        # A policy installation requires its own compiled positive role validators
        # and renderer/controller admission; a pin alone cannot enable playback.
        raise ValueError('Natural positive policy validators are not installed.')
    result = {'schema': 'qualified-natural-entry-contract-v1', 'status': 'unsupported',
        'purpose': 'natural_prepared_entry_contract', 'refuse_playable_output': True,
        'reason': 'Natural physical bars, instrumental residual quality, complete dry/wet vocal occupancy and safe content feasibility have no admitted independent policy.',
        'original_source_references': sources, 'report_semantic_sha256_by_track': semantics,
        'natural_observations': deepcopy(source_observations), 'conditional_coordinate_plans': diagnostics,
        'policy_reference': None, 'missing_authorities': list(REQUIRED_ROLES),
        'prepared_entry_count': sum(type(e.get('prepared_entry')) is dict for e in entries),
        'all_uploaded_tracks_required': True, 'accepted_instrumental_entry_policy': False,
        'render_authorized': False, 'new_worker_calls': 0, 'render_count': 0,
        'natural_acceptance': False, 'production_activation': False}
    if C._buffer([request, reports, source_observations]) != original:
        raise ValueError('Original natural contract inputs changed.')
    return result
