"""Candidate contract for installed-only isolated Spleeter execution.

This module is standard-library-only. It never constructs/imports a TensorFlow
graph, acquires assets, or launches a subprocess independently of jobs.run_worker.
The supervisor argument is an internal test seam, not evidence of supervision.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import stat

_EXTERNAL_SPEC = importlib.util.spec_from_file_location('_djai_spleeter_external_contract',
    Path(__file__).with_name('external_contract.py'))
_EXTERNAL = importlib.util.module_from_spec(_EXTERNAL_SPEC)
_EXTERNAL_SPEC.loader.exec_module(_EXTERNAL)

POLICY = 'installed-only-spleeter-four-stems-v1'
ARCHIVE_SHA256 = '3adb4a50ad4eb18c7c4d65fcf4cf2367a07d48408a5eb7d03cd20067429dfaa8'
ARCHIVE_BYTES = 146308147
NAMES = ('drums', 'bass', 'other', 'vocals')
RATE = 44100
MAX_SECONDS = 1200
MAX_JSON_BYTES = 16*1024**2
CONFIGURATION = {'device': 'cpu', 'threads': 2, 'multiprocess': False,
                 'MWF': False, 'sample_rate_hz': RATE, 'channels': 2,
                 'frame_length': 4096, 'frame_step': 1024, 'F': 1024,
                 'mask_extension': 'zeros', 'model_band_ceiling_hz': 11025,
                 'outside_model_band': 'unknown', 'independent_normalization': False}


def _json(value):
    try:
        raw = json.dumps(value, sort_keys=True, ensure_ascii=False,
                         separators=(',', ':'), allow_nan=False).encode('utf-8')
    except (ValueError, TypeError, UnicodeError) as error:
        raise ValueError('Expected finite Unicode JSON.') from error
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError('JSON exceeds its 16 MiB budget.')
    return raw


def _linked(details):
    return stat.S_ISLNK(details.st_mode) or bool(getattr(details, 'st_file_attributes', 0) & 0x400)


def _path(path, *, directory=False):
    path = Path(path)
    absolute = Path(os.path.abspath(path))
    if absolute.resolve() != absolute:
        raise ValueError('Recorded path must be resolved and unaliased.')
    for ancestor in absolute.parents:
        if _linked(ancestor.lstat()):
            raise ValueError('Linked/reparse parent is not an owned physical path.')
    details = absolute.lstat()
    if _linked(details) or not (stat.S_ISDIR(details.st_mode) if directory else stat.S_ISREG(details.st_mode)):
        raise ValueError('Expected an unlinked regular file/directory.')
    return absolute


def _sha(value):
    if not isinstance(value, str) or re.fullmatch('[0-9a-f]{64}', value) is None:
        raise ValueError('Invalid SHA-256 identity.')
    return value


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(name+' must be finite and non-boolean.')
    return value


def _file(path, expected=None):
    path = _path(path)
    before = path.stat()
    if expected is not None:
        if (not isinstance(expected, dict) or type(expected.get('bytes')) is not int
                or expected['bytes'] < 0 or before.st_size != expected['bytes']):
            raise ValueError('File byte count does not match its frozen inventory.')
        _sha(expected.get('sha256'))
    digest, size = hashlib.sha256(), 0
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024**2), b''):
            size += len(chunk)
            if size > before.st_size:
                raise ValueError('File grew during its bounded identity read.')
            digest.update(chunk)
    after = path.stat()
    if (size != before.st_size or (before.st_size, before.st_mtime_ns, before.st_ino)
            != (after.st_size, after.st_mtime_ns, after.st_ino) or _path(path) != path):
        raise ValueError('File identity changed during its read.')
    result = {'path': str(path), 'bytes': size, 'sha256': digest.hexdigest()}
    if expected is not None and result['sha256'] != expected['sha256']:
        raise ValueError('File SHA-256 differs from its frozen inventory.')
    return result


def _read(path):
    path = _path(path)
    if path.stat().st_size > MAX_JSON_BYTES:
        raise ValueError('JSON exceeds its 16 MiB budget.')
    with path.open('rb') as stream:
        raw = stream.read(MAX_JSON_BYTES+1)
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError('JSON grew beyond its read budget.')
    def invalid(value):
        raise ValueError('Nonfinite JSON constant: '+value)
    try:
        result = json.loads(raw.decode('utf-8'), parse_constant=invalid)
    except (ValueError, UnicodeError) as error:
        raise ValueError('Invalid finite UTF-8 JSON receipt.') from error
    if not isinstance(result, dict):
        raise ValueError('Receipt must be an object.')
    _json(result)
    identity = _file(path, {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
    return result, identity


def _relative(root, name):
    if (not isinstance(name, str) or not name or '\\' in name or ':' in name
            or any(part in {'', '.', '..'} for part in name.split('/'))):
        raise ValueError('Inventory key is not a safe relative file path.')
    path = root/name
    if not path.resolve().is_relative_to(root):
        raise ValueError('Inventory path escapes its installation.')
    return path


def _inventory(root, rows):
    if not isinstance(rows, dict) or not rows:
        raise ValueError('File inventory is absent.')
    identities = [_file(_relative(root, name), expected) for name, expected in sorted(rows.items())]
    return identities


def _tree(root):
    files = set()
    for path in root.rglob('*'):
        details = path.lstat()
        if _linked(details):
            raise ValueError('Installation contains a linked/reparse member.')
        if stat.S_ISREG(details.st_mode):
            files.add(path.relative_to(root).as_posix())
        elif not stat.S_ISDIR(details.st_mode):
            raise ValueError('Installation contains an unsupported member.')
    return files


def installed_selection(model_root: Path, runtime_root: Path):
    """None only for absent receipts; reject an existing incomplete/stale install.

    Bind the acquisition's install-manifest.json, exact checkpoint members and
    retained provenance. Independently bind runtime-manifest.json, interpreter,
    worker, configuration, package/native-library inventory. The latter receipt
    is prepared in the isolated environment, never inferred from primary imports.
    """
    try:
        model_root = Path(os.path.abspath(model_root))
        runtime_root = Path(os.path.abspath(runtime_root))
        if not os.path.lexists(model_root/'install-manifest.json') or not os.path.lexists(runtime_root/'runtime-manifest.json'):
            return None
        model_root, runtime_root = _path(model_root, directory=True), _path(runtime_root, directory=True)
        if model_root == runtime_root or model_root.is_relative_to(runtime_root) or runtime_root.is_relative_to(model_root):
            raise ValueError('Model and runtime installations must be distinct physical trees.')
        acquisition, model_receipt = _read(model_root/'install-manifest.json')
        runtime, runtime_receipt = _read(runtime_root/'runtime-manifest.json')
        if (acquisition.get('schema') != 'djai.spleeter-acquisition.v1'
                or acquisition.get('status') != 'installed'
                or acquisition.get('official_archive_verified') is not True
                or acquisition.get('archive') != {'bytes': ARCHIVE_BYTES, 'sha256': ARCHIVE_SHA256}
                or acquisition.get('publisher_archive_url') !=
                   'https://github.com/deezer/spleeter/releases/download/v1.4.0/4stems.tar.gz'):
            raise ValueError('Checkpoint does not bind the approved official archive.')
        checkpoint = acquisition.get('files')
        required = {'checkpoint', 'model.index', 'model.data-00000-of-00001'}
        if (not isinstance(checkpoint, dict) or not required <= set(checkpoint)
                or not set(checkpoint) <= required|{'model.meta'}):
            raise ValueError('Checkpoint member inventory is incomplete or unexpected.')
        model_files = _inventory(model_root, checkpoint)
        if any(item['bytes'] <= 0 for item in model_files):
            raise ValueError('Checkpoint members must remain nonempty original assets.')
        if sum(item['bytes'] for item in model_files) > 512*1024**2:
            raise ValueError('Checkpoint members exceed the acquisition expansion budget.')
        pointer = model_root/'checkpoint'
        if pointer.stat().st_size > 4096:
            raise ValueError('Checkpoint pointer is too large.')
        with pointer.open('rb') as stream:
            lines = stream.read(4097).decode('ascii').splitlines()
        keys = set()
        for line in lines:
            if not line.strip(): continue
            match = re.fullmatch(r'\s*(model_checkpoint_path|all_model_checkpoint_paths):\s*"model"\s*', line)
            if match is None or match[1] in keys:
                raise ValueError('Checkpoint pointer must bind only the relative model prefix.')
            keys.add(match[1])
        if 'model_checkpoint_path' not in keys:
            raise ValueError('Checkpoint pointer has no model prefix.')
        notices = acquisition.get('provenance')
        if not isinstance(notices, dict) or not {'LICENSE.MIT', 'NOTICE.md', 'publisher-checksum.json', 'publisher-record.json'} <= set(notices):
            raise ValueError('Required publisher provenance is missing.')
        for name in notices:
            if '/' in name or '\\' in name:
                raise ValueError('Publisher provenance must use flat filenames.')
        notice_files = _inventory(model_root/'provenance', notices)
        if _tree(model_root) != set(checkpoint)|{'install-manifest.json'}|{'provenance/'+name for name in notices}:
            raise ValueError('Model physical inventory changed.')
        packages = runtime.get('packages')
        numpy_version = packages.get('numpy') if isinstance(packages, dict) else None
        numpy_match = re.fullmatch(r'1\.([0-9]+)\.([0-9]+)', numpy_version) if isinstance(numpy_version, str) else None
        if (runtime.get('schema_version') != 'spleeter-isolated-runtime-v1'
                or runtime.get('device') != 'cpu' or runtime.get('python_version') != '3.11'
                or runtime.get('inventory_complete') is not True or not isinstance(packages, dict)
                or packages.get('spleeter') != '2.4.2' or packages.get('tensorflow') != '2.12.1'
                or packages.get('tensorflow-io-gcs-filesystem') != '0.32.0'
                or numpy_match is None
                or not (1, 22, 0) <= (1, int(numpy_match[1]), int(numpy_match[2])) <= (1, 24, 3)):
            raise ValueError('Runtime receipt is not the fixed isolated CPU dependency policy.')
        runtime_files = _inventory(runtime_root, runtime.get('files'))
        for key in ('interpreter', 'worker', 'configuration'):
            member = runtime.get(key)
            _relative(runtime_root, member)
            if member not in runtime['files']:
                raise ValueError('Runtime executable/configuration is not inventoried.')
        if _tree(runtime_root) != set(runtime['files'])|{'runtime-manifest.json'}:
            raise ValueError('Runtime physical inventory changed.')
        external_files = _EXTERNAL.validate_external_assets(runtime,
            runtime_root=runtime_root,model_root=model_root,
            file_identity=_file,path_check=_path,canonical_json=_json)
        result = {'policy_version': POLICY, 'selection': 'spleeter-4stems-isolated-cpu',
            'model_root': str(model_root), 'runtime_root': str(runtime_root),
            'model': {'name': 'Spleeter 4stems', 'sha256': ARCHIVE_SHA256, 'bytes': ARCHIVE_BYTES,
                      'sources': list(NAMES), 'sample_rate_hz': RATE, 'channels': 2,
                      'outside_model_band': 'unknown'},
            'runtime': deepcopy(runtime),
            'local_assets': [model_receipt, *model_files, *notice_files, runtime_receipt,
                             *runtime_files, *external_files]}
        _json(result)
        # Pointer and directory enumeration are reads too; the final frozen pass
        # binds every file after them, including both original receipt buffers.
        for item in result['local_assets']: _file(item['path'], item)
        return result
    except (OSError, KeyError, TypeError, UnicodeError) as error:
        raise ValueError('Cannot verify the installed model/runtime: '+str(error)) from error


def assert_frozen(selection: dict):
    """Recheck every selected physical dependency, path, byte count and SHA."""
    if not isinstance(selection, dict) or selection.get('policy_version') != POLICY:
        raise ValueError('Invalid installed-only selection.')
    try:
        current = installed_selection(selection['model_root'], selection['runtime_root'])
    except (KeyError, TypeError) as error:
        raise ValueError('Selected installation paths are absent.') from error
    if current is None or _json(current) != _json(selection):
        raise ValueError('Selected model/runtime/code inventory changed.')


class InstalledOnlyProvider:
    """External worker supplies this provider to both Spleeter restore routes.

    Resolve only the fixed 4stems name and verified installed directory. Never
    import a meta graph or delegate get/download to the publisher default.
    """
    def __init__(self, selection):
        self.selection = selection

    def get(self, name):
        if name != '4stems':
            raise ValueError('Only the reviewed four-stem model is installed.')
        assert_frozen(self.selection)
        return self.selection['model_root']

    def download(self, *args, **kwargs):
        raise RuntimeError('Network acquisition disabled: installed-only provider.')


def separate_installed(source: Path, output_root: Path, *, selection: dict,
                       timeout_seconds: float, memory_mib: int, supervisor):
    """Invoke the existing approved primary worker, with one caller allowance.

    No shell or direct Popen. The primary wrapper forwards JSON to the frozen
    isolated interpreter/worker; jobs.run_worker retains observed-tree ownership.
    The fixed ceiling is 600s/3072MiB, not a fresh allowance when called within an
    automatic whole-job budget. Source/model/runtime checks cover the call.
    """
    timeout = _number(timeout_seconds, 'Supervisor allowance')
    memory = _number(memory_mib, 'Supervisor memory')
    if not 1 <= timeout <= 600 or not 512 <= memory <= 3072 or not callable(supervisor):
        raise ValueError('Invalid fixed supervisor resource allowance.')
    assert_frozen(selection)
    selected = deepcopy(selection)
    source = _path(source)
    before = _file(source)
    output_root = Path(os.path.abspath(output_root))
    # No TensorFlow imports, provider downloads, subprocess or alternate retry.
    result = supervisor(source, output_root, module='djai.spleeter_worker',
        result_name='separation.json', parameters={'selection': deepcopy(selected),
        'configuration': deepcopy(CONFIGURATION)}, timeout_seconds=timeout, memory_mib=memory)
    assert_frozen(selected)
    if _json(selection) != _json(selected):
        raise ValueError('Selection changed inside the supervisor boundary.')
    _file(source, before)
    return result


def validate_publication(record: dict, *, source_path: Path, selection: dict,
                         output_root: Path, scan_audio):
    """Return an exact physical dependency closure after validating real files.

    Four distinct owned FLOAT WAV stems and canonical source: finite, stereo,
    44100Hz, same positive integer frame count, time origin zero, no independent
    gain. scan_audio is the streaming audio observer; run it before final source,
    checkpoint/runtime/JSON/WAV checks. Reconstruction is a diagnostic, not a
    quality gate or full-band conservation claim.
    """
    try:
        assert_frozen(selection)
        selected = deepcopy(selection)
        source = _path(source_path)
        source_identity = _file(source)
        output = _path(output_root, directory=True)
        intended = _json(record)
        if (record.get('status') != 'complete' or record.get('source') != str(source)
                or record.get('source_sha256') != source_identity['sha256']
                or record.get('model') != selected['model'] or record.get('runtime') != selected['runtime']
                or record.get('configuration') != CONFIGURATION
                or record.get('outside_model_band') != 'unknown'):
            raise ValueError('Separation publication does not bind selected source/model/runtime/policy.')
        _sha(record.get('implementation_fingerprint'))
        frames = record.get('canonical_frames')
        if type(frames) is not int or not 0 < frames <= MAX_SECONDS*RATE:
            raise ValueError('Canonical frame count must be positive and within the source budget.')
        duration = _number(record.get('duration_seconds'), 'Canonical duration')
        if abs(duration-frames/RATE) > 1/RATE:
            raise ValueError('Canonical duration and integer frame count disagree.')
        residual = record.get('reconstruction_relative_rms')
        if residual is not None and _number(residual, 'Reconstruction residual') < 0:
            raise ValueError('Reconstruction diagnostic cannot be negative.')
        result_path = _path(record['result_path'])
        if result_path.parent != output or result_path.name != 'separation.json':
            raise ValueError('Separation receipt is outside its exact owned output.')
        saved, result_identity = _read(result_path)
        if _json(saved) != intended:
            raise ValueError('Separation receipt differs from its original saved publication.')
        rows = record.get('stems')
        if (not isinstance(rows, list) or len(rows) != 4
                or any(not isinstance(row, dict) for row in rows)
                or {row.get('name') for row in rows} != set(NAMES)):
            raise ValueError('Exactly four unique named stems are required.')
        canonical = _path(record['canonical_path'])
        if canonical.parent != output or canonical.name != 'canonical.wav' or canonical == source:
            raise ValueError('Canonical audio is outside the exact owned derivative location.')
        audio = [(canonical, _sha(record['canonical_sha256']))]
        for row in rows:
            name = row['name']
            path = _path(row['path'])
            if path.parent != output or path.name != name+'.wav' or path == source:
                raise ValueError('Stem must use its distinct owned named WAV path.')
            if (type(row.get('frames')) is not int or row['frames'] != frames
                    or type(row.get('channels')) is not int or row['channels'] != 2
                    or type(row.get('sample_rate_hz')) is not int or row['sample_rate_hz'] != RATE
                    or _number(row.get('time_origin_seconds'), 'Stem origin') != 0
                    or row.get('normalization_applied') is not False
                    or _number(row.get('sample_peak'), 'Stem peak') < 0):
                raise ValueError('Stem geometry/origin/gain is inconsistent.')
            audio.append((path, _sha(row['sha256'])))
        dependencies = [source_identity, result_identity, *deepcopy(selected['local_assets'])]
        audio_identities = []
        for path, expected_sha in audio:
            identity = _file(path)
            if identity['sha256'] != expected_sha:
                raise ValueError('Audio bytes differ from their original publication.')
            audio_identities.append(identity)
        # All executable observers precede the final immutable authority pass.
        for path, _ in audio:
            observed = scan_audio(path)
            if (not isinstance(observed, dict) or observed.get('finite') is not True
                    or type(observed.get('frames')) is not int or observed['frames'] != frames
                    or type(observed.get('channels')) is not int or observed['channels'] != 2
                    or type(observed.get('sample_rate_hz')) is not int or observed['sample_rate_hz'] != RATE
                    or observed.get('subtype') != 'FLOAT'
                    or _number(observed.get('sample_peak'), 'Observed audio peak') < 0):
                raise ValueError('Audio scan contradicts finite aligned FLOAT output geometry.')
            if path != canonical:
                row = next(row for row in rows if Path(row['path']) == path)
                if observed['sample_peak'] != row['sample_peak']:
                    raise ValueError('Stem peak metadata differs from its independently observed peak.')
        assert_frozen(selected)
        if _json(selection) != _json(selected) or _json(record) != intended:
            raise ValueError('Selection/publication changed inside an audio observer.')
        dependencies.extend(audio_identities)
        for item in dependencies: _file(item['path'], item)
        closure = {'policy_version': POLICY, 'source_sha256': source_identity['sha256'],
            'outside_model_band': 'unknown', 'separation_accuracy_verified': False,
            'dependencies': dependencies}
        _json(closure)
        return closure
    except (OSError, KeyError, TypeError, UnicodeError) as error:
        raise ValueError('Cannot validate the complete separation publication: '+str(error)) from error
