"""Verify the v4 transfer, retain originals and create the local listening page."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

here = Path(__file__).resolve().parent
project = here.parents[1]
archive = here / 'DELIVERY-V4.zip'
expected = 'c1fed3cccd7167c067a5d67a60d4131c5a6ef94f037a8d5830d11d3a43b5fd6e'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected
destination = project / 'demo-output/right-now-original-kick-v4'
with zipfile.ZipFile(archive) as z:
    manifest = json.loads(z.read('DELIVERY-MANIFEST.json'))
    names = z.namelist()
    assert len(names) == len(set(names)) == len(manifest) + 1
    assert set(names) == {'DELIVERY-MANIFEST.json', *(r['name'] for r in manifest)}
    for name in names:
        assert not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts and '\\' not in name and ':' not in name
    for row in manifest:
        data = z.read(row['name'])
        assert len(data) == row['bytes'] and hashlib.sha256(data).hexdigest() == row['sha256']
    destination.mkdir(exist_ok=False)
    for name in names:
        with (destination / name).open('xb') as output:
            output.write(z.read(name))
receipt = json.loads((destination / 'RECEIPT.json').read_text())
for row in manifest:
    p = destination / row['name']
    assert p.stat().st_size == row['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest() == row['sha256']
original = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/Right Now (Na Na Na).mp3')
assert hashlib.sha256(original.read_bytes()).hexdigest() == 'f43885a16204e153bcd95b6f83f98bbb61eb4f52a3f6b20d52964a5705fb7227'
mp3 = [Path(r['mp3']['path']).name for r in receipt['exports']]
old = Path(receipt['previous_opening_comparison']['path']).name
html = ('<!doctype html>\n<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Right Now — Original Kick Groove v4</title>'
        '<style>body{font:18px system-ui;max-width:850px;margin:36px auto;padding:0 20px;background:#111827;color:#f9fafb}'
        'audio{width:100%;margin:10px 0}button{font:inherit;padding:10px;margin:8px;cursor:pointer}a{color:#93c5fd}</style>'
        '<h1>Right Now — Original Kick Groove v4</h1>'
        '<p>Same restrained four-bar groove twice, final-bar roll/sweep, kick material and rhythm taken from this recording.</p>'
        f'<h2>Complete remake</h2><audio controls preload="metadata" src="{mp3[0]}"></audio>'
        f'<h2>Compare the first80 seconds</h2><p>Newv4</p><audio id="new" controls preload="metadata" src="{mp3[2]}"></audio>'
        f'<p>Previousv3</p><audio id="old" controls preload="metadata" src="{old}"></audio>'
        '<button onclick="swap(\'new\',\'old\')">Hear new at same position</button>'
        '<button onclick="swap(\'old\',\'new\')">Hear previous at same position</button>'
        f'<h2>Intro with final-bar cue</h2><audio controls preload="metadata" src="{mp3[1]}"></audio>'
        f'<h2>Source kick groove alone</h2><audio controls preload="metadata" src="{mp3[4]}"></audio>'
        f'<h2>Added kick support alone</h2><audio controls preload="metadata" src="{mp3[5]}"></audio>'
        '<p>Kick-focused extraction can retain other percussion. Native drums are kept in active song sections. '
        'Exact musical phase and listening quality remain unverified.</p>'
        '<p><a href="RECEIPT.json">Processing receipt</a> · <a href="README.md">Notes</a></p>'
        '<script>function swap(to,from){const a=document.getElementById(to),b=document.getElementById(from);const t=b.currentTime;'
        'b.pause();a.currentTime=t;a.play().catch(()=>{});}</script></html>\n')
(destination / 'listen.html').write_text(html, encoding='utf-8')
report = {'status': 'passed', 'archive_sha256': expected, 'verified_members': len(names), 'original_unchanged': True,
          'destination': str(destination), 'audio_file_count': len(list(destination.glob('*.wav'))) + len(list(destination.glob('*.mp3')))}
(destination / 'LOCAL-VERIFICATION.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
