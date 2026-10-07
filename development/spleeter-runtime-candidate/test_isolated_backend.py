"""No numerical imports: fake pinned APIs plus real tiny reserved WAV files.

The fake module loader, version reader and interpreter information model only
external boundaries. Actual TensorFlow/SciPy behavior requires a separate run.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest


def load(name,file):
    spec = importlib.util.spec_from_file_location(name,Path(__file__).with_name(file))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


subject = load('_spleeter_backend_red','isolated_backend.py')
fixture = load('_spleeter_backend_fixture','test_isolated_worker.py')


class Array(list):
    def __init__(self,values,dtype):
        super().__init__([list(row) for row in values]); self.dtype = dtype
        self.flags = NS(writeable=True)
        self.shape = (len(self),len(self[0]))
    def copy(self): return Array(self,self.dtype)
    def setflags(self,*,write): self.flags.writeable = write


def setup(tmp_path,monkeypatch):
    job,_ = fixture.setup(tmp_path)
    root = Path(job['selection']['runtime_root'])
    modules = {}
    for name in ['numpy','tensorflow','scipy.signal','spleeter.model.provider','spleeter.separator']:
        path = root/(name.replace('.','-')+'.py'); path.write_bytes(b'explicit fake '+name.encode())
        modules[name] = NS(__file__=str(path))
    manifest_path = root/'runtime-manifest.json'
    manifest = json.loads(manifest_path.read_text())
    manifest['packages']['scipy'] = '1.15.3'
    manifest['files'].update({Path(m.__file__).name: fixture.runtime_tests.identity(Path(m.__file__))
                             for m in modules.values()})
    fixture.runtime_tests.write(manifest_path,manifest)
    job['selection'] = fixture.runtime.installed_selection(job['selection']['model_root'],root)
    events,imports = [],[]
    state = {'intra':0,'inter':0,'visible':['fake-GPU']}
    def set_intra(n): state['intra']=n; events.append(('intra',n))
    def set_inter(n): state['inter']=n; events.append(('inter',n))
    def hide(devices,kind):
        assert devices == [] and kind == 'GPU'
        state['visible']=[]; events.append(('hide-gpu',))
    modules['tensorflow'].config = NS(
        threading=NS(set_intra_op_parallelism_threads=set_intra,
          set_inter_op_parallelism_threads=set_inter,
          get_intra_op_parallelism_threads=lambda:state['intra'],
          get_inter_op_parallelism_threads=lambda:state['inter']),
        set_visible_devices=hide,get_visible_devices=lambda kind:state['visible'])
    modules['numpy'].float32 = 'float32'; modules['numpy'].float64 = 'float64'
    modules['numpy'].asarray = lambda values,dtype: Array(values,dtype)
    def resample(values,up,down,*,axis,padtype):
        assert values.flags.writeable is False
        events.append(('resample',deepcopy(list(values)),up,down,axis,padtype))
        return Array([values[0]]*((len(values)*up+down-1)//down),'float64')
    modules['scipy.signal'].resample_poly = resample
    class Provider:
        @classmethod
        def default(cls): pytest.fail('Publisher network provider was used')
    descriptor = Provider.__dict__['default']
    modules['spleeter.model.provider'].ModelProvider = Provider
    modules['spleeter.separator'].ModelProvider = Provider
    class Separator:
        def __init__(self,descriptor,*,MWF,multiprocess):
            assert state == {'intra':2,'inter':2,'visible':[]}
            assert MWF is False and multiprocess is False
            assert descriptor == str(root/'4stems.json')
            events.append(('separator',))
        def separate(self,array,*,audio_descriptor):
            assert array.flags.writeable is False and array.dtype == 'float32'
            assert Provider.default().get('4stems') == job['selection']['model_root']
            events.append(('separate',deepcopy(list(array)),audio_descriptor))
            return {name:Array([[v/4 for v in row] for row in array],'float32')
                    for name in fixture.worker.NAMES}
    modules['spleeter.separator'].Separator = Separator
    for name,value in {'CUDA_VISIBLE_DEVICES':'-1','OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2',
        'OPENBLAS_NUM_THREADS':'2','TF_NUM_INTRAOP_THREADS':'2','TF_NUM_INTEROP_THREADS':'2',
        'PYTHONDONTWRITEBYTECODE':'1'}.items(): monkeypatch.setenv(name,value)
    def importer(name): imports.append(name); return modules[name]
    info = {'executable':str(root/manifest['interpreter']),'prefix':str(root),
            'python_version':'3.11','dont_write_bytecode':True}
    options = {'module_loader':importer,'version_reader':lambda name:manifest['packages'][name],
               'interpreter_info':info}
    return job,modules,options,events,imports,Provider,descriptor


def test_reviewed_backend_cpu_provider_and_exact_separator_waveform_route(tmp_path,monkeypatch):
    job,_,options,events,_,Provider,original = setup(tmp_path,monkeypatch)
    backend = subject.load_backend(job['selection'],**options)
    backend.configure_cpu(threads=2,gpu=False)
    provider = fixture.runtime.InstalledOnlyProvider(deepcopy(job['selection']))
    restore = backend.install_provider(provider)
    handshake = backend.handshake()
    assert handshake == {'device':'cpu','threads':2,'packages':job['selection']['runtime']['packages'],
        'api_policy':'reviewed-spleeter-separator-v1','provider_installed_only':True}
    separator = backend.Separator(str(Path(job['selection']['runtime_root'])/'4stems.json'),
                                  MWF=False,multiprocess=False)
    samples = [(.25,-.125)]*8
    predicted = separator.separate(samples,audio_descriptor=job['source'])
    assert set(predicted) == set(fixture.worker.NAMES)
    assert samples == [(.25,-.125)]*8
    assert events[-1] == ('separate',[[.25,-.125]]*8,job['source'])
    restore()
    assert Provider.__dict__['default'] is original


def test_resampler_uses_readonly_full_stereo_rational_polyphase_input(tmp_path,monkeypatch):
    job,_,options,events,_,_,_ = setup(tmp_path,monkeypatch)
    backend = subject.load_backend(job['selection'],**options)
    original = [(.25,-.125)]*96
    result = backend.resample_poly(original,147,160,axis=0,padtype='line')
    assert len(result) == 89 and original == [(.25,-.125)]*96
    assert events[-1] == ('resample',[[.25,-.125]]*96,147,160,0,'line')


@pytest.mark.parametrize('damage',['executable','prefix','python','bytecode','package','missing-cpu-env',
                                 'foreign-module','changed-module','source-module-mutation'])
def test_real_backend_preflight_or_module_authority_cannot_be_faked(tmp_path,monkeypatch,damage):
    job,modules,options,_,imports,_,_ = setup(tmp_path,monkeypatch)
    if damage == 'executable': options['interpreter_info']['executable'] = str(tmp_path/'foreign-python')
    elif damage == 'prefix': options['interpreter_info']['prefix'] = str(tmp_path)
    elif damage == 'python': options['interpreter_info']['python_version'] = '3.12'
    elif damage == 'bytecode': options['interpreter_info']['dont_write_bytecode'] = False
    elif damage == 'package': options['version_reader'] = lambda name:'2.0.0'
    elif damage == 'missing-cpu-env': monkeypatch.delenv('CUDA_VISIBLE_DEVICES')
    elif damage == 'foreign-module':
        foreign = tmp_path/'foreign-numpy.py'; foreign.write_bytes(b'foreign module')
        modules['numpy'].__file__ = str(foreign)
    elif damage == 'changed-module': Path(modules['numpy'].__file__).write_bytes(b'changed module')
    else:
        importer = options['module_loader']
        def mutating_import(name):
            answer = importer(name)
            if name == 'tensorflow': Path(modules['numpy'].__file__).write_bytes(b'changed by later import')
            return answer
        options['module_loader'] = mutating_import
    with pytest.raises(ValueError): subject.load_backend(job['selection'],**options)
    if damage in {'executable','prefix','python','bytecode','package','missing-cpu-env','changed-module'}:
        assert imports == []


def test_backend_refuses_unreviewed_gpu_threads_and_separator_modes(tmp_path,monkeypatch):
    job,_,options,_,_,_,_ = setup(tmp_path,monkeypatch)
    backend = subject.load_backend(job['selection'],**options)
    for threads,gpu in [(3,False),(2,True),(True,False)]:
        with pytest.raises(ValueError): backend.configure_cpu(threads=threads,gpu=gpu)
    backend.configure_cpu(threads=2,gpu=False)
    restore = backend.install_provider(fixture.runtime.InstalledOnlyProvider(deepcopy(job['selection'])))
    try:
        for mwf,multiprocess in [(True,False),(False,True)]:
            with pytest.raises(ValueError): backend.Separator('unreviewed',MWF=mwf,multiprocess=multiprocess)
    finally: restore()


def test_stdlib_float_writer_preserves_reserved_identity_and_measured_gain(tmp_path):
    path = tmp_path/'owned.wav'; path.write_bytes(b'caller reservation')
    before = path.stat(); values = [(.25,-.125)]*17
    subject.write_reserved_float(path,values,44100)
    after = path.stat()
    assert (before.st_dev,before.st_ino) == (after.st_dev,after.st_ino)
    assert fixture.read_float(path) == values
    assert after.st_size == 44+17*8


@pytest.mark.parametrize('damage',['absent','mono','nan','rate','overflow'])
def test_stdlib_writer_cannot_create_or_publish_invalid_float_audio(tmp_path,damage):
    path = tmp_path/'owned.wav'
    if damage != 'absent': path.write_bytes(b'preserve prior reservation')
    values,rate = [(.25,-.125)]*8,44100
    if damage == 'mono': values = [(.25,)]*8
    elif damage == 'nan': values[0] = (float('nan'),0.)
    elif damage == 'rate': rate = 48000
    elif damage == 'overflow': values[0] = (1e100,0.)
    with pytest.raises(ValueError): subject.write_reserved_float(path,values,rate)
    if damage == 'absent': assert not path.exists()
    else: assert path.read_bytes() == b'preserve prior reservation'
