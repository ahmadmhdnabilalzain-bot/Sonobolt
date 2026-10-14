"""Task operator: reuse unchanged native intro kernels on one genuine recording."""
import argparse
from copy import deepcopy
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time


def body_identity_start(handoff):
    pickup = handoff['intro_output_end_frame'] - handoff['body_output_start_frame']
    return pickup if pickup else 128


def contract_proofs(saved, contract):
    saved.verify()
    nonempty = [contract._proof(p['reference']) for p in saved.proofs.values() if p['reference']['bytes'] > 0]
    empty = [deepcopy(p) for p in saved.proofs.values() if p['reference']['bytes'] == 0]
    return nonempty, empty


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine-root', type=Path, required=True)
    args = parser.parse_args()
    root = args.engine_root.resolve(strict=True)
    deadline = time.monotonic() + 570
    if any(os.environ.get(k) != '2' for k in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS')):
        raise ValueError('Existing CPU2 resource guard required.')
    sys.path.insert(0, str(root / 'src'))
    sys.path.insert(0, str(root / 'operator'))
    from resolve_second_chorus import SavedInputs, _grid, _native_tempo
    from demo_assets import select_window, pack, check_deadline
    from demo_render import modified_track, write_owned
    C = importlib.import_module('djai.prepared_set.intro_contract')
    component = importlib.import_module('djai.prepared_set.component_deck')
    renderer = importlib.import_module('djai.prepared_set.render_set')
    authority = importlib.import_module('djai.prepared_set.decision_authority')
    saved = SavedInputs()
    sep_ref, sep = saved.stage(root / 'analysis/right-now/separation/result.json', 'separation')
    beat_ref, beat = saved.stage(root / 'analysis/right-now/beat/result.json', 'beat')
    if sep['source'] != beat['source']:
        raise ValueError('Analysis stages belong to different recordings.')
    _, manifest = saved.bind(root / 'BASE-MANIFEST.json', decode=True)
    for row in manifest['files']:
        saved.bind(root / row['name'], {'path': str(root / row['name']), **{k: row[k] for k in ('bytes', 'sha256')}})
    for stage in (sep, beat):
        for row in stage['frozen_dependencies'] + stage['engine_source_at_launch']:
            saved.bind(row['path'], row)
    report = sep['report']
    canonical = Path(report['canonical_path'])
    import numpy as np
    import soundfile as sf
    info = sf.info(canonical)
    source = {'path': str(canonical), 'bytes': canonical.stat().st_size,
              'sha256': report['canonical_sha256'], 'frames': info.frames,
              'sample_rate_hz': info.samplerate, 'channels': info.channels}
    if (info.frames, info.samplerate, info.channels) != (report['canonical_frames'], 44100, 2):
        raise ValueError('Canonical header differs from separation lineage.')
    if beat['report']['source_sha256'] != source['sha256'] or report['source_sha256'] != sep['source']['sha256']:
        raise ValueError('Actual original/canonical analysis identities disagree.')
    beats, bars, reported = _grid(beat['report']['rhythm'], info.frames, 44100)
    tempo = _native_tempo(beats, bars, 44100, reported)
    stems = {}
    for row in report['stems']:
        if row['name'] in stems or row['name'] not in ('drums', 'bass', 'other', 'vocals'):
            raise ValueError('Unexpected separated component.')
        if (row['frames'], row['sample_rate_hz'], row['channels']) != (info.frames, 44100, 2):
            raise ValueError('Stem clock differs from the whole original.')
        if row['time_origin_seconds'] != 0 or row['normalization_applied'] is not False:
            raise ValueError('Stem time origin or normalization differs.')
        stems[row['name']] = {**deepcopy(row), 'bytes': Path(row['path']).stat().st_size}
    if set(stems) != {'drums', 'bass', 'other', 'vocals'}:
        raise ValueError('All four genuine components required.')
    saved.verify()
    proofs, empty_dependencies = contract_proofs(saved, C)
    proofs.append(C._source(source))
    proofs.extend(C._source(row) for row in stems.values())
    operator = Path(__file__).resolve()
    proofs.append(C._proof({'path': str(operator), 'bytes': operator.stat().st_size,
                            'sha256': hashlib.sha256(operator.read_bytes()).hexdigest()}))
    folder = root / 'intro-output'
    folder.mkdir(exist_ok=False)
    lineage = {'schema': 'experimental-single-song-intro-lineage-v1',
               'original_source_reference': sep['source'], 'canonical_source_reference': source,
               'separation_stage_reference': sep_ref, 'rhythm_stage_reference': beat_ref,
               'estimated_native_tempo': tempo, 'beat_frames': beats, 'bar_beat_indices': bars,
               'second_chorus_required': False, 'production_activation': False}
    lineage_ref = write_owned(folder / 'lineage.json', lineage, C)
    proofs.append(lineage_ref)
    track = {'track_id': 'right-now', 'source_reference': source, 'stems': stems,
             'beat_frames': beats, 'bar_beat_indices': bars, 'native_bpm': tempo['bpm'],
             'cue_reference': lineage_ref}
    window = select_window(track, deadline)
    packed = pack(track, window, folder / 'right-now-components.wav', C, component, proofs, deadline)
    edit_folder = folder / 'native-edit'
    edit_folder.mkdir()
    edited = modified_track(track, window, packed, edit_folder, proofs, deadline, C, renderer, authority)
    # Verify every source frame after the declared pickup handoff remains an
    # identity view of the canonical original, with the one reported attenuation.
    handoff = edited['experimental_intro_body_handoffs'][0]
    ingress = handoff['body_output_start_frame']
    end = handoff['intro_output_end_frame']
    identity_start = body_identity_start(handoff)
    covered = 0
    max_error = 0.0
    with sf.SoundFile(canonical) as original, sf.SoundFile(edited['path']) as final:
        original.seek(identity_start)
        final.seek(ingress + identity_start)
        while original.tell() < original.frames:
            check_deadline(deadline)
            block = original.read(16384, dtype='float64', always_2d=True)
            actual = final.read(len(block), dtype='float64', always_2d=True)
            if actual.shape != block.shape:
                raise ValueError('Edited original body lost source frames.')
            max_error = max(max_error, float(np.max(np.abs(actual - block * edited['global_constant_attenuation']))))
            covered += len(block)
    if covered != info.frames - identity_start or max_error > 1e-7:
        raise ValueError('Native full-original sample comparison failed.')
    intro = folder / 'Right Now (Na Na Na) - Generated 8 Bar Intro.wav'
    with sf.SoundFile(packed['path']) as p:
        components = p.read(dtype='float64', always_2d=True)
    summed = components[:, :2] + components[:, 2:4] + components[:, 4:6]
    if not np.isfinite(summed).all():
        raise ValueError('Nonfinite instrumental prefix.')
    from djai.scheduled_render import _scan_true_peak, TRUE_PEAK_GAIN_TARGET_DBFS
    raw_intro = folder / 'instrumental-intro-unscaled.wav'
    sf.write(raw_intro, summed, 44100, subtype='FLOAT')
    raw_intro_ref = C._proof({'path': str(raw_intro), 'bytes': raw_intro.stat().st_size,
                             'sha256': C._file_hash(raw_intro)})
    raw_peak, raw_checked_sha = _scan_true_peak(raw_intro, len(summed) / 44100, float(np.max(np.abs(summed))))
    if raw_checked_sha != raw_intro_ref['sha256']:
        raise ValueError('Raw instrumental prefix changed during peak scan.')
    gain = min(1.0, 10 ** ((TRUE_PEAK_GAIN_TARGET_DBFS - raw_peak['true_peak_dbfs']) / 20))
    sf.write(intro, summed * gain, 44100, subtype='FLOAT')
    intro_ref = C._source({'path': str(intro), 'bytes': intro.stat().st_size,
                          'sha256': C._file_hash(intro), 'frames': len(summed),
                          'sample_rate_hz': 44100, 'channels': 2})
    final_peak, checked_sha = _scan_true_peak(intro, len(summed) / 44100, float(np.max(np.abs(summed * gain))))
    if checked_sha != intro_ref['sha256'] or final_peak['true_peak_dbfs'] > -1.0:
        raise ValueError('Standalone intro peak or source identity failed.')
    final_proofs = authority.unique_original_proofs(proofs + edited['retained_dependencies'] + [intro_ref, raw_intro_ref])
    C._verify(final_proofs)
    saved.verify()
    result = {'schema': 'experimental-single-song-eight-bar-intro-v1', 'status': 'complete',
              'original_recording': sep['source'], 'source_duration_seconds': info.duration,
              'generated_intro_bars': 8, 'meter': 'estimated 4/4',
              'native_tempo_estimate': tempo, 'copied_window': window,
              'edited_track': edited, 'standalone_intro': intro_ref,
              'standalone_intro_true_peak': final_peak,
              'standalone_intro_constant_attenuation': gain, 'standalone_intro_raw_reference': raw_intro_ref,
              'retained_dependencies': final_proofs,
              'empty_saved_dependencies': empty_dependencies,
              'full_body_identity_check': {'compared_frames': covered, 'max_absolute_sample_error': max_error,
                                           'tolerance': 1e-7, 'pickup_handoff_frames': end - ingress,
                                           'comparison_source_start_frame': identity_start,
                                           'zero_pickup_edge_fade_frames': 128 if not end - ingress else 0},
              'vocal_residual_status': 'unknown', 'production_ready': False,
              'reused_kernels': ['select_window', 'pack', 'modified_track', 'render_experimental'],
              'limitations': ['Predicted eight-bar meter and join phase are estimates.',
                              'Excluded vocal stem does not certify absence of vocal leakage.',
                              'Listening quality has not been certified.']}
    write_owned(folder / 'RESULT.json', result, C)
    check_deadline(deadline)
    print(json.dumps({'status': 'complete', 'intro_seconds': len(summed) / 44100,
                      'edit_seconds': edited['frames'] / 44100,
                      'copied_start_seconds': window['source_start_frame'] / 44100,
                      'copied_end_seconds': window['source_end_frame'] / 44100,
                      'body_comparison_max_error': max_error}))


if __name__ == '__main__':
    main()
