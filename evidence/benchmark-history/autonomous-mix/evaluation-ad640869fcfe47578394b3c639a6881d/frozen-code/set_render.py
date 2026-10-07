"""Execute an explicit ordered passage plan with an exact sample timeline."""
from pathlib import Path
import math
import os
import shutil
import tempfile
import uuid

import soundfile as sf

from .audio import probe
from .cache import atomic_json, file_hash
from .duration import allocate_frames
from .deck import prepare_deck
from .render import render_transition

RATE = 44100


def _seconds(value, name, *, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int,float)) or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite number')
    if value < 0 or (not allow_zero and value == 0):
        raise ValueError(f'{name} must be positive')
    return float(value)


def render_set_plan(manifest: dict, output_root: Path) -> dict:
    """Retain every supplied passage in order; no automatic cue or style selection.

    Pairwise rendering can attenuate the already mixed prefix again. Per-pass
    gains and their cumulative product are reported; no loudness optimization.
    """
    folder = Path(output_root).resolve()/('set-'+uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    status_path = folder/'status.json'
    final = folder/'mix.wav'
    result = {'status':'running', 'output_directory':str(folder), 'sample_rate_hz':RATE,
              'tracks':[], 'render_passes':[], 'scope':'Explicit ordered contiguous passages; no automatic musical selection.'}
    atomic_json(status_path,result)
    published = False
    try:
        if not isinstance(manifest,dict):
            raise ValueError('Manifest must be an object')
        duration = _seconds(manifest.get('duration_seconds'),'duration_seconds')
        overlap = _seconds(manifest.get('overlap_seconds'),'overlap_seconds')
        if duration > 1200:
            raise ValueError('Target duration exceeds 1200 seconds')
        tracks = manifest.get('tracks')
        if not isinstance(tracks,list) or not 2 <= len(tracks) <= 20:
            raise ValueError('Supply 2–20 tracks')
        target_frames, overlap_frames = round(duration*RATE), round(overlap*RATE)
        if overlap_frames < 2:
            raise ValueError('Overlap must span at least two samples')
        for track in tracks:
            if not isinstance(track,dict) or not isinstance(track.get('path'),(str,Path)):
                raise ValueError('Each track must include a local path')
            path = Path(track['path']).resolve()
            start = _seconds(track.get('start_seconds',0),'start_seconds',allow_zero=True)
            available = _seconds(track.get('available_seconds'),'available_seconds')
            minimum = _seconds(track.get('minimum_seconds'),'minimum_seconds')
            metadata = probe(path)
            if start+available > metadata['duration_seconds']+.000001:
                raise ValueError('Available passage extends beyond source duration')
            result['tracks'].append({'source_path':str(path),'source_sha256':file_hash(path),
                                     'start_seconds':start,'available_frames':math.floor(available*RATE+1e-7),
                                     'minimum_frames':math.ceil(minimum*RATE-1e-7)})
        allocation = allocate_frames([t['available_frames'] for t in result['tracks']],
                                     [t['minimum_frames'] for t in result['tracks']],target_frames,overlap_frames)
        result['allocation'] = allocation
        atomic_json(status_path,result)
        with tempfile.TemporaryDirectory(prefix='intermediates-',dir=folder) as scratch_name:
            scratch = Path(scratch_name)
            current = None
            cumulative_gain = 1.0
            for index, track in enumerate(result['tracks']):
                deck = scratch/f'deck-{index}.wav'
                record = prepare_deck(Path(track['source_path']),deck,
                                      start_seconds=track['start_seconds'],
                                      duration_seconds=allocation['passage_frames'][index]/RATE)
                if record['source_sha256'] != track['source_sha256']:
                    raise ValueError('Source changed before deck preparation')
                record.pop('path',None)
                track['preparation'] = record
                if current is None:
                    current = deck
                else:
                    next_mix = scratch/f'mix-{index}.wav'
                    rendered = render_transition(current,deck,next_mix,overlap_frames/RATE)
                    cumulative_gain *= rendered['gain']
                    rendered.pop('path',None)
                    rendered['cumulative_prefix_gain'] = cumulative_gain
                    rendered['incoming_track_index'] = index
                    result['render_passes'].append(rendered)
                    current.unlink()
                    deck.unlink()
                    current = next_mix
                result['completed_tracks'] = index+1
                atomic_json(status_path,result)
            info = sf.info(current)
            if info.frames != target_frames or info.samplerate != RATE or info.channels != 2:
                raise ValueError('Final set does not match the requested sample timeline')
            if any(file_hash(Path(t['source_path'])) != t['source_sha256'] for t in result['tracks']):
                raise ValueError('Source changed during set rendering')
            with final.open('xb') as output, current.open('rb') as input_stream:
                published = True
                shutil.copyfileobj(input_stream,output,1024*1024)
                output.flush()
                os.fsync(output.fileno())
            result.update(status='complete',path=str(final),frames=info.frames,
                          duration_seconds=info.frames/RATE,output_sha256=file_hash(final),
                          limits=['Pairwise sample-peak attenuation can compound across the set.',
                                  'No beatmatching, effects selection, phrase protection or musical-quality claim.',
                                  'Contiguous passage durations are rounded to 44100 Hz sample counts.'])
        atomic_json(status_path,result)
        return result
    except BaseException as error:
        if published:
            final.unlink(missing_ok=True)
        result.update(status='failed',error=f'{type(error).__name__}: {error}')
        atomic_json(status_path,result)
        raise
