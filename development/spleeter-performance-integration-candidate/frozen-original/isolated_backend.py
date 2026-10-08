"""RED-only pinned-library adapter; import is standard-library-only.

Numerical imports belong exclusively to the selected supervised interpreter.
No package installation, checkpoint download or subprocess belongs here.
"""
from copy import deepcopy
import importlib.util
import math
import numbers
import os
from pathlib import Path
import struct
import sys


_SPEC = importlib.util.spec_from_file_location('_djai_backend_runtime_contract',
    Path(__file__).with_name('runtime_candidate.py'))
_CONTRACT = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_CONTRACT)
_CORE = {'numpy':'1.24.3','scipy':'1.15.3','spleeter':'2.4.2',
         'tensorflow':'2.12.1','tensorflow-io-gcs-filesystem':'0.32.0'}
_ENV = {'CUDA_VISIBLE_DEVICES':'-1','OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2',
        'OPENBLAS_NUM_THREADS':'2','TF_NUM_INTRAOP_THREADS':'2','TF_NUM_INTEROP_THREADS':'2',
        'PYTHONDONTWRITEBYTECODE':'1'}


class _Backend:
    def __init__(self,selection,importer,packages):
        self._selection = deepcopy(selection)
        self._selection_json = _CONTRACT._json(selection)
        self._importer,self._packages = importer,deepcopy(packages)
        self._modules = {}
        self._cpu,self._provider,self._replacement = False,None,None
        self._implementation = _CONTRACT._file(Path(__file__))

    def _verify(self):
        if _CONTRACT._json(self._selection) != self._selection_json:
            raise ValueError('Backend dependency authority was rebased.')
        _CONTRACT.assert_frozen(self._selection)
        _CONTRACT._file(Path(__file__),self._implementation)
        root = Path(self._selection['runtime_root'])
        for module in self._modules.values():
            path = _CONTRACT._path(module.__file__)
            relative = path.relative_to(root).as_posix()
            _CONTRACT._file(path,self._selection['runtime']['files'][relative])

    def _module(self,name):
        if name not in self._modules:
            module = self._importer(name)
            try:
                path = _CONTRACT._path(module.__file__)
                root = Path(self._selection['runtime_root'])
                if not path.is_relative_to(root):
                    raise ValueError('Numerical implementation came from outside the selected prefix.')
                relative = path.relative_to(root).as_posix()
                _CONTRACT._file(path,self._selection['runtime']['files'][relative])
            except (AttributeError,KeyError,OSError,TypeError) as error:
                raise ValueError('Numerical module is absent from the original runtime inventory.') from error
            self._modules[name] = module
            self._verify()
        return self._modules[name]

    def configure_cpu(self,*,threads,gpu):
        if type(threads) is not int or threads != 2 or gpu is not False:
            raise ValueError('Only the reviewed CPU two-thread configuration is allowed.')
        self._verify()
        tf = self._module('tensorflow')
        try:
            tf.config.set_visible_devices([],'GPU')
            tf.config.threading.set_intra_op_parallelism_threads(2)
            tf.config.threading.set_inter_op_parallelism_threads(2)
            if (tf.config.get_visible_devices('GPU')
                    or tf.config.threading.get_intra_op_parallelism_threads() != 2
                    or tf.config.threading.get_inter_op_parallelism_threads() != 2):
                raise ValueError('TensorFlow did not retain the fixed CPU policy.')
        except (RuntimeError,AttributeError,TypeError) as error:
            raise ValueError('Cannot configure TensorFlow before device/session initialization.') from error
        self._cpu = True
        self._verify()

    def install_provider(self,provider):
        if self._provider is not None or _CONTRACT._json(provider.selection) != self._selection_json:
            raise ValueError('Provider differs from the independently retained installed selection.')
        cls = self._module('spleeter.model.provider').ModelProvider
        original = cls.__dict__.get('default')
        if not isinstance(original,classmethod):
            raise ValueError('Publisher provider default descriptor differs from the reviewed API.')
        replacement = classmethod(lambda ignored:provider)
        setattr(cls,'default',replacement)
        self._provider,self._replacement = provider,replacement
        restored = False
        def restore():
            nonlocal restored
            if restored: return
            changed = cls.__dict__.get('default') is not replacement
            setattr(cls,'default',original)
            self._provider,self._replacement = None,None
            restored = True
            if changed:
                raise ValueError('Provider factory changed inside model callbacks before restoration.')
        return restore

    def handshake(self):
        self._verify()
        if not self._cpu or self._provider is None:
            raise ValueError('CPU and installed-only provider must be active before inference.')
        tf = self._module('tensorflow')
        cls = self._module('spleeter.model.provider').ModelProvider
        if (tf.config.get_visible_devices('GPU')
                or tf.config.threading.get_intra_op_parallelism_threads() != 2
                or tf.config.threading.get_inter_op_parallelism_threads() != 2
                or cls.__dict__.get('default') is not self._replacement
                or cls.default() is not self._provider
                or _CONTRACT._json(self._provider.selection) != self._selection_json):
            raise ValueError('Actual CPU/provider handshake no longer matches the original policy.')
        return {'device':'cpu','threads':2,'packages':deepcopy(self._packages),
                'api_policy':'reviewed-spleeter-separator-v1','provider_installed_only':True}

    def _readonly(self,samples,dtype):
        np = self._module('numpy')
        array = np.asarray(samples,dtype=dtype).copy()
        if len(array.shape) != 2 or array.shape[1] != 2 or not array.shape[0]:
            raise ValueError('Numerical input must retain complete stereo geometry.')
        array.setflags(write=False)
        return array

    def resample_poly(self,samples,up,down,*,axis,padtype):
        if (type(up) is not int or type(down) is not int or up < 1 or down < 1
                or math.gcd(up,down) != 1 or axis != 0 or padtype != 'line'):
            raise ValueError('Resampler differs from the reviewed rational full-source policy.')
        self._verify()
        np = self._module('numpy')
        array = self._readonly(samples,np.float64)
        result = self._module('scipy.signal').resample_poly(array,up,down,axis=0,padtype='line')
        self._verify()
        return result

    def Separator(self,descriptor,*,MWF,multiprocess):
        expected = str(Path(self._selection['runtime_root'])/self._selection['runtime']['configuration'])
        if MWF is not False or multiprocess is not False or descriptor != expected:
            raise ValueError('Separator must use the reviewed file and no MWF/Pool.')
        self.handshake()
        module = self._module('spleeter.separator')
        if module.ModelProvider is not self._module('spleeter.model.provider').ModelProvider:
            raise ValueError('Publisher restore routes no longer share the patched provider class.')
        actual = module.Separator(descriptor,MWF=False,multiprocess=False)
        self._verify()
        backend = self
        class _Separator:
            def separate(self,samples,*,audio_descriptor):
                backend.handshake()
                np = backend._module('numpy')
                array = backend._readonly(samples,np.float32)
                result = actual.separate(array,audio_descriptor=audio_descriptor)
                backend.handshake()
                return result
        return _Separator()

    def write_float(self,path,samples,rate):
        self._verify()
        write_reserved_float(path,samples,rate)
        self._verify()


def load_backend(selection, *, module_loader=None, version_reader=None,
                 interpreter_info=None):
    """Verify original selection, interpreter/prefix and installed versions.

Require CPU2 environment before importing TensorFlow, no bytecode writes, and
all numerical module files in the frozen prefix/dependency inventory. Return
configure_cpu/install_provider/handshake/resample_poly/Separator/write_float API
consumed by isolated_worker.work. Both publisher restore routes use the same
ModelProvider.default class descriptor; restore that original descriptor.
Constructor MWF=False/multiprocess=False; convert readonly full-source arrays
and retain copied canonical authority. Injected helpers are explicit pure-test
external boundaries, never a claim that a callable is hard supervision.
"""
    try:
        original = _CONTRACT._json(selection)
        frozen = deepcopy(selection)
        _CONTRACT.assert_frozen(frozen)
        root = Path(frozen['runtime_root'])
        expected = str(_CONTRACT._relative(root,frozen['runtime']['interpreter']))
        info = interpreter_info if interpreter_info is not None else {
            'executable':sys.executable,'prefix':sys.prefix,
            'python_version':str(sys.version_info.major)+'.'+str(sys.version_info.minor),
            'dont_write_bytecode':sys.dont_write_bytecode}
        if (not isinstance(info,dict) or info.get('executable') != expected
                or info.get('prefix') != str(root) or info.get('python_version') != '3.11'
                or info.get('dont_write_bytecode') is not True
                or any(os.environ.get(name) != value for name,value in _ENV.items())):
            raise ValueError('Active interpreter/prefix/CPU/no-bytecode environment differs from selected policy.')
        packages = frozen['runtime']['packages']
        if any(packages.get(name) != version for name,version in _CORE.items()):
            raise ValueError('Backend requires the exact reviewed isolated core versions.')
        if version_reader is None:
            from importlib.metadata import version
            version_reader = version
        if any(version_reader(name) != value for name,value in packages.items()):
            raise ValueError('Actual installed package versions differ from the original manifest.')
        if _CONTRACT._json(selection) != original:
            raise ValueError('Selected runtime authority changed during preflight.')
        _CONTRACT.assert_frozen(frozen)
        backend = _Backend(frozen,module_loader or importlib.import_module,packages)
        for name in ('numpy','tensorflow','scipy.signal'): backend._module(name)
        if _CONTRACT._json(selection) != original:
            raise ValueError('Selected runtime authority changed during numerical imports.')
        backend._verify()
        return backend
    except (OSError,KeyError,TypeError,AttributeError) as error:
        raise ValueError('Cannot establish the selected pinned backend: '+str(error)) from error


def write_reserved_float(path, samples, rate):
    """Write finite44100Hz stereo FLOAT RIFF into a caller-owned regular file.

Use r+b, never create/unlink/replace a path, preserve inode, retain gain and
float32 representation rounding, bound serialization chunks and truncate the
complete body. No extra SoundFile dependency or normalization.
"""
    try:
        if type(rate) is not int or rate != 44100 or not 0 < len(samples) <= 1200*44100:
            raise ValueError('FLOAT output requires positive bounded44100Hz frames.')
        # Validate all values/representation before touching the owned reservation.
        for row in samples:
            if len(row) != 2 or any(isinstance(v,bool) or not isinstance(v,numbers.Real)
                                   or not math.isfinite(v) for v in row):
                raise ValueError('FLOAT output must be finite numeric stereo.')
            struct.pack('<ff',*row)
        path = _CONTRACT._path(path)
        before = path.stat()
        data_bytes = len(samples)*8
        header = (b'RIFF'+struct.pack('<I',36+data_bytes)+b'WAVEfmt '+struct.pack('<I',16)
                  +struct.pack('<HHIIHH',3,2,44100,44100*8,8,32)
                  +b'data'+struct.pack('<I',data_bytes))
        with path.open('r+b') as output:
            current = os.fstat(output.fileno())
            if (current.st_dev,current.st_ino) != (before.st_dev,before.st_ino):
                raise ValueError('Owned FLOAT reservation changed before writing.')
            output.write(header)
            for start in range(0,len(samples),8192):
                chunk = bytearray()
                for row in samples[start:start+8192]: chunk.extend(struct.pack('<ff',*row))
                output.write(chunk)
            output.truncate()
        after = _CONTRACT._path(path).stat()
        if ((after.st_dev,after.st_ino) != (before.st_dev,before.st_ino)
                or after.st_size != 44+data_bytes):
            raise ValueError('FLOAT writer failed to preserve owned identity/complete body.')
    except (OSError,TypeError,OverflowError,struct.error) as error:
        raise ValueError('Cannot write finite owned FLOAT audio without normalization: '+str(error)) from error
