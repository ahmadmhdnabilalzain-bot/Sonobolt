"""Source-bound bounded control validation/preparation, not artistic ranking."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf

from .technique_effects_staged import feedforward_echo, sample_bandlimited_cue_trajectory

RATE = 44100
SCHEMA = 'scheduled-performance-plan-v2'
POLICY = 'source-bound-cut-echo-scratch-controls-v1'
MAX_EFFECT_FRAMES = 2*RATE
MAX_DELAY_FRAMES = RATE//2
MAX_KNOTS = 64


def integer(value, label, low=0, high=1200*RATE):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f'Invalid {label}.')
    return value


def number(value, label, low, high):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f'Invalid {label}.')
    return float(value)


def knots(rows, frames, label, maximum, *, positions=False):
    if not isinstance(rows, list) or not 2 <= len(rows) <= MAX_KNOTS:
        raise ValueError(f'Invalid bounded {label} knots.')
    normalized = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'frame', 'value'}:
            raise ValueError(f'Invalid {label} knot controls.')
        frame = integer(row['frame'], label+' frame', high=frames-1)
        value = number(row['value'], label+' value', 0, maximum)
        if normalized and frame <= normalized[-1]['frame']:
            raise ValueError('Knot frames must advance strictly.')
        if positions and normalized:
            difference = frame-normalized[-1]['frame']
            tolerance = 4*np.spacing(max(1., abs(value), abs(normalized[-1]['value'])))
            if abs(value-normalized[-1]['value']) > 4*difference+tolerance:
                raise ValueError('Scratch knot speed exceeds the four-frame policy.')
        normalized.append({'frame': frame, 'value': value})
    if normalized[0]['frame'] != 0 or normalized[-1]['frame'] != frames-1:
        raise ValueError('Knots must cover exact output endpoints without extrapolation.')
    return normalized


def interpolate(rows, frames):
    return np.interp(frames, [row['frame'] for row in rows], [row['value'] for row in rows])


def validate_controls(plan, tracks, target):
    """Validate declared full tails and original-source identity/transforms."""
    edges = plan['transitions']
    normalized_edges = []
    for edge in edges:
        standard = {'outgoing_track_id', 'incoming_track_id', 'start_frame', 'frames', 'technique'}
        if edge.get('technique') == 'bass_exchange':
            if set(edge) != standard:
                raise ValueError('Unknown bass exchange controls.')
        elif edge.get('technique') == 'cut_exchange':
            if set(edge) != standard | {'cut_start_frame', 'cut_frames'}:
                raise ValueError('Unknown cut exchange controls.')
            begin = integer(edge['cut_start_frame'], 'cut placement')
            length = integer(edge['cut_frames'], 'cut ramp', 2, RATE//100)
            if not edge['start_frame'] <= begin < begin+length <= edge['start_frame']+edge['frames']:
                raise ValueError('Cut ramp must fit inside the declared overlap.')
        else:
            raise ValueError('Unsupported transition technique.')
        normalized_edges.append(deepcopy(edge))
    controls = plan.get('effect_automation', [])
    if not isinstance(controls, list) or len(controls) > len(edges):
        raise ValueError('Supply at most one effect return per transition.')
    normalized = []
    used = set()
    for raw in controls:
        if not isinstance(raw, dict):
            raise ValueError('Effect automation must be an object.')
        common = {'kind', 'transition_index', 'track_id', 'source_sha256', 'prepared_start_frame',
                  'source_frames', 'start_frame', 'wet_gain', 'output_end_frame'}
        kind = raw.get('kind')
        extra = ({'delay_frames', 'decays'} if kind == 'echo' else
                 {'frames', 'position_knots', 'gain_knots', 'dry_gain_knots', 'half_width'} if kind == 'scratch' else None)
        if extra is None or set(raw) != common | extra:
            raise ValueError('Unknown or missing effect controls.')
        index = integer(raw['transition_index'], 'transition index', high=len(edges)-1)
        if index in used:
            raise ValueError('Only one effect return per transition is supported.')
        used.add(index)
        edge, track = edges[index], tracks[index]
        if raw['track_id'] != track['track_id'] or raw['source_sha256'] != track['source_sha256']:
            raise ValueError('Effect must use its participating outgoing source identity.')
        cue = integer(raw['prepared_start_frame'], 'prepared effect cue')
        source_frames = integer(raw['source_frames'], 'effect source frames', 1, MAX_EFFECT_FRAMES)
        start = integer(raw['start_frame'], 'effect placement')
        wet_gain = number(raw['wet_gain'], 'wet gain', 0, 1)
        if cue+source_frames > track['frames'] or not edge['start_frame'] <= start < edge['start_frame']+edge['frames']:
            raise ValueError('Effect source window/placement violates the prepared passage/transition.')
        item = deepcopy(raw)
        if kind == 'echo':
            delay = integer(raw['delay_frames'], 'echo delay', 1, MAX_DELAY_FRAMES)
            decays = raw['decays']
            if not isinstance(decays, list) or not 1 <= len(decays) <= 4:
                raise ValueError('Supply one to four echo decays.')
            decays = [number(g, 'echo decay', 0, 1) for g in decays]
            if any(b > a for a, b in zip(decays, decays[1:])) or start != track['start_frame']+cue:
                raise ValueError('Echo decays must decrease and exciter must align to dry source placement.')
            frames = source_frames+delay*len(decays)
            item['decays'] = decays
        else:
            frames = integer(raw['frames'], 'scratch output frames', 2, MAX_EFFECT_FRAMES)
            width = integer(raw['half_width'], 'kernel half-width', 32, 64)
            if width not in (32, 64):
                raise ValueError('Scratch kernel half-width must be 32 or 64.')
            item['position_knots'] = knots(raw['position_knots'], frames, 'position', source_frames-1, positions=True)
            item['gain_knots'] = knots(raw['gain_knots'], frames, 'gain', 1)
            item['dry_gain_knots'] = knots(raw['dry_gain_knots'], frames, 'dry gain', 1)
            corners = sorted({r['frame'] for name in ('gain_knots', 'dry_gain_knots') for r in item[name]})
            combined = interpolate(item['dry_gain_knots'], corners)+wet_gain*interpolate(item['gain_knots'], corners)
            if np.any(combined > 1+1e-12):
                raise ValueError('Scratch dry duck plus wet fader exceeds the declared unit blend.')
            if start+frames > edge['start_frame']+edge['frames']:
                raise ValueError('Scratch must finish inside its participating overlap.')
            item['original_source_position_knots'] = [
                {'output_frame': start+r['frame'], 'source_seconds': track['source_start_seconds']+(cue+r['value'])/RATE*track['tempo_multiplier']}
                for r in item['position_knots']]
        end = integer(raw['output_end_frame'], 'effect end')
        next_boundary = edges[index+1]['start_frame'] if index+1 < len(edges) else target
        if end != start+frames or end > next_boundary:
            raise ValueError('Full effect tail must fit the target before the next transition; no silent truncation.')
        item.update(frames=frames, source_start_seconds=track['source_start_seconds']+cue/RATE*track['tempo_multiplier'],
            source_end_seconds=track['source_start_seconds']+(cue+source_frames)/RATE*track['tempo_multiplier'])
        normalized.append(item)
    normalized.sort(key=lambda item: item['start_frame'])
    if any(a['output_end_frame'] > b['start_frame'] for a, b in zip(normalized, normalized[1:])):
        raise ValueError('Effect-return intervals may not overlap in this bounded policy.')
    return normalized_edges, normalized


def prepare_returns(controls, tracks, deck_paths, scratch):
    """Prepare one bounded sidecar at a time; wet-only echo/full scratch return."""
    sidecars = []
    for ordinal, control in enumerate(controls):
        index = control['transition_index']
        with sf.SoundFile(deck_paths[index]) as source:
            source.seek(control['prepared_start_frame'])
            audio = source.read(control['source_frames'], dtype='float64', always_2d=True)
        if len(audio) != control['source_frames'] or not np.isfinite(audio).all():
            raise ValueError('Effect source window changed or contains nonfinite audio.')
        if control['kind'] == 'echo':
            wet = feedforward_echo(audio, control['delay_frames'], tuple(control['decays']))
            with np.errstate(over='ignore', invalid='ignore'):
                wet[:len(audio)] -= audio
                wet *= control['wet_gain']
        else:
            timeline = np.arange(control['frames'])
            positions = interpolate(control['position_knots'], timeline)
            gains = interpolate(control['gain_knots'], timeline)
            wet = sample_bandlimited_cue_trajectory(audio, positions, gains, half_width=control['half_width'])*control['wet_gain']
        if len(wet) != control['frames'] or not np.isfinite(wet).all():
            raise ValueError('Effect arithmetic produced nonfinite or incorrectly sized audio.')
        path = scratch/f'effect-{ordinal}.wav'
        sf.write(path, wet, RATE, subtype='DOUBLE')
        sidecars.append({'control': control, 'path': path})
    return sidecars


def implementation_sha256():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def effects_implementation_sha256():
    return hashlib.sha256(Path(sample_bandlimited_cue_trajectory.__code__.co_filename).read_bytes()).hexdigest()
