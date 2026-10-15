"""Opt-in raw BSR4 -> five-head MDX provider; no gold, scores or delivery gain."""
import argparse
import copy
import gc
import hashlib
import importlib
import importlib.util
import inspect
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FIVE = ('kick', 'snare', 'toms', 'hh', 'cymbals')
BROAD = ('drums', 'bass', 'other', 'vocals')
ADMISSION = 'FIVE-ASSET-ADMISSION.json'
SCHEMA = 'owned-bsr-four-five-head-assets-v1'
PROFILE = {'name': 'FIVE_HEAD900', 'timeout_seconds': 900,
           'process_tree_memory_mib': 3072, 'floor_mib': 256,
           'minimum_launch_mib': 1536, 'cpu_threads': 2}


def source_pin():
    return json.loads((HERE/'SOURCE.json').read_bytes())


def helpers():
    """Only exact existing broad/ownership helpers; no paired experiment import."""
    pin = source_pin()
    for name, row in pin['helper_files'].items():
        body = (REPO/name).read_bytes()
        if len(body) != row['bytes'] or hashlib.sha256(body).hexdigest() != row['sha256']:
            raise ValueError('Published reusable/source helper pin differs')
    path = REPO/'development/bsr-reusable-candidate'
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
    E = importlib.import_module('reusable_inference')
    if Path(E.__file__).resolve() != path/'reusable_inference.py':
        raise ValueError('Actually imported reusable helper origin differs')
    R = E.frozen()
    C, T = R.helpers()
    return E, R, C, T


def unchanged(R, C, state):
    if R.inventory() != state['bsr_source'] or C.upstream_inventory() != state['mdx_source']:
        raise ValueError('Pinned BSR or MDX source changed')
    for proof in state['proofs']:
        R.reprove(proof)


def assets(work_root):
    """Exactly two BSR and two five-head assets; no FT or old-six setup."""
    E, R, C, _ = helpers()
    work = Path(work_root).resolve()
    work.mkdir(parents=True, exist_ok=True)
    if (work/ADMISSION).exists():
        raise FileExistsError('Original five-head admission already exists')
    pin = source_pin()
    started = time.monotonic()
    before, mdx_before = R.inventory(), C.upstream_inventory()
    code_proofs = [R.hold({'path': str(path), 'sha256': R.sha(path)})
                   for path in [Path(__file__), HERE/'SOURCE.json',
                                *(REPO/name for name in pin['helper_files'])]]
    broad, five = {}, {}
    for role, item in pin['bsr_assets'].items():
        if time.monotonic()-started >= 600:
            raise TimeoutError('One original asset-setup deadline exhausted')
        broad[role] = R.download(item, work/'bsr-assets'/item['filename'])
        code_proofs.append((Path(broad[role]['path']), broad[role]['physical'], broad[role]['sha256']))
    for role, item in pin['five_assets'].items():
        if time.monotonic()-started >= 600:
            raise TimeoutError('One original asset-setup deadline exhausted')
        path = work/'five-assets'/item['filename']
        C.acquire(item['url'], path, item['bytes'], item['sha256'])
        five[role] = {'path': str(path), 'bytes': path.stat().st_size,
                      'sha256': R.sha(path), 'physical': R.physical(path),
                      'url': item['url']}
        code_proofs.append((path, five[role]['physical'], five[role]['sha256']))
    if R.inventory() != before or C.upstream_inventory() != mdx_before:
        raise ValueError('Separator source changed during four-asset acquisition')
    for proof in code_proofs:
        R.reprove(proof)
    if time.monotonic()-started >= 600:
        raise TimeoutError('One original asset-setup deadline exhausted')
    record = {'schema': SCHEMA, 'source_pin_sha256': R.sha(HERE/'SOURCE.json'),
              'provider_sha256': R.sha(Path(__file__)), 'source': before,
              'mdx_source': mdx_before, 'assets': broad, 'five_assets': five,
              'inference_performed': False, 'commercial_weight_rights_established': False}
    C.record(work/ADMISSION, record)
    proof = R.hold({'path': str(work/ADMISSION), 'sha256': R.sha(work/ADMISSION)})
    try:
        for item in [*code_proofs, proof]:
            R.reprove(item)
        if R.inventory() != before or C.upstream_inventory() != mdx_before:
            raise ValueError('Separator source changed before admission publication')
        if time.monotonic()-started >= 600:
            raise TimeoutError('One original asset-setup deadline exhausted')
    except BaseException:
        if R.physical(work/ADMISSION) == proof[1]:
            (work/ADMISSION).unlink()
        raise
    return {'record': record, 'proof': proof}


def load_admission(work_root):
    _, R, _, _ = helpers()
    path = Path(work_root).resolve()/ADMISSION
    body = path.read_bytes()
    proof = R.hold({'path': str(path), 'sha256': hashlib.sha256(body).hexdigest()})
    record = json.loads(body)
    R.reprove(proof)
    return {'record': record, 'proof': proof}


def admit_assets(R, C, admitted):
    """Never synthesize an old-six or FT admission to reuse the broad forward."""
    import yaml
    pin = source_pin()
    proof = admitted['proof']
    R.reprove(proof)
    record = copy.deepcopy(admitted['record'])
    if (json.loads(Path(proof[0]).read_bytes()) != record
            or record.get('schema') != SCHEMA
            or record.get('source_pin_sha256') != R.sha(HERE/'SOURCE.json')
            or record.get('provider_sha256') != R.sha(Path(__file__))
            or record.get('source') != R.inventory()
            or record.get('mdx_source') != C.upstream_inventory()
            or record.get('inference_performed') is not False
            or record.get('commercial_weight_rights_established') is not False
            or set(record) != {'schema', 'source_pin_sha256', 'provider_sha256', 'source',
                               'mdx_source', 'assets', 'five_assets', 'inference_performed',
                               'commercial_weight_rights_established'}):
        raise ValueError('Original four-asset admission/source association differs')
    proofs = [proof]
    for field, expected_field in [('assets', 'bsr_assets'), ('five_assets', 'five_assets')]:
        if set(record[field]) != {'checkpoint', 'config'} or set(pin[expected_field]) != {'checkpoint', 'config'}:
            raise ValueError('Exactly two broad and two five-head assets required')
        for role, row in record[field].items():
            expected = pin[expected_field][role]
            path = Path(row['path'])
            if (path.resolve(strict=True) != path or path.name != expected['filename']
                    or row['bytes'] != expected['bytes'] or row['sha256'] != expected['sha256']
                    or row['url'] != expected['url'] or path.stat().st_size != row['bytes']):
                raise ValueError('Actual paired asset role/path/bytes/hash differs')
            owner = (path, row['physical'], row['sha256'])
            R.reprove(owner)
            proofs.append(owner)
    class TupleSafeLoader(yaml.SafeLoader):
        pass
    TupleSafeLoader.add_constructor('tag:yaml.org,2002:python/tuple',
        lambda loader, node: tuple(loader.construct_sequence(node, deep=True)))
    original_doc = yaml.load(Path(record['assets']['config']['path']).read_bytes(), Loader=TupleSafeLoader)
    document = R.cpu_document(original_doc)
    five_config(yaml.safe_load(Path(record['five_assets']['config']['path']).read_bytes()))
    for path in [Path(__file__), HERE/'SOURCE.json', *(REPO/n for n in pin['helper_files'])]:
        proofs.append(R.hold({'path': str(path), 'sha256': R.sha(path)}))
    state = {'record': record, 'document': document, 'original_document': original_doc,
             'bsr_source': record['source'], 'mdx_source': record['mdx_source'], 'proofs': proofs}
    unchanged(R, C, state)
    return state


def five_config(document):
    """Narrow config validator adapted from0435 pair.five_config; five heads only."""
    expected = source_pin()['five_config']
    if (not isinstance(document, dict) or document.get('audio') != expected['audio']
            or document.get('model') != expected['model']
            or document.get('inference') != expected['inference']
            or document.get('training', {}).get('instruments') != list(FIVE)
            or document['training'].get('target_instrument') is not None):
        raise ValueError('Exact pinned five-head architecture/order/recipe required')
    return copy.deepcopy(document)


def tensor_state(package, is_tensor):
    """Exact pair tensor-only predicate; never a full-pickle loading fallback."""
    if isinstance(package, dict) and 'state_dict' in package:
        package = package['state_dict']
    elif isinstance(package, dict) and 'model_state_dict' in package:
        package = package['model_state_dict']
    if (not isinstance(package, dict) or not package
            or not all(type(k) is str and is_tensor(v) for k, v in package.items())):
        raise ValueError('Only safe tensor-only state dictionaries are supported; no pickle fallback')
    return package


def infer_five(drums, *, session, R):
    """One full-band forward; no six-head name or mode is accepted."""
    import numpy as np
    if (getattr(session, 'status', None) != 'ready'
            or getattr(session, 'model_name', None) != 'drumsep-5stem'
            or not isinstance(drums, np.ndarray) or drums.dtype != np.dtype('float32')
            or drums.ndim != 2 or drums.shape[1] != 2 or not len(drums) or not np.isfinite(drums).all()):
        raise ValueError('Ready five-head session and finite native FLOAT32 drums required')
    consumed = drums.copy()
    digest = R.pcm_sha(consumed)
    heads = session.infer(consumed, sample_rate=44100, batch_size=1, overlap=4, progress=False)
    if R.pcm_sha(consumed) != digest:
        raise ValueError('Five-head session mutated its owned input copy')
    if not isinstance(heads, dict) or set(heads) != set(FIVE):
        raise ValueError('Exact named five component outputs required')
    result = {}
    for name in FIVE:
        value = heads[name]
        if (not isinstance(value, np.ndarray) or value.dtype != np.dtype('float32')
                or value.shape != drums.shape or not np.isfinite(value).all()):
            raise ValueError('Five-head output geometry/finite/FLOAT32 contract differs')
        result[name] = value.copy()
    return result


def five_forward(E, R, C, state, drums, row, proof, started):
    """Safe strict loading, one forward, release before raw publication."""
    import torch
    import yaml
    E.check_budget(R, started)
    unchanged(R, C, state)
    R.reprove(proof)
    if (row['sha256'] != proof[2] or Path(row['path']) != Path(proof[0])
            or R.pcm_sha(drums) != row['decoded_pcm_sha256']):
        raise ValueError('Five-head input differs from the once-saved BSR drums')
    from mdxnet_infer import MDX23CInference, MDXNetSession
    from mdxnet_infer.config import MDX23CConfig
    spec = importlib.util.find_spec('mdxnet_infer')
    root = Path(spec.origin).resolve(strict=True).parent
    for obj in (MDX23CInference, MDXNetSession, MDX23CConfig):
        if not Path(inspect.getfile(obj)).resolve(strict=True).is_relative_to(root):
            raise ValueError('Actually imported five-head class origin differs from inventoried package')
    records = state['record']['five_assets']
    config = MDX23CConfig.from_mapping(five_config(yaml.safe_load(Path(records['config']['path']).read_bytes())))
    engine = MDX23CInference(config=config, device='cpu', model_name='drumsep-5stem')
    session = None
    try:
        torch.set_num_threads(2)
        package = torch.load(records['checkpoint']['path'], map_location='cpu', weights_only=True, mmap=True)
        values = tensor_state(package, lambda value: isinstance(value, torch.Tensor))
        engine.model.load_state_dict(values, strict=True)
        del values, package
        gc.collect()
        engine.model.float().cpu().eval()
        if tuple(engine.stem_names) != FIVE:
            raise ValueError('Actual loaded five-head output order differs')
        session = MDXNetSession(model=engine, model_name='drumsep-5stem', device='cpu', progress=False)
        session.load()
        E.check_budget(R, started)
        unchanged(R, C, state)
        result = infer_five(drums, session=session, R=R)
    finally:
        if session is not None:
            session.close()
        del session, engine
        gc.collect()
    R.reprove(proof)
    unchanged(R, C, state)
    E.check_budget(R, started)
    return result


def assemble(original, broad, heads, *, R):
    """Five groups and explicit residuals; no residual is assigned an instrument."""
    import numpy as np
    if (not isinstance(original, np.ndarray) or original.ndim != 2
            or original.shape[1] != 2 or not len(original)
            or set(broad) != set(BROAD) or set(heads) != set(FIVE)):
        raise ValueError('Exactly four broad and five component heads required')
    for value in [original, *broad.values(), *heads.values()]:
        if (not isinstance(value, np.ndarray) or value.dtype != np.dtype('float32')
                or value.shape != original.shape or not np.isfinite(value).all()):
            raise ValueError('All saved raw input/stems/heads need unchanged finite native geometry')
    nonkick = np.zeros(original.shape, np.float64)
    for name in FIVE[1:]:
        nonkick += heads[name].astype(np.float64)
    broad_sum = np.zeros(original.shape, np.float64)
    for name in BROAD:
        broad_sum += broad[name].astype(np.float64)
    groups = {'vocals': broad['vocals'].copy(), 'melodic': broad['other'].copy(),
              'bass': broad['bass'].copy(), 'kick': heads['kick'].copy(), 'nonkick_percussion': nonkick}
    residuals = {'drum_separation': broad['drums'].astype(np.float64)-(heads['kick'].astype(np.float64)+nonkick),
                 'broad_separation': original.astype(np.float64)-broad_sum}
    return {'groups': groups, 'drum_heads': {k: heads[k].copy() for k in FIVE}, 'residuals': residuals,
            'metadata': {'schema': 'five-head-full-native-group-assembly-v1',
                         'sample_rate_hz': 44100, 'channels': 2, 'frames': len(original), 'canonical_origin_frame': 0,
                         'input_drum_pcm_sha256': R.pcm_sha(broad['drums']), 'canonical_pcm_sha256': R.pcm_sha(original),
                         'nonkick_members': list(FIVE[1:]), 'arithmetic_dtype': 'float64 additive groups/residuals',
                         'BSR_vocals_bass_other_unmodified': True, 'residuals_added_to_named_groups': False,
                         'dedicated_clap_head': False, 'quality_verified': False}}


def run_inference(original, *, input_record, input_proof, admitted, work_root, started):
    """Raw reusable API: no gold, transcript, metric, quality flag or recipe selector."""
    import numpy as np
    E, R, C, T = helpers()
    E.check_budget(R, started)
    original, row = E.bind_input(R, original, input_record, input_proof)
    state = admit_assets(R, C, admitted)
    root = Path(work_root).resolve()/'five-raw-inference'
    root.mkdir(parents=True, exist_ok=False)
    proofs = [input_proof, *state['proofs']]
    for proof in proofs:
        R.reprove(proof)
    unchanged(R, C, state)
    E.check_budget(R, started)
    broad = E.broad_forward(R, original, state)
    if (R.pcm_sha(original) != row['decoded_pcm_sha256'] or not isinstance(broad, dict)
            or set(broad) != set(BROAD)):
        raise ValueError('Exact four broad outputs required')
    records, broad_proofs = {}, {}
    for name in BROAD:
        if (not isinstance(broad[name], np.ndarray) or broad[name].dtype != np.dtype('float32')
                or broad[name].shape != original.shape or not np.isfinite(broad[name]).all()):
            raise ValueError('Raw BSR prediction must preserve finite native FLOAT32 geometry')
        actual, record = T._save_float(root/('broad-'+name+'.wav'), broad[name])
        if R.pcm_sha(actual) != R.pcm_sha(broad[name]):
            raise ValueError('Saved BSR FLOAT32 output differs from its raw prediction')
        record['decoded_pcm_sha256'] = R.pcm_sha(actual)
        proof = R.hold(record)
        record['physical'] = list(proof[1])
        broad[name] = actual
        records['broad-'+name] = record
        broad_proofs[name] = proof
        proofs.append(proof)
    unchanged(R, C, state)
    for proof in proofs:
        R.reprove(proof)
    E.check_budget(R, started)
    heads = five_forward(E, R, C, state, broad['drums'], records['broad-drums'], broad_proofs['drums'], started)
    if R.pcm_sha(original) != row['decoded_pcm_sha256']:
        raise ValueError('Owned original input mutated during raw separation')
    kit = assemble(original, broad, heads, R=R)
    reconstructed = np.zeros(original.shape, np.float64)
    for value in [*kit['groups'].values(), *kit['residuals'].values()]:
        reconstructed += value.astype(np.float64)
    reconstruction_error = float(np.max(np.abs(reconstructed-original.astype(np.float64))))
    if not np.isfinite(reconstructed).all() or reconstruction_error > 1e-6:
        raise ValueError('Named groups plus explicit residuals do not reconstruct original')
    for name, value in {**{'head-'+k: v for k, v in kit['drum_heads'].items()},
                        **{'group-'+k: v for k, v in kit['groups'].items()},
                        **{'residual-'+k: v for k, v in kit['residuals'].items()}}.items():
        actual, record = T._save_float(root/(name+'.wav'), value)
        if R.pcm_sha(actual) != R.pcm_sha(value.astype(np.float32)):
            raise ValueError('Saved raw group/residual differs from its declared FLOAT32 rounding')
        record['decoded_pcm_sha256'] = R.pcm_sha(actual)
        proof = R.hold(record)
        record['physical'] = list(proof[1])
        records[name] = record
        proofs.append(proof)
    unchanged(R, C, state)
    for proof in proofs:
        R.reprove(proof)
    E.check_budget(R, started)
    provenance = {'schema': 'owned-variable-frame-bsr-five-head-raw-provider-v1', 'status': 'separated_raw',
                  'profile': copy.deepcopy(PROFILE), 'input': row, 'admission': state['record'],
                  'source': {'bs_roformer': state['bsr_source'], 'five_head_mdx': state['mdx_source']},
                  'geometry': {'sample_rate_hz': 44100, 'channels': 2, 'frames': len(original), 'canonical_origin_frame': 0},
                  'encoded_native_clock_mapping': 'NOT_ESTABLISHED by this canonical PCM function',
                  'model_inference_calls': {'bs_roformer': 1, 'new_five_mdx': 1, 'old_six_mdx': 0,
                                            'htdemucs_ft': 0, 'hdemucs': 0},
                  'original_recipe': state['original_document'], 'cpu_recipe': state['document'],
                  'five_recipe': source_pin()['five_config'],
                  'five_resource_override': {'paired_batch_size': 2, 'actual_batch_size': 1, 'overlap': 4,
                                             'device': 'cpu', 'dtype': 'float32'},
                  'mdx_input': {'origin': 'bs_roformer', 'original_saved_drums': records['broad-drums'],
                                'consumed_pcm_sha256': kit['metadata']['input_drum_pcm_sha256']},
                  'adapter': kit['metadata'], 'output_records': records,
                  'groups_plus_explicit_residuals_max_error': reconstruction_error,
                  'retained_original_proofs': [E.proof_row(p) for p in proofs],
                  'elapsed_seconds': time.monotonic()-started,
                  'normalization_EQ_fitted_gain_delay_permutation': False,
                  'quality_acceptance_claimed': False, 'commercial_weight_rights_established': False,
                  'limits': ['Full native geometry and additive residuals do not establish clean isolation.',
                             'Other is broad accompaniment; no dedicated clap head exists.',
                             'Original BSR sanitization remains; no unsanitized-output claim.',
                             'V03 new-five component failure and all original variety results remain.',
                             'One original900-second outer guard must wrap the whole caller operation.']}
    path = root/'INFERENCE.json'
    C.record(path, provenance)
    result_proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    try:
        for proof in [*proofs, result_proof]:
            R.reprove(proof)
        unchanged(R, C, state)
        E.check_budget(R, started)
    except BaseException:
        if R.physical(path) == result_proof[1]:
            path.unlink()
        raise
    return {'broad': broad, 'kit': kit, 'provenance': provenance, 'provenance_path': path,
            'output_records': records, 'original_proofs': tuple([*proofs, result_proof])}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['assets'], required=True)
    parser.add_argument('--work-root', type=Path, required=True)
    args = parser.parse_args()
    assets(args.work_root)


if __name__ == '__main__':
    main()
