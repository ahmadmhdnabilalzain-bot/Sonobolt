"""Execute a source-bound global two-deck schedule with one final peak gain.

The caller selects passages/techniques and owns job deadlines/resource guards.
This module executes exact frame placements; it makes no artistic selection.
"""
from copy import deepcopy
from . import authority as a
from contextlib import ExitStack
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import uuid

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

from djai.audio import probe
from djai.cache import atomic_json, file_hash, fingerprint
from djai.deck import prepare_deck
from djai.quality import loudness
from djai.render import BLOCK, CEILING, CROSSOVER_HZ
from djai.technique_controls import (SCHEMA as AUTOMATION_SCHEMA, POLICY as AUTOMATION_POLICY,
    validate_controls, prepare_returns, interpolate, implementation_sha256, effects_implementation_sha256)

RATE = 44100
MAX_FRAMES = 1200 * RATE
SCHEMA = 'scheduled-performance-plan-v1'
TRUE_PEAK_GAIN_TARGET_DBFS = -1.15
TRUE_PEAK_POST_CEILING_DBFS = -1.1
TRUE_PEAK_POLICY = 'ffmpeg-ebur128-pre-post-single-gain-v1'


def _implementation_identity():
    return {'renderer_sha256': file_hash(Path(__file__)),
            'technique_controls_sha256': implementation_sha256(),
            'effects_sha256': effects_implementation_sha256()}


def _scan_true_peak(path, duration, sample_peak):
    """Use the shared oversampled scanner; unknown nonzero peak cannot publish."""
    identity = file_hash(path)
    measured = loudness(path, duration)
    if file_hash(path) != identity:
        raise ValueError('Audio changed during true-peak publication analysis.')
    if not isinstance(measured, dict):
        raise ValueError('Invalid true-peak scanner evidence.')
    peak = measured.get('true_peak_dbfs')
    finite = (not isinstance(peak, bool) and isinstance(peak, (int, float))
              and math.isfinite(peak))
    if sample_peak and not finite:
        raise ValueError('Nonzero audio needs a finite oversampled true-peak measurement.')
    if not sample_peak and peak is not None and not finite:
        raise ValueError('Invalid true-peak evidence for literal zero audio.')
    evidence = deepcopy(measured)
    if not sample_peak:
        evidence.update(scanner_reported_true_peak_dbfs=peak, true_peak_dbfs=None,
                        true_peak_status='unavailable_literal_zero')
    else:
        evidence['true_peak_status'] = 'measured'
    try:
        json.dumps(evidence, allow_nan=False)
    except (TypeError, ValueError, OverflowError):
        raise ValueError('True-peak scanner evidence must contain finite JSON data.') from None
    return evidence, identity


def _integer(value, label, low=0, high=MAX_FRAMES):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f'{label} must be an integer in {low}..{high}.')
    return value


def _finite(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'Invalid {label}.')
    return float(value)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def _validate_base_plan(plan):
    if not isinstance(plan, dict) or plan.get('plan_schema_version') != SCHEMA or plan.get('sample_rate_hz') != RATE:
        raise ValueError('A scheduled-performance-plan-v1 at 44100 Hz is required.')
    try:
        payload = json.dumps(plan, allow_nan=False, ensure_ascii=False)
    except (TypeError, ValueError, OverflowError):
        raise ValueError('Plan must contain finite JSON data.') from None
    if len(payload.encode('utf-8')) > 2*1024**2:
        raise ValueError('Plan exceeds the 2 MiB contract budget.')
    target = _integer(plan.get('target_frames'), 'Target frames', 2)
    fades = [_integer(plan.get(name, 0), name, 0, RATE//2)
             for name in ('master_fade_in_frames', 'master_fade_out_frames')]
    if any(value == 1 for value in fades) or sum(fades) > target:
        raise ValueError('Master fades must be zero or at least two frames and fit the target.')
    tracks = plan.get('tracks')
    transitions = plan.get('transitions')
    if not isinstance(tracks, list) or not 2 <= len(tracks) <= 20:
        raise ValueError('Supply 2..20 scheduled tracks.')
    if not isinstance(transitions, list) or len(transitions) != len(tracks)-1:
        raise ValueError('Supply one transition per adjacent track pair.')
    normalized = []
    ids = set()
    for item in tracks:
        if not isinstance(item, dict):
            raise ValueError('Scheduled track must be an object.')
        track_id = item.get('track_id')
        if not isinstance(track_id, str) or not 1 <= len(track_id) <= 128 or track_id in ids:
            raise ValueError('Track IDs must be unique bounded text.')
        ids.add(track_id)
        path = item.get('source_path')
        sha = item.get('source_sha256')
        if not isinstance(path, str) or not path or len(path) > 32768:
            raise ValueError('Track needs a bounded local source path.')
        if not isinstance(sha, str) or len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha):
            raise ValueError('Track needs a source SHA-256 identity.')
        start = _integer(item.get('start_frame'), 'Track start')
        length = _integer(item.get('frames'), 'Track frames', 2)
        cue = _finite(item.get('source_start_seconds'), 'source cue', 0, 1200)
        tempo = _finite(item.get('tempo_multiplier'), 'tempo multiplier', .8, 1.25)
        consumed = length/RATE*tempo
        for key, expected in [('source_duration_seconds', consumed), ('source_end_seconds', cue+consumed)]:
            if key in item and abs(_finite(item[key], key, 0, 1200)-expected) > 1e-9:
                raise ValueError('Redundant source control contradicts the output-frame transform.')
        if start+length > target:
            raise ValueError('Track exceeds the target timeline.')
        normalized.append({'track_id': track_id, 'source_path': str(Path(path).resolve()),
                           'source_sha256': sha, 'source_start_seconds': cue,
                           'tempo_multiplier': tempo, 'start_frame': start, 'frames': length})
    if normalized[0]['start_frame'] != 0 or normalized[-1]['start_frame']+normalized[-1]['frames'] != target:
        raise ValueError('First/last track must cover the exact target endpoints.')
    for index, (outgoing, incoming, edge) in enumerate(zip(normalized, normalized[1:], transitions)):
        end_a = outgoing['start_frame']+outgoing['frames']
        end_b = incoming['start_frame']+incoming['frames']
        overlap = end_a-incoming['start_frame']
        if not outgoing['start_frame'] < incoming['start_frame'] or overlap < 2 or end_b <= end_a:
            raise ValueError('Tracks must advance in order with positive contained overlaps and no gaps.')
        if index and incoming['start_frame'] < normalized[index-1]['start_frame']+normalized[index-1]['frames']:
            raise ValueError('Schedule would activate more than two decks.')
        expected = {'outgoing_track_id': outgoing['track_id'], 'incoming_track_id': incoming['track_id'],
                    'start_frame': incoming['start_frame'], 'frames': overlap, 'technique': 'bass_exchange'}
        if not isinstance(edge, dict) or edge != expected:
            raise ValueError('Transition must declare the exact adjacent bass_exchange overlap.')
        _integer(edge['start_frame'], 'Transition start')
        _integer(edge['frames'], 'Transition frames', 2)
    # Hash before and after header reads, including a final pass over earlier files.
    for track in normalized:
        path = Path(track['source_path'])
        if file_hash(path) != track['source_sha256']:
            raise ValueError('Scheduled source changed after planning.')
        header = probe(path)
        consumed = track['frames']/RATE*track['tempo_multiplier']
        if track['source_start_seconds']+consumed > header['duration_seconds']+1e-6:
            raise ValueError('Scheduled source passage extends beyond the recording.')
        if consumed > 1200 or file_hash(path) != track['source_sha256']:
            raise ValueError('Scheduled source changed or passage exceeds source limits.')
    _verify_sources(normalized)
    return target, normalized, deepcopy(transitions), fades


def _validate_plan(plan):
    if not isinstance(plan, dict):
        raise ValueError('Scheduled plan must be an object.')
    if plan.get('plan_schema_version') == SCHEMA:
        if 'effect_automation' in plan:
            raise ValueError('Effect controls require scheduled-performance-plan-v2.')
        target, tracks, transitions, fades = _validate_base_plan(plan)
        return target, tracks, transitions, fades, []
    if plan.get('plan_schema_version') != AUTOMATION_SCHEMA:
        raise ValueError('Unsupported scheduled performance schema.')
    base = deepcopy(plan)
    base['plan_schema_version'] = SCHEMA
    if not isinstance(base.get('transitions'), list) or any(not isinstance(edge, dict) for edge in base['transitions']):
        raise ValueError('Invalid transition controls.')
    base['transitions'] = [{key: edge.get(key) for key in
        ('outgoing_track_id', 'incoming_track_id', 'start_frame', 'frames')} | {'technique': 'bass_exchange'}
        for edge in base['transitions']]
    target, tracks, _, fades = _validate_base_plan(base)
    transitions, controls = validate_controls(plan, tracks, target)
    return target, tracks, transitions, fades, controls


def _verify_sources(tracks):
    if any(file_hash(Path(track['source_path'])) != track['source_sha256'] for track in tracks):
        raise ValueError('Scheduled source changed during rendering.')


def _render_unscaled(tracks, transitions, deck_paths, destination, target, fades, sidecars=()):
    """Two active readers, bounded blocks and continuous per-deck filter states."""
    sos = butter(2, CROSSOVER_HZ, fs=RATE, output='sos')
    states = [np.zeros((len(sos), 2, 2), dtype=np.float64) for _ in tracks]
    peak = 0.
    with ExitStack() as stack:
        readers = [stack.enter_context(sf.SoundFile(path)) for path in deck_paths]
        effect_readers = [stack.enter_context(sf.SoundFile(item['path'])) for item in sidecars]
        for reader, item in zip(effect_readers, sidecars):
            if reader.frames != item['control']['frames'] or reader.samplerate != RATE or reader.channels != 2:
                raise ValueError('Effect return violates its declared timeline.')
        for reader, track in zip(readers, tracks):
            if reader.samplerate != RATE or reader.channels != 2 or reader.frames != track['frames']:
                raise ValueError('Prepared deck does not match the planned sample timeline.')
        output = stack.enter_context(sf.SoundFile(destination, mode='w', samplerate=RATE,
                                                channels=2, subtype='DOUBLE'))
        for start in range(0, target, BLOCK):
            count = min(BLOCK, target-start)
            timeline = np.arange(start, start+count)
            mixed = np.zeros((count, 2), dtype=np.float64)
            for index, (track, reader) in enumerate(zip(tracks, readers)):
                lo = max(start, track['start_frame'])
                hi = min(start+count, track['start_frame']+track['frames'])
                if lo >= hi:
                    continue
                audio = reader.read(hi-lo, dtype='float64', always_2d=True)
                if len(audio) != hi-lo or not np.isfinite(audio).all():
                    raise ValueError('Truncated or nonfinite prepared deck.')
                low, states[index] = sosfilt(sos, audio, axis=0, zi=states[index])
                frames = timeline[lo-start:hi-start]
                high_gain = np.ones(len(frames))
                bass_gain = np.ones(len(frames))
                for edge_index, incoming in ((index-1, True), (index, False)):
                    if not 0 <= edge_index < len(transitions):
                        continue
                    edge = transitions[edge_index]
                    if edge['technique'] == 'cut_exchange':
                        progress = np.clip((frames-edge['cut_start_frame'])/(edge['cut_frames']-1), 0, 1)
                        bass = progress
                    else:
                        progress = np.clip((frames-edge['start_frame'])/(edge['frames']-1), 0, 1)
                        bass = np.clip((progress-.25)/.5, 0, 1)
                        bass = bass*bass*(3-2*bass)
                    high_gain *= progress if incoming else 1-progress
                    bass_gain *= bass if incoming else 1-bass
                dry_gain = np.ones(len(frames))
                for item in sidecars:
                    control = item['control']
                    if control['kind'] != 'scratch' or control['transition_index'] != index:
                        continue
                    mask = (frames >= control['start_frame']) & (frames < control['output_end_frame'])
                    dry_gain[mask] *= interpolate(control['dry_gain_knots'], frames[mask]-control['start_frame'])
                mixed[lo-start:hi-start] += ((audio-low)*high_gain[:, None]+low*bass_gain[:, None])*dry_gain[:, None]
            for item, reader in zip(sidecars, effect_readers):
                control = item['control']
                lo = max(start, control['start_frame'])
                hi = min(start+count, control['output_end_frame'])
                if lo >= hi:
                    continue
                wet = reader.read(hi-lo, dtype='float64', always_2d=True)
                if len(wet) != hi-lo or not np.isfinite(wet).all():
                    raise ValueError('Effect return changed or contains nonfinite samples.')
                mixed[lo-start:hi-start] += wet
            edge_gain = np.ones(count)
            if fades[0]:
                edge_gain *= np.clip(timeline/(fades[0]-1), 0, 1)
            if fades[1]:
                edge_gain *= np.clip((target-1-timeline)/(fades[1]-1), 0, 1)
            mixed *= edge_gain[:, None]
            if not np.isfinite(mixed).all():
                raise ValueError('Nonfinite global mixed audio.')
            peak = max(peak, float(np.max(np.abs(mixed))))
            output.write(mixed)
    return peak


def render_scheduled_plan(plan, output_root):
    """Render an exact schedule; retain failure state and publish audio once."""
    folder = Path(output_root).resolve()/('scheduled-set-'+uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    final = folder/'mix.wav'
    status = folder/'status.json'
    result = {'status': 'running', 'output_directory': str(folder), 'sample_rate_hz': RATE,
              'tracks': [], 'scope': 'Explicit global schedule execution; selection belongs to the planner.'}
    atomic_json(status, result)
    published = False
    output_owner = None
    try:
        implementation = _implementation_identity()
        target, tracks, transitions, fades, controls = _validate_plan(plan)
        result.update(plan_sha256=_digest(plan), target_frames=target, transitions=transitions,
                      master_edge_controls={'fade_in_frames': fades[0], 'fade_out_frames': fades[1],
                                            'shape': 'endpoint-inclusive linear amplitude'})
        with tempfile.TemporaryDirectory(prefix='intermediates-', dir=folder) as scratch_name:
            scratch = Path(scratch_name)
            deck_paths = []
            for index, track in enumerate(tracks):
                path = scratch/f'deck-{index}.wav'
                preparation = prepare_deck(Path(track['source_path']), path,
                    start_seconds=track['source_start_seconds'],
                    duration_seconds=track['frames']/RATE*track['tempo_multiplier'],
                    tempo=track['tempo_multiplier'])
                if preparation['source_sha256'] != track['source_sha256'] or preparation['frames'] != track['frames']:
                    raise ValueError('Prepared deck source or length changed from plan.')
                preparation.pop('path', None)
                result['tracks'].append({**track, 'preparation': preparation, 'prepared_sha256': file_hash(path)})
                deck_paths.append(path)
                result['completed_preparations'] = index+1
                atomic_json(status, result)
            _verify_sources(tracks)
            sidecars = prepare_returns(controls, tracks, deck_paths, scratch)
            result['effect_automation'] = [{**item['control'], 'prepared_return_sha256': file_hash(item['path'])}
                                           for item in sidecars]
            result['effect_execution_policy'] = AUTOMATION_POLICY
            raw = scratch/'unscaled.wav'
            peak = (_render_unscaled(tracks, transitions, deck_paths, raw, target, fades, sidecars=sidecars)
                    if sidecars else _render_unscaled(tracks, transitions, deck_paths, raw, target, fades))
            if not math.isfinite(peak) or peak < 0:
                raise ValueError('Invalid unscaled sample peak.')
            if [file_hash(path) for path in deck_paths] != [t['prepared_sha256'] for t in result['tracks']]:
                raise ValueError('Prepared deck changed during mixing.')
            if [file_hash(item['path']) for item in sidecars] != [item['prepared_return_sha256'] for item in result['effect_automation']]:
                raise ValueError('Effect return changed during mixing.')
            _verify_sources(tracks)
            info = sf.info(raw)
            if info.frames != target or info.channels != 2 or info.samplerate != RATE:
                raise ValueError('Global render does not match the exact target timeline.')
            raw_measurement, raw_identity = _scan_true_peak(raw, target/RATE, peak)
            gain = min(1., CEILING/peak) if peak else 1.
            if peak and raw_measurement['true_peak_dbfs'] > TRUE_PEAK_GAIN_TARGET_DBFS:
                gain = min(gain, 10**((TRUE_PEAK_GAIN_TARGET_DBFS-raw_measurement['true_peak_dbfs'])/20))
            if not math.isfinite(gain) or not 0 < gain <= 1:
                raise ValueError('True-peak attenuation cannot be represented as a positive finite gain.')
            result['true_peak_publication'] = {
                'policy': TRUE_PEAK_POLICY,
                'status': 'measured' if peak else 'unavailable',
                'raw': raw_measurement,
                'gain_target_dbfs': TRUE_PEAK_GAIN_TARGET_DBFS,
                'post_audit_ceiling_dbfs': TRUE_PEAK_POST_CEILING_DBFS,
                'limitations': [
                    'FFmpeg ebur128 summary reports oversampled peaks rounded to 0.1 dB.',
                    'The pre-scan margin and post-scan acceptance apply to that measurement; they are not a perfect continuous-time peak proof.',
                    'One constant attenuation is applied; this is not dynamic true-peak limiting or loudness normalization.']}
            if not peak:
                result['true_peak_publication']['reason'] = (
                    'Literal zero samples have unlimited headroom; no finite true peak is reported.')
            parents=tuple((str(p),p.lstat().st_dev,p.lstat().st_ino,p.lstat().st_mode) for p in final.parents)
            if any(p.resolve()!=p or p.is_symlink() for p in final.parents):raise ValueError('Final render ancestor is indirect.')
            fd = os.open(final, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            stamp=os.fstat(fd)
            output_owner={'path':str(final),'identity':(stamp.st_dev,stamp.st_ino,stamp.st_mode,stamp.st_nlink),'parents':parents}
            published = True
            with os.fdopen(fd, 'wb') as handle, sf.SoundFile(raw) as source:
                with sf.SoundFile(handle, mode='w', format='WAV', samplerate=RATE,
                                  channels=2, subtype='FLOAT') as output:
                    for block in source.blocks(blocksize=BLOCK, dtype='float64', always_2d=True):
                        scaled = (block*gain).astype(np.float32)
                        if not np.isfinite(scaled).all():
                            raise ValueError('Nonfinite final FLOAT audio.')
                        output.write(scaled)
                handle.flush()
                os.fsync(handle.fileno())
            if file_hash(raw) != raw_identity:
                raise ValueError('Scanned unscaled audio changed during publication reading.')
            _verify_sources(tracks)
            output_info = sf.info(final)
            if output_info.frames != target or output_info.channels != 2 or output_info.samplerate != RATE:
                raise ValueError('Published output violates the target timeline.')
            final_measurement, final_identity = _scan_true_peak(final, target/RATE, peak*gain)
            if peak and final_measurement['true_peak_dbfs'] > TRUE_PEAK_POST_CEILING_DBFS:
                raise ValueError('Published oversampled true-peak measurement exceeds the headroom ceiling.')
            result['true_peak_publication']['published'] = final_measurement
            _verify_sources(tracks)
            result.update(status='complete', path=str(final), frames=target, duration_seconds=target/RATE,
                          output_sha256=final_identity, gain=gain, gain_application_count=1,
                          unscaled_sample_peak=peak, sample_peak_upper_estimate=peak*gain,
                          method=('global-source-bound-two-deck-effect-automation-v2' if plan['plan_schema_version'] == AUTOMATION_SCHEMA
                                  else 'global-complementary-residual-two-band-bass-exchange-v1'),
                          crossover_hz=CROSSOVER_HZ,
                          implementation_fingerprint=fingerprint({
                              'schema': plan['plan_schema_version'], 'plan_sha256': result['plan_sha256'],
                              **implementation,
                              'true_peak_policy': TRUE_PEAK_POLICY,
                              'true_peak_gain_target_dbfs': TRUE_PEAK_GAIN_TARGET_DBFS,
                              'true_peak_post_ceiling_dbfs': TRUE_PEAK_POST_CEILING_DBFS}),
                          limits=['Executed constant-tempo source passages and exact adjacent overlaps; musical selection is separate.',
                                  'At most two dry song identities plus one nonoverlapping effect return of a participating outgoing source.',
                                  'Bounded cut ramps, wet-only echo and finite scratch/duck controls execute caller selections; suitability remains uncalibrated.',
                                  'One final attenuation constrained by sample and measured oversampled true peak; no loudness optimization or dynamic true-peak limiting.',
                                  'Causal low-pass residual split can color the overlap; no musical-quality certification.'])
        _verify_sources(tracks)
        if _implementation_identity() != implementation:
            raise ValueError('Renderer/control implementation changed during publication.')
        if file_hash(final) != final_identity:
            raise ValueError('Published output changed during provenance or cleanup.')
        atomic_json(status, result)
        _verify_sources(tracks)
        if _implementation_identity() != implementation or file_hash(final) != final_identity:
            raise ValueError('Published output or implementation changed during completion recording.')
        proof=a.reference(final)
        if proof['physical'][:4]!=output_owner['identity'] or proof['physical'][-1]!=output_owner['parents']:
            raise ValueError('Original final render descriptor or ancestors changed.')
        result['original_output_owner']=proof
        return result
    except BaseException as error:
        if output_owner is not None:
            a.remove_owned(output_owner)
        result.update(status='failed', error=f'{type(error).__name__}: {error}')
        atomic_json(status, result)
        raise
