"""Exact private anchor-CLI admission; old producer stamps remain historical.

The current invocation captures one original live metadata/ELF/library/alias epoch
after byte admission. Its proof never substitutes compiler-era physical stamps.
No compiler, media, native discovery command or numerical observer runs here.
"""
from copy import deepcopy
import os
from pathlib import Path
import stat

from . import authority as a

BUILD_PIN = (35370, 'c23b0b235a8482459ac895d156b498852f22be27b379dae1e6993113499f87db')
WAVE_PIN = (37833, '4a235bb24f6862c97443fe2039a76d548a12adbace7696685770a822149f19c2')
BINARY = '/workspaces/djai-engine/.runtime/rubberband-anchor-cli-build-6e433ce6c1914a7e925af4af4aedca28/rubberband-anchor-aligned'
BINARY_PIN = (61544, 'ce207915edf0a265cf85b2a4a76aafd2665eebd623c29acfefe429d01c56fe04')
LOADER_ENV = ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'LD_AUDIT', 'LD_DEBUG',
              'LD_PROFILE', 'LD_ORIGIN_PATH', 'LD_ASSUME_KERNEL',
              'LD_BIND_NOT', 'GLIBC_TUNABLES')


def _minimal(row):
    return {k: row[k] for k in ('path', 'bytes', 'sha256')}


def _loader_clean():
    if any(os.environ.get(k) for k in LOADER_ENV):
        raise ValueError('Experimental native loader injection environment is not admitted.')


def _alias_state(row):
    """Capture/reprove declared alias shape; ignore ONLY historical stamps."""
    path = Path(row['path'])
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('Native alias must retain an absolute original spelling.')
    s = path.lstat()
    kind = row['kind']
    if kind in ('directory', 'resolved_directory'):
        if not stat.S_ISDIR(s.st_mode):
            raise ValueError('Declared native directory differs.')
        fields = (s.st_dev, s.st_ino, s.st_mode)
        result = {'path': str(path), 'kind': kind, 'physical': fields}
    elif kind == 'symlink':
        if not stat.S_ISLNK(s.st_mode) or os.readlink(path) != row['target']:
            raise ValueError('Declared native loader alias differs.')
        fields = (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
                  s.st_mtime_ns, s.st_ctime_ns)
        result = {'path': str(path), 'kind': kind,
                  'target': row['target'], 'physical': fields}
    else:
        raise ValueError('Unknown native loader alias kind.')
    return result


def _capture_runtime(row):
    aliases = [_alias_state(x) for x in row['aliases']]
    path = Path(row['path'])
    if str(path.resolve(strict=True)) != row['resolved_path']:
        raise ValueError('Native runtime alias resolved to a different leaf.')
    leaf = a.prove({'path': row['resolved_path'], 'bytes': row['bytes'],
                    'sha256': row['sha256']})
    if a.encoded([_alias_state(x) for x in aliases]) != a.encoded(aliases):
        raise ValueError('Native alias changed during original leaf read.')
    return {'original_spelling': str(path), 'resolved_path': row['resolved_path'],
            'aliases': aliases, 'leaf': leaf}


def verify_native_authority(value):
    if (value.get('schema') != 'anchor-cli-current-invocation-authority-v1'
            or value.get('old_physical_continuity_claimed') is not False
            or value.get('production_activation') is not False
            or value.get('executable') != {'path': BINARY, 'bytes': BINARY_PIN[0],
                                         'sha256': BINARY_PIN[1]}):
        raise ValueError('Unknown native invocation authority.')
    sealed = {k: v for k, v in value.items() if k != 'authority_sha256'}
    import hashlib
    if hashlib.sha256(a.encoded(sealed)).hexdigest() != value.get('authority_sha256'):
        raise ValueError('Original native invocation semantic seal differs.')
    _loader_clean()
    a.verify(value['metadata_proofs'])
    a.prove(value['executable_proof'])
    for runtime in value['runtime']:
        if str(Path(runtime['original_spelling']).resolve(strict=True)) != runtime['resolved_path']:
            raise ValueError('Original native runtime resolution changed.')
        if a.encoded([_alias_state(x) for x in runtime['aliases']]) != a.encoded(runtime['aliases']):
            raise ValueError('Original native loader alias physical authority changed.')
        a.prove(runtime['leaf'])
    # Finish alias/leaf checks with the original broad metadata and executable.
    a.verify(value['metadata_proofs'])
    a.prove(value['executable_proof'])
    _loader_clean()


def admit_native(backend_reference):
    _loader_clean()
    descriptor, original = a.read(a.reference(a.HERE / 'NATIVE-BACKEND.json'))
    supplied = {k: v for k, v in backend_reference.items() if k != 'execution_budget_seconds'}
    if a.encoded(supplied) != a.encoded(descriptor):
        raise ValueError('Caller backend differs from the original private descriptor.')
    if (_minimal(descriptor) != {'path': BINARY, 'bytes': BINARY_PIN[0], 'sha256': BINARY_PIN[1]}
            or descriptor.get('version') != '3.1.2'
            or descriptor.get('capability') != 'rubberband_anchor_aligned_offline_timemap_experiment'
            or descriptor.get('production_activation') is not False):
        raise ValueError('Only the fixed separately declared anchor CLI is admitted.')
    metadata = [original]
    def read_fixed(row):
        value, proof = a.read(row)
        metadata.append(proof)
        return value
    b_ref = descriptor['build_qualification_reference']
    w_ref = descriptor['waveform_qualification_reference']
    if ((b_ref['bytes'], b_ref['sha256']) != BUILD_PIN
            or (w_ref['bytes'], w_ref['sha256']) != WAVE_PIN):
        raise ValueError('Independent native qualification pin differs.')
    build = read_fixed(b_ref)
    wave = read_fixed(w_ref)
    if (build.get('schema') != 'rubberband-anchor-cli-build-qualified-v1'
            or build.get('status') != 'qualified_actual_compiler_and_cli_metadata_only'
            or wave.get('schema') != 'rubberband-anchor-cli-waveform-controls-qualified-v1'
            or wave.get('status') != 'qualified_actual_six_standalone_synthetic_controls'
            or build['executable'] != _minimal(descriptor)
            or wave['executable'] != _minimal(descriptor)
            or wave['build_qualification']['bytes'] != BUILD_PIN[0]
            or wave['build_qualification']['sha256'] != BUILD_PIN[1]
            or wave['counts'] != {'passed': 6, 'failed': 0, 'errors': 0, 'skipped': 0,
                                  'native_invocations': 7, 'metadata_members': 29}
            or wave.get('activation') is not False
            or wave.get('public_waveform_remedy_qualified') is not False):
        raise ValueError('Native qualification association or scope differs.')
    source = descriptor['source_freeze_reference']
    if build['source_freeze'] != source:
        raise ValueError('Anchor CLI source qualification differs.')
    read_fixed(source)
    observed = read_fixed(build['original_cloud_records']['observation'])
    if (observed['source_freeze'] != source or observed['audio_processed'] is not False
            or observed['activation'] is not False
            or _minimal(observed['executable']) != _minimal(descriptor)):
        raise ValueError('Original compiler observation differs.')
    for qualification in (build, wave):
        records = qualification['original_cloud_records']
        guard = read_fixed(records['guard'])
        if (guard['status'] != 'complete' or guard['returncode'] != 0
                or guard['limits'] != {'deadline_seconds': 600, 'process_tree_mib': 3072,
                                       'available_floor_mib': 256, 'minimum_launch_mib': 1536}):
            raise ValueError('Original native qualification guard differs.')
        for key, row in records.items():
            metadata.append(a.prove(row))
            if key in ('stdout', 'stderr') and guard[key + '_sha256'] != row['sha256']:
                raise ValueError('Original native qualification stream association differs.')
    stages = {x['stage']: x for x in observed['stages']}
    for name, returncode, digest_key in (('version', 0, 'version_output_sha256'),
                                       ('help', 2, 'help_output_sha256')):
        stage = stages[name]
        if (stage['returncode'] != returncode or stage['command'] != [BINARY, '--' + name]
                or stage['stderr']['sha256'] != descriptor[digest_key]):
            raise ValueError('Original CLI metadata association differs.')
        for channel in ('stdout', 'stderr'):
            metadata.append(a.prove(_minimal(stage[channel])))
    declared = descriptor['dynamic_libraries']
    actual = [{k: x[k] for k in ('path', 'resolved_path', 'bytes', 'sha256', 'aliases')}
              for x in observed['dynamic_libraries']]
    # Compare only path/kind/target for historical alias rows. Old stamps stay
    # in observed, while _capture_runtime takes new original live authority.
    stripped = [{**{k: x[k] for k in ('path', 'resolved_path', 'bytes', 'sha256')},
                 'aliases': [{k: v for k, v in row.items() if k != 'physical'}
                             for row in x['aliases']]} for x in actual]
    if a.encoded(stripped) != a.encoded(declared) or len(declared) != 14:
        raise ValueError('Finite original native runtime closure differs.')
    runtime = [_capture_runtime(x) for x in declared]
    value = {'schema': 'anchor-cli-current-invocation-authority-v1',
             'executable': _minimal(descriptor), 'executable_proof': a.prove(_minimal(descriptor)),
             'metadata_proofs': deepcopy(metadata), 'runtime': runtime,
             'old_physical_continuity_claimed': False, 'production_activation': False,
             'scope': 'Fresh byte-admitted invocation epoch; historical compiler stamps retained only in original metadata.'}
    import hashlib
    value['authority_sha256'] = hashlib.sha256(a.encoded(value)).hexdigest()
    verify_native_authority(value)
    return value
