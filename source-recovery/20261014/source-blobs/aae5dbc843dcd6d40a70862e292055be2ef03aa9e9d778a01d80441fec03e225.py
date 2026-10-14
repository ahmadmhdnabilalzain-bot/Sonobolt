"""Package the existing intro pipeline and this authorized source, without Git."""
import hashlib
import json
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parents[2]
here = Path(__file__).resolve().parent
source = root / '.runtime/prepared-mix-render-recovery-preparation/module-binding-four-successor/packet'
prior = root / '.runtime/three-song-second-chorus-demo'
media = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/Right Now (Na Na Na).mp3')
files = {p.relative_to(source).as_posix(): p for p in sorted((source / 'src').rglob('*.py'))}
files['inputs/right-now.mp3'] = media
files['scripts/run_guarded_check.py'] = root / 'scripts/run_guarded_check.py'
files['operator/analyze_song_stage.py'] = prior / 'analysis_driver/analyze_song_stage.py'
files['operator/resolve_second_chorus.py'] = prior / 'chorus_resolver/resolve_second_chorus.py'
for name in ('demo_plan.py', 'demo_assets.py', 'demo_render.py', 'demo_pcm.py'):
    files['operator/' + name] = prior / 'render_driver' / name
manifest = {'schema': 'djai.authorized-single-song-intro-source-v1',
            'files': [{'name': name, 'bytes': p.stat().st_size,
                       'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for name, p in files.items()],
            'authorization': 'User explicitly allowed cloud processing of this song in this task.',
            'source_python_files': len(list((source / 'src').rglob('*.py'))),
            'production_installation_changed': False}
archive = here / 'INPUT-PACKET.zip'
with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED) as z:
    for name, path in files.items():
        z.write(path, name)
    z.writestr('BASE-MANIFEST.json', json.dumps(manifest, indent=2) + '\n')
receipt = {'archive_bytes': archive.stat().st_size,
           'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
           'input_sha256': hashlib.sha256(media.read_bytes()).hexdigest(), 'manifest': manifest}
(here / 'INPUT-RECEIPT.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
print(json.dumps({k: v for k, v in receipt.items() if k != 'manifest'}))
