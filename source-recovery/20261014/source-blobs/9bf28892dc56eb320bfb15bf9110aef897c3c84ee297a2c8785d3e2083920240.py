"""A distinct natural positive contract; never converted to TEST profiles.

Learned roles are admitted by application calibration. Media/clock facts are
validated separately against original source bounds and prepared output proofs.
The shared PCM renderer must consume this contract through a natural wrapper;
its existing TEST wrapper and TEST statuses do not constitute that admission.
"""
from copy import deepcopy
from fractions import Fraction
from . import intro_contract as C
from .natural_admission import evaluate_window, load_application_catalogue, decide_role
from .decision_authority import unique_original_proofs


def _frames(value, label, maximum):
    C._integer(value, label)
    if value > maximum:
        raise ValueError(label + ' exceeds original capacity.')
    return value


def compile_render_contract(request, reports, entries, program, *, application_catalogue_reference):
    """Compile source-bound learned admission and an exact full-set program.

    No model or renderer is called. Positive compilation needs measured method
    admission for every selected source window. Current unqualified observations
    return unsupported with literal role reasons, not ordinary stereo fallback.
    """
    before = C._buffer([request, reports, entries, program])
    catalogue, proofs = load_application_catalogue(application_catalogue_reference)
    tracks = request['tracks']; rate = 44100; target = request['target_frames']
    C._integer(target, 'target frames', 1)
    if not 2 <= len(tracks) <= 20 or len(entries) != len(reports) or len(entries) != len(tracks):
        raise ValueError('Every uploaded original and prepared entry is required.')
    selected = {}; decisions = []; bindings = []
    for track, report, entry in zip(tracks, reports, entries):
        original = {k: track['source_' + k] for k in ('path', 'bytes', 'sha256')}
        if entry['source_reference'] != original or report['source']['sha256'] != original['sha256']:
            raise ValueError('Natural selected entry belongs to another uploaded source.')
        if entry['report_semantic_sha256'] != C._digest(report):
            raise ValueError('Natural original report semantics differ.')
        if track['track_id'] in selected:
            raise ValueError('Duplicate logical source identity.')
        window = entry['selected_window']; decision = evaluate_window(window, catalogue)
        endpoints = entry['canonical_boundary_frames']
        if (type(endpoints) is not list or len(endpoints) != 9
                or any(type(v) is not int or v < 0 for v in endpoints)
                or any(a >= b for a,b in zip(endpoints,endpoints[1:]))
                or entry['prepared_asset_frames'] != endpoints[-1]-endpoints[0]):
            raise ValueError('Complete eight-bar preparation must retain all nine exact endpoints.')
        decisions.append({'track_id': track['track_id'], **decision})
        bindings.append(original); selected[track['track_id']] = entry
        # Method quality applies to the actual selected source/derivative only.
        for role, output in window.get('method_outputs', {}).items():
            expected = entry['prepared_asset_reference'] if role == 'instrumental_residual_quality' else original
            if output.get('input_reference') != expected:
                raise ValueError('Role observation belongs to another input/derivative.')
            if output.get('source_window_frames') != [endpoints[0], endpoints[-1]]:
                raise ValueError('Role observation does not cover the complete selected window.')
    reasons = [d for d in decisions if d['status'] != 'estimated_musical_roles_admitted']
    if reasons:
        if C._buffer([request, reports, entries, program]) != before:
            raise ValueError('Original unsupported natural compiled input changed.')
        C._verify(proofs)
        return {'schema': 'natural-full-set-render-contract-v1', 'status': 'unsupported',
                'refuse_playable_output': True, 'role_decisions': decisions,
                'original_source_references': bindings, 'render_authorized': False,
                'reason': 'One or more required source-window roles lacks calibrated applicable admission.'}
    if request['instructions']['text'].strip():raise ValueError('Natural no-effect contract cannot ignore caller instructions.')
    from .natural_order import tempo_order
    expected_order=[entry['track_id'] for entry in tempo_order(request,entries)]
    if (program.get('schema') != 'natural-exact-set-program-v1'
            or program.get('sample_rate_hz') != rate or program.get('target_frames') != target
            or program.get('ordered_track_ids') != expected_order
            or program.get('ordering_policy')!='ascending_exact_native_tempo_then_track_identity_v1'
            or program.get('wet_effect_nodes') != []):
        raise ValueError('Original exact natural program/no-effect graph differs.')
    for track, entry in zip(tracks, entries):
        proofs.append(C._proof(entry['source_reference']))
        mapping = entry['native_coordinate_mapping']
        same_pcm=(mapping.get('mapping_kind')=='same_original_native_pcm_file'
            and mapping.get('same_original_native_pcm_reference')==entry['canonical_source_reference']
            and all(entry['canonical_source_reference'][k]==entry['source_reference'][k] for k in ('path','bytes','sha256')))
        decoded=(mapping.get('native_pcm_sha256')==mapping.get('canonical_pcm_sha256')
            and type(mapping.get('native_pcm_sha256')) is str
            and mapping.get('complete_original_recording_compared') is True)
        if (mapping.get('source_reference')!=entry['source_reference']
                or mapping.get('native_frame_count')!=entry['native_source_frames']
                or mapping.get('canonical_frame_count')!=entry['native_source_frames']
                or mapping.get('native_origin_frame')!=0
                or mapping.get('native_frames_per_canonical_frame')!=[1,1]
                or mapping.get('phase_offset_fitted') is not False or not (same_pcm or decoded)):
            raise ValueError('Original native/canonical PCM identity is not established.')
        canonical=entry['canonical_source_reference']
        if (canonical.get('sha256') != mapping.get('canonical_encoded_sha256')
                or canonical.get('frames') != mapping['canonical_frame_count']
                or canonical.get('sample_rate_hz') != rate or canonical.get('channels') != 2):
            raise ValueError('Original decoded PCM/header mapping differs.')
        proofs.append(C._source(canonical))
        from . import authority as a
        a.prove(entry['coordinate_mapping_reference'])
        mapping_record,mapping_proof=C._read(entry['coordinate_mapping_reference']); proofs.append(mapping_proof)
        a.prove(entry['coordinate_mapping_reference'])
        if mapping_record != mapping:
            raise ValueError('Native coordinates require the original complete decoded comparison record.')
        if entry['canonical_boundary_frames'][-1] > entry['native_source_frames']:
            raise ValueError('Prepared natural entry exceeds original recording capacity.')
    events = program['prepared_events']; originals = []; intro_ids = []
    if type(events) is not list or len(events) != 2*len(tracks)-1:
        raise ValueError('One original per source and one incoming copied introduction required.')
    ids = set()
    for event in events:
        if event['event_id'] in ids: raise ValueError('Duplicate natural occurrence.')
        ids.add(event['event_id'])
        track_id = event['logical_track_id']
        if track_id not in selected: raise ValueError('Unuploaded natural occurrence.')
        entry = selected[track_id]
        lo = _frames(event['output_start_frame'], 'output start', target)
        hi = _frames(event['output_end_frame'], 'output end', target)
        if lo >= hi: raise ValueError('Empty natural occurrence.')
        knots = event['source_to_output_keyframes']
        if len(knots) < 2 or (knots[0]['output_frame'], knots[-1]['output_frame']) != (lo, hi):
            raise ValueError('Natural clock omits an exact occurrence endpoint.')
        for a, b in zip(knots, knots[1:]):
            ds = b['source_frame']-a['source_frame']; do = b['output_frame']-a['output_frame']
            if ds <= 0 or do <= 0 or not Fraction(4,5) <= Fraction(ds,do) <= Fraction(5,4):
                raise ValueError('Natural source clock exceeds the existing backend rate contract.')
        if event['asset_kind'] == 'original':
            capacity = entry['native_source_frames']
            originals.append(event)
            if event['source_reference'] != entry['canonical_source_reference']:
                raise ValueError('Natural original occurrence source differs.')
        elif event['asset_kind'] == 'generated_intro':
            capacity = entry['prepared_asset_frames']; intro_ids.append(track_id)
            if event['source_reference'] != entry['prepared_asset_reference']:
                raise ValueError('Natural copied accompaniment source differs.')
        else: raise ValueError('Unknown natural occurrence kind.')
        for knot in knots:
            _frames(knot['source_frame'], 'source knot', capacity)
            _frames(knot['output_frame'], 'output knot', target)
        if event['full_output_support_frames'] != [lo, hi] or event['wet_effect_nodes'] != []:
            raise ValueError('Complete generated/effect-return support must be accounted for.')
    if sorted(e['logical_track_id'] for e in originals) != sorted(selected):
        raise ValueError('Natural program omits/repeats an original uploaded source.')
    if sorted(intro_ids) != sorted(program['ordered_track_ids'][1:]):
        raise ValueError('Natural program omits/repeats an incoming copied introduction.')
    transitions=program['transitions']
    if type(transitions) is not list or len(transitions)!=len(tracks)-1:
        raise ValueError('Every adjacent natural transition is required.')
    by_event={e['event_id']:e for e in events}
    for index,edge in enumerate(transitions):
        outgoing,incoming=program['ordered_track_ids'][index:index+2]
        if (edge['outgoing_track_id']!=outgoing or edge['incoming_track_id']!=incoming
                or type(edge['incoming_intro_bars']) is not int or not 4<=edge['incoming_intro_bars']<=8):
            raise ValueError('Natural transition order or complete bar count differs.')
        copied=by_event[edge['incoming_intro_event_id']]; old=by_event[edge['outgoing_event_id']]
        entry=selected[incoming]; bars=edge['incoming_intro_bars']
        shared=edge['shared_bar_frames']
        if (len(shared)!=bars+1 or any(type(v) is not int for v in shared)
                or any(a>=b for a,b in zip(shared,shared[1:]))
                or [shared[0],shared[-1]]!=[edge['output_start_frame'],edge['output_end_frame']]
                or copied['logical_track_id']!=incoming or old['logical_track_id']!=outgoing
                or copied['asset_kind']!='generated_intro' or old['asset_kind']!='original'
                or [copied['output_start_frame'],copied['output_end_frame']]!=[shared[0],shared[-1]]
                or old['output_end_frame']!=shared[-1]
                or edge['output_end_frame']-edge['output_start_frame']<2):
            raise ValueError('Natural transition support cannot establish shared complete bars.')
        outgoing_entry=selected[outgoing]
        outgoing_bars=edge['outgoing_source_bar_frames']
        outgoing_indices=outgoing_entry['original_bar_pulse_indices'];outgoing_pulses=outgoing_entry['original_pulse_frames']
        if (len(outgoing_bars)!=bars+1 or any(type(v) is not int for v in outgoing_bars)
                or any(v not in [outgoing_pulses[k] for k in outgoing_indices] for v in outgoing_bars)):
            raise ValueError('Outgoing overlap lacks admitted original bar endpoints.')
        original_knots={k['source_frame']:k['output_frame'] for k in old['source_to_output_keyframes']}
        if any(original_knots.get(source)!=output for source,output in zip(outgoing_bars,shared)):
            raise ValueError('Outgoing and incoming complete bars do not share the actual frame grid.')
        expected_source=[v-entry['canonical_boundary_frames'][0] for v in entry['canonical_boundary_frames'][:bars+1]]
        actual={k['source_frame']:k['output_frame'] for k in copied['source_to_output_keyframes']}
        if any(actual.get(source)!=output for source,output in zip(expected_source,shared)):
            raise ValueError('Copied natural overlap does not use its admitted complete bar endpoints.')
    original_order = sorted(originals, key=lambda e: e['output_start_frame'])
    if [event['logical_track_id'] for event in original_order]!=expected_order:
        raise ValueError('Actual original occurrences differ from the automatic source-bound order.')
    if any(a['output_end_frame'] > b['output_start_frame'] for a,b in zip(original_order, original_order[1:])):
        raise ValueError('Two complete original dry/wet source owners overlap.')
    boundaries = sorted({0, target, *[e[k] for e in events for k in ('output_start_frame', 'output_end_frame')]})
    for lo, hi in zip(boundaries, boundaries[1:]):
        active = [e for e in events if e['output_start_frame'] <= lo and e['output_end_frame'] >= hi]
        if not 1 <= len(active) <= 2:
            raise ValueError('Natural program has a gap or more than two active decks.')
        if len({e['logical_track_id'] for e in active}) != len(active):
            raise ValueError('Natural program duplicates one source simultaneously.')
    from .natural_roles import observe_words
    for track,report in zip(tracks,reports):
        event=next(e for e in originals if e['logical_track_id']==track['track_id'])
        first,last=event['source_to_output_keyframes'][0]['source_frame'],event['source_to_output_keyframes'][-1]['source_frame']
        cuts=observe_words(report,first/rate,last/rate)
        for role in ('native_bar_geometry','word_and_phrase_cut_quality'):
            output=selected[track['track_id']].get('program_method_outputs',{}).get(role)
            if (type(output) is not dict or output.get('input_reference')!=selected[track['track_id']]['source_reference']
                    or output.get('source_window_frames')!=[first,last]
                    or decide_role(role,output,catalogue)['status']!='estimated_role_admitted'):
                raise ValueError('Actual consumed original range lacks calibrated geometry/word coverage.')
        if cuts['detected_crossings']:
            raise ValueError('Detected word crosses an actual original set cut.')
    # Prepare the first entry too, though it creates no audible prefix/event.
    for entry in entries:
        source=entry['prepared_asset_reference']
        manifest,mproof=C._read(source['component_manifest_reference'])
        if (manifest.get('schema')!='natural-component-pack-v1' or manifest.get('status')!='complete_aligned_components'
                or manifest.get('lineage_reference')!=entry['separation_reference']
                or manifest.get('normalization_applied') is not False
                or manifest['window']['canonical_boundary_frames']!=entry['canonical_boundary_frames']
                or any(manifest[k]!=source[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels'))):
            raise ValueError('Natural original component manifest/lineage differs.')
        original_dependencies = unique_original_proofs(manifest['retained_dependencies'])
        C._verify(original_dependencies)
        proofs += [mproof]+original_dependencies
        proof = C._proof(source); proofs.append(proof)
        header_reference = {**entry['prepared_asset_reference'], 'frames': entry['prepared_asset_frames'],
                            'sample_rate_hz': rate, 'channels': 6}
        header_proof = C._source(header_reference)
        if C._buffer(header_proof) != C._buffer(proof):
            raise ValueError('Natural prepared component original identity changed during header proof.')
    if C._buffer([request, reports, entries, program]) != before:
        raise ValueError('Original natural compiled input changed.')
    proofs = unique_original_proofs(proofs)
    C._verify(proofs)
    return {'schema': 'natural-full-set-render-contract-v1', 'status': 'planned_natural_contract',
            'refuse_playable_output': False, 'purpose': 'application_calibrated_natural_policy',
            'original_source_references': bindings, 'role_decisions': decisions,
            'program': deepcopy(program), 'program_sha256': C._digest(program),
            'source_entries': deepcopy(entries), 'backend_reference': deepcopy(program['backend_reference']),
            'prepared_entry_count': len(entries), 'dry_wet_original_owners_maximum': 1,
            'estimated_quality_not_guaranteed_truth': True,
            'application_catalogue_reference': deepcopy(application_catalogue_reference),
            'retained_dependencies': proofs, 'render_authorized': True,
            'production_activation': False, 'customer_positive_acceptance': False}
