"""Root-only actual native receipt -> exclusive composition input derivation.

Standard-library proofs only. No target imports or numerical execution.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT = Path('/workspaces/djai-engine')
HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
COMPOSER_PIN = (22392, 'cbf5cfbb7d832d3d2dba2d79a02d53cfe4ae63dee4e4d1581890bcb3149f8154')
SOURCE_FREEZE_PIN = (55871, '8733d2d6bc5754d289b08a6aa94434a532e12e4eb880fba436b202b399af5c5d')
TEMPLATE_PIN = (3496, 'd15aea35d30134dd1844826132ace318b92023803f2e2c45e048dbf7cc94dd9c')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--actual-native-records', type=Path, required=True)
    parser.add_argument('--records-bytes', type=int, required=True)
    parser.add_argument('--records-sha256', required=True)
    args = parser.parse_args()
    if Path(sys.prefix) != ROOT / '.venv' or not sys.dont_write_bytecode:
        raise ValueError('Original root primary virtualenv/-B required.')
    if any(n.split('.')[0] in {'djai', 'torch', 'numpy', 'madmom', 'beat_this'} for n in sys.modules):
        raise ValueError('Metadata derivation cannot inherit target imports.')
    component = PARENT / 'compose_runtime.py'
    with component.open('rb') as stream:
        raw = stream.read(COMPOSER_PIN[0] + 1)
    if (len(raw), hashlib.sha256(raw).hexdigest()) != COMPOSER_PIN:
        raise ValueError('Exact reviewed stdlib composition proof component required.')
    ns = {'__name__': '_native_input_derivation_proofs', '__file__': str(component)}
    exec(compile(raw, str(component), 'exec'), ns)
    full, metadata, add = (ns[n] for n in ('full_ref', 'metadata', 'add'))
    own = full(Path(__file__).resolve()); add(own)
    freeze_ref = full(PARENT / 'SOURCE-FREEZE.json')
    if (freeze_ref['bytes'], freeze_ref['sha256']) != SOURCE_FREEZE_PIN:
        raise ValueError('Held native probe source epoch changed.')
    source = metadata(freeze_ref)
    for name, expected in source['files'].items():
        add({'path': str(PARENT / name), **expected})
    template_ref = full(PARENT / 'COMPOSITION-INPUTS-TEMPLATE.json')
    if (template_ref['bytes'], template_ref['sha256']) != TEMPLATE_PIN:
        raise ValueError('Original incomplete composition template changed.')
    template = metadata(template_ref)
    if template['status'] != 'TEMPLATE_NOT_EXECUTABLE_NO_NATIVE_OBSERVATION_YET':
        raise ValueError('Only the held explicit inactive template is accepted.')
    actual_ref = {'path': str(args.actual_native_records), 'bytes': args.records_bytes,
                  'sha256': args.records_sha256}
    records = metadata(actual_ref)
    required = {'native_import_guard_reference', 'native_import_stdout_reference',
                'native_import_stderr_reference', 'native_import_observation_reference'}
    if records.get('schema') != 'actual-fixed-dbn-native-receipt-selection-v1' or set(records) != required | {'schema'}:
        raise ValueError('Exactly four actual native receipt references required.')
    for key in required:
        row = records[key]
        if (not isinstance(row, dict) or set(row) != {'path', 'bytes', 'sha256'}
                or not isinstance(row['path'], str)
                or not Path(row['path']).is_relative_to(ROOT)
                or not isinstance(row['bytes'], int) or isinstance(row['bytes'], bool)
                or not 0 <= row['bytes'] <= 16*1024**2
                or not isinstance(row['sha256'], str) or len(row['sha256']) != 64
                or any(c not in '0123456789abcdef' for c in row['sha256'])):
            raise ValueError('Actual bounded three-key original reference required: ' + key)
        add(row)
    selection = metadata(full(PARENT / 'SOURCE-SELECTION.json'))
    ns['membership'](selection)
    for name, pin in selection['files'].items():
        add({'path': str(ROOT / name), **pin})
    source_hashes = {str(ROOT / name): pin['sha256'] for name, pin in selection['files'].items()
                     if name.startswith('src/djai/')}
    expected_command = source['native_probe_command'][4:]
    expected_destination = str(ROOT / '.runtime/cloud-reports/b03-fixed-dbn-native-import-observation.json')
    observation_ref = records['native_import_observation_reference']
    if observation_ref['path'] != expected_destination:
        raise ValueError('Native observation must be the original fixed probe destination.')
    footer = ns['guard'](records['native_import_guard_reference'], records['native_import_stdout_reference'],
                         records['native_import_stderr_reference'], expected_command, source_hashes)
    if footer != {'terminal_dbn_import_mapping_complete': True, 'observation_reference': observation_ref}:
        raise ValueError('Actual native guard stdout is not associated with its observation.')
    observation = metadata(observation_ref)
    if (observation.get('schema') != 'actual-code-only-dbn-native-import-observation-v1'
            or observation.get('status') != 'actual_fixed_DBN_imports_complete'
            or observation.get('models_included') is not False
            or observation.get('compiled_import_receipt') != template['compiled_import_receipt']
            or observation.get('probe_source_reference') != full(PARENT / 'probe_native_imports.py')
            or observation.get('source_selection_reference') != full(PARENT / 'SOURCE-SELECTION.json')
            or observation.get('inputs_reference') != full(PARENT / 'NATIVE-PROBE-INPUTS.json')):
        raise ValueError('Actual observation source, inputs, ABI or state differs.')
    if len(observation['mapped_files']) != len({r['path'] for r in observation['mapped_files']}):
        raise ValueError('Unique original native mappings required.')
    for row in observation['mapped_files']:
        add(row)
    value = dict(template)
    value.update(records)
    del value['schema']
    value['schema'] = template['schema']
    value['status'] = 'actual_native_import_receipts_bound_metadata_composition_pending'
    value['native_import_command'] = expected_command
    bootstrap = [full(PARENT / name) for name in sorted(source['files'])]
    bootstrap.extend([freeze_ref, own, actual_ref, full(HERE / 'SOURCE-FREEZE.json')])
    for row in bootstrap:
        add(row)
    value['bootstrap_and_native_references'] = bootstrap
    # Fixed build/template fields remain identical; only actual native references,
    # their original command, explicit status and retained bootstrap rows are filled.
    for key in template:
        if key not in required | {'status', 'native_import_command', 'bootstrap_and_native_references'} and value[key] != template[key]:
            raise ValueError('Original build/reference/corpus template field changed.')
    destination = ROOT / '.runtime/cloud-reports/b03-fixed-dbn-composition-inputs1.json'
    parents = ns['owners'](destination.parent); owner = None
    payload = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    if len(payload) > 16*1024**2:
        raise ValueError('Composition input exceeds original metadata cap.')
    try:
        with destination.open('xb') as stream:
            s = os.fstat(stream.fileno()); owner = (s.st_dev, s.st_ino, s.st_mode)
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        saved = full(destination, {'path': str(destination), 'bytes': len(payload),
                                   'sha256': hashlib.sha256(payload).hexdigest()})
        ns['membership'](selection)
        for path, (row, physical) in tuple(ns['SNAPSHOTS'].items()):
            full(path, row)
            if ns['physical'](Path(path)) != physical:
                raise ValueError('Original proof changed after input publication.')
        s = destination.lstat()
        if (s.st_dev, s.st_ino, s.st_mode) != owner or ns['owners'](destination.parent) != parents:
            raise ValueError('Original input publication descriptor/ancestors changed.')
        ns['tick']()
    except BaseException as error:
        try:
            s = destination.lstat()
            if (owner is not None and (s.st_dev, s.st_ino, s.st_mode) == owner and s.st_nlink == 1
                    and stat.S_ISREG(s.st_mode) and ns['owners'](destination.parent) == parents):
                destination.unlink()
        except FileNotFoundError:
            pass
        except BaseException as secondary:
            error.add_note('Secondary own-input retraction failed: ' + repr(secondary))
        raise
    print(json.dumps({'status': 'actual_native_receipts_bound_not_runtime_composed',
                      'composition_inputs_reference': saved, 'target_imports_executed': False}))


if __name__ == '__main__':
    main()
