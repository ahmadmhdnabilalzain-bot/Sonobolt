"""Linux existing-guard entry; refuses standalone use. No annotation input."""
import hashlib
import importlib.machinery
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def _origin(path):
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Pre-import origin must be absolute and physical.')
    ancestors = []
    for item in reversed(path.parents):
        info = item.lstat()
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise ValueError('Pre-import origin ancestor is aliased.')
        ancestors.append((str(item),info.st_dev,info.st_ino))
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or not 0 <= info.st_size <= 2*1024**3):
        raise ValueError('Pre-import origin must be a bounded single-link file.')
    return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns),tuple(ancestors)


def _prove_file(row, *, read_json=False):
    if (set(row) != {'path','bytes','sha256'} or type(row['bytes']) is not int
            or not 0 <= row['bytes'] <= 2*1024**3
            or not isinstance(row['sha256'],str) or len(row['sha256']) != 64
            or any(c not in '0123456789abcdef' for c in row['sha256'])):
        raise ValueError('Malformed reviewed pre-import identity.')
    path = Path(row['path']); before = _origin(path)
    if before[0][2] != row['bytes'] or (read_json and row['bytes'] > 16*1024**2):
        raise ValueError('Pre-import byte count exceeds the original bounded identity.')
    size = 0; sha = hashlib.sha256(); blocks = []
    with path.open('rb') as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev,opened.st_ino,opened.st_size,opened.st_mtime_ns,opened.st_ctime_ns) != before[0]:
            raise ValueError('Opened pre-import descriptor differs.')
        while True:
            block = stream.read(min(1024**2,row['bytes']-size+1))
            if not block: break
            size += len(block)
            if size > row['bytes']: raise ValueError('Pre-import origin grew.')
            sha.update(block)
            if read_json: blocks.append(block)
        after = os.fstat(stream.fileno())
        if (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns) != before[0]:
            raise ValueError('Pre-import descriptor changed.')
    if size != row['bytes'] or sha.hexdigest() != row['sha256'] or _origin(path) != before:
        raise ValueError('Reviewed pre-import original bytes changed: '+row['path'])
    return before,b''.join(blocks)


def _admit_inventory():
    """Full reviewed byte admission before psutil or any project import."""
    protocol_path = HERE/'PROTOCOL.json'; original = _origin(protocol_path)
    if original[0][2] > 1024**2: raise ValueError('Protocol exceeds its small metadata bound.')
    with protocol_path.open('rb') as stream: raw = stream.read(original[0][2]+1)
    if len(raw) != original[0][2] or _origin(protocol_path) != original:
        raise ValueError('Original protocol changed while read.')
    protocol_row = {'path':str(protocol_path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    protocol = json.loads(raw,parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    if (protocol.get('status') != 'ready_after_reviewed_prerequisites'
            or protocol.get('schema_version') != 'retained-word-decision-comparison-v1'
            or protocol.get('limits') != {'seconds':600,'memory_mib':3072,'available_floor_mib':256}):
        raise ValueError('Root-reviewed runtime admission is pending.')
    receipt_row = protocol['reviewed_runtime_observation']
    receipt_stamp, receipt_raw = _prove_file(receipt_row,read_json=True)
    receipt = json.loads(receipt_raw,parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    rows = protocol['code_and_runtime_files']
    if (receipt.get('schema') != 'retained-word-runtime-observation-v1'
            or receipt.get('status') != 'metadata_collected_not_admitted'
            or rows != receipt.get('code_and_runtime_files')
            or set(receipt.get('packages',{})) != {'numpy','scipy','soundfile','cffi','pycparser','psutil'}
            or not isinstance(rows,list) or not 0 < len(rows) <= 10000):
        raise ValueError('Exact selected runtime receipt/membership differs.')
    source_members = tuple(sorted(str(path) for path in (ROOT/'src/djai').glob('*.py')))
    family = ROOT/'development/observed-word-unknown-coverage-candidate'
    if protocol.get('final_planner_family') != str(family.relative_to(ROOT)):
        raise ValueError('Final earned executable family differs.')
    required = set(source_members)
    required.update(str(path) for path in (Path(sys.executable).resolve(),HERE/'entry_candidate.py',
        HERE/'driver_candidate.py',HERE/'inspect_runtime_metadata.py',ROOT/'scripts/run_guarded_check.py',
        ROOT/'development/observed-word-planner-candidate/originals/set_planner.py',
        family/'set_planner.py',family/'mix_job.py',family/'cut_boundaries.py',family/'word_execution.py'))
    for role in ('ffmpeg','ffprobe'):
        local = ROOT/'.runtime/ffmpeg'/role
        located = str(local) if local.exists() else shutil.which(role)
        if not located: raise ValueError('Actual native origin is missing.')
        actual = str(Path(located).resolve()); required.add(actual)
        if receipt['runtime_roles'][role]['path'] != actual:
            raise ValueError('Reviewed native locator differs.')
    if receipt['runtime_roles']['python']['path'] != str(Path(sys.executable).resolve()):
        raise ValueError('Reviewed interpreter origin differs.')
    names = [row['path'] for row in rows]
    if len(set(names)) != len(names) or not required.issubset(names):
        raise ValueError('Complete reviewed pre-import source/runtime inventory is missing.')
    if set(receipt.get('selected_distribution_members',{})) != set(receipt['packages']):
        raise ValueError('All six selected distribution memberships are required.')
    for row in receipt['runtime_roles'].values():
        if row not in rows: raise ValueError('Reviewed native role bytes differ from the inventory.')
    for members in receipt['selected_distribution_members'].values():
        if not set(members).issubset(names): raise ValueError('Declared selected package membership is missing.')
    fingerprints = receipt.get('fingerprint_metadata',{})
    expected_fingerprints = {'numpy','scipy','librosa','soundfile','torch','torchaudio',
        'beat-this','openai-whisper','tiktoken','faster-whisper','ctranslate2','tokenizers',
        'all-in-one-infer','madmom-infer','demucs-infer','omegaconf','onnxruntime','soxr'}
    if set(fingerprints) != expected_fingerprints:
        raise ValueError('All18 original cache fingerprint metadata states are required.')
    for expected in fingerprints.values():
        if expected['status'] == 'present':
            if expected['metadata'] not in rows or expected['metadata']['bytes'] > 1024**2:
                raise ValueError('Original fingerprint METADATA byte authority is missing.')
        elif expected != {'status':'missing','version':None,'metadata':None}:
            raise ValueError('Malformed original fingerprint missing state.')
    fingerprint_buffer = json.dumps(fingerprints,sort_keys=True,separators=(',',':'))

    def fingerprint_origins():
        # Read only stdlib distribution metadata, never import model packages.
        for name, expected in json.loads(fingerprint_buffer).items():
            try:
                distribution = importlib.metadata.distribution(name)
            except importlib.metadata.PackageNotFoundError:
                if expected['status'] != 'missing': raise ValueError('Original fingerprint package disappeared.')
                continue
            if expected['status'] != 'present' or distribution.version != expected['version']:
                raise ValueError('Original fingerprint version/missing state changed.')
            members = [member for member in (distribution.files or ())
                       if str(member).endswith('.dist-info/METADATA')]
            if (len(members) != 1 or str(Path(os.path.normpath(distribution.locate_file(members[0]))))
                    != expected['metadata']['path']):
                raise ValueError('Original fingerprint METADATA origin changed.')
    # PathFinder inspects root import geometry without executing package code.
    # Do not let an ambient/project shadow module replace a reviewed package.
    for name in ('numpy','scipy','soundfile','cffi','pycparser','psutil','_cffi_backend'):
        spec = importlib.machinery.PathFinder.find_spec(name,sys.path)
        if spec is None or spec.origin not in names:
            raise ValueError('Actual selected package import origin is not reviewed: '+name)
    project_spec = importlib.machinery.PathFinder.find_spec('djai',sys.path)
    if project_spec is None or project_spec.origin != str(ROOT/'src/djai/__init__.py'):
        raise ValueError('Actual project root import origin differs from reviewed source.')
    # Capture immutable expected rows before any package/project code executes.
    frozen_rows = tuple((row['path'],row['bytes'],row['sha256'],_prove_file(row)[0]) for row in rows)
    fingerprint_origins()

    def recheck():
        if tuple(sorted(str(path) for path in (ROOT/'src/djai').glob('*.py'))) != source_members:
            raise ValueError('Original pre-import source membership changed.')
        if _prove_file(protocol_row)[0] != original or _prove_file(receipt_row)[0] != receipt_stamp:
            raise ValueError('Original protocol/runtime receipt changed during imports.')
        fingerprint_origins()
        for path,size,sha,stamp in frozen_rows:
            if _prove_file({'path':path,'bytes':size,'sha256':sha})[0] != stamp:
                raise ValueError('Original reviewed origin changed during imports.')

    return recheck


def _process(pid):
    text = Path(f'/proc/{pid}/stat').read_text()
    fields = text[text.rfind(')')+2:].split()
    return {'pid':pid, 'ppid':int(fields[1]), 'birth_ticks':int(fields[19])}


def _guard_hash(path):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_nlink != 1 or not 0 < info.st_size <= 1024**2):
        raise ValueError('Guard source must be its bounded original regular file.')
    stamp = (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
    with path.open('rb') as stream:
        raw = stream.read(info.st_size+1)
    after = path.lstat()
    if (len(raw) != info.st_size or
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns) != stamp):
        raise ValueError('Guard source changed during bounded admission.')
    return hashlib.sha256(raw).hexdigest()


def main():
    if sys.argv[1:] != ['--run'] or sys.platform != 'linux' or not sys.dont_write_bytecode:
        raise ValueError('Require Linux -B --run within the original existing project guard.')
    guard_code = ROOT/'scripts/run_guarded_check.py'
    owner = _process(os.getpid())
    for _ in range(64):
        if owner['ppid'] <= 1:
            raise ValueError('No genuine enclosing project guard ancestor.')
        owner = _process(owner['ppid'])
        cwd = Path(f"/proc/{owner['pid']}/cwd").resolve()
        command = Path(f"/proc/{owner['pid']}/cmdline").read_bytes().split(b'\0')
        resolved = [Path(os.fsdecode(token)) if Path(os.fsdecode(token)).is_absolute()
                    else cwd/Path(os.fsdecode(token)) for token in command if token]
        if guard_code in resolved:
            break
    else:
        raise ValueError('No genuine enclosing project guard within the ancestor bound.')
    stdout = Path(os.readlink('/proc/self/fd/1'))
    if (stdout.resolve() != stdout or stdout.name != 'stdout.txt'
            or not stdout.parent.name.startswith('guarded-')
            or stdout.parent.parent != ROOT/'.runtime/verification'):
        raise ValueError('Require the actual project guard-owned stdout path.')
    details = os.fstat(1); original_fd = (details.st_dev,details.st_ino,details.st_mode,details.st_nlink)
    if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1:
        raise ValueError('Original guard stdout must be one regular physical file.')
    held = False
    for path in Path(f"/proc/{owner['pid']}/fd").iterdir():
        try:
            if Path(os.readlink(path)) == stdout:
                info = path.stat()
                held = (info.st_ino,info.st_dev) == (details.st_ino,details.st_dev)
                if held:
                    break
        except FileNotFoundError:
            continue  # An unrelated transient parent descriptor closed.
    if not held:
        raise ValueError('Enclosing guard does not hold this actual stdout descriptor.')
    # Conservative original clock: the guard process predates its own launch.
    # Includes guard setup/headroom time; never grants a fresh post-import 600s.
    monotonic = time.monotonic
    clock_before_uptime = monotonic()
    uptime = float(Path('/proc/uptime').read_text().split()[0])
    started = clock_before_uptime - (uptime-owner['birth_ticks']/os.sysconf('SC_CLK_TCK'))
    deadline = started+600.
    guard_sha = _guard_hash(guard_code)

    def boundary():
        if monotonic() >= deadline or _process(owner['pid']) != owner:
            raise ValueError('Original guard process or conservative whole-job deadline changed.')
        current = os.fstat(1); physical = stdout.lstat()
        if ((current.st_dev,current.st_ino,current.st_mode,current.st_nlink) != original_fd
                or (physical.st_dev,physical.st_ino,physical.st_mode,physical.st_nlink) != original_fd):
            raise ValueError('Original stdout path/descriptor authority changed.')
        state_path = stdout.parent/'result.json'
        with state_path.open('rb') as stream:
            raw = stream.read(1024**2+1)
        if len(raw) > 1024**2:
            raise ValueError('Existing guard state exceeds its small admission budget.')
        state = json.loads(raw)
        expected = [sys.executable,'-B',str(HERE/'entry_candidate.py'),'--run']
        # The command is intentionally fixed and absolute for reproducibility.
        if (state.get('status') != 'running' or state.get('command') != expected
                or state.get('output_directory') != str(stdout.parent)
                or state.get('limits') != {'process_tree_mib':3072,'available_floor_mib':256,
                    'deadline_seconds':600,'minimum_launch_mib':1536}):
            raise ValueError('Existing guard command/resources/output scope differs.')
        if _guard_hash(guard_code) != guard_sha:
            raise ValueError('Original enclosing guard source changed.')

    boundary()
    recheck_inventory = _admit_inventory()
    boundary()
    import psutil
    root = psutil.Process(); birth = root.create_time()

    def supervised():
        boundary()
        current = psutil.Process(root.pid)
        if current.create_time() != birth:
            raise ValueError('Original diagnostic process identity changed.')
        observed = [current,*current.children(recursive=True)]
        if (sum(p.memory_info().rss for p in observed if p.is_running()) > 3072*1024**2
                or psutil.virtual_memory().available < 256*1024**2):
            raise ValueError('Original diagnostic memory/floor policy breached.')
        boundary()

    from djai.mix_execution import ExecutionContext
    context = ExecutionContext(started_monotonic=started, deadline_monotonic=deadline,
        supervisor_guard=supervised, clock=monotonic, memory_mib=3072, available_floor_mib=256)
    spec = importlib.util.spec_from_file_location('_retained_word_comparison',HERE/'driver_candidate.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    # Explicit second full byte pass after imports, inside the same original
    # deadline. The driver subsequently retains these same expected identities.
    boundary()
    recheck_inventory()
    boundary()
    result = module.run_comparison(execution_context=context)
    # No stdout or arbitrary callbacks after driver's final full-byte proof.
    return 0 if result['status'] in ('complete_technical_diagnostic','unsupported') else 1


if __name__ == '__main__':
    raise SystemExit(main())
