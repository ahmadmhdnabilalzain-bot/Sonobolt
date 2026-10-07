"""Two unchanged installed-selection audits; no model or numerical imports.

Fixed sealed v2 paths and identities. Run only with -B --run under the existing
project guard. JSON is emitted to the guard-owned stdout after both full passes;
this probe creates no files, changes no environment and offers no seal shortcut.
"""
import cProfile
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pstats
import stat
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT/'.runtime/spleeter-runtime-v2'
MODEL = ROOT/'.runtime/spleeter-4stems-verified'
SETUP = ROOT/'.runtime/spleeter-setup-v2'
PINS = {
    RUNTIME/'runtime-manifest.json': (3626548,'daebf3f9cfc8579ceeba38e01994f38bc38a6165f022e8a2e5786fd600e8a975'),
    MODEL/'install-manifest.json': (2097,'e1cfe9a42409c38fa1824e7cf6621828729fd1acac681144a67d64b7ffa34402'),
    SETUP/'clone-receipt.json': (3409949,'7fd516374e5ccca2dab7c2aaa672729b9366397cd5c16d64c4f7ecb430cf0acc'),
    SETUP/'external-assets.json': (556922,'9b4d157581374efc437eedc1a4fff0f5d362f9f3f5b38d3900444d7139ac6603'),
    RUNTIME/'runtime_candidate.py': (21682,'d50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef'),
    RUNTIME/'external_contract.py': (5715,'edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2'),
}
CORE = {'numpy':'1.24.3','scipy':'1.15.3','spleeter':'2.4.2',
        'tensorflow':'2.12.1','tensorflow-io-gcs-filesystem':'0.32.0'}
NUMERICAL_ROOTS = {'numpy','scipy','tensorflow','spleeter','torch','jax','jaxlib'}
LIMITS = {'deadline_seconds':600,'process_tree_rss_mib':3072}


def identity(path, expected=None):
    """Bound only small authority files; full assets use the original verifier."""
    path = Path(os.path.abspath(path))
    def physical():
        if path.resolve() != path:
            raise ValueError('Probe authority must be physical.')
        for item in (path,*path.parents):
            info = item.lstat()
            if (stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x400
                    or not (stat.S_ISREG(info.st_mode) if item==path else stat.S_ISDIR(info.st_mode))):
                raise ValueError('Probe authority or ancestor is not physical.')
        return path.stat()
    def stamp(info):
        return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns
    before = physical()
    if before.st_size > 16*1024**2:
        raise ValueError('Probe authority exceeds its fixed small-file bound.')
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Probe authority changed before reading.')
        raw = stream.read(16*1024**2+1)
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Probe authority changed during reading.')
    digest = hashlib.sha256(raw).hexdigest()
    if (stamp(physical()) != stamp(before) or len(raw) != before.st_size
            or expected is not None and (len(raw),digest) != expected):
        raise ValueError('Original probe authority identity differs.')
    return {'path':str(path),'bytes':len(raw),'sha256':digest}


def process_identity(pid):
    text = Path(f'/proc/{pid}/stat').read_text()
    fields = text[text.rfind(')')+2:].split()
    return {'pid':pid,'ppid':int(fields[1]),'birth_ticks':int(fields[19])}


def enclosing_guard():
    guard_path = ROOT/'scripts/run_guarded_check.py'
    current = process_identity(os.getpid())
    for _ in range(64):
        if current['ppid'] <= 1:
            break
        current = process_identity(current['ppid'])
        command = Path(f"/proc/{current['pid']}/cmdline").read_bytes().split(b'\0')
        cwd = Path(f"/proc/{current['pid']}/cwd").resolve()
        for raw in command:
            part = os.fsdecode(raw)
            if Path(part).name == 'run_guarded_check.py':
                candidate = Path(part) if Path(part).is_absolute() else cwd/part
                if candidate.resolve() == guard_path:
                    return current,identity(guard_path)
    raise RuntimeError('Actual project guard ancestor is required.')


def main():
    if sys.argv[1:] != ['--run'] or sys.platform != 'linux' or not sys.dont_write_bytecode:
        raise ValueError('Use the fixed Linux -B --run probe under the project guard.')
    started = time.monotonic()
    owner,guard_code = enclosing_guard()
    script = identity(Path(__file__))
    originals = [identity(path,wanted) for path,wanted in PINS.items()]
    before_modules = set(sys.modules)

    def check_boundary():
        if time.monotonic()-started >= 600:
            raise TimeoutError('Original whole-probe deadline expired.')
        if process_identity(owner['pid']) != owner:
            raise RuntimeError('Original enclosing guard process changed.')
        if any(name.split('.')[0] in NUMERICAL_ROOTS for name in sys.modules):
            raise ValueError('Audit-only probe imported a numerical/model runtime.')

    check_boundary()
    spec = importlib.util.spec_from_file_location('_original_v2_audit_measurement',RUNTIME/'runtime_candidate.py')
    contract = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contract)
    for row in originals:
        identity(row['path'],(row['bytes'],row['sha256']))
    check_boundary()

    def measured(label, function):
        check_boundary()
        profiler = cProfile.Profile()
        phase_start = time.monotonic()
        profiler.enable()
        try:
            value = function()
        finally:
            profiler.disable()
        elapsed = time.monotonic()-phase_start
        check_boundary()
        rows = []
        for (filename,line,name),(primitive,calls,self_time,cumulative,_) in pstats.Stats(profiler).stats.items():
            rows.append({'file':filename,'line':line,'function':name,
                         'primitive_calls':primitive,'calls':calls,
                         'self_seconds':self_time,'cumulative_seconds':cumulative})
        focused = [row for row in rows if row['file'] in
                   {str(RUNTIME/'runtime_candidate.py'),str(RUNTIME/'external_contract.py')}]
        return value,{'phase':label,'wall_seconds':elapsed,
                      'contract_functions':sorted(focused,key=lambda row:(row['file'],row['line'])),
                      'top_self_time':sorted(rows,key=lambda row:row['self_seconds'],reverse=True)[:15]}

    selection,first = measured('original_installed_selection',lambda:contract.installed_selection(MODEL,RUNTIME))
    if (selection is None or selection['model_root'] != str(MODEL)
            or selection['runtime_root'] != str(RUNTIME)
            or any(selection['runtime']['packages'].get(name) != version for name,version in CORE.items())):
        raise ValueError('Probe did not obtain the pinned original CPU selection.')
    original_selection = contract._json(selection)
    _,second = measured('original_assert_frozen',lambda:contract.assert_frozen(selection))
    if contract._json(selection) != original_selection:
        raise ValueError('Original selection buffer changed during its repeated audit.')
    # The second call has rehashed every original selected dependency and checked
    # exact selection equality. No injected callback or third-party code follows.
    for row in [script,guard_code,*originals]:
        identity(row['path'],(row['bytes'],row['sha256']))
    runtime = selection['runtime']
    prefix_rows = runtime['files']
    external_rows = runtime.get('external_assets',[])
    report = {'schema':'djai.spleeter-original-audit-measurement.v1',
        'status':'complete_audit_measurement_only','limits':LIMITS,
        'model_root':str(MODEL),'runtime_root':str(RUNTIME),
        'source_identities':[script,guard_code,*originals],
        'runtime_packages':runtime['packages'],
        'selection_sha256':hashlib.sha256(original_selection).hexdigest(),
        'selection_bytes':len(original_selection),'original_selection_unchanged':True,
        'prefix_files':len(prefix_rows),'prefix_bytes':sum(row['bytes'] for row in prefix_rows.values()),
        'external_files':len(external_rows),'external_bytes':sum(row['bytes'] for row in external_rows),
        'local_asset_rows':len(selection['local_assets']),
        'passes':[first,second],
        'new_module_roots':sorted({name.split('.')[0] for name in set(sys.modules)-before_modules}),
        'elapsed_seconds':time.monotonic()-started,
        'limitations':['cProfile adds overhead; measured times are profiled audit cost, not unprofiled model startup or inference time.',
            'A second pass may benefit from filesystem caches; this does not measure physical disk I/O.',
            'Cumulative function times overlap and must not be summed.',
            'No numerical import, source decode, provider, graph, model prediction or audio publication is executed.',
            'Original full-byte and physical-inventory audits are unchanged; this is not a performance repair.',
            'File identities do not attest loaded instructions; the outer guard must freeze this probe before launch.',
            'External dependency scope remains the original explicitly reviewed files, not exhaustive OS/loader closure.']}
    raw = json.dumps(report,sort_keys=True,ensure_ascii=False,allow_nan=False)
    check_boundary()
    print(raw,flush=True)
    # Preserve the same original deadline even if the guard-owned stdout blocks.
    check_boundary()


if __name__ == '__main__':
    main()
