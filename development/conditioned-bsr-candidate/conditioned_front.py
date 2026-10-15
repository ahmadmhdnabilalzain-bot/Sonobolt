"""Explicit input-only BSR peak conditioning; restored broad stems precede MDX."""
import copy
import hashlib
import importlib
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
BROAD = ('drums', 'bass', 'other', 'vocals')
POLICY = {'name': 'bsr_front_peak025_max256_v1', 'target_peak_linear': .25,
          'maximum_gain': 256., 'minimum_gain': 1., 'factor_uses_gold': False,
          'scope': 'BSR input only; reciprocal ALL four broad outputs before unchanged MDX'}


def dependencies():
    """Pin unchanged published primitives before import; no model loads here."""
    source_path = HERE/'SOURCE.json'
    source_bytes = source_path.read_bytes()
    pin = json.loads(source_bytes)
    for name, row in pin['helper_files'].items():
        path = ROOT/name
        body = path.read_bytes()
        if len(body) != row['bytes'] or hashlib.sha256(body).hexdigest() != row['sha256']:
            raise ValueError('Frozen conditioning dependency changed: '+name)
    location = ROOT/'development/bsr-reusable-candidate'
    sys.path.insert(0, str(location))
    I = importlib.import_module('reusable_inference')
    if Path(I.__file__).resolve() != location/'reusable_inference.py':
        raise ValueError('Frozen reusable inference import origin differs')
    R = I.frozen()
    C, T = R.helpers()
    proofs = [R.hold({'path': str(ROOT/name), 'sha256': row['sha256']})
              for name, row in pin['helper_files'].items()]
    proofs += [R.hold({'path': str(source_path), 'sha256': hashlib.sha256(source_bytes).hexdigest()}),
               R.hold({'path': str(Path(__file__)), 'sha256': R.sha(Path(__file__))})]
    for proof in proofs:
        R.reprove(proof)
    return I, R, C, T, proofs


def choose_gain(original):
    """One finite scalar from entire original PCM, no target/reference input."""
    import numpy as np
    if (not isinstance(original, np.ndarray) or original.dtype != np.dtype('float32')
            or original.ndim != 2 or original.shape[1] != 2 or len(original) == 0
            or not np.isfinite(original).all()):
        raise ValueError('Original conditioning input must be finite nonempty FLOAT32 stereo')
    values = original.astype('float64')
    peak = float(np.max(np.abs(values)))
    if peak == 0:
        raise ValueError('Exact digital silence has no conditioning experiment')
    rms = float(np.sqrt(np.mean(values*values)))
    gain = min(256., max(1., .25/peak))
    if not math.isfinite(gain) or not 1 <= gain <= 256:
        raise ValueError('Fixed input-only conditioning factor is invalid')
    return {'policy': copy.deepcopy(POLICY), 'gain': gain, 'reciprocal_gain': 1./gain,
            'input_sample_peak': peak, 'input_rms': rms,
            'input_sample_peak_dbfs': 20*math.log10(peak),
            'input_rms_dbfs': 20*math.log10(rms) if rms > 0 else None,
            'cap_reached': gain == 256., 'conditioning_uses_gold_or_score': False}


def scale_input(original, gain):
    import numpy as np
    if type(gain) not in (int, float) or not math.isfinite(gain) or not 1 <= gain <= 256:
        raise ValueError('Conditioning gain outside frozen policy')
    scaled = (original.astype('float64')*gain).astype('float32')
    if scaled.shape != original.shape or not np.isfinite(scaled).all():
        raise ValueError('Conditioned FLOAT32 input is nonfinite or changed geometry')
    return scaled


def restore_broad(predicted, gain, frames):
    """Every author broad head restored once; no per-head fitting/normalization."""
    import numpy as np
    if not isinstance(predicted, dict) or set(predicted) != set(BROAD):
        raise ValueError('All four conditioned broad heads required')
    if type(gain) not in (int, float) or not math.isfinite(gain) or not 1 <= gain <= 256:
        raise ValueError('Restoration gain outside frozen policy')
    restored = {}
    for name in BROAD:
        value = predicted[name]
        if (not isinstance(value, np.ndarray) or value.dtype != np.dtype('float32')
                or value.shape != (frames, 2) or not np.isfinite(value).all()):
            raise ValueError('Conditioned broad head geometry/nonfinite samples differ')
        actual = (value.astype('float64')/gain).astype('float32')
        if not np.isfinite(actual).all():
            raise ValueError('Restored broad FLOAT32 head is nonfinite')
        restored[name] = actual
    return restored


def save_owned(R, T, path, value):
    """Save actual FLOAT32 boundary and retain its original file/PCM/owner."""
    actual, row = T._save_float(path, value)
    if R.pcm_sha(actual) != R.pcm_sha(value.astype('float32')):
        raise ValueError('Saved conditioning boundary changed expected FLOAT32 PCM bits')
    row['decoded_pcm_sha256'] = R.pcm_sha(actual)
    proof = R.hold(row)
    row['physical'] = list(proof[1])
    R.reprove(proof)
    return actual, row, proof


def run_inference(original, *, input_record, input_proof, admitted, work_root, started):
    """No GT accepted. One original shared900 clock covers BOTH unchanged models."""
    import numpy as np
    I, R, C, T, code_proofs = dependencies()
    I.check_budget(R, started)
    original, original_row = I.bind_input(R, original, input_record, input_proof)
    state = I.admit_assets(R, admitted)
    conditioning = choose_gain(original)
    gain = conditioning['gain']
    root = Path(work_root)/'conditioned-inference'
    root.mkdir(parents=True, exist_ok=False)
    proofs = [input_proof, *code_proofs, *state['proofs']]
    records = {}
    conditioned, row, proof = save_owned(R, T, root/'conditioned-original.wav', scale_input(original, gain))
    records['conditioned-input'] = row
    proofs.append(proof)
    conditioning['original'] = original_row
    conditioning['conditioned_input'] = row
    conditioning['source_clock'] = {'sample_rate_hz': 44100, 'channels': 2, 'frames': len(original),
                                    'canonical_origin_frame': 0, 'alignment_offset_frames': 0}
    conditioning['actual_input_roundtrip_max_abs_error'] = float(np.max(np.abs(
        conditioned.astype('float64')/gain-original.astype('float64'))))
    conditioning['roundtrip_bit_exact_claim'] = False
    freeze_path = root/'CONDITIONING-BEFORE-INFERENCE.json'
    C.record(freeze_path, conditioning)
    freeze_proof = R.hold({'path': str(freeze_path), 'sha256': R.sha(freeze_path)})
    proofs.append(freeze_proof)
    for item in proofs:
        R.reprove(item)
    I.check_budget(R, started)
    # The author BSR sees the actual SAVED conditioned array, never original GT.
    model_domain = I.broad_forward(R, conditioned, state)
    saved_model_domain = {}
    for name in BROAD:
        value, record, held = save_owned(R, T, root/('conditioned-broad-'+name+'.wav'), model_domain[name])
        saved_model_domain[name] = value
        records['conditioned-broad-'+name] = record
        proofs.append(held)
    restored = restore_broad(saved_model_domain, gain, len(original))
    restored_proofs = {}
    for name in BROAD:
        value, record, held = save_owned(R, T, root/('restored-broad-'+name+'.wav'), restored[name])
        restored[name] = value
        record['restoration'] = {'gain': gain, 'operation': 'FLOAT32(FLOAT64(saved conditioned BSR head)/gain)',
                                'conditioned_head_pcm_sha256': records['conditioned-broad-'+name]['decoded_pcm_sha256']}
        records['restored-broad-'+name] = record
        restored_proofs[name] = held
        proofs.append(held)
    del model_domain, saved_model_domain
    for item in proofs:
        R.reprove(item)
    I.environment_unchanged(R, state)
    I.check_budget(R, started)
    # Same MDX API and input units as original cascade; original residual basis.
    kit = I.kit_forward(R, original, restored, state, records['restored-broad-drums'],
                        restored_proofs['drums'], started)
    reconstructed = np.zeros(original.shape, dtype='float64')
    for value in [*kit['groups'].values(), *kit['residuals'].values()]:
        reconstructed += value.astype('float64')
    reconstruction_error = float(np.max(np.abs(reconstructed-original.astype('float64'))))
    if not np.isfinite(reconstructed).all() or reconstruction_error > 1e-6:
        raise ValueError('Original-unit groups plus explicit residuals fail reconstruction')
    for name, value in {**{'head-'+n: a for n, a in kit['drum_heads'].items()},
                        **{'group-'+n: a for n, a in kit['groups'].items()},
                        **{'residual-'+n: a for n, a in kit['residuals'].items()}}.items():
        _, record, held = save_owned(R, T, root/(name+'.wav'), value)
        records[name] = record
        proofs.append(held)
    I.environment_unchanged(R, state)
    for item in proofs:
        R.reprove(item)
    I.check_budget(R, started)
    provenance = {'schema': 'explicit-conditioned-BSR-restored-before-MDX-v1', 'status': 'separated_raw',
        'profile': copy.deepcopy(R.PROFILE), 'elapsed_seconds': time.monotonic()-started,
        'original_input': original_row, 'original_input_proof': I.proof_row(input_proof),
        'conditioning': conditioning, 'conditioning_freeze_sha256': freeze_proof[2],
        'bsr_actual_input': records['conditioned-input'],
        'bsr_returned_domain': 'conditioned signal units; all four raw model heads retained separately',
        'restored_broad_domain': 'original signal units after common reciprocal factor and declared FLOAT32 rounding',
        'mdx_input': {'origin': 'saved gain-restored conditioned BSR drums',
                      'original_saved_drums': records['restored-broad-drums'],
                      'consumed_pcm_sha256': kit['metadata']['input_drum_pcm_sha256']},
        'geometry': conditioning['source_clock'], 'encoded_native_clock_mapping': 'NOT_ESTABLISHED',
        'model_inference_calls': {'bs_roformer': 1, 'drumsep': 1, 'hdemucs': 0},
        'source': {'bs_roformer': state['bsr_source'], 'drumsep': state['mdx_source']},
        'admission': state['record'], 'original_recipe': state['original_document'], 'cpu_recipe': state['document'],
        'adapter': kit['metadata'], 'output_records': records,
        'groups_plus_explicit_residuals_max_error': reconstruction_error,
        'retained_original_proofs': [I.proof_row(p) for p in proofs],
        'input_conditioning_applied': True, 'metric_gain_or_delay_fitted': False,
        'EQ_compression_or_per_stem_normalization': False, 'quality_acceptance_claimed': False,
        'limits': ['Input-only gain sensitivity trial; not author-recommended training normalization.',
                   'Conditioning can change nonlinear model behavior; success is not promised.',
                   'No gold references, transcript, score or pass flag enters this raw API.',
                   'MDX receives restored original units; its input gain recipe is unchanged.',
                   'Residuals can contain any source; never label them clean stems.',
                   'Model sanitization and unestablished commercial weight terms remain.']}
    path = root/'CONDITIONED-INFERENCE.json'
    C.record(path, provenance)
    result_proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    try:
        for item in [*proofs, result_proof]:
            R.reprove(item)
        I.environment_unchanged(R, state)
        I.check_budget(R, started)
    except BaseException:
        if path.exists() and R.physical(path) == result_proof[1]:
            path.unlink()
        raise
    return {'broad': restored, 'kit': kit, 'conditioning': conditioning,
            'provenance': provenance, 'provenance_path': path,
            'output_records': records, 'original_proofs': tuple([*proofs, result_proof])}
