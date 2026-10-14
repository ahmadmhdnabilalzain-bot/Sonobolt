"""Preserve native drums and supplement weak spans with the same source groove."""
import hashlib
import json
import os
from pathlib import Path
from copy import deepcopy
import sys
import time
import numpy as np
import soundfile as sf


def main():
    root = Path('/tmp/djai-three-song-rightnow-v3-20261013')
    deadline = time.monotonic() + 570
    if any(os.environ.get(k) != '2' for k in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')):
        raise ValueError('Existing CPU2 resource guard required.')
    sys.path[:0] = [str(Path(__file__).resolve().parent), str(root / 'src'), str(root / 'operator')]
    from export_v3 import restore_proofs
    from demo_assets import check_deadline, admit_backend
    from demo_plan import supported_bars, digest
    from demo_render import write_owned
    from energy_remake import band, intro_eq, ownership, smooth_gain, edge_fade
    from source_kick import extract_kick, map_events
    from suppress import suppression_window
    # Only unchanged repetition/cue helpers are reused; never v3 kick synthesis.
    sys.path.append(str(root / 'operator_v3'))
    from intro_rules import repeat_phrase, final_bar_cue
    from djai.prepared_set import intro_contract as C, component_deck as component
    from djai.prepared_set.decision_authority import unique_original_proofs
    from djai.scheduled_render import _scan_true_peak, TRUE_PEAK_GAIN_TARGET_DBFS
    previous_path = root / 'remake-v3/RESULT.json'
    previous = json.loads(previous_path.read_text())
    held = restore_proofs(C, previous['retained_dependencies'])
    held.append(C._proof({'path': str(previous_path), 'bytes': previous_path.stat().st_size, 'sha256': C._file_hash(previous_path)}))
    lineage = json.loads((root / 'intro-output/lineage.json').read_text())
    beats, bars = lineage['beat_frames'], lineage['bar_beat_indices']
    source = lineage['canonical_source_reference']
    sep = json.loads((root / 'analysis/right-now/separation/result.json').read_text())['report']
    stems = {r['name']: {**r, 'bytes': Path(r['path']).stat().st_size} for r in sep['stems']}
    arrays = {n: sf.read(stems[n]['path'], dtype='float32', always_2d=True)[0] for n in ('drums', 'bass', 'other')}
    original = sf.read(source['path'], dtype='float32', always_2d=True)[0]
    assert len(original) == source['frames']
    extraction_path = root / 'kick-source-v4-refined/EXTRACTION.json'
    extraction = json.loads(extraction_path.read_text())
    kick_ref = extraction['components'][0]
    assert C._file_hash(Path(kick_ref['path'])) == kick_ref['sha256']
    native_kick = sf.read(kick_ref['path'], dtype='float32', always_2d=True)[0]
    first, last = extraction['phrase_start_frame'], extraction['phrase_end_frame']
    donor_index = beats.index(first)
    phrase_frames = last - first
    prefix_frames = 2 * phrase_frames
    ingress = prefix_frames - beats[bars[0]]
    handoff_start = round(previous['handoff_start_seconds'] * 44100) - previous['original_ingress_frame']
    handoff_end = round(previous['handoff_end_seconds'] * 44100) - previous['original_ingress_frame']
    folder = root / 'remake-v4-final'
    folder.mkdir(exist_ok=False)
    own_code = [C._proof({'path': str(p), 'bytes': p.stat().st_size, 'sha256': C._file_hash(p)})
                for p in sorted(Path(__file__).resolve().parent.glob('*.py'))]
    extra_proofs = [C._proof(kick_ref), C._proof({'path': str(extraction_path), 'bytes': extraction_path.stat().st_size,
                    'sha256': C._file_hash(extraction_path)})] + own_code
    phrase_kick = native_kick[first:last].astype('float64')
    phrase_rhythm = intro_eq(arrays['drums'][first:last] - phrase_kick, 44100) * .7 + phrase_kick
    phrase = edge_fade(phrase_rhythm + band(arrays['bass'][first:last], 44100, 25, 220), 128)
    base = repeat_phrase(phrase)
    cue_start = phrase_frames + beats[donor_index + 12] - first
    cue = final_bar_cue(prefix_frames, cue_start, 44100)
    prefix = base + cue
    body = original.copy()
    support_end = previous['support_original_end_frame']
    decisions = previous['decisions']
    reference_bass = previous['reference_bass_rms']
    bass_support = np.zeros((support_end, 2), dtype='float32')
    centers, energies = [], []
    # Reuse the verified v3 bass donors without rerunning their 138 transforms.
    for d in decisions:
        lo, hi = d['target_start_frame'], d['target_end_frame']
        aligned = sf.read(d['transform']['path'], dtype='float64', always_2d=True)[0]
        if len(aligned) != hi - lo:
            raise ValueError('Retained bass transform interval changed.')
        bass_support[lo:hi] = edge_fade(aligned, 220)[:, 2:4] * d['render_bass_gain']
        centers.append((lo + hi) // 2)
        energies.append(d['native_bass_rms'])
    owned, _ = ownership(np.asarray(energies), reference_bass)
    own_bass = smooth_gain([0] + centers + [support_end - 1], [owned[0]] + list(owned) + [owned[-1]], support_end)
    body[:support_end] += ((bass_support - arrays['bass'][:support_end]) * (1 - own_bass)[:, None]).astype('float32')
    fade = smooth_gain([0, handoff_start, handoff_end, support_end - 1], [0, 0, 1, 1], support_end)
    body[:support_end] -= (arrays['other'][:support_end] * (.5 * (1 - fade))[:, None]).astype('float32')
    # Native drums, including both kick body and attack, stay on their source clock.
    # There is no low-drum subtraction and no global new kick schedule.
    support = np.zeros_like(body)
    reference_kick = float(np.sqrt(np.mean(phrase_kick ** 2)))
    if reference_kick < .01:
        raise ValueError('Selected source groove lacks supported low-body kick energy.')
    generated_events, added_intervals, suppressed = [], [], []
    native_events = extraction['events']
    strong_cut = max(e['low_energy'] for e in native_events) * .20
    minimal = [C._source(stems[n]) for n in ('drums', 'bass', 'other')] + extra_proofs
    backend = decisions[0]['transform']['backend_reference'] if 'backend_reference' in decisions[0]['transform'] else None
    if backend is None:
        # Retained genuine native backend declaration lives in the original transform manifest.
        backend_path = Path('/usr/bin/rubberband')
        import subprocess
        observations = {}
        for flag, key in (('--version', 'version'), ('--help', 'help')):
            job = subprocess.run([str(backend_path), flag], capture_output=True, timeout=10)
            observations[key + '_returncode'] = job.returncode
            observations[key + '_output_sha256'] = hashlib.sha256(job.stdout + job.stderr).hexdigest()
        backend = {'path': str(backend_path), 'bytes': backend_path.stat().st_size, 'sha256': C._file_hash(backend_path),
                   'version': '3.1.2', 'capability': 'rubberband_offline_timemap', **observations}
    admit_backend(backend, C, minimal, deadline)

    def add_interval(source_index, count, target_frames, lo, hi, crop=0):
        check_deadline(deadline)
        ordinal = len(added_intervals)
        s = beats[source_index:source_index + count + 1]
        window = {'source_start_frame': s[0], 'source_end_frame': s[-1], 'source_beat_frames': s,
                  'selection': 'same accepted source drum groove, preserving recorded offbeats'}
        window['window_sha256'] = digest(window)
        authority = {'schema': 'experimental-source-groove-v4', 'window': window,
                     'target_start_frame': lo, 'target_end_frame': hi}
        proof = write_owned(folder / f'groove-{ordinal:02d}-selection.json', authority, C)
        proofs = minimal + [proof]
        pack = component._pack_components(authority, str(folder / f'groove-{ordinal:02d}-components.wav'),
                generated={'window': window}, rows=[stems[n] for n in ('drums', 'bass', 'other')],
                proofs=deepcopy(proofs), publication_schema='experimental-source-groove-pack-v4',
                publication_status='complete_experimental_donor_components', lineage_reference=proof,
                vocal_quality_status='excluded_vocal_stem_leakage_unknown')
        source_proof = C._source(pack)
        source_knots = s if len(s) == len(target_frames) else [s[0], s[-1]]
        event = {'event_id': f'groove-{ordinal:02d}', 'logical_track_id': 'right-now', 'asset_kind': 'generated_intro',
                 'output_start_frame': 0, 'output_end_frame': target_frames[-1] - target_frames[0],
                 'source_to_output_keyframes': [{'source_frame': a - s[0], 'output_frame': b - target_frames[0]}
                                                for a, b in zip(source_knots, target_frames)]}
        event['event_sha256'] = digest(event)
        transformed = component._execute_clock_asset(pack, str(folder / f'groove-{ordinal:02d}-aligned.wav'),
                event=event, backend_reference=backend, source_proof=source_proof, proofs=proofs + [source_proof],
                deadline=deadline, original=C._buffer([pack, event, backend]))
        audio = sf.read(transformed['path'], dtype='float64', always_2d=True)[0]
        kick, candidates = extract_kick(audio[:, :2], 44100)
        kick = kick[crop:crop + hi - lo]
        if len(kick) != hi - lo or transformed['tail_correction_frames'] != 0:
            raise ValueError('Whole-groove transform lost its exact interval.')
        native_rms = float(np.sqrt(np.mean(native_kick[lo:hi] ** 2)))
        support_gain = float(np.clip(1 - native_rms / (.55 * reference_kick), 0, 1))
        # Keep the copied groove's dynamics; no per-hit normalization or fabricated hits.
        kick *= support_gain
        mapped = map_events([e['frame'] for e in extraction['events'] if s[0] <= e['frame'] < s[-1]], source_knots, target_frames)
        for frame in mapped:
            position = frame - target_frames[0] - crop + lo
            if lo <= position < hi:
                generated_events.append({'frame': position, 'basis': 'source-groove-map', 'interval': ordinal})
        # Retained native attacks own their positions; avoid a competing donor hit there.
        collision_gain = np.ones(len(kick))
        for e in native_events:
            if e['low_energy'] >= strong_cut and lo <= e['frame'] < hi:
                a, b = max(lo, e['frame'] - 3528), min(hi, e['frame'] + 7938)
                collision_gain = np.minimum(collision_gain, suppression_window(len(kick), a - lo, b - lo, 441))
                suppressed.append({'source_frame': e['frame'], 'interval': ordinal})
        kick *= collision_gain[:, None]
        kick = edge_fade(kick, 441)
        support[lo:hi] += kick.astype('float32')
        extra_proofs.extend(transformed['retained_dependencies'])
        extra_proofs.append(C._proof(pack['component_manifest_reference']))
        added_intervals.append({'source_start_frame': s[0], 'source_end_frame': s[-1], 'target_start_frame': lo,
             'target_end_frame': hi, 'source_beat_frames': s, 'target_beat_frames': target_frames, 'crop_frames': crop,
             'native_kick_rms': native_rms, 'support_gain': support_gain, 'transform': transformed,
             'transformed_kick_candidates': candidates['events']})

    # The source opening has a three-beat pickup. Map a real four-beat donor
    # through its actual anchors, then crop the virtual lead-in; never fill beats.
    first_complete = next(b for b in bars if supported_bars(bars, b, 4))
    lead_end = beats[first_complete]
    if float(np.sqrt(np.mean(native_kick[:lead_end] ** 2))) < .55 * reference_kick:
        period = round(60 * 44100 / lineage['estimated_native_tempo']['bpm'])
        virtual_start = beats[0] - period
        knots = [virtual_start] + beats[:first_complete + 1]
        if len(knots) == 5 and virtual_start < 0:
            add_interval(donor_index + 12, 4, knots, 0, lead_end, crop=-virtual_start)
    cursor = first_complete
    unsupported = []
    while cursor + 16 < len(beats):
        if not supported_bars(bars, cursor, 4):
            unsupported.append(cursor)
            next_index = next((b for b in bars if b > cursor), len(beats))
            if next_index < len(beats):
                lo, hi = beats[cursor], beats[next_index]
                duration = hi - lo
                donor_bar = beats[donor_index + 16] - beats[donor_index + 12]
                if .8 <= duration / donor_bar <= 1.2 and float(np.sqrt(np.mean(native_kick[lo:hi] ** 2))) < .55 * reference_kick:
                    add_interval(donor_index + 12, 4, [lo, hi], lo, hi)
                    added_intervals[-1]['meter_status'] = 'unqualified missing-anchor span; affine same-song bar cadence'
            cursor = next_index
            continue
        lo, hi = beats[cursor], beats[cursor + 16]
        if hi > len(body):
            break
        if float(np.sqrt(np.mean(native_kick[lo:hi] ** 2))) < .55 * reference_kick:
            add_interval(donor_index, 16, beats[cursor:cursor + 17], lo, hi)
        cursor += 16
    # Native attacks stay unchanged. Added source kicks receive no synthetic bass duck.
    before_support = body.copy()
    body += support
    output = np.zeros((ingress + len(body), 2), dtype='float32')
    output[ingress:] = body
    instrument = prefix.astype('float32')
    pickup = prefix_frames - ingress
    if pickup:
        p = .5 - .5 * np.cos(np.linspace(0, np.pi, pickup))
        instrument[ingress:] *= (1 - p)[:, None]
        output[ingress:prefix_frames] *= p[:, None]
    output[:prefix_frames] += instrument
    raw = folder / 'remake-unscaled.wav'
    sf.write(raw, output, 44100, subtype='FLOAT')
    peak, raw_sha = _scan_true_peak(raw, len(output) / 44100, float(np.max(np.abs(output))))
    assert raw_sha == C._file_hash(raw)
    gain = min(1., 10 ** ((TRUE_PEAK_GAIN_TARGET_DBFS - peak['true_peak_dbfs']) / 20))
    names = ['Right Now (Na Na Na) - Original Kick Groove Remake v4.wav',
             'Right Now (Na Na Na) - Original Groove Intro v4.wav',
             'Right Now (Na Na Na) - Opening Preview v4.wav',
             'Right Now (Na Na Na) - Repeated Intro Base v4.wav',
             'Right Now (Na Na Na) - Source Kick Groove v4.wav',
             'Right Now (Na Na Na) - Added Source Kick Support v4.wav']
    audit_layer = np.zeros_like(output)
    audit_layer[ingress:] = support
    intro_layer = repeat_phrase(phrase_kick).astype('float32')
    if pickup:
        intro_layer[ingress:] *= (1 - p)[:, None]
        audit_layer[ingress:prefix_frames] *= p[:, None]
    audit_layer[:prefix_frames] += intro_layer
    audio_outputs = [output, prefix, output[:80 * 44100], base, repeat_phrase(phrase_kick), audit_layer]
    references = []
    for name, audio in zip(names, audio_outputs):
        path = folder / name
        sf.write(path, audio * gain, 44100, subtype='FLOAT')
        references.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': C._file_hash(path),
                           'frames': len(audio), 'sample_rate_hz': 44100, 'channels': 2})
    final_peak, checked = _scan_true_peak(Path(references[0]['path']), len(output) / 44100, float(np.max(np.abs(output * gain))))
    assert checked == references[0]['sha256'] and final_peak['true_peak_dbfs'] <= -1
    delivered_base = sf.read(references[3]['path'], dtype='float32', always_2d=True)[0]
    prepared = sf.read(references[1]['path'], dtype='float32', always_2d=True)[0]
    assert np.array_equal(delivered_base[:phrase_frames], delivered_base[phrase_frames:])
    assert np.array_equal(delivered_base[:cue_start], prepared[:cue_start])
    outside = np.max(np.abs((body - before_support)[np.all(support == 0, axis=1)]))
    assert outside == 0
    refs = unique_original_proofs(held + extra_proofs + [C._proof(r) for r in references])
    C._verify(refs)
    result = {'schema': 'experimental-djai-source-kick-groove-v4', 'status': 'complete', 'audio': references,
       'original_recording': previous['original_recording'], 'original_ingress_frame': ingress,
       'original_frames': len(original), 'intro_frames': prefix_frames, 'cue_start_seconds': cue_start / 44100,
       'handoff_start_seconds': (ingress + handoff_start) / 44100, 'handoff_end_seconds': (ingress + handoff_end) / 44100,
       'handoff_supported_bars': 4, 'selected_four_bar_source': previous['selected_four_bar_source'],
       'source_kick_extraction': extraction, 'kick_donor_intervals': added_intervals, 'planned_source_groove_events': generated_events,
       'native_attack_suppressions': suppressed, 'collision_suppression_fade_frames': 441, 'unsupported_rhythm_start_indices': unsupported,
       'native_drums_preserved_on_original_clock': True, 'native_low_drums_removed': False,
       'synthetic_kick_samples': 0, 'quarter_note_kick_fill': False, 'global_constant_attenuation': gain,
       'true_peak_published': final_peak, 'base_halves_sample_identical': True, 'cue_only_in_final_bar': True,
       'body_outside_added_support_maximum_error': float(outside), 'retained_dependencies': refs,
       'empty_saved_dependencies': previous['empty_saved_dependencies'], 'production_ready': False,
       'limitations': ['Source-derived kick-focused view may retain snare/hat bleed; not perfect kick isolation.',
                      'Predicted bar/downbeat clocks and mapped donor phase remain estimates.',
                      'Native drum sound and timing retained; weak-span donor groove is a deliberate arrangement change.',
                      'Listening smoothness, residual voice and unseen-song generalization are unverified.']}
    write_owned(folder / 'RESULT.json', result, C)
    print(json.dumps({'status': 'complete', 'duration_seconds': len(output) / 44100, 'kick_support_intervals': len(added_intervals),
                      'native_drums_preserved': True, 'synthetic_kick_samples': 0, 'donor_pattern_events': len(generated_events),
                      'unsupported_intervals': len(unsupported), 'final_peak_dbfs': final_peak['true_peak_dbfs']}))


if __name__ == '__main__':
    main()
