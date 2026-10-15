"""Research-only paired drum components on one owned FT-drums waveform; no other FT targets."""
import argparse
import copy
import gc
import hashlib
import importlib
import json
import math
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = ('V03', 'V04')
SIX = ('kick', 'snare', 'toms', 'hh', 'ride', 'crash')
FIVE = ('kick', 'snare', 'toms', 'hh', 'cymbals')
PROFILE = {'name': 'COMPONENT_PAIR900', 'timeout_seconds': 900,
           'process_tree_memory_mib': 3072, 'floor_mib': 256,
           'minimum_launch_mib': 1536, 'cpu_threads': 2}


def pin():
    return json.loads((HERE/'SOURCE.json').read_bytes())


def helpers():
    if pin()['profile'] != PROFILE:
        raise ValueError('Exact predeclared COMPONENT_PAIR900 resource profile required')
    for name, row in pin()['helper_files'].items():
        body = (ROOT/name).read_bytes()
        if len(body) != row['bytes'] or hashlib.sha256(body).hexdigest() != row['sha256']:
            raise ValueError('Frozen parent helper/source/criteria differs: '+name)
    folder = ROOT/'development/htdemucs-ft-cascade-candidate'
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    ft = importlib.import_module('ft_runner')
    if Path(ft.__file__).resolve() != folder/'ft_runner.py':
        raise ValueError('FT helper import origin differs')
    return ft, ft.helpers()


def budget(I, R, started):
    I.check_budget(R, started)


def assets(work):
    """Acquire exactly one official FT target, original six-head assets and pinned five-head pair."""
    ft, (I, R, C, T, H, F, E) = helpers()
    source = pin()
    work = Path(work)
    ft_source, mdx_source = ft.inventory(), C.upstream_inventory()
    expected = source['ft_drums_asset']
    row = R.download({**expected, 'sha256': None}, work/'ft-assets'/expected['filename'])
    if row['sha256'] != ft.verify_checkpoint(row['path'], expected):
        raise ValueError('Observed FT drums bytes differ during acquisition')
    row.update(target='drums', publisher_md5=expected['md5'],
               publisher_sha256_prefix=expected['sha256_prefix'],
               full_sha256_origin='Observed after official size/MD5/SHA8 verification')
    old, new = {}, {}
    for name, expected in source['old_mdx_assets'].items():
        if C.ASSETS[name] != (expected['bytes'], expected['sha256']):
            raise ValueError('Original six-head asset pin differs')
        path = work/'assets'/name
        C.acquire(expected['url'], path, expected['bytes'], expected['sha256'])
        old[name] = {**expected, 'path': str(path), 'physical': R.physical(path)}
    for role, expected in source['new_five_assets'].items():
        path = work/'five-assets'/expected['filename']
        C.acquire(expected['url'], path, expected['bytes'], expected['sha256'])
        new[role] = {**expected, 'path': str(path), 'physical': R.physical(path)}
    if ft.inventory() != ft_source or C.upstream_inventory() != mdx_source:
        raise ValueError('Pinned FT/MDX source changed during acquisition')
    C.record(work/'PAIR-ASSET-ADMISSION.json', {'schema': 'one-ft-two-component-assets-before-load-v1',
        'source_pin_sha256': R.sha(HERE/'SOURCE.json'), 'source': ft_source,
        'mdx_source': mdx_source, 'ft_drums': row, 'old_mdx': old, 'new_five': new,
        'inference_performed': False, 'commercial_weight_rights_established': False})


def admit(asset_work):
    ft, (I, R, C, T, H, F, E) = helpers()
    path = Path(asset_work)/'PAIR-ASSET-ADMISSION.json'
    proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    record = json.loads(path.read_bytes())
    R.reprove(proof)
    source = pin()
    if (record['source_pin_sha256'] != R.sha(HERE/'SOURCE.json')
            or record['source'] != ft.inventory() or record['mdx_source'] != C.upstream_inventory()
            or set(record['old_mdx']) != set(source['old_mdx_assets'])
            or set(record['new_five']) != {'checkpoint', 'config'}):
        raise ValueError('Original paired asset/source admission differs')
    proofs = [proof]
    row, expected = record['ft_drums'], source['ft_drums_asset']
    if (row['target'] != 'drums' or row['url'] != expected['url'] or row['bytes'] != expected['bytes']
            or row['publisher_md5'] != expected['md5']
            or row['publisher_sha256_prefix'] != expected['sha256_prefix']):
        raise ValueError('Exactly the original official FT drums asset is required')
    owned = (Path(row['path']), row['physical'], row['sha256'])
    R.reprove(owned)
    if ft.verify_checkpoint(row['path'], expected) != row['sha256']:
        raise ValueError('Observed FT drums full digest changed')
    proofs.append(owned)
    for field, expected_rows in [('old_mdx', source['old_mdx_assets']),
                                 ('new_five', source['new_five_assets'])]:
        for name, expected in expected_rows.items():
            row = record[field][name]
            if any(row[k] != expected[k] for k in ('url', 'bytes', 'sha256')):
                raise ValueError('Exact component checkpoint/config association differs')
            owned = (Path(row['path']), row['physical'], row['sha256'])
            R.reprove(owned)
            proofs.append(owned)
    for path in [Path(__file__), HERE/'SOURCE.json', *(ROOT/n for n in source['helper_files'])]:
        proofs.append(R.hold({'path': str(path), 'sha256': R.sha(path)}))
    # This minimal internal FT state has only the target which load_target will actually consume.
    # It is not a fabricated four-target admission or a four-stem result.
    return {'record': record, 'source': record['source'], 'mdx_source': record['mdx_source'],
            'proofs': proofs, 'ft_state': {'record': {'ft_assets': {'drums': record['ft_drums']}},
            'source': record['source'], 'mdx_source': record['mdx_source'], 'proofs': proofs}}


def unchanged(state, ft, R, C):
    proof = state['proofs'][0]
    R.reprove(proof)
    if (json.loads(Path(proof[0]).read_bytes()) != state['record']
            or state['source'] != state['record']['source']
            or state['mdx_source'] != state['record']['mdx_source']
            or state['ft_state']['record'] != {'ft_assets': {'drums': state['record']['ft_drums']}}
            or state['ft_state']['source'] != state['source']
            or state['ft_state']['mdx_source'] != state['mdx_source']
            or state['ft_state']['proofs'] != state['proofs']):
        raise ValueError('Original minimal FT-drums admission/state association differs')
    ft.environment_unchanged(state['ft_state'], R, C)
    for proof in state['proofs']:
        R.reprove(proof)


def five_config(document):
    expected = pin()['new_config']
    if (not isinstance(document, dict) or document.get('audio') != expected['audio']
            or document.get('model') != expected['model']
            or document.get('inference') != expected['inference']
            or document.get('training', {}).get('instruments') != list(FIVE)
            or document['training'].get('target_instrument') is not None):
        raise ValueError('Exact pinned five-head architecture/order/recipe required')
    return copy.deepcopy(document)


def tensor_state(package, is_tensor):
    if isinstance(package, dict) and 'state_dict' in package:
        package = package['state_dict']
    elif isinstance(package, dict) and 'model_state_dict' in package:
        package = package['model_state_dict']
    if (not isinstance(package, dict) or not package
            or not all(type(k) is str and is_tensor(v) for k, v in package.items())):
        raise ValueError('Only safe tensor-only state dictionaries are supported; no pickle fallback')
    return package


def infer_components(drums, *, session, expected_heads, R):
    import numpy as np
    if (expected_heads not in (SIX, FIVE) or getattr(session, 'status', None) != 'ready'
            or getattr(session, 'model_name', None) != ('drumsep-6stem' if expected_heads == SIX else 'drumsep-5stem')
            or not isinstance(drums, np.ndarray) or drums.dtype != np.dtype('float32')
            or drums.ndim != 2 or drums.shape[1] != 2 or len(drums) == 0 or not np.isfinite(drums).all()):
        raise ValueError('Exact ready component session and finite native FLOAT32 drums required')
    consumed = drums.copy()
    digest = R.pcm_sha(consumed)
    heads = session.infer(consumed, sample_rate=44100, batch_size=1, overlap=4, progress=False)
    if R.pcm_sha(consumed) != digest:
        raise ValueError('Component session mutated its owned input copy')
    if not isinstance(heads, dict) or set(heads) != set(expected_heads):
        raise ValueError('Exact named component output heads required')
    result = {}
    for name in expected_heads:
        value = heads[name]
        if (not isinstance(value, np.ndarray) or value.dtype != np.dtype('float32')
                or value.shape != drums.shape or not np.isfinite(value).all()):
            raise ValueError('Component output geometry/finite/FLOAT32 contract differs')
        result[name] = value.copy()
    nonkick = np.zeros(drums.shape, np.float64)
    for name in expected_heads[1:]:
        nonkick += result[name].astype(np.float64)
    return {'heads': result, 'groups': {'kick': result['kick'].copy(), 'nonkick_percussion': nonkick},
            'residual': drums.astype(np.float64)-(nonkick+result['kick'].astype(np.float64)),
            'consumed_pcm_sha256': digest, 'nonkick_members': list(expected_heads[1:])}


def component_forward(drums, *, row, proof, state, variant, started, ft, I, R, C):
    import torch
    import yaml
    if variant not in ('old_six', 'new_five'):
        raise ValueError('Only fixed old-six/new-five variants exist')
    budget(I, R, started)
    unchanged(state, ft, R, C)
    R.reprove(proof)
    if row['sha256'] != proof[2] or R.pcm_sha(drums) != row['decoded_pcm_sha256']:
        raise ValueError('Both components must consume the same once-saved owned FT drums')
    record = state['record']
    if variant == 'old_six':
        checkpoint = record['old_mdx'][C.CKPT]['path']
        config_path = record['old_mdx'][C.CONFIG]['path']
        heads, model_name = SIX, 'drumsep-6stem'
    else:
        checkpoint = record['new_five']['checkpoint']['path']
        config_path = record['new_five']['config']['path']
        heads, model_name = FIVE, 'drumsep-5stem'
    from mdxnet_infer import MDX23CInference, MDXNetSession
    from mdxnet_infer.config import MDX23CConfig
    if variant == 'new_five':
        config = MDX23CConfig.from_mapping(five_config(yaml.safe_load(Path(config_path).read_bytes())))
        engine = MDX23CInference(config=config, device='cpu', model_name=model_name)
    else:
        engine = MDX23CInference(config_path=config_path, device='cpu', model_name=model_name)
    session = None
    try:
        torch.set_num_threads(2)
        package = torch.load(checkpoint, map_location='cpu', weights_only=True, mmap=True)
        values = tensor_state(package, lambda v: isinstance(v, torch.Tensor))
        engine.model.load_state_dict(values, strict=True)
        del values, package
        gc.collect()
        engine.model.float().cpu().eval()
        if tuple(engine.stem_names) != heads:
            raise ValueError('Actual loaded model output order differs')
        session = MDXNetSession(model=engine, model_name=model_name, device='cpu', progress=False)
        session.load()  # Supplied-model constructor is already ready; explicit idempotent lifecycle.
        result = infer_components(drums, session=session, expected_heads=heads, R=R)
    finally:
        if session is not None:
            session.close()
        del session, engine
        gc.collect()
    R.reprove(proof)
    unchanged(state, ft, R, C)
    budget(I, R, started)
    return result


def drums_forward(original, normalized, mean, scale, *, state, started, ft, I, R, C, H):
    """Exactly one original selected FT-drums pass with unchanged canonical centered OLA."""
    import numpy as np
    import torch
    budget(I, R, started)
    model, recipe = ft.load_target(state['ft_state'], 'drums', R, C)
    try:
        window = recipe['segment_frames']
        output = np.zeros_like(original)
        def read(start, count):
            budget(I, R, started)
            return normalized[start:start+count].T.copy()
        def predict(chunk):
            with torch.inference_mode():
                return model(torch.from_numpy(chunk).unsqueeze(0))[0].cpu().numpy()
        for start, prediction in H.stream_predictions(read, predict, frames=len(original),
                                                       window=window, hop=int(.75*window)):
            budget(I, R, started)
            output[start:start+prediction.shape[-1]] = ft.selected_restored(
                prediction, 0, prediction.shape[-1], mean, scale)
    finally:
        del model
        gc.collect()
    unchanged(state, ft, R, C)
    return output, recipe


def run_inference(original, *, input_record, input_proof, admitted, work_root, started):
    """No case, references, support, baseline scores, fitted parameters or acceptance flags accepted."""
    import numpy as np
    import soundfile as sf
    ft, (I, R, C, T, H, F, E) = helpers()
    budget(I, R, started)
    original, row = I.bind_input(R, original, input_record, input_proof)
    state = admitted
    root = Path(work_root)/'pair-raw-inference'
    root.mkdir(parents=True, exist_ok=False)
    proofs = [input_proof, *state['proofs']]
    unchanged(state, ft, R, C)
    with sf.SoundFile(row['path']) as reader:
        mean, std = H.mono_statistics(reader)
    scale = std+1e-8
    normalized = (original-np.float32(mean))/np.float32(scale)
    normalized, norm_row = T._save_float(root/'whole-source-normalized.wav', normalized)
    norm_row['decoded_pcm_sha256'] = R.pcm_sha(normalized)
    proofs.append(R.hold(norm_row))
    normal = {'mean': mean, 'std': std, 'epsilon': 1e-8, 'scale': scale,
              'normalized_input': norm_row, 'source': 'Unchanged canonical mono_statistics and FT affine inverse'}
    C.record(root/'PAIR-INPUT-FREEZE.json', {'schema': 'one-ft-two-components-input-v1',
        'original': row, 'normalization': normal, 'profile': PROFILE,
        'asset_admission': state['record'], 'gold_sent_to_inference': False})
    path = root/'PAIR-INPUT-FREEZE.json'
    proofs.append(R.hold({'path': str(path), 'sha256': R.sha(path)}))
    drums, recipe = drums_forward(original, normalized, mean, scale, state=state,
        started=started, ft=ft, I=I, R=R, C=C, H=H)
    del normalized
    gc.collect()
    drums, drum_row = T._save_float(root/'once-ft-drums.wav', drums)
    drum_row['decoded_pcm_sha256'] = R.pcm_sha(drums)
    drum_proof = R.hold(drum_row)
    drum_row['physical'] = list(drum_proof[1])
    proofs.append(drum_proof)
    variants, records = {}, {'broad-drums': drum_row}
    for name in ('old_six', 'new_five'):
        for proof in proofs:
            R.reprove(proof)
        value = component_forward(drums, row=drum_row, proof=drum_proof, state=state,
            variant=name, started=started, ft=ft, I=I, R=R, C=C)
        # Keep additive groups in FLOAT64 for the same historical metric arithmetic.
        # Exported group PCM is separately declared FLOAT32, never substituted into scoring.
        variants[name] = value
        for label, audio in {**{'head-'+n: a for n, a in value['heads'].items()},
                              **{'group-'+n: a for n, a in value['groups'].items()},
                              'drum-residual-diagnostic': value['residual']}.items():
            actual, saved = T._save_float(root/(name+'-'+label+'.wav'), audio)
            saved['decoded_pcm_sha256'] = R.pcm_sha(actual)
            proof = R.hold(saved)
            saved['physical'] = list(proof[1])
            records[name+'-'+label] = saved
            proofs.append(proof)
        budget(I, R, started)
    provenance = {'schema': 'one-ft-same-owned-drums-six-versus-five-v1', 'status': 'separated_raw',
        'profile': PROFILE, 'input': row, 'normalization': normal, 'ft_recipe': recipe,
        'once_saved_drums': drum_row, 'source': {'ft': state['source'], 'mdx': state['mdx_source']},
        'asset_admission': state['record'], 'output_records': records,
        'model_inference_calls': {'htdemucs_ft_drums': 1, 'old_six_mdx': 1, 'new_five_mdx': 1,
                                  'other_ft_targets': 0, 'bsr': 0, 'scnet': 0},
        'mdx_consumed_pcm_sha256': {n: v['consumed_pcm_sha256'] for n, v in variants.items()},
        'nonkick_members': {n: v['nonkick_members'] for n, v in variants.items()},
        'inference': {'device': 'cpu', 'dtype': 'float32', 'cpu_threads': 2,
                      'batch_size': 1, 'overlap': 4, 'new_config_batch_size': 2,
                      'resource_batch_override_declared': True, 'normalization_mdx': False},
        'five_group_or_bass_quality_claimed': False, 'quality_acceptance_claimed': False,
        'fitted_gain_delay_EQ': False, 'gold_sent_to_inference': False,
        'limitations': ['Research only; original-author weight terms unestablished.',
            'FT normalized whole original input once; identical saved FT-drums consumed by both components.',
            'Only selected FT-drums target; no bass/vocals/other forward or invented zero stems.',
            'New five-head combines ride/crash into cymbals; no dedicated clap head.',
            'Existing upstream nonfinite output sanitization remains disclosed.',
            'One COMPONENT_PAIR900 whole case; no original600 qualification inheritance.']}
    path = root/'PAIR-INFERENCE.json'
    C.record(path, provenance)
    proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    try:
        for item in [*proofs, proof]:
            R.reprove(item)
        unchanged(state, ft, R, C)
        budget(I, R, started)
    except BaseException:
        if path.exists() and R.physical(path) == proof[1]:
            path.unlink()
        raise
    return {'drums': drums, 'variants': variants, 'provenance': provenance,
            'provenance_path': path, 'output_records': records,
            'original_proofs': tuple([*proofs, proof])}


def component_screen(metrics, proxy, criteria):
    """The six applicable original checks; no fabricated empty/five-group metrics."""
    if set(metrics) != {'kick', 'nonkick_percussion'} or proxy.get('estimate_is_isolated_kick') is not False:
        raise ValueError('Two real component metrics and explicitly labelled current FT proxy required')
    checks = {}
    for name, row in metrics.items():
        if row['latency_or_gain_fitted'] is not False or row['reference_energy'] <= 0:
            raise ValueError('Both recorded positive unfitted component references required')
        for field in ('reference_energy', 'error_energy', 'target_absent_energy'):
            if not math.isfinite(row[field]) or row[field] < 0:
                raise ValueError('Component energies must be finite and nonnegative')
        snr = row['snr_db']
        if row['snr_status'] == 'finite' and (type(snr) not in (int, float) or not math.isfinite(snr)):
            raise ValueError('Finite metric status requires finite raw SNR')
        checks[name+'_snr'] = (row['snr_status'] == 'exact_zero_error' or
            row['snr_status'] == 'finite' and snr >= criteria['positive_group_raw_snr_db_min'])
        checks[name+'_outside_support'] = row['target_absent_energy'] <= (
            criteria['positive_group_absent_energy_fraction_of_reference_max']*row['reference_energy'])
    kick = metrics['kick']
    checks['kick_crossings'] = bool(kick['events']) and all(
        row['reference_attack_crossing_frame'] is not None
        and row['estimate_attack_crossing_frame'] is not None
        and row['attack_delay_frames'] == row['estimate_attack_crossing_frame']-row['reference_attack_crossing_frame']
        and abs(row['attack_delay_frames']) <= criteria['kick_attack_crossing_absolute_error_seconds_max']*kick['sample_rate_hz']
        for row in kick['events'])
    checks['kick_improvement'] = bool(proxy['snr_status'] == 'finite' and (
        kick['snr_status'] == 'exact_zero_error' or kick['snr_status'] == 'finite'
        and kick['snr_db'] >= proxy['snr_db']+criteria['kick_improvement_vs_current_broad_drums_db_min']))
    return {'checks': checks, 'component_engineering_screen_pass': all(checks.values()),
            'five_group_or_bass_quality_claimed': False, 'professional_quality_accepted': False}


def baseline_check(case, inferred, metrics, proxy, criteria_sha256):
    expected = pin()['baseline_actual'][case]
    p = inferred['provenance']
    got = {'broad-drums': inferred['output_records']['broad-drums']['decoded_pcm_sha256']}
    for name in (*('head-'+n for n in SIX), 'group-kick', 'group-nonkick_percussion'):
        got[name] = inferred['output_records']['old_six-'+name]['decoded_pcm_sha256']
    checks = {'original_pcm': p['input']['decoded_pcm_sha256'] == expected['original_pcm_sha256'],
        'normalization': {k: p['normalization'][k] for k in ('mean', 'std', 'epsilon', 'scale')} == expected['normalization'],
        'normalized_pcm': p['normalization']['normalized_input']['decoded_pcm_sha256'] == expected['normalized_pcm_sha256'],
        'drums_and_all_six_head_and_two_group_pcm': got == expected['output_pcm_sha256'],
        'old_six_metrics_exact': metrics == expected['metrics'],
        'current_ft_proxy_exact': proxy == expected['drums_as_kick_proxy'],
        'criteria_exact': criteria_sha256 == expected['criteria_sha256']}
    return {'actual_prior_run': expected['actual_run'], 'actual_prior_head': expected['head'],
            'original_prior_result_sha256': expected['original_result_sha256'],
            'checks': checks, 'baseline_reproduced': all(checks.values()),
            'historical_WAV_container_byte_equality_claimed': False,
            'prior_full_five_group_failure_retained': True}


def support_union(intervals, frames):
    """Preserve the full declared event support; no fitted onset or tail shortening."""
    ordered = []
    for interval in intervals:
        if (not isinstance(interval, (tuple, list)) or len(interval) != 2
                or any(type(v) is not int for v in interval)
                or not 0 <= interval[0] < interval[1] <= frames):
            raise ValueError('Complete native recorded support intervals required')
        ordered.append(tuple(interval))
    merged = []
    for lo, hi in sorted(ordered):
        if merged and lo <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], hi)
        else:
            merged.append([lo, hi])
    return merged


def nonkick_diagnostic_screen(metric, criteria):
    """Only the two original nonkick predicates; does not replace six component checks."""
    if metric['latency_or_gain_fitted'] is not False or metric['reference_energy'] <= 0:
        raise ValueError('Positive unfitted nonkick reference required')
    for field in ('reference_energy', 'error_energy', 'target_absent_energy'):
        if not math.isfinite(metric[field]) or metric[field] < 0:
            raise ValueError('Finite nonnegative nonkick diagnostic energies required')
    snr = metric['snr_db']
    if metric['snr_status'] == 'finite' and (type(snr) not in (int, float) or not math.isfinite(snr)):
        raise ValueError('Finite nonkick status requires finite raw SNR')
    checks = {
        'nonkick_percussion_snr': bool(metric['snr_status'] == 'exact_zero_error' or
            metric['snr_status'] == 'finite' and snr >= criteria['positive_group_raw_snr_db_min']),
        'nonkick_percussion_outside_support': bool(metric['target_absent_energy'] <=
            criteria['positive_group_absent_energy_fraction_of_reference_max']*metric['reference_energy'])}
    return {'checks': checks, 'nonkick_diagnostic_screen_pass': all(checks.values()),
            'original_six_checks_waived': False, 'clean_or_professional_quality_accepted': False}


def residual_complement_diagnostic(drums, variant, kick_reference, nonkick_reference,
                                   kick_support, nonkick_support, criteria, measure_named):
    """Post-model only: measure unfitted complement, actual residual cross terms and full drum error."""
    import numpy as np
    if (not isinstance(drums, np.ndarray) or drums.ndim != 2 or drums.shape[1] != 2 or len(drums) == 0):
        raise ValueError('Native nonempty stereo drum geometry required')
    arrays = [drums, variant['groups']['kick'], variant['groups']['nonkick_percussion'],
              variant['residual'], kick_reference, nonkick_reference]
    if any(not isinstance(a, np.ndarray) or a.shape != drums.shape
           or a.dtype not in (np.dtype('float32'), np.dtype('float64')) or not np.isfinite(a).all()
           for a in arrays):
        raise ValueError('Finite equal-geometry FLOAT32/FLOAT64 diagnostics required')
    frames = len(drums)
    ks = support_union(kick_support, frames)
    ns = support_union(nonkick_support, frames)
    full_support = support_union([*ks, *ns], frames)
    active = np.zeros(frames, dtype=bool)
    for lo, hi in ns:
        active[lo:hi] = True
    d, k, n, residual, kr, nr = [a.astype(np.float64) for a in arrays]
    complement = d-k
    total_reference = kr+nr
    headsum_error = n-nr
    complement_error = complement-nr
    def energy(a):
        return float(np.sum(a*a))
    def dot(a, b):
        return float(np.sum(a*b))
    # These are actual signed linear cross terms, not dB values or sums of energies alone.
    cross = dot(headsum_error, residual)
    outside_cross = dot(n[~active], residual[~active])
    predicted_error = energy(headsum_error)+energy(residual)+2*cross
    predicted_outside = energy(n[~active])+energy(residual[~active])+2*outside_cross
    metric = measure_named(nonkick_reference, complement, nonkick_support, rate=44100)
    headsum_metric = measure_named(nonkick_reference, variant['groups']['nonkick_percussion'],
                                   nonkick_support, rate=44100)
    total_metric = measure_named(total_reference, drums, full_support, rate=44100)
    # Algebraic residual accumulation may differ by FLOAT64 roundoff. Report measured deltas;
    # do not fit, force equality or infer that additive reconstruction proves source purity.
    return {'schema': 'post-inference-residual-preserving-nonkick-diagnostic-v1',
        'construction': 'FLOAT64(once_saved_FT_drums) - FLOAT64(isolated_component_kick)',
        'total_drums_reference': 'FLOAT64(source_kick_reference) + FLOAT64(source_nonkick_reference)',
        'headsum_nonkick': headsum_metric, 'complement_nonkick': metric,
        'fullband_drums_vs_total_drums_reference': total_metric,
        'assessment': nonkick_diagnostic_screen(metric, criteria),
        'energy_units': 'Sum of squared linear samples across all native stereo frames; cross terms signed same units',
        'energies': {'broad_drums': energy(d), 'isolated_kick': energy(k),
            'headsum_nonkick': energy(n), 'drum_residual': energy(residual),
            'complement_nonkick': energy(complement), 'kick_reference': energy(kr),
            'nonkick_reference': energy(nr), 'total_drums_reference': energy(total_reference),
            'headsum_reference_error': energy(headsum_error),
            'complement_reference_error': energy(complement_error),
            'residual_dot_nonkick_reference': dot(residual, nr),
            'headsum_reference_error_dot_residual': cross,
            'twice_headsum_reference_error_dot_residual': 2*cross,
            'complement_error_from_decomposition': predicted_error,
            'actual_minus_decomposed_error': energy(complement_error)-predicted_error},
        'off_support': {'frames': int(np.sum(~active)),
            'headsum_energy': energy(n[~active]), 'residual_energy': energy(residual[~active]),
            'complement_energy': energy(complement[~active]),
            'headsum_dot_residual': outside_cross, 'twice_headsum_dot_residual': 2*outside_cross,
            'complement_energy_from_decomposition': predicted_outside,
            'actual_minus_decomposed_energy': energy(complement[~active])-predicted_outside,
            'reference_energy_outside_declared_support': energy(nr[~active])},
        'algebra': {'complement_minus_headsum_plus_residual_max_abs':
                       float(np.max(np.abs(complement-(n+residual)))),
                    'kick_plus_complement_minus_broad_max_abs': float(np.max(np.abs((k+complement)-d))),
                    'roundoff_adjustment_or_metric_fit': False,
                    'reconstruction_implies_clean_quality': False},
        'native_geometry': {'sample_rate_hz': 44100, 'frames': frames, 'channels': 2,
                            'canonical_origin_frame': 0},
        'full_drums_support_union': full_support,
        'inference_or_extra_model_pass_performed_by_diagnostic': False,
        'gold_sent_to_raw_inference': False, 'original_component_gate_statuses_replaced': False,
        'limitations': ['Complement retains the broad drums estimate, including any bass/melodic bleed.',
            'A drum residual is not an isolated instrument or automatic missing-nonkick truth.',
            'Merged full-drum support crossings are descriptive, not new musical onset ground truth.',
            'No gain/delay fitting, EQ, rescaling, trimming, threshold or original six-check change.',
            'A nonkick diagnostic pass alone is not a full component, bass, five-group or professional pass.']}


def measure(work, case, acquisition_path, asset_work):
    if case not in CASES:
        raise ValueError('Only original V03/V04 are admitted')
    started = time.monotonic()
    ft, (I, R, C, T, H, F, E) = helpers()
    work = Path(work)
    work.mkdir(parents=True, exist_ok=False)
    acquisition_path = Path(acquisition_path)
    proof = R.hold({'path': str(acquisition_path), 'sha256': R.sha(acquisition_path)})
    acquisition = json.loads(acquisition_path.read_bytes())
    R.reprove(proof)
    proofs = [proof, *(R.hold({'path': row['path'], 'sha256': row['sha256']}) for row in acquisition['assets'])]
    data = F.build_fixture(work, case, acquisition_path=acquisition_path)
    proofs += data['frozen_file_proofs']
    proofs.append(R.hold({'path': str(data['freeze_path']), 'sha256': R.sha(data['freeze_path'])}))
    criteria_path = E.HERE/'CRITERIA.json'
    criteria = json.loads(criteria_path.read_bytes())
    criteria_proof = R.hold({'path': str(criteria_path), 'sha256': R.sha(criteria_path)})
    proofs.append(criteria_proof)
    state = admit(asset_work)
    C.record(work/'PAIR-TRIAL-INPUT.json', {'case': case, 'original_input': data['input_record'],
        'fixture_freeze_sha256': R.sha(data['freeze_path']), 'criteria': criteria,
        'criteria_sha256': criteria_proof[2], 'profile': PROFILE, 'quality_acceptance_claimed': False})
    path = work/'PAIR-TRIAL-INPUT.json'
    proofs.append(R.hold({'path': str(path), 'sha256': R.sha(path)}))
    inferred = run_inference(data['original'], input_record=data['input_record'],
        input_proof=data['input_proof'], admitted=state, work_root=work, started=started)
    # Only now may the driver consume the gold arrays/supports for unshifted, unscaled metrics.
    metrics, diagnostics, assessments = {}, {}, {}
    proxy = T.measure_named(data['group_references']['kick'], inferred['drums'],
                            data['group_support']['kick'], rate=44100)
    proxy['estimate_is_isolated_kick'] = False
    for name, value in inferred['variants'].items():
        metrics[name] = {n: T.measure_named(data['group_references'][n], value['groups'][n],
            data['group_support'][n], rate=44100) for n in ('kick', 'nonkick_percussion')}
        diagnostics[name] = {head: {'energy': F.energy(audio), 'versus_recorded_targets': {
            target: T.measure_named(data['group_references'][target], audio,
                data['group_support'][target], rate=44100) for target in ('kick', 'nonkick_percussion')}}
            for head, audio in value['heads'].items()}
        assessments[name] = component_screen(metrics[name], proxy, criteria)
    baseline = baseline_check(case, inferred, metrics['old_six'], proxy, criteria_proof[2])
    # Additional diagnostic only. All raw model functions, old/new metrics and six predicates above remain unchanged.
    complement_diagnostics = {name: residual_complement_diagnostic(inferred['drums'], value,
        data['group_references']['kick'], data['group_references']['nonkick_percussion'],
        data['group_support']['kick'], data['group_support']['nonkick_percussion'],
        criteria, T.measure_named) for name, value in inferred['variants'].items()}
    proofs += list(inferred['original_proofs'])
    path = work/'COMPONENT-PAIR-RESULT.json'
    result = {'schema': 'same-owned-ft-drums-two-component-measurement-v1', 'status': 'measured',
        'case': case, 'profile': PROFILE, 'model_inference_calls': inferred['provenance']['model_inference_calls'],
        'metrics': metrics, 'per_head_diagnostics': diagnostics, 'assessment': assessments,
        'current_ft_drums_as_kick_proxy': proxy, 'baseline_reproduction': baseline,
        'paired_comparison_admitted': baseline['baseline_reproduced'],
        'residual_complement_diagnostics': complement_diagnostics,
        'original_headsum_six_check_statuses_retained': True,
        'criteria': criteria, 'criteria_sha256': criteria_proof[2],
        'original_input': data['input_record'], 'fixture': data['freeze'],
        'inference': inferred['provenance'], 'inference_provenance_sha256': R.sha(inferred['provenance_path']),
        'output_records': inferred['output_records'], 'elapsed_seconds': time.monotonic()-started,
        'five_group_or_bass_quality_claimed': False, 'quality_acceptance_claimed': False,
        'fitted_gain_delay_EQ': False, 'baseline_failure_is_not_relabelled': True}
    C.record(path, result)
    result_proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    try:
        print(json.dumps({'case': case, 'status': result['status'],
            'paired_comparison_admitted': result['paired_comparison_admitted'],
            'component_screens': {n: v['component_engineering_screen_pass'] for n, v in assessments.items()}}))
        for proof in [*proofs, result_proof]:
            R.reprove(proof)
        unchanged(state, ft, R, C)
        budget(I, R, started)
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
        p.error('Exact case, source acquisition and asset work are required')
    else:
        measure(a.work_root, a.case, a.acquisition_path, a.asset_work)


if __name__ == '__main__':
    main()
