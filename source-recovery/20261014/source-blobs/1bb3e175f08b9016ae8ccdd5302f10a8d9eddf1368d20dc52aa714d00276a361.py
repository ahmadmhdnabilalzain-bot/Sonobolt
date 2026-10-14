"""Root-guarded actual fixed DBN construction/native mappings, no audio/model."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = Path('/workspaces/djai-engine')
COMPOSER_PIN = (22315, 'fe05c1c774f09aeaf1a734749eabdf29fcb931878fdf5d76af9e2a27ce159d6e')


def mappings():
    paths = {Path(sys.executable).resolve()}
    with Path('/proc/self/maps').open() as stream:
        raw = stream.read(4 * 1024**2 + 1)
    if len(raw) > 4 * 1024**2:
        raise ValueError('Native maps observation exceeds bounded scope.')
    for line in raw.splitlines():
        fields = line.split(None, 5)
        if len(fields) == 6 and fields[-1].startswith('/'):
            path = Path(fields[-1])
            if not path.is_file():
                raise ValueError('Mapped file disappeared or was deleted.')
            paths.add(path.resolve())
    return sorted(paths)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--inputs-bytes', type=int, required=True)
    parser.add_argument('--inputs-sha256', required=True)
    args = parser.parse_args()
    if Path(sys.prefix) != ROOT / '.venv' or not sys.dont_write_bytecode:
        raise ValueError('Original primary virtualenv/-B root entry required.')
    component = HERE / 'compose_runtime.py'
    with component.open('rb') as stream:
        raw = stream.read(COMPOSER_PIN[0] + 1)
    if (len(raw), hashlib.sha256(raw).hexdigest()) != COMPOSER_PIN:
        raise ValueError('Exact reviewed metadata proof component required.')
    namespace = {'__name__': '_dbn_metadata_proofs', '__file__': str(component)}
    exec(compile(raw, str(component), 'exec'), namespace)
    full, read, add = (namespace[n] for n in ('full_ref', 'metadata', 'add'))
    add(full(component)); add(full(Path(__file__).resolve()))
    reference = {'path': str(args.inputs), 'bytes': args.inputs_bytes, 'sha256': args.inputs_sha256}
    inputs = read(reference)
    if inputs.get('schema') != 'fixed-dbn-native-import-probe-inputs-v1':
        raise ValueError('Actual reviewed native import inputs required.')
    selected_ref = full(HERE / 'SOURCE-SELECTION.json')
    if (selected_ref['bytes'], selected_ref['sha256']) != namespace['SOURCE_SELECTION_PIN']:
        raise ValueError('Exact current source/test epoch required.')
    selection = read(selected_ref); namespace['membership'](selection)
    for name, pin in selection['files'].items():
        add({'path': str(ROOT / name), **pin})
    requirements_ref = full(namespace['ENTRY'] / 'ADMISSION-REQUIREMENTS.json')
    if (requirements_ref['bytes'], requirements_ref['sha256']) != namespace['REQUIREMENTS_PIN']:
        raise ValueError('Original forty names and versions changed.')
    requirements = read(requirements_ref)
    selected = set(requirements['original_forty_versions']) | {'Cython', 'wheel', 'pytest-runner', 'mido', 'madmom'}
    original_reference = {'path': str(ROOT / '.runtime/cloud-reports/intro-runtime-distribution-observation.json'),
                          'bytes': 12563501, 'sha256': 'fa6798bdf0de9e02de15cb15429487799391f242c265576fe758dea1afe33f39'}
    original = read(original_reference)
    for row in original['files']:
        add(row)
    if any(n.split('.')[0] in {'djai', 'torch', 'numpy', 'madmom', 'beat_this'} for n in sys.modules):
        raise ValueError('No inherited target imports allowed before original runtime proof.')
    distribution = namespace['packages'](selected)
    for name, version in requirements['original_forty_versions'].items():
        if distribution[name]['version'] != version:
            raise ValueError('Original installed dependency version changed.')
    expected_abi = read(inputs['compiled_import_receipt'])
    for key in ('compiled_hmm', 'madmom_initializer', 'official_dbn_source', 'installed_beat_this_postprocessor'):
        add(expected_abi[key])
    if (expected_abi['status'] != 'actual_import_and_fixed_constructors_completed'
            or expected_abi['version'] != '0.17.dev0+djai.dbncode1'):
        raise ValueError('Actual completed code-only ABI receipt required.')
    # Actual imports/constructors are the measured boundary of this ROOT-only
    # observer. No neural forward, checkpoint load, decoder activations or audio.
    sys.path.insert(0, str(ROOT / 'src'))
    names = ('djai', 'psutil', 'numpy', 'soundfile', 'torch', 'torchaudio', 'soxr', 'beat_this', 'madmom')
    modules = {name: importlib.import_module(name) for name in names}
    importlib.import_module('djai.engine')
    importlib.import_module('beat_this.inference')
    hmm = importlib.import_module('madmom.ml.hmm')
    downbeats = importlib.import_module('madmom.features.downbeats')
    postprocessor = importlib.import_module('beat_this.model.postprocessor')
    if (Path(modules['madmom'].__file__).resolve().parent / 'models').exists():
        raise ValueError('Excluded installed model namespace exists.')
    direct = downbeats.DBNDownBeatTrackingProcessor(beats_per_bar=[3, 4], fps=50,
                                                   min_bpm=55, max_bpm=215, transition_lambda=100)
    wrapped = postprocessor.Postprocessor(type='dbn', fps=50)
    if direct.map is not map or wrapped is None or any(n.startswith('madmom.models') for n in sys.modules):
        raise ValueError('Unchanged single-thread code-only DBN constructor required.')
    for module, key in ((hmm, 'compiled_hmm'), (modules['madmom'], 'madmom_initializer'),
                        (downbeats, 'official_dbn_source'), (postprocessor, 'installed_beat_this_postprocessor')):
        if full(Path(module.__file__).resolve()) != expected_abi[key]:
            raise ValueError('Actual compiled/source module differs from original ABI receipt.')
    origins = {n: str(Path(m.__file__).resolve()) for n, m in modules.items()}
    paths = mappings()
    rows = [full(p) for p in paths]
    for row in rows:
        add(row)
    if paths != mappings() or distribution != namespace['packages'](selected):
        raise ValueError('Actual import/runtime membership changed during observation.')
    namespace['membership'](selection)
    destination = Path(inputs['destination'])
    if (destination.parent != ROOT / '.runtime/cloud-reports'
            or destination.name != 'b03-fixed-dbn-native-import-observation.json'):
        raise ValueError('Fixed exclusive native observation destination required.')
    value = {'schema': 'actual-code-only-dbn-native-import-observation-v1',
             'status': 'actual_fixed_DBN_imports_complete', 'compiled_import_receipt': inputs['compiled_import_receipt'],
             'models_included': False, 'mapped_files': rows, 'import_roots': origins,
             'source_selection_reference': selected_ref, 'probe_source_reference': full(Path(__file__).resolve()),
             'inputs_reference': reference, 'scope': 'Actual code-only DBN/import mappings only; no audio, model inference, activation decoding or musical qualification.'}
    payload = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    if len(payload) > 16 * 1024**2:
        raise ValueError('Bounded native observation publication required.')
    parents = namespace['owners'](destination.parent); owner = None
    try:
        with destination.open('xb') as stream:
            s = os.fstat(stream.fileno()); owner = (s.st_dev, s.st_ino, s.st_mode)
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        saved = full(destination, {'path': str(destination), 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()})
        if paths != mappings() or distribution != namespace['packages'](selected):
            raise ValueError('Original import/runtime membership changed after publication.')
        namespace['membership'](selection)
        for path, (row, before) in tuple(namespace['SNAPSHOTS'].items()):
            full(path, row)
            if namespace['physical'](Path(path)) != before:
                raise ValueError('Original imported/source/runtime authority changed.')
        s = destination.lstat()
        if ((s.st_dev, s.st_ino, s.st_mode) != owner or namespace['owners'](destination.parent) != parents):
            raise ValueError('Original saved observation ownership changed.')
        namespace['tick']()
    except BaseException as error:
        try:
            s = destination.lstat()
            if (owner is not None and (s.st_dev, s.st_ino, s.st_mode) == owner and s.st_nlink == 1
                    and not destination.is_symlink() and destination.resolve() == destination
                    and namespace['owners'](destination.parent) == parents):
                destination.unlink()
        except FileNotFoundError:
            pass
        except BaseException as secondary:
            error.add_note('Secondary owned observation retraction failed: ' + repr(secondary))
        raise
    print(json.dumps({'terminal_dbn_import_mapping_complete': True, 'observation_reference': saved}))


if __name__ == '__main__':
    main()
