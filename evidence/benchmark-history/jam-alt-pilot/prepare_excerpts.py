"""Explicitly frozen, sequential canonical decoding and exact annotated-line crops."""
import argparse
import importlib.metadata
import json
import math
from pathlib import Path
import time
import uuid

import numpy as np
import soundfile as sf
from djai.audio import decode_file, executable, probe
from djai.cache import file_hash

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
PROTOCOL = OUT / 'excerpt-protocol.json'
RATE = 16000
CAP = 128_000_000


def save(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def state():
    readiness = json.loads((OUT / 'readiness.json').read_text(encoding='utf-8'))
    paths = [OUT / 'readiness.json', OUT / 'replacement-selection-frozen.json',
             OUT / 'replacement-container-tag-observations.json', Path(__file__),
             ROOT / 'src/djai/audio.py', ROOT / 'src/djai/cache.py',
             Path(executable('ffmpeg')), Path(executable('ffprobe'))]
    hashes = {str(p): file_hash(p) for p in paths}
    sources = []
    max_bytes = 0
    for item in readiness['items']:
        path = Path(item['original']['local_path'])
        if file_hash(path) != item['original']['sha256'] or path.stat().st_size != item['original']['bytes']:
            raise ValueError('Original source identity mismatch')
        header = probe(path)
        if not 0 < header['duration_seconds'] <= 1200:
            raise ValueError('Invalid full-source duration')
        for clip in item['excerpts']:
            if not 0 <= clip['source_start_seconds'] < clip['source_end_seconds'] <= header['duration_seconds']:
                raise ValueError('Selected reference exceeds container duration')
            if clip['planned_sample_rate_hz'] != RATE or clip['planned_frame_count'] != clip['planned_end_frame_exclusive'] - clip['planned_start_frame']:
                raise ValueError('Unexpected frozen clip dimensions')
        max_bytes += math.ceil((header['duration_seconds'] + .1) * RATE) * 4 + 4096
        max_bytes += sum(e['planned_frame_count'] * 4 + 4096 for e in item['excerpts'])
        sources.append({'item': item, 'container_header': header})
    if max_bytes > CAP:
        raise ValueError('Canonical-plus-excerpt derived budget exceeded before decoding')
    return {'status': 'frozen_before_audio_decode', 'sources': sources, 'file_hashes': hashes,
        'versions': {name: importlib.metadata.version(name) for name in ['numpy', 'soundfile']},
        'sample_rate_hz': RATE, 'channels': 1, 'subtype': 'FLOAT', 'derived_cap_bytes': CAP,
        'planned_canonical_plus_excerpt_bytes_upper_bound': max_bytes,
        'duration_discrepancy_guard_seconds': .1,
        'duration_guard_basis': 'Container versus audible decoded MP3 timeline may differ through frame/padding metadata; measured discrepancy retained, never silently shifted.',
        'crop_policy': 'Decode complete original from its beginning using existing FFmpeg helper; seek exact frozen canonical frames and copy unchanged FLOAT samples. No compressed-input seeking, fades, normalization or reference edits.',
        'time_basis': 'Seconds from audible decoded source start, after FFmpeg codec encoder-delay handling; source-to-reference accuracy remains the published line annotation limitation.'}


def check():
    frozen = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    if state() != frozen:
        raise ValueError('Frozen decode protocol/source/code/decoder changed')
    return frozen


def run():
    frozen = check()
    folder = OUT / ('excerpts-' + uuid.uuid4().hex)
    folder.mkdir()
    results = {'status': 'running', 'protocol_sha256': file_hash(PROTOCOL), 'sources': [], 'clips': [],
               'model_inference': False, 'source_audio_preserved': True}
    started = time.monotonic()
    for source in frozen['sources']:
        item = source['item']
        path = Path(item['original']['local_path'])
        before = path.stat()
        if file_hash(path) != item['original']['sha256']:
            raise ValueError('Source changed before decode')
        canonical = folder / (item['language'] + '-full-canonical.wav')
        decode_file(path, canonical, sample_rate=RATE, channels=1)
        with sf.SoundFile(canonical) as reader:
            if reader.samplerate != RATE or reader.channels != 1 or reader.subtype != 'FLOAT':
                raise ValueError('Unexpected canonical format')
            frames = reader.frames
            discrepancy = frames / RATE - source['container_header']['duration_seconds']
            if abs(discrepancy) > .1:
                raise ValueError('Container/decoded duration differs by more than 100 ms')
            peak = 0.
            observed = 0
            for block in reader.blocks(blocksize=65536, dtype='float32'):
                if not np.isfinite(block).all() or np.any(np.abs(block) > 1e6):
                    raise ValueError('Invalid canonical samples')
                observed += len(block)
                peak = max(peak, float(np.max(np.abs(block))))
            if observed != frames:
                raise ValueError('Incomplete canonical scan')
        canonical_hash = file_hash(canonical)
        original_record = {'id': item['id'], 'original': item['original'], 'container_header': source['container_header'],
            'canonical_path': str(canonical), 'canonical_sha256': canonical_hash, 'canonical_frames': frames,
            'canonical_sample_rate_hz': RATE, 'canonical_channels': 1, 'canonical_subtype': 'FLOAT',
            'decoded_duration_seconds': frames / RATE, 'decoded_minus_container_seconds': discrepancy,
            'finite_sample_frames_checked': observed, 'sample_peak': peak}
        for excerpt in item['excerpts']:
            begin, end = excerpt['planned_start_frame'], excerpt['planned_end_frame_exclusive']
            if not 0 <= begin < end <= frames or end - begin > RATE * 30:
                raise ValueError('Reference crop outside decoded source')
            with sf.SoundFile(canonical) as reader:
                reader.seek(begin)
                samples = reader.read(end - begin, dtype='float32')
            if len(samples) != end - begin:
                raise ValueError('Incomplete crop')
            clip_path = folder / (excerpt['id'] + '.wav')
            with sf.SoundFile(clip_path, mode='x', samplerate=RATE, channels=1, format='WAV', subtype='FLOAT') as writer:
                writer.write(samples)
            with sf.SoundFile(clip_path) as reader:
                actual = reader.read(dtype='float32')
                if reader.samplerate != RATE or reader.channels != 1 or reader.frames != end - begin or reader.subtype != 'FLOAT' or not np.array_equal(samples, actual):
                    raise ValueError('Rendered excerpt differs from exact canonical frame slice')
            results['clips'].append({**excerpt, 'excerpt_file': str(clip_path), 'excerpt_sha256': file_hash(clip_path),
                'pcm_prepared': True, 'clip_frames': end - begin, 'clip_sample_rate_hz': RATE, 'clip_channels': 1,
                'clip_subtype': 'FLOAT', 'clip_duration_seconds': (end - begin) / RATE,
                'canonical_path': str(canonical), 'canonical_sha256': canonical_hash,
                'reference_interval_in_clip_seconds': {'start': excerpt['source_start_seconds'] - begin / RATE,
                                                      'end': excerpt['source_end_seconds'] - begin / RATE},
                'exact_float_sample_copy_verified': True})
        if file_hash(canonical) != canonical_hash or file_hash(path) != item['original']['sha256']:
            raise ValueError('Source/canonical changed during cropping')
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError('Original stat changed')
        results['sources'].append(original_record)
        derived = sum(p.stat().st_size for p in folder.iterdir())
        if derived > CAP:
            raise ValueError('Derived file budget exceeded')
        print(item['language'], 'verified', frames, 'frames', 'duration_delta', discrepancy, flush=True)
    check()
    for clip in results['clips']:
        if file_hash(Path(clip['excerpt_file'])) != clip['excerpt_sha256']:
            raise ValueError('Excerpt changed after verification')
    results.update(status='complete', elapsed_seconds=time.monotonic() - started,
        derived_audio_bytes=sum(p.stat().st_size for p in folder.iterdir()), final_freeze_verified=True,
        limitations=['Line boundaries are reference annotations, not independent word-timing truth.',
            'Source-derived mono crops do not test automatic vocal/line discovery.',
            'Reference-vocable excerpts remain excluded from language-ID denominators.',
            'No model predictions, model metrics or broad language-coverage claims result from this preparation.'])
    save(folder / 'results.json', results)
    print(folder / 'results.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--freeze', action='store_true')
    actions.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if args.freeze:
        save(PROTOCOL, state())
        print('Protocol frozen:', file_hash(PROTOCOL))
    else:
        run()
