"""Fixed read-only, unprofiled original/ordered-metadata lifecycle measurement.

Three wall-clock phases: original discovery, genuine candidate baseline, repeat.
No model, numerical import, recording decode, file write or environment change.
Use -B --run only under the existing project 600-second/3072-MiB outer guard.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RUNTIME = ROOT/'.runtime/spleeter-runtime-v2'
MODEL = ROOT/'.runtime/spleeter-4stems-verified'
PROBE_PIN = (9538,'a149c8f096ce8e7fb4b9a7112a012d5bf9408710126ad73965661a1ac1deb657')
VERIFIER_PIN = (15507,'0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3')
LIMITS = {'deadline_seconds':600,'process_tree_rss_mib':3072}


def bootstrap_identity(path, expected=None):
    """Bind the existing small probe before reusing its reviewed file helpers."""
    path = Path(os.path.abspath(path))
    def physical():
        if path.resolve()!=path:
            raise ValueError('Lifecycle bootstrap path is aliased.')
        for item in (path,*path.parents):
            details=item.lstat()
            if (stat.S_ISLNK(details.st_mode) or getattr(details,'st_file_attributes',0)&0x400
                    or not (stat.S_ISREG(details.st_mode) if item==path else stat.S_ISDIR(details.st_mode))):
                raise ValueError('Lifecycle bootstrap authority is not physical.')
        return path.stat()
    def stamp(details):
        return details.st_dev,details.st_ino,details.st_size,details.st_mtime_ns,details.st_ctime_ns
    before=physical()
    if not 0<=before.st_size<=16*1024**2:
        raise ValueError('Lifecycle bootstrap authority exceeds its fixed small-file bound.')
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno()))!=stamp(before):
            raise ValueError('Lifecycle bootstrap authority changed before reading.')
        raw=stream.read(16*1024**2+1)
        if stamp(os.fstat(stream.fileno()))!=stamp(before):
            raise ValueError('Lifecycle bootstrap authority changed during reading.')
    digest=hashlib.sha256(raw).hexdigest()
    if (len(raw)!=before.st_size or stamp(physical())!=stamp(before)
            or expected is not None and (len(raw),digest)!=expected):
        raise ValueError('Lifecycle bootstrap authority differs from original bytes.')
    return {'path':str(path),'bytes':len(raw),'sha256':digest}


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def measure(state):
    if sys.argv[1:]!=['--run'] or sys.platform!='linux' or not sys.dont_write_bytecode:
        raise ValueError('Use exactly Linux -B --run under the original project guard.')
    started=state['started']
    import resource
    script=bootstrap_identity(Path(__file__))
    probe_source=bootstrap_identity(ROOT/'development/spleeter-performance-candidate/measure_audits.py',PROBE_PIN)
    probe=load('_original_reviewed_audit_probe',Path(probe_source['path']))
    identity,process_identity=probe.identity,probe.process_identity
    owner,guard_source=probe.enclosing_guard()
    owner_buffer=json.dumps(owner,sort_keys=True,allow_nan=False)
    if probe.ROOT!=ROOT or probe.RUNTIME!=RUNTIME or probe.MODEL!=MODEL:
        raise ValueError('Original probe roots differ from the fixed lifecycle protocol.')
    state['phase']='original_fixed_authorities'
    originals=[script,probe_source,guard_source,
               *[identity(path,wanted)for path,wanted in probe.PINS.items()],
               identity(HERE/'selection_verifier_candidate.py',VERIFIER_PIN)]
    forbidden=frozenset(probe.NUMERICAL_ROOTS)
    required_packages=dict(probe.CORE)
    before_modules=set(sys.modules)
    selection=None
    original_selection=None

    def boundary():
        if time.monotonic()-started>=600:
            raise TimeoutError('Original whole lifecycle-probe allowance expired.')
        if json.dumps(process_identity(owner['pid']),sort_keys=True,allow_nan=False)!=owner_buffer:
            raise RuntimeError('Original lifecycle guard process changed.')
        if any(name.split('.')[0]in forbidden for name in sys.modules):
            raise ValueError('Lifecycle measurement imported a numerical/model runtime.')
        if sys.getprofile() is not None or sys.gettrace() is not None:
            raise ValueError('Unprofiled measurement cannot retain a profiler or trace hook.')

    def fixed_authorities():
        # The original immutable buffer is never reconstructed from new files.
        if original_selection is not None and contract._json(selection)!=original_selection:
            raise ValueError('Original selection expectations changed during lifecycle measurement.')
        for row in originals:
            identity(row['path'],(row['bytes'],row['sha256']))
        boundary()

    boundary()
    # Every fixed original receipt/helper and the candidate are pinned first.
    contract=load('_lifecycle_original_runtime',RUNTIME/'runtime_candidate.py')
    candidate=load('_lifecycle_reviewed_verifier',HERE/'selection_verifier_candidate.py')
    fixed_authorities()
    def measured(label,function):
        state['phase']=label+'/preflight'
        fixed_authorities()
        phase_start=time.monotonic()
        state['phase']=label
        state['phase_started']=phase_start
        answer=function()
        elapsed=time.monotonic()-phase_start
        row={'phase':label,'wall_seconds':elapsed}
        state['completed_phases'].append(row)
        state['phase']=label+'/postflight'
        fixed_authorities()
        return answer,row

    selection,discovery=measured('original_installed_selection',lambda:contract.installed_selection(MODEL,RUNTIME))
    if (selection is None or selection['model_root']!=str(MODEL)
            or selection['runtime_root']!=str(RUNTIME)
            or any(selection['runtime']['packages'].get(name)!=version for name,version in required_packages.items())):
        raise ValueError('Discovery did not return the pinned original CPU installation.')
    original_selection=contract._json(selection)
    verifier,baseline=measured('candidate_genuine_full_baseline',
        lambda:candidate.FrozenSelectionVerifier(selection,contract=contract))
    _,repeat=measured('metadata_original_bytes_repeat',lambda:verifier.assert_frozen(selection))
    state['phase']='report_preparation'
    fixed_authorities()
    runtime=selection['runtime']
    report={'schema':'djai.spleeter-metadata-verifier-unprofiled.v1',
        'status':'complete_metadata_lifecycle_measurement_only','limits':LIMITS,
        'model_root':str(MODEL),'runtime_root':str(RUNTIME),
        'source_identities':originals,'runtime_packages':runtime['packages'],
        'selection_sha256':hashlib.sha256(original_selection).hexdigest(),
        'selection_bytes':len(original_selection),'original_selection_unchanged':True,
        'prefix_files':len(runtime['files']),
        'prefix_bytes':sum(row['bytes']for row in runtime['files'].values()),
        'external_files':len(runtime.get('external_assets',[])),
        'external_bytes':sum(row['bytes']for row in runtime.get('external_assets',[])),
        'local_asset_rows':len(selection['local_assets']),
        'passes':[discovery,baseline,repeat],
        'resources':{'process_peak_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
                     'scope':'Linux process peak through report preparation; actual whole-run process-tree RSS and elapsed time belong to the outer guard.'},
        'new_module_roots':sorted({name.split('.')[0]for name in set(sys.modules)-before_modules}),
        'elapsed_before_publication_seconds':time.monotonic()-started,
        'acceptance':'Require successful stdout flush, subsequent fixed-pin/selection-buffer/deadline checks, exit zero and enclosing guard success.',
        'limitations':['No profiler or trace hook runs; these are three actual wall-clock verifier lifecycle measurements, not inference or physical disk I/O.',
            'Baseline still performs genuine original full schema/tree/hash verification; the ordered metadata and descriptor repeat freshly observes metadata and reads all original asset bytes without cached file contents.',
            'Caches and system load may affect the phases; no function-call count or cumulative/self-time attribution is collected.',
            'No numerical import, original recording decode, model/provider/graph call, file write or environment mutation is performed.',
            'After stdout flush, fixed code/receipt pins, original in-memory selection and deadline are checked; this is not a fourth full selected-asset byte pass.',
            'File-source identity does not attest all loaded instructions or immutable in-memory callable identities; outer launch must bind this development source.',
            'Original declared external-file scope is not an exhaustive OS/loader dependency graph.',
            'A complete measurement does not establish full PJS inference or connected model publication within the original whole-job budget.']}
    raw=json.dumps(report,sort_keys=True,ensure_ascii=False,allow_nan=False)
    fixed_authorities()
    state['phase']='stdout_publication'
    sys.stdout.write(raw+'\n')
    sys.stdout.flush()
    state['phase']='terminal_small_authority_checks'
    fixed_authorities()
    state['phase']='complete'
    return 0


def main():
    state={'phase':'bootstrap','started':time.monotonic(),'completed_phases':[]}
    try:
        return measure(state)
    except BaseException as primary:
        # A failure record never grants asset/publication acceptance. A process
        # killed by the outer guard may be unable to emit any terminal record.
        failure={'schema':'djai.spleeter-metadata-verifier-unprofiled.v1',
            'status':'failed_measurement_only','phase':state['phase'],
            'completed_phases':state['completed_phases'],
            'elapsed_seconds':time.monotonic()-state['started'],
            'error_type':type(primary).__name__,'error':str(primary)[:2000],
            'acceptance':'Rejected; partial timings do not establish a successful asset audit.'}
        try:
            sys.stdout.write(json.dumps(failure,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n')
            sys.stdout.flush()
        except BaseException as publication:
            if hasattr(primary,'add_note'):
                primary.add_note('Failure diagnostic stdout unavailable: '+str(publication))
        raise


if __name__=='__main__':
    raise SystemExit(main())
