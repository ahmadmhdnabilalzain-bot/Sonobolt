import ast
import hashlib
import json
from pathlib import Path

root = Path(r'C:\Users\Opera\Projects\DJAI')
base = root / '.runtime/decoded-pcm-normalizer-preparation'
targets = ['src/djai/pcm_normalize_worker.py', 'src/djai/prepared_set/decoded_source.py', 'tests/test_pcm_normalize.py']
def proof(path):
    body = path.read_bytes()
    ast.parse(body, filename=str(path))
    return {'path': str(path.relative_to(root)).replace('\\', '/'), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
rows = [{'target': name, 'after': proof(base / 'proposed' / name)} for name in targets]
value = {'schema': 'inactive-full-source-pcm-normalizer-source-v1', 'targets': rows,
    'author': 'root', 'status': 'source_only_requires_independent_review_and_guarded_execution',
    'expected_worker_cases': 11, 'actual_target_execution': False,
    'scope': 'Six generated full-source format/rate/channel decoding controls; one same-byte input-owner substitution; four invalid grant/source controls. No models, downloads, real-song or phase claims.',
    'execution_budget': 'Existing parent jobs.run_worker supervision. Two CPU threads; deadline derived from original context minus 90-second render reservation; subprocess timeout is at most remaining original grant or180seconds.',
    'integration_pending': ['Source peer; add exact worker whitelist to next coherent jobs successor.', 'Guarded actual formats and shared-call-wrapper/cancellation controls.', 'Report/frontend clock comparison and source-owned producer use before accepting normalized input.'],
    'limitations': ['Decoder result does not establish original-to-analysis musical phase or bars.', 'Failed jobs retain derivatives/diagnostics; no unobserved owner is deleted.', 'Fixed existing1200-second source contract; wider coverage remains pending.']}
path = base / 'SOURCE-PROPOSAL.json'
with path.open('xb') as handle:
    handle.write((json.dumps(value, sort_keys=True, indent=2) + '\n').encode())
body = path.read_bytes()
print(json.dumps({'path': str(path), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}))
