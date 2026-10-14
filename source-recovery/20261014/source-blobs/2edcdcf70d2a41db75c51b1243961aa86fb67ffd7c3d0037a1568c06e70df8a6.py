"""One outcome-informed fixed-eight diagnostic; no model forward or new decoder."""
import time
NATIVE_CLOCK = time.monotonic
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
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = Path('/workspaces/djai-engine')
ORIGINAL_ARTBEAT = ROOT / 'development/artbeat-eight-assessment-candidate'
MADMOM_REVISION = '27f032e8947204902c675e5e341a3faf5dc86dae'
HELPER_PIN = (22832, 'd1a27921206f7ae296a0153b9adbcb73b33c6d0f1e2660b97a7bda8537e921b4')
CORE_PIN = (7635, '5e37b8eb8a0c7394d8ce269a5f5f95dc475223f833cd315ef4a0dd4669d7655b')
BAR_PIN = (17399, '0c68617107a2b1a2e28b7d9006313cbd6e7e864faa89ca3588d21413697555a4')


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
    expected = ['.venv/bin/python', '-B', str(ORIGINAL_ARTBEAT / 'run_artbeat.py'),
                '--runtime', result['runtime_reference']['path'],
                '--runtime-bytes', str(result['runtime_reference']['bytes']),
                '--runtime-sha256', result['runtime_reference']['sha256'],
                '--selection', result['selection_reference']['path'],
                '--selection-bytes', str(result['selection_reference']['bytes']),
                '--selection-sha256', result['selection_reference']['sha256']]
    if guard['command'] != expected:
        raise ValueError('Actual fixed phase command differs')
    return result


def collect_before_reference(observers, authority, publish, read_reference, compare):
    """The actual all-eight feature barrier, also exercised by finite controls.

    Callbacks are implementation seams, not claims about authentic test receipts.
    Production callbacks below always use the original retained helper/ledger.
    """
    ids = ('02', '03', '04', '05', '06', '15', '16', '23')
    if tuple(observers) != ids or any(not callable(v) for v in observers.values()):
        raise ValueError('Exactly eight ordered original observers required')
    encode = _helper()['encode']
    observations, references, buffers = [], [], []
    for identity in ids:
        authority.stage()
        value = observers[identity]()
        if value.get('id') != identity or value.get('status') != 'observation_complete':
            raise ValueError('Every complete reference-free observation required')
        frozen = encode(value)
        reference = publish(identity, value)
        if (set(reference) != {'path', 'bytes', 'sha256'}
                or reference['bytes'] != len(frozen)
                or reference['sha256'] != hashlib.sha256(frozen).hexdigest()):
            raise ValueError('Reference-free publication must bind its original bytes')
        observations.append(value); references.append(reference); buffers.append(frozen)
    authority.full('before_reference')
    authority.require_reference_gate()
    cases = []
    for identity, value in zip(ids, observations):
        authority.stage(); authority.require_reference_gate()
        if [encode(v) for v in observations] != buffers:
            raise ValueError('Reference-free observations changed before reference access')
        reference = read_reference(identity)
        cases.append(compare(identity, reference, value))
        if [encode(v) for v in observations] != buffers:
            raise ValueError('Reference-free observations changed after reference access')
    return {'observation_references': references, 'cases': cases}


def publish_complete(record, owned, retained, proof, authority, pure_seal=None):
    """Publish only from original ownership and retract on a late proof failure."""
    h = _helper(); owned = Path(owned)
    parents = _directory_owners(owned); result = owned / 'results.json'; owner = None
    try:
        proof()
        payload = h['encode'](record)
        if len(payload) > 16*1024**2 or _directory_owners(owned) != parents:
            raise ValueError('Bounded original diagnostic result required')
        with result.open('xb') as stream:
            original = os.fstat(stream.fileno())
            owner = (original.st_dev, original.st_ino, original.st_mode)
            if not stat.S_ISREG(original.st_mode) or original.st_nlink != 1:
                raise ValueError('Exclusive regular diagnostic result required')
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        reference = h['retain'](result, retained, {'path': str(result), 'bytes': len(payload),
                               'sha256': hashlib.sha256(payload).hexdigest()})
        # All observer-capable proofs precede the final broad file barrier.
        proof(); authority.full('terminal')
        if pure_seal is not None:
            pure_seal()  # Production: original context/buffer comparisons only.
        authority.require_terminal()
        now = result.lstat()
        if ((now.st_dev, now.st_ino, now.st_mode) != owner or now.st_nlink != 1
                or result.is_symlink() or _directory_owners(owned) != parents):
            raise ValueError('Original diagnostic publication owner changed')
        return reference
    except BaseException as error:
        try:
            _retract_owned(result, owner, parents)
        except BaseException as secondary:
            error.add_note('Secondary original result retraction: ' + repr(secondary))
        raise


def publish_observation_record(path, value, retained):
    """Keep the original observation FD owner before any readback callback."""
    h = _helper(); path = Path(path)
    parents = _directory_owners(path.parent); owner = None
    try:
        payload = h['encode'](value)
        if len(payload) > 16*1024**2:
            raise ValueError('Bounded original observation required')
        with path.open('xb') as stream:
            original = os.fstat(stream.fileno())
            owner = (original.st_dev, original.st_ino, original.st_mode)
            if (not stat.S_ISREG(original.st_mode) or original.st_nlink != 1
                    or _directory_owners(path.parent) != parents):
                raise ValueError('Exclusive original observation owner required')
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
        reference = h['retain'](path, retained, {'path':str(path),'bytes':len(payload),
                               'sha256':hashlib.sha256(payload).hexdigest()})
        current = path.lstat()
        if ((current.st_dev,current.st_ino,current.st_mode) != owner
                or current.st_nlink != 1 or path.is_symlink()
                or _directory_owners(path.parent) != parents):
            raise ValueError('Original observation publication was replaced')
        return reference
    except BaseException as error:
        try:
            _retract_owned(path, owner, parents)
        except BaseException as secondary:
            error.add_note('Secondary observation retraction: '+repr(secondary))
        raise


def _decode_channels(path, clock, audio, proof):
    """Consume the genuine native stereo byte stream under the inherited guard."""
    import numpy as np
    count = clock['frames']; expected = count*clock['channels']*4
    blocks = []; seen = 0
    with audio.decoded_stream(path, mono=False) as stream:
        while True:
            proof()
            block = stream.read(min(1024*1024, expected-seen+1))
            if not block:
                break
            seen += len(block)
            if seen > expected:
                raise ValueError('Native source decode exceeds original capacity')
            blocks.append(block)
    proof()
    raw = b''.join(blocks)
    if len(raw) != expected or len(raw) % 8:
        raise ValueError('Complete original native stereo extent required')
    samples = np.frombuffer(raw, dtype='<f4').reshape(-1, 2)
    if not np.isfinite(samples).all():
        raise ValueError('Native source contains nonfinite samples')
    return samples


def run_comparison(*, launch_reference, runtime_admission_reference, authority, selection_reference):
    h = _helper(); retained = authority._retained
    def retain(path, unused=None, expected=None):
        return h['retain'](Path(path), retained, expected)
    def read(ref, unused=None):
        return h['read_json'](ref, retained)
    encode = h['encode']
    runtime = read(runtime_admission_reference)
    rows = {row['path']: row for row in runtime['files']}
    core = _load(HERE/'assessment_core.py', CORE_PIN, '_timing_original_scorer')
    bar = SimpleNamespace(**_load(HERE/'bar_audit.py', BAR_PIN, '_timing_original_features'))
    core_path = HERE/'diagnostic_core.py'; core_ref = runtime['diagnostic_roles']['core']
    if rows.get(str(core_path)) != core_ref:
        raise ValueError('Diagnostic core must be originally admitted')
    d = SimpleNamespace(**_load(core_path, (core_ref['bytes'], core_ref['sha256']), '_timing_diagnostic_core'))
    previous_ref = runtime['previous_artbeat_runtime_reference']; previous = read(previous_ref)
    if ((previous_ref['bytes'], previous_ref['sha256']) !=
            (7807134, '086e4776d680dce0ec763de4543f24c36b46fa2652589881fe248ba774f96e67')
            or any(rows.get(row['path']) != row for row in previous['files'])):
        raise ValueError('Original ART runtime cannot be relabeled or replaced')
    protocol = read(previous['assessment_protocol_reference'])
    method = read(runtime['diagnostic_protocol_reference'])
    if method.get('schema') != 'artbeat-timing-diagnostic-proposal-v1':
        raise ValueError('Original outcome-informed diagnostic method required')
    selection = read(selection_reference); launch = read(launch_reference)
    if (selection.get('schema') != 'artbeat-timing-diagnostic-selection-v1'
            or selection.get('status') != 'root_sealed_diagnostic_selection'
            or selection.get('phase') != 'diagnostic' or selection.get('case_id') is not None):
        raise ValueError('Explicit fixed-eight diagnostic selection required')
    source_admission = read(runtime['artbeat_source_admission_reference'])
    if (source_admission.get('schema') != 'artbeat-eight-source-admission-v1'
            or source_admission.get('status') != 'original_eight_wavs_extracted_not_decoded'
            or source_admission.get('archive_reference') != protocol['archive_reference']
            or source_admission.get('annotation_or_midi_bodies_read') is not False):
        raise ValueError('Original source-only extraction admission required')
    sources = source_admission['sources']
    if [s['id'] for s in sources] != list(d.IDS):
        raise ValueError('All eight original sources required')
    for source, descriptor in zip(sources, protocol['selected_members']):
        ref = retain(source['source_reference']['path'], expected=source['source_reference'])
        member = descriptor['original_audio_member']
        if (ref['bytes'], ref['sha256']) != (member['bytes'], member['sha256']):
            raise ValueError('Exact original source/member association required')
    capacity_result = _read_closed_outcome(selection['capacity_outcome'], read, retain,
                                          previous, previous_ref, 'capacities', None)
    capacities = capacity_result['cases']
    outcomes = selection.get('prediction_outcomes')
    if not isinstance(outcomes, list) or len(outcomes) != 8:
        raise ValueError('All eight closed prediction outcomes required')
    predictions, saved_logits = [], []
    for identity, descriptor in zip(d.IDS, outcomes):
        outcome = _read_closed_outcome(descriptor, read, retain, previous, previous_ref, 'prediction', identity)
        if len(outcome['cases']) != 1:
            raise ValueError('Exactly one original prediction case required')
        case = outcome['cases'][0]; original = read(case['prediction_reference'])
        if original != {k:v for k,v in case.items() if k != 'prediction_reference'}:
            raise ValueError('Original prediction body changed')
        predictions.append(case); saved_logits.append(read(case['logits_reference']))
    core['validate_all_eight'](capacities, predictions, protocol['selected_members'])
    assessment = _read_closed_outcome(selection['assessment_outcome'], read, retain,
                                      previous, previous_ref, 'assessment', None)
    if [c['id'] for c in assessment['cases']] != list(d.IDS):
        raise ValueError('Original complete fixed-eight assessment required')
    original_buffers = tuple(encode(v) for v in (runtime, previous, protocol, method,
                            selection, launch, capacities, predictions, saved_logits, assessment))
    from djai import audio
    from djai.mix_execution import ExecutionContext
    context, bound = ExecutionContext.from_launch(launch_reference['path'], launch_reference['sha256'])
    if (bound != launch or launch['paths'] != [s['source_reference']['path'] for s in sources]
            or bound['execution']['source_identities'] != [{'path':s['source_reference']['path'],
                'size':s['source_reference']['bytes'], 'sha256':s['source_reference']['sha256']} for s in sources]):
        raise ValueError('Original typed launch/source membership differs')
    original_context = (context.started, context.deadline, context.clock, context._supervisor_guard,
                        context.memory_mib, context.available_floor_mib, context._launch)
    original_closure = encode(context._closures); original_launch = encode(context._launch[2])
    owned, owned_parents = None, None
    def pure_seal():
        # No context clock, supervisor, discovery or caller observer follows
        # the terminal full sweep. Compare only the original retained values.
        if (tuple(encode(v) for v in (runtime, previous, protocol, method, selection, bound,
                    capacities, predictions, saved_logits, assessment)) != original_buffers
                or original_closure != encode(context._closures) or original_launch != encode(context._launch[2])
                or original_context != (context.started, context.deadline, context.clock, context._supervisor_guard,
                    context.memory_mib, context.available_floor_mib, context._launch)
                or context._fatal is not None
                or owned is not None and _directory_owners(owned) != owned_parents
                or sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py')) != runtime['source_members']
                or sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').glob('test_*.py')) != runtime['test_members']):
            raise ValueError('Original diagnostic source/context/buffer authority changed')
        if NATIVE_CLOCK() >= original_context[1]:
            raise TimeoutError('Original diagnostic allowance expired during pure final proof')
    def proof():
        context.guard(); context.verify_dependencies(); authority.stage(); pure_seal()
    owned = Path(launch['output_root'])/('artbeat-timing-diagnostic-'+uuid.uuid4().hex)
    owned.mkdir(exist_ok=False)
    owned_parents = _directory_owners(owned)
    observers = {}
    for index, identity in enumerate(d.IDS):
        def observe(index=index, identity=identity):
            proof(); capacity, prediction, logits = capacities[index], predictions[index], saved_logits[index]
            clock = d.validate_saved_clock(capacity, prediction, logits)
            native = _wav_extent(Path(capacity['source_reference']['path']))
            if native != capacity['native_clock']:
                raise ValueError('Original native header/capacity differs')
            samples = _decode_channels(Path(capacity['source_reference']['path']), native, audio, proof)
            features = d.channel_features(samples, native['sample_rate_hz'], bar)
            proof()
            return {'id': identity, 'status': 'observation_complete',
                    'source_reference': capacity['source_reference'], 'native_clock': native,
                    'clock_observation': clock, 'original_logits_reference': prediction['logits_reference'],
                    'original_prediction_reference': prediction['prediction_reference'],
                    'features': features,
                    'logit_peaks': {k:bar.maxima(logits[k]) for k in ('beat_logits','downbeat_logits')},
                    'prediction_support': d.event_support(prediction['beats_seconds'], logits, features, bar),
                    'new_forward_passes': 0, 'new_decoder_passes': 0, 'provider_qualification': 'unknown'}
        observers[identity] = observe
    def publish_observation(identity, value):
        proof()
        return publish_observation_record(owned/(identity+'-observation.json'), value, retained)
    archive_ref = {k:protocol['archive_reference'][k] for k in ('path','bytes','sha256')}
    label_total = 0
    def read_reference(identity):
        nonlocal label_total
        proof(); authority.require_reference_gate()
        retain(archive_ref['path'], expected=archive_ref)
        if tuple(protocol['archive_reference']['physical']) != h['physical'](Path(archive_ref['path']))[0]:
            raise ValueError('Original archive physical epoch changed')
        index = d.IDS.index(identity); member = protocol['selected_members'][index]['csv_member']
        with zipfile.ZipFile(archive_ref['path']) as archive:
            if len(archive.namelist()) != len(set(archive.namelist())) or len(archive.namelist()) > 512:
                raise ValueError('Original bounded archive catalog required')
            info = archive.getinfo(member['name'])
            if (info.file_size != member['bytes'] or info.compress_size != member['compressed_bytes']
                    or info.compress_type != member['compression_type'] or f'{info.CRC:08x}' != member['crc32']
                    or not 0 < info.file_size <= 65536):
                raise ValueError('Original reference member changed')
            with archive.open(info) as stream:
                labels = stream.read(65537)
        label_total += len(labels)
        if (label_total > 524288 or len(labels) != member['bytes']
                or hashlib.sha256(labels).hexdigest() != member['sha256']):
            raise ValueError('Original bounded reference bytes changed')
        return core['parse_reference'](labels, capacities[index]['native_clock'])
    def compare(identity, reference, observation):
        index = d.IDS.index(identity); capacity, prediction = capacities[index], predictions[index]
        old = assessment['cases'][index]
        if (old['source_reference'] != capacity['source_reference']
                or old['prediction_reference'] != prediction['prediction_reference']
                or old['csv_member_reference'] != protocol['selected_members'][index]['csv_member']
                or old['status'] != 'publisher_timestamp_agreement_measured'):
            raise ValueError('Original assessment association changed')
        events = d.describe_events(reference, core['prediction_times'](prediction['beats_seconds'], capacity['native_clock']),
                                   core['capacity_duration'](capacity['native_clock']), core['match_timestamp_agreement'])
        if events['original_scores'] != old['scores']:
            raise ValueError('Frozen assessment cannot be rescored or repaired')
        proof()
        return {'id':identity, 'status':'descriptive_original_coordinate_evidence',
                'source_reference':capacity['source_reference'], 'events':events,
                'reference_support':d.event_support(reference,saved_logits[index],observation['features'],bar),
                'origin_or_phase_diagnosis':'unknown', 'provider_qualification':'unknown'}
    observations = collect_before_reference(observers, authority, publish_observation, read_reference, compare)
    record = {'schema':'artbeat-timing-diagnostic-result-v1','status':'diagnostic_complete',
              'phase':'diagnostic','case_id':None,'runtime_reference':runtime_admission_reference,
              'selection_reference':selection_reference,'protocol_reference':runtime['diagnostic_protocol_reference'],
              'original_assessment_reference':selection['assessment_outcome']['result_reference'],
              'new_forward_passes':0,'new_decoder_passes':0,'provider_qualification':'unknown',
              'outcome_informed_not_held_out':True, **observations}
    return publish_complete(record, owned, retained, proof, authority, pure_seal)
