"""Same-host original supervisor grant, using the genuine private-job context.

The authentic launcher remains unactivated until its separate admission release.
Test operation substitution is internal and never encoded in a grant.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import stat
import time
import psutil

GRANT_LIMIT = 2 * 1024**2
POLICY = 'jam-alt-original-supervisor-grant-v1'
LAUNCHER_RELATIVE = 'development/jam-alt-native-clock-pilot-candidate/launcher_candidate.py'
LAUNCHER_PIN = (28995, '2a31f479ed20d900079f658170fba9372ae4513657e8cb748cb7fc18c868be37')
LAUNCHER_RELEASE_PIN = (1519, '83f595e5b3ad80cc6d55e7417f52991e0aa45718165f81164a95ef703f1c9305')
ALIAS_CONTROLLER_PIN = (17222, '04a27ce48c5fb3e6f1da5f34d567e6b75f0694bbcfa5d6d136d8281905518500')
LEGACY_CONTROLLER_PIN = (14313, '4dce6a43cb6cab42ae634d1f15c3fdaf71c640da8db6015eb7a94b7a2d0ee769')
_NATIVE_CLOCK = time.monotonic


def _physical(path, *, directory=False):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Grant authority must use its original physical absolute path.')
    for part in [*path.parents, path]:
        row = part.lstat()
        if stat.S_ISLNK(row.st_mode) or getattr(row, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Grant authority contains a link/reparse point.')
    row = path.lstat()
    if directory:
        if not stat.S_ISDIR(row.st_mode):
            raise ValueError('Grant root is not a physical directory.')
    elif not stat.S_ISREG(row.st_mode) or row.st_nlink != 1 or row.st_size > 2*1024**3:
        raise ValueError('Grant authority must be a bounded single-link regular file.')
    return [row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns]


def _identity(path):
    path = Path(path)
    before = _physical(path)
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024**2), b''):
            value.update(block)
    if _physical(path) != before:
        raise ValueError('Original authority changed during its full byte pass.')
    return {'path': str(path), 'size': before[2], 'sha256': value.hexdigest(), 'physical': before}


def _read(path, limit):
    before = _physical(path)
    if before[2] > limit:
        raise ValueError('Original grant/journal exceeds its JSON budget.')
    with Path(path).open('rb') as stream:
        raw = stream.read(limit+1)
    if len(raw) > limit or _physical(path) != before:
        raise ValueError('Original grant/journal changed or grew during bounded read.')
    value = json.loads(raw.decode('utf-8'), parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    if not isinstance(value, dict):
        raise ValueError('Original grant/journal is not an object.')
    return raw, value


def _verify_rows(rows):
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {'path','size','sha256','physical'}
                or _identity(Path(row['path'])) != row):
            raise ValueError('Original grant/source/code/runtime authority changed.')


def _interpreter_launch(path):
    """Bind an original launch spelling separately from its physical target."""
    path=Path(path)
    if not path.is_absolute():raise ValueError('Original interpreter launch path must be absolute.')
    ancestors=[]
    for parent in path.parents:
        _physical(parent,directory=True)
        row=parent.lstat()
        ancestors.append([str(parent),row.st_dev,row.st_ino,row.st_mode])
    def alias_stamp():
        row=path.lstat()
        if getattr(row,'st_file_attributes',0)&0x400 or not (stat.S_ISLNK(row.st_mode) or stat.S_ISREG(row.st_mode)) or row.st_nlink!=1:
            raise ValueError('Original interpreter alias must be a regular file or a single-link symbolic link.')
        return [row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,row.st_mtime_ns,row.st_ctime_ns], os.readlink(path) if stat.S_ISLNK(row.st_mode) else None
    before,link=alias_stamp();resolved=path.resolve(strict=True);target=_identity(resolved)
    if alias_stamp()!=(before,link) or path.resolve(strict=True)!=resolved:
        raise ValueError('Original interpreter alias changed during target verification.')
    after=[]
    for parent in path.parents:
        _physical(parent,directory=True)
        row=parent.lstat();after.append([str(parent),row.st_dev,row.st_ino,row.st_mode])
    if after!=ancestors:raise ValueError('Original interpreter launch ancestry changed.')
    return {'path':str(path),'resolved_path':str(resolved),'sha256':target['sha256'],
            'size':target['size'],'physical':before,'link_target':link,
            'target_physical':target['physical'],'ancestors':ancestors}

def _controller_base(launch, child):
    """Admit two earned producer epochs, retaining their original argv policy."""
    implementation = launch['execution']['implementation']
    extra = launch['jam_supervisor']
    controller = _identity(Path(implementation['controller_path']))
    epoch = (controller['size'], controller['sha256'])
    if controller['sha256'] != implementation['controller_sha256']:
        raise ValueError('Original controller bytes differ from its launch authority.')
    if epoch == LEGACY_CONTROLLER_PIN:
        if 'interpreter_launch' in extra:
            raise ValueError('Legacy producer cannot invent a new alias policy.')
        return [implementation['python_path'], str(child)]
    if epoch != ALIAS_CONTROLLER_PIN:
        raise ValueError('Unknown controller source epoch cannot issue an admitted grant.')
    binding = extra.get('interpreter_launch')
    if not isinstance(binding, dict):
        raise ValueError('Earned alias producer requires its original launch binding.')
    actual = _interpreter_launch(Path(binding['path']))
    if (json.dumps(actual, sort_keys=True, allow_nan=False) != json.dumps(binding, sort_keys=True, allow_nan=False)
            or actual['resolved_path'] != implementation['python_path']
            or actual['sha256'] != implementation['python_sha256']):
        raise ValueError('Original interpreter alias/target/ancestry differs from the issued grant.')
    return [actual['path'], str(child)]


def consume_grant(path, expected_sha256):
    """Bind the original live issuer/journal then use genuine from_launch."""
    path = Path(path)
    raw, launch = _read(path, GRANT_LIMIT)
    digest = hashlib.sha256(raw).hexdigest()
    if (not isinstance(expected_sha256, str) or len(expected_sha256) != 64
            or digest != expected_sha256):
        raise ValueError('Original grant digest differs from command admission.')
    try:
        extra = launch['jam_supervisor']
        execution = launch['execution']
        root = Path(extra['project_root'])
        folder = path.parent
        _physical(root, directory=True)
        _physical(folder, directory=True)
        if (extra['policy_version'] != POLICY or path.name != 'launcher-grant.json'
                or folder.parent != root/'.runtime/verification'
                or not folder.name.startswith('guarded-')
                or Path(launch['output_root']) != folder/'worker'
                or launch['duration_seconds'] != 60. or launch['instructions'] is not None
                or len(launch['paths']) != 2 or len(set(launch['paths'])) != 2):
            raise ValueError('Grant is outside its fixed original source/output policy.')
        implementation = execution['implementation']
        child = Path(__file__).resolve()
        base = _controller_base(launch, child)
        if extra['command'] != base or extra['child_identity'] != _identity(child):
            raise ValueError('Grant fixed child command/code identity changed.')
        rows = extra['authority_rows']
        if not isinstance(rows, list) or not rows:
            raise ValueError('Original grant authority rows are missing.')
        _verify_rows(rows)
        members = sorted(str(p) for p in (root/'src/djai').glob('*.py'))
        if (sorted(extra['source_hashes']) != members
                or {row['path']:row['sha256'] for row in implementation['source_inventory']} != extra['source_hashes']):
            raise ValueError('Original source implementation membership/bindings differ.')
        issuer_pid, issuer_birth = execution['supervisor_pid'], execution['supervisor_birth']
        if type(issuer_pid) is not int or issuer_pid <= 0 or isinstance(issuer_birth,bool) or not isinstance(issuer_birth,(int,float)) or not math.isfinite(issuer_birth):
            raise ValueError('Original issuer identity is malformed.')
        issuer = psutil.Process(issuer_pid)
        current = psutil.Process()
        command = issuer.cmdline()
        if (issuer.create_time() != issuer_birth or not issuer.is_running()
                or current.ppid() != issuer_pid
                or len(command) < 3 or Path(command[1]) != Path(implementation['controller_path'])
                or command[2:] != ['--jam-alt-launcher']):
            raise ValueError('Live issuer birth/parent/fixed command does not match.')
        if 'interpreter_launch' in extra:
            # The live issuer may use a relative spelling or pythonw; its own
            # resolved original runtime role is distinct from the child argv.
            observed_issuer = _interpreter_launch(Path(command[0]).absolute())
            if (observed_issuer['resolved_path'] != implementation['supervisor_python_path']
                    or observed_issuer['sha256'] != implementation['supervisor_python_sha256']):
                raise ValueError('Live issuer interpreter differs from its original runtime authority.')
        if psutil.Process(issuer_pid).create_time() != issuer_birth or current.ppid() != issuer_pid:
            raise ValueError('Original issuer changed during command discovery.')
        journal = folder/'result.json'
        journal_raw, saved = _read(journal, 2*1024**2)
        reference = {'path':str(path),'bytes':len(raw),'sha256':digest}
        argv = [*base,'--grant',str(path),'--sha256',digest]
        if (saved.get('status') != 'running' or saved.get('command') != argv
                or saved.get('supervisor_grant') != reference
                or saved.get('source_hashes_at_launch') != extra['source_hashes']
                or saved.get('output_directory') != str(folder)):
            raise ValueError('Original live supervisor journal does not bind this exact grant/argv.')
        # Native constructor retains all original type/resource/time/archive checks.
        from djai.mix_execution import ExecutionContext
        context, native_launch = ExecutionContext.from_launch(path, digest)
        if native_launch != launch:
            raise ValueError('Native context consumed a different original grant buffer.')
        _verify_rows(rows)
        if _read(path,GRANT_LIMIT)[0] != raw or _read(journal,2*1024**2)[0] != journal_raw:
            raise ValueError('Original launch/journal changed during context reconstruction.')
        if _controller_base(launch, child) != base:
            raise ValueError('Original controller/alias command changed during native reconstruction.')
        return context, deepcopy(launch)
    except (KeyError, TypeError, AttributeError, OSError, UnicodeError) as error:
        raise ValueError('Invalid original supervisor grant: '+str(error)) from error


def _default_operation(project_root, output_root, *, execution_context):
    # Admit only the separately earned default10 source/release epoch. Runtime
    # alias grant compatibility and an authentic pair remain separate gates.
    path = project_root / LAUNCHER_RELATIVE
    release = path.parent / 'VERIFIED-RELEASE.json'
    row, release_row = _identity(path), _identity(release)
    if ((row['size'], row['sha256']) != LAUNCHER_PIN
            or (release_row['size'], release_row['sha256']) != LAUNCHER_RELEASE_PIN):
        raise ValueError('Default launcher source/release differs from earned10 admission.')
    raw, declared = _read(release, LAUNCHER_RELEASE_PIN[0])
    if (hashlib.sha256(raw).hexdigest() != LAUNCHER_RELEASE_PIN[1]
            or declared.get('status') != 'actual10GREEN_immutable_new_default_loader_candidate'
            or declared.get('tests') != 10
            or declared.get('files', {}).get('launcher_candidate.py') !=
                {'bytes': LAUNCHER_PIN[0], 'sha256': LAUNCHER_PIN[1]}):
        raise ValueError('Default launcher release does not bind its exact earned source.')
    spec = importlib.util.spec_from_file_location('_jam_original_grant_launcher', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _verify_rows([row, release_row])
    result = module.launch(project_root, output_root, execution_context=execution_context)
    _verify_rows([row, release_row])
    return result


def run_child(path, expected_sha256, *, operation=None):
    """Delegate under the same original context, without a second allowance."""
    context, launch = consume_grant(path, expected_sha256)
    authority = json.dumps(launch,sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf-8')
    budget = (context.started,context.deadline,context.memory_mib,context.available_floor_mib)
    native_launch_buffer = json.dumps(context._launch[2],sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf-8')
    grant_row = _identity(Path(path))
    journal_row = _identity(Path(path).parent/'result.json')
    operation = _default_operation if operation is None else operation
    result = operation(Path(launch['jam_supervisor']['project_root']),Path(launch['output_root']),execution_context=context)
    result_buffer = json.dumps(result,sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf-8')
    if not isinstance(result, dict):
        raise ValueError('Fixed diagnostic returned malformed metadata.')
    status = result.get('status')
    if status != 'complete_technical_diagnostic':
        if (status not in {'unsupported', 'incomplete', 'failed'}
                or type(result.get('evaluated_transitions')) is not int
                or result['evaluated_transitions'] != 0
                or not isinstance(result.get('scores'), dict) or result['scores']):
            raise ValueError('Non-complete diagnostic must retain an honest zero-score outcome.')
    # The trusted operation already completed its context/output terminal proof.
    # Do not invoke another caller guard/clock/dependency callback afterward.
    # The original enclosing supervisor retains process/resource enforcement;
    # these original grant/source/code bytes and native deadline remain proved.
    original = json.loads(authority)
    _verify_rows(original['jam_supervisor']['authority_rows'])
    if _identity(Path(path)) != grant_row or _identity(Path(path).parent/'result.json') != journal_row:
        raise ValueError('Original supervisor grant/journal changed during delegation.')
    if sorted(str(p) for p in (Path(original['jam_supervisor']['project_root'])/'src/djai').glob('*.py')) != sorted(original['jam_supervisor']['source_hashes']):
        raise ValueError('Original implementation membership changed during delegation.')
    if json.dumps(launch,sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf-8') != authority:
        raise ValueError('Original in-memory grant was rebased during delegation.')
    if ((context.started,context.deadline,context.memory_mib,context.available_floor_mib) != budget
            or context._launch[0] != Path(path) or context._launch[1] != expected_sha256
            or json.dumps(context._launch[2],sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf-8') != native_launch_buffer):
        raise ValueError('Original native context grant/budget authority was rebased.')
    if 'interpreter_launch' in original['jam_supervisor']:
        _controller_base(original, Path(__file__).resolve())
    if _NATIVE_CLOCK() >= budget[1]:
        raise ValueError('Original absolute supervisor deadline expired during final proof.')
    return json.loads(result_buffer)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--grant',required=True,type=Path)
    parser.add_argument('--sha256',required=True)
    args=parser.parse_args(argv)
    result=run_child(args.grant,args.sha256)
    return 0 if result.get('status')=='complete_technical_diagnostic' else 2


if __name__=='__main__':
    raise SystemExit(main())
