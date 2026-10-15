"""Opt-in rendering from independently admitted, retained demixed diagnostics.

This adapter performs no inference, model acquisition or provider request. Its
committed evidence authority must be prepared after independent actual review.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import time

RATE = 44100
STEMS = ('source', 'vocals', 'drums', 'bass', 'piano', 'guitar', 'other')
CHECKPOINT = {'bytes': 37235863,
    'sha256': '1940a5034bb2bb7860c1a3219d359906913be88c915f6135a5ce8382c239d738',
    'git_blob_sha1': '51a63b49cddfd4b295982cb6d6c80454754725a0',
    'publisher_SHA256_available': False,
    'immutable_publisher_commit': '063667fc9e4e11507f9d76dc1154d9db953a85eb'}
LIMITS = {'process_tree_mib': 3072, 'available_floor_mib': 256,
          'deadline_seconds': 600, 'minimum_launch_mib': 1536}
REPORTS = ('DEMIXED-RESULT.json', 'INPUTS.json', 'FEATURES.json', 'POSTERIOR.json',
           'PEAK-HYPOTHESIS.json', 'CUE-COMPARISON.json',
           'RAW-LOGITS.npy', 'PROBABILITIES.npy',
           'analysis/common/NORMALIZATION-RESULT.json')
POLICY = 'retained_demixed_external_rhythm_v1'


def identity(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('retained_regular_file_required')
    with path.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'bytes': path.stat().st_size, 'sha256': sha}


def save(path, value):
    with Path(path).open('x', encoding='utf8', newline='\n') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write('\n')


def read(path, cap=4 * 1024**2):
    if identity(path)['bytes'] > cap:
        raise ValueError('retained_JSON_bound_exceeded')
    return json.loads(Path(path).read_bytes())


def owned(root, relative):
    if type(relative) is not str or '\\' in relative:
        raise ValueError('retained_relative_path_invalid')
    parts = PurePosixPath(relative)
    if parts.is_absolute() or not parts.parts or any(x in ('', '.', '..') for x in parts.parts):
        raise ValueError('retained_relative_path_invalid')
    root = Path(root).resolve(strict=True)
    path = root.joinpath(*parts.parts)
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root):
        raise ValueError('retained_path_escapes_admitted_root')
    # Reject parent symlinks too; a resolved-in-root link is still not authority.
    if any(parent.is_symlink() for parent in (path, *path.parents) if parent != root.parent):
        raise ValueError('retained_symlink_path_forbidden')
    return path


def local(name):
    spec = importlib.util.spec_from_file_location('retained_demixed_' + name,
        Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def committed_authority(path, repo):
    path = Path(path).absolute()
    repo = Path(repo).resolve(strict=True)
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to(repo):
        raise ValueError('retained_authority_must_be_committed_in_repository')
    relative = path.resolve().relative_to(repo).as_posix()
    blob = subprocess.run(['git', '-C', str(repo), 'show', 'HEAD:' + relative],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15).stdout
    if blob != path.read_bytes():
        raise ValueError('retained_authority_differs_from_current_commit')
    value = read(path)
    if (value.get('schema') != 'playlist24-retained-demixed-render-evidence-v1'
            or value.get('status') != 'independently_reviewed_actual_diagnostic'
            or value.get('musical_acceptance') is not False
            or value.get('professional_audio_review_passed') is not False):
        raise ValueError('retained_authority_schema_invalid')
    actual = value.get('actual', {})
    if (any(type(actual.get(k)) is not int or actual[k] <= 0 for k in
            ('run_id', 'run_attempt', 'artifact_id', 'artifact_bytes'))
            or actual.get('run_status') != 'completed' or actual.get('run_conclusion') != 'success'
            or type(actual.get('head_sha')) is not str or len(actual['head_sha']) != 40
            or any(c not in '0123456789abcdef' for c in actual['head_sha'])
            or type(actual.get('artifact_sha256')) is not str or len(actual['artifact_sha256']) != 64
            or any(c not in '0123456789abcdef' for c in actual['artifact_sha256'])
            or type(actual.get('artifact_name')) is not str or not actual['artifact_name']):
        raise ValueError('retained_actual_run_artifact_authority_invalid')
    return value


def canonical_inventory(repo):
    return {path.relative_to(repo).as_posix(): identity(path)['sha256']
            for path in sorted((repo / 'src/djai').rglob('*.py'))}


def renderer_compatibility(diagnostic_code, editing_code):
    """Bind the original diagnostic renderer and one explicitly reviewed edit."""
    names = {'launch', 'normalize', 'diagnose_demixed', 'runner', 'batch_render'}
    if (type(diagnostic_code) is not dict or set(diagnostic_code) != names
            or any(diagnostic_code[name] != editing_code[name] for name in names - {'runner'})):
        raise ValueError('retained_runtime_or_source_provenance_changed')
    if diagnostic_code['runner'] == editing_code['runner']:
        return None
    path = Path(__file__).with_name('SEPARATE-TAIL-COMPATIBILITY.json')
    record = read(path)
    if (record.get('schema') != 'playlist24-separate-tail-renderer-compatibility-v1'
            or type(record.get('policy_version')) is not int or record['policy_version'] != 1
            or record.get('contract') != 'separate_local_tail_grid_render_saved_v1'
            or record.get('AST_normalization') != 'omit_empty_type_params_only'
            or record.get('diagnostic_renderer') != diagnostic_code['runner']
            or record.get('editing_renderer') != editing_code['runner']):
        raise ValueError('retained_renderer_compatibility_record_invalid')
    literal = owned(Path(__file__).parent, record['literal_predecessor']['path'])
    raw = literal.read_bytes()
    if (identity(literal) != diagnostic_code['runner']
            or identity(literal) != {k: record['literal_predecessor'][k] for k in ('bytes', 'sha256')}
            or hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest()
                != record.get('diagnostic_renderer_git_blob_sha1')):
        raise ValueError('retained_renderer_literal_predecessor_invalid')
    current = Path(__file__).with_name('runner.py')
    old_tree, new_tree = ast.parse(raw), ast.parse(current.read_bytes())
    def preserved(tree):
        module = ast.Module(body=[node for node in tree.body
            if not isinstance(node, ast.FunctionDef) or node.name != 'render_saved'], type_ignores=[])
        for node in ast.walk(module):
            if getattr(node, 'type_params', []):
                raise ValueError('retained_renderer_preserved_AST_changed')
            if 'type_params' in node._fields:
                node._fields = tuple(name for name in node._fields if name != 'type_params')
        return ast.dump(module)
    before, after = preserved(old_tree), preserved(new_tree)
    if (before != after or hashlib.sha256(before.encode()).hexdigest()
            != record.get('preserved_module_AST_sha256')):
        raise ValueError('retained_renderer_preserved_AST_changed')
    return {'contract': record['contract'], 'policy_version': 1,
        'compatibility_record_identity': identity(path), 'literal_predecessor_identity': identity(literal),
        'diagnostic_renderer_identity': diagnostic_code['runner'],
        'editing_renderer_identity': editing_code['runner'],
        'preserved_module_AST_sha256': record['preserved_module_AST_sha256'],
        'new_render_behavior_is_not_legacy_actual_qualification': True}


def guard_inventory(rows):
    if type(rows) is not dict:
        raise ValueError('retained_guard_inventory_invalid')
    result = {}
    for path, sha in rows.items():
        if type(path) is not str or path.count('/src/djai/') != 1:
            raise ValueError('retained_guard_inventory_invalid')
        relative = 'src/djai/' + path.split('/src/djai/', 1)[1]
        if relative in result or any(x in ('', '.', '..') for x in relative.split('/')):
            raise ValueError('retained_guard_inventory_invalid')
        result[relative] = sha
    return result


def evidence(artifact_root, authority, order, grid_policy, repo):
    case = authority.get('cases', {}).get(str(order))
    if type(case) is not dict or case.get('authorized_grid_policy') != grid_policy:
        raise ValueError('retained_case_not_independently_authorized')
    expected_files = case.get('files')
    cue_name = 'DEMIXED-' + grid_policy + '-CUE.json'
    if type(expected_files) is not dict:
        raise ValueError('retained_case_file_authority_invalid')
    directory = case.get('directory')
    case_root = owned(artifact_root, directory)
    paths = {}
    reference_names = ()
    if 'outro_clock' in case:
        clock = case['outro_clock']
        if (type(clock) is not dict or set(clock) != {'reference_report', 'grid_policy',
                'reference_grid_identity', 'source_identity', 'native_frames', 'sample_rate_hz', 'provenance'}
                or clock['reference_report'] != directory + '/REFERENCE-CUE.json'
                or clock['grid_policy'] != 'local_observed'):
            raise ValueError('retained_explicit_outro_clock_authority_invalid')
        reference_names = ('REFERENCE-CUE.json',)
    for name in (*REPORTS, cue_name, *reference_names):
        relative = directory + '/' + name
        path = owned(artifact_root, relative)
        if identity(path) != expected_files.get(relative):
            raise ValueError('retained_diagnostic_identity_mismatch')
        paths[name] = path
    guard = case.get('guard', {})
    for name in ('result', 'stdout', 'stderr'):
        relative = guard.get(name)
        path = owned(artifact_root, relative)
        if identity(path) != expected_files.get(relative):
            raise ValueError('retained_guard_file_identity_mismatch')
        paths['guard_' + name] = path
    g = read(paths['guard_result'])
    command = g.get('command', [])
    if (g.get('status') != 'complete' or type(g.get('returncode')) is not int or g['returncode'] != 0
            or g.get('source_inventory_unchanged') is not True or g.get('limits') != LIMITS
            or g.get('error') is not None or type(command) is not list
            or command[:3] != ['python', '-B', 'development/playlist24-engine/diagnose_demixed.py']
            or command.count('--order') != 1
            or command[command.index('--order') + 1:command.index('--order') + 2] != [str(order)]
            or guard_inventory(g.get('source_hashes_at_launch')) != canonical_inventory(repo)):
        raise ValueError('retained_original_guard_not_qualified')
    measured = [g.get(k) for k in ('elapsed_seconds', 'peak_process_tree_rss_mib',
                                  'minimum_sampled_available_memory_mib')]
    if (any(type(x) not in (int, float) or not math.isfinite(x) for x in measured)
            or not 0 < measured[0] <= 600 or not 0 < measured[1] <= 3072 or measured[2] < 256):
        raise ValueError('retained_original_guard_resource_evidence_invalid')
    for name in ('stdout', 'stderr'):
        row = identity(paths['guard_' + name])
        if row['sha256'] != g.get(name + '_sha256'):
            raise ValueError('retained_original_guard_stream_mismatch')
    inventory = g.get('source_hashes_after')
    if inventory is not None and guard_inventory(inventory) != canonical_inventory(repo):
        raise ValueError('retained_final_guard_inventory_changed')
    docs = {name: read(path) for name, path in paths.items() if name.endswith('.json')}
    result, inputs, post = (docs[name] for name in ('DEMIXED-RESULT.json', 'INPUTS.json', 'POSTERIOR.json'))
    if (result.get('schema') != 'playlist24_demixed_diagnostic_v1'
            or result.get('status') != 'demixed_diagnostic_complete' or result.get('order') != order
            or result.get('checkpoint') != CHECKPOINT or post.get('checkpoint') != CHECKPOINT
            or result.get('renderer_activation') is not False or result.get('musical_acceptance') is not False
            or result.get('professional_qualified') is not False
            or result.get('posterior_identity') != identity(paths['POSTERIOR.json'])
            or result.get('cue_comparison_identity') != identity(paths['CUE-COMPARISON.json'])
            or result.get('shared_case_allowance_seconds') != 600 or result.get('memory_mib') != 3072
            or any(result.get(k) != 0 for k in ('model_downloads_during_case', 'provider_requests', 'audio_exports'))
            or inputs.get('schema') != 'demixed_seven_native_common_inputs_v1'
            or inputs.get('order') != order or set(inputs.get('files', {})) != set(STEMS)
            or set(inputs.get('whole_PCM', {})) != set(STEMS)):
        raise ValueError('retained_completed_diagnostic_binding_invalid')
    cue = docs[cue_name]
    comparison = docs['CUE-COMPARISON.json'].get('demixed_' + grid_policy, {})
    if (cue.get('status') != 'cue_estimate_returned_not_accepted'
            or cue.get('musical_acceptance') is not False or cue.get('refusal_diagnostics') != []
            or comparison.get('status') != cue['status']
            or comparison.get('report_identity') != identity(paths[cue_name])):
        raise ValueError('retained_selected_cue_was_not_returned')
    return paths, docs, cue


def separate_outro_rhythm(case, authority, docs, source_identity, frames):
    """Use the entire retained historical grid, never a composite or old cue."""
    clock = case['outro_clock']
    reference = docs['REFERENCE-CUE.json']
    comparison = docs['CUE-COMPARISON.json'].get('reference_retained_final0', {})
    provenance = clock.get('provenance')
    if (clock.get('source_identity') != source_identity
            or type(clock.get('native_frames')) is not int or clock['native_frames'] != frames
            or type(clock.get('sample_rate_hz')) is not int or clock['sample_rate_hz'] != RATE
            or clock.get('reference_grid_identity') != comparison.get('grid_file_identity')
            or type(provenance) is not dict or provenance.get('schema') != 'retained_final0_reference_grid_origin_v1'
            or provenance.get('original_grid_identity') != clock['reference_grid_identity']
            or provenance.get('carrier_diagnostic_run_id') != authority['actual']['run_id']
            or provenance.get('carrier_reference_report_member') != clock['reference_report']
            or provenance.get('original_cue_status') != reference.get('status')
            or provenance.get('original_cue_reason') != reference.get('reason_code')
            or provenance.get('musical_phase_verified') is not False):
        raise ValueError('retained_outro_clock_origin_or_native_binding_invalid')
    grid = reference.get('grid')
    if (type(grid) is not dict or grid.get('status') != 'estimated'
            or grid.get('grid_policy') != 'local_observed' or grid.get('source_sha256') != source_identity['sha256']
            or type(grid.get('sample_rate_hz')) is not int or grid['sample_rate_hz'] != RATE
            or type(grid.get('beats_per_bar')) is not int or grid['beats_per_bar'] not in (3, 4, 6)):
        raise ValueError('retained_outro_grid_source_binding_invalid')
    for name in ('beat_frames', 'downbeat_frames'):
        values = grid.get(name)
        if (type(values) is not list or len(values) < 2
                or any(type(x) is not int or not 0 <= x < frames for x in values)
                or any(b <= a for a, b in zip(values, values[1:]))):
            raise ValueError('retained_outro_grid_native_events_invalid')
    return {'status': 'complete', 'source_sha256': source_identity['sha256'],
        'source_frames': frames, 'sample_rate_hz': RATE, 'native_grid': grid,
        'analysis': {'rhythm': {'status': 'estimated', 'method': grid.get('method'),
            'beats_seconds': [x / RATE for x in grid['beat_frames']],
            'downbeats_seconds': [x / RATE for x in grid['downbeat_frames']]}},
        'candidate_analysis': {'policy': 'retained_final0_reference_outro_clock_v1',
            'origin': provenance, 'reference_grid_identity': clock['reference_grid_identity'],
            'reference_report_identity': comparison['report_identity'],
            'original_cue_reused': False, 'events_composited_or_projected': False,
            'musical_acceptance': False, 'professional_qualified': False}}


def retained_hypothesis(paths, docs, frames, D):
    import numpy as np
    count = (frames + D.FFT) // D.HOP + 1
    post, features = docs['POSTERIOR.json'], docs['FEATURES.json']
    if (post.get('schema') != 'demixed_raw_posterior_diagnostic_v1'
            or post.get('shape') != [count, 2] or post.get('native_frames') != frames
            or type(post.get('native_rate_hz')) is not int or post['native_rate_hz'] != RATE
            or post.get('logits_identity') != identity(paths['RAW-LOGITS.npy'])
            or post.get('probabilities_identity') != identity(paths['PROBABILITIES.npy'])
            or features.get('shape') != [5, count, 128] or features.get('FFT') != 4096
            or features.get('hop') != 1024 or features.get('center_argument') is not False
            or features.get('explicit_zero_pad_each_side') != 4096
            or features.get('complex_stereo_mean_before_magnitude_squared') is not True
            or features.get('stream_roles') != [list(x) for x in D.STREAMS]
            or post.get('clock') != features.get('clock')
            or post.get('clock', {}).get('output_offset_correction_applied') is not False
            or post.get('vendor') != D.vendor_evidence()):
        raise ValueError('retained_posterior_native_feature_binding_invalid')
    arrays = {}
    for name in ('RAW-LOGITS.npy', 'PROBABILITIES.npy'):
        if identity(paths[name])['bytes'] > 1024**2:
            raise ValueError('retained_array_file_bound_exceeded')
        value = np.load(paths[name], mmap_mode='r', allow_pickle=False)
        if value.dtype != np.float32 or value.shape != (count, 2) or not np.isfinite(value).all():
            raise ValueError('retained_array_shape_or_values_invalid')
        arrays[name] = value
    raw, probabilities = arrays['RAW-LOGITS.npy'], arrays['PROBABILITIES.npy']
    if hashlib.sha256(np.asarray(raw, dtype='<f4').tobytes()).hexdigest() != post.get('raw_float32_logits_sha256'):
        raise ValueError('retained_raw_logit_bytes_invalid')
    # Reproduce the original CPU float32 sigmoid, not a different decoder.
    import torch
    if not np.array_equal(torch.from_numpy(raw.copy()).sigmoid().numpy(), probabilities):
        raise ValueError('retained_probabilities_not_exact_recorded_sigmoid')
    peaks = D.peak_hypothesis(probabilities, frames)
    if peaks != docs['PEAK-HYPOTHESIS.json']:
        raise ValueError('retained_peak_hypothesis_not_reproduced')
    return peaks


def render_retained(artifact_root, expected_sources, diagnostic_root, diagnostic_admission,
                    evidence_authority, work_root, *, order, grid_policy='local_observed',
                    tail_policy='terminal_endpoint'):
    """One explicit candidate; any evidence/cue/render refusal ends this attempt."""
    started = time.monotonic()
    repo = Path(__file__).resolve().parents[2]
    root = Path(work_root).absolute()
    inputs = (Path(artifact_root), Path(diagnostic_root))
    if (type(order) is not int or not 1 <= order <= 30 or grid_policy != 'local_observed'
            or tail_policy not in ('legacy', 'terminal_transition', 'terminal_candidates', 'ending_pulse', 'terminal_endpoint')):
        raise ValueError('retained_explicit_policy_or_order_invalid')
    if any(os.environ.get(k) for k in ('GH_TOKEN', 'GITHUB_TOKEN', 'MVSEP_API_KEY')):
        raise ValueError('retained_credentials_must_not_be_injected')
    if root.is_symlink() or any(root.resolve().is_relative_to(p.resolve(strict=True)) for p in inputs):
        raise ValueError('retained_work_root_inside_input_artifact')
    authority = committed_authority(evidence_authority, repo)
    authority_before = identity(evidence_authority)
    admission = read(diagnostic_admission)
    admission_before = identity(diagnostic_admission)
    actual = authority['actual']
    admission_fields = {'run': actual['run_id'], 'head': actual['head_sha'],
        'attempt': actual['run_attempt'], 'artifact_id': actual['artifact_id'],
        'artifact_name': actual['artifact_name'], 'archive_bytes': actual['artifact_bytes'],
        'archive_sha256': actual['artifact_sha256']}
    if (admission.get('schema') != 'playlist24-fixed-demixed-artifact-v1'
            or any(admission.get(key) != value for key, value in admission_fields.items())
            or admission.get('authority_identity') != authority_before
            or admission.get('all_members_CRC_verified') is not True
            or admission.get('all_paths_verified') is not True
            or admission.get('extracted_evidence_only_no_audio_or_model') is not True):
        raise ValueError('retained_actual_artifact_admission_mismatch')
    paths, docs, selected_cue = evidence(diagnostic_root, authority, order, grid_policy, repo)
    evidence_before = {name: identity(path) for name, path in paths.items()}
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    L, N, D, R, B = (local(name) for name in ('launch', 'normalize', 'diagnose_demixed', 'runner', 'batch_render'))
    modules = dict(launch=L, normalize=N, diagnose_demixed=D, runner=R, batch_render=B)
    code_before = {name: identity(module.__file__) for name, module in modules.items()}
    code_before['render_demixed_retained'] = identity(__file__)
    phase, success, failure, binding = 'admission', None, None, {}
    def remaining():
        if time.monotonic() - started >= 600:
            raise ValueError('retained_shared_deadline_exhausted')
    try:
        if shutil.disk_usage(root).free < 3 * 1024**3:
            raise ValueError('retained_disk_headroom_insufficient')
        # Reproduction requires the recorded decoder/library environment exactly.
        import importlib.metadata
        versions = {name: importlib.metadata.version(name) for name in
                    ('librosa', 'numpy', 'scipy', 'soundfile', 'torch')}
        if versions != docs['POSTERIOR.json'].get('installed_dependency_versions'):
            raise ValueError('retained_runtime_or_source_provenance_changed')
        compatibility = renderer_compatibility(docs['POSTERIOR.json'].get('code_provenance'), code_before)
        pins = read(expected_sources)
        rows = pins.get('files', [])
        if (pins.get('schema') != 'playlist24-original-source-pins-v1' or len(rows) != 30
                or [x.get('order') for x in rows] != list(range(1, 31))):
            raise ValueError('retained_original_source_pins_invalid')
        original = {k: rows[order - 1][k] for k in ('bytes', 'sha256')}
        if original != docs['INPUTS.json'].get('original_source_identity'):
            raise ValueError('retained_original_source_identity_mismatch')
        pins_before = identity(expected_sources)
        phase = 'seven_complete_inputs'
        with D.offline():
            manifest, recovery = L.restore_saved_stems(artifact_root, root / 'analysis', order=order,
                expected_source_sha256=original['sha256'], expected_source_bytes=original['bytes'])
            normalized = N.normalize(manifest, root / 'analysis/common')
            common = root / 'analysis/common'
            data = read(common / 'PRIVATE-COMMON-STEMS.json')
            frames = normalized.get('common_frames')
            prior_normalized = docs['analysis/common/NORMALIZATION-RESULT.json']
            if (type(frames) is not int or not 20 * RATE <= frames <= 600 * RATE
                    or normalized.get('sample_rate_hz') != RATE or normalized.get('channels') != 2
                    or normalized.get('status') != 'seven_common_rate_files_equal_length'
                    or data.get('schema') != 'playlist24-private-common-stems-v1'
                    or data.get('order') != order or set(data.get('files', {})) != set(STEMS)):
                raise ValueError('retained_seven_input_clock_invalid')
            if (identity(paths['analysis/common/NORMALIZATION-RESULT.json']) !=
                    docs['INPUTS.json'].get('normalized_result_identity')
                    or prior_normalized.get('order') != order
                    or prior_normalized.get('common_frames') != frames
                    or set(prior_normalized.get('files', {})) != set(STEMS)):
                raise ValueError('retained_original_native_normalization_binding_invalid')
            files, pcm = {}, {}
            for role in STEMS:
                row = data['files'][role]
                path = common / (role + '.wav')
                if (Path(row['path']).resolve(strict=True) != path.resolve(strict=True)
                        or identity(path) != docs['INPUTS.json']['files'][role]
                        or identity(path) != normalized['files'][role]['output_identity']
                        or normalized['files'][role] != prior_normalized['files'][role]):
                    raise ValueError('retained_seven_input_file_binding_invalid')
                files[role] = path
                pcm[role] = D.measure_pcm(path, frames, remaining)
                if pcm[role] != docs['INPUTS.json']['whole_PCM'][role]:
                    raise ValueError('retained_seven_input_whole_PCM_mismatch')
            post, diagnostic = docs['POSTERIOR.json'], docs['DEMIXED-RESULT.json']
            if (post.get('source_identity') != identity(files['source']) or diagnostic.get('source_identity') != identity(files['source'])
                    or diagnostic.get('native_frames') != frames or diagnostic.get('sample_rate_hz') != RATE):
                raise ValueError('retained_diagnostic_source_clock_mismatch')
            phase = 'retained_rhythm_and_cue'
            peaks = retained_hypothesis(paths, docs, frames, D)
            rhythm = {'status': 'complete', 'source_sha256': identity(files['source'])['sha256'],
                'analysis': {'rhythm': {'status': 'estimated', **peaks}},
                'candidate_analysis': {'policy': POLICY, 'model_family': 'demixed_beat_transformer',
                    'actual': authority['actual'], 'posterior_identity': identity(paths['POSTERIOR.json']),
                    'checkpoint': CHECKPOINT, 'supervision': 'retained_actual_original_guard',
                    'BeatThis_supervision_claimed': False, 'musical_accuracy_established': False}}
            save(root / 'RHYTHM.json', rhythm)
            grid = R.grid_from_rhythm(rhythm, identity(files['source'])['sha256'], frames, grid_policy=grid_policy)
            if grid != selected_cue['grid']:
                raise ValueError('retained_grid_not_reproduced')
            import soundfile as sf
            vocals, rate = sf.read(files['vocals'], dtype='float32', always_2d=True)
            if rate != RATE or vocals.shape != (frames, 2):
                raise ValueError('retained_vocal_native_readback_invalid')
            cue = R.select_vocal_cue(vocals, grid)
            del vocals
            if cue != selected_cue.get('cue'):
                raise ValueError('retained_cue_not_reproduced')
            job = read(common / 'PRIVATE-RENDER-JOB.json')
            if set(job) != {'inputs'} or set(job['inputs']) != {'source', 'drums', 'bass', 'other', 'vocals'}:
                raise ValueError('retained_render_job_roles_invalid')
            if any(job['inputs'][role] != {'path': str(files[role]),
                    'sha256': identity(files[role])['sha256']} for role in job['inputs']):
                raise ValueError('retained_render_job_input_binding_invalid')
            job['rhythm'] = {'path': str(root / 'RHYTHM.json'), 'sha256': identity(root / 'RHYTHM.json')['sha256']}
            clock = authority['cases'][str(order)].get('outro_clock')
            if clock is not None:
                reference_path = paths['REFERENCE-CUE.json']
                comparison = docs['CUE-COMPARISON.json'].get('reference_retained_final0', {})
                if identity(reference_path) != comparison.get('report_identity'):
                    raise ValueError('retained_outro_reference_report_identity_invalid')
                tail_rhythm = separate_outro_rhythm(authority['cases'][str(order)], authority, docs,
                    identity(files['source']), frames)
                save(root / 'OUTRO-RHYTHM.json', tail_rhythm)
                job['outro_rhythm'] = {'path': str(root / 'OUTRO-RHYTHM.json'),
                    'sha256': identity(root / 'OUTRO-RHYTHM.json')['sha256'], 'grid_policy': 'local_observed'}
            save(root / 'PRIVATE-DEMIXED-RENDER-JOB.json', job)
            binding = {'policy': POLICY, 'actual': authority['actual'], 'evidence_authority': authority_before,
                'diagnostic_artifact_admission': admission_before,
                'evidence_files': evidence_before, 'seven_files': {role: identity(path) for role, path in files.items()},
                'seven_whole_PCM': pcm, 'normalized_result_identity': identity(common / 'NORMALIZATION-RESULT.json'),
                'rhythm_identity': identity(root / 'RHYTHM.json'),
                'private_job_identity': identity(root / 'PRIVATE-DEMIXED-RENDER-JOB.json'),
                'code': code_before, 'installed_dependency_versions': versions,
                'grid_policy': grid_policy, 'tail_policy': tail_policy,
                'review_policy': 'reference_engineering', 'musical_acceptance': False,
                'professional_qualified': False, 'BeatThis_supervision_claimed': False}
            if compatibility is not None:
                binding['renderer_compatibility'] = compatibility
            if clock is not None:
                binding['separate_outro_clock'] = {'authority': clock,
                    'rhythm_identity': identity(root / 'OUTRO-RHYTHM.json')}
            save(root / 'DEMIXED-RENDER-BINDING.json', binding)
            remaining()
            phase = 'unchanged_renderer'
            rendered = R.render_saved(job, root / 'render', review_policy='reference_engineering',
                tail_policy=tail_policy, grid_policy=grid_policy)
            remaining()
            phase = 'final_bindings'
            if (identity(evidence_authority) != authority_before or identity(expected_sources) != pins_before
                    or identity(diagnostic_admission) != admission_before
                    or any(identity(path) != evidence_before[name] for name, path in paths.items())
                    or any(identity(path) != binding['seven_files'][role] for role, path in files.items())
                    or identity(root / 'RHYTHM.json') != binding['rhythm_identity']
                    or identity(root / 'PRIVATE-DEMIXED-RENDER-JOB.json') != binding['private_job_identity']
                    or any(identity(module.__file__) != code_before[name] for name, module in modules.items())
                    or identity(__file__) != code_before['render_demixed_retained']):
                raise ValueError('retained_input_evidence_or_code_changed')
            if compatibility is not None and renderer_compatibility(
                    docs['POSTERIOR.json']['code_provenance'], code_before) != compatibility:
                raise ValueError('retained_renderer_compatibility_changed')
            if clock is not None:
                if (identity(root / 'OUTRO-RHYTHM.json') != binding['separate_outro_clock']['rhythm_identity']
                        or read(root / 'render/OUTRO-GRID.json') != tail_rhythm['native_grid']
                        or rendered.get('outro_clock', {}).get('rhythm_identity') != identity(root / 'OUTRO-RHYTHM.json')
                        or rendered.get('outro_clock', {}).get('grid_identity') != identity(root / 'render/OUTRO-GRID.json')):
                    raise ValueError('retained_separate_outro_result_binding_invalid')
            if (read(root / 'render/GRID.json') != grid or read(root / 'render/CUE.json') != cue
                    or rendered != read(root / 'render/export/RESULT.json')
                    or rendered.get('status') != 'rendered_engineering_candidate'
                    or rendered.get('review_policy') != 'reference_engineering' or rendered.get('tail_policy') != tail_policy
                    or rendered.get('grid_policy') != grid_policy
                    or rendered.get('grid_selection') != grid.get('local_observed_evidence')
                    or rendered.get('grid_publication_identity') != identity(root / 'render/GRID.json')
                    or rendered.get('reference_handoff', {}).get('accepted') is not True
                    or rendered.get('reference_handoff', {}).get('status') != 'passed_reference_engineering_contract'
                    or rendered.get('inputs') != {role: binding['seven_files'][role] for role in job['inputs']}
                    or rendered.get('source_frames') != frames or rendered.get('sample_rate_hz') != RATE
                    or rendered.get('single_uniform_gain_no_compression') is not True
                    or any(rendered.get(k) is not False for k in
                        ('musical_acceptance', 'professional_audio_review_passed', 'vocal_absence_established'))):
                raise ValueError('retained_render_result_contract_mismatch')
            exports = {}
            for name in ('full.wav', 'full.mp3'):
                path = root / 'render/export' / name
                row = rendered['exports'][name]
                peak = row.get('meter', {}).get('true_peak_dbfs')
                if (identity(path) != {k: row[k] for k in ('bytes', 'sha256')}
                        or type(peak) not in (int, float) or not math.isfinite(peak) or peak > -3.):
                    raise ValueError('retained_verified_export_identity_or_peak_invalid')
                exports[name] = identity(path)
            success = {'schema': 'playlist24-retained-demixed-render-v1',
                'status': 'rendered_retained_demixed_engineering_candidate', 'order': order,
                'binding_identity': identity(root / 'DEMIXED-RENDER-BINDING.json'),
                'result_identity': identity(root / 'render/export/RESULT.json'),
                'grid_identity': identity(root / 'render/GRID.json'), 'cue_identity': identity(root / 'render/CUE.json'),
                'exports': exports, 'musical_acceptance': False, 'professional_qualified': False,
                'inference_calls': 0, 'provider_requests': 0, 'BeatThis_supervision_claimed': False}
            if clock is not None:
                success['separate_outro_clock'] = {'grid_identity': identity(root / 'render/OUTRO-GRID.json'),
                    'rhythm_identity': identity(root / 'OUTRO-RHYTHM.json'), 'origin': clock['provenance']}
    except Exception as error:
        failure = {'schema': 'playlist24-retained-demixed-render-v1', 'status': 'retained_demixed_render_refused',
            'order': order, 'phase': phase, 'exception_type': type(error).__name__,
            'private_exception_content_copied': False, 'musical_acceptance': False}
        if phase == 'unchanged_renderer':
            try:
                failure['renderer_failure'] = R.failure_details(error)
            except Exception:
                failure['renderer_failure'] = {'reason_code': None, 'location': None}
    finally:
        try:
            cleanup = B.cleanup_owned_intermediates(root)
        except Exception:
            cleanup = []
            failure = {'schema': 'playlist24-retained-demixed-render-v1', 'status': 'retained_demixed_render_refused',
                'order': order, 'phase': 'cleanup', 'exception_type': 'CleanupFailure',
                'private_exception_content_copied': False, 'musical_acceptance': False}
    if time.monotonic() - started >= 600:
        failure = {'schema': 'playlist24-retained-demixed-render-v1', 'status': 'retained_demixed_render_refused',
            'order': order, 'phase': 'shared_deadline', 'exception_type': 'DeadlineExceeded',
            'private_exception_content_copied': False, 'musical_acceptance': False}
    outcome = failure if failure is not None else success
    outcome['cleanup_removed_replayable_PCM'] = cleanup
    save(root / 'RETAINED-DEMIXED-RESULT.json', outcome)
    return outcome


def main():
    parser = argparse.ArgumentParser()
    for name in ('artifact-root', 'expected-sources', 'diagnostic-root', 'diagnostic-admission', 'evidence-authority', 'work-root'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--order', type=int, required=True)
    parser.add_argument('--grid-policy', choices=('local_observed',), default='local_observed')
    parser.add_argument('--tail-policy', choices=('legacy', 'terminal_transition', 'terminal_candidates', 'ending_pulse', 'terminal_endpoint'), default='terminal_endpoint')
    args = parser.parse_args()
    try:
        result = render_retained(args.artifact_root, args.expected_sources, args.diagnostic_root,
            args.diagnostic_admission, args.evidence_authority, args.work_root, order=args.order,
            grid_policy=args.grid_policy, tail_policy=args.tail_policy)
        print(json.dumps({'status': result['status'], 'order': args.order}))
        return 0 if result['status'] == 'rendered_retained_demixed_engineering_candidate' else 2
    except Exception as error:
        print(json.dumps({'status': 'retained_demixed_render_refused', 'exception_type': type(error).__name__,
                          'private_exception_content_copied': False}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
