"""Retain final closed-job evidence and document only the delivered song edit."""
import hashlib
import json
from pathlib import Path
import zipfile

here = Path(__file__).resolve().parent
root = here.parents[1]
archive = here / 'EVIDENCE-FINAL.zip'
expected = '18d3d1df113722acb3a2884b92170f6064eadb1725c94f1844f67b53279eb667'
if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
    raise ValueError('Final metadata evidence transfer differs.')
destination = here / 'final-evidence'
destination.mkdir(exist_ok=False)
with zipfile.ZipFile(archive) as z:
    manifest = json.loads(z.read('EVIDENCE-MANIFEST.json'))
    if set(z.namelist()) != {'EVIDENCE-MANIFEST.json', 'GUARD-SUMMARY.json', *(r['name'] for r in manifest)}:
        raise ValueError('Final evidence inventory differs.')
    for row in manifest:
        if row['name'].startswith('/') or '..' in Path(row['name']).parts:
            raise ValueError('Unsafe evidence path.')
        content = z.read(row['name'])
        if len(content) != row['bytes'] or hashlib.sha256(content).hexdigest() != row['sha256']:
            raise ValueError('Final original evidence member differs.')
        path = destination / row['name']
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    (destination / 'GUARD-SUMMARY.json').write_bytes(z.read('GUARD-SUMMARY.json'))
guards = json.loads((destination / 'GUARD-SUMMARY.json').read_text())
if len(guards) != 6 or sum(g['status'] == 'complete' and g['returncode'] == 0 for g in guards) != 4:
    raise ValueError('Unexpected final actual execution outcomes.')
out = root / 'demo-output/right-now-intro'
receipt = json.loads((out / 'RECEIPT.json').read_text())
names = [Path(row['mp3']['path']).name for row in receipt['exports']]
for name in names:
    if not (out / name).is_file():
        raise ValueError('Listening asset missing.')
html = ('<!doctype html>\n<html lang="en"><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>Right Now — DJAI intro edit</title>\n'
        '<style>body{font:18px system-ui;max-width:820px;margin:50px auto;padding:0 20px;background:#111827;color:#f3f4f6}audio{width:100%;margin:12px 0}a{color:#93c5fd}section{margin:30px 0}</style>\n'
        '<h1>Right Now (Na Na Na)</h1>\n'
        '<p>Generated eight-bar instrumental intro from your recording. The complete original song follows.</p>\n'
        f'<section><h2>Complete intro edit — 4:14.36</h2><audio controls preload="metadata" src="{names[0]}"></audio></section>\n'
        f'<section><h2>Instrumental intro only — 13.9 seconds</h2><audio controls preload="metadata" src="{names[1]}"></audio></section>\n'
        '<p>Experimental output. Vocal leakage, predicted bar alignment and listening quality remain unverified.</p>\n'
        '<p><a href="README.md">Notes</a> · <a href="RECEIPT.json">Processing receipt</a></p>\n</html>\n')
with (out / 'listen.html').open('x', encoding='utf-8') as handle:
    handle.write(html)
progress = root / 'docs/PROGRESS.md'
text = progress.read_text(encoding='utf-8')
heading = '## 2026-10-13 — Right Now single-song intro delivery'
if heading in text:
    raise ValueError('Task progress record already exists.')
text = text.rstrip() + '\n\n' + heading + '\n\n'
text += ('User-authorized processing of the supplied `Right Now (Na Na Na).mp3` completed on the existing cloud machine; '
         'the original laptop MP3 remains unchanged. Reused the coherent142 HDEMUCS/learned-rhythm worker boundary and '
         'unchanged `select_window`, `pack`, `modified_track` and native PCM kernels through standalone task operators '
         'under `.runtime/right-now-intro-20261013/`; no production source integration, installation or Git publication.\n\n'
         'The actual estimated eight-bar source window is 76.46–90.36 seconds (13.9 seconds). '
         'Drums/bass/other form the intro; vocals are excluded. The complete native-tempo edit is 254.36448979591836 seconds. '
         'Post-handoff original sample comparison passed with zero maximum error; original pickup remains under the declared handoff gain envelope. '
         'Actual complete-intro CNN6 maximum vocal score was 0.029236821457743645 with zero positive intervals; '
         'no intro ASR was executed and residual-vocal absence remains unknown.\n\n'
         'Four genuine guarded executions completed return0: separation, rhythm, native render and classifier/export. '
         'Two earlier task-wrapper failures are retained: empty package source fed to a nonempty proof contract, '
         'and a JSON list/tuple representation mismatch in persisted-owner admission; both occurred before their audio operation. '
         'They remain failures, with six focused metadata regression checks exercising the repaired controls. '
         'Two MP3 encoders and complete decoders returned0 without error diagnostics. '
         'All51 listening archive members and final metadata members passed original hash checks; '
         'both local WAV headers/frames and all four local audio export hashes passed. '
         'Delivery is `demo-output/right-now-intro/` with two WAVs, two320kbps MP3s, receipts and direct local listening page.\n\n'
         f'Final evidence archive SHA256: `{expected}`. '
         'Perceptual smoothness, precise musical phase, complete vocal absence and full engine/CI readiness are unverified. '
         'No model job remains active and no commit, push or merge occurred.\n')
progress.write_text(text, encoding='utf-8')
print(json.dumps({'final_evidence_members_verified': len(manifest), 'guards': guards,
                  'intro_seconds': receipt['intro_seconds'], 'edit_seconds': receipt['edit_seconds'],
                  'original_seconds': receipt['original_seconds'], 'native_bpm': receipt['native_tempo_estimate']['bpm'],
                  'audio_exports': [{'name': Path(r['mp3']['path']).name, 'mp3_sha256': r['mp3']['sha256'],
                                     'wav_sha256': r['wav']['sha256']} for r in receipt['exports']]}, indent=2))
