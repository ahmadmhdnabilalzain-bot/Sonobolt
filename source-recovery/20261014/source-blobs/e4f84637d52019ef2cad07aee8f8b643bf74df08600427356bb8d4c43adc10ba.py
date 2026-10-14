"""Freeze the current source tree and affected checks without target imports."""
import ast
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
names = ['test_compact_analysis.py','test_automatic_analysis.py',
         'test_optional_budget_allocation.py','test_mix_controller.py',
         'test_mix_execution.py','test_mix_job_integrity.py','test_mix_job.py',
         'test_mix_automatic_job.py']
paths = sorted((root/'src/djai').glob('*.py')) + [root/'tests'/name for name in names]
rows = {}
for path in paths:
    raw = path.read_bytes()
    ast.parse(raw)
    rows[path.relative_to(root).as_posix()] = {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
output = root/'.runtime/COMPACT-ANALYSIS-PRODUCTION-PINS.json'
assert not output.exists(), 'Do not rewrite this source epoch.'
output.write_text(json.dumps({'files':rows,'test_selection':['tests/'+name for name in names]},indent=2)+'\n',encoding='utf-8')
print(json.dumps({'files':len(rows),'selection':len(names),'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest()}))
