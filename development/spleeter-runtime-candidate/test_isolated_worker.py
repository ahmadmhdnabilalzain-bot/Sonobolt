"""Real tiny WAV input/output bytes with an explicitly fake model boundary.

Only stdlib and pytest; no NumPy/SciPy/TensorFlow/Spleeter or actual resampler.
Identity conversion is measured exactly; the external resampler spy checks
unaltered native samples, rational geometry and prescribed API. A later real
isolated backend gate must demonstrate its numerical resampling/inference.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct

import pytest


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


worker = load('djai_isolated_spleeter_worker_candidate', 'isolated_worker.py')
runtime_tests = load('djai_isolated_spleeter_runtime_fixture', 'test_runtime_contract.py')
runtime = runtime_tests.subject


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def wav(path, samples, *, rate=44100, bits=16, floating=False, mode='xb'):
    channels = len(samples[0]); raw = bytearray()
    for frame in samples:
        for value in frame:
            if floating: raw.extend(struct.pack('<f', value))
            else:
                encoded = round(value*(1 << (bits-1)))
                raw.extend(encoded.to_bytes(bits//8, 'little', signed=True))
    fmt = struct.pack('<HHIIHH', 3 if floating else 1, channels, rate,
                      rate*channels*(bits//8), channels*(bits//8), bits)
    body = b'WAVE'+b'fmt '+struct.pack('<I',len(fmt))+fmt+b'data'+struct.pack('<I',len(raw))+raw
    if len(raw)%2: body += b'\0'
    with path.open(mode) as output:
        output.write(b'RIFF'+struct.pack('<I',len(body))+body)
        output.truncate()


def read_float(path):
    raw = path.read_bytes()
    assert raw[:4] == b'RIFF' and raw[8:12] == b'WAVE'
    assert struct.unpack_from('<H',raw,20)[0] == 3
    values = struct.unpack('<'+'f'*((len(raw)-44)//4),raw[44:])
    return [tuple(values[i:i+2]) for i in range(0,len(values),2)]


def setup(tmp_path, *, rate=44100, mono=False, frames=32, floating=False):
    model, prefix = runtime_tests.installed(tmp_path)
    config = prefix/'4stems.json'
    config.write_bytes(Path(__file__).with_name('publisher-4stems.json').read_bytes())
    manifest = prefix/'runtime-manifest.json'
    receipt = json.loads(manifest.read_text())
    receipt['files']['4stems.json'] = runtime_tests.identity(config)
    runtime_tests.write(manifest, receipt)
    selected = runtime.installed_selection(model,prefix)
    samples = [(.25,) if mono else (.25,-.125) for _ in range(frames)]
    source = tmp_path/'original.wav'
    wav(source,samples,rate=rate,bits=32 if floating else 16,floating=floating)
    destination = tmp_path/'owned-job'; destination.mkdir()
    (destination/'unrelated.txt').write_bytes(b'preserve unrelated owned-directory content')
    job = {'source': str(source), 'source_sha256': digest(source), 'destination': str(destination),
           'selection': selected, 'configuration': deepcopy(runtime.CONFIGURATION)}
    return job, samples


class Backend:
    """No real model/resampler; returns four scaled copies for geometry/sum checks."""
    def __init__(self, job, *, damage=None):
        self.job, self.damage, self.events = job, damage, []
        self.input = self.resampling = None
        self.provider = None; self.restored = False

    def configure_cpu(self, *, threads, gpu):
        assert threads == 2 and gpu is False
        self.events.append('cpu-before-model')

    def install_provider(self, provider):
        self.provider = provider
        assert Path(provider.get('4stems')) == Path(self.job['selection']['model_root'])
        self.events.append('installed-provider')
        def restore(): self.restored = True
        return restore

    def handshake(self):
        return {'device': 'cpu', 'threads': 2,
                'packages': deepcopy(self.job['selection']['runtime']['packages']),
                'api_policy': 'reviewed-spleeter-separator-v1', 'provider_installed_only': True}

    def resample_poly(self, samples, up, down, *, axis, padtype):
        self.resampling = (deepcopy(samples),up,down,axis,padtype)
        assert axis == 0 and padtype == 'line'
        count = (len(samples)*up+down-1)//down
        if self.damage == 'all-truncated': count -= 1
        # Fixtures are DC; this is an explicitly simulated external resampler.
        return [tuple(samples[0]) for _ in range(count)]

    def Separator(self, descriptor, *, MWF, multiprocess):
        assert 'cpu-before-model' in self.events and self.provider is not None
        assert Path(descriptor) == Path(self.job['selection']['runtime_root'])/'4stems.json'
        assert MWF is False and multiprocess is False
        self.events.append('separator')
        backend = self
        class Separator:
            def separate(self, samples, audio_descriptor=''):
                backend.input = deepcopy(samples)
                assert audio_descriptor == backend.job['source']
                if backend.damage == 'model-failure': raise RuntimeError('explicit fake model failure')
                predictions = {name: [tuple(value/4 for value in frame) for frame in samples]
                               for name in worker.NAMES}
                if backend.damage == 'missing-name': predictions.pop('vocals')
                elif backend.damage == 'extra-name': predictions['invented'] = predictions['vocals']
                elif backend.damage == 'short-stem': predictions['vocals'] = predictions['vocals'][:-1]
                elif backend.damage == 'nan-stem': predictions['vocals'][0] = (float('nan'),0.)
                elif backend.damage == 'mono-stem': predictions['vocals'] = [(frame[0],) for frame in samples]
                elif backend.damage == 'source-mutation': Path(backend.job['source']).write_bytes(b'changed')
                elif backend.damage == 'runtime-mutation':
                    (Path(backend.job['selection']['runtime_root'])/'isolated_worker.py').write_bytes(b'changed')
                return predictions
        return Separator()

    def write_float(self, path, samples, rate):
        wav(Path(path),samples,rate=rate,bits=32,floating=True,mode='r+b')
        self.events.append(Path(path).name)
        if self.damage == 'writer-normalized' and Path(path).name == 'vocals.wav':
            wav(Path(path),[(.9,.9) for _ in samples],rate=rate,bits=32,floating=True,mode='r+b')
        elif self.damage == 'late-stem-mutation' and Path(path).name == 'vocals.wav':
            (Path(self.job['destination'])/'drums.wav').write_bytes(b'changed after other writes')


def execute(job, *, damage=None, loader_hook=None):
    backend = Backend(job,damage=damage)
    def loader(selected):
        assert selected == job['selection']
        if loader_hook is not None: loader_hook(backend)
        return backend
    return worker.work(job,backend_loader=loader), backend


@pytest.mark.parametrize('bits,floating,channels', [(16,False,1),(24,False,2),(32,False,2),(32,True,2)])
def test_original_frame_authority_reads_real_full_wav_and_unchanged_gain(tmp_path,bits,floating,channels):
    samples = [tuple(.25 if channel == 0 else -.125 for channel in range(channels)) for _ in range(17)]
    source = tmp_path/'source.wav'; wav(source,samples,rate=48000,bits=bits,floating=floating)
    before = source.read_bytes()
    authority = worker.inspect_original_wav(source)
    assert authority['frames'] == 17 and authority['sample_rate_hz'] == 48000
    assert authority['channels'] == channels and authority['samples'] == samples
    assert authority['sha256'] == digest(source) and source.read_bytes() == before
    assert authority['expected_canonical_frames'] == (17*44100+48000-1)//48000


@pytest.mark.parametrize('damage', ['truncated-data','declared-long-data','three-channels','nan-source'])
def test_invalid_original_cannot_invent_full_source_authority(tmp_path,damage):
    source = tmp_path/'source.wav'
    if damage == 'three-channels': wav(source,[(.25,.125,.0625)]*8)
    elif damage == 'nan-source': wav(source,[(float('nan'),)]*8,bits=32,floating=True)
    else:
        wav(source,[(.25,)]*8)
        raw = source.read_bytes()
        if damage == 'truncated-data': source.write_bytes(raw[:-2])
        else: source.write_bytes(raw[:40]+struct.pack('<I',1000)+raw[44:])
    with pytest.raises(ValueError): worker.inspect_original_wav(source)


def test_identity_conversion_preserves_stereo_gain_and_emits_real_exact_float_stems(tmp_path):
    job, samples = setup(tmp_path)
    source_before = Path(job['source']).read_bytes()
    result, backend = execute(job)
    assert backend.resampling is None and backend.input == samples
    assert backend.restored is True
    assert result['status'] == 'complete' and result['canonical_frames'] == 32
    assert result['source_geometry']['frames'] == 32
    assert result['source_geometry']['sha256'] == job['source_sha256']
    assert result['source_geometry']['expected_canonical_frames'] == 32
    assert result['outside_model_band'] == 'unknown'
    assert result['configuration'] == runtime.CONFIGURATION
    assert result['runtime'] == job['selection']['runtime']
    assert result['reconstruction_relative_rms'] == pytest.approx(0.,abs=1e-12)
    assert read_float(Path(result['canonical_path'])) == samples
    assert {row['name'] for row in result['stems']} == set(worker.NAMES)
    for row in result['stems']:
        actual = read_float(Path(row['path']))
        assert actual == [tuple(value/4 for value in frame) for frame in samples]
        assert row['frames'] == 32 and row['channels'] == 2 and row['sample_rate_hz'] == 44100
        assert row['normalization_applied'] is False and digest(Path(row['path'])) == row['sha256']
    assert Path(job['source']).read_bytes() == source_before
    assert (Path(job['destination'])/'unrelated.txt').read_bytes() == b'preserve unrelated owned-directory content'
    saved = json.loads(Path(result['result_path']).read_text())
    assert saved == result


def test_native_48k_mono_resampler_receives_full_untouched_source_and_exact_rational_clock(tmp_path):
    job, original = setup(tmp_path,rate=48000,mono=True,frames=96)
    result, backend = execute(job)
    samples,up,down,axis,padtype = backend.resampling
    assert samples == [(frame[0],frame[0]) for frame in original]
    assert (up,down,axis,padtype) == (147,160,0,'line')
    assert result['source_geometry']['frames'] == 96 and result['source_geometry']['sample_rate_hz'] == 48000
    assert result['canonical_frames'] == (96*147+159)//160
    assert backend.input == [(.25,.25)]*89


def test_all_five_derivatives_shortened_together_cannot_pass_source_complete_gate(tmp_path):
    job,_ = setup(tmp_path,rate=48000,mono=True,frames=96)
    with pytest.raises(ValueError,match='frame|source|canonical'):
        execute(job,damage='all-truncated')
    assert not (Path(job['destination'])/'separation.json').exists()


@pytest.mark.parametrize('damage', ['missing-name','extra-name','short-stem','nan-stem','mono-stem',
                                  'source-mutation','runtime-mutation','writer-normalized','late-stem-mutation'])
def test_failed_model_geometry_or_late_identity_cannot_publish_complete(tmp_path,damage):
    job,_ = setup(tmp_path)
    with pytest.raises(ValueError): execute(job,damage=damage)
    assert not (Path(job['destination'])/'separation.json').exists()
    assert (Path(job['destination'])/'unrelated.txt').exists()


def test_model_failure_restores_provider_preserves_primary_error_and_retracts_only_owned_derivatives(tmp_path):
    job,_ = setup(tmp_path)
    backend = Backend(job,damage='model-failure')
    with pytest.raises(RuntimeError,match='explicit fake model failure'):
        worker.work(job,backend_loader=lambda selected: backend)
    assert backend.restored is True
    assert sorted(path.name for path in Path(job['destination']).iterdir()) == ['unrelated.txt']
    assert digest(Path(job['source'])) == job['source_sha256']


@pytest.mark.parametrize('damage', ['source-hash','policy','runtime-packages','publisher-config'])
def test_bad_selection_source_or_config_cannot_construct_separator(tmp_path,damage):
    job,_ = setup(tmp_path)
    backend = Backend(job)
    if damage == 'source-hash': job['source_sha256'] = '0'*64
    elif damage == 'policy': job['configuration']['MWF'] = True
    elif damage == 'runtime-packages':
        def bad_handshake():
            value = {'device':'cuda','threads':2,'packages':job['selection']['runtime']['packages'],
                     'api_policy':'reviewed-spleeter-separator-v1','provider_installed_only':True}
            return value
        backend.handshake = bad_handshake
    else:
        config = Path(job['selection']['runtime_root'])/'4stems.json'
        value = json.loads(config.read_text()); value['mask_extension'] = 'average'
        runtime_tests.write(config,value)
        manifest = config.parent/'runtime-manifest.json'
        receipt = json.loads(manifest.read_text()); receipt['files']['4stems.json'] = runtime_tests.identity(config)
        runtime_tests.write(manifest,receipt)
        job['selection'] = runtime.installed_selection(Path(job['selection']['model_root']),config.parent)
    with pytest.raises(ValueError): worker.work(job,backend_loader=lambda selected: backend)
    assert 'separator' not in backend.events


def test_preexisting_derived_path_is_preserved_and_never_overwritten(tmp_path):
    job,_ = setup(tmp_path)
    path = Path(job['destination'])/'canonical.wav'; path.write_bytes(b'prior unrelated recording')
    with pytest.raises((ValueError,FileExistsError)): execute(job)
    assert path.read_bytes() == b'prior unrelated recording'
