"""Research-only four-target official HTDemucs-FT -> unchanged MDX, one FULLCHAIN900."""
import argparse
import copy
import gc
import hashlib
import importlib
import inspect
import json
import math
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
UPSTREAM = 'e976d93ecc3865e5757426930257e200846a520a'
STEMS = ('drums', 'bass', 'other', 'vocals')
CASES = ('V03', 'V04')
PROFILE = {'name': 'FT4CHAIN900', 'timeout_seconds': 900, 'process_tree_memory_mib': 3072,
           'floor_mib': 256, 'minimum_launch_mib': 1536, 'cpu_threads': 2}
UNSAFE_NAMES = frozenset(('demucs.htdemucs.HTDemucs', 'fractions.Fraction',
                         'numpy.core.multiarray.scalar', 'numpy.dtype'))


def pin():
    return json.loads((HERE/'SOURCE.json').read_bytes())


def helpers():
    source = pin()
    for name, expected in source['helper_files'].items():
        body = (ROOT/name).read_bytes()
        if len(body) != expected['bytes'] or hashlib.sha256(body).hexdigest() != expected['sha256']:
            raise ValueError('Frozen helper or criteria differs: '+name)
    modules = {}
    for name, folder in [('reusable_inference', 'bsr-reusable-candidate'),
                         ('fixture', 'stem-variety-candidate'),
                         ('variety_runner', 'stem-variety-runner-candidate')]:
        location = ROOT/'development'/folder
        if str(location) not in sys.path:
            sys.path.insert(0, str(location))
        module = importlib.import_module(name)
        if Path(module.__file__).resolve() != location/(name+'.py'):
            raise ValueError('Frozen helper import origin differs')
        modules[name] = module
    I = modules['reusable_inference']
    R = I.frozen()
    C, T = R.helpers()
    from djai import htdemucs_worker as H
    if Path(H.__file__).resolve() != ROOT/'src/djai/htdemucs_worker.py':
        raise ValueError('Actual canonical HT worker origin differs')
    return I, R, C, T, H, modules['fixture'], modules['variety_runner']


def inventory():
    root = ROOT/'.runtime/htdemucs-ft-upstream'
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.PIPE)
    if git('rev-parse', 'HEAD').decode().strip() != UPSTREAM or git('status', '--porcelain', '--untracked-files=all').strip():
        raise ValueError('Official HTDemucs source revision or clean tree differs')
    names = git('ls-files', '--', 'demucs', 'LICENSE', 'requirements_minimal.txt').decode().splitlines()
    names = [n for n in names if n.endswith('.py') or n in
             ('demucs/remote/htdemucs_ft.yaml', 'demucs/remote/files.txt', 'LICENSE', 'requirements_minimal.txt')]
    rows = {}
    for name in names:
        body = (root/name).read_bytes()
        if body != git('show', UPSTREAM+':'+name):
            raise ValueError('Official HTDemucs source differs from its original Git blob')
        rows[name] = {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
    expected = pin()['official_source_witnesses']
    if not set(expected) <= set(rows) or any(rows[n] != row for n, row in expected.items()):
        raise ValueError('Original inspected FT implementation/bag witnesses differ')
    return {'root': str(root), 'revision': UPSTREAM, 'active_source': rows}


def verify_checkpoint(path, expected):
    path = Path(path)
    if path.stat().st_size != expected['bytes']:
        raise ValueError('Official FT checkpoint size differs')
    md5 = hashlib.md5()
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            md5.update(block)
            digest.update(block)
    if md5.hexdigest() != expected['md5'] or not digest.hexdigest().startswith(expected['sha256_prefix']):
        raise ValueError('Official FT checkpoint MD5 or filename SHA256 prefix differs')
    return digest.hexdigest()


def assets(work):
    I, R, C, T, H, F, E = helpers()
    work = Path(work)
    before, mdx_before = inventory(), C.upstream_inventory()
    source = pin()
    ft, mdx = {}, {}
    # All four observed full digests are frozen in this admission BEFORE any tensor load.
    for target in STEMS:
        expected = source['ft_assets'][target]
        row = R.download({**expected, 'sha256': None}, work/'ft-assets'/expected['filename'])
        if row['sha256'] != verify_checkpoint(row['path'], expected):
            raise ValueError('Downloaded FT identity changed during acquisition')
        row.update(publisher_md5=expected['md5'], publisher_sha256_prefix=expected['sha256_prefix'],
                   full_sha256_origin='Locally observed after official size/MD5/SHA8 verification',
                   target=target)
        ft[target] = row
    for name, expected in source['mdx_assets'].items():
        if C.ASSETS[name] != (expected['bytes'], expected['sha256']):
            raise ValueError('Original MDX expected asset differs')
        path = work/'assets'/name
        C.acquire(expected['url'], path, expected['bytes'], expected['sha256'])
        mdx[name] = {'path': str(path), 'bytes': expected['bytes'], 'sha256': expected['sha256'],
                     'physical': R.physical(path)}
    if inventory() != before or C.upstream_inventory() != mdx_before:
        raise ValueError('Separator implementation changed during acquisition')
    C.record(work/'FT-ASSET-ADMISSION.json', {'schema': 'official-four-ft-plus-mdx-preload-admission-v1',
        'source': before, 'mdx_source': mdx_before, 'ft_assets': ft, 'mdx_assets': mdx,
        'source_pin_sha256': R.sha(HERE/'SOURCE.json'), 'model_inference_performed': False,
        'commercial_weight_rights_established': False})


def admit(asset_work):
    I, R, C, T, H, F, E = helpers()
    path = Path(asset_work)/'FT-ASSET-ADMISSION.json'
    proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    record = json.loads(path.read_bytes())
    R.reprove(proof)
    source, mdx_source, expected = inventory(), C.upstream_inventory(), pin()
    if (record['source'] != source or record['mdx_source'] != mdx_source
            or record['source_pin_sha256'] != R.sha(HERE/'SOURCE.json')
            or set(record['ft_assets']) != set(STEMS)
            or set(record['mdx_assets']) != set(expected['mdx_assets'])):
        raise ValueError('Original FT/MDX admission or exact asset association differs')
    proofs = [proof]
    for name, row in record['ft_assets'].items():
        p = expected['ft_assets'][name]
        if (row['bytes'] != p['bytes'] or row['target'] != name
                or row['url'] != p['url'] or row['publisher_md5'] != p['md5']
                or row['publisher_sha256_prefix'] != p['sha256_prefix']):
            raise ValueError('Original FT asset metadata differs')
        item = (Path(row['path']), row['physical'], row['sha256'])
        R.reprove(item)
        if verify_checkpoint(row['path'], p) != row['sha256']:
            raise ValueError('Observed full FT SHA256 no longer matches original admission')
        proofs.append(item)
    for name, row in record['mdx_assets'].items():
        p = expected['mdx_assets'][name]
        if row['bytes'] != p['bytes'] or row['sha256'] != p['sha256']:
            raise ValueError('Original MDX size/hash differs')
        item = (Path(row['path']), row['physical'], row['sha256'])
        R.reprove(item)
        proofs.append(item)
    for path in [Path(__file__), HERE/'SOURCE.json', *(ROOT/n for n in expected['helper_files'])]:
        proofs.append(R.hold({'path': str(path), 'sha256': R.sha(path)}))
    return {'record': record, 'source': source, 'mdx_source': mdx_source, 'proofs': proofs}


def environment_unchanged(state, R, C):
    if inventory() != state['source'] or C.upstream_inventory() != state['mdx_source']:
        raise ValueError('Original FT/MDX source changed')
    root = Path(state['source']['root'])
    for name, module in tuple(sys.modules.items()):
        if name == 'demucs' or name.startswith('demucs.'):
            path = getattr(module, '__file__', None)
            if path is None:
                raise ValueError('Unknown official Demucs module origin')
            path = Path(path).resolve()
            try:
                relative = path.relative_to(root).as_posix()
            except ValueError:
                raise ValueError('Actually imported Demucs module is outside pinned checkout') from None
            if relative not in state['source']['active_source']:
                raise ValueError('Actually imported Demucs source is not inventoried')
    for proof in state['proofs']:
        R.reprove(proof)


def validate_package(package, klass, is_tensor):
    if (not isinstance(package, dict) or set(package) != {'klass', 'args', 'kwargs', 'state', 'training_args', 'metrics'}
            or package['klass'] is not klass or not isinstance(package['args'], (list, tuple))
            or not isinstance(package['kwargs'], dict) or not all(type(k) is str for k in package['kwargs'])
            or not isinstance(package['training_args'], dict) or type(package['metrics']) is not tuple):
        raise ValueError('Unsupported exact official HTDemucs package schema/class')
    state = package['state']
    if (not isinstance(state, dict) or not state or '__quantized' in state
            or not all(type(k) is str and is_tensor(v) for k, v in state.items())):
        raise ValueError('Unsupported quantized or non-tensor HTDemucs state')
    return package['args'], package['kwargs'], state


def json_metadata(value, depth=0):
    from fractions import Fraction
    import numpy as np
    if depth > 20:
        raise ValueError('Constructor metadata nesting exceeds reviewed shape')
    if isinstance(value, np.generic):
        return json_metadata(value.item(), depth+1)
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if isinstance(value, Fraction):
        return {'fraction_numerator': value.numerator, 'fraction_denominator': value.denominator}
    if isinstance(value, (tuple, list)):
        return [json_metadata(x, depth+1) for x in value]
    if isinstance(value, dict) and all(type(k) is str for k in value):
        return {k: json_metadata(v, depth+1) for k, v in value.items()}
    raise ValueError('Unknown/nonfinite safe constructor metadata')


def segment_geometry(segment):
    from fractions import Fraction
    if isinstance(segment, bool) or not isinstance(segment, (int, float, Fraction)):
        raise ValueError('Unsupported trained segment type')
    seconds = float(segment)
    if not math.isfinite(seconds) or seconds <= 0 or Fraction(segment) > Fraction(39, 5):
        raise ValueError('Trained segment must be positive and at most exactly7.8seconds')
    frames = int(segment*44100)
    if frames <= 0:
        raise ValueError('Trained segment has no complete native frames')
    return seconds, frames


def load_target(state, target, R, C):
    import torch
    import numpy as np
    from fractions import Fraction
    root = Path(state['source']['root'])
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from demucs.htdemucs import HTDemucs
    if Path(inspect.getfile(HTDemucs)).resolve() != root/'demucs/htdemucs.py':
        raise ValueError('Actually imported HTDemucs class differs from pinned author')
    environment_unchanged(state, R, C)
    torch.set_num_threads(2)
    path = state['record']['ft_assets'][target]['path']
    unknown = set(torch.serialization.get_unsafe_globals_in_checkpoint(path))-UNSAFE_NAMES
    if unknown:
        raise ValueError('Unsupported FT checkpoint globals: '+', '.join(sorted(unknown)))
    # Same exact reviewed canonical allowlist, substituting the original official class
    # for its demucs_infer alias. No unrestricted pickle or automatic allowlist growth.
    allowed = [(HTDemucs, 'demucs.htdemucs.HTDemucs'), Fraction,
               (np._core.multiarray.scalar, 'numpy.core.multiarray.scalar'), np.dtype, np.dtypes.Float64DType]
    with torch.serialization.safe_globals(allowed):
        package = torch.load(path, map_location='cpu', weights_only=True, mmap=True)
    args, kwargs, values = validate_package(package, HTDemucs, lambda v: isinstance(v, torch.Tensor))
    metadata = {'args': json_metadata(args), 'kwargs': json_metadata(kwargs),
                'unsafe_global_names': sorted(set(torch.serialization.get_unsafe_globals_in_checkpoint(path))),
                'safe_load_weights_only': True, 'safe_load_mmap': True, 'strict_state_dict': True,
                'admitted_package_key_names': sorted(package), 'unused_metrics_type': 'builtins.tuple',
                'unused_metrics_consumed': False}
    model = None
    try:
        model = HTDemucs(*args, **kwargs)
        model.load_state_dict(values, strict=True)
        del values, args, kwargs, package
        gc.collect()
        model.float().cpu().eval()
        if (model.samplerate != 44100 or model.audio_channels != 2 or model.sources != list(STEMS)
                or model.use_train_segment is not True):
            raise ValueError('Actual FT trained audio/source/segment configuration differs')
        seconds, frames = segment_geometry(model.segment)
        metadata.update(segment_seconds=seconds, segment_frames=frames,
                        source_order=list(model.sources), selected_target=target,
                        selected_head_index=STEMS.index(target))
        environment_unchanged(state, R, C)
        return model, metadata
    except BaseException:
        del model
        gc.collect()
        raise


def selected_restored(prediction, target_index, frames, mean, scale):
    import numpy as np
    if (type(target_index) is not int or not 0 <= target_index < 4
            or prediction.shape != (4, 2, frames) or prediction.dtype != np.dtype('float32')
            or not np.isfinite(prediction).all() or not math.isfinite(mean)
            or not math.isfinite(scale) or scale <= 0):
        raise ValueError('Four finite normalized heads and one exact official selected index required')
    restored = prediction[target_index].T*np.float32(scale)+np.float32(mean)
    if restored.dtype != np.dtype('float32') or not np.isfinite(restored).all():
        raise ValueError('FT affine inverse produced invalid FLOAT32 PCM')
    return restored


def broad_forward(original, normalized, mean, scale, state, started):
    import numpy as np
    import torch
    I, R, C, T, H, F, E = helpers()
    broad, recipes = {}, {}
    for target in STEMS:
        I.check_budget(R, started)
        environment_unchanged(state, R, C)
        model, recipe = load_target(state, target, R, C)
        try:
            window = recipe['segment_frames']
            hop = int(.75*window)
            output = np.zeros_like(original)
            def read(start, count):
                I.check_budget(R, started)
                return normalized[start:start+count].T.copy()
            def predict(chunk):
                with torch.inference_mode():
                    return model(torch.from_numpy(chunk).unsqueeze(0))[0].cpu().numpy()
            for start, prediction in H.stream_predictions(read, predict, frames=len(original), window=window, hop=hop):
                I.check_budget(R, started)
                output[start:start+prediction.shape[-1]] = selected_restored(
                    prediction, STEMS.index(target), prediction.shape[-1], mean, scale)
            broad[target] = output
            recipes[target] = recipe
        finally:
            del model
            gc.collect()
        environment_unchanged(state, R, C)
        I.check_budget(R, started)
    return broad, recipes


def run_inference(original, *, input_record, input_proof, admitted, work_root, started):
    """No references/support/acceptance flag accepted by the actual inference path."""
    import numpy as np
    import soundfile as sf
    I, R, C, T, H, F, E = helpers()
    I.check_budget(R, started)
    original, row = I.bind_input(R, original, input_record, input_proof)
    state = admitted
    root = Path(work_root)/'ft-raw-inference'
    root.mkdir(parents=True, exist_ok=False)
    proofs = [input_proof, *state['proofs']]
    environment_unchanged(state, R, C)
    with sf.SoundFile(row['path']) as reader:
        mean, std = H.mono_statistics(reader)
    scale = std+1e-8
    normalized = (original-np.float32(mean))/np.float32(scale)
    normalized, norm_row = T._save_float(root/'whole-source-normalized.wav', normalized)
    norm_row['decoded_pcm_sha256'] = R.pcm_sha(normalized)
    proofs.append(R.hold(norm_row))
    for proof in proofs:
        R.reprove(proof)
    C.record(root/'FT-INPUT-FREEZE.json', {'schema': 'original-canonical-to-ft-affine-input-v1',
        'input': row, 'normalization': {'global_mono_mean': mean, 'global_mono_unbiased_std': std,
        'epsilon': 1e-8, 'shared_scale': scale, 'normalized_input': norm_row,
        'source': 'Unchanged canonical streaming float64 mono_statistics',
        'inverse': 'Each selected target FLOAT32 * shared_scale + shared_mean'},
        'profile': PROFILE, 'gold_sent_to_inference': False, 'quality_acceptance_claimed': False})
    path = root/'FT-INPUT-FREEZE.json'
    proofs.append(R.hold({'path': str(path), 'sha256': R.sha(path)}))
    broad, recipes = broad_forward(original, normalized, mean, scale, state, started)
    del normalized
    gc.collect()
    records, broad_proofs = {}, {}
    for name, value in broad.items():
        actual, saved = T._save_float(root/('broad-'+name+'.wav'), value)
        saved['decoded_pcm_sha256'] = R.pcm_sha(actual)
        proof = R.hold(saved)
        saved['physical'] = list(proof[1])
        records['broad-'+name] = saved
        broad[name] = actual
        broad_proofs[name] = proof
        proofs.append(proof)
    for proof in proofs:
        R.reprove(proof)
    environment_unchanged(state, R, C)
    I.check_budget(R, started)
    # All four selected FT models/state/output-tensor closures have been released.
    # Reuse the exact existing neutral owned-drums handoff/session/adapter; no BSR load.
    kit = I.kit_forward(R, original, broad, {'record': state['record']},
                        records['broad-drums'], broad_proofs['drums'], started)
    reconstructed = np.zeros(original.shape, np.float64)
    for value in [*kit['groups'].values(), *kit['residuals'].values()]:
        reconstructed += value.astype(np.float64)
    error = float(np.max(np.abs(reconstructed-original.astype(np.float64))))
    if not np.isfinite(reconstructed).all() or error > 1e-6:
        raise ValueError('Five groups plus explicit residuals fail reconstruction')
    for name, value in {**{'head-'+n: a for n, a in kit['drum_heads'].items()},
                        **{'group-'+n: a for n, a in kit['groups'].items()},
                        **{'residual-'+n: a for n, a in kit['residuals'].items()}}.items():
        actual, saved = T._save_float(root/(name+'.wav'), value)
        saved['decoded_pcm_sha256'] = R.pcm_sha(actual)
        proof = R.hold(saved)
        saved['physical'] = list(proof[1])
        records[name] = saved
        proofs.append(proof)
    provenance = {'schema': 'four-ft-official-onehot-targets-mdx-raw-v1', 'status': 'separated_raw',
        'profile': PROFILE, 'input': row, 'normalization': {'mean': mean, 'std': std, 'epsilon': 1e-8,
        'scale': scale, 'normalized_input': norm_row, 'affine_restoration_per_target': True},
        'recipes': recipes, 'source': {'htdemucs_ft': state['source'], 'drumsep': state['mdx_source']},
        'asset_admission': state['record'], 'output_records': records,
        'model_inference_calls': {'htdemucs_ft': 4, 'drumsep': 1, 'bs_roformer': 0, 'scnet': 0, 'hdemucs_high': 0},
        'model_call_unit': 'One complete sequential selected-target source pass per FT model; window forwards occur within each pass',
        'onehot_targets': {n: {'model_target': n, 'output_head_index': STEMS.index(n)} for n in STEMS},
        'inference': {'device': 'cpu', 'threads': 2, 'dtype': 'float32', 'shifts': 0, 'overlap': .25,
        'segment': 'Actual unchanged trained checkpoint model.segment', 'tail': 'Unchanged canonical centered-tail triangular OLA'},
        'mdx_input': {'origin': 'official_htdemucs_ft_selected_drums', 'original_saved_drums': records['broad-drums'],
        'consumed_pcm_sha256': kit['metadata']['input_drum_pcm_sha256'], 'canonical_origin_frame': 0,
        'sample_rate_hz': 44100, 'channels': 2, 'frames': len(original)},
        'adapter': kit['metadata'], 'groups_plus_explicit_residuals_max_error': error,
        'fitted_gain_delay_EQ_permutation': False, 'quality_acceptance_claimed': False,
        'limitations': ['Research only; model weight commercial rights unestablished.',
        'Official outer whole-source affine normalization is active; no per-stem normalization or fitted metric gain.',
        'Shifts0 differs from official random-shift default1; streaming float64 mono statistics differ from full float32 reduction.',
        'Existing torchaudio2.8 is a declared compatibility trial outside old author requirements<2.1; no hidden downgrade.',
        'Residuals remain explicit and may contain any instrument; no clean-target or professional claim.',
        'FULLCHAIN900 is one total guard, not inherited original600 qualification.',
        'Existing MDX author sanitization remains disclosed.']}
    path = root/'FT-INFERENCE.json'
    C.record(path, provenance)
    proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    try:
        for item in [*proofs, proof]:
            R.reprove(item)
        environment_unchanged(state, R, C)
        I.check_budget(R, started)
    except BaseException:
        if path.exists() and R.physical(path) == proof[1]:
            path.unlink()
        raise
    return {'broad': broad, 'kit': kit, 'provenance': provenance, 'provenance_path': path,
            'output_records': records, 'original_proofs': tuple([*proofs, proof])}


def measure(work, case, acquisition_path, asset_work):
    if case not in CASES:
        raise ValueError('Only fixed original V03/V04 FT diagnostic cases are permitted')
    started = time.monotonic()
    I, R, C, T, H, F, E = helpers()
    work = Path(work)
    work.mkdir(parents=True, exist_ok=False)
    acquisition_path = Path(acquisition_path)
    acquisition_proof = R.hold({'path': str(acquisition_path), 'sha256': R.sha(acquisition_path)})
    acquisition = json.loads(acquisition_path.read_bytes())
    R.reprove(acquisition_proof)
    proofs = [acquisition_proof, *(R.hold({'path': r['path'], 'sha256': r['sha256']}) for r in acquisition['assets'])]
    data = F.build_fixture(work, case, acquisition_path=acquisition_path)
    proofs += data['frozen_file_proofs']
    freeze_proof = R.hold({'path': str(data['freeze_path']), 'sha256': R.sha(data['freeze_path'])})
    criteria_path = E.HERE/'CRITERIA.json'
    criteria_proof = R.hold({'path': str(criteria_path), 'sha256': R.sha(criteria_path)})
    criteria = json.loads(criteria_path.read_bytes())
    proofs += [freeze_proof, criteria_proof]
    state = admit(asset_work)
    C.record(work/'FT-TRIAL-INPUT.json', {'schema': 'fixed-five-group-FT-input-before-model-v1',
        'case': case, 'original_input': data['input_record'], 'fixture_freeze_sha256': freeze_proof[2],
        'criteria': criteria, 'criteria_sha256': criteria_proof[2], 'quality_acceptance_claimed': False})
    path = work/'FT-TRIAL-INPUT.json'
    proofs.append(R.hold({'path': str(path), 'sha256': R.sha(path)}))
    inferred = run_inference(data['original'], input_record=data['input_record'], input_proof=data['input_proof'],
                             admitted=state, work_root=work, started=started)
    metrics = {n: T.measure_named(data['group_references'][n], inferred['kit']['groups'][n],
                                data['group_support'][n], rate=44100) for n in E.GROUPS}
    proxy = T.measure_named(data['group_references']['kick'], inferred['broad']['drums'],
                            data['group_support']['kick'], rate=44100)
    proxy['estimate_is_isolated_kick'] = False
    assessment = E.screen(metrics, proxy, F.energy(data['original']), criteria)
    proofs += list(inferred['original_proofs'])
    for proof in proofs:
        R.reprove(proof)
    I.check_budget(R, started)
    path = work/'FT-CASCADE-RESULT.json'
    C.record(path, {'schema': 'actual-four-ft-mdx-five-group-reference-v1', 'status': 'measured',
        'case': case, 'profile': PROFILE, 'elapsed_seconds': time.monotonic()-started,
        'model_inference_calls': inferred['provenance']['model_inference_calls'],
        'metrics': metrics, 'drums_as_kick_proxy': proxy, 'input_mix_energy': F.energy(data['original']),
        'assessment': assessment, 'original_input': data['input_record'], 'fixture': data['freeze'],
        'criteria_sha256': criteria_proof[2], 'inference': inferred['provenance'],
        'inference_provenance_sha256': R.sha(inferred['provenance_path']), 'output_records': inferred['output_records'],
        'quality_acceptance_claimed': False, 'posthoc_gain_or_delay_fit': False,
        'limits': ['Four target-specific FT passes + one MDX under one total900 guard.',
                   'Original5group criteria unchanged including3dB vs CURRENT FT drums proxy.',
                   'Research only; no universal/professional/licensing or natural-music acceptance.']})
    result_proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    try:
        for proof in [*proofs, result_proof]:
            R.reprove(proof)
        environment_unchanged(state, R, C)
        I.check_budget(R, started)
    except BaseException:
        if path.exists() and R.physical(path) == result_proof[1]:
            path.unlink()
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=('assets', 'measure'), required=True)
    p.add_argument('--work-root', type=Path, required=True)
    p.add_argument('--case', choices=CASES)
    p.add_argument('--asset-work', type=Path)
    p.add_argument('--acquisition-path', type=Path)
    a = p.parse_args()
    if a.mode == 'assets':
        assets(a.work_root)
    elif a.case is None or a.asset_work is None or a.acquisition_path is None:
        p.error('Measurement requires exact case, original fixture acquisition and asset work root')
    else:
        measure(a.work_root, a.case, a.acquisition_path, a.asset_work)


if __name__ == '__main__':
    main()
