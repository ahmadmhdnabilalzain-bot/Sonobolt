"""Independent delivered PCM checks; writes only its own review after success."""
import hashlib
import json
from pathlib import Path
import struct

import numpy as np


ROOT = Path(r'C:\Users\Opera\Projects\DJAI')
DELIVERY = ROOT / 'demo-output/right-now-original-kick-v4'
REPORT = Path(__file__).with_name('FINAL-REVIEW-V4.json')


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1048576), b''):
            result.update(data)
    return result.hexdigest()


def wav_header(path):
    with path.open('rb') as stream:
        tag, size, kind = struct.unpack('<4sI4s', stream.read(12))
        assert tag == b'RIFF' and kind == b'WAVE'
        assert size + 8 == path.stat().st_size
        chunks = {}
        while stream.tell() < size + 8:
            tag, length = struct.unpack('<4sI', stream.read(8))
            start = stream.tell()
            if tag == b'fmt ':
                chunks['format'] = struct.unpack('<HHIIHH', stream.read(16))
            if tag == b'data':
                chunks['data_offset'], chunks['data_bytes'] = start, length
            stream.seek(start + length + length % 2)
    codec, channels, rate, byte_rate, alignment, bits = chunks['format']
    assert (codec, channels, rate, bits) == (3, 2, 44100, 32)
    assert alignment == 8 and byte_rate == rate * alignment
    assert chunks['data_bytes'] % alignment == 0
    return {'codec_tag': codec, 'channels': channels, 'sample_rate_hz': rate,
            'bits_per_sample': bits, 'frames': chunks['data_bytes'] // alignment,
            'data_offset': chunks['data_offset']}


def pcm(path, header):
    data = np.memmap(path, mode='r', dtype='<f4', offset=header['data_offset'],
                     shape=(header['frames'], header['channels']))
    assert np.isfinite(data).all()
    return data


def mp3_header(path):
    with path.open('rb') as stream:
        beginning = stream.read(10)
        if beginning[:3] == b'ID3':
            assert all(x < 128 for x in beginning[6:10])
            size = sum(x << shift for x, shift in zip(beginning[6:10], (21, 14, 7, 0)))
            stream.seek(10 + size)
        else:
            stream.seek(0)
        raw = int.from_bytes(stream.read(4), 'big')
    assert (raw >> 21) == 0x7FF
    assert (raw >> 19) & 3 == 3 and (raw >> 17) & 3 == 1
    bitrate = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320][(raw >> 12) & 15]
    rate = [44100, 48000, 32000][(raw >> 10) & 3]
    assert bitrate == 320 and rate == 44100 and ((raw >> 6) & 3) != 3
    return {'first_mpeg_frame_bitrate_kbps': bitrate, 'sample_rate_hz': rate,
            'channels': 2, 'full_decode_performed_by_this_review': False}


def main():
    receipt_path = DELIVERY / 'RECEIPT.json'
    if not receipt_path.is_file():
        raise FileNotFoundError('Delivered v4 receipt absent; no review report written.')
    receipt_hash = digest(receipt_path)
    receipt = json.loads(receipt_path.read_text(encoding='utf-8-sig'))
    assert receipt['schema'] == 'djai.source-kick-groove-delivery-v4'
    assert receipt['synthetic_kick_samples'] == 0 and receipt['quarter_note_kick_fill'] is False
    observed, waves = [], {}

    def check(reference, frames=None):
        path = DELIVERY / Path(reference['path']).name
        assert path.stat().st_size == reference['bytes'], path.name
        actual = digest(path)
        assert actual == reference['sha256'], path.name
        header = wav_header(path) if path.suffix.lower() == '.wav' else mp3_header(path)
        if path.suffix.lower() == '.wav':
            if frames is not None:
                assert header['frames'] == frames, path.name
            waves[path.name] = pcm(path, header)
        observed.append({'name': path.name, 'bytes': path.stat().st_size,
                         'sha256': actual, 'header': header})

    assert len(receipt['exports']) == 6 and len(receipt['source_examples']) == 2
    for row in receipt['exports']:
        check(row['wav'], row['frames'])
        check(row['mp3'])
    check(receipt['previous_opening_comparison'])
    for reference in receipt['source_examples']:
        check(reference)
    actual_names = {p.name for p in DELIVERY.iterdir() if p.suffix.lower() in ('.wav', '.mp3')}
    assert len(observed) == 15 and actual_names == {r['name'] for r in observed}

    def wave(fragment):
        matches = [data for name, data in waves.items() if fragment in name]
        assert len(matches) == 1, fragment
        return matches[0]

    base = wave('Repeated Intro Base')
    prepared = wave('Original Groove Intro')
    kick = wave('Source Kick Groove')
    donor = wave('Source - four-bar-kick-focused')
    source_drums = wave('Source - four-bar-original-drums')
    full = wave('Original Kick Groove Remake')
    opening = wave('Opening Preview')
    support = wave('Added Source Kick Support')
    assert len(base) == len(prepared) == len(kick) == receipt['intro_frames']
    assert len(base) % 2 == 0
    half = len(base) // 2
    assert len(donor) == len(source_drums) == half
    assert np.array_equal(base[:half], base[half:])
    assert np.array_equal(kick[:half], kick[half:])
    expected = (donor.astype('float64') * receipt['global_constant_attenuation']).astype('float32')
    donor_error = float(np.max(np.abs(kick[:half] - expected)))
    assert donor_error == 0
    cue_start = round(receipt['cue_start_seconds'] * 44100)
    assert 0 < cue_start < len(base)
    assert np.array_equal(base[:cue_start], prepared[:cue_start])
    cue_difference = float(np.max(np.abs(prepared[cue_start:] - base[cue_start:])))
    assert cue_difference > 0
    assert len(opening) == 80 * 44100 and np.array_equal(opening, full[:len(opening)])
    assert len(support) == len(full)
    assert np.any(support != 0)
    assert digest(receipt_path) == receipt_hash
    report = {'schema': 'independent-local-source-kick-pcm-review-v4', 'status': 'passed', 'exit_code': 0,
              'receipt_sha256': receipt_hash, 'checker_sha256': digest(Path(__file__)),
              'all_audio_files_hashes_and_headers': observed, 'audio_file_count': len(observed),
              'base_halves_sample_identical': True, 'base_half_frames': half,
              'kick_halves_sample_identical': True, 'source_donor_scaled_pcm_maximum_error': donor_error,
              'cue_start_frame': cue_start, 'cue_prefix_matches_base_exactly': True,
              'cue_region_maximum_difference': cue_difference,
              'opening_matches_full_pcm_exactly': True, 'full_frames': len(full),
              'full_seconds': len(full) / 44100,
              'unverified': ['Perceived musical quality, natural groove and listening acceptance.',
                             'Perfect kick-only isolation and semantic identity of each detected transient.',
                             'Native drum separation leakage or event phase in mixed body waveform.',
                             'Mapped weak-span donor phase and output event timing.',
                             'This review does not rerun inference, cloud rendering or MP3 full decoding.',
                             'MPEG header checks inspect first frame; full decoding remains export evidence.']}
    REPORT.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'passed', 'exit_code': 0, 'audio_files': len(observed),
                      'source_donor_pcm_error': donor_error, 'intro_half_frames': half,
                      'full_seconds': len(full) / 44100, 'report': str(REPORT)}))


if __name__ == '__main__':
    main()
