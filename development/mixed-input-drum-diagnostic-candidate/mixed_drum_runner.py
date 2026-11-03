"""One direct MDX inference on actual saved V01/V03 full mixtures; research only."""
import argparse
import gc
import hashlib
import importlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CASES = ('V01', 'V03')
PROFILE = {'name': 'MIXED_DRUM_ORIGINAL600', 'timeout_seconds': 600,
           'process_tree_memory_mib': 3072, 'floor_mib': 256,
           'minimum_launch_mib': 1536, 'cpu_threads': 2}


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stamp(path):
    s = Path(path).stat()
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_nlink, s.st_mode]


def hold(path, expected_sha):
    path = Path(path)
    physical = stamp(path)
    if sha(path) != expected_sha or stamp(path) != physical:
        raise ValueError('Original artifact changed during admission')
    return (path, physical, expected_sha)


def reprove(proof):
    path, physical, expected = proof
    if stamp(path) != physical or sha(path) != expected or stamp(path) != physical:
        raise ValueError('Original artifact owner/content changed')


def budget(started, clock=time.monotonic):
    if clock() - started >= 600:
        raise TimeoutError('Original600 total mixed-input measurement deadline exhausted')


def helpers():
    pin_path = HERE/'SOURCE.json'
    pin = json.loads(pin_path.read_bytes())
    proofs = [hold(pin_path, sha(pin_path)), hold(Path(__file__), sha(Path(__file__)))]
    for name, expected in pin['helper_files'].items():
        path = ROOT/name
        if path.stat().st_size != expected['bytes']:
            raise ValueError('Frozen helper length differs')
        proofs.append(hold(path, expected['sha256']))
    modules = {}
    for name, folder in [('fixture', 'stem-variety-candidate'), ('runner', 'kit-stem-separation-candidate'),
                         ('teacher', 'kit-stem-separation-candidate')]:
        location = ROOT/'development'/folder
        sys.path.insert(0, str(location))
        value = importlib.import_module(name)
        if Path(value.__file__).resolve() != location/(name+'.py'):
            raise ValueError('Frozen helper import origin differs')
        modules[name] = value
    return modules['fixture'], modules['runner'], modules['teacher'], proofs


def runtime_proofs(C, inventory):
    proofs = [hold(C.REPO/'.runtime/mdx-upstream'/name, digest)
              for name, digest in inventory['tracked_file_sha256'].items()]
    spec = importlib.util.find_spec('mdxnet_infer')
    if spec is None or spec.origin is None:
        raise ValueError('Original MDX installed package missing')
    package = Path(spec.origin).resolve().parent
    proofs += [hold(package/name, digest)
               for name, digest in inventory['installed_package_file_sha256'].items()]
    return proofs


def assets(work):
    """Exactly the existing MDX checkpoint/config; no broad model assets."""
    _, C, _, proofs = helpers()
    work = Path(work)
    work.mkdir(parents=True, exist_ok=False)
    inventory = C.upstream_inventory()
    proofs += runtime_proofs(C, inventory)
    pin = json.loads((HERE/'SOURCE.json').read_bytes())
    rows = {}
    if set(pin['mdx_assets']) != set(C.ASSETS):
        raise ValueError('Exactly original two MDX assets required')
    for name, (size, digest) in C.ASSETS.items():
        expected = pin['mdx_assets'][name]
        if expected['bytes'] != size or expected['sha256'] != digest:
            raise ValueError('Original MDX asset pin differs')
        path = work/'assets'/name
        C.acquire(expected['url'], path, size, digest)
        proof = hold(path, digest)
        rows[name] = {'path': str(path.resolve()), 'bytes': size, 'sha256': digest, 'physical': proof[1]}
        proofs.append(proof)
    if C.upstream_inventory() != inventory:
        raise ValueError('Original MDX runtime changed during asset acquisition')
    for proof in proofs:
        reprove(proof)
    C.record(work/'MIXED-MDX-ASSET-ADMISSION.json', {'schema': 'mixed-drum-original-mdx-assets-v1',
        'mdx_assets': rows, 'upstream': inventory, 'source_pin_sha256': sha(HERE/'SOURCE.json'),
        'commercial_weight_rights_established': False, 'model_inference_performed': False})


def validate_input(original, row, proof):
    import numpy as np
    import soundfile as sf
    reprove(proof)
    if (str(Path(row['path']).resolve()) != str(Path(proof[0]).resolve()) or
            row['physical'] != proof[1] or row['sha256'] != proof[2] or
            row['sample_rate_hz'] != 44100 or row['channels'] != 2 or
            not isinstance(original, np.ndarray) or original.dtype != np.dtype('float32') or
            original.shape != (row['frames'], 2) or row['frames'] <= 0 or
            not np.isfinite(original).all()):
        raise ValueError('Full mixed original input identity/geometry differs')
    saved, rate = sf.read(row['path'], dtype='float32', always_2d=True)
    pcm = lambda a: hashlib.sha256(a.astype('<f4', copy=False).tobytes(order='C')).hexdigest()
    if rate != 44100 or pcm(original) != row['decoded_pcm_sha256'] or pcm(saved) != row['decoded_pcm_sha256']:
        raise ValueError('Full mixed original PCM differs from saved input')
    reprove(proof)


def input_levels(original):
    """Diagnostic levels of actual input only; never alter its samples."""
    import numpy as np
    value = original.astype('float64')
    peak = float(np.max(np.abs(value)))
    rms = float(np.sqrt(np.mean(value*value)))
    return {'sample_peak_linear': peak, 'sample_peak_dbfs': 20*math.log10(peak) if peak > 0 else None,
            'rms_linear': rms, 'rms_dbfs': 20*math.log10(rms) if rms > 0 else None,
            'computed_before_model_inference': True, 'normalization_applied': False}


def run_session(original, *, input_record, input_proof, session, teacher, started, clock=time.monotonic):
    """No gold reference accepted; exact saved full mixture goes to MDX once."""
    try:
        validate_input(original, input_record, input_proof)
        budget(started, clock)
        session.load()
        budget(started, clock)
        heads = teacher._infer_direct_heads(original, session)
        reprove(input_proof)
        budget(started, clock)
        return heads
    finally:
        session.close()


def kick_screen(metric):
    if metric['reference_energy'] <= 0 or metric['latency_or_gain_fitted'] is not False:
        raise ValueError('Positive unfitted recorded kick metric required')
    for key in ('reference_energy', 'error_energy', 'target_absent_energy'):
        if not math.isfinite(metric[key]) or metric[key] < 0:
            raise ValueError('Finite nonnegative metric energy required')
    snr = metric['snr_status'] == 'exact_zero_error' and metric['error_energy'] == 0
    snr = snr or (metric['snr_status'] == 'finite' and metric['snr_db'] is not None
                  and math.isfinite(metric['snr_db']) and metric['snr_db'] >= 10)
    attacks = bool(metric['events']) and all(
        e['reference_attack_crossing_frame'] is not None and e['estimate_attack_crossing_frame'] is not None
        and e['attack_delay_frames'] == e['estimate_attack_crossing_frame']-e['reference_attack_crossing_frame']
        and abs(e['attack_delay_frames']) <= .01*metric['sample_rate_hz'] for e in metric['events'])
    checks = {'kick_raw_snr_ge10dB': bool(snr),
              'kick_outside_support_le1percent_reference': metric['target_absent_energy'] <= .01*metric['reference_energy'],
              'kick_attack_crossings_le10ms': bool(attacks)}
    return {'checks': checks, 'kick_engineering_screen_pass': all(checks.values()),
            'not_applicable': ['Current broad-drums proxy improvement: no broad separator called.',
                               'Bass/vocals/melodic five-group criteria: no estimates exist.'],
            'professional_or_general_music_quality_accepted': False}


def measure(work, case, acquisition_path, asset_work):
    import numpy as np
    import torch
    if case not in CASES:
        raise ValueError('Only frozen V01 and V03 mixed-input cases permitted')
    started = time.monotonic()
    F, C, T, proofs = helpers()
    work = Path(work)
    work.mkdir(parents=True, exist_ok=False)
    acquisition_path = Path(acquisition_path)
    acquisition = json.loads(acquisition_path.read_bytes())
    proofs.append(hold(acquisition_path, sha(acquisition_path)))
    proofs += [hold(Path(row['path']), row['sha256']) for row in acquisition['assets']]
    data = F.build_fixture(work, case, acquisition_path=acquisition_path)
    proofs += data['frozen_file_proofs']
    proofs.append(hold(data['freeze_path'], sha(data['freeze_path'])))
    admission_path = Path(asset_work)/'MIXED-MDX-ASSET-ADMISSION.json'
    proofs.append(hold(admission_path, sha(admission_path)))
    admitted = json.loads(admission_path.read_bytes())
    inventory = C.upstream_inventory()
    if admitted['upstream'] != inventory or admitted['source_pin_sha256'] != sha(HERE/'SOURCE.json'):
        raise ValueError('Original MDX source admission differs')
    proofs += runtime_proofs(C, inventory)
    if set(admitted['mdx_assets']) != set(C.ASSETS):
        raise ValueError('Exactly two original MDX assets required')
    for name, (size, digest) in C.ASSETS.items():
        row = admitted['mdx_assets'][name]
        path = Path(asset_work)/'assets'/name
        if (Path(row['path']).resolve() != path.resolve() or row['bytes'] != size or row['sha256'] != digest
                or path.stat().st_size != size):
            raise ValueError('Original MDX model/config identity differs')
        proof = (path, row['physical'], digest)
        reprove(proof)
        proofs.append(proof)
    budget(started)
    validate_input(data['original'], data['input_record'], data['input_proof'])
    signal_levels = input_levels(data['original'])
    torch.set_num_threads(2)
    from mdxnet_infer import MDX23CInference, MDXNetSession
    engine = MDX23CInference(config_path=admitted['mdx_assets'][C.CONFIG]['path'], device='cpu', model_name='drumsep-6stem')
    checkpoint = torch.load(admitted['mdx_assets'][C.CKPT]['path'], map_location='cpu', weights_only=True, mmap=True)
    if isinstance(checkpoint, dict) and 'state_dict' in checkpoint:
        checkpoint = checkpoint['state_dict']
    elif isinstance(checkpoint, dict) and 'model_state_dict' in checkpoint:
        checkpoint = checkpoint['model_state_dict']
    if not isinstance(checkpoint, dict) or not checkpoint or not all(isinstance(k, str) and isinstance(v, torch.Tensor) for k, v in checkpoint.items()):
        raise ValueError('Unsupported safe MDX tensor-only checkpoint; no pickle fallback')
    engine.model.load_state_dict(checkpoint, strict=True)
    del checkpoint
    gc.collect()
    session = MDXNetSession(model=engine, model_name='drumsep-6stem', device='cpu', progress=False)
    try:
        heads = run_session(data['original'], input_record=data['input_record'], input_proof=data['input_proof'],
                            session=session, teacher=T, started=started)
    finally:
        del session, engine
        gc.collect()
    output = work/'raw-mdx-heads'
    output.mkdir()
    records = {name: F.save_wave(output/(name+'.wav'), value, 44100) for name, value in heads.items()}
    proofs += [(Path(row['path']), row['physical'], row['sha256']) for row in records.values()]
    nonkick = sum((a.astype('float64') for name, a in heads.items() if name != 'kick'),
                  np.zeros(data['original'].shape, dtype='float64'))
    metrics = {'direct_mixed_mdx_kick': T.measure_named(data['group_references']['kick'], heads['kick'], data['group_support']['kick']),
               'summed_nonkick_heads_diagnostic': T.measure_named(data['group_references']['nonkick_percussion'], nonkick, data['group_support']['nonkick_percussion'])}
    assessment = kick_screen(metrics['direct_mixed_mdx_kick'])
    if C.upstream_inventory() != inventory:
        raise ValueError('MDX actual source changed during inference')
    for proof in proofs:
        reprove(proof)
    budget(started)
    result = work/'MIXED-DRUM-RESULT.json'
    C.record(result, {'schema': 'actual-full-mixed-input-mdx-diagnostic-v1', 'status': 'measured', 'case': case,
        'profile': PROFILE, 'elapsed_seconds': time.monotonic()-started,
        'model_inference_calls': {'drumsep': 1, 'bs_roformer': 0, 'scnet': 0, 'hdemucs': 0},
        'input_kind': 'actual_saved_complete_fixture_mix_not_true_drums_or_broad_stem',
        'input': data['input_record'], 'input_signal_levels': signal_levels, 'fixture': data['freeze'], 'output_heads': records,
        'upstream': inventory, 'asset_admission': admitted, 'metrics': metrics, 'assessment': assessment,
        'no_EQ_filter_normalization_gain_or_delay_fit': True, 'quality_acceptance_claimed': False,
        'not_measured': ['bass', 'vocals', 'melodic', 'production five-group separation', 'broad-stage proxy improvement'],
        'limitations': ['Two fixed recorded-reference cases only; not natural-music purity.',
            'Model heads can contain bass and other leakage; no residual is relabeled bass.',
            'Upstream nonfinite sanitization remains a limitation.',
            'SNR/crossings are engineering diagnostics, not professional judgments.',
            'Research checkpoint commercial weight terms remain unestablished.']})
    result_proof = hold(result, sha(result))
    try:
        for proof in [*proofs, result_proof]:
            reprove(proof)
        budget(started)
    except BaseException:
        if result.exists() and stamp(result) == result_proof[1]:
            result.unlink()
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=('assets', 'measure'), required=True)
    p.add_argument('--work-root', type=Path, required=True)
    p.add_argument('--case', choices=CASES)
    p.add_argument('--acquisition-path', type=Path)
    p.add_argument('--asset-work', type=Path)
    a = p.parse_args()
    if a.mode == 'assets':
        assets(a.work_root)
    else:
        if a.case is None or a.acquisition_path is None or a.asset_work is None:
            p.error('Measurement requires fixed case, scoped acquisition and original MDX assets')
        measure(a.work_root, a.case, a.acquisition_path, a.asset_work)


if __name__ == '__main__':
    main()
