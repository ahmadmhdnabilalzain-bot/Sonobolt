"""Fixed sealed-v3 full-PJS stem diagnostic under sampled project supervision."""
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import stat
import sys
import time
from types import SimpleNamespace
import uuid

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav'
SOURCE_PIN = {'bytes':1599172,'sha256':'55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa'}
SOURCE_NOTICE = SOURCE.parents[1]/'README.md'
SOURCE_NOTICE_PIN = {'bytes':2358,'sha256':'97ae7aa710f64565e90a3be5eaaab0cfb57912d655a37455743220cca01f0345'}
SOURCE_GEOMETRY = {'frames':531692,'sample_rate_hz':48000,'channels':1,
    'format_tag':1,'bits_per_sample':24,'expected_canonical_frames':488493}
MODEL_ROOT = ROOT/'.runtime/spleeter-4stems-verified'
RUNTIME_ROOT = ROOT/'.runtime/spleeter-runtime-v3'
V3_MANIFEST_PIN = {'bytes':3626674,'sha256':'8bfb4c58780a44352b81942b652be026849911f5662964ab1a58cb8d050e80be'}
OUTPUT_ROOT = ROOT/'benchmarks/spleeter-stem-only-evaluation-v3'
LIMITS = {'deadline_seconds':600,'process_tree_rss_mib':3072,'available_floor_mib':256}
_HELPERS = ROOT/'development/spleeter-optimized-connected-candidate'
_PINS = {
    'jobs.py':(29518,'8df2fc25c157747727fba1f34d357a625cf333cbb8a1c54f2f469e5589b9b695'),
    'runtime_candidate.py':(21682,'d50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef'),
    'external_contract.py':(5715,'edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2'),
    'isolated_backend.py':(17246,'754be056dc367ff52932d9382eabe5a7fba3b85c89647dee9fa983c988531d5d'),
    'isolated_worker.py':(29434,'8e12e3dad4c1d171cdf7b2c258d5af233470aed4fca3dc1faa2221e1c860ddf4'),
    'isolated_entry.py':(5950,'aef51eb19ab657608836e4191741d51e701a42681f8887fccb4b85fcf8d82c90'),
    'isolated_main.py':(1307,'5829559f455854d6e3686e7a4707979090afee907d957ac4853dc3548443b660'),
    'selection_verifier_candidate.py':(15507,'0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3')}


def _physical(path, directory=False):
    path=Path(os.path.abspath(path))
    for item in (path,*path.parents):
        info=item.lstat()
        if (stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x400
                or not (stat.S_ISDIR(info.st_mode) if item!=path or directory
                        else stat.S_ISREG(info.st_mode))):
            raise ValueError('Diagnostic authority must remain physical.')
    return path


def _identity(path, expected=None):
    path=_physical(path);before=path.stat()
    def stamp(info):return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns
    digest=hashlib.sha256();size=0
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno()))!=stamp(before):raise ValueError('Original opened file changed.')
        for raw in iter(lambda:stream.read(1024**2),b''):
            size+=len(raw)
            if size>before.st_size:raise ValueError('Original diagnostic file grew.')
            digest.update(raw)
        if stamp(os.fstat(stream.fileno()))!=stamp(before):raise ValueError('Opened diagnostic file changed.')
    row={'path':str(path),'bytes':size,'sha256':digest.hexdigest()}
    if (size!=before.st_size or stamp(_physical(path).stat())!=stamp(before)
            or expected is not None and any(row[k]!=expected[k] for k in ('bytes','sha256'))):
        raise ValueError('Diagnostic file differs from its original authority.')
    return row


def _pin(path):
    size,sha=_PINS[Path(path).name]
    return _identity(path,{'bytes':size,'sha256':sha})


def _protocol():
    return {'source':str(SOURCE),'source_pin':SOURCE_PIN,'notice':str(SOURCE_NOTICE),
        'notice_pin':SOURCE_NOTICE_PIN,'geometry':SOURCE_GEOMETRY,'model_root':str(MODEL_ROOT),
        'runtime_root':str(RUNTIME_ROOT),'manifest_pin':V3_MANIFEST_PIN,
        'output_root':str(OUTPUT_ROOT),'limits':LIMITS}


def _json(value):
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    if len(raw)>16*1024**2:raise ValueError('Diagnostic JSON exceeds the original16MiB bound.')
    return raw


def load_components():
    """Load only released code; numerical imports remain in the child."""
    rows=[_pin(_HELPERS/('jobs.py' if name=='jobs.py' else 'runtime/'+name)) for name in _PINS]
    def load(name,path):
        spec=importlib.util.spec_from_file_location(name,path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        return module
    backend=load('_stem_only_backend',_HELPERS/'runtime/isolated_backend.py')
    worker=load('_stem_only_worker',_HELPERS/'runtime/isolated_worker.py')
    jobs=load('djai._stem_only_jobs',_HELPERS/'jobs.py')
    for row in rows:_identity(row['path'],row)
    return SimpleNamespace(contract=backend._CONTRACT,backend=backend,worker=worker,jobs=jobs)


def _code(components):
    directory=Path(components.worker.__file__).parent
    rows=[_pin(Path(components.jobs.__file__))]
    rows.extend(_pin(directory/name) for name in _PINS if name!='jobs.py')
    for module in (components.contract,components.contract._EXTERNAL,components.backend):
        row=_pin(Path(module.__file__))
        if row not in rows:rows.append(row)
    return rows


def _cleanup(owned):
    errors=[]
    for path,original in reversed(owned):
        try:
            try:info=path.lstat()
            except FileNotFoundError:continue
            _physical(path)
            if (info.st_dev,info.st_ino)!=original:raise ValueError('Owned summary was replaced.')
            path.unlink()
        except BaseException as error:errors.append(error)
    return errors


def publish_summary(path, value, owned):
    """Exclusive data writer; capture ownership before observers can fail."""
    raw=json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    path=Path(path)
    with path.open('xb') as stream:
        details=os.fstat(stream.fileno())
        owned.append((path,(details.st_dev,details.st_ino)))
        stream.write(raw);stream.flush();os.fsync(stream.fileno())


def run_diagnostic(*, started, clock=time.monotonic, guard, stdout):
    """One original600s allowance including discovery, audits, child and output.

    Must use genuine original discovery and one parent context, then direct
    candidate jobs with _verifier. The independent child retains its own
    baseline. No reference, section, lyric or automatic branch is selected.
    """
    protocol_buffer=_json(_protocol());protocol=json.loads(protocol_buffer)
    driver=_identity(Path(__file__))
    if (isinstance(started,bool) or not isinstance(started,(int,float)) or not math.isfinite(started)
            or protocol['limits']!={'deadline_seconds':600,'process_tree_rss_mib':3072,'available_floor_mib':256}):
        raise ValueError('Use the fixed original600-second/3072MiB diagnostic allowance.')
    deadline=started+600
    def pure():
        now=clock()
        if isinstance(now,bool) or not isinstance(now,(int,float)) or not math.isfinite(now) or now<started:
            raise ValueError('Original monotonic clock is invalid.')
        if now>=deadline:raise TimeoutError('Original whole diagnostic deadline expired.')
        if _json(_protocol())!=protocol_buffer:raise ValueError('Original fixed protocol was rebased.')
        return deadline-now
    def boundary():
        pure();resources=guard()
        for key in ('available_mib','process_tree_mib'):
            value=resources.get(key)
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:
                raise ValueError('Original resource observation is invalid.')
        if resources['available_mib']<256 or resources['process_tree_mib']>3072:
            raise ValueError('Original memory floor or ceiling was exceeded.')
        return pure()
    owned=[];summary=None
    try:
        boundary()
        if protocol['manifest_pin'] is None:raise ValueError('Authentic v3 seal is unavailable.')
        source=_identity(protocol['source'],protocol['source_pin'])
        notice=_identity(protocol['notice'],protocol['notice_pin'])
        manifest=_identity(Path(protocol['runtime_root'])/'runtime-manifest.json',protocol['manifest_pin'])
        _identity(driver['path'],driver)
        components=load_components();contract=components.contract
        code=_code(components)
        fixed=[source,notice,manifest,driver,*code]
        geometry=components.worker.inspect_original_wav(source['path']);geometry.pop('samples')
        if (any(geometry.get(k)!=v for k,v in protocol['geometry'].items())
                or geometry['sha256']!=source['sha256'] or geometry['bytes']!=source['bytes']):
            raise ValueError('The complete original source geometry differs from the fixed protocol.')
        selected=contract.installed_selection(protocol['model_root'],protocol['runtime_root'])
        if selected is None:raise ValueError('The fixed installed model/runtime is unavailable.')
        selection_buffer=contract._json(selected)
        pure()
        verifier=components.backend.new_verifier(selected)
        verify=components.backend.bind_verifier(verifier,selected)
        original_assets={row['path']:row for row in json.loads(selection_buffer)['local_assets']}
        def audit(rows=()):
            unique={}
            for row in [*fixed,*rows]:
                item={key:row[key] for key in ('path','bytes','sha256')}
                if item['path'] in unique and unique[item['path']]!=item:
                    raise ValueError('Original diagnostic dependency authorities disagree.')
                unique[item['path']]=item
            # One full selected-asset proof belongs to this original verifier.
            # Retain each dependency reference but do not hash the same selected
            # asset again via a slower path in this same callback-free phase.
            for path,row in unique.items():
                if path in original_assets:
                    original={key:original_assets[path][key] for key in ('path','bytes','sha256')}
                    if row!=original:raise ValueError('Selected dependency expectation was rebased.')
                else:_identity(path,row)
            verify(selected)
            if contract._json(selected)!=selection_buffer:raise ValueError('Original selection was rebased.')
            pure()
        boundary();audit()
        root=Path(protocol['output_root']);existing=root
        while not existing.exists():existing=existing.parent
        _physical(existing,directory=True);root.mkdir(parents=True,exist_ok=True)
        _physical(root,directory=True)
        folder=root/('diagnostic-'+uuid.uuid4().hex);folder.mkdir()
        _physical(folder,directory=True);summary=folder/'results.json'
        result=components.jobs.run_isolated_worker(Path(source['path']),folder/'worker',
            selection=json.loads(selection_buffer),timeout_seconds=pure(),memory_mib=3072,_verifier=verifier)
        result_buffer=contract._json(result)
        saved,result_identity=contract._read(result['result_path'])
        if (contract._json(saved)!=result_buffer or result.get('status')!='complete'
                or result.get('source_geometry')!=geometry or result.get('source_sha256')!=source['sha256']
                or result.get('canonical_frames')!=geometry['expected_canonical_frames']
                or result.get('model')!=selected['model'] or result.get('runtime')!=selected['runtime']
                or result.get('configuration')!=contract.CONFIGURATION or result.get('outside_model_band')!='unknown'):
            raise ValueError('Returned complete separation differs from original authority.')
        artifact=Path(result_identity['path']);job_folder=_physical(artifact.parent,directory=True)
        if artifact.name!='separation.json' or not job_folder.is_relative_to(folder/'worker'):
            raise ValueError('Separation escaped this diagnostic worker folder.')
        supervision=result['supervision'];execution=result['isolated_execution']
        if (supervision.get('cleanup_complete') is not True or execution.get('source_geometry')!=geometry
                or execution.get('selection_sha256')!=hashlib.sha256(selection_buffer).hexdigest()
                or execution.get('policy_version')!='direct-installed-spleeter-v1'
                or execution.get('outside_model_band')!='unknown' or execution.get('separation_accuracy_verified') is not False):
            raise ValueError('Original supervised execution/cleanup authority is inconsistent.')
        request,request_identity=contract._read(job_folder/'job.json')
        status,status_identity=contract._read(job_folder/'job-status.json')
        raw_result_sha=contract._sha(supervision['worker_result_sha256_before_supervisor_fields'])
        if (request!={'selection':json.loads(selection_buffer),'configuration':contract.CONFIGURATION,
                'source':source['path'],'source_sha256':source['sha256'],'destination':str(job_folder)}
                or request_identity['sha256']!=supervision['request_sha256']
                or status.get('status')!='complete' or status.get('cleanup_complete') is not True
                or status.get('source_sha256')!=source['sha256']
                or status.get('request_sha256')!=request_identity['sha256']
                or status.get('result_sha256')!=result_identity['sha256']
                or status.get('worker_result_sha256_before_supervisor_fields')!=raw_result_sha):
            raise ValueError('Saved original request/status/result bindings disagree.')
        expected={row['path']:row['sha256'] for row in selected['local_assets']}
        expected[source['path']]=source['sha256']
        canonical=_physical(result['canonical_path'])
        if canonical!=job_folder/'canonical.wav':raise ValueError('Canonical derivative escaped.')
        expected[str(canonical)]=contract._sha(result['canonical_sha256'])
        stems=result['stems']
        if len(stems)!=4 or {row['name'] for row in stems}!=set(contract.NAMES):raise ValueError('Named stems differ.')
        for row in stems:
            path=_physical(row['path'])
            if (path!=job_folder/(row['name']+'.wav') or row['frames']!=geometry['expected_canonical_frames']
                    or row['channels']!=2 or row['sample_rate_hz']!=44100
                    or row['time_origin_seconds']!=0 or row['normalization_applied'] is not False):
                raise ValueError('Full-source stem geometry/gain differs.')
            expected[str(path)]=contract._sha(row['sha256'])
        dependencies=execution['dependencies']
        if (len(dependencies)!=len(expected) or {row['path']:row['sha256'] for row in dependencies}!=expected):
            raise ValueError('Derivative closure does not match exactly the original selected assets and audio.')
        rows={row['path']:dict(row) for row in [*dependencies,result_identity,request_identity,status_identity]}
        for path,sha in supervision['implementation_hashes'].items():
            row=_identity(path)
            if row['sha256']!=contract._sha(sha):raise ValueError('Original supervisor implementation changed.')
            if path in rows and rows[path]!=row:raise ValueError('Original dependency authorities disagree.')
            rows[path]=row
        closure_buffer=contract._json(list(rows.values()))
        boundary();audit(json.loads(closure_buffer))
        summary_value={'status':'complete_technical_execution_only','source_identity':source,
            'source_geometry':geometry,'source_notice':notice,'limits':protocol['limits'],
            'original_deadline_monotonic':deadline,'summary_path':str(summary),
            'separation':json.loads(result_buffer),'outside_model_band':'unknown',
            'separation_accuracy_verified':False,
            'limitations':['Direct stem execution only; no section, lyric or musical accuracy acceptance.',
                'Original model upper-band loss and stem leakage remain unvalidated.',
                'File identities do not attest loaded Python instructions or all operating-system libraries.']}
        intended=contract._json(summary_value)
        publish_summary(summary,json.loads(intended),owned)
        def final():
            boundary();audit(json.loads(closure_buffer))
            saved,identity=contract._read(summary)
            if contract._json(saved)!=intended:raise ValueError('Saved summary differs from its original intended bytes.')
            _identity(summary,identity);pure()
        final()
        stdout.write(intended.decode('utf-8')+'\n');stdout.flush()
        final()
        return json.loads(intended)
    except BaseException as primary:
        for secondary in _cleanup(owned):primary.add_note('Owned summary cleanup failed: '+str(secondary))
        if summary is not None:
            failed_owned=[]
            try:
                publish_summary(summary,{'status':'failed','error':{'type':type(primary).__name__,
                    'message':str(primary)[:2000]},'separation_accuracy_verified':False},failed_owned)
            except BaseException as secondary:
                for cleanup in _cleanup(failed_owned):primary.add_note('Failed summary cleanup failed: '+str(cleanup))
                primary.add_note('Failed summary publication also failed: '+str(secondary))
        raise


PRIMARY_ROOT = ROOT/'.venv'
PRIMARY_CODE_ROOT = ROOT/'src/djai'
SEALED_V3_PIN = {'bytes':3626674,'sha256':'8bfb4c58780a44352b81942b652be026849911f5662964ab1a58cb8d050e80be'}
BOOTSTRAP_RECEIPTS = {
    str(ROOT/path):{'bytes':size,'sha256':sha} for path,size,sha in (
        ('.runtime/spleeter-runtime-v3/runtime-manifest.json',3626674,'8bfb4c58780a44352b81942b652be026849911f5662964ab1a58cb8d050e80be'),
        ('.runtime/spleeter-setup-v3/runtime-inventory.json',8424,'b07f264902075601eda61840d5a4b254e39e032664a068b618dbc5f7c04d01d2'),
        ('.runtime/spleeter-setup-v3/external-assets.json',556922,'fca8b28133d6074e3a4d9066636ebf3bcbf9d5d038fa9f69ad16707b81a3a964'),
        ('.runtime/spleeter-setup-v3/clone-receipt.json',3410685,'9dd1e7e889a8c04b82e81532cf6931582920367f271938b028f555a1f56d4088'),
        ('.runtime/spleeter-setup-v3/original-runtime-v2-manifest.json',3626548,'daebf3f9cfc8579ceeba38e01994f38bc38a6165f022e8a2e5786fd600e8a975'),
        ('.runtime/spleeter-runtime-v2/runtime-manifest.json',3626548,'daebf3f9cfc8579ceeba38e01994f38bc38a6165f022e8a2e5786fd600e8a975'),
        ('.runtime/spleeter-4stems-verified/install-manifest.json',2097,'e1cfe9a42409c38fa1824e7cf6621828729fd1acac681144a67d64b7ffa34402'))}


def process_identity(pid):
    """Bounded kernel PID, parent and birth observation; never infer from a name."""
    if type(pid) is not int or pid<=0:raise ValueError('Original process PID is invalid.')
    with Path(f'/proc/{pid}/stat').open('rb') as stream:raw=stream.read(8193)
    if len(raw)>8192:raise ValueError('Kernel process observation exceeds its bound.')
    text=raw.decode('utf-8');end=text.rfind(')')
    if end<0 or int(text.split(' ',1)[0])!=pid:
        raise ValueError('Kernel process identity is malformed.')
    fields=text[end+2:].split()
    return {'pid':pid,'ppid':int(fields[1]),'birth_ticks':int(fields[19])}


def guard_owner():
    """Find the actual fixed guard in this process's bounded ancestor chain."""
    guard_path=ROOT/'scripts/run_guarded_check.py'
    current=process_identity(os.getpid())
    for _ in range(64):
        if current['ppid']<=1:break
        current=process_identity(current['ppid'])
        with Path(f"/proc/{current['pid']}/cmdline").open('rb') as stream:raw=stream.read(65537)
        if len(raw)>65536:raise ValueError('Parent command observation exceeds its bound.')
        cwd=Path(f"/proc/{current['pid']}/cwd").resolve()
        for part in raw.split(b'\0'):
            argument=Path(os.fsdecode(part))
            if argument.name!='run_guarded_check.py':continue
            path=argument if argument.is_absolute() else cwd/argument
            if Path(os.path.abspath(path))!=guard_path:continue
            code=_identity(path)
            if process_identity(current['pid'])!=current:
                raise RuntimeError('Original guard changed during discovery.')
            return current,code
    raise RuntimeError('An actual enclosing project resource guard is required.')


def resource_observation():
    """Sample this process and currently visible descendants; no OS containment."""
    import psutil
    parent=psutil.Process(os.getpid());birth=parent.create_time();rss=0
    for process in [parent,*parent.children(recursive=True)]:
        try:
            original=process.create_time();observed=process.memory_info().rss
            if process.create_time()!=original:raise RuntimeError('Observed resource PID was reused.')
            rss+=observed
        except psutil.NoSuchProcess:
            if process.pid==parent.pid:raise
    if parent.create_time()!=birth:raise RuntimeError('Original diagnostic process changed.')
    return {'available_mib':psutil.virtual_memory().available/1024**2,
            'process_tree_mib':rss/1024**2}


def main():
    # The single allowance starts before guard discovery, hashing or imports.
    clock=time.monotonic;started=clock()
    if (sys.argv[1:]!=['--run'] or sys.platform!='linux' or not sys.dont_write_bytecode):
        raise ValueError('Fixed protocol requires primary Linux Python -B --run.')
    if Path(sys.prefix)!=PRIMARY_ROOT:raise ValueError('Original primary prefix is required.')
    if not math.isfinite(started):raise ValueError('Original monotonic start is invalid.')
    deadline=started+600
    def pure():
        now=clock()
        if not math.isfinite(now) or now<started:raise ValueError('Original monotonic clock is invalid.')
        if now>=deadline:raise TimeoutError('Original whole bootstrap deadline expired.')
    def configuration():
        return _json({'protocol':_protocol(),'root':str(ROOT),'primary':str(PRIMARY_ROOT),
            'code_root':str(PRIMARY_CODE_ROOT),'seal':SEALED_V3_PIN,'receipts':BOOTSTRAP_RECEIPTS,
            'helpers':str(_HELPERS),'helper_pins':_PINS})
    def code_paths():
        root=_physical(PRIMARY_CODE_ROOT,directory=True);paths=[]
        for path in sorted(root.rglob('*')):
            details=path.lstat()
            _physical(path,directory=stat.S_ISDIR(details.st_mode))
            if stat.S_ISREG(details.st_mode) and path.suffix=='.py':paths.append(str(path))
        if not paths:raise ValueError('Original primary code inventory is empty.')
        return paths
    original_configuration=configuration()
    if V3_MANIFEST_PIN!=SEALED_V3_PIN:raise ValueError('Original authentic v3 seal differs.')
    manifest_path=str(RUNTIME_ROOT/'runtime-manifest.json')
    if (manifest_path not in BOOTSTRAP_RECEIPTS or any(
            BOOTSTRAP_RECEIPTS[manifest_path][key]!=SEALED_V3_PIN[key] for key in ('bytes','sha256'))):
        raise ValueError('Original runtime receipt is missing from bootstrap authority.')
    # Capture private immutable expectations BEFORE any process/resource observer.
    entry=_identity(Path(__file__))
    guard_code=_identity(ROOT/'scripts/run_guarded_check.py')
    receipts=[_identity(path,row) for path,row in json.loads(_json(BOOTSTRAP_RECEIPTS)).items()]
    members=code_paths();code=[_identity(path) for path in members]
    authority_buffer=_json([entry,guard_code,*receipts,*code])
    pure()
    owner,observed_guard=guard_owner()
    owner_buffer=_json(owner)
    if observed_guard!=guard_code:raise ValueError('Discovered guard code differs from original authority.')
    def audit():
        pure()
        if configuration()!=original_configuration:
            raise ValueError('Original bootstrap protocol or receipt expectations were rebased.')
        original_owner=json.loads(owner_buffer)
        if process_identity(original_owner['pid'])!=original_owner:
            raise RuntimeError('Original guard process identity changed.')
        if code_paths()!=members:raise ValueError('Original primary code membership changed.')
        for row in json.loads(authority_buffer):_identity(row['path'],row)
        if configuration()!=original_configuration:
            raise ValueError('Original bootstrap authority changed during its audit.')
        pure()
    # Guard discovery is observable; reject any earlier change before components load.
    audit()
    def guard():
        pure();resources=resource_observation();audit()
        return resources
    # All observers, including the one after stdout.flush, precede the runner's
    # existing final full selected/source/derivative proof. No observer follows it.
    run_diagnostic(started=started,clock=clock,guard=guard,stdout=sys.stdout)
    pure()
    return 0


if __name__ == '__main__':
    main()
