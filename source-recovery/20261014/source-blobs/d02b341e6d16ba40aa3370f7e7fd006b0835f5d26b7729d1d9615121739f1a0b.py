"""Private joint-component offline timemap execution; numerical admission is separate.

The exact original event is reconstructed from its TEST-bound clock inputs.
Measured output length is authoritative; no padding or trimming hides failure.
"""
from contextlib import ExitStack
from copy import deepcopy
from fractions import Fraction
import hashlib
import os
from pathlib import Path
import re
import subprocess
import time
import uuid

from .intro_contract import (_buffer, _digest, _file_hash, _integer, _number,
                             _proof, _read, _source, _stamp, _verify)
from .set_clock import event_authority
from .decision_authority import require_decision,unique_original_proofs

COMPONENT_LAYOUT = ['drums_left','drums_right','bass_left','bass_right','other_left','other_right']
RATE = 44100
BACKEND_SHA256 = 'b3e2bc683416a46bee11133816ee656c1e8aa18397bfc3611bc64776c4f973bf'
VERSION_SHA256 = '905360921e63f419d6a111dd3216bf28402f367ab9aa69444d80e97419600d80'
HELP_SHA256 = 'af6ae3725ff4813c8ee90778dcffcb36fbcfaf26241de1434309c118ab43a08c'
NATIVE_CLOCK = time.monotonic


def _ref(path):
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': _file_hash(path)}


def _receipt_proof(path):
    """Bound native stdout may be empty; input authority sizes stay positive."""
    original = _stamp(path)
    proof = {**_ref(path), 'physical': original}
    _verify([proof])
    return proof


def _diagnostics(path, *, input_frames, expected_frames, original_receipt):
    with path.open('rb') as handle:
        raw = handle.read(1024*1024+1)
    if len(raw) > 1024*1024:
        raise ValueError('Native variable diagnostics exceed the bounded receipt.')
    if (str(path) != original_receipt['path'] or len(raw) != original_receipt['bytes']
            or hashlib.sha256(raw).hexdigest() != original_receipt['sha256']):
        raise ValueError('Parsed diagnostics differ from the original native receipt buffer.')
    _verify([original_receipt])
    # The genuine CLI reports frame-count error even on a successful run.
    # Admit that ONE exact zero-error summary, never an arbitrary ERROR notice.
    numeric = rb'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
    pattern = re.compile(rb'\s*in: (\d+), out: (\d+), ratio: ('+numeric+
                         rb'), ideal output: (\d+), error: ([+-]?\d+)\s*')
    summaries = []
    for line in raw.splitlines():
        summary = pattern.fullmatch(line)
        lower = line.lower()
        if any(text in lower for text in (b'clipping', b'reduced gain', b'restarting', b'clamp', b'warning', b'notice')):
            raise ValueError('Native backend clipped or changed gain internally.')
        if summary is not None:
            incoming, outgoing, ratio, ideal, error = summary.groups()
            ratio = _number(float(ratio), 'measured backend ratio', 1e-12, 1e6)
            row = {'input_frames': int(incoming), 'output_frames': int(outgoing),
                   'descriptive_ratio': ratio, 'ideal_frames': int(ideal), 'error_frames': int(error)}
            if (row['input_frames'] != input_frames or row['output_frames'] != expected_frames
                    or row['ideal_frames'] != expected_frames or row['error_frames'] != 0):
                raise ValueError('Native summary contradicts the exact planned event frame count.')
            summaries.append(row)
        elif b'error:' in lower:
            raise ValueError('Native backend emitted an actual error notice.')
    if len(summaries) != 1:
        raise ValueError('One genuine zero-error native frame summary is required.')
    return summaries[0]


def _new(path):
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Variable deck output must have a direct absolute owned path.')
    path.parent.mkdir(parents=True, exist_ok=True)
    for parent in path.parents:
        if parent.is_symlink() or parent.resolve() != parent or not parent.is_dir():
            raise ValueError('Variable deck output ancestor is indirect.')
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    original = os.fstat(fd)
    os.close(fd)
    return original.st_dev, original.st_ino



def prepare_clock_asset(source_reference, destination, *, event, backend_reference, decision_authority=None):
    started = NATIVE_CLOCK()
    import numpy as np
    import soundfile as sf
    original = _buffer([source_reference, event, backend_reference])
    allowance = _number(backend_reference.get('execution_budget_seconds'), 'inherited execution allowance', 1e-12, 600)
    deadline = started+allowance
    target = Path(destination)
    owned = None
    code = Path(__file__).resolve()
    proofs = [_proof(_ref(code))]+(event_authority(event) if decision_authority is None
        else require_decision(decision_authority).require_event(event))
    source_proof = _source(source_reference); proofs.append(source_proof)
    if source_reference['sample_rate_hz'] != RATE or source_reference['channels'] not in (2, 6):
        raise ValueError('Connected event requires the admitted 44100 stereo or six-component clock.')
    channels = source_reference['channels']
    backend = _proof(backend_reference); proofs.append(backend)
    if (backend['path'] != '/usr/bin/rubberband' or backend['sha256'] != BACKEND_SHA256
            or backend_reference.get('version') != '3.1.2'
            or backend_reference.get('version_output_sha256') != VERSION_SHA256
            or backend_reference.get('help_output_sha256') != HELP_SHA256
            or backend_reference.get('capability') != 'rubberband_offline_timemap'):
        raise ValueError('Variable backend differs from the fixed observed native executable.')
    knots = event['source_to_output_keyframes']
    first, last = knots[0]['source_frame'], knots[-1]['source_frame']
    expected = event['output_end_frame']-event['output_start_frame']
    _integer(first, 'event source start', 0, source_reference['frames'])
    _integer(last, 'event source end', first+1, source_reference['frames'])
    _integer(expected, 'event output frames', 1, 1200*RATE)
    if event['asset_kind'] == 'original':
        if source_reference != event['asset_reference']:
            raise ValueError('Actual event original asset differs from the clock authority.')
    else:
        manifest, proof = _read(source_reference.get('component_manifest_reference')); proofs.append(proof)
        if (channels != 6 or manifest.get('schema') != 'generated-component-pack-v1'
                or manifest.get('status') != 'complete_test_control'
                or manifest.get('channel_layout') != COMPONENT_LAYOUT
                or manifest.get('window') != event['clock_inputs']['prepared_entry_bar_window']
                or source_reference.get('window_sha256') != event['clock_inputs']['prepared_entry_bar_window']['window_sha256']
                or any(manifest.get(k) != source_reference.get(k) for k in ('path','bytes','sha256','frames','sample_rate_hz','channels'))):
            raise ValueError('Six-channel asset lacks its original aligned generated-component publication.')
        for row in manifest.get('retained_dependencies', []):
            declared = _proof(row)
            if 'physical' in row and _buffer(row['physical']) != _buffer(declared['physical']):
                raise ValueError('Original component dependency identity changed.')
            proofs.append(declared)
    if NATIVE_CLOCK() >= deadline:
        raise TimeoutError('Original variable-deck allowance expired during admission.')
    return _execute_clock_asset(source_reference, destination, event=event, backend_reference=backend_reference,
        source_proof=source_proof, proofs=proofs, deadline=deadline, original=original)


def _execute_clock_asset(source_reference, destination, *, event, backend_reference, source_proof, proofs, deadline, original):
    """Shared timemap PCM kernel; admission belongs to the separate wrappers."""
    import numpy as np
    import soundfile as sf
    target=Path(destination); owned=None
    channels=source_reference["channels"]; backend=backend_reference
    knots=event["source_to_output_keyframes"]
    first,last=knots[0]["source_frame"],knots[-1]["source_frame"]
    expected=event["output_end_frame"]-event["output_start_frame"]
    try:
        owned = _new(target)
        work = target.parent/('variable-event-'+uuid.uuid4().hex)
        work.mkdir(mode=0o700)
        segment = work/'original-scaled.wav'
        mapping = work/'original-timemap.txt'
        raw_output = work/'backend-output.wav'
        stdout_path = work/'backend-stdout.txt'; stderr_path = work/'backend-stderr.txt'
        # One common reversible gain over this entire occurrence prevents the
        # CLI's built-in clipping restart or its final clamp. No stem is given
        # an independent normalization and no output loudness is chosen here.
        peak = 0.
        with sf.SoundFile(source_proof['path']) as reader:
            reader.seek(first); remaining = last-first
            while remaining:
                block = reader.read(min(16384, remaining), dtype='float64', always_2d=True)
                if block.shape[1] != channels or not len(block) or not np.isfinite(block).all():
                    raise ValueError('Original event PCM is incomplete or nonfinite.')
                peak = max(peak, float(np.max(np.abs(block)))); remaining -= len(block)
        if peak > 1e6:
            raise ValueError('Original variable event PCM amplitude is absurd.')
        divisor = max(1., peak/.0625)
        _new(segment)
        with sf.SoundFile(source_proof['path']) as reader, sf.SoundFile(segment, 'w', samplerate=RATE,
                channels=channels, format='WAV', subtype='FLOAT') as writer:
            reader.seek(first); remaining = last-first
            while remaining:
                block = reader.read(min(16384, remaining), dtype='float64', always_2d=True)
                if block.shape[1] != channels or not len(block) or not np.isfinite(block).all():
                    raise ValueError('Original PCM changed while preparing backend input.')
                writer.write(block/divisor); remaining -= len(block)
        relative_knots = [(k['source_frame']-first, k['output_frame']-event['output_start_frame']) for k in knots]
        if relative_knots[0] != (0,0) or any(s <= 0 or o <= 0 for s,o in relative_knots[1:]):
            raise ValueError('Native timemap requires implicit zero origin and positive remaining anchors.')
        with mapping.open('xb') as handle:
            handle.write(''.join(f'{s} {o}\n' for s,o in relative_knots[1:]).encode('ascii'))
        proofs += [_proof(_ref(segment)), _proof(_ref(mapping))]
        raw_owned = _new(raw_output)
        _verify(unique_original_proofs(proofs))
        remaining = deadline-NATIVE_CLOCK()
        if remaining <= 0:
            raise TimeoutError('Original allowance expired before variable backend Popen.')
        command = [backend['path'], '-3', '-p', '0', '-t', format(float(Fraction(expected, last-first)), '.17g'),
                   '-M', str(mapping), str(segment), str(raw_output)]
        with stdout_path.open('xb') as stdout, stderr_path.open('xb') as stderr:
            completed = subprocess.run(command, stdout=stdout, stderr=stderr,
                                       timeout=remaining, check=False)
        if stdout_path.stat().st_size > 1024*1024:
            raise ValueError('Native variable backend diagnostics exceed the bounded receipt.')
        if stderr_path.stat().st_size > 1024*1024:
            raise ValueError('Native variable backend diagnostics exceed the bounded receipt.')
        if completed.returncode != 0:
            raise ValueError('Native variable backend failed.')
        native_receipts = [_receipt_proof(raw_output), _receipt_proof(stdout_path), _receipt_proof(stderr_path)]
        summary = _diagnostics(stderr_path, input_frames=last-first, expected_frames=expected,
                               original_receipt=native_receipts[-1])
        header = sf.info(raw_output)
        raw_identity = raw_output.lstat()
        if (raw_identity.st_dev, raw_identity.st_ino) != raw_owned:
            raise ValueError('Native backend output ownership changed.')
        if (header.frames, header.samplerate, header.channels, header.subtype) != (expected,RATE,channels,'FLOAT'):
            raise ValueError('Measured native variable output clock differs from the exact planned event.')
        proofs += native_receipts
        _verify(native_receipts)
        with sf.SoundFile(raw_output) as reader, sf.SoundFile(target, 'w', samplerate=RATE,
                channels=channels, format='WAV', subtype='FLOAT') as writer:
            while reader.tell() < reader.frames:
                block = reader.read(16384, dtype='float64', always_2d=True)
                if not len(block) or not np.isfinite(block).all() or float(np.max(np.abs(block))) >= 1:
                    raise ValueError('Raw variable output is incomplete/nonfinite or reached the CLI clamp.')
                restored = block*divisor
                if not np.isfinite(restored).all() or float(np.max(np.abs(restored))) > 1e6:
                    raise ValueError('Restored original variable output amplitude is invalid.')
                writer.write(restored)
        output = _proof(_ref(target)); proofs.append(output)
        if tuple(output['physical'][:2]) != owned:
            raise ValueError('Final variable output ownership changed.')
        result = {'schema': 'connected-clock-asset-execution-v2', 'status': 'complete', **_ref(target),
                  'frames': expected, 'sample_rate_hz': RATE, 'channels': channels,
                  'event': deepcopy(event), 'source_reference': deepcopy(source_reference),
                  'backend_reference': deepcopy(backend_reference), 'timemap_reference': _ref(mapping),
                  'backend_input_reference': _ref(segment), 'raw_output_reference': _ref(raw_output),
                  'timemap_adapter': {'policy': 'rubberband-r3-implicit-zero-origin-v1',
                      'original_event_sha256': event['event_sha256'],
                      'implicit_origin': {'source_frame':0,'output_frame':0},
                      'original_relative_keyframes_sha256': _digest([
                          {'source_frame':s,'output_frame':o} for s,o in relative_knots]),
                      'backend_positive_keyframe_count':len(relative_knots)-1},
                  'stdout_reference': _ref(stdout_path), 'stderr_reference': _ref(stderr_path),
                  'command': command, 'returncode': completed.returncode,
                  'native_frame_summary': summary,
                  'raw_output_frames': header.frames, 'tail_correction_frames': 0,
                  'common_reversible_scale': {'input_divisor': divisor, 'output_multiplier': divisor,
                                              'original_event_peak': peak, 'independent_stem_normalization': False},
                  'executed_anchor_evidence': {'status': 'unknown', 'reason': 'No independent transient anchor estimator was run.'},
                  'transform_uncertainty': {'status': 'unknown', 'reason': 'Planned knots are not phoneme-placement measurements.'},
                  'retained_dependencies': unique_original_proofs(proofs),
                  'limitations': ['Runtime pitch, internal beat placement and high-amplitude linearity require the separate real-audio gate.',
                                  'Remaining allowance is an explicit primitive caller boundary; connected original-job grant admission is separate.']}
        if _buffer([source_reference,event,backend_reference]) != original:
            raise ValueError('Original variable execution inputs changed.')
        _buffer(result)
        # All executable observations finish before the final original bytes.
        _verify(unique_original_proofs(proofs))
        if NATIVE_CLOCK() >= deadline:
            raise TimeoutError('Original variable event allowance expired before publication.')
        return result
    except BaseException:
        if owned is not None:
            try:
                current = target.lstat()
                if (current.st_dev, current.st_ino) == owned and not target.is_symlink():
                    target.unlink()
            except OSError:
                pass
        raise


def pack_intro_components(generated_reference, destination):
    """Pack original aligned components WITHOUT summing or normalizing them.

    The published original stereo sum is retained as lineage; its original
    drums/bass/other files, including the excluded vocal proof, remain authority.
    A single six-channel occurrence preserves one shared stretch clock.
    """
    import numpy as np
    import soundfile as sf
    original = _buffer(generated_reference)
    generated, proof = _read(generated_reference.get('generated_intro_manifest_reference'))
    from .intro_contract import _window
    proofs = [proof, _source(generated_reference)]+_window(generated['window'])
    if (generated.get('schema') != 'generated-instrumental-intro-v1'
            or generated.get('status') != 'complete_test_control'
            or generated.get('included_stems') != ['drums','bass','other']
            or generated.get('excluded_stems') != ['vocals']
            or generated.get('normalization_applied') is not False
            or any(generated.get(k) != generated_reference.get(k) for k in ('path','bytes','sha256','frames','sample_rate_hz','channels'))
            or generated_reference.get('window_sha256') != generated['window']['window_sha256']):
        raise ValueError('Original instrumental publication differs from component-pack authority.')
    for row in generated['retained_dependencies']:
        declared = _proof(row)
        if 'physical' in row and _buffer(row['physical']) != _buffer(declared['physical']):
            raise ValueError('Original generated dependency changed before component packing.')
        proofs.append(declared)
    rows = generated.get('component_references')
    if not isinstance(rows, list) or [row.get('name') for row in rows] != ['drums','bass','other']:
        raise ValueError('Original generated component order differs.')
    first, last = generated['window']['source_start_frame'], generated['window']['source_end_frame']
    for row in rows:
        if (row.get('source_start_frame') != first or row.get('source_end_frame') != last
                or row.get('sample_rate_hz') != RATE or row.get('channels') != 2
                or row.get('time_origin_seconds') != 0 or isinstance(row.get('time_origin_seconds'),bool)
                or row.get('normalization_applied') is not False):
            raise ValueError('Original component alignment differs from selected copied source window.')
        proofs.append(_source(row))
    code = Path(__file__).resolve(); proofs.append(_proof(_ref(code)))
    return _pack_components(generated_reference, destination, generated=generated, rows=rows, proofs=proofs,
        publication_schema="generated-component-pack-v1", publication_status="complete_test_control",
        lineage_reference=generated_reference["generated_intro_manifest_reference"],
        vocal_quality_status="known_fixture_component_excluded")


def _pack_components(authority_value, destination, *, generated, rows, proofs, publication_schema, publication_status, lineage_reference, vocal_quality_status):
    """Shared interleaving only: no sum, normalization, resampling or voice claim."""
    import numpy as np
    import soundfile as sf
    original=_buffer(authority_value)
    first,last=generated["window"]["source_start_frame"],generated["window"]["source_end_frame"]
    target = Path(destination); owned = _new(target)
    manifest_path = target.with_suffix(target.suffix+'.components.json')
    manifest_owned = None
    try:
        with ExitStack() as stack:
            readers = [stack.enter_context(sf.SoundFile(row['path'])) for row in rows]
            for reader in readers:
                reader.seek(first)
            with sf.SoundFile(target, 'w', samplerate=RATE, channels=6, format='WAV', subtype='FLOAT') as writer:
                remaining = last-first
                while remaining:
                    count = min(16384, remaining)
                    blocks = [reader.read(count, dtype='float64', always_2d=True) for reader in readers]
                    if any(block.shape != (count,2) or not np.isfinite(block).all()
                           or np.max(np.abs(block), initial=0) > 1e6 for block in blocks):
                        raise ValueError('Original aligned component PCM changed during packing.')
                    writer.write(np.concatenate(blocks, axis=1)); remaining -= count
        output = _proof(_ref(target)); proofs.append(output)
        if tuple(output['physical'][:2]) != owned:
            raise ValueError('Owned component pack changed physical identity.')
        header = sf.info(target)
        if (header.frames,header.samplerate,header.channels,header.subtype) != (last-first,RATE,6,'FLOAT'):
            raise ValueError('Published component pack violates its exact native clock.')
        result = {'schema':publication_schema,'status':publication_status,
            **_ref(target),'frames':last-first,'sample_rate_hz':RATE,'channels':6,
            'channel_layout':deepcopy(COMPONENT_LAYOUT),'window':deepcopy(generated['window']),
            'lineage_reference':deepcopy(lineage_reference),
            'component_references':deepcopy(rows),'retained_dependencies':deepcopy(proofs),
            'normalization_applied':False,'vocal_quality_status':vocal_quality_status}
        if publication_status == 'complete_test_control':
            result['generated_intro_manifest_reference']=deepcopy(lineage_reference)
            del result['lineage_reference']
        manifest_owned = _new(manifest_path)
        with manifest_path.open('wb') as handle:
            handle.write(_buffer(result))
        manifest_proof = _proof(_ref(manifest_path)); proofs.append(manifest_proof)
        if tuple(manifest_proof['physical'][:2]) != manifest_owned or _buffer(authority_value) != original:
            raise ValueError('Original component authority or owned manifest changed.')
        _verify(unique_original_proofs(proofs))
        return {**_ref(target),'frames':last-first,'sample_rate_hz':RATE,'channels':6,
            'channel_layout':deepcopy(COMPONENT_LAYOUT),'window_sha256':generated['window']['window_sha256'],
            'component_manifest_reference':_ref(manifest_path)}
    except BaseException:
        for path, identity in ((target,owned),(manifest_path,manifest_owned)):
            if identity is not None:
                try:
                    item = path.lstat()
                    if (item.st_dev,item.st_ino) == identity and not path.is_symlink():
                        path.unlink()
                except OSError:
                    pass
        raise
