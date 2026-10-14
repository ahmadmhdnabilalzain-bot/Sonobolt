from pathlib import Path
import hashlib
import json

folder = Path('development/ci-selector-final-current-contract-candidate')
out = folder / 'initial-unexecuted-preparation'
out.mkdir(exist_ok=False)
rows = {}
for name in ('finalize_current.py', 'conftest.py', 'test_public_selection.py', 'README.md', 'PREPARATION-FREEZE.json'):
    raw = (folder / name).read_bytes()
    with (out / (name + '.txt')).open('xb') as stream:
        stream.write(raw)
    assert (out / (name + '.txt')).read_bytes() == raw
    rows[name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
with (out / 'MANIFEST.json').open('xb') as stream:
    stream.write((json.dumps({'status': 'unexecuted_preparation_history', 'files': rows}, indent=2) + '\n').encode())
print(json.dumps({'preserved': len(rows), 'scope': 'No executed family or production edits.'}))
