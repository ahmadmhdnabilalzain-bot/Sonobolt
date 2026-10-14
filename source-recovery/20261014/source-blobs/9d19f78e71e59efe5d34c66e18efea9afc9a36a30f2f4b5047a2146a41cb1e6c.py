"""Prepare inactive one-use operator from the already reviewed stage operator."""
from pathlib import Path
import ast
import hashlib

root = Path(r'C:\Users\Opera\Projects\DJAI')
old = (root/'.runtime/dispatch_pyin_stage_diagnostic_once.py').read_bytes()
assert len(old) == 4048 and hashlib.sha256(old).hexdigest() == '3be5c878b2755267d2406bd5aba206c46531ce8c2d0c670470d8c1b49c12a8e9'
body = old.decode()
changes = [
    ('pyin-stage-diagnostic-candidate', 'pyin-exact-full-worker-candidate'),
    ('29429', '35518'),
    ('467f20bf712da5cd3242621c6cb6ab23df961a5df58af9f4eaf3dfe59b8476d7', 'a694febc9cec9bb4353157ab92aa88f4743dccbbe82c8c28d8b56e7c959b37e4'),
    ("'146'", "'176'"),
    ('1165', '1194'),
    ('0e8d027598066bcac3721a0a9a4a143a96ee3044d1d1cfb353a915c9006f4866', '55075fd7483e531d246627b5862566ffd76a2dafe223cfa544d4b82d80da4f26'),
    ('pyin-stage-diagnostic-command-proposal-v1', 'pyin-exact-full-worker-command-proposal-v1'),
    ("manifest['status'] == 'held_source_only_unexecuted'", "manifest['status'] == 'held_source_only_unexecuted_actual_twelve_GREEN_bound'"),
    ('run_diagnostic.py', 'run_worker_once.py'),
    ('pyin-stage-diagnostic-677f7aea9e384c759da00004f6730e92', 'pyin-exact-full-worker-ae8b9addb1ef4d2ba9afb9eee55ea3f8'),
    ('one flushed-stage diagnostic; instrumentation adds overhead, no public retry or calibration', 'one cold fullinput exact recurrence performance experiment; no accuracy, public retry or activation'),
]
for before, after in changes:
    assert before in body, before
    body = body.replace(before, after)
assert "'pyin-stage" not in body
ast.parse(body)
compile(body, 'inactive_operator', 'exec')
target = root/'.runtime/dispatch_pyin_full_worker_once.py'
with target.open('xb') as stream:
    stream.write(body.encode())
print({'path': str(target), 'bytes': target.stat().st_size, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'executed': False})
