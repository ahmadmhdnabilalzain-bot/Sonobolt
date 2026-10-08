"""Fixed full-PJS publisher-path CPU diagnostic; no production promotion.

Run the sealed v2 interpreter with -B --run under the original project guard.
The original provider and full dependency audits are retained. This bypasses
only unrelated backend-adapter repeated audits, not original asset authority.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import stat
import sys
import time
from types import BuiltinFunctionType, ModuleType
import uuid

_NATIVE_MONOTONIC = time.monotonic

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT/'.runtime/spleeter-runtime-v2'
MODEL = ROOT/'.runtime/spleeter-4stems-verified'
SETUP = ROOT/'.runtime/spleeter-setup-v2'
SOURCE = ROOT/'benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav'
SOURCE_PIN = (1599172,'55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa')
PROBE = ROOT/'development/spleeter-performance-candidate/measure_audits.py'
PROBE_PIN = (9538,'a149c8f096ce8e7fb4b9a7112a012d5bf9408710126ad73965661a1ac1deb657')
PINS = {
    RUNTIME/'runtime-manifest.json': (3626548,'daebf3f9cfc8579ceeba38e01994f38bc38a6165f022e8a2e5786fd600e8a975'),
    MODEL/'install-manifest.json': (2097,'e1cfe9a42409c38fa1824e7cf6621828729fd1acac681144a67d64b7ffa34402'),
    SETUP/'clone-receipt.json': (3409949,'7fd516374e5ccca2dab7c2aaa672729b9366397cd5c16d64c4f7ecb430cf0acc'),
    SETUP/'external-assets.json': (556922,'9b4d157581374efc437eedc1a4fff0f5d362f9f3f5b38d3900444d7139ac6603'),
    RUNTIME/'runtime_candidate.py': (21682,'d50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef'),
    RUNTIME/'external_contract.py': (5715,'edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2'),
    RUNTIME/'isolated_worker.py': (22525,'a4fedccc3814cd4cd70c823c22a5135daae95383c8b46a1a3eaed524da403596'),
    RUNTIME/'isolated_backend.py': (13281,'43b7ab1a989bd076b27df6187f47182bd6de4a43263ee932946f15c859ab08fd'),
    RUNTIME/'4stems.json': (800,'4d8d79ae8eb14524c4b05b348ce07971149286d702c00a83257ed40cfd55a663'),
}
CORE = {'numpy':'1.24.3','scipy':'1.15.3','spleeter':'2.4.2',
        'tensorflow':'2.12.1','tensorflow-io-gcs-filesystem':'0.32.0'}
ENV = {'CUDA_VISIBLE_DEVICES':'-1','OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2',
       'OPENBLAS_NUM_THREADS':'2','TF_NUM_INTRAOP_THREADS':'2','TF_NUM_INTEROP_THREADS':'2',
       'PYTHONDONTWRITEBYTECODE':'1'}
NAMES = ('drums','bass','other','vocals')
FRAMES, RATE = 488493, 44100


def identity(path, expected=None):
    """Stream exact bytes, retaining physical file/ancestor identities."""
    path = Path(os.path.abspath(path))
    def physical():
        if path.resolve() != path:
            raise ValueError('Diagnostic authority must be physical.')
        parents = []
        for item in (path,*path.parents):
            info = item.lstat()
            if (stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x400
                    or not (stat.S_ISREG(info.st_mode) if item==path else stat.S_ISDIR(info.st_mode))
                    or item==path and info.st_nlink != 1):
                raise ValueError('Authority is linked, multiply named or not regular.')
            parents.append((str(item),info.st_dev,info.st_ino))
        info = path.stat()
        return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns),parents
    before,ancestors = physical()
    if expected is not None and before[2] != expected[0]:
        raise ValueError('Original authority byte count differs.')
    digest, size = hashlib.sha256(),0
    with path.open('rb') as stream:
        info = os.fstat(stream.fileno())
        if (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns) != before:
            raise ValueError('Authority changed before its read.')
        while True:
            block = stream.read(min(1024**2,before[2]-size+1))
            if not block: break
            size += len(block)
            if size > before[2]: raise ValueError('Authority grew during its bounded read.')
            digest.update(block)
        info = os.fstat(stream.fileno())
        if (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns) != before:
            raise ValueError('Authority changed during its read.')
    sha = digest.hexdigest()
    if (physical() != (before,ancestors) or size != before[2]
            or expected is not None and (size,sha) != expected):
        raise ValueError('Original physical/byte authority differs.')
    return {'path':str(path),'bytes':size,'sha256':sha,'physical':list(before),
            'ancestors':[list(row) for row in ancestors[1:]]}


def load(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    started = time.monotonic()
    if sys.argv[1:] != ['--run'] or sys.platform != 'linux' or not sys.dont_write_bytecode:
        raise ValueError('Require Linux sealed-v2 -B --run within the original guard.')
    if sys.prefix != str(RUNTIME) or sys.executable != str(RUNTIME/'bin/python'):
        raise ValueError('Require the exact sealed-v2 interpreter/prefix.')
    if any(name.split('.')[0] in {'numpy','scipy','tensorflow','spleeter'} for name in sys.modules):
        raise ValueError('CPU environment must be set before numerical imports.')
    own_code = [identity(path) for path in sorted(Path(__file__).parent.glob('*')) if path.is_file()]
    own_tree = {row['path'] for row in own_code}
    original_pins = [identity(path,pin) for path,pin in {PROBE:PROBE_PIN,**PINS,SOURCE:SOURCE_PIN}.items()]
    probe = load('_direct_original_guard_probe',PROBE)
    owner,guard_code = probe.enclosing_guard()
    guard_stdout=Path(os.readlink('/proc/self/fd/1'))
    if (guard_stdout.name!='stdout.txt' or not guard_stdout.parent.name.startswith('guarded-')
            or guard_stdout.parent.parent!=ROOT/'.runtime/verification'
            or guard_stdout.resolve()!=guard_stdout):
        raise ValueError('FD1 must originate from the actual project guard stdout file.')
    stdout_details=guard_stdout.lstat()
    fd_details=os.fstat(1)
    if (not stat.S_ISREG(stdout_details.st_mode) or stdout_details.st_nlink!=1
            or (fd_details.st_dev,fd_details.st_ino)!=(stdout_details.st_dev,stdout_details.st_ino)):
        raise ValueError('Actual guard stdout physical/descriptor binding differs.')
    guard_retains_stdout=False
    for path in Path(f"/proc/{owner['pid']}/fd").iterdir():
        try: target=Path(os.readlink(path))
        except FileNotFoundError: continue  # An unrelated transient FD closed.
        if target==guard_stdout:
            details=path.stat()
            if (details.st_dev,details.st_ino)==(fd_details.st_dev,fd_details.st_ino):
                guard_retains_stdout=True;break
    if not guard_retains_stdout:
        raise ValueError('Original guard does not retain this stdout file descriptor.')
    original_pins.append(identity(guard_code['path'],(guard_code['bytes'],guard_code['sha256'])))
    owner_buffer = json.dumps(owner,sort_keys=True)
    def boundary():
        if time.monotonic()-started >= 600:
            raise TimeoutError('Original whole600-second diagnostic deadline expired.')
        current_stdout=os.fstat(1)
        original_stdout=(fd_details.st_dev,fd_details.st_ino,fd_details.st_mode,fd_details.st_nlink)
        if (current_stdout.st_dev,current_stdout.st_ino,current_stdout.st_mode,
                current_stdout.st_nlink)!=original_stdout:
            raise ValueError('Original main guard stdout FD authority changed.')
        if json.dumps(probe.process_identity(owner['pid']),sort_keys=True) != owner_buffer:
            raise ValueError('Original enclosing guard identity changed.')
        current_stdout=os.fstat(1)
        original_path=guard_stdout.lstat()
        if ((current_stdout.st_dev,current_stdout.st_ino,current_stdout.st_mode,
                current_stdout.st_nlink)!=original_stdout or
                (original_path.st_dev,original_path.st_ino,original_path.st_mode,
                 original_path.st_nlink)!=original_stdout):
            raise ValueError('Original guard stdout path/FD authority changed during boundary.')
    def pins():
        boundary()
        if {str(p) for p in Path(__file__).parent.iterdir()} != own_tree:
            raise ValueError('Original diagnostic source tree changed.')
        for row in [*original_pins,*own_code]:
            if identity(row['path'],(row['bytes'],row['sha256'])) != row:
                raise ValueError('Original physical/code/source/notice authority changed.')
    contract = load('_direct_original_v2_contract',RUNTIME/'runtime_candidate.py')
    worker = load('_direct_original_v2_geometry',RUNTIME/'isolated_worker.py')
    writer = load('_direct_original_v2_writer',RUNTIME/'isolated_backend.py')
    pins()
    phases = []
    def measured(name,call):
        boundary()
        print(json.dumps({'schema':'djai.spleeter-direct-phase.v1','phase':name,'status':'starting',
                          'elapsed_seconds':time.monotonic()-started},sort_keys=True),flush=True)
        before=time.monotonic();value=call()
        row={'phase':name,'seconds':time.monotonic()-before};phases.append(row)
        print(json.dumps({'schema':'djai.spleeter-direct-phase.v1',**row,'status':'returned',
                          'elapsed_seconds':time.monotonic()-started},sort_keys=True),flush=True)
        boundary()
        return value
    selection = measured('original_full_installed_selection',lambda:contract.installed_selection(MODEL,RUNTIME))
    if selection is None or any(selection['runtime']['packages'].get(k)!=v for k,v in CORE.items()):
        raise ValueError('Exact original installed CPU runtime unavailable.')
    selection_buffer = contract._json(selection)
    selected_assets = {row['path']:row for row in selection['local_assets']}
    selected_assets.update({row['path']:row for row in [*original_pins,*own_code]})
    native_origins, module_origins, registry_non_module_entries = {},{},{}
    def observed_origins():
        # Observed origins are a bounded subset of the original closed inventory;
        # this is not discovery of every possible OS/loader dependency.
        for name,module in list(sys.modules.items()):
            if not isinstance(module,ModuleType):
                registry_non_module_entries[name]={
                    'status':'non_module_registry_entry_unknown',
                    'type':type(module).__module__+'.'+type(module).__qualname__}
                continue
            # Read the base module dictionary without invoking LazyLoader hooks.
            location = ModuleType.__getattribute__(module,'__dict__').get('__file__')
            if not location: continue
            path = str(Path(os.path.abspath(location)))
            row = selected_assets.get(path)
            if row is None: raise ValueError('Imported module is outside original closed authorities: '+name)
            module_origins[name] = {'path':path,'bytes':row['bytes'],'sha256':row['sha256']}
        mapped=set()
        for line in Path('/proc/self/maps').read_text().splitlines():
            fields=line.split(None,5)
            if len(fields)!=6 or not fields[5].startswith('/') or '.so' not in Path(fields[5]).name:
                continue
            mapped.add(fields[5])
        for path in sorted(mapped):
            row=selected_assets.get(path)
            if row is None: raise ValueError('Mapped native library is outside original closed authorities: '+path)
            observed=identity(path,(row['bytes'],row['sha256']))
            if path in native_origins and observed!=native_origins[path]:
                raise ValueError('Original mapped native-library physical identity changed.')
            native_origins[path]=observed
        boundary()
    output_parent = ROOT/'benchmarks/spleeter-direct-diagnostic'
    if not os.path.lexists(output_parent): output_parent.mkdir()
    contract._path(output_parent,directory=True)
    folder=output_parent/('evaluation-'+uuid.uuid4().hex);folder.mkdir()
    info=folder.stat();folder_owner=(info.st_dev,info.st_ino)
    folder_ancestors=[(path,path.stat().st_dev,path.stat().st_ino) for path in folder.parents]
    owned=[];restore=None;separator=None;environment={};cleanup_notes=[]
    report={'schema':'djai.spleeter-direct-diagnostic.v1','status':'running',
            'source':str(SOURCE),'separation_accuracy_verified':False,'outside_model_band':'unknown',
            'limits':{'deadline_seconds':600,'process_tree_rss_mib':3072,'available_floor_mib':256},
            'license':'CC BY-SA 4.0','attribution':'PJS corpus ver1.1; Junya Koguchi and Shinnosuke Takamichi',
            'publisher':'https://sites.google.com/site/shinnosuketakamichi/research-topics/pjs_corpus',
            'guard_stdout':{'path':str(guard_stdout),'fd':1,'device':fd_details.st_dev,
                            'inode':fd_details.st_ino}}
    def owned_directory():
        details=contract._path(folder,directory=True).stat()
        if (details.st_dev,details.st_ino)!=folder_owner: raise ValueError('Owned diagnostic directory changed.')
        for path,device,inode in folder_ancestors:
            details=contract._path(path,directory=True).stat()
            if (details.st_dev,details.st_ino)!=(device,inode): raise ValueError('Owned output ancestor changed.')
    def reserve(name):
        owned_directory();path=folder/name
        with path.open('xb') as stream:
            details=os.fstat(stream.fileno());owned.append((path,(details.st_dev,details.st_ino)))
        return path
    journal=reserve('journal.json')
    def save_journal(value):
        owned_directory();entry=next(row for row in reversed(owned) if row[0]==journal)
        details=contract._path(journal).stat()
        if (details.st_dev,details.st_ino)!=entry[1]: raise ValueError('Owned journal was replaced.')
        raw=contract._json(value)
        with journal.open('r+b') as stream:
            details=os.fstat(stream.fileno())
            if (details.st_dev,details.st_ino)!=entry[1]: raise ValueError('Journal changed before writing.')
            stream.write(raw);stream.truncate()
        observed=identity(journal)
        if observed['sha256']!=hashlib.sha256(raw).hexdigest(): raise ValueError('Journal publication changed.')
        return observed
    try:
        save_journal(report)
        def decode():
            value=worker.inspect_original_wav(SOURCE)
            if any(value.get(k)!=v for k,v in {'frames':531692,'sample_rate_hz':48000,'channels':1,
                    'format_tag':1,'bits_per_sample':24,'expected_canonical_frames':FRAMES}.items()):
                raise ValueError('Original full PJS geometry differs.')
            return value
        authority=measured('original_full_pcm24_decode',decode)
        environment={name:os.environ.get(name) for name in ENV};os.environ.update(ENV)
        def numerical_imports():
            import numpy as np
            import scipy.signal as signal
            import tensorflow as tf
            from importlib.metadata import version
            for name,wanted in selection['runtime']['packages'].items():
                if version(name)!=wanted: raise ValueError('Original installed package version changed: '+name)
            tf.config.set_visible_devices([],'GPU')
            tf.config.threading.set_intra_op_parallelism_threads(2)
            tf.config.threading.set_inter_op_parallelism_threads(2)
            import spleeter.model.provider as provider_module
            import spleeter.separator as separator_module
            if separator_module.ModelProvider is not provider_module.ModelProvider:
                raise ValueError('Publisher restore routes differ.')
            return np,signal,tf,provider_module,separator_module
        np,signal,tf,provider_module,separator_module=measured('genuine_numerical_import_and_cpu2',numerical_imports)
        observed_origins()
        def cpu():
            boundary()
            if (tf.config.get_visible_devices('GPU')
                    or tf.config.threading.get_intra_op_parallelism_threads()!=2
                    or tf.config.threading.get_inter_op_parallelism_threads()!=2
                    or any(os.environ.get(k)!=v for k,v in ENV.items())):
                raise ValueError('Actual CPU2/no-visible-GPU policy changed.')
        cpu()
        native=np.asarray(authority.pop('samples'),dtype=np.float64)
        stereo=np.repeat(native,2,axis=1);stereo.setflags(write=False)
        stereo_oracle=hashlib.sha256(stereo.tobytes()).hexdigest()
        def canonicalize():
            # Same original rational full-source DSP:147/160, float64, axis0,
            # padtype=line, untouched duplicated mono; actual FLOAT rounding.
            result=signal.resample_poly(stereo,147,160,axis=0,padtype='line')
            if result.shape!=(FRAMES,2) or not np.isfinite(result).all():
                raise ValueError('Canonical full-source geometry/finite samples differ.')
            result=result.astype(np.float32)
            if not np.isfinite(result).all(): raise ValueError('FLOAT rounding overflowed.')
            result.setflags(write=False);return result
        canonical=measured('genuine_147_160_full_source_resample',canonicalize)
        if hashlib.sha256(stereo.tobytes()).hexdigest()!=stereo_oracle:
            raise ValueError('Resampler changed its complete source sample oracle.')
        # Numerical inputs have independent byte oracles and are readonly.
        canonical_oracle=hashlib.sha256(canonical.tobytes()).hexdigest()
        def emit(name,samples):
            path=reserve(name+'.wav');owner_row=owned[-1]
            oracle=hashlib.sha256(samples.tobytes()).hexdigest()
            writer.write_reserved_float(path,samples,RATE)
            details=contract._path(path).stat()
            if (details.st_dev,details.st_ino)!=owner_row[1] or hashlib.sha256(samples.tobytes()).hexdigest()!=oracle:
                raise ValueError('Writer replaced owned output or mutated original samples.')
            decoded=worker.inspect_original_wav(path)
            if any(decoded[k]!=v for k,v in {'frames':FRAMES,'channels':2,'sample_rate_hz':RATE,
                    'bits_per_sample':32,'format_tag':3}.items()):
                raise ValueError('Actual emitted FLOAT geometry differs.')
            actual=np.asarray(decoded.pop('samples'),dtype=np.float32)
            if not np.array_equal(actual,samples): raise ValueError('Actual FLOAT bytes change original gain/values.')
            actual.setflags(write=False)
            return {'name':name,'identity':identity(path),'frames':FRAMES,'channels':2,
                    'sample_rate_hz':RATE,'time_origin_seconds':0,'sample_peak':float(np.max(np.abs(actual))),
                    'normalization_applied':False},actual
        canonical_record,actual=measured('canonical_float_publication',lambda:emit('canonical',canonical))
        if not np.array_equal(actual,canonical): raise ValueError('Canonical FLOAT oracle changed.')
        del native,actual
        provider=contract.InstalledOnlyProvider(deepcopy(selection))
        cls=provider_module.ModelProvider;original=vars(cls).get('default')
        if not isinstance(original,classmethod): raise ValueError('Original provider factory descriptor differs.')
        replacement=classmethod(lambda ignored:provider);setattr(cls,'default',replacement)
        def restore_owned():
            if vars(cls).get('default') is not replacement:
                raise ValueError('Provider factory ownership changed; refusing foreign overwrite.')
            setattr(cls,'default',original)
        restore=restore_owned
        def handshake():
            cpu()
            if (vars(cls).get('default') is not replacement or cls.default() is not provider
                    or contract._json(provider.selection)!=selection_buffer):
                raise ValueError('Original provider/selection authority changed.')
        handshake()
        separator=separator_module.Separator(str(RUNTIME/'4stems.json'),MWF=False,multiprocess=False)
        if separator._pool is not None or separator._MWF is not False or separator._sample_rate!=RATE:
            raise ValueError('Publisher separator did not retain no-pool/fixed-rate/no-MWF policy.')
        predicted=measured('genuine_publisher_separate_including_original_provider_audit',
                           lambda:separator.separate(canonical,audio_descriptor=str(SOURCE)))
        handshake()
        if (hashlib.sha256(canonical.tobytes()).hexdigest()!=canonical_oracle
                or hashlib.sha256(stereo.tobytes()).hexdigest()!=stereo_oracle):
            raise ValueError('Numerical callback mutated complete source/canonical oracles.')
        if not isinstance(predicted,dict) or set(predicted)!=set(NAMES):
            raise ValueError('Publisher did not return exactly four named stems.')
        predictions={}
        for name in NAMES:
            value=np.asarray(predicted[name])
            if value.shape!=(FRAMES,2) or value.dtype.kind!='f' or not np.isfinite(value).all():
                raise ValueError('Publisher prediction geometry/type/finite values differ: '+name)
            value=value.astype(np.float32,copy=True)
            if not np.isfinite(value).all(): raise ValueError('Prediction FLOAT rounding overflowed.')
            value.setflags(write=False);predictions[name]=value
        del predicted
        callback,restore=restore,None;callback()
        if getattr(separator,'_session',None) is not None:
            separator._session.close();separator._session=None
        observed_origins()
        stems=[];summed=np.zeros((FRAMES,2),dtype=np.float64)
        for name in NAMES:
            row,actual=measured(name+'_float_publication',lambda name=name:emit(name,predictions[name]))
            summed+=actual;stems.append(row)
        reference=canonical.astype(np.float64)
        power=float(np.sum(reference*reference));error=float(np.sum((summed-reference)**2))
        residual=math.sqrt(error/power) if power else None
        if residual is not None and not math.isfinite(residual): raise ValueError('Residual is nonfinite.')
        for name,value in environment.items():
            if value is None: os.environ.pop(name,None)
            else: os.environ[name]=value
        environment={}
        report.update(status='running_pending_final_closure',
            source_identity=identity(SOURCE,SOURCE_PIN),source_geometry=authority,canonical=canonical_record,
            stems=stems,model=selection['model'],runtime_manifest_identity=next(
                row for row in original_pins if row['path']==str(RUNTIME/'runtime-manifest.json')),
            packages=selection['runtime']['packages'],selection_sha256=hashlib.sha256(selection_buffer).hexdigest(),
            selected_asset_count=len(selection['local_assets']),module_origins=module_origins,
            native_origins=list(native_origins.values()),registry_non_module_entries=registry_non_module_entries,
            cpu={'threads':2,'visible_gpu_devices':[],
                'tensorflow_compiled_with_cuda':bool(tf.test.is_built_with_cuda()),
                'scope':'CPU/no visible GPU execution policy; compiled CUDA capability is not execution.'},
            model_band_hz=11025,reconstruction_relative_rms=residual,
            reconstruction_status='measured' if power else 'unavailable_zero_reference_energy',
            phases=phases,guard=owner,owned_output_directory=str(folder),provider_factory_restored=True,
            limitations=['One reused Japanese solo singing recording; training overlap unknown.',
                'Four named stems are model estimates, without reference-stem or instrument-accuracy validation.',
                'Upper-band content remains unknown; residual does not prove full-band conservation.',
                'This direct publisher diagnostic does not promote production or replace connected v3.',
                'Original full selected-asset audits remain; observed native origins are not all possible OS dependencies.',
                'Outer guard supplies whole-process observed resource enforcement; no separate child-supervisor acceptance.'])
        save_journal(report)
        measured('original_final_full_assert_frozen',lambda:contract.assert_frozen(selection))
        # Retain genuine native functions and the real guard stream inode before
        # the final journal/stdout callbacks. No callback can rebase this tuple.
        boundary()
        native_write,native_fstat,native_clock=os.write,os.fstat,_NATIVE_MONOTONIC
        if any(type(function)is not BuiltinFunctionType for function in
               (native_write,native_fstat,native_clock)) or (
                native_write.__module__,native_write.__name__,native_fstat.__module__,
                native_fstat.__name__,native_clock.__module__,native_clock.__name__)!=(
                'posix','write','posix','fstat','time','monotonic'):
            raise ValueError('Terminal stream primitives must be genuine native builtins.')
        captured_stdout=native_fstat(1)
        stdout_owner=(captured_stdout.st_dev,captured_stdout.st_ino,
                      captured_stdout.st_mode,captured_stdout.st_nlink)
        actual_stdout=native_fstat(sys.stdout.fileno())
        if (not stat.S_ISREG(captured_stdout.st_mode)
                or (actual_stdout.st_dev,actual_stdout.st_ino)!=stdout_owner[:2]):
            raise ValueError('Ordinary and native terminal output must retain the same owned stream.')
        # Retain the remaining ORIGINAL whole-job allowance before callbacks.
        # Converting it to a native deadline does not restart the budget.
        native_deadline=native_clock()+(600-(time.monotonic()-started))
        if contract._json(selection)!=selection_buffer or contract._json(provider.selection)!=selection_buffer:
            raise ValueError('Original installed selection changed at final closure.')
        pins();observed_origins()
        for row in [canonical_record,*stems]:
            value=row['identity']
            if identity(value['path'],(value['bytes'],value['sha256']))!=value:
                raise ValueError('Original derivative identity changed at final closure.')
        owned_directory()
        if {path.name for path in folder.iterdir()}!={'journal.json','canonical.wav',*[name+'.wav' for name in NAMES]}:
            raise ValueError('Owned output tree gained unknown members.')
        report['status']='complete_direct_publisher_technical_execution_only'
        report['phases']=phases;report['elapsed_before_publication_seconds']=time.monotonic()-started
        report['final_full_selected_asset_audit_completed']=True
        final=save_journal(report)
        pins()
        print(json.dumps({'status':report['status'],'result_identity':final},sort_keys=True),flush=True)
        # No numerical/provider/writer callbacks occur after the full closure.
        pins();identity(journal,(final['bytes'],final['sha256']))
        for row in [canonical_record,*stems]:
            value=row['identity']
            if identity(value['path'],(value['bytes'],value['sha256']))!=value:
                raise ValueError('Original derivative changed during terminal output.')
        owned_directory()
        if {path.name for path in folder.iterdir()}!={'journal.json','canonical.wav',*[name+'.wav' for name in NAMES]}:
            raise ValueError('Owned output tree changed during terminal output.')
        boundary()
        # This additional original full-byte fence follows every ordinary
        # journal writer and print/flush callback. measured() is deliberately not
        # used: its after-call print would reopen the publication mutation gap.
        print(json.dumps({'schema':'djai.spleeter-direct-phase.v1',
            'phase':'original_terminal_full_assert_frozen','status':'starting',
            'elapsed_seconds':native_clock()-started},sort_keys=True),flush=True)
        terminal_started=native_clock()
        contract.assert_frozen(selection)
        if contract._json(selection)!=selection_buffer or contract._json(provider.selection)!=selection_buffer:
            raise ValueError('Original installed selection changed at terminal full closure.')
        pins()
        for row in [canonical_record,*stems]:
            value=row['identity']
            if identity(value['path'],(value['bytes'],value['sha256']))!=value:
                raise ValueError('Original derivative changed at terminal full closure.')
        identity(journal,(final['bytes'],final['sha256']))
        owned_directory()
        if {path.name for path in folder.iterdir()}!={'journal.json','canonical.wav',*[name+'.wav' for name in NAMES]}:
            raise ValueError('Owned output tree changed at terminal full closure.')
        boundary()
        terminal_seconds=native_clock()-terminal_started
        # Only captured builtin syscalls target the retained stdout FD after
        # closure. No Python writer/flush/numerical/provider callback is invoked.
        footer=(b'{"schema":"djai.spleeter-direct-phase.v1",'
                b'"phase":"original_terminal_full_assert_frozen",'
                b'"status":"terminal_complete","seconds":'
                +str(terminal_seconds).encode('ascii')+b'}\n')
        if len(footer)>1024:raise ValueError('Native terminal phase record exceeds its bound.')
        offset=0
        while offset<len(footer):
            current=native_fstat(1)
            if (current.st_dev,current.st_ino,current.st_mode,current.st_nlink)!=stdout_owner:
                raise ValueError('Original terminal stdout descriptor ownership changed.')
            if native_clock()>=native_deadline:raise TimeoutError('Whole diagnostic deadline expired at terminal emission.')
            written=native_write(1,footer[offset:])
            if written<=0:raise OSError('Terminal native phase emission made no progress.')
            offset+=written
        current=native_fstat(1)
        if (current.st_dev,current.st_ino,current.st_mode,current.st_nlink)!=stdout_owner:
            raise ValueError('Original stdout descriptor changed during native terminal emission.')
        if native_clock()>=native_deadline:raise TimeoutError('Whole diagnostic deadline expired after terminal emission.')
    except BaseException as primary:
        # Retract the owned journal independently BEFORE any fallible failure
        # writer. A failed failure journal cannot leave the complete old bytes.
        may_journal=True
        try:
            owned_directory()
            if os.path.lexists(journal):
                owner_file=next(row[1] for row in reversed(owned) if row[0]==journal)
                details=contract._path(journal).stat()
                if (details.st_dev,details.st_ino)!=owner_file or details.st_nlink!=1:
                    raise ValueError('Original journal ownership changed; foreign retraction refused.')
                journal.unlink()
            owned[:]=[row for row in owned if row[0]!=journal]
        except BaseException as secondary:
            may_journal=False;cleanup_notes.append('Independent journal retraction: '+str(secondary))
        if restore is not None:
            try: restore()
            except BaseException as secondary: cleanup_notes.append('Provider restoration: '+str(secondary))
        if separator is not None and getattr(separator,'_session',None) is not None:
            try: separator._session.close();separator._session=None
            except BaseException as secondary: cleanup_notes.append('Owned session closure: '+str(secondary))
        for path,owner_file in reversed(owned):
            if path==journal: continue
            try:
                owned_directory()
                if not os.path.lexists(path): continue
                details=contract._path(path).stat()
                if (details.st_dev,details.st_ino)!=owner_file: raise ValueError('Foreign replacement retained.')
                path.unlink()
            except BaseException as secondary: cleanup_notes.append(str(path)+': '+str(secondary))
        try:
            owned_directory()
            remaining={path.name for path in folder.iterdir()}-{'journal.json'}
            if remaining: cleanup_notes.append('Retained residual output members: '+repr(sorted(remaining)))
        except BaseException as secondary: cleanup_notes.append('Residual tree observation: '+str(secondary))
        report.update(status='failed',error_type=type(primary).__name__,error=str(primary)[:2000],
            phases=phases,elapsed_seconds=time.monotonic()-started,cleanup_notes=cleanup_notes,
            owned_numeric_cleanup_complete=not cleanup_notes)
        if may_journal:
            try:
                owned_directory()
                with journal.open('xb')as output:
                    details=os.fstat(output.fileno());owned.append((journal,(details.st_dev,details.st_ino)))
                save_journal(report)
            except BaseException as secondary: cleanup_notes.append('Failure journal: '+str(secondary))
        for note in cleanup_notes:
            if hasattr(primary,'add_note'): primary.add_note(note)
        raise
    finally:
        for name,value in environment.items():
            if value is None: os.environ.pop(name,None)
            else: os.environ[name]=value


if __name__=='__main__':
    main()
