"""Run a verification subprocess with recorded resource and source guards."""
import argparse
from copy import deepcopy
import hashlib
import math
import stat
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

import psutil


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHILD_ENTRY = Path(__file__).resolve().parent / 'child_candidate.py'
SOURCE_PATHS = (PROJECT_ROOT/'benchmarks/jam-alt-pilot/original/Rxbyn_-_Bad_Side.mp3',
                PROJECT_ROOT/'benchmarks/jam-alt-pilot/original/CHRISTMAS_AVEC_TOI_-_imfreshyourepretty.mp3')
# Real runtime paths must come from the original reviewed public runtime locator,
# never from a serialized caller certificate. Fixtures replace only this boundary.
RUNTIME_PATHS = None


def _physical(path, *, directory=False):
    path=Path(path)
    if not path.is_absolute() or path.resolve()!=path:
        raise ValueError('Original grant authority requires a physical absolute path.')
    for part in [*path.parents,path]:
        row=part.lstat()
        if stat.S_ISLNK(row.st_mode) or getattr(row,'st_file_attributes',0)&0x400:
            raise ValueError('Original grant authority contains a link.')
    row=path.lstat()
    if directory:
        if not stat.S_ISDIR(row.st_mode):raise ValueError('Grant root must be a physical directory.')
    elif not stat.S_ISREG(row.st_mode) or row.st_nlink!=1 or row.st_size>2*1024**3:
        raise ValueError('Grant authority must be a bounded single-link regular file.')
    return (row.st_dev,row.st_ino,row.st_size,row.st_mtime_ns,row.st_ctime_ns)


def _identity(path):
    path=Path(path);before=_physical(path);value=digest(path)
    if _physical(path)!=before:raise ValueError('Original grant authority changed during full hash.')
    return {'path':str(path),'size':before[2],'sha256':value,'physical':list(before)}


def _copy_original(path,destination,expected):
    if _identity(path)!=expected:raise ValueError('Original source changed before archive.')
    with path.open('rb') as source,destination.open('xb') as target:
        for block in iter(lambda:source.read(1024**2),b''):target.write(block)
    if digest(destination)!=expected['sha256'] or _identity(path)!=expected:
        raise ValueError('Original source changed during exclusive archive.')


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


def _verify_prepared(prepared):
    for row in prepared['authorities']:
        if _identity(Path(row['path']))!=row:raise ValueError('Original supervisor grant/source/runtime changed.')
    root=Path(prepared['project_root'])
    if sorted(str(f) for f in (root/'src/djai').glob('*.py'))!=prepared['source_members']:
        raise ValueError('Original grant implementation membership changed.')
    if _interpreter_launch(Path(prepared['interpreter_launch']['path']))!=prepared['interpreter_launch']:
        raise ValueError('Original interpreter launch alias changed.')


def prepare_launch_grant(project_root, guard_folder, *, started_monotonic,
                         supervisor_pid, supervisor_birth, source_hashes):
    """Publish existing launch1.0 shape with original start before the one Popen."""
    root=Path(project_root);folder=Path(guard_folder)
    _physical(root,directory=True);_physical(folder,directory=True)
    if folder.parent!=Path('/tmp/djai-jamalt-discovery-verification') or not folder.name.startswith('guarded-'):
        raise ValueError('Grant publication escaped the original exclusive guard folder.')
    if (isinstance(started_monotonic,bool) or not isinstance(started_monotonic,(int,float))
            or not math.isfinite(started_monotonic) or type(supervisor_pid)is not int or supervisor_pid<=0
            or isinstance(supervisor_birth,bool) or not isinstance(supervisor_birth,(int,float))
            or not math.isfinite(supervisor_birth)):
        raise ValueError('Original supervisor start/identity is malformed.')
    members=sorted((root/'src/djai').glob('*.py'))
    if {str(f):digest(f) for f in members}!=source_hashes:
        raise ValueError('Original guard source hashes changed before grant publication.')
    if len(SOURCE_PATHS)!=2 or len(set(SOURCE_PATHS))!=2:
        raise ValueError('Use the two fixed original sources.')
    sources=[_identity(Path(f)) for f in SOURCE_PATHS]
    if any(not Path(row['path']).is_relative_to(root) for row in sources):
        raise ValueError('Original source escaped the fixed project.')
    authority=[*sources];archive=folder/'frozen-source';archive.mkdir(exist_ok=False)
    inventory=[]
    for path in members:
        row=_identity(path)
        if row['sha256']!=source_hashes[str(path)]:raise ValueError('Original code changed during capture.')
        target=archive/path.name;_copy_original(path,target,row)
        inventory.append({'path':str(path),'name':path.name,'sha256':row['sha256'],'archive_path':str(target)})
        authority.extend([row,_identity(target)])
    own=Path(__file__).resolve();own_row=_identity(own);own_copy=archive/'supervisor-implementation.py'
    _copy_original(own,own_copy,own_row);authority.extend([own_row,_identity(own_copy)])
    child=Path(CHILD_ENTRY);child_row=_identity(child);authority.append(child_row)
    runtimes=RUNTIME_PATHS
    launch_python=Path(sys.executable).absolute()
    if launch_python.name.lower()=='pythonw.exe':launch_python=launch_python.with_name('python.exe')
    if runtimes is None:
        from djai.audio import executable
        supervisor_python=Path(sys.executable).resolve()
        python=launch_python.resolve()
        runtimes={'python':python,'supervisor_python':supervisor_python,
                  'ffmpeg':Path(executable('ffmpeg')).resolve(),'ffprobe':Path(executable('ffprobe')).resolve()}
    if set(runtimes)!={'python','supervisor_python','ffmpeg','ffprobe'}:
        raise ValueError('Original runtime identity roles differ from the public worker policy.')
    implementation={'controller_path':str(own),'controller_sha256':own_row['sha256'],
                    'controller_archive':str(own_copy),'source_inventory':inventory}
    for name,path in runtimes.items():
        row=_identity(Path(path));authority.append(row)
        implementation[name+'_path']=row['path'];implementation[name+'_sha256']=row['sha256']
    if RUNTIME_PATHS is not None:launch_python=Path(runtimes['python'])
    interpreter_launch=_interpreter_launch(launch_python)
    if interpreter_launch['resolved_path']!=implementation['python_path'] or interpreter_launch['sha256']!=implementation['python_sha256']:
        raise ValueError('Original interpreter launch target differs from the physical runtime authority.')
    output=folder/'worker'
    if output.exists():raise ValueError('Original fresh child output already exists.')
    base_command=[interpreter_launch['path'],str(child)]
    launch={'launch_schema_version':'1.0','paths':[row['path'] for row in sources],
        'duration_seconds':60.,'instructions':None,'output_root':str(output),
        'execution':{'policy_version':'supervised-automatic-mix-v1','started_monotonic':started_monotonic,
            'deadline_monotonic':started_monotonic+600.,'memory_mib':3072,'available_floor_mib':256,
            'worker_root':str(output),'supervisor_pid':supervisor_pid,'supervisor_birth':supervisor_birth,
            'source_identities':[{k:row[k] for k in ('path','size','sha256')} for row in sources],
            'implementation':implementation},
        'jam_supervisor':{'policy_version':'jam-alt-original-supervisor-grant-v1','project_root':str(root),
            'command':base_command,'source_hashes':deepcopy(source_hashes),'child_identity':child_row,
            'authority_rows':authority,'interpreter_launch':deepcopy(interpreter_launch)}}
    raw=json.dumps(launch,indent=2,ensure_ascii=False,allow_nan=False).encode('utf-8')
    if len(raw)>2*1024**2:raise ValueError('Original fixed grant exceeds the native 2 MiB launch metadata budget.')
    path=folder/'launcher-grant.json'
    with path.open('xb') as out:out.write(raw)
    row=_identity(path);expected=hashlib.sha256(raw).hexdigest()
    if row['sha256']!=expected or row['size']!=len(raw):raise ValueError('Original grant publication changed.')
    authority.append(row)
    prepared={'command':[*base_command,'--grant',str(path),'--sha256',expected],
        'reference':{'path':str(path),'bytes':len(raw),'sha256':expected},
        'authorities':authority,'project_root':str(root),'source_members':[str(f) for f in members],
        'interpreter_launch':deepcopy(interpreter_launch)}
    _verify_prepared(prepared)
    return prepared


def digest(path):
    import hashlib
    value = hashlib.sha256()
    with path.open('rb') as data:
        for chunk in iter(lambda: data.read(1024*1024), b''):
            value.update(chunk)
    return value.hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--minimum-launch-mib', type=int, default=1536)
    parser.add_argument('--wait-headroom-seconds', type=int, default=0)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    parser.add_argument('--jam-alt-launcher', action='store_true')
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if ((not command and not args.jam_alt_launcher) or (command and args.jam_alt_launcher)
            or not 256 <= args.minimum_launch_mib <= 8192 or not 0 <= args.wait_headroom_seconds <= 1800):
        parser.error('Supply a command and bounded resource settings.')
    root = PROJECT_ROOT
    folder = Path('/tmp/djai-jamalt-discovery-verification')/('guarded-'+uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    (Path('/tmp/djai-jamalt-discovery-temp')).mkdir(parents=True, exist_ok=True)
    result = {'status': 'preparing', 'command': command, 'output_directory': str(folder),
              'limits': {'process_tree_mib': 3072, 'available_floor_mib': 256,
                         'deadline_seconds': 600, 'minimum_launch_mib': args.minimum_launch_mib}}
    def save():
        staging = folder/'state.tmp'
        staging.write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
        staging.replace(folder/'result.json')
    save()
    process = None;birth = None;peak = 0;minimum = None;started = None
    try:
        wait_started = time.monotonic()
        result['status'] = 'waiting_for_headroom';save()
        while psutil.virtual_memory().available < args.minimum_launch_mib*1024**2:
            if time.monotonic()-wait_started >= args.wait_headroom_seconds:
                raise ValueError('Insufficient launch headroom; no check process started.')
            time.sleep(1)
        code = {str(p): digest(p) for p in sorted((root/'src/djai').glob('*.py'))}
        result['source_hashes_at_launch'] = code
        result['status'] = 'running';save()
        environment = dict(os.environ, OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2',
                           PYTHONUTF8='1', TEMP=str(Path('/tmp/djai-jamalt-discovery-temp')), TMP=str(Path('/tmp/djai-jamalt-discovery-temp')))
        launch_options = {}
        if os.name == 'nt':
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 0
            launch_options = {'startupinfo': startup, 'creationflags': subprocess.CREATE_NO_WINDOW}
        started = time.monotonic()
        if args.jam_alt_launcher:
            issuer = psutil.Process()
            prepared = prepare_launch_grant(root, folder, started_monotonic=started,
                supervisor_pid=issuer.pid, supervisor_birth=issuer.create_time(), source_hashes=code)
            command = prepared['command']
            result['command'] = command
            result['supervisor_grant'] = prepared['reference']
            save()
        if args.jam_alt_launcher:
            _verify_prepared(prepared)
            if time.monotonic()>=started+600:raise ValueError('Original grant preflight exhausted the deadline.')
        with (folder/'stdout.txt').open('wb') as output, (folder/'stderr.txt').open('wb') as error:
            if args.jam_alt_launcher:
                if _interpreter_launch(Path(prepared['interpreter_launch']['path']))!=prepared['interpreter_launch']:
                    raise ValueError('Original interpreter launch alias changed before Popen.')
            process = subprocess.Popen(command, cwd=root, env=environment, stdin=subprocess.DEVNULL,
                stdout=output, stderr=error, **launch_options)
            monitored = psutil.Process(process.pid);birth = monitored.create_time()
            while process.poll() is None:
                try:
                    peak = max(peak, sum(p.memory_info().rss for p in [monitored, *monitored.children(recursive=True)] if p.is_running()))
                except psutil.NoSuchProcess:
                    pass
                available = psutil.virtual_memory().available
                minimum = available if minimum is None else min(minimum, available)
                if peak > 3072*1024**2:
                    raise ValueError('Check exceeded its 3072 MiB process-tree budget.')
                if available < 256*1024**2:
                    raise ValueError('Check stopped at the 256 MiB available-memory floor.')
                if time.monotonic()-started > 600:
                    raise ValueError('Check exceeded its 600-second deadline.')
                time.sleep(.2)
        result['returncode'] = process.returncode
        if process.returncode:
            raise ValueError('Check command failed; retained stdout/stderr contain diagnostics.')
        if {str(p): digest(p) for p in sorted((root/'src/djai').glob('*.py'))} != code:
            raise ValueError('Source changed during the check.')
        if args.jam_alt_launcher:
            if time.monotonic()>=started+600:raise ValueError('Original grant return exceeded the deadline.')
            _verify_prepared(prepared)
        result.update(status='complete', source_inventory_unchanged=True,
                      stdout_sha256=digest(folder/'stdout.txt'), stderr_sha256=digest(folder/'stderr.txt'))
    except BaseException as error:
        result.update(status='failed', error=f'{type(error).__name__}: {error}')
    finally:
        if process is not None and process.poll() is None:
            try:
                owned = psutil.Process(process.pid)
                if owned.create_time() == birth:
                    descendants = [(p, p.create_time()) for p in owned.children(recursive=True)]
                    for child, child_birth in reversed(descendants):
                        try:
                            if child.create_time() == child_birth:child.kill()
                        except psutil.NoSuchProcess:pass
                    owned.kill()
            except psutil.NoSuchProcess:
                pass
            process.wait(timeout=15)
        result.update(elapsed_seconds=time.monotonic()-started if started else 0,
                      peak_process_tree_rss_mib=peak/1024**2,
                      minimum_sampled_available_memory_mib=minimum/1024**2 if minimum is not None else None)
        save();print(folder/'result.json')
    return 0 if result['status'] == 'complete' else 1


if __name__ == '__main__':
    raise SystemExit(main())
