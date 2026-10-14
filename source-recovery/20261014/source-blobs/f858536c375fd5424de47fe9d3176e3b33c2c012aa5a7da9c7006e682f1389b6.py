"""Source/text metadata feasibility only; never opens a feature array/model."""
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
held = []


def read(relative):
    path = ROOT / relative
    first = path.stat()
    raw = path.read_bytes()
    last = path.stat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    assert fields(first) == fields(last)
    held.append((path, fields(first), raw))
    return raw, {'path': relative, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    manifest_raw, manifest_ref = read('benchmarks/gtzan-features-pilot/manifest.json')
    manifest = json.loads(manifest_raw)
    selection_raw, selection_ref = read('benchmarks/gtzan-features-pilot/selection.json')
    selection = json.loads(selection_raw)
    assert selection_ref['sha256'] == manifest['selection_sha256']
    assert [x['id'] for x in manifest['items']] == selection['ids'] and len(selection['ids']) == 10
    refs = {'manifest': manifest_ref, 'selection': selection_ref}
    for name, relative in {
        'feature_license': 'benchmarks/gtzan-features-pilot/FEATURE-LICENSE.txt',
        'annotation_license': 'benchmarks/gtzan-features-pilot/ANNOTATION-LICENSE',
        'acquisition_source': 'scripts/fetch_gtzan_features.py',
        'historical_evaluator': 'scripts/evaluate_gtzan_features.py',
        'installed_inference': '.runtime/beat-this-installed-objective-source-current/source/inference.py',
        'installed_model_source': '.runtime/beat-this-installed-objective-source-current/source/model/beat_tracker.py',
        'installed_postprocessor': '.runtime/beat-this-installed-decoder-source-current/source/model/postprocessor.py',
        'original_assessor': '.runtime/guitarset-eight-bar-development-preparation/assess_saved.py',
        'retained_publisher_readme': '.runtime/cloud-reports/beat-this-1.1.0-install-plan.json',
        'original_small0_result': 'benchmarks/gtzan-features-pilot/evaluation-461fef16eb2a4449a5286f645be6fa32/results.json',
        'parent_final0_hash_observation': '.runtime/natural-provider-beat-checkpoint-current.txt',
    }.items():
        _, refs[name] = read(relative)
    cases = []
    for item in manifest['items']:
        rel = 'benchmarks/gtzan-features-pilot/' + item['id']
        ann_raw, ann_ref = read(rel + '.beats')
        assert ann_ref['sha256'] == item['annotation_sha256']
        rows = []
        for line in ann_raw.decode('utf-8').splitlines():
            tokens = line.split()
            assert len(tokens) == 2
            t, p = float(tokens[0]), int(tokens[1])
            assert math.isfinite(t) and t >= 0 and p > 0
            rows.append((t, p))
        assert all(a[0] < b[0] for a, b in zip(rows, rows[1:]))
        starts = [i for i, row in enumerate(rows) if row[1] == 1]
        cycles = [rows[a:b] for a, b in zip(starts, starts[1:])]
        complete = [list(range(1, len(cycle) + 1)) == [r[1] for r in cycle] for cycle in cycles]
        cases.append({
            'id': item['id'], 'genre': item['genre'],
            'feature': {'path': rel + '.npy', 'bytes_from_local_stat_only': (ROOT / (rel + '.npy')).stat().st_size,
                        'sha256_declared_original_manifest': item['feature_sha256'],
                        'shape_declared_original_manifest': item['feature_shape'],
                        'dtype_declared_original_manifest': item['feature_dtype'],
                        'bundle_member': item['bundle_member'], 'current_array_body_read': False},
            'annotation': ann_ref, 'annotation_columns': ['seconds', 'position'],
            'reference_events': len(rows), 'reference_position1_events': len(starts),
            'observed_closed_cycle_lengths': sorted(set(map(len, cycles))),
            'closed_cycles_with_consecutive_positions': sum(complete),
            'potential_eight_closed_position_cycle_windows': sum(all(complete[i:i+8]) for i in range(max(0, len(complete)-7))),
            'explicit_beat_unit': None, 'native_audio_header': None,
            'last_reference_seconds': rows[-1][0],
            'timing_label_inspected_in_development': True,
        })
    result = {
        'schema': 'gtzan-final0-feature-feasibility-v1',
        'status': 'source_compatible_feature_inference_with_explicit_scoring_adapter_required',
        'references': refs, 'fixed_cases': cases,
        'compatibility': {
            'publisher_feature_input': 'Retained official README identifies Zenodo13922116 spectrogram NPZ/track.npy as the official evaluation input, including GTZAN final0 commands. Existing acquisition selects unchanged members from that exact archive.',
            'installed_api': 'beat_this.inference.Spect2Frames(checkpoint_path=exact_existing_final0_path, device=cpu, float16=False)',
            'representation': 'Unchanged publisher float16 T x 128, cast float32 once. No normalization, resampling, interpolation, recomputed mel bins, cropping, offset, padding outside official Spect2Frames, or gain changes.',
            'official_split': {'chunk_size': 1500, 'border_size': 6, 'overlap_mode': 'keep_first', 'frames_per_second': 50},
            'frontend_scope': 'Feature-domain model evaluation only. Does not verify native-waveform decoder or current Audio2Frames frontend equality.',
            'runtime_scope': 'Static interface compatibility. Arrays, checkpoint and dependencies require exact fresh source/hash/header/finite checks by the eventual root-controlled run; none were loaded here.',
        },
        'fixed_next_experiment': {
            'scope': 'All ten original entries in original order; development comparison, no post-result subset selection.',
            'checkpoint': {'path': '/workspaces/djai-engine/.runtime/beat-this-final0-acquisition/final0.ckpt', 'bytes': 81058141, 'sha256': '8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331'},
            'loading': 'Require existing original exact checkpoint before loading its explicit absolute path. No shortname or missing-path fallback that could download. Refuse any unavailable dependency.',
            'inference': 'One loaded final0 model, ten full feature entries; seal all complete logits and both fixed official minimal/DBN predictions before parsing annotations for scoring. No new audio, model acquisition, separation or customer render.',
            'postprocessing': 'Installed official Postprocessor minimal and DBN at fps50, unchanged DBN groups3/4, min55/max215, lambda100 and original madmom defaults. Report both; no winner chosen from labels. Unsupported meter/unit is not silently broadened.',
            'resources': {'whole_seconds': 600, 'analysis_deadline_seconds': 510, 'render_reserve_seconds': 90, 'cpu_threads': 2, 'process_tree_mib': 3072, 'available_floor_mib': 256, 'minimum_launch_mib': 1536},
            'budget_caveat': 'No current-final0 ten-entry timing prediction or promise of fit. One whole original deadline; no per-entry reset/retry. Preserve any partial result and incomplete coverage explicitly.',
        },
        'scoring_boundary': {
            'unchanged_wrapper_applicable': False,
            'exact_blocker': 'score_reference requires complete native-soxr artifact, mono44100 native frame count and JAMS file duration plus positive explicit measure/num_beats/beat_units. GTZAN .beats has only seconds and position. Feature-frame extent is not a native header, and beat-unit/meter/measure fields must not be fabricated.',
            'minimum_legitimate_adapter': 'Keep original assessor immutable. Reuse its exact chronological one-to-one event matching and 70ms tolerances. A separately declared feature-domain adapter can enumerate every eight complete consecutive position cycles bounded by nine actual position1 events; require each original cycle position sequence 1..N, all beats/endpoints matched consecutively with no extra predictions. Preserve incomplete cycles and zero denominators. Count annotated-position-cycle correspondence, not explicit meter/unit-qualified eight bars.',
            'no_label_fitting': 'No initial/final event trimming, inferred endpoints, time offset, threshold fitting, reference-selected decoder or per-genre weights. Freeze adapter before new predictions.',
        },
        'rights_and_training_scope': {
            'features': 'Publisher spectrograms CC BY4 with existing attribution; no original recordings acquired or original-audio rights claim.',
            'annotations': 'Existing MIT text annotations at the pinned publisher commit.',
            'training': 'Installed official inference docstring states final0 excludes GTZAN at dataset level. Song/artist cross-dataset overlap and actual checkpoint training membership are not independently proven here.',
            'development': 'All labels and old small0 results have already been inspected. This fixed ten-entry comparison is development evidence, not fresh heldout generalization.',
            'old_results': 'Original small0 checkpoint6074be.../8451101 and scores remain literal historical results. No current final0 result exists from this review.',
        },
        'executed': {'source_and_small_text_metadata_only': True, 'feature_array_reads': 0, 'checkpoint_reads': 0, 'target_imports': 0, 'tests': 0, 'model_calls': 0, 'cloud_calls': 0},
    }
    for path, stamp, raw in held:
        s = path.stat()
        assert stamp == (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        assert path.read_bytes() == raw
        s = path.stat()
        assert stamp == (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    raw = (json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)+'\n').encode()
    output = HERE / 'FEASIBILITY.json'
    with output.open('xb') as stream:
        stream.write(raw)
    assert output.read_bytes() == raw
    print(json.dumps({'path': str(output), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'reference_cycle_windows': {r['id']: r['potential_eight_closed_position_cycle_windows'] for r in cases}}))


if __name__ == '__main__':
    main()
