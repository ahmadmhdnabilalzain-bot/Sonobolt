"""Verify and retain the exact remake listening packet on the user's PC."""
import hashlib
import json
from pathlib import Path
import struct
import zipfile

here = Path(__file__).resolve().parent
root = here.parents[1]
archive = here / 'DELIVERY-V3.zip'
expected = '9113bde7e48e969f22d774e5a64f69ac9d1a55ddb1a347135275f506a222652b'
if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
    raise ValueError('Remake listening archive transfer differs.')
destination = root / 'demo-output/right-now-neutral-intro-v3'
destination.mkdir(exist_ok=False)
evidence = here / 'delivery-evidence-original'
evidence.mkdir(exist_ok=False)
with zipfile.ZipFile(archive) as z:
    manifest = json.loads(z.read('DELIVERY-MANIFEST.json'))
    if set(z.namelist()) != {'DELIVERY-MANIFEST.json', *(r['name'] for r in manifest)}:
        raise ValueError('Remake delivery inventory differs.')
    for row in manifest:
        name = row['name']
        if name.startswith('/') or '..' in Path(name).parts:
            raise ValueError('Unsafe archive path.')
        path = (evidence / name) if name.startswith('evidence/') else (destination / name)
        path.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        count = 0
        with z.open(name) as reader, path.open('xb') as writer:
            for data in iter(lambda: reader.read(1024 * 1024), b''):
                digest.update(data); count += len(data); writer.write(data)
        if count != row['bytes'] or digest.hexdigest() != row['sha256']:
            raise ValueError('Remake archive member differs: ' + name)
    (destination / 'DELIVERY-MANIFEST.json').write_bytes(z.read('DELIVERY-MANIFEST.json'))
receipt = json.loads((destination / 'RECEIPT.json').read_text())
headers = []
for row in receipt['exports']:
    for kind in ('wav', 'mp3'):
        reference = row[kind]
        path = destination / Path(reference['path']).name
        if path.stat().st_size != reference['bytes'] or hashlib.sha256(path.read_bytes()).hexdigest() != reference['sha256']:
            raise ValueError('Local listening export differs from actual original receipt.')
        if kind != 'wav':
            continue
        with path.open('rb') as stream:
            if stream.read(4) != b'RIFF':
                raise ValueError('Invalid RIFF header.')
            stream.read(4)
            if stream.read(4) != b'WAVE':
                raise ValueError('Invalid WAV header.')
            fmt = None
            frames = None
            while True:
                chunk = stream.read(8)
                if len(chunk) != 8:
                    break
                tag, count = struct.unpack('<4sI', chunk)
                if tag == b'fmt ':
                    fmt = struct.unpack('<HHIIHH', stream.read(16))
                    stream.seek(count - 16 + count % 2, 1)
                elif tag == b'data':
                    frames = count // fmt[4]
                    stream.seek(count + count % 2, 1)
                else:
                    stream.seek(count + count % 2, 1)
        if fmt[:3] != (3, 2, 44100) or fmt[5] != 32 or frames != row['frames']:
            raise ValueError('Actual local WAV clock differs.')
        headers.append({'file': path.name, 'frames': frames, 'duration_seconds': frames / 44100,
                        'sample_rate_hz': 44100, 'channels': 2, 'format': 'FLOAT32'})
reference = receipt['previous_opening_comparison']
old = destination / Path(reference['path']).name
if hashlib.sha256(old.read_bytes()).hexdigest() != reference['sha256']:
    raise ValueError('Comparison excerpt differs.')
original = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/Right Now (Na Na Na).mp3')
original_sha = hashlib.sha256(original.read_bytes()).hexdigest()
if original_sha != 'f43885a16204e153bcd95b6f83f98bbb61eb4f52a3f6b20d52964a5705fb7227':
    raise ValueError('User original changed.')
names = [Path(r['mp3']['path']).name for r in receipt['exports']]
html = ('<!doctype html>\n<html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>Right Now — Neutral Intro v3</title>\n'
        '<style>body{font:18px system-ui;max-width:860px;margin:40px auto;padding:0 20px;background:#111827;color:#f9fafb}'
        'audio{width:100%;margin:10px 0}button{font:inherit;padding:10px;margin:8px;cursor:pointer}a{color:#93c5fd}</style>\n'
        '<h1>Right Now (Na Na Na) — Neutral Intro v3</h1>\n'
        '<p>One four-bar groove repeated twice; separate final-bar snare roll/sweep; persistent synthesized kick with audible attack.</p>\n'
        f'<h2>Complete v3 remake</h2><audio controls preload="metadata" src="{names[0]}"></audio>\n'
        '<h2>Compare the first 80 seconds</h2>\n'
        f'<p>New remake</p><audio id="new" controls preload="metadata" src="{names[2]}"></audio>\n'
        f'<p>Previous version</p><audio id="old" controls preload="metadata" src="{old.name}"></audio>\n'
        '<button onclick="swap(\'new\',\'old\')">Hear new at same position</button>'
        '<button onclick="swap(\'old\',\'new\')">Hear previous at same position</button>\n'
        f'<h2>Intro with final-bar cue — 13.92 seconds</h2><audio controls preload="metadata" src="{names[1]}"></audio>\n'
        f'<h2>Repeated base without cue</h2><audio controls preload="metadata" src="{names[3]}"></audio>\n'
        f'<h2>Isolated kick layer</h2><audio controls preload="metadata" src="{names[4]}"></audio>\n'
        '<p>OTHER and vocal stems omitted from intro. Full source retained as a contribution. Synthesized kick/snare/sweep are explicit generated layers.</p>\n'
        '<p>Experimental. Harmonic matching, beat phase, residual voice and listening quality remain unverified.</p>\n'
        '<p><a href="RECEIPT.json">Processing receipt</a> · <a href="README.md">Notes</a></p>\n'
        '<script>function swap(to,from){const a=document.getElementById(to),b=document.getElementById(from);'
        'const t=b.currentTime;b.pause();a.currentTime=t;a.play().catch(()=>{});}</script>\n</html>\n')
(destination / 'listen.html').write_text(html, encoding='utf-8')
verification = {'status': 'verified_local_remake_delivery', 'archive_sha256': expected,
                'archive_members_verified': len(manifest), 'audio_files_verified': 11,
                'wav_headers': headers, 'original_recording_unchanged': True, 'original_sha256': original_sha,
                'structural_summary': receipt['structural_summary'],
                'limitations': ['File integrity does not establish musical quality or complete vocal removal.']}
(destination / 'LOCAL-VERIFICATION.json').write_text(json.dumps(verification, indent=2) + '\n', encoding='utf-8')
print(json.dumps(verification, indent=2))
