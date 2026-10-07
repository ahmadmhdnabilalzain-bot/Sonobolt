"""Read-only stdlib inventory for an isolated, explicitly reviewed environment.

pip remains the resolver and installer. This module never uses the network,
launches a process, extracts a wheel, imports model code or writes an environment.
"""
from copy import deepcopy
from email.parser import Parser
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import unquote, urlsplit


PINNED_PACKAGES = {'numpy': '1.24.3', 'scipy': '1.15.3', 'spleeter': '2.4.2',
                   'tensorflow': '2.12.1', 'tensorflow-io-gcs-filesystem': '0.32.0'}
INTERPRETER = 'bin/python'
WORKER = 'isolated_worker.py'
CONFIGURATION = '4stems.json'
EXTERNAL_SCOPE = 'explicit-reviewed-files; operating-system-dependencies-not-exhaustive'
MAX_JSON_BYTES = 16 * 1024**2
CHUNK_BYTES = 1024**2


def _canonical(value):
    try:
        raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                         allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, UnicodeError) as error:
        raise ValueError('Inventory must be finite UTF-8 JSON.') from error
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError('Inventory exceeds the 16 MiB JSON budget.')
    return raw


def _sha(value):
    if not isinstance(value, str) or re.fullmatch('[0-9a-f]{64}', value) is None:
        raise ValueError('Expected a lowercase SHA256 identity.')
    return value


def _name(value):
    if not isinstance(value, str) or re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?', value) is None:
        raise ValueError('Invalid package name.')
    name = re.sub(r'[-_.]+', '-', value).lower()
    if name.startswith(('nvidia-', 'cupy', 'cuda-')) or name in {'tensorflow-gpu', 'tensorflow-cpu', 'pycuda'}:
        raise ValueError('The fixed CPU package policy excludes this distribution.')
    return name


def _version(value):
    if not isinstance(value, str) or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.!+_]*', value) is None:
        raise ValueError('An exact safe package version is required.')
    return value


def _packages(value):
    if not isinstance(value, dict) or not value:
        raise ValueError('Resolved package inventory is absent.')
    if any(_name(name) != name or _version(version) != version for name, version in value.items()):
        raise ValueError('Package inventory names must already be normalized.')
    if any(value.get(name) != version for name, version in PINNED_PACKAGES.items()):
        raise ValueError('Resolved packages do not preserve all fixed core pins.')


def _environment(value):
    expected = {'python_version': '3.11', 'implementation_name': 'cpython',
                'platform_system': 'Linux', 'platform_machine': 'x86_64', 'sys_platform': 'linux'}
    if (not isinstance(value, dict) or any(value.get(key) != entry for key, entry in expected.items())
            or not isinstance(value.get('python_full_version'), str)
            or re.fullmatch(r'3\.11\.[0-9]+', value['python_full_version']) is None):
        raise ValueError('Report must describe the fixed Linux x86_64 CPython3.11 platform.')


def _wheel(url, name, version, digest):
    _sha(digest)
    if not isinstance(url, str):
        raise ValueError('Wheel provenance URL is absent.')
    parsed = urlsplit(url)
    if (parsed.scheme != 'https' or parsed.netloc != 'files.pythonhosted.org'
            or parsed.query or parsed.fragment or not parsed.path.startswith('/packages/')):
        raise ValueError('Wheel must use the reviewed PyPI file transport.')
    parts = unquote(parsed.path).split('/')
    if any(part in {'.', '..'} for part in parts) or '\\' in unquote(parsed.path):
        raise ValueError('Unsafe wheel provenance path.')
    filename = unquote(parsed.path.rsplit('/', 1)[-1])
    if re.fullmatch(r'[A-Za-z0-9_.+\-]+\.whl', filename) is None:
        raise ValueError('Only a safe flat wheel filename is permitted.')
    tags = filename[:-4].split('-')
    if (len(tags) not in {5, 6} or _name(tags[0]) != name or tags[1] != version
            or any(re.fullmatch(r'[A-Za-z0-9_.]+', tag) is None for tag in tags[-3:])
            or (len(tags) == 6 and re.fullmatch(r'[0-9][A-Za-z0-9_]*', tags[2]) is None)):
        raise ValueError('Wheel filename does not match its package metadata.')
    return filename


def _requirements(wheels):
    return '\n'.join(sorted(f"{r['name']}=={r['version']} --hash=sha256:{r['sha256']}"
                            for r in wheels.values()))+'\n'


def _reviewed(reviewed):
    _canonical(reviewed)
    if not isinstance(reviewed, dict) or reviewed.get('schema') != 'djai.spleeter-wheel-review.v1':
        raise ValueError('Expected the reviewed wheel-report schema.')
    _sha(reviewed.get('report_sha256'))
    _version(reviewed.get('pip_version'))
    _environment(reviewed.get('environment'))
    _packages(reviewed.get('packages'))
    wheels = reviewed.get('wheels')
    if not isinstance(wheels, dict) or len(wheels) != len(reviewed['packages']):
        raise ValueError('Wheel and package inventories disagree.')
    packages = {}
    for filename, row in wheels.items():
        if not isinstance(row, dict):
            raise ValueError('Invalid wheel provenance row.')
        name, version = _name(row.get('name')), _version(row.get('version'))
        if name in packages or _wheel(row.get('url'), name, version, row.get('sha256')) != filename:
            raise ValueError('Duplicate or mismatched reviewed wheel.')
        packages[name] = version
    if packages != reviewed['packages'] or reviewed.get('requirements') != _requirements(wheels):
        raise ValueError('Reviewed lock no longer matches its wheel provenance.')


def review_report(report: dict) -> dict:
    """Freeze every resolved wheel; a pip report remains evidence, not a resolver."""
    try:
        original = _canonical(report)
        if not isinstance(report, dict) or report.get('version') != '1':
            raise ValueError('Unsupported pip report schema.')
        _environment(report.get('environment'))
        _version(report.get('pip_version'))
        if not isinstance(report.get('install'), list) or not report['install']:
            raise ValueError('The complete pip resolution is absent.')
        packages, wheels = {}, {}
        for row in report['install']:
            if not isinstance(row, dict) or row.get('is_direct') is not False or row.get('is_yanked', False) is not False:
                raise ValueError('Direct or yanked distributions are outside the fixed policy.')
            metadata, info = row['metadata'], row['download_info']
            name, version = _name(metadata['name']), _version(metadata['version'])
            digest = info['archive_info']['hashes']['sha256']
            filename = _wheel(info['url'], name, version, digest)
            if name in packages or filename in wheels:
                raise ValueError('Ambiguous duplicate normalized package or wheel.')
            packages[name] = version
            wheels[filename] = {'name': name, 'version': version, 'url': info['url'], 'sha256': digest}
        _packages(packages)
        result = {'schema': 'djai.spleeter-wheel-review.v1', 'report_sha256': hashlib.sha256(original).hexdigest(),
                  'pip_version': report['pip_version'], 'environment': deepcopy(report['environment']),
                  'packages': packages, 'wheels': wheels, 'requirements': _requirements(wheels)}
        _reviewed(result)
        if _canonical(report) != original:
            raise ValueError('Original report changed while being reviewed.')
        return result
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError('Malformed pip wheel report.') from error


def _linked(details):
    return stat.S_ISLNK(details.st_mode) or bool(getattr(details, 'st_file_attributes', 0) & 0x400)


def _path(path, *, directory=False):
    path = Path(os.path.abspath(path))
    if path.resolve() != path:
        raise ValueError('Inventory path must be physical and unaliased.')
    for parent in path.parents:
        details = parent.lstat()
        if _linked(details) or not stat.S_ISDIR(details.st_mode):
            raise ValueError('Inventory parent is linked or is not a directory.')
    details = path.lstat()
    if _linked(details) or not (stat.S_ISDIR(details.st_mode) if directory else stat.S_ISREG(details.st_mode)):
        raise ValueError('Inventory member is not an unlinked regular file/directory.')
    return path


def _stamp(details):
    return details.st_dev, details.st_ino, details.st_size, details.st_mtime_ns, details.st_ctime_ns


def _file(path, expected=None):
    path = _path(path)
    before = path.stat()
    if expected is not None:
        if (not isinstance(expected, dict) or type(expected.get('bytes')) is not int
                or expected['bytes'] < 0 or before.st_size != expected['bytes']):
            raise ValueError('File size differs from its original inventory.')
        _sha(expected.get('sha256'))
    count, digest = 0, hashlib.sha256()
    with path.open('rb') as stream:
        if _stamp(os.fstat(stream.fileno())) != _stamp(before):
            raise ValueError('File changed before its identity read.')
        while True:
            chunk = stream.read(min(CHUNK_BYTES, before.st_size-count+1))
            if not chunk:
                break
            count += len(chunk)
            if count > before.st_size:
                raise ValueError('File grew during its bounded identity read.')
            digest.update(chunk)
        if _stamp(os.fstat(stream.fileno())) != _stamp(before):
            raise ValueError('Opened file changed during its identity read.')
    if count != before.st_size or _stamp(_path(path).stat()) != _stamp(before):
        raise ValueError('File identity changed during its read.')
    result = {'bytes': count, 'sha256': digest.hexdigest()}
    if expected is not None and result['sha256'] != expected['sha256']:
        raise ValueError('File SHA256 differs from its original inventory.')
    return result


def _buffer(path, expected):
    if expected['bytes'] > MAX_JSON_BYTES:
        raise ValueError('Metadata exceeds its 16 MiB read budget.')
    with _path(path).open('rb') as stream:
        raw = stream.read(MAX_JSON_BYTES+1)
    if len(raw) != expected['bytes'] or hashlib.sha256(raw).hexdigest() != expected['sha256']:
        raise ValueError('Parsed metadata differs from the originally inventoried bytes.')
    _file(path, expected)
    return raw


def verify_wheels(wheel_root, reviewed: dict) -> dict:
    """Hash an exact flat inventory; never inspect or execute wheel contents."""
    try:
        _reviewed(reviewed)
        frozen = deepcopy(reviewed)
        root = _path(wheel_root, directory=True)
        if {p.name for p in root.iterdir()} != set(frozen['wheels']):
            raise ValueError('Wheelhouse has missing or unreviewed members.')
        wheels = {}
        for filename, row in frozen['wheels'].items():
            identity = _file(root/filename)
            if identity['sha256'] != row['sha256']:
                raise ValueError('Wheel bytes differ from the reviewed publisher hash.')
            wheels[filename] = dict(row, bytes=identity['bytes'])
        if {p.name for p in root.iterdir()} != set(wheels) or _canonical(reviewed) != _canonical(frozen):
            raise ValueError('Wheelhouse or review changed during verification.')
        for filename, row in wheels.items():
            _file(root/filename, row)
        return {'schema': 'djai.spleeter-wheelhouse.v1', 'report_sha256': frozen['report_sha256'],
                'packages': frozen['packages'], 'wheels': wheels}
    except (OSError, TypeError, KeyError) as error:
        raise ValueError('Cannot verify the reviewed wheelhouse.') from error


def _wheel_receipt(receipt, reviewed=None):
    _canonical(receipt)
    if not isinstance(receipt, dict) or receipt.get('schema') != 'djai.spleeter-wheelhouse.v1':
        raise ValueError('Verified wheel provenance is missing.')
    _sha(receipt.get('report_sha256'))
    _packages(receipt.get('packages'))
    if not isinstance(receipt.get('wheels'), dict):
        raise ValueError('Verified wheel inventory is missing.')
    packages, rows = {}, {}
    for filename, row in receipt['wheels'].items():
        if not isinstance(row, dict) or type(row.get('bytes')) is not int or row['bytes'] <= 0:
            raise ValueError('Verified wheel byte count is invalid.')
        name, version = _name(row.get('name')), _version(row.get('version'))
        if name in packages or _wheel(row.get('url'), name, version, row.get('sha256')) != filename:
            raise ValueError('Verified wheel identity is ambiguous.')
        packages[name] = version
        rows[filename] = {key: row[key] for key in ('name', 'version', 'url', 'sha256')}
    if packages != receipt['packages']:
        raise ValueError('Wheel receipt package closure is incomplete.')
    if reviewed is not None and (receipt['report_sha256'] != reviewed['report_sha256']
            or receipt['packages'] != reviewed['packages'] or rows != reviewed['wheels']):
        raise ValueError('Wheel provenance differs from the original reviewed resolution.')


def _tree(root):
    root = _path(root, directory=True)
    files = {}
    def failed_walk(error):
        raise error
    for current, directories, names in os.walk(root, followlinks=False, onerror=failed_walk):
        for name in directories:
            _path(Path(current)/name, directory=True)
        for name in names:
            path = _path(Path(current)/name)
            relative = path.relative_to(root).as_posix()
            if relative != 'runtime-manifest.json':
                files[relative] = _file(path)
    return files


def _installed_packages(root, files):
    prefix = 'lib/python3.11/site-packages/'
    packages = {}
    for name, identity in files.items():
        if not name.endswith('.dist-info/METADATA'):
            continue
        if not name.startswith(prefix) or len(name[len(prefix):].split('/')) != 2:
            raise ValueError('Installed package metadata is outside the fixed site-packages layout.')
        metadata = Parser().parsestr(_buffer(root/name, identity).decode('utf-8'), headersonly=True)
        if len(metadata.get_all('Name', [])) != 1 or len(metadata.get_all('Version', [])) != 1:
            raise ValueError('Installed package metadata is ambiguous.')
        package, version = _name(metadata['Name']), _version(metadata['Version'])
        if package in packages:
            raise ValueError('Duplicate installed package metadata.')
        packages[package] = version
    return packages


def _external(root, assets):
    if not isinstance(assets, list) or not assets:
        raise ValueError('Reviewed external dependency identities are absent.')
    roles, paths = set(), set()
    for row in assets:
        if not isinstance(row, dict) or row.get('role') not in {'base-interpreter', 'stdlib', 'native-library'}:
            raise ValueError('External dependency has an unsupported role.')
        supplied = row.get('path')
        if not isinstance(supplied, str) or not Path(supplied).is_absolute():
            raise ValueError('External dependency needs an absolute physical path.')
        path = _path(supplied)
        if str(path) != supplied or path.is_relative_to(root) or path in paths:
            raise ValueError('External dependency is aliased, duplicated or inside the prefix.')
        _file(path, row)
        paths.add(path)
        roles.add(row['role'])
    if roles != {'base-interpreter', 'stdlib', 'native-library'}:
        raise ValueError('Reviewed external dependency categories are incomplete.')


def _runtime(root, wheels, assets):
    _wheel_receipt(wheels)
    files = _tree(root)
    if not {INTERPRETER, WORKER, CONFIGURATION, 'pyvenv.cfg'} <= set(files):
        raise ValueError('Runtime lacks its copied interpreter, worker, configuration or venv record.')
    cfg = {}
    for line in _buffer(root/'pyvenv.cfg', files['pyvenv.cfg']).decode('utf-8').splitlines():
        if not line.strip():
            continue
        if '=' not in line:
            raise ValueError('Malformed pyvenv.cfg.')
        key, value = (part.strip() for part in line.split('=', 1))
        if key in cfg:
            raise ValueError('Duplicate venv configuration key.')
        cfg[key] = value
    if (cfg.get('include-system-site-packages', '').lower() != 'false' or not cfg.get('home')
            or re.fullmatch(r'3\.11\.[0-9]+', cfg.get('version', '')) is None):
        raise ValueError('Runtime is not an isolated Python3.11 venv.')
    if _installed_packages(root, files) != wheels['packages']:
        raise ValueError('Installed METADATA versions differ from the complete reviewed wheel closure.')
    _external(root, assets)
    if _tree(root) != files:
        raise ValueError('Runtime prefix changed during its inventory.')
    _external(root, assets)
    result = {'schema_version': 'spleeter-isolated-runtime-v1', 'device': 'cpu', 'python_version': '3.11',
              'interpreter': INTERPRETER, 'worker': WORKER, 'configuration': CONFIGURATION,
              'inventory_complete': True, 'packages': deepcopy(wheels['packages']), 'files': files,
              'external_assets': deepcopy(assets), 'external_scope': EXTERNAL_SCOPE,
              'wheel_provenance': deepcopy(wheels)}
    _canonical(result)
    return result


def inventory_runtime(runtime_root, *, reviewed: dict, wheel_receipt: dict,
                      external_assets: list[dict]) -> dict:
    """Inventory the prefix and declared external files without writing a receipt.

The explicit external scope does not claim to discover every OS dependency.
Actual installed runtime/version/CPU observations remain a separate worker gate.
"""
    try:
        _reviewed(reviewed)
        original = _canonical([reviewed, wheel_receipt, external_assets])
        _wheel_receipt(wheel_receipt, reviewed)
        result = _runtime(_path(runtime_root, directory=True), deepcopy(wheel_receipt), deepcopy(external_assets))
        if _canonical([reviewed, wheel_receipt, external_assets]) != original:
            raise ValueError('Runtime inventory expectations changed during inspection.')
        return result
    except (OSError, KeyError, TypeError, UnicodeError) as error:
        raise ValueError('Cannot inventory the isolated runtime.') from error


def verify_runtime(runtime_root, manifest: dict) -> None:
    """Recheck original expected identities, including the saved manifest buffer."""
    try:
        original = _canonical(manifest)
        root = _path(runtime_root, directory=True)
        frozen = deepcopy(manifest)
        actual = _runtime(root, frozen['wheel_provenance'], frozen['external_assets'])
        if _canonical(actual) != original:
            raise ValueError('Runtime differs from its original frozen manifest.')
        saved = root/'runtime-manifest.json'
        saved_identity = None
        if os.path.lexists(saved):
            saved_identity = _file(saved)
            raw = _buffer(saved, saved_identity)
            def invalid(value):
                raise ValueError('Nonfinite saved runtime JSON: '+value)
            parsed = json.loads(raw.decode('utf-8'), parse_constant=invalid)
            if _canonical(parsed) != original:
                raise ValueError('Saved runtime manifest differs from the original receipt.')
        if _canonical(manifest) != original or _tree(root) != frozen['files']:
            raise ValueError('Runtime or expectations changed during final verification.')
        _external(root, frozen['external_assets'])
        if saved_identity is not None:
            _file(saved, saved_identity)
    except (OSError, KeyError, TypeError, UnicodeError) as error:
        raise ValueError('Cannot verify the frozen isolated runtime.') from error
