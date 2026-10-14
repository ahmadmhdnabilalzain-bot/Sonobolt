"""Verify original delivery bytes and save listening files outside OneDrive."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import zipfile

here = Path(__file__).resolve().parent
root = here.parents[1]
archive = here / 'DELIVERY.zip'
expected = '6a89bfd9506c61d6bd473134cf0025cd2f4fb9f5e9b49e90df6bea3c86d86877'
if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
    raise ValueError('Cloud delivery transfer identity mismatch.')
destination = root / 'demo-output/right-now-intro'
destination.mkdir(exist_ok=False)
evidence = here / 'delivery-evidence-original'
evidence.mkdir(exist_ok=False)
with zipfile.ZipFile(archive) as z:
    rows = json.loads(z.read('DELIVERY-MANIFEST.json'))
    if set(z.namelist()) != {'DELIVERY-MANIFEST.json', *(r['name'] for r in rows)}:
        raise ValueError('Delivery inventory mismatch.')
    for row in rows:
        name = row['name']
        if name.startswith('/') or '..' in Path(name).parts:
            raise ValueError('Unsafe delivery member.')
        digest = hashlib.sha256()
        count = 0
        target = (evidence / name) if name.startswith('evidence/') else (destination / name)
        target.parent.mkdir(parents=True, exist_ok=True)
        with z.open(name) as source, target.open('xb') as output:
            for block in iter(lambda: source.read(1024 * 1024), b''):
                output.write(block)
                count += len(block)
                digest.update(block)
        if count != row['bytes'] or digest.hexdigest() != row['sha256']:
            raise ValueError('Original delivery member hash mismatch: ' + name)
    (destination / 'DELIVERY-MANIFEST.json').write_bytes(z.read('DELIVERY-MANIFEST.json'))
receipt = json.loads((destination / 'RECEIPT.json').read_text())
intake = json.loads((here / 'INPUT-RECEIPT.json').read_text())
original = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/Right Now (Na Na Na).mp3')
if hashlib.sha256(original.read_bytes()).hexdigest() != intake['input_sha256']:
    raise ValueError('Original local recording changed.')
headers = []
for export in receipt['exports']:
    for kind in ('wav', 'mp3'):
        reference = export[kind]
        path = destination / Path(reference['path']).name
        if path.stat().st_size != reference['bytes'] or hashlib.sha256(path.read_bytes()).hexdigest() != reference['sha256']:
            raise ValueError('Local audio export differs from genuine cloud result.')
        if kind == 'wav':
            with path.open('rb') as stream:
                if stream.read(4) != b'RIFF':
                    raise ValueError('Local WAV lacks RIFF header.')
                stream.read(4)
                if stream.read(4) != b'WAVE':
                    raise ValueError('Local WAV format differs.')
                fmt = None
                frames = None
                while True:
                    header = stream.read(8)
                    if len(header) != 8:
                        break
                    tag, length = struct.unpack('<4sI', header)
                    if tag == b'fmt ':
                        fmt = struct.unpack('<HHIIHH', stream.read(16))
                        stream.seek(length - 16 + length % 2, 1)
                    elif tag == b'data':
                        if fmt is None:
                            raise ValueError('WAV data precedes format.')
                        frames = length // fmt[4]
                        stream.seek(length + length % 2, 1)
                    else:
                        stream.seek(length + length % 2, 1)
            if fmt[:3] != (3, 2, 44100) or fmt[5] != 32 or frames is None:
                raise ValueError('Actual local WAV is not FLOAT32 stereo44100.')
            expected_duration = receipt['edit_seconds'] if 'Intro Edit' in path.name else receipt['intro_seconds']
            if abs(frames / 44100 - expected_duration) > 1e-10:
                raise ValueError('Actual local WAV frame count differs from completed render.')
            headers.append({'file': path.name, 'frames': frames, 'duration_seconds': frames / 44100,
                            'sample_rate_hz': 44100, 'channels': 2, 'format': 'FLOAT32'})
verification = {'status': 'verified_original_delivery_bytes_and_native_WAV_headers',
                'archive_sha256': expected, 'members_verified': len(rows),
                'original_recording_unchanged': True, 'original_sha256': intake['input_sha256'],
                'audio_files_verified': 4, 'wav_headers': headers,
                'limitations': ['No local re-encoding or model inference.', 'Listening quality and complete vocal absence remain unverified.']}
(destination / 'LOCAL-VERIFICATION.json').write_text(json.dumps(verification, indent=2) + '\n', encoding='utf-8')
print(json.dumps(verification, indent=2))
