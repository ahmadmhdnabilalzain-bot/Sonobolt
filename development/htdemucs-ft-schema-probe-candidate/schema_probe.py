"""Restricted checkpoint schema metadata only. No model construction or forward."""
import argparse
from collections import OrderedDict
from fractions import Fraction
import gc
import hashlib
import importlib
import inspect
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROFILE = {'name': 'FT_SCHEMA_PROBE600', 'timeout_seconds': 600, 'process_tree_memory_mib': 3072,
           'floor_mib': 256, 'minimum_launch_mib': 1536, 'cpu_threads': 2}


def source():
    return json.loads((HERE/'SOURCE.json').read_bytes())


def frozen():
    pins = source()['frozen_FT_files']
    for name, row in pins.items():
        body = (ROOT/name).read_bytes()
        if len(body) != row['bytes'] or hashlib.sha256(body).hexdigest() != row['sha256']:
            raise ValueError('Original FT source binding differs')
    folder = ROOT/'development/htdemucs-ft-cascade-candidate'
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    module = importlib.import_module('ft_runner')
    if Path(module.__file__).resolve() != folder/'ft_runner.py':
        raise ValueError('Original FT helper actual import origin differs')
    return module


def type_name(value, is_tensor):
    """Fixed descriptions, never repr/str or user-object serialization."""
    if is_tensor(value):
        return 'torch.Tensor'
    known = {type(None): 'builtins.NoneType', bool: 'builtins.bool', int: 'builtins.int',
             float: 'builtins.float', str: 'builtins.str', bytes: 'builtins.bytes',
             list: 'builtins.list', tuple: 'builtins.tuple', dict: 'builtins.dict',
             OrderedDict: 'collections.OrderedDict', Fraction: 'fractions.Fraction', type: 'builtins.type'}
    return known.get(type(value), 'unrecognized_restricted_type')


def key_schema(mapping, is_tensor):
    if not isinstance(mapping, dict):
        return {'container_type': type_name(mapping, is_tensor), 'is_dictionary': False}
    return {'container_type': type_name(mapping, is_tensor), 'is_dictionary': True,
            'size': len(mapping), 'string_key_names': [k for k in mapping if type(k) is str],
            'non_string_key_types': [type_name(k, is_tensor) for k in mapping if type(k) is not str],
            'key_types': sorted({type_name(k, is_tensor) for k in mapping})}


def summarize_package(package, *, klass, is_tensor):
    """Inspect safe data shape without applying or weakening production admission."""
    report = {'package_type': type_name(package, is_tensor), 'package': key_schema(package, is_tensor),
              'model_constructed': False, 'model_forward_performed': False,
              'tensor_values_exported': False, 'schema_acceptance_claimed': False}
    if not isinstance(package, dict):
        return report
    report['top_level_fields'] = [{'key': k, 'value_type': type_name(v, is_tensor)}
                                  for k, v in package.items() if type(k) is str]
    report['klass'] = {'present': 'klass' in package,
        'is_exact_expected_official_HTDemucs': package.get('klass') is klass,
        'value_type': type_name(package.get('klass'), is_tensor),
        'module_if_exact_expected': klass.__module__ if package.get('klass') is klass else None,
        'qualname_if_exact_expected': klass.__qualname__ if package.get('klass') is klass else None}
    report['args'] = {'present': 'args' in package, 'type': type_name(package.get('args'), is_tensor)}
    if type(package.get('args')) in (tuple, list):
        report['args'].update(length=len(package['args']),
            item_types=[type_name(v, is_tensor) for v in package['args']])
    report['kwargs'] = {'present': 'kwargs' in package, **key_schema(package.get('kwargs'), is_tensor)}
    if isinstance(package.get('kwargs'), dict):
        report['kwargs']['value_types_by_string_key'] = {
            k: type_name(v, is_tensor) for k, v in package['kwargs'].items() if type(k) is str}
    report['training_args'] = {'present': 'training_args' in package,
                              'type': type_name(package.get('training_args'), is_tensor)}
    state = package.get('state')
    report['state'] = {'present': 'state' in package, **key_schema(state, is_tensor)}
    if isinstance(state, dict):
        report['state'].update(tensor_count=sum(bool(is_tensor(v)) for v in state.values()),
            all_values_tensor=bool(state) and all(is_tensor(v) for v in state.values()),
            non_tensor_value_types=sorted({type_name(v, is_tensor) for v in state.values() if not is_tensor(v)}),
            quantized_marker_present='__quantized' in state,
            quantized_marker_type=type_name(state.get('__quantized'), is_tensor) if '__quantized' in state else None,
            quantized_marker_is_literal_true=state.get('__quantized') is True)
        # State names/types only. No tensor values, dimensions, numeric contents,
        # arbitrary training configuration or string values are copied.
    return report


def load_safe_package(path, FT, klass):
    import numpy as np
    import torch
    globals_seen = set(torch.serialization.get_unsafe_globals_in_checkpoint(path))
    unknown = globals_seen-FT.UNSAFE_NAMES
    if unknown:
        raise ValueError('Unsupported FT checkpoint globals: '+', '.join(sorted(unknown)))
    allowed = [(klass, 'demucs.htdemucs.HTDemucs'), Fraction,
        (np._core.multiarray.scalar, 'numpy.core.multiarray.scalar'), np.dtype, np.dtypes.Float64DType]
    with torch.serialization.safe_globals(allowed):
        package = torch.load(path, map_location='cpu', weights_only=True, mmap=True)
    return package, sorted(globals_seen)


def check_budget(I, R, started):
    I.check_budget(R, started)
    if time.monotonic()-started > PROFILE['timeout_seconds']:
        raise TimeoutError('Original schema-probe600second total deadline exceeded')


def inspect_assets(work, asset_work):
    import torch
    started = time.monotonic()
    FT = frozen()
    I, R, C, T, H, F, E = FT.helpers()
    work = Path(work)
    work.mkdir(parents=True, exist_ok=False)
    state = FT.admit(asset_work)
    proofs = [*state['proofs']]
    for path in (Path(__file__), HERE/'SOURCE.json'):
        proofs.append(R.hold({'path': str(path), 'sha256': R.sha(path)}))
    root = Path(state['source']['root'])
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from demucs.htdemucs import HTDemucs
    if Path(inspect.getfile(HTDemucs)).resolve() != root/'demucs/htdemucs.py':
        raise ValueError('Official class import differs from original source')
    FT.environment_unchanged(state, R, C)
    rows = {}
    for target in FT.STEMS:
        check_budget(I, R, started)
        for proof in proofs:
            R.reprove(proof)
        FT.environment_unchanged(state, R, C)
        asset = state['record']['ft_assets'][target]
        package = None
        try:
            package, globals_seen = load_safe_package(asset['path'], FT, HTDemucs)
            rows[target] = {'asset': copy_asset(asset), 'unsafe_global_names': globals_seen,
                'restricted_loader': {'weights_only': True, 'mmap': True, 'unknown_globals_refused': True,
                    'exact_allowlist_names': sorted(FT.UNSAFE_NAMES)},
                'schema': summarize_package(package, klass=HTDemucs, is_tensor=lambda v: isinstance(v, torch.Tensor))}
        finally:
            del package
            gc.collect()
        for proof in proofs:
            R.reprove(proof)
        FT.environment_unchanged(state, R, C)
        check_budget(I, R, started)
        partial = work/('SCHEMA-'+target+'.json')
        C.record(partial, {'status': 'one_package_inspected', 'target': target, **rows[target],
                           'all_four_complete': False, 'schema_acceptance_claimed': False})
        proofs.append(R.hold({'path': str(partial), 'sha256': R.sha(partial)}))
    path = work/'SCHEMA-PROBE-RESULT.json'
    C.record(path, {'schema': 'restricted-four-official-FT-package-schema-probe-v1', 'status': 'inspected',
        'parent': source()['parent'], 'profile': PROFILE, 'elapsed_seconds': time.monotonic()-started,
        'original_asset_admission': state['record'], 'packages': rows,
        'model_inference_calls': {'htdemucs_ft': 0, 'drumsep': 0, 'bs_roformer': 0, 'scnet': 0, 'hdemucs_high': 0},
        'model_construction_calls': 0, 'tensor_values_exported': False,
        'schema_acceptance_claimed': False, 'quality_acceptance_claimed': False,
        'limits': ['Same restricted load only; original production validation not loosened or invoked.',
                   'Package schema evidence does not establish inference compatibility or quality.',
                   'No model/audio forward, no waveform/weights exported, no pickle fallback.']})
    result_proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    try:
        for proof in [*proofs, result_proof]:
            R.reprove(proof)
        FT.environment_unchanged(state, R, C)
        check_budget(I, R, started)
    except BaseException:
        if path.exists() and R.physical(path) == result_proof[1]:
            path.unlink()
        raise


def copy_asset(row):
    return {k: row[k] for k in ('path', 'bytes', 'sha256', 'physical', 'target',
                              'publisher_md5', 'publisher_sha256_prefix')}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=('assets', 'inspect'), required=True)
    p.add_argument('--work-root', type=Path, required=True)
    p.add_argument('--asset-work', type=Path)
    args = p.parse_args()
    if args.mode == 'assets':
        frozen().assets(args.work_root)
    elif args.asset_work is None:
        p.error('Inspection requires the original admitted asset root')
    else:
        inspect_assets(args.work_root, args.asset_work)


if __name__ == '__main__':
    main()
