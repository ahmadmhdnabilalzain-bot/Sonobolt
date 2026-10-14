"""Freeze the meaningful affected production selection; no imports or execution."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
tests = ['test_optional_budget_allocation.py','test_automatic_analysis.py',
         'test_worker_lifecycle.py','test_isolated_worker_supervisor.py',
         'test_mix_execution.py','test_mix_automatic_job.py','test_lyrics_entrypoint.py',
         'test_native_decoded_timeline.py','test_native_clock_workers.py',
         'test_native_clock_endpoints.py','test_lyric_word_boundaries.py']
names = ['src/djai/automatic_analysis.py','src/djai/jobs.py'] + ['tests/'+name for name in tests]
rows = {}
for name in names:
    raw = (root/name).read_bytes()
    rows[name] = {'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}
target = root/'.runtime/OPTIONAL-BUDGET-AFFECTED-PINS.json'
assert not target.exists()
raw = (json.dumps({'files':rows, 'test_selection':names[2:]},indent=2)+'\n').encode('utf-8')
target.write_bytes(raw)
print(json.dumps({'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(), 'rows':len(rows),'test_modules':len(tests)}))
