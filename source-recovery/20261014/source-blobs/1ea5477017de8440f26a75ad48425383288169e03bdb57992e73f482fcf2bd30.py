"""One-time allowlisted preservation; never deletes or overwrites differing files."""
from pathlib import Path
import hashlib
import json
import shutil
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
records = []


def preserve(source, destination):
    source, destination = ROOT / source, ROOT / destination
    data = source.read_bytes()
    if destination.exists() and destination.read_bytes() != data:
        raise RuntimeError(f'Differing destination already exists: {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        shutil.copyfile(source, destination)
    assert destination.read_bytes() == data
    records.append({'original': source.relative_to(ROOT).as_posix(),
                    'tracked': destination.relative_to(ROOT).as_posix(),
                    'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})


allowed = {'.py', '.ps1', '.md', '.json', '.txt'}
for directory in sorted((ROOT / '.runtime').glob('staged-*')):
    for source in sorted(directory.rglob('*')):
        if source.is_file() and source.suffix in allowed and '__pycache__' not in source.parts:
            preserve(source.relative_to(ROOT), Path('development') / source.relative_to(ROOT / '.runtime'))

for name in ('process-containment-audit.md', 'native-driver-review.md'):
    preserve(Path('.runtime') / name, Path('development/audits') / name)

for name in ('build16-autonomous-integrated-tests.txt', 'windows-memory-diagnostic.json',
             'final-documentation-gate.json'):
    preserve(Path('.runtime/verification') / name, Path('evidence/local-history') / name)

for directory in sorted((ROOT / '.runtime/verification').glob('guarded-*')):
    for name in ('result.json', 'stdout.txt', 'stderr.txt'):
        if (directory / name).is_file():
            preserve((directory / name).relative_to(ROOT), Path('evidence/local-history') / directory.name / name)

for source, destination in (
    ('models/basic-pitch/LICENSE', 'third_party/basic-pitch/LICENSE'),
    ('models/basic-pitch/NOTICE', 'third_party/basic-pitch/NOTICE'),
    ('models/panns-cnn14/LICENSE.MIT', 'third_party/panns-cnn14/LICENSE.MIT'),
    ('models/veracity-svd-audit/LICENSE', 'third_party/veracity-svd/LICENSE'),
):
    preserve(source, destination)

manifest = {'schema': 'djai.repository-transfer.v1',
            'created_utc': datetime.now(timezone.utc).isoformat(),
            'records': records,
            'exclusions': [
                {'paths': ['.venv/', '.runtime/', 'models/', 'input/', 'outputs/',
                           '.pytest_cache/', '.pytest-tmp/', 'benchmarks/'],
                 'reason': 'Installed environments, private recordings, acquired assets, caches and original local evidence remain local. Only explicitly copied entries above are transferred.',
                 'excluded_assets_hashed': False}
            ],
            'limits': 'Historical receipts describe earlier source snapshots. Preserved staging is unfinished and is not production acceptance. This inventory does not transfer model assets or acquired datasets.'}
(ROOT / 'evidence/TRANSFER-MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'preserved_files': len(records), 'bytes': sum(r['bytes'] for r in records)}))
