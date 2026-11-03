"""Fixed scientific FT-bass-only probe; one original600s guard, no other models."""
import argparse
import copy
import gc
import hashlib
import importlib
import importlib.util
import inspect
import json
import math
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = ('V01', 'V03', 'V06')
STEMS = ('drums', 'bass', 'other', 'vocals')
UPSTREAM = 'e976d93ecc3865e5757426930257e200846a520a'
ADMISSION = 'FT-BASS-ASSET-ADMISSION.json'
PROFILE = {'name': 'FT_BASS_ONLY600', 'timeout_seconds': 600,
           'process_tree_memory_mib': 3072, 'floor_mib': 256,
           'minimum_launch_mib': 1536, 'cpu_threads': 2}
CALLS = {'htdemucs_ft_bass': 1, 'htdemucs_ft_drums': 0,
         'htdemucs_ft_other': 0, 'htdemucs_ft_vocals': 0,
         'bs_roformer': 0, 'mdx': 0, 'hdemucs': 0}
UNSAFE_NAMES = frozenset(('demucs.htdemucs.HTDemucs', 'fractions.Fraction',
                         'numpy.core.multiarray.scalar', 'numpy.dtype'))


def pin():
    return json.loads((HERE/'SOURCE.json').read_bytes())


def check_budget(started):
    now = time.monotonic()
    if type(started) not in (int, float) or not math.isfinite(started) or started > now:
        raise ValueError('Original finite monotonic start required')
    if now-started >= PROFILE['timeout_seconds']:
        raise TimeoutError('FT bass-only original600s total deadline exhausted')


def exact_module(name, path):
    path = Path(path).resolve()
    if name in sys.modules:
        module = sys.modules[name]
        if Path(module.__file__).resolve() != path:
            raise ValueError('Imported helper origin differs: '+name)
        return module
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def helpers():
    for name, expected in pin()['helper_files'].items():
        body = (ROOT/name).read_bytes()
        if len(body) != expected['bytes'] or hashlib.sha256(body).hexdigest() != expected['sha256']:
            raise ValueError('Original helper/source/criteria bytes differ: '+name)
    # The old teacher has `import runner as C`; put ONLY its original location
    # first and verify the actual origin. Never import this new runner by name.
    kit = ROOT/'development/kit-stem-separation-candidate'
    sys.path.insert(0, str(kit))
    C = importlib.import_module('runner')
    T = importlib.import_module('teacher')
    if Path(C.__file__).resolve() != kit/'runner.py' or Path(T.__file__).resolve() != kit/'teacher.py':
        raise ValueError('Actual teacher/runner origin differs')
    R = exact_module('_ft_bass_owned_helpers', ROOT/'development/bsr-cascade-candidate/cascade_runner.py')
    I = exact_module('_ft_bass_native_input', ROOT/'development/bsr-reusable-candidate/reusable_inference.py')
    F = exact_module('_ft_bass_fixture', ROOT/'development/stem-variety-candidate/fixture.py')
    from djai import htdemucs_worker as H
    from djai import htdemucs_model as M
    if (Path(H.__file__).resolve() != ROOT/'src/djai/htdemucs_worker.py'
            or Path(M.__file__).resolve() != ROOT/'src/djai/htdemucs_model.py'):
        raise ValueError('Actual canonical streaming worker/model origin differs')
    return R, I, C, T, H, F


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
            raise ValueError('Official HTDemucs source differs from original Git blob')
        rows[name] = {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
    expected = pin()['official_source_witnesses']
    if not set(expected) <= set(rows) or any(rows[n] != row for n, row in expected.items()):
        raise ValueError('Inspected official constructor/bag witnesses differ')
    return {'root': str(root), 'revision': UPSTREAM, 'active_source': rows}


def code_proofs(R):
    return [R.hold({'path': str(p), 'sha256': R.sha(p)})
            for p in [Path(__file__), HERE/'SOURCE.json', *(ROOT/n for n in pin()['helper_files'])]]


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
    if digest.hexdigest() != expected['sha256']:
        raise ValueError('Prior actually observed full bass checkpoint SHA256 differs')
    return digest.hexdigest()


def owned_publication(path, value, R, proofs, started, state=None, postwrite_check=None):
    """Revoke only our terminal JSON if any post-write boundary fails."""
    path = Path(path)
    if path.exists():
        raise FileExistsError('Refuse overwriting an original result/admission')
    _, _, C, _, _, _ = helpers()
    C.record(path, value)
    proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    try:
        print(json.dumps({'status': value['status'], 'path': str(path), 'sha256': proof[2]}), flush=True)
        if postwrite_check is not None:
            postwrite_check()
        for item in [*proofs, proof]:
            R.reprove(item)
        if state is not None:
            environment_unchanged(state, R)
        check_budget(started)
    except BaseException:
        if path.exists() and R.physical(path) == proof[1]:
            path.unlink()
        raise
    return proof


def assets(work):
    started = time.monotonic()
    R, _, _, _, _, _ = helpers()
    work = Path(work).resolve()
    work.mkdir(parents=True, exist_ok=False)
    before = inventory()
    proofs = code_proofs(R)
    expected = pin()['bass_asset']
    check_budget(started)
    row = R.download(expected, work/'bass-assets'/expected['filename'])
    if row['sha256'] != verify_checkpoint(row['path'], expected):
        raise ValueError('Bass identity changed during acquisition')
    row.update(target='bass', selected_head_index=1,
               publisher_md5=expected['md5'], publisher_sha256_prefix=expected['sha256_prefix'],
               full_sha256_origin='Prior actual acquisition38677486986; not publisher full checksum')
    proofs.append((Path(row['path']), row['physical'], row['sha256']))
    for name, expected_row in before['active_source'].items():
        proofs.append(R.hold({'path': str(Path(before['root'])/name), 'sha256': expected_row['sha256']}))
    if inventory() != before:
        raise ValueError('Official source changed during one-asset acquisition')
    record = {'schema': 'owned-official-ft-bass-only-admission-v1', 'status': 'assets_admitted',
              'source': before, 'assets': {'bass': row},
              'source_pin_sha256': R.sha(HERE/'SOURCE.json'), 'runner_sha256': R.sha(Path(__file__)),
              'inference_performed': False, 'commercial_weight_rights_established': False}
    owned_publication(work/ADMISSION, record, R, proofs, started,
                      {'source': before, 'proofs': proofs})
    return record


def load_admission(work):
    R, _, _, _, _, _ = helpers()
    path = Path(work).resolve()/ADMISSION
    proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    record = json.loads(path.read_bytes())
    R.reprove(proof)
    return {'record': record, 'proof': proof}


def admit_assets(admitted, R):
    proof = admitted['proof']
    R.reprove(proof)
    record = copy.deepcopy(admitted['record'])
    source = inventory()
    if (json.loads(Path(proof[0]).read_bytes()) != record
            or set(record) != {'schema', 'status', 'source', 'assets', 'source_pin_sha256',
                               'runner_sha256', 'inference_performed', 'commercial_weight_rights_established'}
            or record['schema'] != 'owned-official-ft-bass-only-admission-v1'
            or record['status'] != 'assets_admitted' or record['source'] != source
            or record['source_pin_sha256'] != R.sha(HERE/'SOURCE.json')
            or record['runner_sha256'] != R.sha(Path(__file__))
            or record['inference_performed'] is not False
            or record['commercial_weight_rights_established'] is not False
            or set(record['assets']) != {'bass'}):
        raise ValueError('Dedicated original one-bass-asset admission differs')
    row, expected = record['assets']['bass'], pin()['bass_asset']
    path = Path(row['path'])
    if (path.resolve(strict=True) != path or path.name != expected['filename']
            or row['bytes'] != expected['bytes'] or row['sha256'] != expected['sha256']
            or row['url'] != expected['url'] or row['target'] != 'bass'
            or type(row['selected_head_index']) is not int or row['selected_head_index'] != 1
            or row['publisher_md5'] != expected['md5']
            or row['publisher_sha256_prefix'] != expected['sha256_prefix']):
        raise ValueError('Exact official bass asset role/config identity differs')
    owner = (path, row['physical'], row['sha256'])
    R.reprove(owner)
    if verify_checkpoint(path, expected) != row['sha256']:
        raise ValueError('Original bass asset changed before loading')
    proofs = [proof, owner, *code_proofs(R)]
    for name, expected_row in source['active_source'].items():
        proofs.append(R.hold({'path': str(Path(source['root'])/name), 'sha256': expected_row['sha256']}))
    return {'record': record, 'source': source, 'proofs': proofs}


def environment_unchanged(state, R):
    if inventory() != state['source']:
        raise ValueError('Pinned official source changed')
    root = Path(state['source']['root'])
    for name, module in tuple(sys.modules.items()):
        if name == 'demucs_infer' or name.startswith('demucs_infer.'):
            raise ValueError('Unexpected original wrapper import; no wrapper/model path is used')
        if name == 'demucs' or name.startswith('demucs.'):
            path = getattr(module, '__file__', None)
            if path is None:
                raise ValueError('Unknown official Demucs module origin')
            try:
                relative = Path(path).resolve().relative_to(root).as_posix()
            except ValueError:
                raise ValueError('Actually imported Demucs code is outside pinned checkout') from None
            if relative not in state['source']['active_source']:
                raise ValueError('Actually imported official source is not inventoried')
    for proof in state['proofs']:
        R.reprove(proof)


# The three safe-package/metadata helpers and the selected affine inverse below
# are copied from exact d2 actual-six-key-compatible FT source, not parent447's
# broken five-key validator. SOURCE.json binds their original AST hashes.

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


def load_bass(state, R):
    import torch
    import numpy as np
    from fractions import Fraction
    root = Path(state['source']['root'])
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from demucs.htdemucs import HTDemucs
    if Path(inspect.getfile(HTDemucs)).resolve() != root/'demucs/htdemucs.py':
        raise ValueError('Actually imported HTDemucs differs from pinned author')
    environment_unchanged(state, R)
    torch.set_num_threads(2)
    path = state['record']['assets']['bass']['path']
    unknown = set(torch.serialization.get_unsafe_globals_in_checkpoint(path))-UNSAFE_NAMES
    if unknown:
        raise ValueError('Unsupported FT checkpoint globals: '+', '.join(sorted(unknown)))
    allowed = [(HTDemucs, 'demucs.htdemucs.HTDemucs'), Fraction,
               (np._core.multiarray.scalar, 'numpy.core.multiarray.scalar'), np.dtype, np.dtypes.Float64DType]
    with torch.serialization.safe_globals(allowed):
        package = torch.load(path, map_location='cpu', weights_only=True, mmap=True)
    args, kwargs, values = validate_package(package, HTDemucs, lambda v: isinstance(v, torch.Tensor))
    constructor = pin()['bass_constructor']
    if json_metadata(args) != constructor['args'] or json_metadata(kwargs) != constructor['kwargs']:
        raise ValueError('Actually observed original bass constructor/config differs')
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
            raise ValueError('Actual trained bass audio/head/segment configuration differs')
        seconds, frames = segment_geometry(model.segment)
        metadata.update(segment_seconds=seconds, segment_frames=frames, source_order=list(model.sources),
                        selected_target='bass', selected_head_index=1)
        environment_unchanged(state, R)
        return model, metadata
    except BaseException:
        del model
        gc.collect()
        raise


def forward_bass(normalized, mean, scale, state, started, R, H):
    """One selected bass model, same canonical OLA as original actual FT case."""
    import numpy as np
    import torch
    check_budget(started)
    environment_unchanged(state, R)
    model, recipe = load_bass(state, R)
    try:
        window = recipe['segment_frames']
        hop = int(.75*window)
        output = np.zeros_like(normalized)
        def read(start, count):
            check_budget(started)
            return normalized[start:start+count].T.copy()
        def predict(chunk):
            check_budget(started)
            with torch.inference_mode():
                return model(torch.from_numpy(chunk).unsqueeze(0))[0].cpu().numpy()
        for start, prediction in H.stream_predictions(read, predict, frames=len(normalized), window=window, hop=hop):
            check_budget(started)
            output[start:start+prediction.shape[-1]] = selected_restored(
                prediction, 1, prediction.shape[-1], mean, scale)
    finally:
        del model
        gc.collect()
    environment_unchanged(state, R)
    check_budget(started)
    return output, recipe


def validate_output(value, frames):
    import numpy as np
    if (not isinstance(value, np.ndarray) or value.dtype != np.dtype('float32')
            or value.shape != (frames, 2) or not np.isfinite(value).all()):
        raise ValueError('Finite native FLOAT32 stereo bass output required')
    return value


def prove_fixture_arrays(data, R, F):
    """Bind actual scoring arrays, not only their unchanged disk files."""
    import numpy as np
    original_row = data['input_record']
    frozen = data['freeze']
    gold_row = frozen['group_references']['bass']
    if row_identity(original_row) != row_identity(frozen['original']):
        raise ValueError('Original scoring array/file metadata association differs')
    if data['group_support']['bass'] != frozen['group_support']['bass']:
        raise ValueError('Actual scoring support differs from its frozen source')
    for array, row in ((data['original'], original_row), (data['group_references']['bass'], gold_row)):
        if (type(row['frames']) is not int or row['frames'] <= 0
                or type(row['channels']) is not int or row['channels'] != 2
                or type(row['sample_rate_hz']) is not int or row['sample_rate_hz'] != 44100
                or row['frames'] != original_row['frames']):
            raise ValueError('Native scoring array/gold geometry differs')
        validate_output(array, row['frames'])
        if (R.pcm_sha(array) != row['decoded_pcm_sha256']
                or float(np.sum(array.astype(np.float64)**2)) != row['energy']):
            raise ValueError('Scoring array PCM/energy differs from its frozen file')
    if F.energy(data['original']) != frozen['input_mix_energy']:
        raise ValueError('Actual scoring mixture energy differs from frozen source')


def run_inference(original, *, input_record, input_proof, admitted, work_root, started):
    """No gold/reference/support/quality data accepted by the raw provider."""
    import numpy as np
    import soundfile as sf
    R, I, _, T, H, _ = helpers()
    check_budget(started)
    original, row = I.bind_input(R, original, input_record, input_proof)
    state = admit_assets(admitted, R)
    root = Path(work_root)/'ft-bass-raw'
    root.mkdir(parents=True, exist_ok=False)
    proofs = [input_proof, *state['proofs']]
    environment_unchanged(state, R)
    with sf.SoundFile(row['path']) as reader:
        mean, std = H.mono_statistics(reader)
    scale = std+1e-8
    normalized = (original-np.float32(mean))/np.float32(scale)
    normalized, norm_row = T._save_float(root/'whole-source-normalized.wav', normalized)
    norm_row['decoded_pcm_sha256'] = R.pcm_sha(normalized)
    proofs.append(R.hold(norm_row))
    for proof in proofs:
        R.reprove(proof)
    check_budget(started)
    bass, recipe = forward_bass(normalized, mean, scale, state, started, R, H)
    del normalized
    gc.collect()
    validate_output(bass, len(original))
    bass, saved = T._save_float(root/'bass.wav', bass)
    saved['decoded_pcm_sha256'] = R.pcm_sha(bass)
    owner = R.hold(saved)
    saved['physical'] = list(owner[1])
    proofs.append(owner)
    record = {'schema': 'owned-raw-bass-only-prediction-before-gold-v1', 'status': 'raw_sealed',
              'input': row, 'normalization': {'global_mono_mean': mean,
                  'global_mono_unbiased_std': std, 'epsilon': 1e-8, 'shared_scale': scale,
                  'normalized_input': norm_row, 'inverse': 'Same FLOAT32 selected_head1*shared_scale+mean'},
              'profile': PROFILE, 'enclosing_guard': 'original run_guarded_check600s/3072MiB',
              'asset_admission': state['record'], 'source': state['source'], 'recipe': recipe,
              'model_inference_calls': dict(CALLS), 'output': saved,
              'gold_sent_to_inference': False, 'posthoc_gain_delay_EQ': False,
              'global_five_group_quality_claim': False, 'commercial_rights_established': False}
    path = root/'FT-BASS-RAW-SEALED.json'
    def memory_unchanged():
        validate_output(original, row['frames'])
        validate_output(bass, saved['frames'])
        if R.pcm_sha(original) != row['decoded_pcm_sha256'] or R.pcm_sha(bass) != saved['decoded_pcm_sha256']:
            raise ValueError('Raw terminal in-memory input/bass PCM differs from saved owner')
    memory_unchanged()
    proof = owned_publication(path, record, R, proofs, started, state, memory_unchanged)
    return {'bass': bass, 'output_record': saved, 'provenance': record,
            'raw_seal': path, 'raw_seal_proof': proof,
            'original_proofs': tuple([*proofs, proof]), 'state': state}


def row_identity(row):
    return {k: row[k] for k in ('decoded_pcm_sha256', 'frames', 'channels', 'sample_rate_hz')}


def reprove_raw(inferred, R):
    validate_output(inferred['bass'], inferred['output_record']['frames'])
    if (R.pcm_sha(inferred['bass']) != inferred['output_record']['decoded_pcm_sha256']
            or json.loads(inferred['raw_seal'].read_bytes()) != inferred['provenance']
            or inferred['provenance']['model_inference_calls'] != CALLS):
        raise ValueError('Raw sealed bass array/report/call association changed')
    for proof in inferred['original_proofs']:
        R.reprove(proof)


def fixture_identity(data, case):
    if case not in CASES:
        raise ValueError('Only original fixed V01/V03/V06 cases are permitted')
    frozen = data['freeze']
    required = set(frozen['native_frame_mapping'])
    actual = {'input': row_identity(data['input_record']),
              'bass_reference': row_identity(frozen['group_references']['bass']),
              'bass_support': frozen['group_support']['bass'],
              'source_inventory_before': {k: v for k, v in frozen['source_inventory_before'].items() if k in required},
              'source_inventory_after': {k: v for k, v in frozen['source_inventory_after'].items() if k in required},
              'native_frame_mapping': frozen['native_frame_mapping'],
              'group_source_membership': frozen['group_source_membership'],
              'input_mix_energy': frozen['input_mix_energy']}
    if actual != pin()['fixed_cases'][case]['fixture_identity']:
        raise ValueError('Original fixed source/native/input/gold/support identity differs')
    return actual


def bass_assessment(metric, mix_energy, criteria):
    """Only applicable original bass10dB/off1% or empty1% rules; no new fit."""
    if (metric['latency_or_gain_fitted'] is not False or not math.isfinite(mix_energy)
            or mix_energy <= 0):
        raise ValueError('Unfitted metric and positive actual mixture energy required')
    for key in ('reference_energy', 'error_energy', 'target_absent_energy'):
        if not math.isfinite(metric[key]) or metric[key] < 0:
            raise ValueError('Finite nonnegative raw measured energies required')
    if metric['reference_energy'] == 0:
        if metric['snr_status'] != 'zero_reference_energy' or metric['snr_db'] is not None:
            raise ValueError('Zero-reference bass has no SNR denominator')
        checks = {'bass_zero_reference_allocation': metric['target_absent_energy'] <=
                  criteria['combined_zero_target_energy_fraction_of_actual_mixture_max']*mix_energy}
        scope = 'Bass allocation alone against unchanged1%mixture limit; other absent groups not measured'
    else:
        snr = (metric['snr_status'] == 'exact_zero_error' and metric['error_energy'] == 0 or
               metric['snr_status'] == 'finite' and math.isfinite(metric['snr_db']) and
               metric['snr_db'] >= criteria['positive_group_raw_snr_db_min'])
        checks = {'bass_snr': bool(snr), 'bass_outside_support': metric['target_absent_energy'] <=
                  criteria['positive_group_absent_energy_fraction_of_reference_max']*metric['reference_energy']}
        scope = 'Only original positive bass SNR and outside-support criteria'
    return {'checks': checks, 'bass_engineering_screen_pass': all(checks.values()),
            'scope': scope, 'full_five_group_screen_evaluated': False,
            'professional_or_general_music_quality_accepted': False}


def baseline_reproduction(case, data, inferred, metric):
    expected = pin()['fixed_cases'][case].get('ft_baseline')
    if expected is None:
        return {'required': False, 'passed': None, 'reason': 'No prior FT bass measurement for this fixed case'}
    checks = {'original_input_pcm': data['input_record']['decoded_pcm_sha256'] == expected['input_pcm_sha256'],
              'bass_gold_pcm': data['freeze']['group_references']['bass']['decoded_pcm_sha256'] == expected['reference_pcm_sha256'],
              'bass_support': data['freeze']['group_support']['bass'] == expected['support'],
              'bass_checkpoint': inferred['provenance']['asset_admission']['assets']['bass']['sha256'] == expected['checkpoint_sha256'],
              'bass_output_pcm': inferred['output_record']['decoded_pcm_sha256'] == expected['output_pcm_sha256'],
              'unfitted_all_metric_fields': metric == expected['metric']}
    return {'required': True, 'passed': all(checks.values()), 'checks': checks,
            'prior_run': 38677486986, 'prior_result_sha256': expected['result_sha256'],
            'prior_full_five_group_failure_retained': True,
            'comparison_rule': 'Exact native PCM and all scalar/event fields; no tolerance, delay or gain fit'}


def measure(work, case, acquisition_path, asset_work):
    if case not in CASES:
        raise ValueError('Only original fixed V01/V03/V06 cases are permitted')
    started = time.monotonic()
    R, _, C, T, _, F = helpers()
    work = Path(work).resolve()
    work.mkdir(parents=True, exist_ok=False)
    acquisition_path = Path(acquisition_path).resolve()
    acquisition_proof = R.hold({'path': str(acquisition_path), 'sha256': R.sha(acquisition_path)})
    acquisition = json.loads(acquisition_path.read_bytes())
    raw_proofs = [R.hold(row) for row in [*acquisition['assets'], *acquisition['rights_witnesses']]]
    data = F.build_fixture(work, case, acquisition_path=acquisition_path)
    original_identity = fixture_identity(data, case)
    prove_fixture_arrays(data, R, F)
    frozen_proof = R.hold({'path': str(data['freeze_path']), 'sha256': R.sha(data['freeze_path'])})
    criteria_path = ROOT/'development/stem-variety-runner-candidate/CRITERIA.json'
    criteria_proof = R.hold({'path': str(criteria_path), 'sha256': R.sha(criteria_path)})
    criteria = json.loads(criteria_path.read_bytes())
    proofs = [acquisition_proof, frozen_proof, criteria_proof, *raw_proofs, *data['frozen_file_proofs']]
    for proof in proofs:
        R.reprove(proof)
    check_budget(started)
    inferred = run_inference(data['original'], input_record=data['input_record'],
        input_proof=data['input_proof'], admitted=load_admission(asset_work), work_root=work, started=started)
    # Raw native prediction is sealed and retained before any gold is scored.
    for proof in [*proofs, *inferred['original_proofs']]:
        R.reprove(proof)
    reprove_raw(inferred, R)
    prove_fixture_arrays(data, R, F)
    metric = T.measure_named(data['group_references']['bass'], inferred['bass'],
                             data['group_support']['bass'], rate=44100)
    baseline = baseline_reproduction(case, data, inferred, metric)
    assessment = bass_assessment(metric, F.energy(data['original']), criteria)
    reprove_raw(inferred, R)
    prove_fixture_arrays(data, R, F)
    value = {'schema': 'fixed-native-official-ft-bass-only-measurement-v1', 'status': 'measured',
             'case': case, 'profile': PROFILE, 'elapsed_seconds': time.monotonic()-started,
             'model_inference_calls': dict(CALLS), 'metric': metric, 'assessment': assessment,
             'baseline_reproduction': baseline, 'original_input': data['input_record'],
             'fixture_identity': original_identity, 'fixture_freeze_sha256': frozen_proof[2],
             'criteria': criteria, 'criteria_sha256': criteria_proof[2],
             'inference': inferred['provenance'], 'raw_seal_sha256': inferred['raw_seal_proof'][2],
             'output_record': inferred['output_record'], 'posthoc_gain_or_delay_fit': False,
             'global_five_group_quality_claim': False, 'quality_acceptance_claimed': False,
             'old_bsr_bass_failure_retained': True, 'known_V04_FT_bass_failure_retained': True,
             'limits': ['Recorded-source constructed fixtures, not full natural songs.',
                        'V03 exact replay required; V01 empty bass and V06 positive bass are new measurements.',
                        'No commercial/professional/general-music qualification; original failures retained.']}
    path = work/'FT-BASS-RESULT.json'
    def final_memory_check():
        fixture_identity(data, case)
        prove_fixture_arrays(data, R, F)
        reprove_raw(inferred, R)
    proof = owned_publication(path, value, R, [*proofs, *inferred['original_proofs']], started,
                              inferred['state'], final_memory_check)
    # A measured non-reproduction is retained truthfully, then fails the operation.
    if baseline['required'] and baseline['passed'] is not True:
        raise ValueError('Prior actual V03 FT bass PCM/metrics did not reproduce; see retained measured result')
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=('assets', 'measure'), required=True)
    p.add_argument('--work-root', type=Path, required=True)
    p.add_argument('--case', choices=CASES)
    p.add_argument('--asset-work', type=Path)
    p.add_argument('--acquisition-path', type=Path)
    a = p.parse_args()
    if a.mode == 'assets':
        if a.case is not None or a.asset_work is not None or a.acquisition_path is not None:
            p.error('Asset setup takes only its exclusive work root')
        assets(a.work_root)
    elif a.case is None or a.asset_work is None or a.acquisition_path is None:
        p.error('Measurement requires fixed case, original acquisition and one-asset admission')
    else:
        measure(a.work_root, a.case, a.acquisition_path, a.asset_work)


if __name__ == '__main__':
    main()
