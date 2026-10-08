"""Candidate isolated-worker contracts; no enabled actual inference entry point.

The real runtime adapter must run only inside the verified separate environment.
Importing this file imports no NumPy, TensorFlow, Spleeter or project audio module.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
import numbers
import os
from pathlib import Path
import struct


_SPEC = importlib.util.spec_from_file_location('_djai_spleeter_isolated_contract',
                                               Path(__file__).with_name('runtime_candidate.py'))
contract = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(contract)

POLICY = 'source-complete-isolated-spleeter-v1'
RATE = 44100
NAMES = ('drums', 'bass', 'other', 'vocals')
PUBLISHER_WHEEL_SHA256 = '11b6aad050f89752e3752e08d8f69c69b699929157424e47c00e3e4db21073f9'
PUBLISHER_CONFIG_SHA256 = '4d8d79ae8eb14524c4b05b348ce07971149286d702c00a83257ed40cfd55a663'


def inspect_original_wav(source: Path):
    """Read the full original RIFF PCM16/24/32 or float32 source independently.

    Exact physical data-byte/block geometry, source sample count/rate/channels,
    finite samples and untouched gain. First pilot accepts mono/stereo WAV only;
    arbitrary compressed formats need an independent full decoder authority.
    Unsupported input is explicit, never guessed or partially decoded.
    """
    try:
        source = contract._path(source)
        identity = contract._file(source)
        fmt, data_position, data_size = None, None, None
        with source.open('rb') as stream:
            header = stream.read(12)
            if (len(header) != 12 or header[:4] != b'RIFF' or header[8:] != b'WAVE'
                    or struct.unpack_from('<I',header,4)[0]+8 != identity['bytes']):
                raise ValueError('Original RIFF body is missing, truncated or inconsistent.')
            chunks = 0
            while stream.tell() < identity['bytes']:
                chunks += 1
                if chunks > 4096:
                    raise ValueError('Original WAV chunk inventory is excessive.')
                chunk_header = stream.read(8)
                if len(chunk_header) != 8:
                    raise ValueError('Original WAV chunk header is truncated.')
                name, size = chunk_header[:4], struct.unpack_from('<I',chunk_header,4)[0]
                begin = stream.tell()
                finish = begin+size+(size%2)
                if finish > identity['bytes']:
                    raise ValueError('Original WAV chunk exceeds its physical body.')
                if name == b'fmt ':
                    if fmt is not None or size < 16 or size > 4096:
                        raise ValueError('Original WAV format is duplicate or unsupported.')
                    fmt = struct.unpack('<HHIIHH',stream.read(16))
                elif name == b'data':
                    if data_position is not None:
                        raise ValueError('Original WAV has multiple ambiguous audio data chunks.')
                    data_position, data_size = begin, size
                stream.seek(finish)
            if fmt is None or data_position is None:
                raise ValueError('Original WAV lacks format or complete data.')
            tag, channels, rate, byte_rate, alignment, bits = fmt
            if (channels not in {1,2} or not 1 <= rate <= 384000
                    or not ((tag == 1 and bits in {16,24,32}) or (tag == 3 and bits == 32))
                    or alignment != channels*(bits//8) or byte_rate != rate*alignment
                    or data_size <= 0 or data_size%alignment):
                raise ValueError('Original source WAV geometry/codec is unsupported or incomplete.')
            frames = data_size//alignment
            expected = (frames*RATE+rate-1)//rate
            if expected <= 0 or expected > contract.MAX_SECONDS*RATE:
                raise ValueError('Original complete source exceeds the supported canonical frame budget.')
            stream.seek(data_position)
            samples = []
            remaining = data_size
            width = bits//8
            while remaining:
                raw = stream.read(min(remaining,65536*alignment))
                if not raw or len(raw)%alignment:
                    raise ValueError('Original WAV audio body is truncated.')
                remaining -= len(raw)
                if tag == 3:
                    values = [value[0] for value in struct.iter_unpack('<f',raw)]
                elif bits == 16:
                    values = [value[0]/32768 for value in struct.iter_unpack('<h',raw)]
                elif bits == 32:
                    values = [value[0]/2147483648 for value in struct.iter_unpack('<i',raw)]
                else:
                    values = [int.from_bytes(raw[index:index+3],'little',signed=True)/8388608
                              for index in range(0,len(raw),width)]
                if not all(math.isfinite(value) for value in values):
                    raise ValueError('Original source samples must be finite.')
                samples.extend(tuple(values[index:index+channels])
                               for index in range(0,len(values),channels))
        if len(samples) != frames:
            raise ValueError('Original source frame count disagrees with complete physical data.')
        contract._file(source,identity)
        return {'sha256': identity['sha256'], 'bytes': identity['bytes'], 'frames': frames,
                'sample_rate_hz': rate, 'channels': channels, 'format_tag': tag,
                'bits_per_sample': bits, 'expected_canonical_frames': expected, 'samples': samples}
    except (OSError, struct.error, TypeError, OverflowError) as error:
        raise ValueError('Cannot establish the complete original WAV authority: '+str(error)) from error


def _stereo(value, frames, name):
    try:
        if len(value) != frames:
            raise ValueError(name+' has a different complete-source frame count.')
        result = []
        for row in value:
            if len(row) != 2:
                raise ValueError(name+' must preserve stereo channels.')
            pair = []
            for sample in row:
                if isinstance(sample,bool) or not isinstance(sample,numbers.Real) or not math.isfinite(sample):
                    raise ValueError(name+' must contain finite numeric samples.')
                pair.append(float(sample))
            result.append(tuple(pair))
        return result
    except (TypeError, OverflowError) as error:
        raise ValueError(name+' is not a finite aligned stereo waveform.') from error


def _quantize(samples):
    try:
        return [tuple(struct.unpack('<f',struct.pack('<f',value))[0] for value in row) for row in samples]
    except (OverflowError, struct.error) as error:
        raise ValueError('Output exceeds finite FLOAT WAV representation; no clipping is applied.') from error


def _read_written(path, expected):
    observed = inspect_original_wav(path)
    if (observed['sample_rate_hz'] != RATE or observed['channels'] != 2
            or observed['format_tag'] != 3 or observed['bits_per_sample'] != 32
            or observed['frames'] != len(expected) or observed['samples'] != _quantize(expected)):
        raise ValueError('Actual written FLOAT audio changes predicted frame geometry or gain.')
    return observed


def _peak(samples):
    return max((abs(value) for row in samples for value in row),default=0.)


def _retract(owned):
    errors = []
    for path, identity in reversed(owned):
        try:
            if not os.path.lexists(path): continue
            current = contract._path(path)
            details = current.stat()
            if (details.st_dev,details.st_ino) != identity:
                raise ValueError('Owned derivative identity was replaced; retraction refused.')
            current.unlink()
        except Exception as error:
            errors.append(type(error).__name__+': '+str(error))
    return errors


class InstalledOnlyProvider(contract.InstalledOnlyProvider):
    """Same fixed local lookup and download refusal, using the child's audit."""
    def __init__(self,selection,*,verifier):
        super().__init__(selection)
        self._verifier=verifier

    def get(self,name):
        if name != '4stems':
            raise ValueError('Only the reviewed four-stem model is installed.')
        self._verifier.assert_frozen(self.selection)
        return self.selection['model_root']


def work(job: dict, *, backend_loader, verifier=None):
    """Produce compatible complete-source separation under the existing parent.

    Read original geometry before backend construction. Require ceil(N*44100/SR)
    frames after rational polyphase resampling (up/down reduced integers,
    padtype=line); duplicate mono channels without attenuation, preserve stereo.
    Keep identity conversion bit-for-bit at44100Hz. The injected backend is an
    explicitly simulated external boundary in pure tests, not real inference.

    Backend supplies configure_cpu(threads=2,gpu=False), install_provider(provider)
    returning a restoration callable, handshake(), resample_poly(samples,up,down,
    axis=0,padtype='line'), Separator(config_path,MWF=False,multiprocess=False) and
    write_float(path,samples,rate). Actual pinned library methods are wrapped only
    inside the isolated environment; provider default is replaced in both
    publisher restore routes. No meta graph, network or export Pool.

    Validate source/canonical/prediction frames, finite stereo and unchanged gain;
    stream/audit derivative bytes independently, compute sum residual without
    normalizing stems or filling discarded frequencies. Recheck source/model/
    runtime/request/output identities after all backend/writer callbacks and
    publication before returning; retract only owned files on failure.
    """
    owned, restore, backend = [], None, None
    environment_before = {}
    try:
        request_identity = contract._json(job)
        if not isinstance(job,dict) or contract._json(job.get('configuration')) != contract._json(contract.CONFIGURATION):
            raise ValueError('Worker request must retain the fixed CPU/no-gain/model-band policy.')
        selected = deepcopy(job['selection'])
        verify = contract.assert_frozen if verifier is None else verifier.assert_frozen
        verify(selected)
        selected_identity = contract._json(selected)
        source = contract._path(job['source'])
        source_identity = contract._file(source)
        if source_identity['sha256'] != contract._sha(job['source_sha256']):
            raise ValueError('Original source SHA-256 differs before worker construction.')
        authority = inspect_original_wav(source)
        source_geometry = {key: value for key,value in authority.items() if key != 'samples'}
        destination = contract._path(job['destination'],directory=True)
        if source.is_relative_to(destination):
            raise ValueError('Original source must not be inside its derivative publication directory.')
        reserved = [destination/'canonical.wav',*[destination/(name+'.wav') for name in NAMES],
                    destination/'separation.json']
        if any(os.path.lexists(path) for path in reserved):
            raise FileExistsError('A prior derived publication exists; no file will be overwritten.')
        runtime_root = Path(selected['runtime_root'])
        config_path = contract._relative(runtime_root,selected['runtime']['configuration'])
        config_identity = contract._file(config_path)
        if config_identity['sha256'] != PUBLISHER_CONFIG_SHA256:
            raise ValueError('Worker configuration differs from the exact reviewed publisher four-stem JSON.')
        config, _ = contract._read(config_path)
        if (config.get('instrument_list') != ['vocals','drums','bass','other']
                or config.get('model_dir') != '4stems' or config.get('sample_rate') != RATE
                or config.get('n_channels') != 2 or config.get('F') != 1024
                or config.get('mask_extension') != 'zeros'):
            raise ValueError('Publisher configuration changes the reviewed model/band/output contract.')
        implementation = contract._file(Path(__file__))
        contract_implementation = contract._file(Path(contract.__file__))
        external_implementation = contract._file(Path(contract._EXTERNAL.__file__))
        fixed_env = {'CUDA_VISIBLE_DEVICES': '-1','OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2',
                     'OPENBLAS_NUM_THREADS':'2','TF_NUM_INTRAOP_THREADS':'2','TF_NUM_INTEROP_THREADS':'2'}
        environment_before = {name: os.environ.get(name) for name in fixed_env}
        os.environ.update(fixed_env)
        backend = (backend_loader(deepcopy(selected)) if verifier is None
                   else backend_loader(deepcopy(selected),verifier=verifier))
        backend.configure_cpu(threads=2,gpu=False)
        # The backend receives its own copy; it cannot replace the worker's
        # original dependency expectations through provider.selection.
        provider = (contract.InstalledOnlyProvider(deepcopy(selected)) if verifier is None
                    else InstalledOnlyProvider(deepcopy(selected),verifier=verifier))
        restore = backend.install_provider(provider)
        if not callable(restore):
            raise ValueError('Installed-only provider must have a scoped restoration callable.')
        handshake = backend.handshake()
        if (not isinstance(handshake,dict) or handshake.get('device') != 'cpu'
                or type(handshake.get('threads')) is not int or handshake['threads'] != 2
                or contract._json(handshake.get('packages')) != contract._json(selected['runtime']['packages'])
                or handshake.get('api_policy') != 'reviewed-spleeter-separator-v1'
                or handshake.get('provider_installed_only') is not True):
            raise ValueError('Actual backend package/device/provider handshake differs from selected policy.')
        native = authority.pop('samples')
        stereo = [(row[0],row[0]) for row in native] if authority['channels'] == 1 else native
        rate = authority['sample_rate_hz']
        frames = authority['expected_canonical_frames']
        if rate == RATE:
            canonical = _stereo(stereo,frames,'Canonical identity conversion')
        else:
            divisor = math.gcd(RATE,rate)
            resampler_input = deepcopy(stereo)
            canonical = _stereo(backend.resample_poly(resampler_input,RATE//divisor,rate//divisor,
                                                     axis=0,padtype='line'),frames,'Canonical resampler')
            if resampler_input != stereo:
                raise ValueError('Resampler changed its original-source sample reference.')
            # DC has a known gain-preserving oracle even for the numerical seam.
            if all(row == stereo[0] for row in stereo):
                if any(abs(value-stereo[0][index]) > 5e-7
                       for row in canonical for index,value in enumerate(row)):
                    raise ValueError('Canonical resampler changes constant-source channel gain.')

        def emit(path,samples):
            # Reserve and remember an exclusive physical file before writer code
            # can create partial data and raise. Writers must preserve this file
            # identity; a replacement is rejected and never adopted for deletion.
            expected = deepcopy(samples)
            supplied = deepcopy(expected)
            with path.open('xb') as reservation:
                details = os.fstat(reservation.fileno())
                identity = (details.st_dev,details.st_ino)
                owned.append((path,identity))
                backend.write_float(path,supplied,RATE)
                physical = contract._path(path)
                details = physical.stat()
                if (details.st_dev,details.st_ino) != identity:
                    raise ValueError('Writer replaced its exclusively owned output file.')
                if supplied != expected:
                    raise ValueError('Writer changed its supplied sample oracle.')
            observed = _read_written(physical,expected)
            return observed,contract._file(physical)

        canonical_path = destination/'canonical.wav'
        canonical_observation,canonical_identity = emit(canonical_path,canonical)
        # Model and reconstruction diagnostics refer to actual emitted float32
        # canonical samples, including their recorded representation rounding.
        canonical = canonical_observation.pop('samples')
        separator = backend.Separator(str(config_path),MWF=False,multiprocess=False)
        model_input = deepcopy(canonical)
        predicted = separator.separate(model_input,audio_descriptor=str(source))
        if model_input != canonical:
            raise ValueError('Separator changed the canonical source reference supplied to inference.')
        if not isinstance(predicted,dict) or set(predicted) != set(NAMES):
            raise ValueError('Model must return exactly the four reviewed named stems.')
        # Copy all model predictions before any subsequent writer callback can
        # mutate an aliased model buffer or another participant's prediction.
        predicted = {name: _stereo(predicted[name],frames,name+' prediction') for name in NAMES}
        stems, audio_identities, actual = [], [canonical_identity], {}
        for name in NAMES:
            samples = _stereo(predicted[name],frames,name+' prediction')
            path = destination/(name+'.wav')
            observation,identity = emit(path,samples)
            actual[name] = observation['samples']
            stems.append({'name':name,'path':str(path),'sha256':identity['sha256'],'frames':frames,
                          'channels':2,'sample_rate_hz':RATE,'time_origin_seconds':0,
                          'sample_peak':_peak(actual[name]),'normalization_applied':False})
            audio_identities.append(identity)
        power = math.fsum(value*value for row in canonical for value in row)
        error = math.fsum((math.fsum(actual[name][index][channel] for name in NAMES)-canonical[index][channel])**2
                          for index in range(frames) for channel in range(2))
        residual = math.sqrt(error/power) if power else None
        # Factory restoration can execute backend code; run it before the last
        # original/request/code/model/audio bindings and actual JSON publication.
        callback, restore = restore, None
        callback()
        if (contract._json(selected) != selected_identity
                or contract._json(provider.selection) != selected_identity):
            raise ValueError('Backend rebased the original installed dependency authority.')
        verify(selected)
        if contract._json(job) != request_identity:
            raise ValueError('Worker request changed inside the numerical backend.')
        contract._file(source,source_identity)
        contract._file(Path(__file__),implementation)
        contract._file(Path(contract.__file__),contract_implementation)
        contract._file(Path(contract._EXTERNAL.__file__),external_implementation)
        for row in audio_identities: contract._file(row['path'],row)
        result_path = destination/'separation.json'
        result = {'version':'1.0.0','status':'complete','source':str(source),
            'source_sha256':source_identity['sha256'],'source_geometry':source_geometry,
            'duration_seconds':frames/RATE,'canonical_frames':frames,'canonical_path':str(canonical_path),
            'canonical_sha256':canonical_identity['sha256'],'model':deepcopy(selected['model']),
            'runtime':deepcopy(selected['runtime']),'configuration':deepcopy(contract.CONFIGURATION),
            'outside_model_band':'unknown','stems':stems,'reconstruction_relative_rms':residual,
            'reconstruction_status':'measured' if power else 'unavailable_zero_reference_energy',
            'implementation_fingerprint':hashlib.sha256(contract._json({'worker':implementation,
                'contract':contract_implementation,
                'external_contract':external_implementation,
                'policy':POLICY,'source_geometry':source_geometry,'configuration':contract.CONFIGURATION,
                'model':selected['model'],'runtime':selected['runtime']})).hexdigest(),
            'result_path':str(result_path),
            'limitations':['Broad named stems remain unvalidated estimates with leakage/artifacts.',
                           'Discarded upper-band content remains unknown; no full-band conservation claim.',
                           'Float32 representation rounding is recorded; no independent stem normalization.',
                           'No reference stems or instrument identities are inferred from a reconstruction residual.']}
        raw = contract._json(result)
        with result_path.open('xb') as output:
            details = os.fstat(output.fileno())
            owned.append((result_path,(details.st_dev,details.st_ino)))
            output.write(raw)
        saved,result_identity = contract._read(result_path)
        if contract._json(saved) != raw:
            raise ValueError('Actual separation JSON differs from the intended completed publication.')
        # No numerical/backend/provider callbacks occur after this authority pass.
        if (contract._json(selected) != selected_identity
                or contract._json(provider.selection) != selected_identity):
            raise ValueError('Original installed dependency authority changed during publication.')
        verify(selected)
        if contract._json(job) != request_identity:
            raise ValueError('Worker request changed during publication.')
        for row in [source_identity,implementation,contract_implementation,external_implementation,
                    *audio_identities,result_identity]:
            contract._file(row['path'],row)
        return result
    except BaseException as primary:
        if callable(restore):
            try: restore()
            except BaseException as secondary:
                if hasattr(primary,'add_note'):
                    primary.add_note('Provider restoration also failed: '+type(secondary).__name__+': '+str(secondary))
        for error in _retract(owned):
            if hasattr(primary,'add_note'): primary.add_note('Owned retraction incomplete: '+error)
        if isinstance(primary,(KeyError,TypeError,struct.error,OverflowError,OSError)) and not isinstance(primary,FileExistsError):
            raise ValueError('Isolated worker publication contract failed: '+str(primary)) from primary
        raise
    finally:
        for name,value in environment_before.items():
            if value is None: os.environ.pop(name,None)
            else: os.environ[name] = value


def validate_publication(record: dict, *, source_path: Path, selection: dict,
                         output_root: Path, scan_audio, verifier):
    """Original publication predicates with the bound parent repeat audit.

    The original d50 contract remains unchanged. This adapter retains its full
    geometry, saved-JSON, scanner, dependency and callback ordering checks.
    """
    try:
        verifier.assert_frozen(selection)
        selected = deepcopy(selection)
        source = contract._path(source_path)
        source_identity = contract._file(source)
        output = contract._path(output_root, directory=True)
        intended = contract._json(record)
        if (record.get('status') != 'complete' or record.get('source') != str(source)
                or record.get('source_sha256') != source_identity['sha256']
                or record.get('model') != selected['model'] or record.get('runtime') != selected['runtime']
                or record.get('configuration') != contract.CONFIGURATION
                or record.get('outside_model_band') != 'unknown'):
            raise ValueError('Separation publication does not bind selected source/model/runtime/policy.')
        contract._sha(record.get('implementation_fingerprint'))
        frames = record.get('canonical_frames')
        if type(frames) is not int or not 0 < frames <= contract.MAX_SECONDS*contract.RATE:
            raise ValueError('Canonical frame count must be positive and within the source budget.')
        duration = contract._number(record.get('duration_seconds'), 'Canonical duration')
        if abs(duration-frames/contract.RATE) > 1/contract.RATE:
            raise ValueError('Canonical duration and integer frame count disagree.')
        residual = record.get('reconstruction_relative_rms')
        if residual is not None and contract._number(residual, 'Reconstruction residual') < 0:
            raise ValueError('Reconstruction diagnostic cannot be negative.')
        result_path = contract._path(record['result_path'])
        if result_path.parent != output or result_path.name != 'separation.json':
            raise ValueError('Separation receipt is outside its exact owned output.')
        saved, result_identity = contract._read(result_path)
        if contract._json(saved) != intended:
            raise ValueError('Separation receipt differs from its original saved publication.')
        rows = record.get('stems')
        if (not isinstance(rows, list) or len(rows) != 4
                or any(not isinstance(row, dict) for row in rows)
                or {row.get('name') for row in rows} != set(contract.NAMES)):
            raise ValueError('Exactly four unique named stems are required.')
        canonical = contract._path(record['canonical_path'])
        if canonical.parent != output or canonical.name != 'canonical.wav' or canonical == source:
            raise ValueError('Canonical audio is outside the exact owned derivative location.')
        audio = [(canonical, contract._sha(record['canonical_sha256']))]
        for row in rows:
            name = row['name']
            path = contract._path(row['path'])
            if path.parent != output or path.name != name+'.wav' or path == source:
                raise ValueError('Stem must use its distinct owned named WAV path.')
            if (type(row.get('frames')) is not int or row['frames'] != frames
                    or type(row.get('channels')) is not int or row['channels'] != 2
                    or type(row.get('sample_rate_hz')) is not int or row['sample_rate_hz'] != contract.RATE
                    or contract._number(row.get('time_origin_seconds'), 'Stem origin') != 0
                    or row.get('normalization_applied') is not False
                    or contract._number(row.get('sample_peak'), 'Stem peak') < 0):
                raise ValueError('Stem geometry/origin/gain is inconsistent.')
            audio.append((path, contract._sha(row['sha256'])))
        dependencies = [source_identity, result_identity, *deepcopy(selected['local_assets'])]
        audio_identities = []
        for path, expected_sha in audio:
            identity = contract._file(path)
            if identity['sha256'] != expected_sha:
                raise ValueError('Audio bytes differ from their original publication.')
            audio_identities.append(identity)
        for path, _ in audio:
            observed = scan_audio(path)
            if (not isinstance(observed, dict) or observed.get('finite') is not True
                    or type(observed.get('frames')) is not int or observed['frames'] != frames
                    or type(observed.get('channels')) is not int or observed['channels'] != 2
                    or type(observed.get('sample_rate_hz')) is not int or observed['sample_rate_hz'] != contract.RATE
                    or observed.get('subtype') != 'FLOAT'
                    or contract._number(observed.get('sample_peak'), 'Observed audio peak') < 0):
                raise ValueError('Audio scan contradicts finite aligned FLOAT output geometry.')
            if path != canonical:
                row = next(row for row in rows if Path(row['path']) == path)
                if observed['sample_peak'] != row['sample_peak']:
                    raise ValueError('Stem peak metadata differs from its independently observed peak.')
        verifier.assert_frozen(selected)
        if contract._json(selection) != contract._json(selected) or contract._json(record) != intended:
            raise ValueError('Selection/publication changed inside an audio observer.')
        dependencies.extend(audio_identities)
        for item in dependencies: contract._file(item['path'], item)
        closure = {'policy_version': contract.POLICY, 'source_sha256': source_identity['sha256'],
            'outside_model_band': 'unknown', 'separation_accuracy_verified': False,
            'dependencies': dependencies}
        contract._json(closure)
        return closure
    except (OSError, KeyError, TypeError, UnicodeError) as error:
        raise ValueError('Cannot validate the complete separation publication: '+str(error)) from error


if __name__ == '__main__':
    main_spec = importlib.util.spec_from_file_location('_djai_isolated_main',
        Path(__file__).with_name('isolated_main.py'))
    main_module = importlib.util.module_from_spec(main_spec)
    main_spec.loader.exec_module(main_module)
    main_module.main()
