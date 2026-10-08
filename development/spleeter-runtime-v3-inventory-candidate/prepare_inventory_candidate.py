"""Guarded Codespace preparation only: no downloads/install/model imports.

Root must stage this new file in .runtime and launch under the resource guard,
serially, only after the original-bound V2 clone. Original V1 is read-only. It
adds only exact reviewed helper/config files and original inventory receipts.
"""
import sys
sys.dont_write_bytecode = True
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PREFIX = ROOT/'.runtime/spleeter-runtime-v3'
SOURCE_PREFIX = ROOT/'.runtime/spleeter-runtime-v2'
SETUP = ROOT/'.runtime/spleeter-setup'
OUTPUT_SETUP = ROOT/'.runtime/spleeter-setup-v3'
CLONE_SOURCE = ROOT/'development/spleeter-runtime-v3-metadata-candidate/clone_candidate.py'
CLONE_SHA = 'd1b8b4973d9200de8bcc0b8b3252318991a388bf0e0d81f3d503a3494a382317'
ORIGINAL_MANIFEST_SHA = 'daebf3f9cfc8579ceeba38e01994f38bc38a6165f022e8a2e5786fd600e8a975'
SOURCE = ROOT/'development/spleeter-optimized-connected-candidate/runtime'
CONFIG_SOURCE = ROOT/'development/spleeter-runtime-candidate'
ENV_SOURCE = ROOT/'development/spleeter-environment-candidate/environment_candidate.py'
ENV_SHA = '11bb30ca688c5678611babd638c429c7ef85f138c42cf3a85be30262b08020f2'
PINS = {
    'runtime_candidate.py':'d50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef',
    'external_contract.py':'edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2',
    'isolated_worker.py':'8e12e3dad4c1d171cdf7b2c258d5af233470aed4fca3dc1faa2221e1c860ddf4',
    'isolated_backend.py':'754be056dc367ff52932d9382eabe5a7fba3b85c89647dee9fa983c988531d5d',
    'isolated_entry.py':'aef51eb19ab657608836e4191741d51e701a42681f8887fccb4b85fcf8d82c90',
    'isolated_main.py':'5829559f455854d6e3686e7a4707979090afee907d957ac4853dc3548443b660',
    'selection_verifier_candidate.py':'0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3',
    'publisher-4stems.json':'4d8d79ae8eb14524c4b05b348ce07971149286d702c00a83257ed40cfd55a663'}
RECEIPTS = {
    'reviewed.json':'46d574946830337b6c5a3263c8909e24692ecf72838a45da2fa2eee3166bb2ae',
    'wheel-receipt.json':'bc69666e167f49cfdfe168f6610b5c0faf0981c5a7fd3ad0871eab3d9b40e2f8',
    'pip-resolution.json':'4e57d9d8deb840d6d1c0ba42ad77dec3f4ec508b4c316781d5e45962bca6f3ce',
    'alias-review.json':'e9a75ac93dcd6b8dfc442187a6a9be6463a01e1467bfbb5eee60af764daaaa62'}
MAX_JSON = 16*1024**2
STARTED = time.monotonic()
DEADLINE = STARTED+480


def budget():
    if time.monotonic() >= DEADLINE:
        raise TimeoutError('Read-only runtime inventory exceeded its480second internal allowance.')


def physical(path,directory=False):
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError('Inventory path must already be canonical physical: '+str(path))
    for parent in path.parents:
        if parent.is_symlink(): raise ValueError('Linked physical ancestor: '+str(parent))
    details = path.lstat()
    if path.is_symlink() or not (stat.S_ISDIR(details.st_mode) if directory else stat.S_ISREG(details.st_mode)):
        raise ValueError('Expected physical regular inventory member: '+str(path))
    return path


def identity(path,expected=None):
    budget(); path = physical(path); before = path.stat()
    digest = hashlib.sha256(); size = 0
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024**2),b''):
            budget(); size += len(chunk)
            if size > before.st_size: raise ValueError('Inventory file grew during hashing.')
            digest.update(chunk)
    after = physical(path).stat()
    if (size != before.st_size or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)
            != (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)):
        raise ValueError('Inventory physical file changed during hashing.')
    result = {'path':str(path),'bytes':size,'sha256':digest.hexdigest()}
    if expected is not None and (result['sha256'] != expected['sha256'] or result['bytes'] != expected['bytes']):
        raise ValueError('Original file expectations changed: '+str(path))
    return result


def pinned_buffer(path,digest):
    path = physical(path)
    with path.open('rb') as stream: raw = stream.read(MAX_JSON+1)
    if len(raw) > MAX_JSON or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Original bounded source/receipt pin differs: '+str(path))
    frozen = identity(path,{'bytes':len(raw),'sha256':digest})
    return raw,frozen


def canonical(value):
    raw = json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    if len(raw) > MAX_JSON: raise ValueError('Inventory JSON exceeds16MiB.')
    return raw


def read_pinned(path,digest):
    raw,frozen = pinned_buffer(path,digest)
    def invalid(value): raise ValueError('Nonfinite original receipt: '+value)
    value = json.loads(raw.decode('utf-8'),parse_constant=invalid)
    canonical(value)
    if not isinstance(value,dict): raise ValueError('Original receipt is not an object.')
    return value,frozen


def bundled_loader_context(target):
    """Freeze only the target's own immediate selected-wheel ELF directory."""
    budget()
    prefix = physical(PREFIX,directory=True)
    site = prefix/'lib/python3.11/site-packages'
    target = physical(target)
    folder = target.parent
    if (folder.parent != site
            or re.fullmatch(r'[A-Za-z0-9_-]{1,80}\.libs',folder.name) is None):
        return None
    physical(site,directory=True); physical(folder,directory=True)
    members = sorted(folder.iterdir())
    if len(members) > 256:
        raise ValueError('Bundled loader directory exceeds its256member budget.')
    libraries = []; total = 0
    for member in members:
        member = physical(member)
        with member.open('rb') as stream:
            is_elf = stream.read(4) == b'\x7fELF'
        if not is_elf:
            if '.so' in member.name:
                raise ValueError('Bundled shared-object member lacks its ELF header.')
            continue
        if len(libraries) >= 64:
            raise ValueError('Bundled loader context exceeds64ELF libraries.')
        total += member.stat().st_size
        if total > 256*1024**2:
            raise ValueError('Bundled loader context exceeds256MiB of declared bytes.')
        libraries.append(identity(member))
    targets = [row for row in libraries if row['path'] == str(target)]
    if len(targets) != 1:
        raise ValueError('Bundled target is absent from its complete ELF context.')
    return {'directory':str(folder),'target':targets[0].copy(),'libraries':libraries}


def _loader_stamps(paths):
    stamps = {}
    for supplied in paths:
        path = physical(supplied)
        details = path.stat()
        stamps[str(path)] = (details.st_dev,details.st_ino,details.st_size,
                             details.st_mtime_ns,details.st_ctime_ns)
        for parent in path.parents:
            details = parent.lstat()
            stamps[str(parent)] = (details.st_dev,details.st_ino,details.st_mode)
    return stamps


def command(arguments,*,seconds=10,library_context=None,bundled_context=None):
    budget()
    tool_env = {'PATH':'/usr/bin:/bin','LC_ALL':'C','LANG':'C','PYTHONDONTWRITEBYTECODE':'1'}
    original_context = None
    if library_context is not None:
        try:
            original_context = canonical(library_context)
            frozen = json.loads(original_context)
            folder = physical(PREFIX/'lib/python3.11/site-packages/tensorflow',directory=True)
            framework = frozen['framework']
            if (set(frozen) != {'directory','framework'} or frozen['directory'] != str(folder)
                    or not isinstance(framework,dict) or set(framework) != {'path','bytes','sha256'}
                    or framework['path'] != str(folder/'libtensorflow_framework.so.2')
                    or type(framework['bytes']) is not int or framework['bytes'] <= 0
                    or not isinstance(framework['sha256'],str)
                    or re.fullmatch(r'[0-9a-f]{64}',framework['sha256']) is None
                    or not arguments or Path(arguments[0]).resolve(strict=True)
                       != Path('/usr/bin/ldd').resolve(strict=True)):
                raise ValueError('Only the original physical TensorFlow framework context is allowed for ldd.')
            identity(framework['path'],framework)
            tool_env['LD_LIBRARY_PATH'] = str(folder)
        except (OSError,TypeError,KeyError) as error:
            raise ValueError('Invalid original read-only loader context.') from error
    original_bundle = None
    if bundled_context is not None:
        try:
            original_bundle = canonical(bundled_context)
            frozen_bundle = json.loads(original_bundle)
            if (not isinstance(frozen_bundle,dict)
                    or set(frozen_bundle) != {'directory','target','libraries'}
                    or not isinstance(arguments,(list,tuple)) or len(arguments) != 2
                    or Path(arguments[0]).resolve(strict=True)
                       != Path('/usr/bin/ldd').resolve(strict=True)):
                raise ValueError('Bundled context is only for the original two-argument ldd target query.')
            actual = bundled_loader_context(arguments[1])
            if actual is None or canonical(actual) != original_bundle:
                raise ValueError('Bundled target or complete original library inventory changed.')
            bundled_files = frozen_bundle['libraries']
            for row in bundled_files:
                identity(row['path'],row)
            loader_tool = identity(physical(Path('/usr/bin/ldd').resolve(strict=True)))
            stamped_paths = [row['path'] for row in bundled_files]+[loader_tool['path']]
            original_stamps = _loader_stamps(stamped_paths)
            previous = tool_env.get('LD_LIBRARY_PATH')
            tool_env['LD_LIBRARY_PATH'] = frozen_bundle['directory']+(':'+previous if previous else '')
        except (OSError,TypeError,KeyError) as error:
            raise ValueError('Invalid original bundled loader context.') from error
    with tempfile.TemporaryFile() as output:
        result = subprocess.run(arguments,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,
            timeout=max(.001,min(seconds,DEADLINE-time.monotonic())),check=False,
            env=tool_env)
        if output.tell() > 256*1024: raise ValueError('Read-only tool output exceeds256KiB.')
        output.seek(0); raw = output.read(256*1024+1)
    if len(raw) > 256*1024: raise ValueError('Read-only tool grew beyond its output budget.')
    if original_context is not None:
        identity(framework['path'],framework)
        physical(folder,directory=True)
        if canonical(library_context) != original_context:
            raise ValueError('Original loader expectations changed during the read-only query.')
    if original_bundle is not None:
        for row in bundled_files:
            identity(row['path'],row)
        identity(loader_tool['path'],loader_tool)
        actual = bundled_loader_context(arguments[1])
        if (canonical(actual) != original_bundle
                or canonical(bundled_context) != original_bundle
                or _loader_stamps(stamped_paths) != original_stamps):
            raise ValueError('Original bundled loader files, members or expectations changed during query.')
    budget()
    return result.returncode,raw.decode('utf-8',errors='strict')


def publish(path,value,owned):
    raw = canonical(value)
    with path.open('xb') as output:
        info = os.fstat(output.fileno()); owned.append((path,(info.st_dev,info.st_ino)))
        output.write(raw)
    return identity(path,{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})


def main():
    if sys.platform != 'linux' or platform.machine() != 'x86_64':
        raise ValueError('This explicit setup packet supports only the reviewed Linux x86_64 Codespace.')
    physical(PREFIX,directory=True); physical(SETUP,directory=True)
    physical(OUTPUT_SETUP,directory=True)
    outputs = [PREFIX/'runtime-manifest.json',OUTPUT_SETUP/'external-assets.json',OUTPUT_SETUP/'runtime-inventory.json']
    if any(os.path.lexists(path) for path in outputs):
        raise FileExistsError('Original runtime inventory output exists; no receipt will be replaced.')
    original_sources = [identity(Path(__file__))]
    _,env_identity = pinned_buffer(ENV_SOURCE,ENV_SHA); original_sources.append(env_identity)
    spec = importlib.util.spec_from_file_location('_spleeter_actual_inventory_environment',ENV_SOURCE)
    environment = importlib.util.module_from_spec(spec); spec.loader.exec_module(environment)
    identity(ENV_SOURCE,env_identity)
    # The original clone authority owns source geometry, complete original
    # bytes and declared v3 helper changes; no arbitrary file map is adopted.
    v3 = validate_v3_clone()
    expected_files = v3['expected_files']
    clone_identity = v3['clone_receipt_identity']
    original_sources.extend(v3['source_identities'])
    if environment._tree(PREFIX) != expected_files:
        raise ValueError('V3 prefix differs from its complete original clone before setup mutation.')
    receipts = {}
    for name,digest in RECEIPTS.items():
        value,frozen = read_pinned(SETUP/name,digest)
        receipts[name] = value; original_sources.append(frozen)
    reviewed,wheels = receipts['reviewed.json'],receipts['wheel-receipt.json']
    if canonical(environment.review_report(receipts['pip-resolution.json'])) != canonical(reviewed):
        raise ValueError('Original reviewed wheel resolution differs from the actual pinned report.')
    if len(reviewed['packages']) != 63 or wheels['packages'] != reviewed['packages']:
        raise ValueError('The original complete63-package resolution is required.')
    owner_wheels = [(name,row) for name,row in wheels['wheels'].items()
                    if row['name'] == 'setuptools']
    if len(owner_wheels) != 1 or owner_wheels[0][1]['version'] != '84.0.0':
        raise ValueError('The original reviewed setuptools84.0.0 owner wheel is required.')
    owner_name,owner_row = owner_wheels[0]
    owner_path = physical(SETUP/'wheelhouse'/owner_name)
    original_sources.append(identity(owner_path,owner_row))
    vendored_metadata = environment.vendored_metadata_context(owner_path,wheel_receipt=wheels)
    # Copy only exact released bytes. Existing matching helpers are reused;
    # divergent helpers and all preexisting publication receipts are rejected.
    for name,digest in PINS.items():
        raw,frozen = pinned_buffer(CONFIG_SOURCE/name if name == 'publisher-4stems.json' else SOURCE/name,digest); original_sources.append(frozen)
        target = PREFIX/('4stems.json' if name == 'publisher-4stems.json' else name)
        if os.path.lexists(target): identity(target,{'bytes':len(raw),'sha256':digest})
        else:
            with target.open('xb') as output: output.write(raw)
            identity(target,{'bytes':len(raw),'sha256':digest})
    info_code = ('import json,sys,sysconfig;print(json.dumps({"prefix":sys.prefix,"base_prefix":sys.base_prefix,'
        '"executable":sys.executable,"version":list(sys.version_info[:3]),"isolated":sys.flags.isolated,'
        '"dont_write_bytecode":sys.dont_write_bytecode,"sysconfig":sysconfig.get_paths()},sort_keys=True))')
    code,text = command([str(PREFIX/'bin/python'),'-I','-B','-c',info_code])
    if code: raise ValueError('Isolated read-only sysconfig inspection failed: '+text[:2000])
    info = json.loads(text)
    alias = receipts['alias-review.json']
    # The retained alias record belongs to v1, independently of the v2 clone.
    expected_sysconfig = derive_v3_sysconfig(alias)
    if (info['prefix'] != str(PREFIX) or info['base_prefix'] != '/usr/local' or info['version'][:2] != [3,11]
            or info['isolated'] != 1 or info['dont_write_bytecode'] is not True
            or info['executable'] != str(PREFIX/'bin/python') or info['sysconfig'] != expected_sysconfig):
        raise ValueError('Actual CPython311/base/sysconfig differs from the original setup authority.')
    stdlib = Path('/usr/local/lib/python3.11').resolve(strict=True)
    if Path(info['sysconfig']['stdlib']).resolve(strict=True) != stdlib:
        raise ValueError('Actual base standard library differs from the approved inventory root.')
    base = Path('/usr/local/bin/python3.11').resolve(strict=True)
    ldd = physical(Path('/usr/bin/ldd').resolve(strict=True))
    ldd_identity = identity(ldd)
    framework_folder = physical(PREFIX/'lib/python3.11/site-packages/tensorflow',directory=True)
    framework_identity = identity(framework_folder/'libtensorflow_framework.so.2')
    original_sources.append(framework_identity)
    loader_context = {'directory':str(framework_folder),'framework':framework_identity.copy()}
    assets,by_inode,aliases = {},{},[]
    def add(path,role,origin):
        resolved = physical(Path(path).resolve(strict=True))
        if resolved.is_relative_to(PREFIX): return resolved
        details = resolved.stat(); inode = (details.st_dev,details.st_ino)
        if inode in by_inode:
            original = by_inode[inode]
            if resolved != original: aliases.append({'alias':str(path),'physical':str(original),'origin':origin})
            return original
        row = identity(resolved); row['role'] = role
        assets[str(resolved)] = row; by_inode[inode] = resolved
        if str(path) != str(resolved): aliases.append({'alias':str(path),'physical':str(resolved),'origin':origin})
        return resolved
    add(base,'base-interpreter','/usr/local/bin/python3.11')
    pending = [stdlib]; directories = set(); stdlib_files = set()
    excluded = stdlib/'site-packages'
    while pending:
        budget(); directory = physical(pending.pop().resolve(strict=True),directory=True)
        if directory.is_relative_to(excluded): continue
        detail = directory.stat(); key = (detail.st_dev,detail.st_ino)
        if key in directories: continue
        directories.add(key)
        for path in sorted(directory.iterdir()):
            if path.name == 'site-packages': continue
            resolved = path.resolve(strict=True)
            if resolved.is_relative_to(excluded): continue
            if resolved.is_dir(): pending.append(resolved)
            else:
                member = add(path,'stdlib','base-stdlib'); stdlib_files.add(member)
        if len(stdlib_files) > 100000: raise ValueError('Standard library exceeds its explicit file-count budget.')
    def elf(path):
        with physical(path).open('rb') as stream: return stream.read(4) == b'\x7fELF'
    seeds = {base}
    for path in stdlib_files:
        if '.so' in path.name and elf(path): seeds.add(path)
    for path in PREFIX.rglob('*'):
        if path.is_file() and '.so' in path.name and elf(path): seeds.add(physical(path))
    queue,traced,traces = sorted(seeds),set(),[]
    bundled_contexts = {}; context_sources = set()
    output_bytes = 0
    while queue:
        budget(); path = physical(queue.pop().resolve(strict=True))
        detail = path.stat(); key = (detail.st_dev,detail.st_ino)
        if key in traced: continue
        traced.add(key)
        if len(traced) > 4096: raise ValueError('Native dependency traversal exceeds4096ELF files.')
        before = identity(path)
        bundled = bundled_loader_context(path)
        if bundled is not None:
            bundled_contexts[str(path)] = bundled
            for row in bundled['libraries']:
                if row['path'] not in context_sources:
                    original_sources.append(row.copy()); context_sources.add(row['path'])
        code,text = command([str(ldd),str(path)],library_context=loader_context,
                            bundled_context=bundled)
        identity(path,before); identity(ldd,ldd_identity)
        output_bytes += len(text.encode())
        if output_bytes > MAX_JSON: raise ValueError('Native tool observations exceed16MiB.')
        static_observation = text.strip() in {'statically linked','not a dynamic executable'}
        if (code and not (code == 1 and static_observation)) or 'not found' in text:
            raise ValueError('Native dependency cannot be resolved without policy changes: '+str(path)+' '+text[:2000])
        dependencies = []
        for line in text.splitlines():
            line = line.strip()
            if not line: continue
            if static_observation: continue
            if re.fullmatch(r'linux-vdso\.so\.1 \(0x[0-9a-fA-F]+\)',line): continue
            match = re.fullmatch(r'(?:\S+\s+=>\s+)?(/\S+)\s+\(0x[0-9a-fA-F]+\)',line)
            if match is None: raise ValueError('Unrecognized native dependency observation: '+line)
            resolved = add(Path(match[1]),'native-library','ldd')
            dependencies.append(str(resolved))
            if elf(resolved): queue.append(resolved)
        traces.append({'target':before,'dependencies':sorted(set(dependencies)),
                       'tool_exit_code':code,'static_observation':static_observation,
                       'observation_sha256':hashlib.sha256(text.encode()).hexdigest(),
                       'readonly_bundled_loader_context':bundled})
    external = sorted(assets.values(),key=lambda row:row['path'])
    if {row['role'] for row in external} != {'base-interpreter','stdlib','native-library'}:
        raise ValueError('Authentic external dependency categories are incomplete.')
    manifest = environment.inventory_runtime(PREFIX,reviewed=reviewed,wheel_receipt=wheels,
                                             external_assets=external,vendored_metadata=vendored_metadata)
    environment.verify_runtime(PREFIX,manifest)
    if manifest['files'] != expected_files:
        raise ValueError('V3 seal omitted or changed an original cloned prefix member.')
    for context in bundled_contexts.values():
        for row in context['libraries']:
            member = Path(row['path']).relative_to(PREFIX).as_posix()
            if manifest['files'].get(member) != {key:row[key] for key in ('bytes','sha256')}:
                raise ValueError('Bundled loader authority omitted or changed in complete runtime inventory.')
    for frozen in original_sources: identity(frozen['path'],frozen)
    for row in external: identity(row['path'],row)
    external_record = {'schema':'djai.spleeter-external-inventory.v1','scope':environment.EXTERNAL_SCOPE,
        'base_interpreter':str(base),'stdlib_root':str(stdlib),'excluded_site_packages':str(excluded),
        'actual_sysconfig':info,'assets':external,'resolved_aliases':aliases,
        'original_v1_sysconfig':alias['sysconfig'],'derived_v3_sysconfig_expectation':expected_sysconfig,
        'prefix_clone_receipt':clone_identity,
        'native_dependency_tool':ldd_identity,'native_observations':traces,
        'readonly_native_loader_context':loader_context,
        'readonly_bundled_loader_contexts':bundled_contexts,
        'readonly_vendored_metadata_context':vendored_metadata,
        'limits':{'command_timeout_seconds':10,'command_output_bytes':256*1024,'native_targets':4096},
        'limitations':['Declared physical files and ldd observations are not exhaustive OS/loaded-library closure.',
                       'No numerical runtime/model was imported or evaluated by this setup.']}
    owned = []
    try:
        manifest_identity = publish(outputs[0],manifest,owned)
        external_identity = publish(outputs[1],external_record,owned)
        summary = {'schema':'djai.spleeter-runtime-inventory.v1','status':'inventoried_not_inference_verified',
            'prefix':str(PREFIX),'runtime_instance':'v3','prefix_clone_receipt':clone_identity,
            'runtime_manifest':manifest_identity,'external_receipt':external_identity,
            'source_identities':original_sources,'packages':len(manifest['packages']),
            'prefix_files':len(manifest['files']),'external_files':len(external),'native_targets':len(traced),
            'elapsed_seconds':time.monotonic()-STARTED}
        summary_identity = publish(outputs[2],summary,owned)
        environment.verify_runtime(PREFIX,manifest)
        for frozen in [*original_sources,*external,ldd_identity,manifest_identity,external_identity,summary_identity]:
            identity(frozen['path'],frozen)
        budget()
        print(canonical(summary).decode())
    except BaseException as primary:
        for path,expected in reversed(owned):
            try:
                current = physical(path).stat()
                if (current.st_dev,current.st_ino) != expected:
                    raise ValueError('Owned inventory receipt was replaced; retraction refused.')
                path.unlink()
            except BaseException as secondary:
                if hasattr(primary,'add_note'): primary.add_note('Inventory receipt retraction incomplete: '+str(secondary))
        raise


ORIGINAL_MANIFEST_BYTES = 3626548
ALIAS_PREFIX = ROOT/'.runtime/spleeter-runtime-v1'


def _load_clone():
    """Import only the exact earned coordinator, rechecking its source bytes."""
    budget()
    _,before = pinned_buffer(CLONE_SOURCE,CLONE_SHA)
    spec = importlib.util.spec_from_file_location('_spleeter_inventory_v3_clone',CLONE_SOURCE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    identity(CLONE_SOURCE,before)
    budget()
    return module


def validate_v3_clone():
    """Bind original bytes before the genuine validator and retain final oracles."""
    budget()
    _,code = pinned_buffer(CLONE_SOURCE,CLONE_SHA)
    clone = _load_clone()
    if (Path(clone.__file__) != CLONE_SOURCE or clone.ROOT != ROOT
            or clone.SOURCE != SOURCE_PREFIX or clone.DESTINATION != PREFIX
            or clone.OUTPUT != OUTPUT_SETUP or clone.HELPER_SOURCE != SOURCE
            or clone.MANIFEST != {'bytes':ORIGINAL_MANIFEST_BYTES,'sha256':ORIGINAL_MANIFEST_SHA}
            or clone.V3_MANIFEST_PIN is not None):
        raise ValueError('Loaded clone is not the original fixed v3 inventory authority.')
    def configuration():
        return canonical({'root':str(clone.ROOT),'source':str(clone.SOURCE),
            'destination':str(clone.DESTINATION),'output':str(clone.OUTPUT),
            'helpers':str(clone.HELPER_SOURCE),'manifest':clone.MANIFEST,
            'replacements':clone.REPLACEMENTS,'additions':clone.ADDITIONS,
            'unchanged':clone.UNCHANGED,'counts':[clone.SOURCE_FILES_COUNT,clone.PACKAGE_COUNT],
            'v3_manifest':clone.V3_MANIFEST_PIN})
    config = configuration()
    sources = [identity(Path(__file__)),code]
    pin = {'bytes':ORIGINAL_MANIFEST_BYTES,'sha256':ORIGINAL_MANIFEST_SHA}
    sources.append(identity(SOURCE_PREFIX/'runtime-manifest.json',pin))
    sources.append(identity(OUTPUT_SETUP/'original-runtime-v2-manifest.json',pin))
    raw,old = pinned_buffer(SOURCE_PREFIX/'runtime-manifest.json',ORIGINAL_MANIFEST_SHA)
    if len(raw) != ORIGINAL_MANIFEST_BYTES:
        raise ValueError('Original v2 manifest byte count changed.')
    manifest = json.loads(raw.decode('utf-8'))
    expected = dict(manifest['files'])
    for name,row in {**clone.REPLACEMENTS,**clone.ADDITIONS}.items():
        if PINS.get(name) != row['sha256']:
            raise ValueError('Clone helper release differs from fixed inventory pins.')
        observed = identity(SOURCE/name,{'bytes':row['bytes'],'sha256':row['sha256']})
        sources.append(observed)
        expected[name] = {key:observed[key] for key in ('bytes','sha256')}
    receipt = identity(OUTPUT_SETUP/'clone-receipt.json')
    sources.append(receipt)
    # This finite private buffer is independent of loaded-validator and caller
    # dictionaries. The callback may not rewrite either expected source bytes or
    # the map that will later be compared to actual inventory.
    authority = canonical({'expected_files':expected,'source_identities':sources,
                           'clone_receipt_identity':receipt})
    validator = clone.validate_clone_for_seal
    derived = validator()
    if clone.validate_clone_for_seal is not validator or configuration() != config:
        raise ValueError('Loaded original clone expectations or validator changed.')
    original = json.loads(authority)
    if canonical(derived) != canonical(original['expected_files']):
        raise ValueError('Genuine clone validator returned a rebased file map.')
    for row in original['source_identities']:
        if identity(row['path'],row) != row:
            raise ValueError('Original clone authority changed after its validator.')
    budget()
    return json.loads(authority)


def derive_v3_sysconfig(alias):
    """Derive only original v1 prefix paths; retain base/stdlib/include exactly."""
    budget()
    if (type(alias) is not dict or alias.get('prefix') != str(ALIAS_PREFIX)
            or alias.get('base_prefix') != '/usr/local' or type(alias.get('sysconfig')) is not dict):
        raise ValueError('Original v1 alias prefix/base/sysconfig authority differs.')
    wanted = {'stdlib':'/usr/local/lib/python3.11',
        'platstdlib':str(ALIAS_PREFIX/'lib/python3.11'),
        'purelib':str(ALIAS_PREFIX/'lib/python3.11/site-packages'),
        'platlib':str(ALIAS_PREFIX/'lib/python3.11/site-packages'),
        'include':'/usr/local/include/python3.11','platinclude':'/usr/local/include/python3.11',
        'scripts':str(ALIAS_PREFIX/'bin'),'data':str(ALIAS_PREFIX)}
    paths = alias['sysconfig']
    if set(paths) != set(wanted) or any(type(paths[name]) is not str or paths[name] != value
                                      for name,value in wanted.items()):
        raise ValueError('Original v1 alias paths differ from the bound setup protocol.')
    return {name:(str(PREFIX)+value[len(str(ALIAS_PREFIX)):] if
        value == str(ALIAS_PREFIX) or value.startswith(str(ALIAS_PREFIX)+'/') else value)
        for name,value in wanted.items()}


if __name__ == '__main__': main()
