"""Read-only bounded inspection of the owned CI scratch clone."""
import json
from pathlib import Path
import subprocess

ROOT = Path('/tmp/djai-ci-current134-successor-20261014')
files = [
    'development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json',
    'development/pyin-production-ci-candidate/POLICY.json',
    'development/discovery-current-ci-candidate/CANONICAL-EPOCH-TEMPLATE.json',
    'development/pyin-production-ci-candidate/CONTROL-SOURCE-ORIGIN.json',
]
out = {'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip(),
       'status': subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT).decode(),
       'python': '/workspaces/djai-engine/.venv/bin/python',
       'files': {}}
for name in files:
    value = json.loads((ROOT / name).read_bytes())
    out['files'][name] = {key: (len(item) if isinstance(item, list) else item)
                         for key, item in value.items() if key in ('source_epoch', 'production_members', 'permanent_test_members', 'code_files', 'test_files', 'current_closure_count', 'row_count', 'case_counts', 'source_count', 'permanent_test_count')}
manifest = json.loads((ROOT / files[0]).read_bytes())
for field in ('packet_files', 'published_metadata'):
    out[field] = [row['path'] for row in manifest[field]]
out['suspect_closure_rows'] = [row['path'] for row in manifest['current_closure']
                             if any(token in row['path'] for token in ('POLICY.json', 'PUBLICATION-MANIFEST.json', 'discover_and_qualify.py', 'SOURCE-ASSOCIATION.json', 'CONTROL-SOURCE-ORIGIN.json'))]
print(json.dumps(out, indent=2))
