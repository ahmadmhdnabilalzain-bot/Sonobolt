"""Retain a verified original-preserving listening derivative."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

here = Path(__file__).resolve().parent
archive = here / 'DELIVERY-V5.zip'
sha = '7a5707fc11f39db34bc0ebb0f1190436413d6049bf3f7e42346e32b81105b388'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == sha
destination = here.parents[1] / 'demo-output/right-now-intro-original-v5'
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
assert hashlib.sha256(original.read_bytes()).hexdigest() == receipt['original_recording']['sha256']
mp3 = [Path(r['mp3']['path']).name for r in receipt['exports']]
html = ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Right Now — Accepted Intro + Original Song</title>'
        '<style>body{font:18px system-ui;max-width:850px;margin:36px auto;padding:0 20px;background:#111827;color:#f9fafb}audio{width:100%;margin:10px 0}a{color:#93c5fd}</style>'
        '<h1>Right Now — Accepted Intro + Original Song</h1>'
        '<p>The accepted instrumental intro is retained. The original song follows, preserving its arrangement and dynamics.</p>'
        f'<h2>Complete version</h2><audio controls preload="metadata" src="{mp3[0]}"></audio>'
        f'<h2>First 80 seconds</h2><audio controls preload="metadata" src="{mp3[1]}"></audio>'
        f'<h2>Accepted intro alone</h2><audio controls preload="metadata" src="{mp3[2]}"></audio>'
        '<p>No added post-intro kick or bass, EQ or tempo changes. Optional remakes remain subject to per-song judgment.</p>'
        '<p><a href="RECEIPT.json">Processing receipt</a> · <a href="README.md">Notes</a></p></html>\n')
(destination / 'listen.html').write_text(html, encoding='utf-8')
report = {'status': 'passed', 'archive_sha256': sha, 'members': len(names), 'original_unchanged': True,
          'audio_files': len(list(destination.glob('*.wav'))) + len(list(destination.glob('*.mp3'))), 'destination': str(destination)}
(destination / 'LOCAL-VERIFICATION.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
