"""Owned saved-SW6 -> one offline DrumSep -> versioned five-group publication.

Run only through djai.jobs. This worker does not run a broad separator, identify
song sections, consume references or claim clean instrument/vocal isolation.
"""
import hashlib
import importlib.resources as resources
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import sys

import numpy as np
import soundfile as sf

from .audio import MAX_SECONDS
from .cache import atomic_json
from .drum_refinement import (DRUM_HEADS, GROUPS, REQUEST_SCHEMA, RESULT_NAME, SW_HEADS,
                              _budget, _hold, _json_sha, _limits, _physical, _read_json,
                              _regular, _reprove, _sha)
from . import drum_refinement_model as model

SW_ORIGINAL_RECIPE_HASH = 'dca2f04272a8999710ff565306730c95e233313fd9ccd85c8dd3f4300c0e3ff5'

SW_CPU_RECIPE_HASH = '71becf34bfe8e536147215c93bb875db6a949b1f5c63cb6f7002487e9ba4ab94'

SW_ACTIVE_SOURCE_HASH = '0bcb2c2e209ce5d582fe2566b2f37ae64ee9622b186a0a5d5b4fc657e0dab98e'

SW_ASSETS = {'checkpoint': {'bytes': 699412152,
                'sha256': '24e7d35ee9c64415673d3fd33e06a67cac2c103c5df6267ba1576459c775916e',
                'url': 'https://huggingface.co/enerjazzer/BS-ROFO-SW-Fixed/resolve/a443a2985534b3bc815ef54a5d446c6a0390f974/BS-Rofo-SW-Fixed.ckpt'},
 'config': {'bytes': 4613,
            'sha256': 'f9fada9f94e5ba2d2e4600196299459294bc5f532b314c209cc156ac63e4329b',
            'url': 'https://huggingface.co/enerjazzer/BS-ROFO-SW-Fixed/resolve/a443a2985534b3bc815ef54a5d446c6a0390f974/BS-Rofo-SW-Fixed.yaml'}}

SW_SOURCE_REVISION = '5a3e16d1f7e6ac489bddbeb25069595527e170ce'
SW_SOURCE_PIN_SHA256 = '1c4497d102a4d4c37a4e3e8e1e05f2e69d267b1a7afa8bf5f9a09bf29af6bb8a'
SW_RUNNER_SHA256 = '8527a226ec3e260344f29f968ecfb0e0942bdb66ed87e84bb0c2b0616cb42097'
SW_CONTRACT_SHA256 = '4eb00ec783bbe1e019239f73330b39c4dbd5ee54f8e8c4b0b8979706fc9f6dcf'
SW_CALLS = {'drumsep': 0, 'hdemucs': 0, 'htdemucs_ft': 0, 'old_bsr': 0,
            'scnet': 0, 'sw_six_bs_roformer': 1}
REFINEMENT_CALLS = {'new_five_mdx': 1, 'SW6': 0, 'BSR': 0, 'FT': 0, 'old_six': 0}


def pcm_sha(audio):
    return hashlib.sha256(audio.astype('<f4', copy=False).tobytes(order='C')).hexdigest()


def _native(audio, frames=None):
    if (not isinstance(audio, np.ndarray) or audio.dtype != np.dtype('float32')
            or audio.ndim != 2 or audio.shape[1] != 2 or len(audio) <= 0
            or frames is not None and len(audio) != frames or not np.isfinite(audio).all()):
        raise ValueError('Finite native stereo FLOAT32 with complete matching frames is required.')


def _declared_basename(path):
    if not isinstance(path, str):
        raise ValueError('A declared provider file path is required.')
    if PureWindowsPath(path).is_absolute():
        return PureWindowsPath(path).name
    if PurePosixPath(path).is_absolute():
        return PurePosixPath(path).name
    raise ValueError('The original provider row must declare an absolute file path.')


def _job(job):
    expected = {'schema', 'raw_seal', 'raw_seal_sha256', 'raw_directory', 'model_root',
                'started_monotonic', 'timeout_seconds', 'memory_mib',
                'source', 'source_sha256', 'destination'}
    if set(job) != expected or job['schema'] != REQUEST_SCHEMA:
        raise ValueError('Explicit saved-stem refinement request fields are required.')
    _limits(job['timeout_seconds'], job['memory_mib'])
    _budget(job['started_monotonic'], job['timeout_seconds'])


def _read_recipe_contract(path):
    contract, proof = _read_json(path)
    if (proof['sha256'] != SW_CONTRACT_SHA256
            or contract.get('schema') != 'fixed-SW-six-model-recipe-contract-v1'
            or contract.get('source_revision') != SW_SOURCE_REVISION
            or _json_sha(contract.get('active_source')) != SW_ACTIVE_SOURCE_HASH
            or _json_sha(contract.get('original_recipe')) != SW_ORIGINAL_RECIPE_HASH
            or _json_sha(contract.get('cpu_recipe')) != SW_CPU_RECIPE_HASH):
        raise ValueError('Packaged SW recipe resource is missing, changed or incompatible.')
    return contract, proof


def _recipe_contract():
    path = Path(str(resources.files('djai').joinpath('data/drum_refinement_sw_recipes.json')))
    return _read_recipe_contract(path)


def validate_sw_seal(seal):
    """Validate the one supported declared upstream recipe, never its old owners."""
    contract, _ = _recipe_contract()
    if (seal.get('schema') != 'owned-six-raw-native-predictions-before-gold-v1'
            or seal.get('status') != 'raw_sealed' or seal.get('head_order') != list(SW_HEADS)
            or seal.get('model_inference_calls') != SW_CALLS
            or seal.get('gold_or_support_sent_to_inference') is not False
            or seal.get('normalization_gain_delay_EQ_residual_or_head_selection') is not False
            or seal.get('upstream_nan_to_num_present_cannot_prove_unsanitized_internal_output') is not True
            or seal.get('quality_acceptance_claimed') is not False
            or seal.get('commercial_weight_rights_established') is not False):
        raise ValueError('Only the fixed declared raw SW-six producer is supported.')
    geometry = seal.get('geometry', {})
    frames = geometry.get('frames')
    if (type(frames) is not int or not 0 < frames <= MAX_SECONDS*44100
            or geometry != {'frames': frames, 'channels': 2, 'sample_rate_hz': 44100,
                            'canonical_origin_frame': 0}):
        raise ValueError('The seal must describe the complete provided canonical input clock.')
    source = seal.get('source', {})
    if (source.get('revision') != SW_SOURCE_REVISION
            or source.get('active_source') != contract['active_source']
            or seal.get('original_recipe') != contract['original_recipe']
            or seal.get('cpu_recipe') != contract['cpu_recipe']):
        raise ValueError('Declared SW model source or original/CPU recipe differs.')
    admission = seal.get('asset_admission', {})
    if (admission.get('schema') != 'fixed-sw6-owned-assets-before-load-v1'
            or admission.get('status') != 'assets_admitted'
            or admission.get('model_inference_performed') is not False
            or admission.get('source') != source
            or admission.get('source_pin_sha256') != SW_SOURCE_PIN_SHA256
            or admission.get('runner_sha256') != SW_RUNNER_SHA256
            or set(admission.get('assets', {})) != set(SW_ASSETS)):
        raise ValueError('Declared SW asset/source admission differs.')
    for role, expected in SW_ASSETS.items():
        row = admission['assets'][role]
        if {key: row.get(key) for key in expected} != expected:
            raise ValueError('Declared SW checkpoint/config identity differs.')
    runtime = seal.get('model_runtime', {})
    required = {'CPU_FP32_all_parameters': True, 'compiled_model_or_TTA': False,
                'mmap': True, 'parameter_count': 174656564, 'strict_state': True,
                'unsafe_fallback': False, 'weights_only': True}
    if (any(type(runtime.get(key)) is not type(value) or runtime.get(key) != value
            for key, value in required.items())
            or runtime.get('torch_version') not in ('2.8.0', '2.8.0+cpu')
            or set(seal.get('output_records', {})) != set(SW_HEADS)
            or set(seal.get('pre_save_returned_FLOAT32_pcm_sha256', {})) != set(SW_HEADS)):
        raise ValueError('Declared SW safe CPU runtime or exact six outputs differs.')
    return frames


def _read_native(path, expected):
    path = _regular(path)
    info = sf.info(path)
    if (info.format not in ('WAV', 'WAVEX') or info.subtype != 'FLOAT'
            or info.samplerate != 44100 or info.channels != 2
            or info.frames != expected['frames']):
        raise ValueError('A complete native 44100/stereo FLOAT WAV is required; no conversion or padding.')
    audio, rate = sf.read(path, dtype='float32', always_2d=True)
    _native(audio, expected['frames'])
    if rate != 44100 or pcm_sha(audio) != expected['decoded_pcm_sha256']:
        raise ValueError('Provided decoded PCM differs from the SW seal.')
    return audio


def admit_inputs(job, *, load_audio=True):
    _job(job)
    seal, seal_proof = _read_json(job['raw_seal'])
    if seal_proof['sha256'] != job['raw_seal_sha256']:
        raise ValueError('Raw seal changed after the public request was frozen.')
    _, resource_proof = _recipe_contract()
    frames = validate_sw_seal(seal)
    raw = Path(job['raw_directory']).absolute()
    if raw.resolve(strict=True) != raw or not raw.is_dir():
        raise ValueError('Unaliased role directory required.')
    original = _regular(job['source'])
    proofs = [seal_proof, resource_proof]
    rows = {}
    arrays = {}
    declared = {'input': seal['input'], **seal['output_records']}
    for role, row in declared.items():
        path = original if role == 'input' else raw/(role+'.wav')
        if role != 'input' and _declared_basename(row.get('path')) != role+'.wav':
            raise ValueError('Raw row role/basename differs; arbitrary path remapping is forbidden.')
        proof = _hold(path)
        if (proof['sha256'] != row.get('sha256')
                or row.get('frames') != frames or row.get('channels') != 2
                or row.get('sample_rate_hz') != 44100
                or not isinstance(row.get('decoded_pcm_sha256'), str)
                or len(row['decoded_pcm_sha256']) != 64):
            raise ValueError('Caller-owned raw role/hash/native geometry differs from the seal.')
        if role == 'input' and (proof['sha256'] != job['source_sha256']
                                or row.get('bytes') != proof['physical'][2]):
            raise ValueError('Canonical input differs from the exact SW model input.')
        if role != 'input' and (row.get('FLOAT_rounding_declared') is not True
                                or seal['pre_save_returned_FLOAT32_pcm_sha256'][role] != row['decoded_pcm_sha256']):
            raise ValueError('Raw output differs from the original pre-save returned PCM.')
        rows[role] = {'path': proof['path'], 'sha256': proof['sha256'], 'frames': frames,
                      'channels': 2, 'sample_rate_hz': 44100,
                      'decoded_pcm_sha256': row['decoded_pcm_sha256']}
        proofs.append(proof)
        if load_audio:
            arrays[role] = _read_native(path, rows[role])
        _budget(job['started_monotonic'], job['timeout_seconds'])
    if len({tuple(p['physical'][:2]) for p in proofs}) != len(proofs):
        raise ValueError('Input, seal and six raw heads must have distinct local owners.')
    for proof in proofs:
        _reprove(proof)
    return {'seal_sha256': seal_proof['sha256'], 'rows': rows, 'proofs': proofs,
            'frames': frames, 'arrays': arrays,
            'upstream': {'provider': 'BS-Rofo-SW-Fixed', 'head_order': list(SW_HEADS),
                         'source_revision': SW_SOURCE_REVISION,
                         'source_active_sha256': SW_ACTIVE_SOURCE_HASH,
                         'cpu_recipe_sha256': SW_CPU_RECIPE_HASH,
                         'assets': SW_ASSETS,
                         'declared_producer_not_independent_attestation': True}}


def infer_components(drums, session):
    """Input-only call; private input copy and exact complete native output heads."""
    _native(drums)
    if session.status != 'ready' or session.model_name != model.MODEL_NAME:
        raise ValueError('An exact ready five-head session is required.')
    consumed = drums.copy()
    before = pcm_sha(consumed)
    heads = session.infer(consumed, sample_rate=44100, batch_size=1, overlap=4, progress=False)
    if pcm_sha(consumed) != before:
        raise ValueError('The MDX session mutated its owned input copy.')
    if not isinstance(heads, dict) or set(heads) != set(DRUM_HEADS):
        raise ValueError('Exactly the five named DrumSep outputs are required.')
    result = {}
    for name in DRUM_HEADS:
        _native(heads[name], len(drums))
        result[name] = heads[name].copy()
    return result


def assemble(original, raw, heads):
    _native(original)
    if set(raw) != set(SW_HEADS) or set(heads) != set(DRUM_HEADS):
        raise ValueError('Exact raw-six and component-five sets are required.')
    for value in [*raw.values(), *heads.values()]:
        _native(value, len(original))
    melodic = sum(raw[n].astype(np.float64) for n in ('other', 'guitar', 'piano'))
    nonkick = sum(heads[n].astype(np.float64) for n in DRUM_HEADS[1:])
    groups = {'vocals': raw['vocals'].copy(), 'bass': raw['bass'].copy(),
              'melodic': melodic.astype(np.float32), 'kick': heads['kick'].copy(),
              'nonkick_percussion': nonkick.astype(np.float32)}
    residuals = {'drum': raw['drums'].astype(np.float64)-(heads['kick'].astype(np.float64)+nonkick),
                 'broad': original.astype(np.float64)-sum(v.astype(np.float64) for v in raw.values())}
    if any(not np.isfinite(v).all() for v in [*groups.values(), *residuals.values()]):
        raise ValueError('Additive outputs are nonfinite.')
    return groups, residuals


def _save(path, value):
    value = value.astype(np.float32)
    _native(value)
    with sf.SoundFile(path, mode='x', samplerate=44100, channels=2, format='WAV', subtype='FLOAT') as f:
        f.write(value)
    actual, rate = sf.read(path, dtype='float32', always_2d=True)
    if rate != 44100 or actual.shape != value.shape or pcm_sha(actual) != pcm_sha(value):
        raise ValueError('Saved FLOAT output differs from its declared single rounding.')
    proof = _hold(path)
    row = {'path': str(path), 'sha256': proof['sha256'], 'decoded_pcm_sha256': pcm_sha(actual),
           'frames': len(actual), 'sample_rate_hz': 44100, 'channels': 2,
           'time_origin_seconds': 0, 'normalization_applied': False,
           'energy': float(np.sum(actual.astype(np.float64)**2)),
           'sample_peak': float(np.max(np.abs(actual)))}
    return actual, row, proof


def _publish(path, value, proofs, check):
    if path.exists():
        raise FileExistsError('Refuse replacing an existing refinement result.')
    for proof in proofs:
        _reprove(proof)
    check()
    owned = None
    try:
        atomic_json(path, value)
        owned = _hold(path)
        print(json.dumps({'status': value['status'], 'result': str(path), 'sha256': owned['sha256']}), flush=True)
        check()
        for proof in [*proofs, owned]:
            _reprove(proof)
    except BaseException:
        if owned is not None and path.exists() and _physical(path) == owned['physical']:
            path.unlink()
        raise


def work(job):
    data = admit_inputs(job)
    destination = Path(job['destination']).absolute()
    if destination.resolve(strict=True) != destination or not destination.is_dir():
        raise ValueError('Owned supervisor destination required.')
    arrays = data['arrays']
    original = arrays['input']
    raw = {n: arrays[n] for n in SW_HEADS}
    pins = {n: pcm_sha(v) for n, v in arrays.items()}
    proofs = [*data['proofs'], *(_hold(Path(__file__).with_name(n)) for n in
              ('drum_refinement.py', 'drum_refinement_model.py', 'drum_refinement_worker.py'))]
    def check_inputs():
        for proof in proofs:
            _reprove(proof)
        if pins != {n: pcm_sha(v) for n, v in arrays.items()}:
            raise ValueError('An admitted raw input array changed.')
        _budget(job['started_monotonic'], job['timeout_seconds'])
    check_inputs()
    with model.load_drum_refinement_model(job['model_root']) as (session, admission):
        check_inputs()
        heads = infer_components(raw['drums'], session)
        check_inputs()
    model.verify_model_admission(admission)
    proofs.extend(admission['files'])
    groups, residuals = assemble(original, raw, heads)
    outputs = {}
    saved = {}
    for prefix, values in [('group', groups), ('head', heads), ('residual', residuals),
                           ('compatibility', {'drums': raw['drums']})]:
        for name, value in values.items():
            key = prefix+'-'+name
            actual, row, proof = _save(destination/(key+'.wav'), value)
            outputs[key] = row
            saved[key] = actual
            proofs.append(proof)
            check_inputs()
    output_pins = {n: pcm_sha(v) for n, v in saved.items()}
    def check():
        check_inputs()
        if output_pins != {n: pcm_sha(v) for n, v in saved.items()}:
            raise ValueError('A published raw output array changed.')
        model.verify_model_admission(admission)
    check()
    if (output_pins['group-bass'] != pins['bass']
            or output_pins['group-vocals'] != pins['vocals']
            or output_pins['compatibility-drums'] != pins['drums']):
        raise ValueError('Unmodified SW bass/vocals/drums must retain their exact PCM.')
    reconstruction = sum(saved['group-'+n].astype(np.float64) for n in GROUPS)
    reconstruction += saved['residual-drum'].astype(np.float64)+saved['residual-broad'].astype(np.float64)
    result = {'schema': 'saved-sw-six-five-group-refinement-v1', 'status': 'complete',
              'source': job['source'], 'source_sha256': job['source_sha256'],
              'clock': {'scope': 'provided_canonical_input_WAV_only', 'sample_rate_hz': 44100,
                        'channels': 2, 'frames': data['frames'], 'canonical_origin_frame': 0,
                        'encoded_original_clock_known': False, 'full_song_coverage_claimed': False},
              'input_binding': {k: v for k, v in data.items() if k != 'arrays'},
              'model_admission': admission, 'model_inference_calls': REFINEMENT_CALLS,
              'outputs': outputs,
              'five_groups': {n: outputs['group-'+n] for n in GROUPS},
              'drum_components': {n: outputs['head-'+n] for n in DRUM_HEADS},
              'compatibility_broad_stems': {'drums': outputs['compatibility-drums'],
                                           'bass': outputs['group-bass'], 'other': outputs['group-melodic'],
                                           'vocals': outputs['group-vocals']},
              'compatibility_drums_semantics': 'Unmodified saved SW drums; not kick plus nonkick.',
              'residuals': {n: outputs['residual-'+n] for n in residuals},
              'residuals_added_to_named_groups': False,
              'saved_groups_plus_saved_residuals_max_absolute_error': float(np.max(np.abs(reconstruction-original))),
              'roundoff_semantics': 'Independent FLOAT32 saves of float64 additive groups/residuals; no fitted correction.',
              'dependencies': proofs, 'normalization_gain_EQ_delay_or_head_selection': False,
              'quality_acceptance_claimed': False, 'commercial_weight_rights_established': False,
              'default_activation': False,
              'limits': {'timeout_seconds': job['timeout_seconds'], 'memory_mib': job['memory_mib'],
                         'available_memory_floor_mib': 256, 'CPU_threads': 2},
              'limitations': ['Refines provided canonical saved stems; no encoded full-song clock is inferred.',
                              'Raw producer metadata is declared provenance, not independent model-run attestation.',
                              'Bass/vocal errors are retained; component sums and residuals do not prove isolation.',
                              'Float WAV peaks may exceed full scale; no mastering/normalization is applied.',
                              'Variable-frame API does not establish full-song CPU fit under 600 seconds.',
                              'Upstream output sanitization can conceal internal nonfinite activations.']}
    _publish(destination/RESULT_NAME, result, proofs, check)
    return result


def verify_publication(job, result_path):
    """Parent-side replay through cleanup; never loads a neural model."""
    result, result_proof = _read_json(result_path)
    if (result.get('schema') != 'saved-sw-six-five-group-refinement-v1'
            or result.get('status') != 'complete' or result.get('source') != job['source']
            or result.get('source_sha256') != job['source_sha256']
            or result.get('model_inference_calls') != REFINEMENT_CALLS
            or result.get('quality_acceptance_claimed') is not False
            or result.get('residuals_added_to_named_groups') is not False
            or result.get('normalization_gain_EQ_delay_or_head_selection') is not False
            or result.get('commercial_weight_rights_established') is not False
            or result.get('default_activation') is not False):
        raise ValueError('Refinement publication identity or declared behavior differs.')
    current = admit_inputs(job, load_audio=False)
    if result['input_binding'] != {k: v for k, v in current.items() if k != 'arrays'}:
        raise ValueError('Fresh input/seal/head ownership differs after worker cleanup.')
    expected_clock = {'scope': 'provided_canonical_input_WAV_only', 'sample_rate_hz': 44100,
                      'channels': 2, 'frames': current['frames'], 'canonical_origin_frame': 0,
                      'encoded_original_clock_known': False, 'full_song_coverage_claimed': False}
    if (result['clock'] != expected_clock
            or result['limits'] != {'timeout_seconds': job['timeout_seconds'],
                                    'memory_mib': job['memory_mib'],
                                    'available_memory_floor_mib': 256, 'CPU_threads': 2}):
        raise ValueError('Provided canonical clock or supervised limits changed.')
    expected = ({'group-'+n for n in GROUPS} | {'head-'+n for n in DRUM_HEADS}
                | {'residual-drum', 'residual-broad', 'compatibility-drums'})
    if set(result['outputs']) != expected:
        raise ValueError('Complete named output closure required.')
    dependencies = result['dependencies']
    for proof in dependencies:
        _reprove(proof)
    proof_map = {p['path']: p for p in dependencies}
    if len(proof_map) != len(dependencies):
        raise ValueError('Duplicate dependency path is not a valid ownership closure.')
    destination = Path(job['destination'])
    for name, row in result['outputs'].items():
        if (row['path'] != str(destination/(name+'.wav')) or row['path'] not in proof_map
                or row['sha256'] != proof_map[row['path']]['sha256']
                or row['frames'] != current['frames'] or row['channels'] != 2
                or row['sample_rate_hz'] != 44100 or row['normalization_applied'] is not False):
            raise ValueError('An owned output role/native/hash association changed.')
    if result['five_groups'] != {n: result['outputs']['group-'+n] for n in GROUPS}:
        raise ValueError('Five-group publication mapping changed.')
    if result['drum_components'] != {n: result['outputs']['head-'+n] for n in DRUM_HEADS}:
        raise ValueError('Named component publication mapping changed.')
    expected_broad = {'drums': result['outputs']['compatibility-drums'],
                      'bass': result['outputs']['group-bass'], 'other': result['outputs']['group-melodic'],
                      'vocals': result['outputs']['group-vocals']}
    if result['compatibility_broad_stems'] != expected_broad:
        raise ValueError('Raw broad drums must remain distinct from component reconstruction.')
    if result['residuals'] != {n: result['outputs']['residual-'+n] for n in ('drum', 'broad')}:
        raise ValueError('Unallocated residual mapping changed.')
    for output, raw in [('group-bass', 'bass'), ('group-vocals', 'vocals'),
                        ('compatibility-drums', 'drums')]:
        if result['outputs'][output]['decoded_pcm_sha256'] != current['rows'][raw]['decoded_pcm_sha256']:
            raise ValueError('An unchanged broad head was replaced by a reconstructed output.')
    if (result['model_admission']['model_root'] != job['model_root']
            or any(p not in dependencies for p in current['proofs'])
            or any(p not in dependencies for p in result['model_admission']['files'])):
        raise ValueError('Consumed source/raw/model closure is incomplete.')
    model.verify_model_admission(result['model_admission'])
    _reprove(result_proof)
    _budget(job['started_monotonic'], job['timeout_seconds'])


if __name__ == '__main__':
    job, _ = _read_json(Path(sys.argv[1]))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination'])/'worker-error.json',
                    {'type': type(error).__name__, 'error': str(error)[:2000]})
        raise
