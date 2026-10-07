"""Fixed, evaluation-only installed base/turbo selection; no production default.

The caller retains the existing enclosing guard and deadline during preparation,
discovery and execution. This module never installs, downloads, loads a model,
constructs a resource budget, supplies text/language hints or changes filters.
"""
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import stat

from djai.automatic_analysis import LocalAdapters

PROFILE = 'arabic-base-turbo-heldout-v1'
SCHEMA = 'arabic-backend-profile-v1'
CONFIGURATION = {
    'language': None, 'task': 'transcribe', 'word_timestamps': True,
    'temperature': 0, 'beam_size': 3, 'vocal_gate': .2,
}
MODEL_SPECS = {
    'base': {
        'module': 'djai.lyric_model', 'registry': 'installed_lyric_model',
        'repository': None, 'revision': None,
        'assets': {'base.pt': {
            'bytes': 145262807,
            'sha256': 'ed3a0b6b1c0edf879ad9b11b1af5a0e6ab5db9205f891f668f8b0e6c6326e34e'}},
    },
    'turbo-int8': {
        'module': 'djai.turbo_int8_model', 'registry': 'installed_turbo_int8_model',
        'repository': 'Kernicterus/whisper-large-v3-turbo-ct2-int8',
        'revision': '13adbbd86e0ad62c910282db9cfbc49c1378239d',
        'assets': {
            'README.md': {'bytes': 3462, 'sha256': '5d743a4fcd7549d8aa46896d4ed928004d99b4b9767a72628b72aac9f2c86ced'},
            'config.json': {'bytes': 2263, 'sha256': 'b0253ea6c0d3bea6b1e19e91a02acfd3b53f4467362efcb5a3e6b16c9b3a9b7e'},
            'preprocessor_config.json': {'bytes': 340, 'sha256': '7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711'},
            'tokenizer.json': {'bytes': 2710337, 'sha256': '297b13372ac43916285644fb9687add3cc62ee2a1adb60da3dc25cc94c1871fd'},
            'vocabulary.json': {'bytes': 1068114, 'sha256': 'c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1'},
            'model.bin': {'bytes': 814054531, 'sha256': '7482f978f9493b93b3d0bf68a148a1a62ca02547e8ee981358ff8ef2de8a9418'},
        },
    },
}


def _canonical(value):
    try:
        raw = json.dumps(value, sort_keys=True, ensure_ascii=False,
                         separators=(',', ':'), allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, UnicodeError) as error:
        raise ValueError('Comparison authority must be finite Unicode JSON.') from error
    if len(raw) > 2*1024**2:
        raise ValueError('Comparison authority exceeds its 2 MiB JSON budget.')
    return raw


def _physical(path):
    path = Path(os.path.abspath(path))
    if path.resolve() != path:
        raise ValueError('Comparison authority must use an unaliased physical path.')
    for item in (path, *path.parents):
        details = item.lstat()
        if stat.S_ISLNK(details.st_mode) or getattr(details, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Linked comparison authority is not permitted.')
        if not (stat.S_ISREG(details.st_mode) if item == path else stat.S_ISDIR(details.st_mode)):
            raise ValueError('Comparison authority is not a regular physical file.')
    return path


def _stamp(details):
    return (details.st_dev, details.st_ino, details.st_size,
            details.st_mtime_ns, details.st_ctime_ns)


def _source(source_path):
    try:
        path = _physical(source_path)
        before = path.stat()
        if not 0 < before.st_size <= 2*1024**2:
            raise ValueError('This bounded comparison requires a source of at most 2 MiB.')
        with path.open('rb') as stream:
            if _stamp(os.fstat(stream.fileno())) != _stamp(before):
                raise ValueError('Comparison source changed before its identity read.')
            raw = stream.read(before.st_size+1)
            if _stamp(os.fstat(stream.fileno())) != _stamp(before):
                raise ValueError('Comparison source changed during its identity read.')
        if len(raw) != before.st_size or _stamp(_physical(path).stat()) != _stamp(before):
            raise ValueError('Comparison source changed after its identity read.')
        return {'path':str(path), 'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}
    except (OSError, TypeError) as error:
        raise ValueError('Comparison source is unavailable or invalid.') from error


def _selection(backend):
    if not isinstance(backend, str) or backend not in MODEL_SPECS:
        raise ValueError('Only the fixed base and turbo-int8 comparison backends are allowed.')
    spec = MODEL_SPECS[backend]
    manifest = LocalAdapters._registry(spec['module'], spec['registry'])
    if not isinstance(manifest, dict):
        raise ValueError('Selected comparison backend is unavailable; no fallback is permitted.')
    if backend == 'base':
        declared = {'base.pt':manifest}
    else:
        if (manifest.get('repository') != spec['repository']
                or manifest.get('revision') != spec['revision']
                or manifest.get('license') != 'MIT'):
            raise ValueError('Selected turbo repository, edition or license changed.')
        declared = manifest.get('assets')
    if not isinstance(declared, dict) or set(declared) != set(spec['assets']):
        raise ValueError('Selected checkpoint inventory differs from the fixed model edition.')
    for name, expected in spec['assets'].items():
        observed = declared[name]
        if (not isinstance(observed, dict)
                or type(observed.get('bytes')) is not int
                or observed['bytes'] != expected['bytes']
                or observed.get('sha256') != expected['sha256']):
            raise ValueError('Selected model declaration differs from its pinned asset: '+name)
    assets = LocalAdapters._local_assets(spec['module'], manifest)
    names = [Path(row['path']).name for row in assets]
    if len(names) != len(set(names)) or set(names) != set(spec['assets']) | {'manifest.json'}:
        raise ValueError('Selected physical model closure is incomplete or duplicated.')
    for row in assets:
        path = _physical(row['path'])
        if str(path) != row['path'] or path.stat().st_size != row['bytes']:
            raise ValueError('Selected physical model authority changed after registry verification.')
        expected = spec['assets'].get(path.name)
        if expected is not None and {key:row[key] for key in ('bytes','sha256')} != expected:
            raise ValueError('Selected physical model bytes differ from the pinned edition.')
    selected = {'selection':backend, 'model':manifest, 'local_assets':assets}
    _canonical(selected)
    return deepcopy(selected)


def prepare_profile(source_path, *, backend):
    """Freeze one existing source and pinned backend under the caller's guard.

    Source content/header/reference eligibility remains the frozen six-source
    runner's responsibility. This identity-only helper does not bless arbitrary
    audio as a FLEURS recording and does not create an execution deadline.
    """
    if not isinstance(backend, str) or backend not in MODEL_SPECS:
        raise ValueError('Only the fixed base and turbo-int8 comparison backends are allowed.')
    source = _source(source_path)
    selected = _selection(backend)
    if _source(source_path) != source:
        raise ValueError('Comparison source changed while verifying its model.')
    return {'schema_version':SCHEMA, 'profile':PROFILE, 'backend':backend,
            'source':source, 'selection':selected, 'configuration':deepcopy(CONFIGURATION)}


def _verify(profile):
    if (not isinstance(profile, dict)
            or set(profile) != {'schema_version','profile','backend','source','selection','configuration'}
            or profile.get('schema_version') != SCHEMA or profile.get('profile') != PROFILE
            or not isinstance(profile.get('source'), dict)
            or set(profile['source']) != {'path','bytes','sha256'}
            or not isinstance(profile['source'].get('path'), str)
            or not Path(profile['source']['path']).is_absolute()
            or _canonical(profile.get('configuration')) != _canonical(CONFIGURATION)):
        raise ValueError('Invalid fixed comparison profile or decoder policy.')
    original = _canonical(profile)
    actual = prepare_profile(profile['source']['path'], backend=profile['backend'])
    if _canonical(actual) != original:
        raise ValueError('Original comparison source, model or selected authority changed.')


def _policy(artifact, profile):
    if (not isinstance(artifact, dict) or artifact.get('status') != 'complete'
            or artifact.get('source_sha256') != profile['source']['sha256']
            or _canonical(artifact.get('model')) != _canonical(profile['selection']['model'])):
        raise ValueError('Comparison worker returned different source/model authority.')
    configuration = artifact.get('configuration')
    extras = {'backend','window_seconds','runtime_reported_compute_type',
              'requested_compute_type','device','cpu_threads','num_workers'}
    if (not isinstance(configuration, dict)
            or set(configuration) - (set(CONFIGURATION) | extras)
            or configuration.get('backend') != profile['backend']
            or any(key not in configuration or _canonical(configuration[key]) != _canonical(value)
                   for key, value in CONFIGURATION.items())):
        raise ValueError('Comparison decoder policy changed; output cannot be accepted.')
    turbo = profile['backend'] == 'turbo-int8'
    optional = {'window_seconds':30, 'device':'cpu',
                'requested_compute_type':'int8' if turbo else 'float32',
                'cpu_threads':2 if turbo else None, 'num_workers':1 if turbo else None}
    if any(key in configuration and _canonical(configuration[key]) != _canonical(value)
           for key, value in optional.items()):
        raise ValueError('Comparison worker changed its CPU execution configuration.')
    reported = configuration.get('runtime_reported_compute_type')
    if reported not in ({None, 'int8', 'int8_float32'} if turbo else {None}):
        raise ValueError('Comparison worker reported a different compute type.')


class _ProfileAdapters(LocalAdapters):
    def __init__(self, profile):
        self._profile = deepcopy(profile)
        _verify(self._profile)

    def discover(self, branch):
        if branch.name != 'lyrics':
            return super().discover(branch)
        _verify(self._profile)
        return deepcopy(self._profile['selection'])

    def execute(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
        if branch.name != 'lyrics':
            return super().execute(branch, path, folder, selected, dependencies, timeout, memory_mib)
        _verify(self._profile)
        if (_source(path) != self._profile['source']
                or _canonical(selected) != _canonical(self._profile['selection'])):
            raise ValueError('Selected lyric execution does not belong to the frozen comparison.')
        if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
                or not math.isfinite(timeout) or not 0 < timeout <= 600
                or type(memory_mib) is not int or memory_mib != 3072):
            raise ValueError('Use the unchanged remaining supervised time and 3072 MiB limit.')
        artifact = super().execute(branch, path, folder, selected, dependencies, timeout, memory_mib)
        _verify(self._profile)
        _policy(artifact, self._profile)
        return artifact


def adapters_for_profile(profile=None):
    """Ordinary discovery stays base-first; only a verified fixed profile opts in."""
    return LocalAdapters() if profile is None else _ProfileAdapters(profile)
