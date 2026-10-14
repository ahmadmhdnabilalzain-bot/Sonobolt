"""Guarded experimental remake of the authorized song using real retained stems."""
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import soundfile as sf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine-root', type=Path, required=True)
    parser.add_argument('--preferred-half', type=int, choices=(0, 1), default=None)
    args = parser.parse_args()
    root = args.engine_root.resolve(strict=True)
    deadline = time.monotonic() + 570
    sys.path[:0] = [str(Path(__file__).resolve().parent), str(root / 'src'), str(root / 'operator')]
    from export_intro import admit_retained
    from demo_assets import admit_backend, check_deadline
    from demo_plan import supported_bars, digest
    from demo_render import write_owned
    from resolve_second_chorus import SavedInputs
    from energy_remake import balance_bass, band, chroma, choose_harmonic, edge_fade, intro_eq, ownership, smooth_gain, combine
    from intro_rules import choose_quiet, repeat_phrase, synth_kick, pulse_schedule, pulse_train, audit_kicks, final_bar_cue
    from djai.prepared_set import intro_contract as C, component_deck as component
    from djai.prepared_set.decision_authority import unique_original_proofs
    from djai.scheduled_render import _scan_true_peak, TRUE_PEAK_GAIN_TARGET_DBFS
    if any(os.environ.get(k) != '2' for k in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')):
        raise ValueError('Existing CPU2 resource guard required.')
    previous_path = root / 'intro-output/RESULT.json'
    previous = json.loads(previous_path.read_text())
    held = admit_retained(C, previous['retained_dependencies'])
    held.append(C._proof({'path': str(previous_path), 'bytes': previous_path.stat().st_size,
                          'sha256': C._file_hash(previous_path)}))
    empty = SavedInputs()
    empty.proofs = {p['reference']['path']: p for p in previous['empty_saved_dependencies']}
    empty.verify()
    sep_path = root / 'analysis/right-now/separation/result.json'
    sep = json.loads(sep_path.read_text())['report']
    lineage = json.loads((root / 'intro-output/lineage.json').read_text())
    beats, bars = lineage['beat_frames'], lineage['bar_beat_indices']
    source = deepcopy(lineage['canonical_source_reference'])
    stems = {r['name']: {**r, 'bytes': Path(r['path']).stat().st_size} for r in sep['stems']}
    folder = root / 'remake-v3'
    folder.mkdir(exist_ok=False)
    current_code = []
    for path in sorted(Path(__file__).resolve().parent.glob('*.py')):
        current_code.append(C._proof({'path': str(path), 'bytes': path.stat().st_size, 'sha256': C._file_hash(path)}))
    for name in ('export_intro', 'demo_assets', 'demo_plan', 'demo_render', 'energy_remake', 'intro_rules'):
        path = Path(sys.modules[name].__file__).resolve()
        if not any(row['path'] == str(path) for row in current_code):
            current_code.append(C._proof({'path': str(path), 'bytes': path.stat().st_size, 'sha256': C._file_hash(path)}))
    support_index = max(b for b in bars if b + 4 < len(beats) and supported_bars(bars, b - 4, 2))
    support_end = beats[support_index + 4]
    release_start = beats[support_index]
    phrase_start = previous['copied_window']['source_beat_frames'][16]
    phrase_end = previous['copied_window']['source_beat_frames'][32]
    phrase_frames = phrase_end - phrase_start
    prefix_frames = 2 * phrase_frames
    pickup = beats[bars[0]]
    ingress = prefix_frames - pickup
    handoff_index = next(b for b in bars if b + 16 < len(beats) and supported_bars(bars, b, 4))
    handoff_start, handoff_end = beats[handoff_index], beats[handoff_index + 16]
    arrays = {}
    for name in ('drums', 'bass', 'other'):
        with sf.SoundFile(stems[name]['path']) as reader:
            arrays[name] = reader.read(dtype='float32', always_2d=True)
    original = sf.read(source['path'], dtype='float32', always_2d=True)[0]
    if len(original) != source['frames']:
        raise ValueError('Full original source coverage changed.')
    packed = sf.read(root / 'intro-output/right-now-components.wav', dtype='float64', always_2d=True)[0]
    observed_phrases = []
    for first in bars:
        if first + 16 < len(beats) and supported_bars(bars, first, 4):
            lo, hi = beats[first], beats[first + 16]
            observed_phrases.append({'first_beat_index': first, 'source_start_frame': lo, 'source_end_frame': hi,
                'drums_rms': float(np.sqrt(np.mean(arrays['drums'][lo:hi] ** 2))),
                'bass_rms': float(np.sqrt(np.mean(arrays['bass'][lo:hi] ** 2))),
                'melody_rms': float(np.sqrt(np.mean(arrays['other'][lo:hi] ** 2)))})
    automatic_choice, quiet_scores = choose_quiet(observed_phrases)
    if args.preferred_half is None:
        chosen = observed_phrases[automatic_choice]
        phrase_start, phrase_end = chosen['source_start_frame'], chosen['source_end_frame']
        phrase_index = chosen['first_beat_index']
    else:
        phrase_start = previous['copied_window']['source_beat_frames'][16 * args.preferred_half]
        phrase_end = previous['copied_window']['source_beat_frames'][16 * (args.preferred_half + 1)]
        phrase_index = beats.index(phrase_start)
    phrase_frames = phrase_end - phrase_start
    prefix_frames = 2 * phrase_frames
    ingress = prefix_frames - pickup
    template = synth_kick(44100)
    local_beats = [b - phrase_start for b in beats[phrase_index:phrase_index + 16]]
    phrase_events = [{'frame': b, 'basis': 'intro_template'} for b in local_beats]
    phrase_kick = pulse_train(template, phrase_events, phrase_frames)
    phrase_drums = arrays['drums'][phrase_start:phrase_end].astype('float64')
    phrase_bass = arrays['bass'][phrase_start:phrase_end].astype('float64')
    # Lead/harmonic OTHER stem is completely absent in this neutral intro.
    phrase_no_kick = intro_eq(phrase_drums - band(phrase_drums, 44100, 25, 260), 44100) * .7
    phrase_no_kick += band(phrase_bass, 44100, 25, 220)
    phrase_no_kick = edge_fade(phrase_no_kick, 128)
    neutral_no_kick = repeat_phrase(phrase_no_kick)
    prefix_kick = repeat_phrase(phrase_kick)
    prefix_base = neutral_no_kick + prefix_kick
    final_bar_start = phrase_frames + beats[phrase_index + 12] - phrase_start
    cue = final_bar_cue(prefix_frames, final_bar_start, 44100)
    prefix = prefix_base + cue
    native_low = band(arrays['drums'], 44100, 25, 260).astype('float32')
    period = 60 * 44100 / lineage['estimated_native_tempo']['bpm']
    body_events = pulse_schedule(beats, source['frames'], period)
    for event in body_events:
        original_frame = event['frame']
        lo, hi = max(0, original_frame - 1102), min(source['frames'], original_frame + 1103)
        signal = np.mean(native_low[lo:hi] ** 2, axis=1)
        smoothed = np.convolve(signal, np.ones(220) / 220, mode='same')
        flux = np.diff(smoothed, prepend=smoothed[0])
        offset = int(np.argmax(flux))
        if float(np.max(smoothed)) > .001 and float(flux[offset]) > 1e-5:
            event['frame'] = lo + offset
        event['predicted_frame'] = original_frame
        event['onset_refinement_frames'] = event['frame'] - original_frame
    if any(a['frame'] >= b['frame'] for a, b in zip(body_events, body_events[1:])):
        raise ValueError('Constrained onset refinement reordered pulses.')
    body_frames = max(source['frames'], body_events[-1]['frame'] + len(template))
    body_kick = pulse_train(template, body_events, body_frames).astype('float32')
    reference_kick = float(np.sqrt(np.mean(template ** 2)))
    available = []
    for index in bars:
        if index + 4 >= len(beats) or not supported_bars(bars, index, 1):
            continue
        lo, hi = beats[index], beats[index + 4]
        audio = arrays['bass'][lo:hi]
        energy = float(np.sqrt(np.mean(audio ** 2)))
        if energy < 0.01:
            continue
        pitch = [chroma(arrays['bass'][beats[i]:beats[i + 1]], 44100, 35, 550) for i in range(index, index + 4)]
        harmony = [chroma(arrays['other'][beats[i]:beats[i + 1]], 44100) for i in range(index, index + 4)]
        available.append({'index': index, 'rms': energy, 'pitch': np.asarray(pitch), 'harmony': np.asarray(harmony)})
    if not available:
        raise ValueError('No genuine rhythmic bass donor available.')
    reference_bass = float(np.median([a['rms'] for a in available])) * 0.75
    backend_path = Path('/usr/bin/rubberband')
    observed = {}
    for flag, name in (('--version', 'version'), ('--help', 'help')):
        job = subprocess.run([str(backend_path), flag], capture_output=True, timeout=10)
        observed[name + '_returncode'] = job.returncode
        observed[name + '_output_sha256'] = hashlib.sha256(job.stdout + job.stderr).hexdigest()
    backend = {'path': str(backend_path), 'bytes': backend_path.stat().st_size, 'sha256': C._file_hash(backend_path),
               'version': '3.1.2', 'capability': 'rubberband_offline_timemap', **observed}
    minimal = [C._source(stems[n]) for n in ('drums', 'bass', 'other')] + current_code
    admit_backend(backend, C, minimal, deadline)
    transformed_proofs = list(minimal)
    bass_support = np.zeros((support_end, 2), dtype='float64')
    other_support = None
    decisions, native_kick_energy, native_bass_energy, centers = [], [], [], []
    # Retain irregular model bars. Divide long intervals into actual predicted
    # pulse groups without inventing anchors or calling them qualified bars.
    target_intervals = [(a, min(a + 4, right)) for left, right in zip(bars, bars[1:])
                        for a in range(left, right, 4) if beats[a] < support_end]
    for ordinal, (first_index, last_index) in enumerate(target_intervals):
        check_deadline(deadline)
        last_index = min(last_index, support_index + 4)
        lo, hi = beats[first_index], min(beats[last_index], support_end)
        if hi <= lo:
            continue
        count = last_index - first_index
        if not 1 <= count <= 4:
            raise ValueError('Observed opening bar interval exceeds the bounded donor phrase.')
        target_harmony = [chroma(arrays['other'][beats[i]:beats[i + 1]], 44100) for i in range(first_index, last_index)]
        # Compare real bass notes AND their original harmonic context per beat.
        harmonic_scores = []
        for a in available:
            _, p = choose_harmonic([a['pitch'][:count]], target_harmony)
            _, h = choose_harmonic([a['harmony'][:count]], target_harmony)
            harmonic_scores.append(0.55 * p + 0.45 * h)
        choice = int(np.argmax(harmonic_scores))
        selected = available[choice]
        start = selected['index']
        window = {'source_start_frame': beats[start], 'source_end_frame': beats[start + count],
                  'source_beat_frames': beats[start:start + count + 1], 'selection': 'per-beat bass/harmonic chroma match'}
        window['window_sha256'] = digest(window)
        authority = {'schema': 'experimental-real-donor-bar-selection-v2', 'window': window,
                     'target_start_frame': lo, 'target_end_frame': hi, 'harmonic_score': harmonic_scores[choice]}
        selected_proof = write_owned(folder / f'donor-{ordinal:02d}-selection.json', authority, C)
        local_proofs = minimal + [selected_proof]
        pack = component._pack_components(authority, str(folder / f'donor-{ordinal:02d}-components.wav'),
                    generated={'window': window}, rows=[stems[n] for n in ('drums', 'bass', 'other')],
                    proofs=deepcopy(local_proofs), publication_schema='experimental-remake-component-pack-v2',
                    publication_status='complete_experimental_donor_components', lineage_reference=selected_proof,
                    vocal_quality_status='excluded_vocal_stem_leakage_unknown')
        source_proof = C._source(pack)
        event = {'event_id': f'donor-{ordinal:02d}', 'logical_track_id': 'right-now', 'asset_kind': 'generated_intro',
                 'output_start_frame': lo, 'output_end_frame': hi,
                 'source_to_output_keyframes': [{'source_frame': s - beats[start], 'output_frame': o}
                         for s, o in zip(beats[start:start + count + 1], beats[first_index:last_index + 1])]}
        event['event_sha256'] = digest(event)
        transformed = component._execute_clock_asset(pack, str(folder / f'donor-{ordinal:02d}-aligned.wav'),
                 event=event, backend_reference=backend, source_proof=source_proof,
                 proofs=local_proofs + [source_proof], deadline=deadline, original=C._buffer([pack, event, backend]))
        audio = sf.read(transformed['path'], dtype='float64', always_2d=True)[0]
        if len(audio) != hi - lo or transformed['tail_correction_frames'] != 0:
            raise ValueError('Actual donor transform lost its exact target interval.')
        # A short edge envelope protects each selected donor occurrence.
        audio = edge_fade(audio, 220)
        balanced_bass, bass_gain = balance_bass(audio[:, 2:4], reference_bass)
        bass_support[lo:hi] = balanced_bass
        transformed_proofs.extend(transformed['retained_dependencies'])
        transformed_proofs.append(C._proof(pack['component_manifest_reference']))
        native_kick_energy.append(float(np.sqrt(np.mean(native_low[lo:hi] ** 2))))
        native_bass_energy.append(float(np.sqrt(np.mean(arrays['bass'][lo:hi] ** 2))))
        centers.append((lo + hi) // 2)
        decisions.append({'target_start_frame': lo, 'target_end_frame': hi, 'observed_beats': count,
                          'donor_start_seconds': beats[start] / 44100, 'harmonic_score': harmonic_scores[choice],
                          'native_kick_rms': native_kick_energy[-1], 'native_bass_rms': native_bass_energy[-1],
                          'selected_donor_bass_rms': selected['rms'], 'transform': transformed})
        decisions[-1].update(render_bass_gain=bass_gain, rendered_donor_bass_rms=float(np.sqrt(np.mean(balanced_bass ** 2))))
        print(json.dumps({'completed_donor_intervals': len(decisions), 'target_end_seconds': hi / 44100}), flush=True)
    bass_owned, _ = ownership(np.asarray(native_bass_energy), reference_bass)
    anchors = [0] + centers + [support_end - 1]
    own_bass = smooth_gain(anchors, [bass_owned[0]] + list(bass_owned) + [bass_owned[-1]], support_end)
    # Rebuild from the original, not by subtracting a mastered v2 waveform.
    body = original.copy()
    body[:support_end] += ((bass_support - arrays['bass'][:support_end]) * (1 - own_bass)[:, None]).astype('float32')
    fade = smooth_gain([0, handoff_start, handoff_end, support_end - 1], [0, 0, 1, 1], support_end)
    body[:support_end] -= (arrays['other'][:support_end] * (.5 * (1 - fade))[:, None]).astype('float32')
    body -= native_low * .85
    # Short bass duck at each new kick leaves attack room without fading kicks.
    duck = np.ones(source['frames'], dtype='float32')
    duck_length = 7938
    duck_shape = .45 + .55 * (1 - np.exp(-np.arange(duck_length) / 2205))
    for event in body_events:
        first = event['frame']; size = min(duck_length, len(duck) - first)
        duck[first:first + size] = np.minimum(duck[first:first + size], duck_shape[:size])
    mixed_bass = arrays['bass'].copy()
    mixed_bass[:support_end] += ((bass_support - mixed_bass[:support_end]) * (1 - own_bass)[:, None]).astype('float32')
    body -= mixed_bass * (1 - duck)[:, None]
    output_frames = ingress + body_frames
    non_kick = np.zeros((output_frames, 2), dtype='float32')
    non_kick[ingress:ingress + len(body)] = body
    instrument = (neutral_no_kick + cue).astype('float32')
    if pickup:
        p = .5 - .5 * np.cos(np.linspace(0, np.pi, pickup))
        instrument[ingress:] *= (1 - p)[:, None]
        non_kick[ingress:prefix_frames] *= p[:, None]
    non_kick[:prefix_frames] += instrument
    kick = np.zeros_like(non_kick)
    kick[:prefix_frames] = prefix_kick
    kick[ingress:ingress + body_frames] += body_kick
    output = non_kick + kick
    raw = folder / 'remake-unscaled.wav'
    sf.write(raw, output, 44100, subtype='FLOAT')
    raw_proof = C._proof({'path': str(raw), 'bytes': raw.stat().st_size, 'sha256': C._file_hash(raw)})
    peak, sha = _scan_true_peak(raw, len(output) / 44100, float(np.max(np.abs(output))))
    if sha != raw_proof['sha256']:
        raise ValueError('Raw remake changed during true-peak scan.')
    gain = min(1.0, 10 ** ((TRUE_PEAK_GAIN_TARGET_DBFS - peak['true_peak_dbfs']) / 20))
    published = folder / 'Right Now (Na Na Na) - Neutral Intro and Continuous Kick v3.wav'
    sf.write(published, output * gain, 44100, subtype='FLOAT')
    output_proof = C._proof({'path': str(published), 'bytes': published.stat().st_size, 'sha256': C._file_hash(published)})
    final_peak, checked = _scan_true_peak(published, len(output) / 44100, float(np.max(np.abs(output * gain))))
    if checked != output_proof['sha256'] or final_peak['true_peak_dbfs'] > -1.0:
        raise ValueError('Remake output true peak or original identity changed.')
    intro_path = folder / 'Right Now (Na Na Na) - Neutral Intro with Final Bar Cue v3.wav'
    sf.write(intro_path, prefix * gain, 44100, subtype='FLOAT')
    base_path = folder / 'Right Now (Na Na Na) - Repeated Intro Base v3.wav'
    sf.write(base_path, prefix_base * gain, 44100, subtype='FLOAT')
    kick_path = folder / 'Right Now (Na Na Na) - Kick Audit Layer v3.wav'
    sf.write(kick_path, kick * gain, 44100, subtype='FLOAT')
    opening = folder / 'Right Now (Na Na Na) - Opening Preview v3.wav'
    sf.write(opening, output[:min(len(output), 80 * 44100)] * gain, 44100, subtype='FLOAT')
    global_events = [{'frame': e['frame'] + half * phrase_frames, 'basis': 'intro_template'}
                     for half in (0, 1) for e in phrase_events]
    global_events += [{**e, 'frame': ingress + e['frame']} for e in body_events]
    audit = audit_kicks(kick, global_events, template, gain)
    if audit['missing_pulses']:
        raise ValueError('Meaningful published kick floor failed.')
    delivered_base = sf.read(base_path, dtype='float32', always_2d=True)[0]
    if not np.array_equal(delivered_base[:phrase_frames], delivered_base[phrase_frames:]):
        raise ValueError('Published four-bar base halves differ.')
    delivered_intro = sf.read(intro_path, dtype='float32', always_2d=True)[0]
    if not np.array_equal(delivered_intro[:final_bar_start], delivered_base[:final_bar_start]):
        raise ValueError('Switch cue changes audio before the final bar.')
    contrasts = []
    for e in global_events:
        lo = e['frame']; hi = min(len(output), lo + 2205)
        k_rms = float(np.sqrt(np.mean(kick[lo:hi] ** 2)))
        b_rms = float(np.sqrt(np.mean(non_kick[lo:hi] ** 2)))
        contrasts.append(k_rms / max(b_rms, 1e-9))
    for row, bo in zip(decisions, bass_owned):
        row.update(native_drum_low_gain=.15, generated_kick_gain=1.0,
                   native_bass_ownership=float(bo), donor_bass_ownership=1 - float(bo))
    references = []
    for path in (published, intro_path, opening, base_path, kick_path):
        info = sf.info(path)
        references.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': C._file_hash(path),
                           'frames': info.frames, 'sample_rate_hz': info.samplerate, 'channels': info.channels})
    final_proofs = unique_original_proofs(held + current_code + transformed_proofs + [output_proof, raw_proof]
          + [C._proof(r) for r in references])
    C._verify(final_proofs); empty.verify()
    result = {'schema': 'experimental-djai-neutral-continuous-kick-v3', 'status': 'complete', 'audio': references,
              'original_recording': previous['original_recording'], 'original_frames': source['frames'],
              'original_ingress_frame': ingress, 'intro_frames': prefix_frames,
              'support_original_end_frame': support_end, 'support_original_end_seconds': support_end / 44100,
              'handoff_start_seconds': (ingress + handoff_start) / 44100,
              'handoff_end_seconds': (ingress + handoff_end) / 44100, 'handoff_supported_bars': 4,
              'intro_eq': {'percussion_mid_db': -6, 'percussion_high_db': -3,
                           'percussion_global_gain': .7, 'other_stem_gain': 0,
                           'bass_lowpass_hz': 220, 'synth_kick_inserted_after_EQ': True},
              'global_constant_attenuation': gain, 'true_peak_published': final_peak,
              'kick_audit': audit, 'kick_contrast_median': float(np.median(contrasts)),
              'kick_contrast_minimum': min(contrasts), 'base_halves_sample_identical': True,
              'cue_only_in_final_bar': True, 'cue_start_seconds': final_bar_start / 44100,
              'selected_four_bar_source': {'start_seconds': phrase_start / 44100, 'end_seconds': phrase_end / 44100,
                   'other_stem_gain': 0, 'preferred_half': args.preferred_half,
                   'automatic_quiet_candidate': observed_phrases[automatic_choice],
                   'selection_basis': 'user preferred half' if args.preferred_half is not None else 'measured quiet phrase ranking'},
              'generated_tail_frames': body_frames - source['frames'],
              'kick_template': {'frames': len(template), 'derived_from': 'original synthesized descending sine and transient fallback',
                                'reference_kick_rms': reference_kick},
              'reference_bass_rms': reference_bass, 'decisions': decisions,
              'voice_policy': 'Original vocals and residual retained; donor vocal stem excluded.',
              'retained_dependencies': final_proofs, 'empty_saved_dependencies': previous['empty_saved_dependencies'],
              'production_ready': False,
              'limitations': ['Beat/downbeat and harmonic matches are uncalibrated estimates.',
                              'Synthesized fallback kick is deliberate added instrumentation.',
                              'Vocal leakage, exact executed musical phase and listening smoothness remain unverified.',
                              'Original source retained as a contribution; persistent kick intentionally changes the ending.',
                              'Synthesized kick/snare/sweep are explicit generated layers, not separated instruments.',
                              'Perceptual audibility is not established by component peak-floor checks.']}
    write_owned(folder / 'RESULT.json', result, C)
    check_deadline(deadline)
    print(json.dumps({'status': 'complete', 'duration_seconds': len(output) / 44100,
                      'support_source_end_seconds': support_end / 44100, 'handoff_seconds': (handoff_end - handoff_start) / 44100,
                      'donor_transforms': len(decisions), 'kick_pulses': audit['pulse_count'],
                      'minimum_kick_peak': audit['minimum_post_master_peak'], 'base_halves_identical': True}), flush=True)


if __name__ == '__main__':
    main()
