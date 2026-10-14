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
    args = parser.parse_args()
    root = args.engine_root.resolve(strict=True)
    deadline = time.monotonic() + 570
    sys.path[:0] = [str(root / 'src'), str(root / 'operator'), str(Path(__file__).resolve().parent)]
    from export_intro import admit_retained
    from demo_assets import admit_backend, check_deadline
    from demo_plan import supported_bars, digest
    from demo_render import write_owned
    from resolve_second_chorus import SavedInputs
    from energy_remake import balance_bass, band, chroma, choose_harmonic, edge_fade, intro_eq, ownership, smooth_gain, combine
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
    folder = root / 'remake-v2-full'
    folder.mkdir(exist_ok=False)
    current_code = []
    for path in sorted(Path(__file__).resolve().parent.glob('*.py')):
        current_code.append(C._proof({'path': str(path), 'bytes': path.stat().st_size, 'sha256': C._file_hash(path)}))
    support_index = max(b for b in bars if b + 4 < len(beats) and supported_bars(bars, b - 4, 2))
    support_end = beats[support_index + 4]
    release_start = beats[support_index]
    prefix_frames = previous['copied_window']['source_end_frame'] - previous['copied_window']['source_start_frame']
    pickup = beats[bars[0]]
    ingress = prefix_frames - pickup
    handoff_index = next(b for b in bars if b + 16 < len(beats) and supported_bars(bars, b, 4))
    handoff_start, handoff_end = beats[handoff_index], beats[handoff_index + 16]
    arrays = {}
    for name in ('drums', 'bass', 'other'):
        with sf.SoundFile(stems[name]['path']) as reader:
            arrays[name] = reader.read(dtype='float64', always_2d=True)
    original = sf.read(source['path'], dtype='float64', always_2d=True)[0]
    if len(original) != source['frames']:
        raise ValueError('Full original source coverage changed.')
    packed = sf.read(root / 'intro-output/right-now-components.wav', dtype='float64', always_2d=True)[0]
    prefix = packed[:, 2:4] + intro_eq(packed[:, :2] + packed[:, 4:6], 44100)
    native_low = band(arrays['drums'][:support_end], 44100, 25, 260)
    donor_low = band(packed[:, :2], 44100, 25, 260)
    donor_positions = [b - previous['copied_window']['source_start_frame'] for b in previous['copied_window']['source_beat_frames'][:-1]]
    # Select a real kick attack near a predicted donor beat, then replay this
    # short drum-stem view on target beats; never a free-running fixed loop.
    candidates = []
    for position in donor_positions:
        lo, hi = max(0, position - 3528), min(len(donor_low), position + 3528)
        energy = np.mean(donor_low[lo:hi] ** 2, axis=1)
        smoothed = np.convolve(energy, np.ones(220) / 220, mode='same')
        onset = lo + int(np.argmax(np.diff(smoothed, prepend=smoothed[0])))
        candidates.append((float(np.max(smoothed)), max(0, onset - 220)))
    _, onset = max(candidates)
    template = edge_fade(donor_low[onset:min(len(donor_low), onset + 13230)], frames=128)
    if len(template) < 4410 or float(np.sqrt(np.mean(template ** 2))) < 1e-5:
        raise ValueError('Actual donor kick sample is unavailable.')
    kick = np.zeros((support_end, 2), dtype='float64')
    for beat in beats:
        if beat >= support_end:
            break
        count = min(len(template), support_end - beat)
        kick[beat:beat + count] += template[:count]
    reference_kick = float(np.sqrt(np.sum(template ** 2) / (2 * np.median(np.diff(beats[:support_index]))))) * 0.8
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
    other_support = np.zeros((support_end, 2), dtype='float64')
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
        other_support[lo:hi] = intro_eq(audio[:, 4:6], 44100)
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
    kick_owned, _ = ownership(np.asarray(native_kick_energy), reference_kick)
    bass_owned, _ = ownership(np.asarray(native_bass_energy), reference_bass)
    anchors = [0] + centers + [support_end - 1]
    own_kick = smooth_gain(anchors, [kick_owned[0]] + list(kick_owned) + [kick_owned[-1]], support_end)
    own_bass = smooth_gain(anchors, [bass_owned[0]] + list(bass_owned) + [bass_owned[-1]], support_end)
    other_gain = np.full(support_end, 0.5)
    output = combine(original, prefix, ingress, native_low, arrays['bass'][:support_end], arrays['other'][:support_end],
                     kick, bass_support, other_support, own_kick, own_bass, other_gain,
                     handoff_start, handoff_end, release_start)
    raw = folder / 'remake-unscaled.wav'
    sf.write(raw, output, 44100, subtype='FLOAT')
    raw_proof = C._proof({'path': str(raw), 'bytes': raw.stat().st_size, 'sha256': C._file_hash(raw)})
    peak, sha = _scan_true_peak(raw, len(output) / 44100, float(np.max(np.abs(output))))
    if sha != raw_proof['sha256']:
        raise ValueError('Raw remake changed during true-peak scan.')
    gain = min(1.0, 10 ** ((TRUE_PEAK_GAIN_TARGET_DBFS - peak['true_peak_dbfs']) / 20))
    published = folder / 'Right Now (Na Na Na) - DJAI Energy Remake v2.wav'
    sf.write(published, output * gain, 44100, subtype='FLOAT')
    output_proof = C._proof({'path': str(published), 'bytes': published.stat().st_size, 'sha256': C._file_hash(published)})
    final_peak, checked = _scan_true_peak(published, len(output) / 44100, float(np.max(np.abs(output * gain))))
    if checked != output_proof['sha256'] or final_peak['true_peak_dbfs'] > -1.0:
        raise ValueError('Remake output true peak or original identity changed.')
    expected = original[support_end:] * gain
    actual = sf.read(published, start=ingress + support_end, dtype='float64', always_2d=True)[0]
    error = float(np.max(np.abs(actual - expected)))
    if len(actual) != len(expected) or error > 1e-7:
        raise ValueError('Post-support full original identity comparison failed.')
    intro_path = folder / 'Right Now (Na Na Na) - EQ Prepared Intro v2.wav'
    sf.write(intro_path, prefix * gain, 44100, subtype='FLOAT')
    opening = folder / 'Right Now (Na Na Na) - Opening Preview v2.wav'
    sf.write(opening, output[:min(len(output), 80 * 44100)] * gain, 44100, subtype='FLOAT')
    for row, ko, bo in zip(decisions, kick_owned, bass_owned):
        row.update(native_kick_ownership=float(ko), native_bass_ownership=float(bo),
                   donor_kick_ownership=1 - float(ko), donor_bass_ownership=1 - float(bo))
    references = []
    for path in (published, intro_path, opening):
        info = sf.info(path)
        references.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': C._file_hash(path),
                           'frames': info.frames, 'sample_rate_hz': info.samplerate, 'channels': info.channels})
    final_proofs = unique_original_proofs(held + current_code + transformed_proofs + [output_proof, raw_proof]
          + [C._proof(r) for r in references])
    C._verify(final_proofs); empty.verify()
    result = {'schema': 'experimental-djai-energy-remake-v2', 'status': 'complete', 'audio': references,
              'original_recording': previous['original_recording'], 'original_frames': source['frames'],
              'original_ingress_frame': ingress, 'intro_frames': prefix_frames,
              'support_original_end_frame': support_end, 'support_original_end_seconds': support_end / 44100,
              'handoff_start_seconds': (ingress + handoff_start) / 44100,
              'handoff_end_seconds': (ingress + handoff_end) / 44100, 'handoff_supported_bars': 4,
              'intro_eq': {'mid_db': -6, 'high_db': -3, 'low_preserved': True, 'bass_stem_gain': 1},
              'global_constant_attenuation': gain, 'true_peak_published': final_peak,
              'post_support_original_identity_max_error': error, 'post_support_compared_frames': len(actual),
              'kick_template': {'donor_start_seconds': (previous['copied_window']['source_start_frame'] + onset) / 44100,
                                'frames': len(template), 'derived_from': 'real separated drums25-260Hz',
                                'reference_kick_rms': reference_kick},
              'reference_bass_rms': reference_bass, 'decisions': decisions,
              'voice_policy': 'Original vocals and residual retained; donor vocal stem excluded.',
              'retained_dependencies': final_proofs, 'empty_saved_dependencies': previous['empty_saved_dependencies'],
              'production_ready': False,
              'limitations': ['Beat/downbeat and harmonic matches are uncalibrated estimates.',
                              'Low-band drum sample is kick-focused, not a certified isolated kick.',
                              'Vocal leakage, exact executed musical phase and listening smoothness remain unverified.',
                              'Weak stem regions reinforced throughout source up to the final supported bar release; original ending retained.']}
    write_owned(folder / 'RESULT.json', result, C)
    check_deadline(deadline)
    print(json.dumps({'status': 'complete', 'duration_seconds': len(output) / 44100,
                      'support_source_end_seconds': support_end / 44100, 'handoff_seconds': (handoff_end - handoff_start) / 44100,
                      'donor_transforms': len(decisions), 'identity_max_error': error}), flush=True)


if __name__ == '__main__':
    main()
