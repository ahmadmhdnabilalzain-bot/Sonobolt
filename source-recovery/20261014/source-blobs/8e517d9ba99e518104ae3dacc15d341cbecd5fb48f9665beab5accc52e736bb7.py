"""Inactive root-controlled capacity/prediction/reference phases; no defaults.

One fixed final0+DBN prediction per source, all-eight barrier before CSV values.
Numerical and project imports occur only after the bootstrap's full admission.
"""
import time
NATIVE_CLOCK = time.monotonic
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import uuid
import zipfile
from fractions import Fraction

HERE = Path(__file__).resolve().parent
ROOT = Path('/workspaces/djai-engine')
MADMOM_REVISION = '27f032e8947204902c675e5e341a3faf5dc86dae'
HELPER_PIN = (22832, 'd1a27921206f7ae296a0153b9adbcb73b33c6d0f1e2660b97a7bda8537e921b4')
CORE_PIN = (7635, '5e37b8eb8a0c7394d8ce269a5f5f95dc475223f833cd315ef4a0dd4669d7655b')


def _load(path, pin, name):
    with path.open('rb') as stream:
        raw = stream.read(pin[0] + 1)
    if (len(raw), hashlib.sha256(raw).hexdigest()) != pin:
        raise ValueError('Exact reviewed helper buffer required')
    namespace = {'__name__': name, '__file__': str(path)}
    exec(compile(raw, str(path), 'exec'), namespace)
    return namespace


def _helper():
    return _load(HERE / 'original-measure_b03.py.txt', HELPER_PIN, '_artbeat_original_helpers')


def _directory_owners(path):
    result = []
    for p in (path, *path.parents):
        s = p.lstat()
        if p.is_symlink() or p.resolve() != p or not stat.S_ISDIR(s.st_mode):
            raise ValueError('Original publication directory required')
        result.append((str(p), s.st_dev, s.st_ino, s.st_mode))
    return tuple(result)


def _retract_owned(path, owner, parents):
    if owner is None:
        return
    try:
        s = path.lstat()
    except FileNotFoundError:
        return
    if ((s.st_dev, s.st_ino, s.st_mode) == owner and s.st_nlink == 1
            and stat.S_ISREG(s.st_mode) and not path.is_symlink() and path.resolve() == path
            and _directory_owners(path.parent) == parents):
        path.unlink()


def _wav_extent(path):
    """Header-only independent PCM extent; no sample-body interpretation."""
    with path.open('rb') as stream:
        header = stream.read(12)
        if len(header) != 12 or header[:4] != b'RIFF' or header[8:] != b'WAVE':
            raise ValueError('Bounded original RIFF WAV required')
        size = path.stat().st_size
        if struct.unpack('<I', header[4:8])[0] + 8 != size:
            raise ValueError('RIFF file extent differs')
        fmt = data = None
        for _ in range(128):
            raw = stream.read(8)
            if not raw:
                break
            if len(raw) != 8:
                raise ValueError('Truncated RIFF chunk')
            name, length = struct.unpack('<4sI', raw)
            if stream.tell() + length + length % 2 > size:
                raise ValueError('RIFF chunk extent exceeds original file')
            if name == b'fmt ':
                if fmt is not None or not 16 <= length <= 65536:
                    raise ValueError('One bounded original PCM format required')
                value = stream.read(length); fmt = struct.unpack('<HHIIHH', value[:16])
            elif name == b'data':
                if data is not None:
                    raise ValueError('One original data chunk required')
                data = length; stream.seek(length, 1)
            else:
                stream.seek(length, 1)
            stream.seek(length % 2, 1)
        if stream.tell() != size or fmt is None or data is None:
            raise ValueError('Complete bounded RIFF metadata required')
    code, channels, rate, byte_rate, align, bits = fmt
    if (code not in (1, 3) or bits not in (8, 16, 24, 32, 64)
            or align != channels * (bits // 8) or byte_rate != rate * align
            or not align or data % align):
        raise ValueError('Unsupported or inconsistent original PCM encoding')
    return {'frames': data // align, 'sample_rate_hz': rate, 'channels': channels,
            'encoding': {'wav_format_code': code, 'bits_per_sample': bits,
                         'block_align': align, 'data_bytes': data}}


def _read_closed_outcome(descriptor, read, retain, runtime, runtime_reference, phase, case_id):
    """Literal original guard/footer association, not a caller success boolean."""
    result = read(descriptor['result_reference'], None)
    guard = read(descriptor['guard_reference'], None)
    for role in ('stdout', 'stderr'):
        ref = descriptor[role + '_reference']; retain(ref['path'], None, ref)
        if guard.get(role + '_sha256') != ref['sha256']:
            raise ValueError('Original outcome stream association changed')
    stdout = Path(descriptor['stdout_reference']['path']).read_bytes()
    footer = json.loads(stdout)
    if (guard.get('status') != 'complete' or guard.get('returncode') != 0
            or guard.get('source_inventory_unchanged') is not True
            or guard.get('limits') != {'process_tree_mib': 3072, 'available_floor_mib': 256,
                                      'deadline_seconds': 600, 'minimum_launch_mib': 1536}
            or footer.get('terminal_artbeat_phase_complete') is not True
            or footer.get('result_reference') != descriptor['result_reference']
            or footer.get('original_started_monotonic') != guard['execution']['started_monotonic']
            or footer.get('original_deadline_monotonic') != guard['execution']['deadline_monotonic']
            or guard['execution']['deadline_monotonic'] != guard['execution']['started_monotonic'] + 600
            or result.get('phase') != phase or result.get('case_id') != case_id
            or result.get('runtime_reference') != runtime_reference
            or result.get('protocol_reference') != runtime['assessment_protocol_reference']
            or result.get('status') != 'phase_complete'
            or type(guard.get('elapsed_seconds')) not in (int, float)
            or not math.isfinite(guard['elapsed_seconds']) or not 0 <= guard['elapsed_seconds'] <= 600
            or type(guard.get('peak_process_tree_rss_mib')) not in (int, float)
            or not math.isfinite(guard['peak_process_tree_rss_mib']) or not 0 <= guard['peak_process_tree_rss_mib'] <= 3072):
        raise ValueError('Actual complete phase guard/footer required')
    admitted = {r['path']: r for r in runtime['files']}
    if guard.get('source_hashes_at_launch') != {str(ROOT / n): admitted[str(ROOT / n)]['sha256'] for n in runtime['source_members']}:
        raise ValueError('Original phase source epoch changed')
    expected = ['.venv/bin/python', '-B', str(HERE / 'run_artbeat.py'),
                '--runtime', result['runtime_reference']['path'],
                '--runtime-bytes', str(result['runtime_reference']['bytes']),
                '--runtime-sha256', result['runtime_reference']['sha256'],
                '--selection', result['selection_reference']['path'],
                '--selection-bytes', str(result['selection_reference']['bytes']),
                '--selection-sha256', result['selection_reference']['sha256']]
    if guard['command'] != expected:
        raise ValueError('Actual fixed phase command differs')
    return result


def run_comparison(*, launch_reference, runtime_admission_reference, authority, selection_reference):
    h = _helper(); core = _load(HERE / 'assessment_core.py', CORE_PIN, '_artbeat_core')
    retained = authority._retained
    def retain(path, unused=None, expected=None):
        return h['retain'](Path(path), retained, expected)
    def read(ref, unused=None):
        return h['read_json'](ref, retained)
    encode, publish = h['encode'], h['publish']
    runtime = read(runtime_admission_reference); protocol = read(runtime['assessment_protocol_reference'])
    selection = read(selection_reference); launch = read(launch_reference)
    original_buffers = tuple(encode(v) for v in (runtime, protocol, selection, launch))
    if (selection.get('status') != 'root_sealed_phase_selection'
            or selection.get('schema') != 'artbeat-fixed-phase-selection-v1'
            or selection.get('phase') not in ('capacities', 'prediction', 'assessment')):
        raise ValueError('Explicit reviewed phase selection required')
    phase, case_id = selection['phase'], selection.get('case_id')
    if (case_id not in core['IDS'] if phase == 'prediction' else case_id is not None):
        raise ValueError('Fixed phase/case identity required')
    source_admission = read(runtime['artbeat_source_admission_reference'])
    if (source_admission.get('schema') != 'artbeat-eight-source-admission-v1'
            or source_admission.get('status') != 'original_eight_wavs_extracted_not_decoded'
            or source_admission.get('archive_reference') != protocol['archive_reference']
            or source_admission.get('annotation_or_midi_bodies_read') is not False):
        raise ValueError('Original source-only extraction admission required')
    sources = source_admission['sources']
    if [c['id'] for c in sources] != list(core['IDS']):
        raise ValueError('Exact eight source admission required')
    for source, descriptor in zip(sources, protocol['selected_members']):
        ref = retain(source['source_reference']['path'], expected=source['source_reference'])
        member = descriptor['original_audio_member']
        if (ref['bytes'], ref['sha256']) != (member['bytes'], member['sha256']):
            raise ValueError('Original selected audio changed')
    from djai import audio
    from djai.mix_execution import ExecutionContext
    context, bound = ExecutionContext.from_launch(launch_reference['path'], launch_reference['sha256'])
    if bound != launch:
        raise ValueError('Original typed launch differs')
    expected_paths = [s['source_reference']['path'] for s in sources]
    if launch['paths'] != expected_paths or bound['execution']['source_identities'] != [
            {'path':s['source_reference']['path'], 'size':s['source_reference']['bytes'],
             'sha256':s['source_reference']['sha256']} for s in sources]:
        raise ValueError('Original phase source membership changed')
    original_context = (context.started, context.deadline, context.clock, context._supervisor_guard,
                        context.memory_mib, context.available_floor_mib, context._launch)
    original_closure = encode(context._closures); original_launch = encode(context._launch[2])
    def proof():
        context.guard(); context.verify_dependencies(); authority.stage()
        if (tuple(encode(v) for v in (runtime, protocol, selection, bound)) != original_buffers
                or original_closure != encode(context._closures) or original_launch != encode(context._launch[2])
                or original_context != (context.started, context.deadline, context.clock, context._supervisor_guard,
                    context.memory_mib, context.available_floor_mib, context._launch)
                or context._fatal is not None
                or sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'src/djai').rglob('*.py')) != runtime['source_members']
                or sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / 'tests').glob('test_*.py')) != runtime['test_members']):
            raise ValueError('Original buffers/context changed')
    owned = Path(launch['output_root']) / ('artbeat-' + phase + '-' + uuid.uuid4().hex)
    owned.mkdir(exist_ok=False); parents = _directory_owners(owned)
    result_path, owner = owned / 'results.json', None
    record = {'schema': 'artbeat-fixed-phase-result-v1', 'status': 'running', 'phase': phase,
              'case_id': case_id, 'runtime_reference': runtime_admission_reference,
              'selection_reference': selection_reference, 'protocol_reference': runtime['assessment_protocol_reference'],
              'provider_qualification': 'unknown', 'reference_target': 'publisher_timestamp_agreement', 'cases': []}
    try:
        proof()
        if phase == 'capacities':
            for source in sources:
                proof(); ref = source['source_reference']; header = _wav_extent(Path(ref['path']))
                decoded = audio.native_decoded_timeline(Path(ref['path']), expected_sha256=ref['sha256'])['source_timeline']
                if any(header[k] != decoded[k] for k in ('frames', 'sample_rate_hz', 'channels')):
                    raise ValueError('Independent RIFF/native decoded capacity differs')
                core['capacity_duration'](header)
                record['cases'].append({'id': source['id'], 'status': 'capacity_complete',
                                        'source_reference': ref, 'native_clock': header,
                                        'independent_extent_verification': 'original_RIFF_and_native_decoded_frame_count'})
        else:
            capacities = _read_closed_outcome(selection['capacity_outcome'], read, retain, runtime, runtime_admission_reference, 'capacities', None)['cases']
            if ([c['id'] for c in capacities] != list(core['IDS'])
                    or any(c['source_reference'] != s['source_reference'] for c, s in zip(capacities, sources))):
                raise ValueError('All eight independent capacities required first')
            if phase == 'prediction':
                import torch
                from beat_this.inference import Audio2Frames
                from beat_this.model.postprocessor import Postprocessor
                source = next(c for c in sources if c['id'] == case_id)
                capacity = next(c for c in capacities if c['id'] == case_id)
                if capacity['source_reference'] != source['source_reference']:
                    raise ValueError('Original presealed capacity source changed')
                model = runtime['checkpoint_reference']
                if (model['bytes'], model['sha256']) != (81058141, '8c328b45f59d8dd3dff219253ff6a8d6482be57d0133a29140e2febbf8eb8331'):
                    raise ValueError('Only explicit acquired final0 is admitted')
                torch.set_num_threads(4)
                forward = Audio2Frames(checkpoint_path=model['path'], device='cpu', float16=False)
                decoder = Postprocessor(type='dbn', fps=50)
                proof(); meta, _, mono, _ = audio.load_audio(Path(source['source_reference']['path']))
                if meta['sha256'] != source['source_reference']['sha256']:
                    raise ValueError('Native inference source changed')
                beat, down = forward(mono, audio.ANALYSIS_RATE)
                if (beat.ndim != 1 or down.shape != beat.shape or not 0 < beat.numel() <= 60001
                        or not torch.isfinite(beat).all() or not torch.isfinite(down).all()):
                    raise ValueError('Finite bounded official logit vectors required')
                logits = {'source_reference': source['source_reference'], 'model_reference': model,
                          'native_clock': capacity['native_clock'], 'fps': 50,
                          'analysis_sample_rate_hz': audio.ANALYSIS_RATE, 'actual_analysis_samples': int(mono.size),
                          'feature_clock': 'official frame k at k/50 seconds; no duration-ratio fit',
                          'beat_logits': beat.detach().cpu().tolist(), 'downbeat_logits': down.detach().cpu().tolist()}
                logit_ref = publish(owned / 'logits.json', logits, retained)
                frozen = encode(logits); saved = read(logit_ref)
                if encode(saved) != frozen:
                    raise ValueError('Original logits cannot be rebased')
                proof(); beats, downbeats = decoder(torch.tensor(saved['beat_logits'], dtype=torch.float32),
                                                   torch.tensor(saved['downbeat_logits'], dtype=torch.float32))
                raw = h['events'](beats.tolist()); raw_down = h['events'](downbeats.tolist())
                duration = core['capacity_duration'](capacity['native_clock'])
                projected = [v for v in raw if Fraction(str(v)) <= duration]
                core['prediction_times'](projected, capacity['native_clock'])
                case = {'id': case_id, 'status': 'prediction_complete', 'configuration': core['CONFIGURATION'],
                        'model_reference': model,
                        'source_reference': source['source_reference'], 'native_clock': capacity['native_clock'],
                        'logits_reference': logit_ref, 'beats_seconds': projected,
                        'raw_beats_seconds': raw, 'raw_downbeats_seconds': raw_down,
                        'provider_qualification': 'unknown', 'new_forward_passes': 1}
                prediction_ref = publish(owned / 'prediction.json', case, retained)
                case['prediction_reference'] = prediction_ref; record['cases'] = [case]
            else:
                outcomes = selection.get('prediction_outcomes')
                if not isinstance(outcomes, list) or len(outcomes) != 8:
                    raise ValueError('All eight closed prediction guards required')
                predictions = []
                for identity, descriptor in zip(core['IDS'], outcomes):
                    result = _read_closed_outcome(descriptor, read, retain, runtime, runtime_admission_reference, 'prediction', identity)
                    if len(result['cases']) != 1:
                        raise ValueError('One fixed prediction per original source required')
                    case = result['cases'][0]
                    original = read(case['prediction_reference'])
                    if original != {k: v for k, v in case.items() if k != 'prediction_reference'}:
                        raise ValueError('Prediction authority differs from sealed original')
                    retain(case['logits_reference']['path'], expected=case['logits_reference'])
                    predictions.append(case)
                core['validate_all_eight'](capacities, predictions, protocol['selected_members'])
                proof(); authority.full('before_reference'); authority.require_reference_gate()
                archive_original = protocol['archive_reference']
                archive_ref = {k:archive_original[k] for k in ('path','bytes','sha256')}
                retain(archive_ref['path'], expected=archive_ref)
                if tuple(archive_original['physical']) != h['physical'](Path(archive_ref['path']))[0]:
                    raise ValueError('Original acquired ZIP physical leaf changed')
                total = 0
                with zipfile.ZipFile(archive_ref['path']) as z:
                    if len(z.namelist()) != len(set(z.namelist())) or len(z.namelist()) > 512:
                        raise ValueError('Original unique bounded ZIP catalog required')
                    for capacity, prediction, descriptor in zip(capacities, predictions, protocol['selected_members']):
                        proof(); authority.require_reference_gate(); member = descriptor['csv_member']; info = z.getinfo(member['name'])
                        if (info.file_size != member['bytes'] or info.compress_size != member['compressed_bytes']
                                or info.compress_type != member['compression_type'] or f'{info.CRC:08x}' != member['crc32']
                                or not 0 < info.file_size <= 65536):
                            raise ValueError('Original exact CSV descriptor differs')
                        with z.open(info) as stream:
                            labels = stream.read(65537)
                        total += len(labels)
                        if total > 524288 or len(labels) != member['bytes'] or hashlib.sha256(labels).hexdigest() != member['sha256']:
                            raise ValueError('Original bounded CSV bytes differ')
                        case = {'id': descriptor['id'], 'source_reference': capacity['source_reference'],
                                'csv_member_reference': member, 'prediction_reference': prediction['prediction_reference']}
                        try:
                            reference = core['parse_reference'](labels, capacity['native_clock'])
                            values = core['prediction_times'](prediction['beats_seconds'], capacity['native_clock'])
                            case.update(status='publisher_timestamp_agreement_measured', scores=core['match_timestamp_agreement'](reference, values))
                        except core['UnsupportedReference'] as error:
                            case.update(status='unsupported_reference', reason=str(error), scores=None)
                        record['cases'].append(case)
        if phase != 'assessment':
            proof(); authority.full('before_reference')  # no labels are opened in these phases
        proof(); record['status'] = 'phase_complete'; payload = encode(record)
        if len(payload) > 16 * 1024**2 or _directory_owners(owned) != parents:
            raise ValueError('Bounded original result publication required')
        with result_path.open('xb') as stream:
            s = os.fstat(stream.fileno()); owner = (s.st_dev, s.st_ino, s.st_mode)
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        result_ref = retain(result_path, expected={'path': str(result_path), 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()})
        proof(); authority.full('terminal'); proof(); authority.require_terminal()
        s = result_path.lstat()
        if ((s.st_dev, s.st_ino, s.st_mode) != owner or s.st_nlink != 1
                or result_path.is_symlink() or _directory_owners(owned) != parents):
            raise ValueError('Original terminal result owner changed')
        return result_ref
    except BaseException as error:
        try:
            _retract_owned(result_path, owner, parents)
        except BaseException as secondary:
            error.add_note('Secondary owned result retraction error: ' + repr(secondary))
        raise
