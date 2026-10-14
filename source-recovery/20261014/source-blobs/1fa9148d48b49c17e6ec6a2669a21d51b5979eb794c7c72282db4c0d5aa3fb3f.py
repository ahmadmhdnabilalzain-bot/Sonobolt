"""Private genuine offline timemap execution; numerical admission is separate.

The exact original event is reconstructed from its source-bound automatic report inputs.
Measured output length is authoritative; no padding or trimming hides failure.
"""
from copy import deepcopy
from fractions import Fraction
import hashlib
import os
from pathlib import Path
import re
import subprocess
import time
import uuid

from .reuse import load
C=load()
_buffer=C._buffer;_digest=C._digest;_file_hash=C._file_hash;_integer=C._integer;_number=C._number
_proof=C._proof;_read=C._read;_source=C._source;_stamp=C._stamp;_verify=C._verify
from . import authority as a
from .clock_authority import rebuild_clock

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
    if not path.is_absolute() or path.resolve()!=path:raise ValueError('Direct absolute native output required.')
    path.parent.mkdir(parents=True,exist_ok=True)
    parents=[]
    for parent in path.parents:
        item=parent.lstat()
        if parent.resolve()!=parent or parent.is_symlink() or not parent.is_dir():raise ValueError('Native output ancestor is indirect.')
        parents.append((str(parent),item.st_dev,item.st_ino,item.st_mode))
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        original=os.fstat(fd)
        owner={'path':str(path),'identity':(original.st_dev,original.st_ino,original.st_mode,original.st_nlink),'parents':tuple(parents)}
    finally:os.close(fd)
    return owner


def _prove_owner(path, owner):
    current=a.reference(path)
    if current['physical'][:4]!=owner['identity'] or current['physical'][-1]!=owner['parents']:
        raise ValueError('Original native publication owner or ancestors changed.')
    return current


def _event_authority(event):
    if _digest({k:v for k,v in event.items() if k!='event_sha256'})!=event.get('event_sha256'):
        raise ValueError('Original event seal differs.')
    result=rebuild_clock(event['clock_input_reference'])
    found=[e for e in result.get('prepared_events',[]) if e['event_id']==event['event_id']]
    if result['status']!='planned_estimated_pulse_clock' or len(found)!=1 or _buffer(found[0])!=_buffer(event):
        raise ValueError('Original-source event differs from actual reports and clock.')
    return [_proof(r) for r in result['retained_dependencies']]


def prepare_variable_deck(source_reference, destination, *, event, backend_reference):
    started = NATIVE_CLOCK()
    import numpy as np
    import soundfile as sf
    original = _buffer([source_reference, event, backend_reference])
    allowance = _number(backend_reference.get('execution_budget_seconds'), 'inherited execution allowance', 1e-12, 600)
    deadline = started+allowance
    target = Path(destination)
    owned = None
    code = Path(__file__).resolve()
    proofs = [_proof(_ref(code))]+_event_authority(event)
    source_proof = _source(source_reference); proofs.append(source_proof)
    if source_reference['sample_rate_hz'] != RATE or source_reference['channels'] != 2:
        raise ValueError('Initial variable event requires the admitted 44100 stereo native clock.')
    source_header=sf.info(source_proof['path'])
    if source_header.subtype not in ('PCM_U8','PCM_16','PCM_24','PCM_32','FLOAT','DOUBLE'):
        raise ValueError('Original variable source must use an admitted uncompressed subtype.')
    _verify([source_proof])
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
    if event['asset_kind'] != 'original' or source_reference != event['asset_reference']:
        raise ValueError('Actual event must retain its admitted original source.')
    if NATIVE_CLOCK() >= deadline:
        raise TimeoutError('Original variable-deck allowance expired during admission.')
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
                if block.shape[1] != 2 or not len(block) or not np.isfinite(block).all():
                    raise ValueError('Original event PCM is incomplete or nonfinite.')
                peak = max(peak, float(np.max(np.abs(block)))); remaining -= len(block)
        if peak > 1e6:
            raise ValueError('Original variable event PCM amplitude is absurd.')
        divisor = max(1., peak/.0625)
        segment_owned = _new(segment)
        with sf.SoundFile(source_proof['path']) as reader, sf.SoundFile(segment, 'w', samplerate=RATE,
                channels=2, format='WAV', subtype='FLOAT') as writer:
            reader.seek(first); remaining = last-first
            while remaining:
                block = reader.read(min(16384, remaining), dtype='float64', always_2d=True)
                if block.shape[1] != 2 or not len(block) or not np.isfinite(block).all():
                    raise ValueError('Original PCM changed while preparing backend input.')
                writer.write(block/divisor); remaining -= len(block)
        # R3 initializes its ratio from the FIRST supplied map row. An
        # explicit(0,0) divides zero by zero; the native origin is implicit.
        # Retain that original event anchor, omit only its CLI encoding.
        relative_knots = [(k['source_frame']-first, k['output_frame']-event['output_start_frame']) for k in knots]
        if relative_knots[0] != (0,0) or any(s <= 0 or o <= 0 for s,o in relative_knots[1:]):
            raise ValueError('Native timemap must retain an implicit zero origin and positive following anchors.')
        with mapping.open('xb') as handle:
            handle.write(''.join(f'{s} {o}\n' for s,o in relative_knots[1:]).encode('ascii'))
        _prove_owner(segment, segment_owned)
        proofs += [_proof(_ref(segment)), _proof(_ref(mapping))]
        raw_owned = _new(raw_output)
        _verify(proofs)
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
        # Original native receipt identities precede parsing/header observers;
        # no later callback can replace the parsed buffer and mint a new proof.
        _prove_owner(raw_output, raw_owned)
        native_receipts = [_receipt_proof(raw_output), _receipt_proof(stdout_path), _receipt_proof(stderr_path)]
        summary = _diagnostics(stderr_path, input_frames=last-first, expected_frames=expected,
                               original_receipt=native_receipts[-1])
        header = sf.info(raw_output)
        raw_identity = raw_output.lstat()
        _prove_owner(raw_output, raw_owned)
        if (raw_identity.st_dev, raw_identity.st_ino) != raw_owned['identity'][:2]:
            raise ValueError('Native backend output ownership changed.')
        if (header.frames, header.samplerate, header.channels, header.subtype) != (expected,RATE,2,'FLOAT'):
            raise ValueError('Measured native variable output clock differs from the exact planned event.')
        proofs += native_receipts
        _verify(native_receipts)
        with sf.SoundFile(raw_output) as reader, sf.SoundFile(target, 'w', samplerate=RATE,
                channels=2, format='WAV', subtype='FLOAT') as writer:
            while reader.tell() < reader.frames:
                block = reader.read(16384, dtype='float64', always_2d=True)
                if not len(block) or not np.isfinite(block).all() or float(np.max(np.abs(block))) >= 1:
                    raise ValueError('Raw variable output is incomplete/nonfinite or reached the CLI clamp.')
                restored = block*divisor
                if not np.isfinite(restored).all() or float(np.max(np.abs(restored))) > 1e6:
                    raise ValueError('Restored original variable output amplitude is invalid.')
                writer.write(restored)
        _prove_owner(target, owned)
        output = _proof(_ref(target)); proofs.append(output)
        if tuple(output['physical'][:2]) != owned['identity'][:2]:
            raise ValueError('Final variable output ownership changed.')
        result = {'schema': 'variable-deck-execution-v1', 'status': 'complete', **_ref(target),
                  'frames': expected, 'sample_rate_hz': RATE, 'channels': 2,
                  'original_publication_owner': _prove_owner(target, owned),
                  'event': deepcopy(event), 'source_reference': deepcopy(source_reference),
                  'backend_reference': deepcopy(backend_reference), 'timemap_reference': _ref(mapping),
                  'backend_input_reference': _ref(segment), 'raw_output_reference': _ref(raw_output),
                  'timemap_adapter': {'policy': 'rubberband-r3-implicit-zero-origin-v1',
                      'original_event_sha256': event['event_sha256'],
                      'implicit_origin': {'source_frame': 0, 'output_frame': 0},
                      'original_relative_keyframes_sha256': _digest([
                          {'source_frame':s,'output_frame':o} for s,o in relative_knots]),
                      'backend_positive_keyframe_count': len(relative_knots)-1},
                  'stdout_reference': _ref(stdout_path), 'stderr_reference': _ref(stderr_path),
                  'command': command, 'returncode': completed.returncode,
                  'native_frame_summary': summary,
                  'raw_output_frames': header.frames, 'tail_correction_frames': 0,
                  'common_reversible_scale': {'input_divisor': divisor, 'output_multiplier': divisor,
                                              'original_event_peak': peak, 'independent_stem_normalization': False},
                  'executed_anchor_evidence': {'status': 'unknown', 'reason': 'No independent transient anchor estimator was run.'},
                  'transform_uncertainty': {'status': 'unknown', 'reason': 'Planned knots are not phoneme-placement measurements.'},
                  'retained_dependencies': deepcopy(proofs),
                  'limitations': ['Runtime pitch, internal beat placement and high-amplitude linearity require the separate real-audio gate.',
                                  'Remaining allowance is an explicit primitive caller boundary; connected original-job grant admission is separate.']}
        if _buffer([source_reference,event,backend_reference]) != original:
            raise ValueError('Original variable execution inputs changed.')
        _buffer(result)
        # All executable observations finish before the final original bytes.
        _verify(proofs)
        _prove_owner(segment, segment_owned); _prove_owner(raw_output, raw_owned); _prove_owner(target, owned)
        if NATIVE_CLOCK() >= deadline:
            raise TimeoutError('Original variable event allowance expired before publication.')
        return result
    except BaseException:
        if owned is not None:a.remove_owned(owned)
        raise
